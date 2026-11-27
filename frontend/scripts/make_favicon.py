#!/usr/bin/env python3
"""
生成站点图标（去白底 + 透明圆外区域）

背景：原始 favicon 是「圆形校徽 + 白色方形底」，浏览器标签页在深色主题下会看到
一个白色方块。本脚本把圆外的白色抠成透明，并对圆边缘做「白底反混合」处理，
避免缩放后残留一圈白边；徽章内部（白底 + 酒红色图案）保持原样。

用法（在 frontend 目录下）：
    python scripts/make_favicon.py
需要 Pillow（项目后端 venv 里已有，或 pip install pillow）。
产物：
    public/favicon.png           192×192 透明 PNG（圆外透明）
    public/favicon.ico           16/32/48/64/128/192 多尺寸，圆外透明
    public/apple-touch-icon.png  180×180 白底（iOS 不支持透明，透明会变黑底）
    public/static/favicon.ico    兼容旧路径，同上
"""
import math
import os
import struct
from io import BytesIO

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.join(os.path.dirname(HERE), 'public')
# 原始素材（含白色方形底），不要被本脚本覆盖，保证可以重复执行
SOURCE = os.path.join(HERE, 'source', 'logo-source.png')
ORIGINAL_ICO = os.path.join(HERE, 'source', 'favicon-original.ico')

# 徽章主色（酒红），用于填充透明像素的背景色，避免缩放时白色渗到边缘
BADGE_COLOR = (128, 32, 80)
WHITE_CUT = 240      # 判定"接近白"的阈值
ICO_MAX = 192


def _unmix_alpha(color, background=255, foreground=BADGE_COLOR):
    """估计像素里"徽章颜料"的覆盖比例：把颜色视为 foreground 与白色按比例混合"""
    ratios = []
    for channel, fg in zip(color, foreground):
        denominator = background - fg
        if denominator <= 0:
            continue
        ratios.append((background - channel) / denominator)
    if not ratios:
        return 1.0
    return max(0.0, min(1.0, sum(ratios) / len(ratios)))


def _unmix_color(color, alpha, background=255, foreground=BADGE_COLOR):
    """由混合色反推前景色，避免边缘残留灰白"""
    if alpha <= 0.02:
        return foreground
    result = []
    for channel, fg in zip(color, foreground):
        value = (channel - (1 - alpha) * background) / alpha
        result.append(max(0, min(255, int(round(value)))))
    return tuple(result)


def clean_layer(image: Image.Image) -> Image.Image:
    """把圆形徽章外的白色变成透明，并清理边缘的白色反光"""
    rgb = image.convert('RGB')
    width, height = rgb.size
    pixels = rgb.load()

    # 1) 找到徽章内容的包围盒，据此推算圆心与半径（各尺寸图层单独计算）
    xs, ys = [], []
    for y in range(height):
        for x in range(width):
            if min(pixels[x, y]) < WHITE_CUT:
                xs.append(x)
                ys.append(y)
    if not xs:
        return rgb.convert('RGBA')

    left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
    center_x = (left + right) / 2
    center_y = (top + bottom) / 2
    radius = (max(right - left, bottom - top) + 1) / 2 + 0.5
    band = max(2.0, 4.0 * width / 192.0)   # 边缘处理带宽随图标尺寸缩放

    output = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    out_pixels = output.load()
    for y in range(height):
        for x in range(width):
            color = pixels[x, y]
            distance = math.hypot(x - center_x, y - center_y)
            if distance <= radius - band:
                out_pixels[x, y] = (*color, 255)          # 徽章内部：完全不透明
            elif distance >= radius + band:
                out_pixels[x, y] = (*BADGE_COLOR, 0)      # 圆外：透明
            else:
                # 边缘过渡带：按覆盖比例算 alpha，并反推前景色
                alpha = _unmix_alpha(color)
                if alpha <= 0.02:
                    out_pixels[x, y] = (*BADGE_COLOR, 0)
                else:
                    foreground = _unmix_color(color, alpha)
                    out_pixels[x, y] = (*foreground, int(round(255 * alpha)))
    return output


def read_ico_layers(path: str):
    """读取 ICO 里的各个尺寸图层（保留原始像素）"""
    layers = {}
    with Image.open(path) as ico:
        sizes = ico.ico.sizes() if hasattr(ico, 'ico') else {ico.size}
        for size in sorted(sizes):
            layers[size] = ico.ico.getimage(size).convert('RGB')
    return layers


def png_bytes(image: Image.Image) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format='PNG', optimize=True)
    return buffer.getvalue()


