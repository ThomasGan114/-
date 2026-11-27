<template>
  <div class="ui-page home-page">
    <!-- Hero -->
    <section class="home-hero ui-card">
      <div class="hero-main">
        <h1 class="hero-title">深高园校园墙</h1>
        <p class="hero-sub">
          <span>深圳市高级中学高中园</span>
          <span class="hero-sub-dot">·</span>
          <span>匿名学生社区</span>
        </p>
        <p class="hero-desc">无需登录，想说什么就说什么。让校园墙再次伟大。</p>
        <div class="hero-actions">
          <router-link to="/wall" class="ui-btn ui-btn--primary">
            前往校园墙
            <i class="bi bi-arrow-right" aria-hidden="true"></i>
          </router-link>
          <router-link to="/vote" class="ui-btn">
            <i class="bi bi-bar-chart" aria-hidden="true"></i>
            看看投票
          </router-link>
        </div>
        <p class="hero-runtime">
          <span class="ui-badge">
            <i class="bi bi-clock" aria-hidden="true"></i>
            已运行 {{ runTime.days }} 天 {{ runTime.hours }} 小时 {{ runTime.minutes }} 分 {{ runTime.seconds }} 秒
          </span>
        </p>
      </div>
      <div class="hero-mark" aria-hidden="true">
        <img src="/favicon.png" alt="" />
      </div>
    </section>

    <!-- 快速留言 -->
    <section class="home-section">
      <div class="home-section-head">
        <h2 class="ui-section-title">快速留言</h2>
        <span class="ui-faint">发出你的第一条消息</span>
      </div>
      <div class="ui-card ui-card--pad quick-post">
        <form @submit.prevent="handleQuickSubmit">
          <textarea
            v-model="quickText"
            class="ui-textarea quick-post-input"
            placeholder="想说什么就说什么…"
            rows="3"
            maxlength="5000"
          ></textarea>
          <div class="quick-post-actions">
            <span class="ui-faint">发布后会立即出现在校园墙</span>
            <button type="submit" class="ui-btn ui-btn--primary">
              <i class="bi bi-send" aria-hidden="true"></i>
              发布留言
            </button>
          </div>
        </form>
      </div>
    </section>

    <!-- 热门留言 -->
    <section class="home-section">
      <div class="home-section-head">
        <h2 class="ui-section-title">热门留言</h2>
        <router-link to="/wall" class="home-more">
          全部动态
          <i class="bi bi-chevron-right" aria-hidden="true"></i>
        </router-link>
      </div>
      <div v-if="loading" class="home-loading">
        <span class="ui-spinner" aria-hidden="true"></span>
        <span>加载中…</span>
      </div>
      <div v-else-if="hotMessages.length === 0" class="ui-empty home-empty">
        <i class="bi bi-inbox" aria-hidden="true"></i>
        <p class="ui-empty-title">暂无热门留言</p>
        <p class="ui-empty-sub">去校园墙发布第一条动态吧。</p>
      </div>
      <div v-else class="hot-list">
        <router-link
          v-for="message in hotMessages"
          :key="message.id"
          :to="`/wall/message/${message.id}`"
          class="ui-card hot-item"
        >
          <div class="hot-item-head">
            <span class="ui-avatar hot-avatar" aria-hidden="true"><i class="bi bi-person"></i></span>
            <span class="hot-author">匿名同学</span>
            <span class="hot-time">{{ formatTime(message.timestamp) }}</span>
          </div>
          <p class="hot-text">{{ message.text || '（图片/视频动态）' }}</p>
          <div class="hot-stats">
            <span><i class="bi bi-hand-thumbs-up" aria-hidden="true"></i>{{ message.likes || 0 }}</span>
            <span><i class="bi bi-chat" aria-hidden="true"></i>{{ (message.comments && message.comments.length) || 0 }}</span>
          </div>
        </router-link>
      </div>
    </section>

    <!-- 功能特色 -->
    <section class="home-section">
      <div class="home-section-head">
        <h2 class="ui-section-title">功能特色</h2>
        <span class="ui-faint">让校园墙再次伟大</span>
      </div>
      <div class="feature-grid">
        <div class="ui-card feature-card">
          <span class="feature-icon"><i class="bi bi-speedometer2" aria-hidden="true"></i></span>
          <h3>即刻发表</h3>
          <p>只需一步，轻松完成发言！无需等待，快速分享你的心声。</p>
        </div>
        <div class="ui-card feature-card">
          <span class="feature-icon"><i class="bi bi-heart-fill" aria-hidden="true"></i></span>
          <h3>互动交流</h3>
          <p>点赞、评论、分享，与同学们实时互动，畅所欲言。</p>
        </div>
        <div class="ui-card feature-card">
          <span class="feature-icon"><i class="bi bi-cloud-upload" aria-hidden="true"></i></span>
          <h3>多媒体支持</h3>
          <p>支持图片、视频、音频等多种格式，让你的表达更生动。</p>
        </div>
        <div class="ui-card feature-card">
          <span class="feature-icon"><i class="bi bi-shield-check" aria-hidden="true"></i></span>
          <h3>安全可靠</h3>
          <p>完善的管理系统，确保平台安全，营造良好的交流环境。</p>
        </div>
      </div>
    </section>

    <!-- 关于本站 -->
    <section class="home-section">
      <div class="ui-card ui-card--pad about-card">
        <h2 class="ui-section-title">关于本站</h2>
        <p class="about-text">本站由深高园一名学生创建，旨在为同学们提供一个快捷自由表达的平台。</p>
        <div class="about-links">
          <a href="https://github.com/ThomasGan114/-" target="_blank" rel="noopener" class="ui-btn">
            <i class="bi bi-github" aria-hidden="true"></i>
            GitHub
          </a>
          <button
            type="button"
            class="ui-btn contact-btn"
            :class="{ 'is-open': showEmail }"
            :style="contactWidth ? { width: contactWidth } : null"
            :aria-expanded="showEmail ? 'true' : 'false'"
            aria-label="联系站长"
            :title="showEmail ? '再点一下收起' : '点击显示站长邮箱'"
            ref="contactBtn"
            @click="toggleContact"
          >
            <span class="contact-face contact-face-label" ref="contactLabel">
              <i class="bi bi-envelope" aria-hidden="true"></i>
              <span>联系站长</span>
            </span>
            <span class="contact-face contact-face-email" ref="contactEmailEl">
              <i class="bi bi-envelope-open" aria-hidden="true"></i>
              <span>{{ contactEmail }}</span>
            </span>
          </button>
        </div>
      </div>
    </section>

    <!-- 免责声明 -->
    <section class="home-section">
      <div class="ui-card ui-card--pad disclaimer-content">
        <h2 class="ui-section-title disclaimer-title">免责声明</h2>
        <p class="disclaimer-intro">
          欢迎使用本校园墙网站（以下简称“本站”）。为保障平台正常运行并明确各方权利义务，请您在使用前仔细阅读以下免责声明。使用本站即视为您已充分理解并同意本声明全部内容。
        </p>

        <h3>一、平台性质</h3>
        <p>本站仅作为校园信息交流与分享的中立平台，提供匿名或实名发布、浏览、互动等技术服务。本站不对用户发布的任何内容进行实质性审核或背书，也不对内容的真实性、准确性、完整性、合法性承担任何保证或连带责任。</p>

        <h3>二、用户责任</h3>
        <p>用户应对其发布的所有内容（包括但不限于文字、图片、链接、评论等）独立承担全部法律责任。</p>
        <p>用户不得发布违反国家法律法规、公序良俗、校园规章制度的内容，包括但不限于：</p>
        <ul>
          <li>危害国家安全、煽动颠覆国家政权、宣扬恐怖主义、极端主义的信息；</li>
          <li>侮辱、诽谤、造谣、侵犯他人名誉权、肖像权、隐私权、知识产权等合法权益的内容；</li>
          <li>色情、暴力、赌博、毒品、诈骗等违法违规信息；</li>
          <li>涉及人身攻击、恶意举报、散布谣言、扰乱校园秩序的内容。</li>
        </ul>
        <p>因用户发布内容引发的任何纠纷、投诉、诉讼或损失，均由发布者自行承担，本站不承担任何责任。</p>

        <h3>三、内容管理与处理</h3>
        <p>本站有权（但无义务）对涉嫌违规的内容进行删除、屏蔽、限制展示或封禁账号等处理，且无需事先通知。</p>
        <p>本站不对内容删除后的任何后果（包括数据丢失、影响等）承担责任。</p>
        <p>用户发现侵权或违规内容，可通过本站「联系站长」入口反馈，本站将在合理范围内予以处理，但不保证处理结果或时效。</p>

        <h3>四、知识产权与授权</h3>
        <p>用户发布内容即视为授予本站在全球范围内、免费、非独家、可转授权的使用权（包括展示、存储、复制、传播等），用于平台运营及必要的推广。</p>
        <p>用户应保证其发布内容不侵犯第三方知识产权，否则由此产生的全部责任由用户自行承担。</p>

        <h3>五、隐私与匿名</h3>
        <p>本站尽力保护用户隐私，但因技术限制、系统故障、第三方攻击或用户自身操作等原因导致的信息泄露，本站不承担责任。</p>
        <p>匿名发布并不意味着绝对匿名。在配合有权机关依法调查或处理严重违规行为时，本站可能依法提供必要信息。</p>

        <h3>六、服务可用性与免责</h3>
        <p>本站不保证服务的持续、稳定、无中断运行，因系统维护、升级、不可抗力、网络故障等原因导致的服务中断或数据丢失，本站不承担责任。</p>
        <p>本站不对通过本站获取的任何信息、建议、链接等内容的适用性或后果承担责任。用户应自行判断并承担使用风险。</p>
        <p>在法律允许的最大范围内，本站对因使用或无法使用本站服务而产生的任何直接、间接、附带、惩罚性损失不承担责任。</p>

        <h3>七、其他</h3>
        <p>本声明的解释权、修改权归本站所有。本站有权根据法律法规变化或运营需要随时更新本声明，更新后将在本站公示，继续使用即视为接受更新内容。</p>
        <p>本声明未尽事宜，适用中华人民共和国相关法律法规。因本声明或本站服务产生的争议，由本站所在地有管辖权的人民法院管辖。</p>
        <p>如本声明任何条款被认定为无效或不可执行，不影响其他条款的效力。</p>

        <p class="disclaimer-note">
          特别提示：请理性发言、文明互动，共同维护健康的校园交流环境。若您不同意本声明任何内容，请立即停止使用本站服务。
        </p>
      </div>
    </section>

    <!-- 公告弹窗 -->
    <Modal
      :visible="noticeVisible"
      title="公告"
      :show-footer="true"
      max-width="440px"
      @close="noticeVisible = false"
      @update:visible="noticeVisible = $event"
    >
      <p v-if="noticeContent" class="notice-text">{{ noticeContent }}</p>
      <p v-else class="ui-faint">暂无公告</p>
      <template #footer>
        <button type="button" class="ui-btn ui-btn--primary ui-btn--sm" @click="noticeVisible = false">知道了</button>
      </template>
    </Modal>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import dayjs from 'dayjs'
