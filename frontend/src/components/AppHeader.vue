<template>
  <header class="app-header">
    <div class="header-inner">
      <!-- 左侧：品牌 Logo 与 Tab 探索模式切换 -->
      <div class="brand-area">
        <div class="brand-logo-card">
          <img :src="loongAirLogo" alt="长龙航空" class="brand-logo-img" />
        </div>
        <div class="brand-title">长龙航线</div>

        <!-- Tab Segmented 切换器 (34px 高度，垂直精准对齐) -->
        <nav class="tab-segmented">
          <button 
            type="button"
            class="tab-btn" 
            :class="{ active: currentTab === 'routes' }"
            @click="$emit('update:currentTab', 'routes')"
          >
            <span class="tab-icon" v-html="ICONS.plane"></span>
            <span>航线探索</span>
          </button>
          <button 
            type="button"
            class="tab-btn" 
            :class="{ active: currentTab === 'map' }"
            @click="$emit('update:currentTab', 'map')"
          >
            <span class="tab-icon" v-html="ICONS.compass"></span>
            <span>地图探索</span>
          </button>
        </nav>
      </div>

      <!-- 右侧：统一高度 32px、统一对齐、统一字号的专业动作胶囊群 -->
      <div class="header-actions">
        <!-- 1. 会员登录态胶囊 (凭据已到期，提示一键续期) -->
        <button 
          v-if="authStatus?.is_expired"
          type="button"
          class="header-pill-btn expired-pill"
          @click="$emit('open-auth')"
          title="长龙会员凭据已到期 (单次有效24h)，点击获取验证码快速续期"
        >
          <span class="btn-icon-wrap" style="color:#d97706;" v-html="ICONS.phone"></span>
          <span class="btn-label-text" style="color:#b45309; font-weight:800;">{{ authStatus.user_name || '会员' }} (已到期·点此续期)</span>
        </button>

        <!-- 1. 会员登录态胶囊 (凭据有效在线) -->
        <button 
          v-else-if="authStatus?.is_logged_in"
          type="button"
          class="header-pill-btn member-pill"
          @click="$emit('open-auth')"
          :title="`凭据有效 · 更新于 ${authStatus.update_time || '刚刚'} (点击可重新同步)`"
        >
          <span class="btn-icon-wrap icon-cyan" v-html="ICONS.memberCard"></span>
          <span class="btn-label-text">{{ authStatus.user_name || '长龙会员' }}</span>
          <span v-if="authStatus.member_level" class="member-level-tag">{{ authStatus.member_level }}</span>
          <span v-else-if="authStatus.mobile" class="member-sub-info">{{ authStatus.mobile }}</span>
        </button>

        <!-- 1. 会员登录态胶囊 (未登录) -->
        <button 
          v-else
          type="button"
          class="header-pill-btn login-pill"
          @click="$emit('open-auth')"
          title="点击通过手机验证码快捷登录长龙会员，解锁机位实时查询"
        >
          <span class="btn-icon-wrap" v-html="ICONS.phone"></span>
          <span class="btn-label-text login-text">手机验证码登录</span>
        </button>

        <!-- 2. 独立全网普查一级入口 + 航线监控按钮 -->
        <button
          v-if="authStatus?.is_logged_in"
          type="button"
          class="header-pill-btn full-patrol-pill"
          :class="{ 'is-patrolling': patrolState?.running && patrolState?.mode === 'all' }"
          @click="$emit('open-full-patrol')"
          title="一键扫描全国直飞航线未来 30 天放票日历"
        >
          <span
            class="btn-icon-wrap icon-cyan"
            v-html="ICONS.radar"
            :class="{ 'spin-icon': patrolState?.running && patrolState?.mode === 'all' }"
          ></span>
          <span class="btn-label-text">{{ fullPatrolLabel }}</span>
        </button>

        <button 
          v-if="authStatus?.is_logged_in" type="button" 
          class="header-pill-btn patrol-pill"
          :class="{ 'is-patrolling': patrolState?.running && patrolState?.mode !== 'all' }"
          @click="$emit('open-patrol')"
          title="航线监控与放票提醒"
        >
          <span 
            class="btn-icon-wrap icon-slate" 
            v-html="ICONS.radar" 
            :class="{ 'spin-icon': patrolState?.running && patrolState?.mode !== 'all' }"
          ></span>
          <span class="btn-label-text">{{ headerLabel }}</span>
        </button>

        <!-- 2.5 航线管理按钮（公开可见，浏览免登录，增删需登录官方验真） -->
        <button
          type="button"
          class="header-pill-btn route-manage-pill"
          @click="$emit('open-routes')"
          title="查看全国已收录长龙航线、收录规则，并支持官方接口验真添加新航线"
        >
          <span class="btn-icon-wrap icon-slate" v-html="ICONS.plane"></span>
          <span class="btn-label-text">航线管理</span>
        </button>

        <!-- 3. 查看独立抢票桌面专版引导按钮 -->
        <button
          type="button"
          class="header-pill-btn grab-edition-pill"
          @click="showGrabModal = true"
          title="查看并下载长龙畅飞助手 · 本地极速抢票桌面版本"
        >
          <span class="btn-icon-wrap icon-amber" v-html="ICONS.zap"></span>
          <span class="btn-label-text grab-edition-text">查看抢票版本</span>
        </button>

        <!-- 4. GitHub 官方开源仓库链接 -->
        <a 
          href="https://github.com/eureka-wu/clairline" 
          target="_blank" 
          rel="noopener noreferrer"
          class="header-pill-btn github-pill"
          title="访问 GitHub 官方开源仓库 (eureka-wu/clairline)"
        >
          <span class="btn-icon-wrap icon-dark" v-html="ICONS.github"></span>
          <span class="btn-label-text">GitHub</span>
        </a>
      </div>
    </div>

    <!-- 独立抢票桌面版本说明与下载引导弹窗 (纯前端静态指引，主分支零抢票逻辑) -->
    <Teleport to="body">
      <div v-if="showGrabModal" class="grab-modal-overlay" @click.self="showGrabModal = false">
        <div class="grab-modal-card">
          <div class="grab-modal-head">
            <div class="grab-head-left">
              <span class="grab-head-badge" v-html="ICONS.zap"></span>
              <div>
                <div class="grab-head-title">长龙畅飞助手 · 极速抢票桌面版</div>
                <div class="grab-head-sub">纯本地单机 · 免安装绿色运行</div>
              </div>
            </div>
            <button type="button" class="grab-close-btn" @click="showGrabModal = false" v-html="ICONS.close"></button>
          </div>

          <div class="grab-feature-list">
            <div class="grab-feature-item">
              <span class="feat-icon" v-html="ICONS.clock"></span>
              <div>
                <div class="feat-title">10:00 滚动放票卡点</div>
                <div class="feat-desc">未开闸零发包蹲守，到点准时冲刺</div>
              </div>
            </div>
            <div class="grab-feature-item">
              <span class="feat-icon" v-html="ICONS.zap"></span>
              <div>
                <div class="feat-title">跳过日历 · 0.2s 自动占座</div>
                <div class="feat-desc">直查底层余票，命中自动锁单出码</div>
              </div>
            </div>
            <div class="grab-feature-item">
              <span class="feat-icon" v-html="ICONS.rocket"></span>
              <div>
                <div class="feat-title">多平台 Webhook 推送</div>
                <div class="feat-desc">支持企微、飞书、钉钉、Bark 实时通知</div>
              </div>
            </div>
            <div class="grab-feature-item">
              <span class="feat-icon" v-html="ICONS.shield"></span>
              <div>
                <div class="feat-title">纯本地私有 · 防限流</div>
                <div class="feat-desc">凭据仅存本地电脑，内置休眠与频控保护</div>
              </div>
            </div>
          </div>

          <div class="grab-modal-actions">
            <a
              href="https://pan.quark.cn/s/bb609cfbd1a8"
              target="_blank"
              rel="noopener noreferrer"
              class="btn-quark-primary"
            >
              <span class="dl-icon" v-html="ICONS.rocket"></span>
              <span>前往夸克网盘下载</span>
            </a>

            <div class="grab-platform-note">当前支持 Windows / macOS (M芯片) 电脑端</div>
          </div>
        </div>
      </div>
    </Teleport>
  </header>
