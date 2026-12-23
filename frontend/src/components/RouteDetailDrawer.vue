<template>
  <div v-if="visible" class="drawer-backdrop" @click.self="$emit('close')">
    <div class="drawer-panel">
      <!-- 头部 -->
      <div class="drawer-header">
        <div style="min-width: 0; flex: 1;">
          <div style="font-size:1.18rem; font-weight:800; color:var(--text-primary); display:flex; align-items:center; gap:8px;">
            <span>{{ activeRoute.from }} ➔ {{ activeRoute.to }}</span>
            <span v-if="hasReturn" class="drawer-leg-pill" :class="{ 'is-return': activeLeg === 'return' }">
              {{ activeLeg === 'return' ? '返程' : '去程' }}
            </span>
          </div>
          <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">
            长龙航空执飞 · 航线总里程 {{ activeRoute.distance ? `${activeRoute.distance.toLocaleString()} km` : '直飞' }}
          </div>
        </div>
        <button 
          type="button" 
          class="btn-popover-close" 
          style="font-size:1.4rem;" 
          @click="$emit('close')"
        >
          &times;
        </button>
      </div>

      <!-- 往返一键切换 Tab（当存在返程直飞时展示，点击城市或任一弧线都能直接对照往返） -->
      <div v-if="hasReturn" class="drawer-roundtrip-bar">
        <button
          type="button"
          class="roundtrip-tab-btn"
          :class="{ active: activeLeg === 'outbound' }"
          @click="activeLeg = 'outbound'"
        >
          <span class="rt-dir-tag">去程</span>
          <span class="rt-cities">{{ route.from }} ➔ {{ route.to }}</span>
          <span class="rt-days" :class="{ 'has-days': outboundDays > 0 }">{{ outboundDays }}天</span>
        </button>
        <button
          type="button"
          class="roundtrip-tab-btn"
          :class="{ active: activeLeg === 'return' }"
          @click="activeLeg = 'return'"
        >
          <span class="rt-dir-tag rt-return">返程</span>
          <span class="rt-cities">{{ returnRoute.from }} ➔ {{ returnRoute.to }}</span>
          <span class="rt-days" :class="{ 'has-days': returnDays > 0 }">{{ returnDays }}天</span>
        </button>
      </div>

      <!-- 主体内容 -->
      <div class="drawer-body">
        <!-- 60天可兑换出行日网格 -->
        <div style="margin-bottom:10px;">
          <div style="font-size:0.9rem; font-weight:800; color:#059669; margin-bottom:10px; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;">
            <span>近 60 天可兑换出行日 ({{ (activeRoute.availableDates || []).length }} 天)</span>
            <div style="display:flex; align-items:center; gap:8px;">
              <button 
                type="button" 
                class="btn-refresh-route"
                :disabled="isRefreshing"
                @click="onRefreshCalendar"
                title="实时联网向长龙官方刷新本航线放票日历"
              >
                <span>{{ isRefreshing ? '刷新中...' : '刷新放票' }}</span>
              </button>
              <span style="font-size:0.72rem; color:var(--text-muted); font-weight:normal;">已查验触摸即显 · 未查验点击查询</span>
            </div>
          </div>

          <div v-if="(activeRoute.availableDates || []).length > 0" style="display:flex; flex-wrap:wrap; gap:6px;">
            <div 
              v-for="d in (activeRoute.availableDates || [])" 
              :key="`${activeRoute.from}-${activeRoute.to}-${d}`"
              class="date-pill"
              :class="{
                'is-weekend': isWeekend(d),
                'is-checked': Boolean(seatCache[`${activeRoute.from}-${activeRoute.to}-${d}`])
              }"
              @click="onPillClick(d, $event, false)"
              @mouseenter="onPillMouseEnter(d, $event)"
              @mouseleave="onPillMouseLeave(d)"
            >
              <span>{{ formatDateLabel(d) }}</span>
              <template v-if="seatCache[`${activeRoute.from}-${activeRoute.to}-${d}`]">
                <span 
                  class="pill-check-tag"
                  :class="seatCache[`${activeRoute.from}-${activeRoute.to}-${d}`].count > 0 ? 'tag-success' : 'tag-empty'"
                >
                  {{ seatCache[`${activeRoute.from}-${activeRoute.to}-${d}`].count > 0 
                    ? `余${seatCache[`${activeRoute.from}-${activeRoute.to}-${d}`].count}`
                    : '兑完' }}
                </span>
              </template>
            </div>
          </div>
          <div v-else class="drawer-empty-dates">
            该方向近 60 天暂未检索到可兑出行日，可点击右上角「刷新放票」实时联网更新。
          </div>

          <!-- 已兑完日期捡漏区（可点击单日实时刷新余票） -->
          <div v-if="(activeRoute.soldOutDates || []).length > 0" class="drawer-soldout-section">
            <div class="drawer-soldout-head">
              <span>已兑完日期 ({{ activeRoute.soldOutDates.length }} 天 · 点击单日可实时刷余票捡漏)</span>
            </div>
            <div style="display:flex; flex-wrap:wrap; gap:6px;">
              <div
                v-for="d in activeRoute.soldOutDates"
                :key="`sold-${activeRoute.from}-${activeRoute.to}-${d}`"
                class="date-pill drawer-soldout-pill"
                :class="{ 'is-weekend': isWeekend(d) }"
                :title="`${d} 已兑完 · 点击立即联网刷新余票`"
                @click="onPillClick(d, $event, true)"
              >
                <span>{{ formatDateLabel(d) }}</span>
                <span class="drawer-soldout-tag">
                  {{ seatCache[`${activeRoute.from}-${activeRoute.to}-${d}`] ? `兑完·${seatCache[`${activeRoute.from}-${activeRoute.to}-${d}`].timeLabel}` : '已兑完' }}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue';