def write_ico(path: str, frames: dict):
    """手写 ICO（PNG 压缩条目），这样每个尺寸都能用自己清理过的图层"""
    sizes = sorted(frames)
    header = struct.pack('<HHH', 0, 1, len(sizes))
    entries = b''
    payload = b''
    offset = 6 + 16 * len(sizes)
    for size in sizes:
        data = frames[size]
        width = 0 if size >= 256 else size
        entries += struct.pack('<BBBBHHII', width, width, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        payload += data
    with open(path, 'wb') as handle:
        handle.write(header + entries + payload)


def main():
    if not os.path.isfile(SOURCE):
        raise SystemExit(f'找不到源图标：{SOURCE}')

    source = Image.open(SOURCE).convert('RGB')
    badge = clean_layer(source)                     # 192×192 透明版

    # 1) 主 favicon（PNG，透明）
    badge.save(os.path.join(PUBLIC, 'favicon.png'), format='PNG', optimize=True)
    print('已生成 favicon.png（192×192 透明）')

    # 2) ICO：小尺寸沿用原 ICO 各图层的观感（更粗更清晰），只去掉白底；
    #    大尺寸（128/192）从清理后的 192 图缩放
    frames = {}
    old_ico = ORIGINAL_ICO
    if os.path.isfile(old_ico):
        for size, layer in read_ico_layers(old_ico).items():
            if size[0] <= 64:
                frames[size[0]] = png_bytes(clean_layer(layer))
    frames[128] = png_bytes(badge.resize((128, 128), Image.LANCZOS))
    frames[192] = png_bytes(badge)
    write_ico(os.path.join(PUBLIC, 'favicon.ico'), frames)
    print('已生成 favicon.ico（%s，圆外透明）' % ', '.join(str(s) for s in sorted(frames)))

    # 兼容旧路径
    static_ico = os.path.join(PUBLIC, 'static', 'favicon.ico')
    os.makedirs(os.path.dirname(static_ico), exist_ok=True)
    with open(static_ico, 'wb') as target, open(os.path.join(PUBLIC, 'favicon.ico'), 'rb') as source_ico:
        target.write(source_ico.read())
    print('已同步 public/static/favicon.ico')

    # 3) iOS 主屏图标：iOS 不支持透明，透明会被填成黑色，所以用白底
    apple = source.resize((180, 180), Image.LANCZOS).convert('RGB')
    apple.save(os.path.join(PUBLIC, 'apple-touch-icon.png'), format='PNG', optimize=True)
    print('已生成 apple-touch-icon.png（180×180 白底）')

    # 4) 预览图（白底 / 深色底 + 模拟标签页）
    make_preview(badge)


def make_preview(badge: Image.Image):
    """生成一张对比预览图，方便肉眼检查在浅色/深色标签栏上的效果"""
    from PIL import ImageDraw

    canvas = Image.new('RGB', (620, 336), (245, 245, 247))
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 16), 'favicon preview - transparent outside the circle', fill=(60, 60, 60))

    def paste_icon(target, icon, x, y, size):
        resized = icon.resize((size, size), Image.LANCZOS)
        target.paste(resized, (x, y), resized)

    # 深色标签栏模拟
    bar_y = 60
    draw.rectangle([(24, bar_y), (596, bar_y + 44)], fill=(43, 43, 43))
    draw.rounded_rectangle([(34, bar_y + 6), (250, bar_y + 38)], radius=8, fill=(60, 60, 60))
    paste_icon(canvas, badge, 40, bar_y + 10, 24)
    draw.text((70, bar_y + 15), 'sggzy.online - dark tab bar', fill=(230, 230, 230))

    # 浅色标签栏模拟
    bar2 = bar_y + 56
    draw.rectangle([(24, bar2), (596, bar2 + 44)], fill=(255, 255, 255))
    draw.rounded_rectangle([(34, bar2 + 6), (250, bar2 + 38)], radius=8, fill=(240, 240, 242))
    paste_icon(canvas, badge, 40, bar2 + 10, 24)
    draw.text((70, bar2 + 15), 'sggzy.online - light tab bar', fill=(40, 40, 40))

    # 多尺寸展示
    base_y = bar2 + 64
    for index, size in enumerate((16, 24, 32, 48, 64, 96)):
        paste_icon(canvas, badge, 30 + index * 90, base_y, size)
        draw.text((30 + index * 90, base_y + size + 8), f'{size}px', fill=(80, 80, 80))

    output = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), '.shot', 'favicon-preview.png')
    os.makedirs(os.path.dirname(output), exist_ok=True)
    canvas.save(output)
    print(f'预览图：{output}')


if __name__ == '__main__':
    main()