</template>

<script setup>
import { ref, computed } from 'vue';
import { ICONS } from '../data/icons.js';
import loongAirLogo from '../assets/loongair-logo.png';

const props = defineProps({
  currentTab: {
    type: String,
    default: 'routes'
  },
  patrolState: {
    type: Object,
    default: () => ({ running: false, mode: 'idle', completed: 0, total: 0 })
  },
  authStatus: {
    type: Object,
    default: () => ({ is_logged_in: false, user_name: '', mobile: '', cert_installed: false })
  },
  updateInfo: {
    type: Object,
    default: () => ({ has_update: false, current_version: 'v2.1.3' })
  }
});

defineEmits(['update:currentTab', 'open-patrol', 'open-full-patrol', 'open-routes', 'open-auth', 'open-update']);

const showGrabModal = ref(false);

const fullPatrolLabel = computed(() => {
  if (props.patrolState?.running && props.patrolState?.mode === 'all') {
    const { completed, total, percent } = props.patrolState;
    const safeTotal = total > 0 ? total : 397;
    const pct = percent !== undefined && percent !== null ? ` (${percent}%)` : '';
    return `普查中 ${completed}/${safeTotal}${pct}`;
  }
  return '全网普查';
});

const headerLabel = computed(() => {
  if (props.patrolState?.running && props.patrolState?.mode !== 'all') {
    const { completed, total, percent } = props.patrolState;
    const safeTotal = total > 0 ? total : 30;
    const pct = percent !== undefined && percent !== null ? ` (${percent}%)` : '';
    return `巡检中 ${completed}/${safeTotal}${pct}`;
  }
  return '航线监控';
});
</script>

