"""
工具函数模块
"""
import os
import re
import shutil
import subprocess
import json
import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import List, Tuple, Set, Optional
from datetime import datetime
from PIL import Image
from config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# 防止超大图片把内存吃光（PIL 默认阈值更高），异常会被上层捕获并保留原文件
Image.MAX_IMAGE_PIXELS = 40_000_000

# 后台任务（缩略图、视频预览图）用有界线程池：
# 之前每个上传都裸起一个 Thread，高峰期线程数量无上限
background_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix='media-worker')

# ffmpeg 转码/抽帧并发上限：避免多个大视频同时转码把 CPU/线程池打满（下载/畸形视频可利用）
_ffmpeg_semaphore = threading.Semaphore(2)

# 分片上传的 fileKey 只允许这些字符；它会被直接当目录名使用，
# 不校验的话 fileKey="../../../xxx" 就能在任意可写目录里创建目录（路径穿越）
FILE_KEY_PATTERN = re.compile(r'^[A-Za-z0-9_-]{1,80}$')


def allowed_file(filename: str) -> bool:
    """检查文件扩展名是否允许"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in settings.ALLOWED_EXTENSIONS


def is_valid_file_key(file_key: str) -> bool:
    """分片上传 fileKey 是否合法（防路径穿越）"""
    return isinstance(file_key, str) and FILE_KEY_PATTERN.fullmatch(file_key) is not None


def safe_display_name(name: str, max_length: int = 120) -> str:
    """把客户端提供的文件名清洗成「纯文件名」

    - 去掉路径部分（兼容 Windows 的 \\ 分隔符），避免目录穿越
    - 去掉不可见/控制字符
    - 限制长度，保留扩展名
    """
    name = str(name or '').replace('\\', '/').rsplit('/', 1)[-1]
    name = ''.join(ch for ch in name if ch.isprintable())
    name = name.strip().strip('.')
    if not name:
        return 'file'
    root, ext = os.path.splitext(name)
    if len(ext) > 12:          # 扩展名异常长，整段当文件名
        root, ext = name, ''
    root = root[:max_length].strip().strip('.')
    if not root:
        root = 'file'
    return f'{root}{ext}'


def build_stored_filename(original_name: str) -> str:
    """生成落盘文件名：<uuid>_<清洗后的原名>

    扩展名必须来自白名单。旧实现只校验 multipart 的文件扩展名，却把客户端传的
    originalName 原样拼进落盘名 —— 攻击者可以传 filename=a.png + originalName=evil.html，
    文件就以 .html 落到 /static/uploads 并被同源当作 HTML 执行（存储型 XSS）。
    """
    safe_name = safe_display_name(original_name)
    extension = os.path.splitext(safe_name)[1].lower()
    if not extension or extension.lstrip('.') not in settings.ALLOWED_EXTENSIONS:
        raise ValueError('文件格式不允许')
    return f'{uuid.uuid4()}_{safe_name}'


# 单 IP 每日上传额度（内存实现，重启清零）。防止有人把本站当免费网盘。
_upload_usage: dict = {}


def upload_quota_allows(client_ip: str, size: int = 0) -> bool:
    """按天统计单 IP 上传字节数；超限返回 False"""
    quota = int(getattr(settings, 'UPLOAD_QUOTA_BYTES_PER_IP', 0) or 0)
    if quota <= 0:
        return True
    day = int(time.time() // 86400)
    window, used = _upload_usage.get(client_ip, [day, 0])
    if window != day:
        window, used = day, 0
    if used + size > quota:
        _upload_usage[client_ip] = [window, used]
        return False
    _upload_usage[client_ip] = [window, used + size]
    # 条目太多时整体清空（每日额度本身也会自然过期），避免内存膨胀
    if len(_upload_usage) > 20000:
        _upload_usage.clear()
        _upload_usage[client_ip] = [window, used + size]
    return True


async def save_upload_stream(upload, dest_path: str, max_bytes: int) -> int:
    """流式保存上传文件（不把整个文件读进内存），超过 max_bytes 抛 ValueError

    旧实现用的是 `content = await file.read()`：一个 500MB 的上传就能让服务端
    直接分配 500MB 内存。这里改成边读边写，任意时刻只有 1MB 缓冲。
    """
    from starlette.concurrency import run_in_threadpool

    total = 0
    temp_path = f'{dest_path}.part'
    try:
        with open(temp_path, 'wb') as output:
            while True:
                block = await upload.read(1024 * 1024)
                if not block:
                    break
                total += len(block)
                if total > max_bytes:
                    raise ValueError('文件过大')
                await run_in_threadpool(output.write, block)
        os.replace(temp_path, dest_path)
        return total
    except Exception:
        try:
            os.remove(temp_path)
        except OSError:
            pass
        raise


def cleanup_stale_chunk_dirs(chunk_folder: str, max_age_hours: float = 24) -> int:
    """删除长时间未完成的分片上传目录（失败/放弃的上传会永久占盘）"""
    if not os.path.isdir(chunk_folder):
        return 0
    deadline = time.time() - max_age_hours * 3600
    removed = 0
    try:
        entries = os.listdir(chunk_folder)
    except OSError:
        return 0
    for entry in entries:
        path = os.path.join(chunk_folder, entry)
        if not os.path.isdir(path):
            continue
        try:
            if os.path.getmtime(path) < deadline:
                shutil.rmtree(path, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed


def sort_files(filenames: List[str]) -> Tuple[List[str], List[str]]:
    """将文件列表按类型分类"""
    video_files = []
    image_files = []
    for file in filenames:
        if is_image_file(file):
            image_files.append(file)
        elif is_video_file(file):
            video_files.append(file)
    return image_files, video_files


def is_int_string(s: str) -> bool:
    """检查字符串是否可以转换为整数"""
    try:
        int(s)
        return True
    except (ValueError, TypeError):
        return False


def is_image_file(file: str) -> bool:
    """检查是否为图片文件"""
    image_extensions: Set[str] = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".avif", ".svg", ".ico"}
    return get_file_extension(file) in image_extensions


def is_video_file(file: str) -> bool:
    """检查是否为视频文件"""
    video_extensions: Set[str] = {".mp4", ".avi", ".mov", ".webm", ".ogg", ".flv", ".mkv", ".m4v", ".3gp", ".wmv"}
    return get_file_extension(file) in video_extensions


def get_file_extension(file: str) -> str:
    """获取文件扩展名（小写）"""
    return os.path.splitext(file.lower())[1]


def change_image_file_extension(path: str, file: str) -> str:
    """将图片转换为 PNG 格式，返回**新的文件名**（不含目录）

    注意（历史 bug）：早期实现 return 的是 os.path.join(path, 新文件名)，即带目录的路径。
    调用方（app.py 的 /api/direct_upload 与 /api/merge_chunks）会把它当作裸文件名返回给前端，
    前端再拿它去 /api/wall/submit 提交，而后端校验的是
    os.path.exists(os.path.join(UPLOAD_FOLDER, filename)) —— 于是拼成
    static/uploads/static/uploads/xxx.png，必然不存在，文件被静默丢弃。
    表现：手机拍的照片（jpg/jpeg）发出去后留言里没有图片，而 png 截图一切正常
    （因为 png 不会走这个转换分支）。这里与 change_file_extension 保持一致，返回裸文件名。

    转换失败时返回原文件名，避免返回一个并不存在的 .png 路径。
    """
    root, _ = os.path.splitext(file)
    new_name = f"{root}.png"
    src = os.path.join(path, file)
    dst = os.path.join(path, new_name)
    try:
        convert_to_png(src, dst)
    except Exception as e:  # 转换器本身一般不抛异常，但仍兜住，宁可保留原文件
        print(f"图片转 PNG 异常，保留原文件 {file}: {e}")
        return file
    if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        print(f"图片转 PNG 失败，保留原文件 {file}")
        return file
    try:
        os.remove(src)  # 转换成功后删掉原图，避免 static/uploads 里堆积孤儿文件
    except OSError:
        pass
    return new_name


def change_video_file_extension(path: str, file: str) -> str:
    """将视频转换为 MP4 格式，返回**新的文件名**（不含目录，理由同 change_image_file_extension）"""
    root, _ = os.path.splitext(file)
    new_name = f"{root}.mp4"
    src = os.path.join(path, file)
    dst = os.path.join(path, new_name)
    try:
        convert_to_mp4(src, dst)
    except Exception as e:  # 例如服务器没装 ffmpeg（FileNotFoundError）
        print(f"视频转 MP4 异常，保留原文件 {file}: {e}")
        return file
    if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        print(f"视频转 MP4 失败，保留原文件 {file}")
        return file
    try:
        os.remove(src)
    except OSError:
        pass
    return new_name


def change_file_extension(path: str, file: str, new_extension: str) -> str:
    """更改文件扩展名"""
    root, _ = os.path.splitext(file)
    new_path = os.path.join(path, f"{root}.{new_extension}")
    os.rename(os.path.join(path, file), new_path)
    return f"{root}.{new_extension}"


def making_tiny_files(filenames, tiny_folder: str = "static/tiny_files"):
    """生成缩略图文件

    filenames 允许传单个字符串或字符串列表：早期 app.py 传过裸字符串，
    而 sort_files 是按元素遍历的，字符串会被逐字符拆分，于是一张缩略图
    都生成不出来且完全静默（线程里不报错）。这里做一次归一化，
    同时确保输出目录存在（此前 static/tiny_files 从未被创建，
    即便真的走到 resize_image 也会因 FileNotFoundError 静默失败）。
    """
    if isinstance(filenames, str):
        filenames = [filenames]
    filenames = list(filenames or [])
    if not filenames:
        return []

    image_files, video_files = sort_files(filenames)
    upload_folder = settings.UPLOAD_FOLDER
    os.makedirs(tiny_folder, exist_ok=True)

    done = []
    thumbnail_height = int(getattr(settings, 'THUMBNAIL_HEIGHT', 240) or 240)
    for image_file in image_files:
        try:
            resize_image(
                os.path.join(upload_folder, image_file),
                os.path.join(tiny_folder, image_file),
                base_height=thumbnail_height,
            )
            done.append(image_file)
        except Exception as e:
            logger.warning(f"生成图片缩略图失败 {image_file}: {e}")
    for video_file in video_files:
        # 视频生成「第一帧预览图」：与图片缩略图同高，文件名追加 .jpg
        poster_name = video_file + '.jpg'
        if make_video_poster(
            os.path.join(upload_folder, video_file),
            os.path.join(tiny_folder, poster_name),
            height=thumbnail_height,
        ):
            done.append(poster_name)
    return done


def schedule_thumbnail(filenames) -> None:
    """把缩略图生成丢进有界后台线程池（不再每次裸起一个 Thread）"""
    files = [filenames] if isinstance(filenames, str) else list(filenames or [])
    if not files:
        return
    try:
        background_executor.submit(making_tiny_files, files)
    except Exception as error:  # 线程池已关闭等极端情况
        logger.warning(f"提交缩略图任务失败: {error}")


def postprocess_uploaded_file(filename: str) -> str:
    """上传后的统一处理：图片转 PNG、视频转 MP4 / faststart，并异步生成缩略图

    放在 tools 里给 app.py（墙上传）和 routes/messages.py（评论附件）共用，
    避免评论视频只把扩展名改成 mp4 却不真正转码（浏览器放不出来）。
    """
    upload_folder = settings.UPLOAD_FOLDER
    if is_image_file(filename) and get_file_extension(filename) != '.png':
        filename = change_image_file_extension(upload_folder, filename)
    elif is_video_file(filename) and get_file_extension(filename) != '.mp4':
        filename = change_video_file_extension(upload_folder, filename)

    # 视频：无损重封装，把索引 moov 搬到文件头（浏览器秒读时长、拖动更顺）
    if is_video_file(filename) and get_file_extension(filename) == '.mp4':
        optimize_video_for_web(os.path.join(upload_folder, filename))

    if is_image_file(filename):
        # 图片缩略图同步生成：上传响应返回时缩略图已经存在，前端不会先 404 再回退原图
        try:
            making_tiny_files([filename])
        except Exception as error:  # noqa: BLE001 - 缩略图失败仍保留原图
            logger.warning(f"同步生成缩略图失败 {filename}: {error}")
    else:
        # 视频抽帧可能较慢，仍放后台线程池
        schedule_thumbnail([filename])
    return filename


def optimize_video_for_web(input_path: str, timeout: int = 300) -> bool:
    """把 mp4 的索引（moov atom）搬到文件头，让浏览器秒读时长、拖动进度更快

    为什么需要：ffmpeg / 手机默认把 moov 写在文件尾部，浏览器必须（至少）下载完
    整个文件才能读到时长和关键帧位置 —— 表现就是预览窗里 `0:00/0:00` 要等好几秒，
    拖动进度条也很迟钝。`-c copy` 是无损重封装（不重新编码，几乎瞬间完成），
    只改变封装结构。

    安全措施：先写临时文件，成功且非空才替换原文件；失败时原文件保持不变。
    """
    if not os.path.isfile(input_path):
        return False
    if shutil.which('ffmpeg') is None:
        print('未找到 ffmpeg，跳过 faststart 重封装')
        return False

    temp_path = f"{input_path}.faststart.tmp.mp4"
    command = [
        'ffmpeg', '-hide_banner', '-loglevel', 'error',
        '-i', input_path,
        '-c', 'copy',
        '-movflags', '+faststart',
        '-y', temp_path,
    ]
    try:
        # ffmpeg 加并发上限：重封装几乎瞬时，但恶意/畸形视频仍可能长时间占 CPU
        with _ffmpeg_semaphore:
            subprocess.run(command, check=True, capture_output=True, timeout=timeout)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        print(f"视频重封装失败 {os.path.basename(input_path)}: {error}")
        _silent_remove(temp_path)
        return False

    if not os.path.isfile(temp_path) or os.path.getsize(temp_path) == 0:
        print(f"视频重封装产物为空 {os.path.basename(input_path)}")
        _silent_remove(temp_path)
        return False

    try:
        os.replace(temp_path, input_path)
    except OSError as error:
        print(f"视频重封装替换失败 {os.path.basename(input_path)}: {error}")
        _silent_remove(temp_path)
        return False
    return True


def mp4_moov_is_front(path: str, scan_bytes: int = 2 * 1024 * 1024) -> Optional[bool]:
    """判断 mp4 的 moov 是否在 mdat 之前（即是否已 faststart）

    只读文件开头一小段来定位前两个 box，避免读整个大文件。
    读不出来（非 mp4 / 结构异常）返回 None。
    """
    try:
        with open(path, 'rb') as handle:
            head = handle.read(scan_bytes)
    except OSError:
        return None
    moov_at = head.find(b'moov')
    mdat_at = head.find(b'mdat')
    if moov_at == -1 and mdat_at == -1:
        return None
    if moov_at == -1:
        return False
    if mdat_at == -1:
        return True
    return moov_at < mdat_at


def make_video_poster(input_file: str, output_file: str, height: Optional[int] = None) -> bool:
    """抽取视频的**有画面感的一帧**作为预览图（默认高度取 settings.THUMBNAIL_HEIGHT）

    为什么不直接取第 0 秒：很多手机录像、录屏、剪辑视频开头是黑帧或淡入，
    取第 0 秒会得到一张全黑的图。这里改为依次尝试多个时间点，用亮度给候选帧打分，
    选最亮的一张；足够亮就提前结束，避免长视频上浪费太多时间。

    - 兼容主流容器/编码（mp4 / mov / m4v / mkv / avi / webm / flv …）与任意分辨率
    - 手机竖拍视频带旋转元数据时 ffmpeg 会自动转正
    - 未安装 ffmpeg 或抽帧全部失败时返回 False（前端自动回退到占位样式）
    """
    if not height:
        height = int(getattr(settings, 'THUMBNAIL_HEIGHT', 240) or 240)
    if not os.path.isfile(input_file):
        print(f"视频不存在，跳过预览图: {input_file}")
        return False
    if shutil.which('ffmpeg') is None:
        print('未找到 ffmpeg，无法生成视频预览图（请在服务器安装 ffmpeg）')
        return False

    candidates = []
    best_path, best_mean = None, -1.0
    try:
        for index, timestamp in enumerate(POSTER_CANDIDATE_TIMES):
            temp_path = f"{output_file}.c{index}.tmp.jpg"
            if not _extract_video_frame(input_file, temp_path, timestamp, height):
                continue
            mean = _frame_brightness(temp_path)
            if mean is None:
                _silent_remove(temp_path)
                continue
            if mean > best_mean:
                if best_path:
                    _silent_remove(best_path)
                best_mean, best_path = mean, temp_path
            else:
                _silent_remove(temp_path)
            if best_mean >= POSTER_GOOD_ENOUGH_BRIGHTNESS:
                break

        if not best_path:
            print(f"视频抽帧失败 {os.path.basename(input_file)}")
            return False
        if os.path.exists(output_file):
            _silent_remove(output_file)
        os.replace(best_path, output_file)
        print(f"视频预览图已生成 {os.path.basename(input_file)}（亮度 {best_mean:.0f}）")
        return True
    finally:
        if best_path and os.path.exists(best_path):
            _silent_remove(best_path)
        for index in range(len(POSTER_CANDIDATE_TIMES)):
            _silent_remove(f"{output_file}.c{index}.tmp.jpg")


# 抽帧候选时间点（秒）：先跳过片头黑帧，再从后往前兜底，最后才是第 0 秒
POSTER_CANDIDATE_TIMES = (1.0, 2.0, 4.0, 8.0, 0.3, 0.0)
# 灰度均值达到该值就认为画面足够亮，停止继续尝试
POSTER_GOOD_ENOUGH_BRIGHTNESS = 28.0


def _silent_remove(path: str) -> None:
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _extract_video_frame(input_file: str, output_file: str, timestamp: float, height: int) -> bool:
    """在指定时间点抽一帧并缩放到目标高度，成功返回 True"""
    command = [
        'ffmpeg', '-hide_banner', '-loglevel', 'error',
        '-ss', f'{max(timestamp, 0):.2f}',
        '-i', input_file,
        '-vf', f'scale=-2:{height}',
        '-frames:v', '1',
        '-q:v', '4',
        '-y', output_file,
    ]
    try:
        with _ffmpeg_semaphore:
            subprocess.run(command, check=True, capture_output=True, timeout=60)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return False
    return os.path.isfile(output_file) and os.path.getsize(output_file) > 0


def _frame_brightness(path: str) -> Optional[float]:
    """帧的平均亮度（0-255），读不出来返回 None"""
    try:
        from PIL import ImageStat
        with Image.open(path) as image:
            return ImageStat.Stat(image.convert('L')).mean[0]
    except Exception:
        return None


def poster_is_too_dark(path: str, threshold: float = POSTER_GOOD_ENOUGH_BRIGHTNESS) -> bool:
    """判断已生成的预览图是不是黑帧（用于补生成时跳过好图、重做黑图）"""
    mean = _frame_brightness(path)
    return mean is None or mean < threshold


def resize_image(input_path: str, output_path: str, base_height: Optional[int] = None):
    """调整图片大小生成缩略图（默认高度取 settings.THUMBNAIL_HEIGHT）"""
    if not base_height:
        base_height = int(getattr(settings, 'THUMBNAIL_HEIGHT', 240) or 240)
    with Image.open(input_path) as img:
        if img.size[1] <= 0:
            raise ValueError('图片高度异常')
        h_percent = (base_height / float(img.size[1]))
        w_size = max(1, int((float(img.size[0]) * float(h_percent))))
        resized = img.resize((w_size, base_height), Image.LANCZOS)
    resized.save(output_path)


def convert_to_png(input_path: str, output_path: Optional[str] = None) -> str:
    """将图片转换为PNG格式"""
    try:
        with Image.open(input_path) as img:
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGBA")
            else:
                img = img.convert("RGB")
            
            output = output_path or input_path
            img.save(output, 'PNG', optimize=True, quality=95)
            return output
    except Exception as e:
        return f"图片转换失败: {str(e)}"


def convert_to_mp4(input_path: str, output_path: Optional[str] = None, timeout: int = 300) -> str:
    """将视频转换为MP4格式（带超时与并发限制，避免慢视频长期占用线程池）"""
    try:
        output = output_path or input_path
        command = [
            'ffmpeg',
            '-i', input_path,
            '-c:v', 'libx264',
            '-crf', '18',
            '-preset', 'veryfast',
            '-c:a', 'aac',
            '-b:a', '192k',
            '-movflags', '+faststart',
            '-y',
            output
        ]
        with _ffmpeg_semaphore:
            subprocess.run(command, check=True, capture_output=True, timeout=timeout)
        return output
    except subprocess.TimeoutExpired:
        return '视频转换超时'
    except subprocess.CalledProcessError as e:
        stderr = e.stderr.decode('utf-8', errors='replace') if isinstance(e.stderr, bytes) else ''
        return f"视频转换失败: {str(e)}\n{stderr}"
    except OSError as error:
        return f'视频转换失败: {error}'


def write_json_atomic(path: str, data) -> None:
    """原子写 JSON：先写临时文件再 os.replace，避免进程中断留下半个文件"""
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    temp_path = f'{path}.{uuid.uuid4().hex}.tmp'
    try:
        with open(temp_path, 'w', encoding='utf-8') as output:
            json.dump(data, output, ensure_ascii=False, indent=2)
            output.flush()
            # 落盘后再替换：服务器断电/被杀时尽量避免「文件名正确但内容为空」
            try:
                os.fsync(output.fileno())
            except OSError:
                pass
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            _silent_remove(temp_path)


class FileLoader:
    """文件加载器 - 用于加载和管理 JSON 文件（线程安全 + 原子写入）"""

    def __init__(self, path: str):
        self.path = path
        self.data = []
        self._lock = threading.Lock()
        self._load_data()

    def _load_data(self):
        """加载数据"""
        if not os.path.exists(self.path):
            self.data = []
            return
        try:
            with open(self.path, 'r', encoding='utf-8') as source:
                loaded = json.load(source)
            self.data = loaded if isinstance(loaded, list) else []
        except (OSError, json.JSONDecodeError) as error:
            logger.error(f"读取 {self.path} 失败，按空数据继续: {error}")
            self.data = []

    def save_data(self):
        """保存数据"""
        with self._lock:
            write_json_atomic(self.path, self.data)

    def append(self, item):
        """追加数据"""
        with self._lock:
            self.data.append(item)
            write_json_atomic(self.path, self.data)


_admin_log_lock = threading.Lock()
ADMIN_LOG_MAX_ENTRIES = 5000


def log_admin_data(data: str, log_path: str = "admin_log.json"):
    """记录管理员操作日志

    旧实现每次读全量再整文件覆盖写，并发管理操作会互相覆盖丢日志；
    这里加锁 + 原子写，并把文件大小限制在最近 ADMIN_LOG_MAX_ENTRIES 条。
    """
    with _admin_log_lock:
        admin_log = []
        if os.path.exists(log_path):
            try:
                with open(log_path, 'r', encoding='utf-8') as source:
                    loaded = json.load(source)
                if isinstance(loaded, list):
                    admin_log = loaded
            except (OSError, json.JSONDecodeError) as error:
                logger.error(f"读取 {log_path} 失败，重建日志: {error}")
        admin_log.append(data)
        if len(admin_log) > ADMIN_LOG_MAX_ENTRIES:
            admin_log = admin_log[-ADMIN_LOG_MAX_ENTRIES:]
        write_json_atomic(log_path, admin_log)

# ==================== 错误日志（后台「错误日志」页面的数据来源） ====================

_error_log_lock = threading.Lock()
ERROR_LOG_MAX_BYTES = 5 * 1024 * 1024


def append_error_log(message: str, log_path: str = 'error.log') -> None:
    """追加一条错误日志（带简单轮转），供后台错误日志页面查看"""
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}\n"
    with _error_log_lock:
        try:
            if os.path.exists(log_path) and os.path.getsize(log_path) > ERROR_LOG_MAX_BYTES:
                backup = log_path + '.1'
                try:
                    os.replace(log_path, backup)
                except OSError:
                    pass
            with open(log_path, 'a', encoding='utf-8') as output:
                output.write(line)
        except OSError:
            # 写日志失败不能影响请求处理
            pass
