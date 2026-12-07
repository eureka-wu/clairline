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
          <span class="btn-label-text login-text login-text-desktop">手机验证码登录</span>
          <span class="btn-label-text login-text login-text-mobile">会员登录</span>
        </button>

        <!-- 2. 航线秒级监控与抢票按钮（桌面抢票专版核心入口，仅登录后显示） -->
        <button
          v-if="authStatus?.is_logged_in"
          type="button"
          class="header-pill-btn patrol-pill"
          :class="{ 'is-patrolling': (patrolState?.running && patrolState?.mode !== 'all') || sniperState?.running }"
          @click="$emit('open-patrol')"
          title="航线秒级监控、自动锁单抢票与 Webhook 通知"
        >
          <span
            class="btn-icon-wrap icon-cyan"
            v-html="ICONS.radar"
            :class="{ 'spin-icon': (patrolState?.running && patrolState?.mode !== 'all') || sniperState?.running }"
          ></span>
          <span class="btn-label-text">{{ headerLabel }}</span>
        </button>

        <!-- 3. 航线管理按钮（公开可见，浏览免登录，新增需登录官方验真） -->
        <button
          type="button"
          class="header-pill-btn route-manage-pill"
          @click="$emit('open-routes')"
          title="查看全国已收录长龙航线、收录规则，并支持官方接口验真添加新航线"
        >
          <span class="btn-icon-wrap icon-slate" v-html="ICONS.plane"></span>
          <span class="btn-label-text">航线管理</span>
        </button>

        <!-- 4. 在线网页端直达入口 -->
        <a
          href="https://cl.nilook.com/"
          target="_blank"
          rel="noopener noreferrer"
          class="header-pill-btn web-edition-pill"
          title="访问在线网页端 (cl.nilook.com) · 手机/电脑浏览器随时免安装查大盘"
        >
          <span class="btn-icon-wrap icon-cyan" v-html="ICONS.globe"></span>
          <span class="btn-label-text web-edition-text">网页端</span>
        </a>

        <!-- 5. 版本与检查更新胶囊（夸克网盘优先 + GitHub 兜底） -->
        <button
          type="button"
          class="header-pill-btn version-pill"
          :class="{ 'has-new-version': updateInfo?.has_update }"
          @click="$emit('open-update')"
          :title="updateInfo?.has_update ? `发现新版本 ${updateInfo.latest_version}，点击下载更新` : '点击检查夸克网盘 / GitHub 是否有新版本'"
        >
          <span class="btn-icon-wrap icon-tag" v-html="ICONS.tag"></span>
          <span class="btn-label-text">
            {{ updateInfo?.has_update ? `新版 ${updateInfo.latest_version}` : (updateInfo?.current_version || 'v2.1.12') }}
          </span>
        </button>

        <!-- 6. GitHub 官方开源仓库链接 -->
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
  </header>
</template>

<script setup>
import { computed } from 'vue';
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
  sniperState: {
    type: Object,
    default: () => ({ running: false, enabled: false, interval_seconds: 5, total_checks: 0 })
  },
  authStatus: {
    type: Object,
    default: () => ({ is_logged_in: false, user_name: '', mobile: '', cert_installed: false })
  },
  updateInfo: {
    type: Object,
    default: () => ({ has_update: false, current_version: 'v2.1.12' })
  }
});

defineEmits(['update:currentTab', 'open-patrol', 'open-full-patrol', 'open-routes', 'open-auth', 'open-update']);

const headerLabel = computed(() => {
  if (props.patrolState?.running && props.patrolState?.mode !== 'all') {
    const { completed, total, percent } = props.patrolState;
    const safeTotal = total > 0 ? total : 30;
    const pct = percent !== undefined && percent !== null ? ` (${percent}%)` : '';
    return `监控中 ${completed}/${safeTotal}${pct}`;
  }
  if (props.sniperState?.running) {
    return `秒级盯盘 (${props.sniperState.interval_seconds || 5}s · ${props.sniperState.total_checks || 0}次)`;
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

.login-text-mobile {
  display: none !important;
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

.full-patrol-pill.is-patrolling {
  border-color: #86efac;
  background: #f0fdf4;
}

.full-patrol-pill.is-patrolling .btn-label-text {
  color: #166534;
  font-weight: 700;
}

/* 航线秒级监控与在线网页端按钮样式 */
.patrol-pill.is-patrolling {
  border-color: #86efac;
  background: #f0fdf4;
}

.patrol-pill.is-patrolling .btn-label-text {
  color: #166534;
  font-weight: 700;
}

.web-edition-pill {
  background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
  border-color: #7dd3fc;
}

.web-edition-pill:hover {
  background: linear-gradient(135deg, #e0f2fe 0%, #bae6fd 100%);
  border-color: #38bdf8;
}

.web-edition-text {
  color: #0369a1 !important;
  font-weight: 700 !important;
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

  /* 移动端顶栏精简保留核心入口，紧凑图标化防溢出 */
  .version-pill,
  .web-edition-pill {
    display: none !important;
  }

  .header-actions {
    gap: 5px !important;
    flex-shrink: 0 !important;
  }

  .header-pill-btn {
    height: 30px !important;
    padding: 0 7px !important;
    font-size: 0.71rem !important;
  }

  .login-text-desktop {
    display: none !important;
  }

  .login-text-mobile {
    display: inline-flex !important;
    font-size: 0.71rem !important;
    white-space: nowrap !important;
  }

  /* 会员胶囊在小屏只保留姓名 */
  .member-pill .member-level-tag,
  .member-pill .member-sub-info {
    display: none !important;
  }

  /* 航线管理与 GitHub 胶囊在小屏仅保留紧凑图标 */
  .route-manage-pill,
  .github-pill {
    width: 30px !important;
    padding: 0 !important;
    justify-content: center !important;
  }

  .route-manage-pill .btn-label-text,
  .github-pill .btn-label-text {
    display: none !important;
  }
}
</style>