import relativeTime from 'dayjs/plugin/relativeTime'
import 'dayjs/locale/zh-cn'
import api from '../services/api'
import { toast } from '../utils/toast'
import Modal from '../components/Modal.vue'

dayjs.extend(relativeTime)
dayjs.locale('zh-cn')

const runTime = ref({ days: 0, hours: 0, minutes: 0, seconds: 0 })
const hotMessages = ref([])
const loading = ref(true)
const quickText = ref('')
const noticeContent = ref('')
const noticeVisible = ref(false)

let runTimeInterval = null

const updateRunTime = () => {
  // 计时起点（2026-10-04 22:48:39 重置，从零开始）
  const startDate = new Date(2026, 9, 4, 22, 48, 39)
  const now = new Date()
  const diff = now - startDate
  runTime.value.days = Math.floor(diff / (1000 * 60 * 60 * 24))
  runTime.value.hours = Math.floor((diff % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60))
  runTime.value.minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60))
  runTime.value.seconds = Math.floor((diff % (1000 * 60)) / 1000)
}

const loadHotMessages = async () => {
  try {
    const response = await api.getHotMessages()
    if (response.data.success) {
      hotMessages.value = response.data.messages || []
    }
  } catch (error) {
    console.error('加载热门留言失败:', error)
  } finally {
    loading.value = false
  }
}

