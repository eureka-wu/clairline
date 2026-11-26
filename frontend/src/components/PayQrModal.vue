<template>
  <div v-if="visible" class="modal-overlay" @click.self="$emit('close')">
    <div class="pay-modal-card">
      <!-- 头部 -->
      <div class="pay-modal-header">
        <div class="pay-header-title">
          <span class="header-icon">🎟️</span>
          <span>机位已成功锁定 · 扫码支付</span>
        </div>
        <button type="button" class="btn-pay-close" @click="$emit('close')">&times;</button>
      </div>

      <!-- 订单信息卡 -->
      <div class="pay-order-summary">
        <div class="order-main-row">
          <div class="route-flight-info">
            <span class="order-cities">{{ order.fromCity }} ➔ {{ order.toCity }}</span>
            <span class="order-flight-no">{{ order.flightNum }}</span>
          </div>
          <div class="order-amount-box">
            <span class="amount-label">待付总额:</span>
            <span class="amount-value">¥{{ displayAmount }}</span>
          </div>
        </div>

        <div class="order-detail-grid">
          <div class="detail-item">
            <span class="detail-k">出行时间:</span>
            <span class="detail-v">{{ order.departureTime || order.flightDate || '待定' }}</span>
          </div>
          <div class="detail-item">
            <span class="detail-k">乘机人:</span>
            <span class="detail-v">{{ order.passengerName || '会员本人' }}</span>
          </div>
          <div class="detail-item full-width">
            <span class="detail-k">长龙订单号:</span>
            <span class="detail-v order-id-text">{{ order.orderId }}</span>
            <button type="button" class="btn-copy-id" @click="copyOrderId">复制</button>
          </div>
        </div>

        <!-- 30分钟锁单倒计时警告 -->
        <div class="order-timer-banner">
          <span class="timer-dot"></span>
          <span>长龙官方机位保留中，请在 <strong>{{ timerDisplay }}</strong> 内完成付款，超时将自动释放！</span>
        </div>
      </div>

      <!-- 支付方式切换 Segmented Tabs -->
      <div class="pay-tabs-wrap">
        <button 
          type="button" 
          class="pay-tab-btn" 
          :class="{ active: payChannel === 'wechat' }"
          @click="payChannel = 'wechat'"
        >
          <span class="pay-logo-wx">微</span>
          <span>微信扫码直接付</span>
        </button>
        <button 
          v-if="alipayQr"
          type="button" 
          class="pay-tab-btn" 
          :class="{ active: payChannel === 'alipay' }"
          @click="payChannel = 'alipay'"
        >
          <span class="pay-logo-ali">支</span>
          <span>支付宝扫码付</span>
        </button>
      </div>

      <!-- 二维码展示区 -->
      <div class="pay-qr-container">
        <!-- 微信二维码 -->
        <div v-show="payChannel === 'wechat'" class="qr-content-pane">
          <div v-if="loading" class="qr-loading-box">
            <div class="qr-spinner"></div>
            <span>正在生成长龙官方微信付款码...</span>
          </div>
          <div v-else-if="wechatQr" class="qr-image-wrapper">
            <img :src="wechatQr" alt="微信付款二维码" class="qr-image" />
            <div class="qr-scan-tips">
              <span class="tips-icon">💬</span>
              <span>请使用<strong>手机微信扫一扫</strong>直接完成订单支付</span>
            </div>
          </div>
        </div>

        <!-- 支付宝二维码 -->
        <div v-show="payChannel === 'alipay'" class="qr-content-pane">
          <div v-if="loading" class="qr-loading-box">
            <div class="qr-spinner"></div>
            <span>正在请求长龙支付宝收银台...</span>
          </div>
          <div v-else-if="alipayQr" class="qr-image-wrapper">
            <img :src="alipayQr" alt="支付宝付款二维码" class="qr-image" />
            <div class="qr-scan-tips">
              <span class="tips-icon">📱</span>
              <span>请使用<strong>手机支付宝</strong>扫一扫直接付款</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 底部辅助按钮 -->
      <div class="pay-modal-footer">
        <div class="footer-hint">
          * 提示：支付成功后可在长龙航空小程序「我的订单」查看客票凭证；如暂不出行可点击下方取消释放机位
        </div>
        <div style="display:flex; gap:10px; width:100%;">
          <button
            type="button"
            class="btn-cancel-order"
            :disabled="cancelling"
            @click="handleCancelOrder"
          >
            {{ cancelling ? '取消中...' : '取消占座释放' }}
          </button>
          <button type="button" class="btn-done-pay" style="flex:1;" @click="$emit('close')">
            完成 / 关闭
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue';
import { fetchOrderPayInfo, cancelLockedOrder } from '../api/patrol.js';