<style scoped>
/* 顶部 Header 主骨架 */
.app-header {
  position: sticky;
  top: 0;
  z-index: 100;
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  border-bottom: 1px solid #e2e8f0;
  height: 56px;
  box-sizing: border-box;
}

.header-inner {
  max-width: 1280px;
  height: 100%;
  margin: 0 auto;
  padding: 0 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

/* 左侧品牌区 */
.brand-area {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-logo-card {
  width: 32px;
  height: 32px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 2px;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
  flex-shrink: 0;
}

.brand-logo-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  border-radius: 6px;
  display: block;
}

.brand-title {
  font-size: 1.12rem;
  font-weight: 800;
  color: #0f172a;
  letter-spacing: -0.01em;
  margin-right: 4px;
  white-space: nowrap;
}

/* Tab Segmented 切换器 */
.tab-segmented {
  display: inline-flex;
  align-items: center;
  background: #f1f5f9;
  height: 34px;
  padding: 2px;
  border-radius: 17px;
  box-sizing: border-box;
  gap: 2px;
}

.tab-btn {
  height: 30px;
  border: none;
  background: transparent;
  padding: 0 14px;
  border-radius: 15px;
  font-size: 0.8rem;
  font-weight: 600;
  color: #64748b;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: all 0.18s ease;
  white-space: nowrap;
}

.tab-btn.active {
  background: #ffffff;
  color: #0284c7;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
}

.tab-icon {
  width: 14px;
  height: 14px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

/* ========================================================
   右侧动作胶囊群：统一标准规范
   - 统一高度：32px
   - 统一圆角：8px
   - 统一边框：1px solid #e2e8f0
   - 统一图标：14x14px 居中
   - 统一文字：font-size: 0.76rem, font-weight: 600
======================================================== */
.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.header-pill-btn {
  height: 32px;
  padding: 0 10px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  box-sizing: border-box;
  cursor: pointer;
  text-decoration: none;
  transition: all 0.15s ease;
  white-space: nowrap;
  outline: none;
}

.header-pill-btn:hover {
  background: #f8fafc;
  border-color: #cbd5e1;
  transform: translateY(-1px);
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.05);
}

.header-pill-btn:active {
  transform: translateY(0);
}

/* 统一图标包裹器 */
.btn-icon-wrap {
  width: 14px;
  height: 14px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  line-height: 1;
}

.btn-icon-wrap :deep(svg) {
  width: 14px;
  height: 14px;
  display: block;
}

.icon-cyan {
  color: #0284c7;
}

.icon-slate {
  color: #475569;
}

.icon-tag {
  color: #64748b;
}

.icon-dark {
  color: #1e293b;
}

.icon-amber {
  color: #0284c7;
}

.grab-edition-pill {
  background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
  border-color: #7dd3fc;
}
.grab-edition-pill:hover {
  background: linear-gradient(135deg, #e0f2fe 0%, #bae6fd 100%);
  border-color: #38bdf8;
}
.grab-edition-text {
  color: #0369a1 !important;
  font-weight: 700 !important;
}

/* 抢票专版介绍与下载引导模态框 */
.grab-modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 2000;
  background: rgba(15, 23, 42, 0.55);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 18px;
}

.grab-modal-card {
  width: 100%;
  max-width: 460px;
  background: #ffffff;
  border-radius: 16px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 22px 48px rgba(15, 23, 42, 0.2);
  padding: 20px 22px;
  box-sizing: border-box;
  animation: grabPopIn 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}

@keyframes grabPopIn {
  from { opacity: 0; transform: translateY(8px) scale(0.97); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}

.grab-modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid #f1f5f9;
}

.grab-head-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.grab-head-badge {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.grab-head-title {
  font-size: 0.98rem;
  font-weight: 800;
  color: #0f172a;
}

.grab-head-sub {
  font-size: 0.74rem;
  color: #64748b;
  margin-top: 2px;
}

.grab-close-btn {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: none;
  background: #f1f5f9;
  color: #64748b;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
}
.grab-close-btn:hover {
  background: #e2e8f0;
  color: #0f172a;
}

.grab-feature-list {
  display: flex;
  flex-direction: column;
  gap: 11px;
  padding: 16px 0;
}

.grab-feature-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 9px 11px;
  border-radius: 10px;
  background: #f8fafc;
  border: 1px solid #f1f5f9;
}

.feat-icon {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: #e0f2fe;
  color: #0284c7;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.feat-title {
  font-size: 0.82rem;
  font-weight: 700;
  color: #0f172a;
}

.feat-desc {
  font-size: 0.73rem;
  color: #64748b;
  margin-top: 2px;
  line-height: 1.4;
}

.grab-modal-actions {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding-top: 4px;
}

.btn-quark-primary {
  width: 100%;
  height: 42px;
  border-radius: 10px;
  background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
  color: #ffffff;
  font-size: 0.88rem;
  font-weight: 800;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  box-shadow: 0 6px 16px rgba(2, 132, 199, 0.28);
  transition: all 0.18s ease;
}
.btn-quark-primary:hover {
  transform: translateY(-1px);
  box-shadow: 0 10px 22px rgba(2, 132, 199, 0.36);
  filter: brightness(1.04);
}

.dl-icon {
  display: inline-flex;
  align-items: center;
}

.grab-platform-note {
  font-size: 0.74rem;
  font-weight: 500;
  color: #64748b;
  line-height: 1.2;
}

/* 统一文字基线与字体 */
.btn-label-text {
  font-size: 0.76rem;
  font-weight: 600;
  color: #334155;
  line-height: 1;
  display: inline-flex;
  align-items: center;
}

/* 会员级别内嵌徽标 */
.member-level-tag {
  font-size: 0.68rem;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 4px;
  background: #eff6ff;
  color: #2563eb;
  line-height: 1;
  margin-left: 2px;
}

.member-sub-info {
  font-size: 0.7rem;
  color: #94a3b8;
  margin-left: 2px;
}

/* 凭据到期续期按钮 */
.expired-pill {
  background: #fef3c7;
  border-color: #fde68a;
  color: #b45309;
}
.expired-pill:hover {
  background: #fde68a;
  border-color: #fcd34d;
  box-shadow: 0 2px 6px rgba(245, 158, 11, 0.25);
}

/* 未登录时的渐变同步按钮 */
.login-pill {
  background: linear-gradient(135deg, #0284c7, #0369a1);
  border-color: transparent;
  color: #ffffff;
}

.login-pill .btn-icon-wrap {
  color: #ffffff;
}

.login-pill .login-text {
  color: #ffffff;
}

.login-pill:hover {
  background: linear-gradient(135deg, #0369a1, #075985);
  border-color: transparent;
  box-shadow: 0 2px 6px rgba(2, 132, 199, 0.35);
}

/* 全网普查按钮样式与巡检执行中脉冲高亮 */
.full-patrol-pill {
  border-color: #bae6fd;
  background: #f0f9ff;
}

.full-patrol-pill .btn-label-text {
  color: #0369a1;
  font-weight: 700;
}

.full-patrol-pill:hover {
  background: #e0f2fe;
  border-color: #7dd3fc;
}

.full-patrol-pill.is-patrolling,
.patrol-pill.is-patrolling {
  border-color: #86efac;
  background: #f0fdf4;
}

.full-patrol-pill.is-patrolling .btn-label-text,
.patrol-pill.is-patrolling .btn-label-text {
  color: #166534;
  font-weight: 700;
}

.spin-icon {
  animation: spinIcon 1.2s linear infinite;
  transform-origin: center center;
}

@keyframes spinIcon {
  100% { transform: rotate(360deg); }
}

/* 发现新版本时的柔和醒目高亮 */
.version-pill.has-new-version {
  border-color: #86efac;
  background: #f0fdf4;
}

.version-pill.has-new-version .btn-label-text {
  color: #166534;
  font-weight: 700;
}

.version-pill.has-new-version .icon-tag {
  color: #10b981;
}

/* 移动端专属自适应导航 */
@media (max-width: 768px) {
  .app-header {
    width: 100% !important;
    max-width: 100vw !important;
    box-sizing: border-box !important;
    overflow: hidden !important;
  }

  .header-inner {
    padding: 0 8px !important;
    height: 48px !important;
    width: 100% !important;
    max-width: 100vw !important;
    box-sizing: border-box !important;
    gap: 6px !important;
  }

  .brand-title {
    display: none !important;
  }

  .brand-area {
    gap: 6px !important;
    min-width: 0 !important;
    flex-shrink: 1 !important;
  }

  .brand-logo-card {
    width: 28px !important;
    height: 28px !important;
    flex-shrink: 0 !important;
  }

  .tab-segmented {
    height: 30px !important;
  }

  .tab-btn {
    height: 26px !important;
    padding: 0 7px !important;
    font-size: 0.72rem !important;
    gap: 3px !important;
  }

  /* 隐藏 GitHub 外链与版本号以彻底释放横向空间，绝不撑开屏幕 */
  .github-pill,
  .version-pill {
    display: none !important;
  }

  .header-actions {
    gap: 4px !important;
    flex-shrink: 0 !important;
  }

  .header-pill-btn {
    height: 30px !important;
    padding: 0 6px !important;
    font-size: 0.71rem !important;
  }

  .login-pill .btn-label-text {
    font-size: 0.71rem !important;
    white-space: nowrap !important;
  }

  /* 会员胶囊在小屏只保留姓名 */
  .member-pill .member-level-tag,
  .member-pill .member-sub-info {
    display: none !important;
  }

  /* 巡检与航线管理胶囊在小屏仅保留图标 */
  .patrol-pill .btn-label-text,
  .route-manage-pill .btn-label-text {
    display: none !important;
  }

  .grab-edition-pill .btn-label-text {
    font-size: 0.7rem !important;
  }
}
</style>