const handleQuickSubmit = async () => {
  if (!quickText.value.trim()) {
    toast.warning('请输入内容')
    return
  }
  try {
    await api.submitMessage({
      text: quickText.value,
      tags: [],
      filenames: []
    })
    quickText.value = ''
    toast.success('提交成功!')
    loadHotMessages()
  } catch (error) {
    toast.error('提交失败: ' + (error?.message || '未知错误'))
  }
}

const loadNotice = async () => {
  try {
    const response = await api.getNotice()
    if (response.data && response.data.success) {
      const list = (response.data && Array.isArray(response.data.content)) ? response.data.content : []
      const latest = list.length ? list[list.length - 1] : null
      noticeContent.value = (latest && typeof latest.content === 'string') ? latest.content : ''
    }
  } catch (error) {
    console.error('加载公告失败:', error)
  }
}

const showNoticeModal = () => {
  const today = new Date()
  const month = today.getFullYear() + '-' + (today.getMonth() + 1)
  let hasVisited = null
  try {
    hasVisited = localStorage.getItem('hasVisitedWall' + month)
  } catch (error) {
    hasVisited = 'true'
  }
  if (!hasVisited && noticeContent.value) {
    noticeVisible.value = true
    try {
      localStorage.setItem('hasVisitedWall' + month, 'true')
    } catch (error) {
      /* 隐私模式忽略 */
    }
  }
}