const props = defineProps({
  visible: Boolean,
  order: {
    type: Object,
    default: () => ({})
  }
});

const emit = defineEmits(['close', 'cancelled']);

const payChannel = ref('wechat');
const alipayQr = ref('');
const wechatQr = ref('');
const fetchedAmount = ref(null);
const loading = ref(false);
const cancelling = ref(false);

// 默认 30 分钟官方锁单保留倒计时
const remainingSeconds = ref(30 * 60);
let timer = null;

const displayAmount = computed(() => {
  const val = fetchedAmount.value ?? props.order?.payInfo?.totalAmount ?? props.order?.amount;
  if (val !== undefined && val !== null && val !== '') {
    const num = Number(val);
    if (!Number.isNaN(num)) return num.toFixed(2);
    return String(val);
  }
  return '--';
});

const timerDisplay = computed(() => {
  const m = Math.floor(remainingSeconds.value / 60);
  const s = remainingSeconds.value % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
});

function startCountdown(initSeconds = 30 * 60) {
  stopCountdown();
  remainingSeconds.value = initSeconds > 0 ? initSeconds : 30 * 60;
  timer = setInterval(() => {
    if (remainingSeconds.value > 0) {
      remainingSeconds.value--;
    } else {
      stopCountdown();
    }
  }, 1000);
}

function stopCountdown() {
  if (timer) {
    clearInterval(timer);
    timer = null;
  }
}

watch(() => props.visible, (val) => {
  if (val) {
    payChannel.value = 'wechat';
    startCountdown(props.order?.payInfo?.remainSeconds || 30 * 60);
    loadPayInfo();
  } else {
    stopCountdown();
  }
});

watch(() => props.order, () => {
  if (props.visible) {
    loadPayInfo();
  }
}, { deep: true });

async function loadPayInfo() {
  if (!props.order || !props.order.orderId) return;
  fetchedAmount.value = null;

  // 若传入的 order 已自带 payInfo
  if (props.order.payInfo && props.order.payInfo.wechat_qr) {
    alipayQr.value = props.order.payInfo.alipay_qr || '';
    wechatQr.value = props.order.payInfo.wechat_qr || '';
    if (props.order.payInfo.totalAmount) fetchedAmount.value = props.order.payInfo.totalAmount;
    if (props.order.payInfo.remainSeconds) startCountdown(props.order.payInfo.remainSeconds);
    payChannel.value = 'wechat';
    return;
  }

  // 否则通过鉴权 API 动态请求实时原生二维码与应付总额
  loading.value = true;
  try {
    const data = await fetchOrderPayInfo(props.order.orderId);
    if (data.ok && data.payInfo) {
      alipayQr.value = data.payInfo.alipay_qr || '';
      wechatQr.value = data.payInfo.wechat_qr || '';
      if (data.payInfo.totalAmount) fetchedAmount.value = data.payInfo.totalAmount;
      if (data.payInfo.remainSeconds) startCountdown(data.payInfo.remainSeconds);
      payChannel.value = 'wechat';
    }
  } catch (err) {
    console.error('获取支付二维码异常:', err);
  } finally {
    loading.value = false;
  }
}

async function handleCancelOrder() {
  if (!props.order || !props.order.orderId) return;
  if (!confirm(`确定取消订单 ${props.order.orderId} 并立即释放锁定的机位吗？`)) return;
  cancelling.value = true;
  try {
    const res = await cancelLockedOrder(props.order.orderId, props.order.fromCity || '', props.order.toCity || '');
    if (res.ok) {
      alert('订单已取消，机位与畅飞卡额度已立即释放！');
      emit('cancelled', props.order);
      emit('close');
    } else {
      alert('取消提示: ' + (res.errorMsg || res.error || '未能取消订单'));
    }
  } catch (err) {
    alert('取消异常: ' + err.message);
  } finally {
    cancelling.value = false;
  }
}

function copyOrderId() {
  if (!props.order || !props.order.orderId) return;
  navigator.clipboard.writeText(props.order.orderId).then(() => {
    alert(`订单号 ${props.order.orderId} 已复制到剪贴板！`);
  });
}

onMounted(() => {
  if (props.visible) {
    startCountdown();
    loadPayInfo();
  }
});

onUnmounted(() => {
  stopCountdown();
});
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.75);
  backdrop-filter: blur(8px);
  z-index: 99999;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  animation: fadeIn 0.2s ease;
}

