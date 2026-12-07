<template>
  <!-- 桌面端右下角轻悬浮模块（网页端引导查看并下载抢票桌面专版） -->
  <div class="grab-promo-desktop" :class="{ 'is-collapsed': collapsed }">
    <div
      v-if="!collapsed"
      class="grab-float-card"
      role="button"
      tabindex="0"
      title="点击查看并下载长龙畅飞助手 · 本地极速抢票桌面版"
      @click="showGrabModal = true"
      @keydown.enter="showGrabModal = true"
    >
      <button
        type="button"
        class="grab-float-dismiss"
        title="收起为小图标"
        @click.stop="collapsed = true"
      >
        <span v-html="ICONS.close"></span>
      </button>
      <div class="grab-float-badge" v-html="ICONS.zap"></div>
      <div class="grab-float-body">
        <div class="grab-float-title">抢票桌面版</div>
        <div class="grab-float-sub">10:00 卡点 · 0.2s 锁单</div>
      </div>
      <span class="grab-float-arrow" v-html="ICONS.arrowRight"></span>
    </div>

    <button
      v-else
      type="button"
      class="grab-float-mini"
      title="查看并下载长龙畅飞助手 · 本地极速抢票桌面版"
      @click="showGrabModal = true"
    >
      <span class="grab-mini-icon" v-html="ICONS.zap"></span>
    </button>
  </div>

  <!-- 移动端右侧贴边竖排书签耳（不遮挡航线卡片内容，竖排显示「抢票桌面版」） -->
  <button
    type="button"
    class="grab-promo-mobile-tab"
    title="查看并下载长龙畅飞助手 · 极速抢票桌面版"
    @click="showGrabModal = true"
  >
    <span class="grab-mobile-icon" v-html="ICONS.zap"></span>
    <span class="grab-mobile-vertical-text">抢票桌面版</span>
  </button>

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
</template>

<script setup>
import { ref } from 'vue';
import { ICONS } from '../data/icons.js';

const showGrabModal = ref(false);
const collapsed = ref(false);
</script>

<style scoped>
/* ==================== 桌面端右下角轻量悬浮入口 ==================== */
.grab-promo-desktop {
  position: fixed;
  right: 22px;
  bottom: 24px;
  z-index: 120;
}

.grab-float-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px 10px 11px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  border: 1px solid #bae6fd;
  box-shadow: 0 10px 28px rgba(2, 132, 199, 0.16), 0 2px 6px rgba(15, 23, 42, 0.06);
  cursor: pointer;
  user-select: none;
  transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}

.grab-float-card:hover {
  transform: translateY(-2px);
  border-color: #38bdf8;
  box-shadow: 0 14px 32px rgba(2, 132, 199, 0.24), 0 4px 10px rgba(15, 23, 42, 0.08);
}

.grab-float-dismiss {
  position: absolute;
  top: -7px;
  right: -7px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  border: 1px solid #e2e8f0;
  background: #ffffff;
  color: #94a3b8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  padding: 0;
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.1);
  transition: all 0.15s ease;
}

.grab-float-dismiss :deep(svg) {
  width: 11px;
  height: 11px;
  display: block;
}

.grab-float-dismiss:hover {
  background: #f1f5f9;
  color: #334155;
  border-color: #cbd5e1;
}

.grab-float-badge {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  box-shadow: 0 4px 10px rgba(2, 132, 199, 0.28);
}

.grab-float-badge :deep(svg) {
  width: 17px;
  height: 17px;
  display: block;
}

.grab-float-body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding-right: 2px;
}

.grab-float-title {
  font-size: 0.84rem;
  font-weight: 800;
  color: #0f172a;
  line-height: 1.2;
}

.grab-float-sub {
  font-size: 0.71rem;
  font-weight: 600;
  color: #0369a1;
  line-height: 1.2;
}

.grab-float-arrow {
  width: 14px;
  height: 14px;
  color: #0284c7;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: transform 0.18s ease;
}

.grab-float-card:hover .grab-float-arrow {
  transform: translateX(2px);
}

.grab-float-mini {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: 1px solid #bae6fd;
  background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 8px 22px rgba(2, 132, 199, 0.34);
  transition: all 0.2s ease;
}

.grab-float-mini:hover {
  transform: translateY(-2px) scale(1.05);
  box-shadow: 0 12px 26px rgba(2, 132, 199, 0.42);
}

.grab-mini-icon :deep(svg) {
  width: 19px;
  height: 19px;
  display: block;
}

/* ==================== 移动端贴右边缘竖排书签耳 ==================== */
.grab-promo-mobile-tab {
  display: none;
}

@media (max-width: 768px) {
  .grab-promo-desktop {
    display: none !important;
  }

  .grab-promo-mobile-tab {
    position: fixed;
    right: 0;
    bottom: 92px;
    z-index: 120;
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 5px;
    width: 30px;
    padding: 9px 0 10px;
    border-radius: 10px 0 0 10px;
    border: 1px solid #7dd3fc;
    border-right: none;
    background: linear-gradient(180deg, rgba(240, 249, 255, 0.96) 0%, rgba(224, 242, 254, 0.96) 100%);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    color: #0369a1;
    box-shadow: -3px 4px 14px rgba(2, 132, 199, 0.18);
    cursor: pointer;
    user-select: none;
    -webkit-tap-highlight-color: transparent;
    transition: transform 0.15s ease;
  }

  .grab-promo-mobile-tab:active {
    transform: scale(0.96);
  }

  .grab-mobile-icon {
    width: 13px;
    height: 13px;
    color: #0284c7;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }

  .grab-mobile-icon :deep(svg) {
    width: 13px;
    height: 13px;
    display: block;
  }

  .grab-mobile-vertical-text {
    writing-mode: vertical-rl;
    text-orientation: upright;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 1.5px;
    line-height: 1;
    color: #0369a1;
  }
}

/* ==================== 抢票专版介绍与下载引导模态框 ==================== */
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
  max-height: 90vh;
  overflow-y: auto;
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
  flex-shrink: 0;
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
</style>