const formatTime = (time) => dayjs(time).fromNow()

// 「联系站长」：点一下展开邮箱，再点还原；按钮宽度随文案平滑拉伸
const contactEmail = ref('thomasgan@126.com')
const showEmail = ref(false)
const contactWidth = ref('')
const contactBtn = ref(null)
const contactLabel = ref(null)
const contactEmailEl = ref(null)

const measureContactWidth = () => {
  if (!contactBtn.value || !contactLabel.value || !contactEmailEl.value) return
  const styles = getComputedStyle(contactBtn.value)
  const padding = (parseFloat(styles.paddingLeft) || 0) + (parseFloat(styles.paddingRight) || 0)
  const target = showEmail.value ? contactEmailEl.value : contactLabel.value
  contactWidth.value = `${Math.ceil(target.getBoundingClientRect().width + padding)}px`
}

const toggleContact = () => {
  showEmail.value = !showEmail.value
  measureContactWidth()
}

onMounted(async () => {
  updateRunTime()
  runTimeInterval = setInterval(updateRunTime, 1000)
  loadHotMessages()
  await loadNotice()
  showNoticeModal()

  measureContactWidth()
  window.addEventListener('resize', measureContactWidth)
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(measureContactWidth)
  }
})

onUnmounted(() => {
  if (runTimeInterval) clearInterval(runTimeInterval)
  window.removeEventListener('resize', measureContactWidth)
})
</script>

<style scoped>
/* ============================ Hero ============================ */
.home-hero {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 30px 28px;
  overflow: hidden;
  background:
    radial-gradient(120% 140% at 100% 0%, var(--ui-brand-soft-2) 0%, transparent 55%),
    var(--ui-surface);
}

.hero-main {
  min-width: 0;
}

.hero-title {
  font-size: 30px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.hero-sub {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px;
  margin-top: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--ui-brand-text);
}

.hero-sub span {
  white-space: nowrap;
}

.hero-sub-dot {
  color: var(--ui-ink-3);
  font-weight: 500;
}

.hero-desc {
  margin-top: 10px;
  font-size: 14.5px;
  color: var(--ui-ink-2);
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 18px;
}

.hero-runtime {
  margin-top: 16px;
}

.hero-runtime .ui-badge {
  height: 26px;
  font-variant-numeric: tabular-nums;
  gap: 6px;
}

.hero-mark {
  flex-shrink: 0;
  width: 118px;
  height: 118px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: var(--ui-surface-2);
  border: 1px solid var(--ui-line);
}

.hero-mark img {
  width: 88px;
  height: 88px;
  object-fit: contain;
}

/* ============================ 区块 ============================ */
.home-section {
  margin-top: 30px;
}

.home-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.home-section-head .ui-faint {
  font-size: 12.5px;
}

.home-more {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 13px;
  color: var(--ui-ink-3);
}

.home-more:hover {
  color: var(--ui-brand-text);
}

/* 快速留言 */
.quick-post-input {
  min-height: 86px;
  font-size: 15px;
}

.quick-post-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 12px;
}

.quick-post-actions .ui-faint {
  font-size: 12.5px;
}

/* 热门留言 */
.hot-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.hot-item {
  display: block;
  padding: 14px 16px;
  color: var(--ui-ink);
  transition: border-color var(--ui-transition), background-color var(--ui-transition);
}

.hot-item:hover {
  border-color: var(--ui-line-strong);
  background: var(--ui-surface-2);
}

.hot-item-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.hot-avatar {
  width: 26px;
  height: 26px;
  font-size: 12px;
}

.hot-author {
  font-size: 13px;
  font-weight: 650;
}

.hot-time {
  font-size: 12px;
  color: var(--ui-ink-3);
}

