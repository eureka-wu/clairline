<template>
  <Teleport to="body">
    <div 
      v-if="visible" 
      ref="popoverRef"
      class="seat-popover"
      :style="popoverStyle"
      @mouseenter="$emit('popover-enter')"
      @mouseleave="$emit('popover-leave')"
    >
      <!-- 箭头 -->
      <div 
        class="popover-arrow" 
        :class="arrowPosition === 'down' ? 'arrow-down' : 'arrow-up'"
        :style="{ left: `${arrowLeft}px` }"
      ></div>

      <!-- 气泡头部 -->
      <div class="popover-header">
        <div class="popover-title">
          <strong>{{ fromCity }} ➔ {{ toCity }}</strong>
          <span style="font-size:0.75rem; color:var(--accent-cyan); margin-left:6px; font-weight:700;">
            {{ dateLabel }}
          </span>
        </div>
        <div class="popover-actions">
          <button 
            type="button" 
            class="btn-popover-refresh" 
            :disabled="loading"
            @click="$emit('refresh', { fromCity, toCity, flightDate, targetEl })"
            title="刷新最新票况"
          >
            {{ loading ? '查票中...' : '刷新' }}
          </button>
          <button 
            type="button" 
            class="btn-popover-close" 
            @click="$emit('close')"
          >
            &times;
          </button>
        </div>
      </div>

      <!-- 气泡主体内容 (保持稳定最小高度，加载时绝不塌缩) -->
      <div class="popover-body" :class="{ 'is-loading-active': loading }">
        <!-- 刷新中半透明高质感遮罩 (已有数据时伴随展示，杜绝高度抖动) -->
        <div v-if="loading && flights && flights.length > 0" class="popover-refreshing-mask">
          <div class="popover-spin-dot"></div>
          <span>正在查询最新票况...</span>
        </div>

        <!-- 首次查验加载中 (无数据时居中展示平稳高度) -->
        <div v-if="loading && (!flights || flights.length === 0)" class="popover-initial-loading">
          <div class="popover-spin-dot" style="margin-bottom:8px;"></div>
          <div style="font-weight:700; font-size:0.86rem; color:var(--text-primary);">正在查询长龙官方票况...</div>
          <div style="font-size:0.74rem; color:var(--text-muted); margin-top:2px;">探测当日各航班畅飞卡剩余机位</div>
        </div>

        <!-- 航班列表 (平滑展示) -->
        <template v-else-if="flights && flights.length > 0">
          <div 
            v-for="(f, idx) in flights" 
            :key="idx" 
            class="popover-flight-item"
          >
            <div>
              <div class="flight-no-row">
                <span class="flight-no">{{ f.flightNo }}</span>
                <span class="flight-aircraft">{{ f.aircraft || 'A320' }}</span>
                <span class="flight-stopover" :class="{ direct: f.stopover === '直飞' }">
                  {{ f.stopover || '直飞' }}
                </span>
              </div>
              <div class="flight-time-row">
                <span>{{ f.depTime }} ➔ {{ f.arrTime }}</span>
              </div>
            </div>
            <div class="flight-status-col">
              <span 
                class="left-badge" 
                :class="f.secCardLeft > 0 ? 'avail' : 'empty'"
              >
                {{ f.secCardLeft > 0 ? `余 ${f.secCardLeft} 张` : '已兑完' }}
              </span>
              <button
                v-if="f.secCardLeft > 0"
                type="button"
                class="btn-popover-lock"
                :disabled="lockingFlight === f.flightNo"
                @click.stop="lockSeat(f)"
                title="立即锁定此航班畅飞卡机位（15分钟保留）"
              >
                {{ lockingFlight === f.flightNo ? '占座中...' : '占座' }}
              </button>
            </div>
          </div>
        </template>

        <!-- 暂无可兑机位 -->
        <div v-else-if="!loading" class="popover-empty-notice">
          <div style="font-weight:700; font-size:0.85rem; color:var(--text-primary);">官方大盘显示有票 · 暂无可兑机位</div>
          <div style="font-size:0.74rem; color:var(--text-muted); margin-top:3px; line-height:1.4;">
            该日免费机位可能已被抢兑完，建议关注临近日期！
          </div>
        </div>
      </div>

      <!-- 气泡底部：纯净时间戳，无任何冗余文字与 emoji -->
      <div v-if="timeFormatted" class="popover-footer">
        <span>{{ timeFormatted.replace('2026-', '') }}</span>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue';
import { createManualOrder } from '../api/patrol.js';

const props = defineProps({
  visible: Boolean,
  fromCity: String,
  toCity: String,
  flightDate: String,
  targetEl: Object,
  flights: Array,
  loading: Boolean,
  timeFormatted: String
});

const emit = defineEmits(['close', 'refresh', 'popover-enter', 'popover-leave', 'order-locked']);
const lockingFlight = ref('');