.pay-modal-card {
  width: 100%;
  max-width: 460px;
  background: #ffffff;
  border-radius: 20px;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.pay-modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 24px;
  border-bottom: 1px solid #f1f5f9;
  background: #f8fafc;
}

.pay-header-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 1.05rem;
  font-weight: 700;
  color: #0f172a;
}

.header-icon {
  font-size: 1.2rem;
}

.btn-pay-close {
  background: transparent;
  border: none;
  font-size: 1.5rem;
  color: #94a3b8;
  cursor: pointer;
  line-height: 1;
}

.btn-pay-close:hover {
  color: #334155;
}

.pay-order-summary {
  padding: 20px 24px 16px;
  background: #ffffff;
}

.order-main-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
}

.order-cities {
  font-size: 1.25rem;
  font-weight: 800;
  color: #0284c7;
}

.order-flight-no {
  margin-left: 8px;
  background: #e0f2fe;
  color: #0369a1;
  font-size: 0.8rem;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 6px;
}

.order-amount-box {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.amount-label {
  font-size: 0.82rem;
  color: #64748b;
}

.amount-value {
  font-size: 1.35rem;
  font-weight: 800;
  color: #e11d48;
}

.order-detail-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  background: #f8fafc;
  padding: 12px 14px;
  border-radius: 12px;
  font-size: 0.84rem;
}

.detail-item {
  display: flex;
  align-items: center;
  gap: 6px;
}

.detail-item.full-width {
  grid-column: span 2;
}

.detail-k {
  color: #64748b;
  font-size: 0.78rem;
}

.detail-v {
  color: #1e293b;
  font-weight: 600;
}

.order-id-text {
  font-family: monospace;
  color: #0369a1;
  background: #f0f9ff;
  padding: 2px 6px;
  border-radius: 4px;
}

.btn-copy-id {
  background: transparent;
  border: 1px solid #cbd5e1;
  color: #475569;
  font-size: 0.72rem;
  padding: 1px 6px;
  border-radius: 4px;
  cursor: pointer;
  margin-left: 4px;
}

.btn-copy-id:hover {
  background: #f1f5f9;
}

.order-timer-banner {
  margin-top: 12px;
  display: flex;
  align-items: center;
  gap: 6px;
  background: #fff1f2;
  border: 1px solid #fecdd3;
  color: #be123c;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 0.78rem;
}

.timer-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #e11d48;
  animation: pulse 1.5s infinite;
}

.pay-tabs-wrap {
  display: flex;
  gap: 8px;
  padding: 0 24px;
  margin-top: 4px;
}

.pay-tab-btn {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 10px;
  border-radius: 10px;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #475569;
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.pay-tab-btn.active {
  background: #f0fdf4;
  border-color: #22c55e;
  color: #15803d;
  box-shadow: 0 2px 4px rgba(34, 197, 94, 0.12);
}

.pay-logo-ali {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 4px;
  background: #0284c7;
  color: #ffffff;
  font-size: 0.75rem;
  font-weight: 800;
}

.pay-logo-wx {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 4px;
  background: #16a34a;
  color: #ffffff;
  font-size: 0.75rem;
  font-weight: 800;
}

.pay-qr-container {
  padding: 16px 24px;
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 240px;
}

.qr-image-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.qr-image {
  width: 190px;
  height: 190px;
  border: 4px solid #f8fafc;
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.qr-scan-tips {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.82rem;
  color: #475569;
}

.qr-loading-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  color: #64748b;
  font-size: 0.86rem;
}

.qr-spinner {
  width: 32px;
  height: 32px;
  border: 3px solid #e2e8f0;
  border-top-color: #0284c7;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.pay-modal-footer {
  padding: 14px 24px 20px;
  border-top: 1px solid #f1f5f9;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.footer-hint {
  font-size: 0.74rem;
  color: #94a3b8;
  text-align: center;
}

.btn-cancel-order {
  padding: 11px 16px;
  background: #fff1f2;
  color: #e11d48;
  border: 1px solid #fecdd3;
  border-radius: 10px;
  font-weight: 700;
  font-size: 0.88rem;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}

.btn-cancel-order:hover:not(:disabled) {
  background: #ffe4e6;
}

.btn-cancel-order:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-done-pay {
  width: 100%;
  padding: 11px;
  background: #0284c7;
  color: #ffffff;
  border: none;
  border-radius: 10px;
  font-weight: 700;
  font-size: 0.95rem;
  cursor: pointer;
  transition: background 0.2s;
}

.btn-done-pay:hover {
  background: #0369a1;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}
</style>