.hot-text {
  font-size: 14.5px;
  line-height: 1.6;
  color: var(--ui-ink);
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.hot-stats {
  display: flex;
  gap: 16px;
  margin-top: 8px;
  color: var(--ui-ink-3);
  font-size: 12.5px;
}

.hot-stats span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.home-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 40px 0;
  color: var(--ui-ink-3);
  font-size: 13.5px;
}

.home-empty {
  padding: 40px 20px;
}

/* 功能特色 */
.feature-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.feature-card {
  padding: 18px;
}

.feature-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 999px;
  background: var(--ui-brand-soft);
  color: var(--ui-brand-text);
  font-size: 19px;
  margin-bottom: 12px;
}

.feature-card h3 {
  font-size: 15px;
  font-weight: 700;
  margin-bottom: 6px;
}

.feature-card p {
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--ui-ink-2);
}

/* 关于 */
.about-text {
  margin-top: 8px;
  font-size: 14px;
  color: var(--ui-ink-2);
  line-height: 1.7;
}

.about-links {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-top: 16px;
}

/* 「联系站长」按钮：点击展开邮箱，宽度随文案平滑拉伸 */
.contact-btn {
  position: relative;
  justify-content: center;
  overflow: hidden;
  white-space: nowrap;
  transition: width 0.42s cubic-bezier(0.4, 0, 0.2, 1),
    background-color var(--ui-transition), border-color var(--ui-transition);
}

.contact-face {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex: none;
  white-space: nowrap;
  transition: opacity 0.28s ease, transform 0.42s cubic-bezier(0.4, 0, 0.2, 1);
}

.contact-face-label {
  opacity: 1;
  transform: translateX(0);
}

.contact-face-email {
  position: absolute;
  left: 50%;
  top: 50%;
  opacity: 0;
  transform: translate(-50%, -50%) translateX(-16px);
}

.contact-btn.is-open .contact-face-label {
  opacity: 0;
  transform: translateX(16px);
}

.contact-btn.is-open .contact-face-email {
  opacity: 1;
  transform: translate(-50%, -50%) translateX(0);
}

/* 免责声明 */
.disclaimer-content {
  font-size: 14px;
  line-height: 1.85;
  color: var(--ui-ink-2);
}

.disclaimer-title {
  margin-bottom: 10px;
  text-align: center;
}

.disclaimer-content h3 {
  margin: 20px 0 6px;
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ui-ink);
}

.disclaimer-content p {
  margin: 0 0 8px;
}

.disclaimer-content ul {
  margin: 0 0 8px;
  padding-left: 20px;
}

.disclaimer-content li {
  margin-bottom: 4px;
}

.disclaimer-intro {
  color: var(--ui-ink-2);
}

.disclaimer-note {
  margin: 20px 0 0 !important;
  padding: 12px 14px;
  border-left: 3px solid var(--ui-brand);
  border-radius: 8px;
  background: var(--ui-brand-soft);
  color: var(--ui-ink) !important;
  font-weight: 500;
}

/* 公告：保留换行，避免长串撑破弹窗 */
.notice-text {
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 14.5px;
  line-height: 1.7;
  color: var(--ui-ink);
}

/* ============================ 响应式 ============================ */
@media (max-width: 1024px) {
  .home-hero {
    padding: 22px 20px;
  }

  .hero-title {
    font-size: 24px;
  }

  .hero-mark {
    width: 86px;
    height: 86px;
  }

  .hero-mark img {
    width: 64px;
    height: 64px;
  }
}

@media (max-width: 640px) {
  .home-hero {
    align-items: flex-start;
    padding: 20px 18px;
  }

  .hero-mark {
    width: 64px;
    height: 64px;
  }

  .hero-mark img {
    width: 46px;
    height: 46px;
  }

  .hero-title {
    font-size: 22px;
  }

  .hero-actions .ui-btn {
    flex: 1 1 0;
    min-width: 0;
    padding: 0 12px;
  }

  .hero-desc {
    font-size: 13.5px;
  }

  .hero-runtime .ui-badge {
    height: auto;
    padding: 5px 10px;
    line-height: 1.4;
    white-space: normal;
  }

  .feature-grid {
    grid-template-columns: 1fr;
  }

  .home-section {
    margin-top: 24px;
  }

  .quick-post-actions {
    flex-direction: column;
    align-items: stretch;
  }

  .quick-post-actions .ui-btn {
    width: 100%;
  }

  .disclaimer-content {
    font-size: 13.5px;
  }
}

@media (max-width: 380px) {
  .hero-mark {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .contact-btn,
  .contact-face {
    transition-duration: 0.01ms;
  }
}
</style>