async function lockSeat(f) {
  lockingFlight.value = f.flightNo;
  try {
    const tktPrice = Number(f.redeemPrice ?? 266.0);
    const taxAmt = Number(f.adultTax ?? 190.0);
    const payload = {
      from_city: props.fromCity,
      to_city: props.toCity,
      flightDate: props.flightDate,
      flightNum: f.flightNo,
      dep_time: f.depTime,
      arr_time: f.arrTime,
      departureTime: `${props.flightDate} ${f.depTime}:00`,
      departureTimeISO: f.departureTimeISO || '',
      arriveTimeISO: f.arriveTimeISO || '',
      cabinName: f.cabinCode || 'M',
      cabinCode: f.cabinCode || 'M',
      childCabinName: f.childCabinName || f.cabinCode || 'M',
      childBaseCabinFlag: f.childBaseCabinFlag || 2,
      ticketPrice: tktPrice,
      adultTax: taxAmt,
      totalPayAmount: f.totalPayAmount ?? Number((tktPrice + taxAmt).toFixed(2)),
      priceBase: f.priceBase || ''
    };
    const res = await createManualOrder(payload);
    if (res.ok) {
      emit('order-locked', {
        orderId: res.orderId,
        fromCity: res.fromCity || props.fromCity,
        toCity: res.toCity || props.toCity,
        flightNum: res.flightNum || f.flightNo,
        departureTime: res.departureTime,
        passengerName: res.passengerName,
        amount: res.totalAmount,
        payInfo: res.payInfo
      });
      emit('close');
    } else {
      const tipMsg = res.errorMsg || res.error || '未能锁定机位';
      if (typeof window !== 'undefined' && window.$dialog) {
        window.$dialog('占座未成功', tipMsg, 'warning');
      } else {
        alert('占座提示: ' + tipMsg);
      }
    }
  } catch (err) {
    alert('占座异常: ' + err.message);
  } finally {
    lockingFlight.value = '';
  }
}

const popoverRef = ref(null);
const top = ref(0);
const left = ref(0);
const arrowLeft = ref(20);
const arrowPosition = ref('down');

const dateLabel = computed(() => {
  if (!props.flightDate) return '';
  const dt = new Date(props.flightDate);
  const m = dt.getMonth() + 1;
  const d = dt.getDate();
  const week = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][dt.getDay()];
  return `${m}月${d}日 ${week}`;
});

const popoverStyle = computed(() => ({
  top: `${top.value}px`,
  left: `${left.value}px`
}));

// 计算定位坐标 (采用纯 Viewport 视口坐标，搭配 position: fixed + Teleport 完美杜绝漂移)
function updatePosition() {
  if (!props.visible || !props.targetEl) return;
  nextTick(() => {
    const el = props.targetEl;
    const pop = popoverRef.value;
    if (!el || !pop) return;

    const rect = el.getBoundingClientRect();
    const popoverWidth = pop.offsetWidth || 320;
    const popoverHeight = pop.offsetHeight || 220;

    // 水平居中对齐胶囊
    let calcLeft = rect.left + (rect.width / 2) - (popoverWidth / 2);
    calcLeft = Math.max(10, Math.min(calcLeft, window.innerWidth - popoverWidth - 10));

    // 计算箭头偏移
    const targetCenterX = rect.left + (rect.width / 2);
    arrowLeft.value = Math.max(16, Math.min(targetCenterX - calcLeft, popoverWidth - 24));

    // 垂直方向：优先放在胶囊正上方
    const spaceAbove = rect.top;
    if (spaceAbove >= popoverHeight + 14) {
      top.value = rect.top - popoverHeight - 9;
      arrowPosition.value = 'down';
    } else {
      top.value = rect.bottom + 9;
      arrowPosition.value = 'up';
    }
    left.value = calcLeft;
  });
}

watch(() => [props.visible, props.targetEl, props.flights, props.loading], () => {
  updatePosition();
});

// 点击外部自动关闭气泡 (增加脱敏保护：加载中或点击节点已卸载脱离时不关闭)
function onGlobalClick(e) {
  if (!props.visible) return;
  if (props.loading) return; // 正在联网刷新查票中，坚决不误关！
  if (e.target && !document.body.contains(e.target)) return; // 节点已重新渲染脱离文档流，不误判

  const pop = popoverRef.value;
  if (pop && !pop.contains(e.target) && (!props.targetEl || !props.targetEl.contains(e.target))) {
    emit('close');
  }
}

// 页面滚动时自动关闭气泡弹窗，避免浮在半空遮挡导航栏
// 注意：如果是用户在弹窗内部滚动查看更多航班班次，坚决不关闭！
function onPageScroll(e) {
  if (!props.visible) return;
  const pop = popoverRef.value;
  if (pop && e.target && (e.target === pop || pop.contains(e.target))) {
    return; // 内部滚动正常查看，不误关
  }
  emit('close');
}

onMounted(() => {
  window.addEventListener('resize', updatePosition);
  window.addEventListener('scroll', onPageScroll, true);
  document.addEventListener('mousedown', onGlobalClick);
});

onUnmounted(() => {
  window.removeEventListener('resize', updatePosition);
  window.removeEventListener('scroll', onPageScroll, true);
  document.removeEventListener('mousedown', onGlobalClick);
});
</script>