const props = defineProps({
  visible: Boolean,
  route: {
    type: Object,
    default: () => ({})
  },
  returnRoute: {
    type: Object,
    default: null
  },
  seatCache: {
    type: Object,
    default: () => ({})
  }
});

const emit = defineEmits(['close', 'click-date', 'hover-date', 'leave-date', 'refresh-calendar']);

const isRefreshing = ref(false);
const activeLeg = ref('outbound');

// 每次打开或切换主航线时，默认定位到用户点击的那个方向
watch(
  () => [props.visible, props.route?.from, props.route?.to],
  () => {
    activeLeg.value = 'outbound';
    isRefreshing.value = false;
  }
);

const hasReturn = computed(() => Boolean(props.returnRoute && props.returnRoute.from && props.returnRoute.to));
const activeRoute = computed(() => (activeLeg.value === 'return' && hasReturn.value ? props.returnRoute : props.route) || {});
const outboundDays = computed(() => (props.route?.availableDates || []).length);
const returnDays = computed(() => (props.returnRoute?.availableDates || []).length);

function onRefreshCalendar() {
  if (isRefreshing.value || !activeRoute.value?.from) return;
  isRefreshing.value = true;
  emit('refresh-calendar', {
    from: activeRoute.value.from,
    to: activeRoute.value.to,
    done: () => {
      isRefreshing.value = false;
    }
  });
}

function formatDateLabel(d) {
  const dt = new Date(d);
  const week = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][dt.getDay()];
  return `${d.slice(5)} ${week}`;
}

function isWeekend(d) {
  const day = new Date(d).getDay();
  return day === 0 || day === 6;
}

function hasCachedData(d) {
  const cacheKey = `${activeRoute.value.from}-${activeRoute.value.to}-${d}`;
  return Boolean(props.seatCache[cacheKey]);
}

function onPillClick(d, event, forceRefresh = false) {
  emit('click-date', { from: activeRoute.value.from, to: activeRoute.value.to, date: d, targetEl: event.currentTarget, forceRefresh });
}

function onPillMouseEnter(d, event) {
  if (hasCachedData(d)) {
    emit('hover-date', { from: activeRoute.value.from, to: activeRoute.value.to, date: d, targetEl: event.currentTarget });
  }
}

function onPillMouseLeave(d) {
  if (hasCachedData(d)) {
    emit('leave-date');
  }
}
</script>

<style scoped>
.drawer-leg-pill {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  background: #e0f2fe;
  color: #0369a1;
  line-height: 1.3;
}

.drawer-leg-pill.is-return {
  background: #ecfdf5;
  color: #047857;
}

.drawer-roundtrip-bar {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding: 10px 18px;
  background: #f8fafc;
  border-bottom: 1px solid #e2e8f0;
}

.roundtrip-tab-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid #e2e8f0;
  background: #ffffff;
  color: #475569;
  font-size: 0.78rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.16s ease;
  white-space: nowrap;
  min-width: 0;
}

.roundtrip-tab-btn:hover {
  border-color: #93c5fd;
  background: #f0f9ff;
}

.roundtrip-tab-btn.active {
  border-color: #0284c7;
  background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
  color: #0369a1;
  box-shadow: 0 2px 8px rgba(2, 132, 199, 0.14);
}

.rt-dir-tag {
  font-size: 0.68rem;
  font-weight: 800;
  padding: 1px 5px;
  border-radius: 4px;
  background: #e0f2fe;
  color: #0284c7;
  flex-shrink: 0;
}

.rt-dir-tag.rt-return {
  background: #d1fae5;
  color: #059669;
}

.rt-cities {
  overflow: hidden;
  text-overflow: ellipsis;
}

.rt-days {
  font-size: 0.72rem;
  font-weight: 700;
  color: #94a3b8;
  flex-shrink: 0;
}

.rt-days.has-days {
  color: #059669;
}

.drawer-empty-dates {
  padding: 20px 14px;
  text-align: center;
  font-size: 0.82rem;
  color: #64748b;
  background: #f8fafc;
  border: 1px dashed #cbd5e1;
  border-radius: 10px;
}

.drawer-soldout-section {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px dashed #e2e8f0;
}

.drawer-soldout-head {
  font-size: 0.78rem;
  font-weight: 700;
  color: #64748b;
  margin-bottom: 8px;
}

.drawer-soldout-pill {
  background: #f8fafc !important;
  border: 1px dashed #cbd5e1 !important;
  color: #64748b !important;
}

.drawer-soldout-pill:hover {
  background: #f0f9ff !important;
  border-color: #7dd3fc !important;
  color: #0369a1 !important;
}

.drawer-soldout-tag {
  font-size: 0.66rem;
  font-weight: 600;
  color: #94a3b8;
  background: #f1f5f9;
  padding: 1px 5px;
  border-radius: 4px;
}
</style>
