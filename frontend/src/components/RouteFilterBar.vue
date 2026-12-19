<template>
  <div class="filter-sticky-bar">
    <div class="filter-card">
      <!-- 主航线选择区 (桌面单行，移动端顶行平分) -->
    <div class="filter-main-row">
      <div class="filter-cities-pair">
        <span class="filter-label hide-on-mobile">出发地:</span>
        <el-select
          :model-value="origin"
          filterable
          :filter-method="filterOriginMethod"
          placeholder="搜索出发地 (如 bj / sh)..."
          class="custom-el-select city-select-el"
          @change="onOriginChange"
          @visible-change="(v) => { if (!v) originQuery = ''; }"
        >
          <el-option v-if="!originQuery.trim()" :label="`全部出发地 (全国 ${allOriginCities.length} 城)`" value="全部">
            <span style="font-weight:800; color:#0284c7;">全部出发地 (全国 {{ allOriginCities.length }} 城)</span>
          </el-option>
          <el-option
            v-for="c in filteredOrigins"
            :key="c"
            :label="`${c} (${getCityBriefMeta(c).province || ''})`"
            :value="c"
          >
            <div style="display:flex; justify-content:space-between; align-items:center; width:100%;">
              <span style="font-weight:700;">{{ c }}</span>
              <span style="font-size:0.75rem; color:#64748b;">
                {{ getCityBriefMeta(c).province }}{{ getCityBriefMeta(c).code ? ` · ${getCityBriefMeta(c).code}` : '' }}
              </span>
            </div>
          </el-option>
          <template #empty>
            <div class="city-empty-hint">
              <template v-if="unlistedOriginHints.length > 0">
                <div class="city-empty-title">识别到「{{ unlistedOriginHints.map(h => `${h.city}(${h.code})`).join(' / ') }}」</div>
                <div class="city-empty-sub">当前航线库暂无该城市出发直飞，可在「航线管理」验真添加</div>
              </template>
              <template v-else>
                <div class="city-empty-sub">未找到匹配城市，支持中文、首字母(如 bj / sh)或三字码</div>
              </template>
            </div>
          </template>
        </el-select>

        <!-- 城市互换按钮 -->
        <button 
          type="button" 
          class="btn-swap" 
          title="点击互换出发地与目的地"
          @click="swapCity"
        >
          ⇄
        </button>

        <span class="filter-label hide-on-mobile">目的地:</span>
        <el-select
          :model-value="destination"
          filterable
          :filter-method="filterDestMethod"
          :placeholder="`全部直飞 (${availableDests.length}城可飞 · 支持拼音)`"
          class="custom-el-select city-select-el"
          @change="onDestChange"
          @visible-change="(v) => { if (!v) destQuery = ''; }"
        >
          <el-option v-if="!destQuery.trim()" :label="`全部直飞 (${availableDests.length}城可飞)`" value="全部">
            <span style="font-weight:800; color:#0284c7;">全部直飞 ({{ availableDests.length }}城可飞)</span>
          </el-option>
          <el-option
            v-for="c in filteredDests"
            :key="c"
            :label="`${c} (${getCityBriefMeta(c).province || ''})`"
            :value="c"
          >
            <div style="display:flex; justify-content:space-between; align-items:center; width:100%;">
              <span style="font-weight:700;">{{ c }}</span>
              <span style="font-size:0.75rem; color:#64748b;">
                {{ getCityBriefMeta(c).province }}{{ getCityBriefMeta(c).code ? ` · ${getCityBriefMeta(c).code}` : '' }}
              </span>
            </div>
          </el-option>
          <template #empty>
            <div class="city-empty-hint">
              <template v-if="unlistedDestHints.length > 0">
                <div class="city-empty-title">识别到「{{ unlistedDestHints.map(h => `${h.city}(${h.code})`).join(' / ') }}」</div>
                <div class="city-empty-sub">{{ origin === '全部' ? '当前航线库暂无该城市直飞' : `${origin} 暂未收录直飞该城市航线` }}，可在「航线管理」验真添加</div>
              </template>
              <template v-else>
                <div class="city-empty-sub">未找到匹配目的地，支持中文、首字母(如 bj / sh)或三字码</div>
              </template>
            </div>
          </template>
        </el-select>
      </div>
        <!-- 桌面端：全网普查一级入口（仅登录后显示，紧贴筛选栏第一行最右侧） -->
        <button
          v-if="authStatus?.is_logged_in"
          type="button"
          class="btn-filter-patrol hide-on-mobile"
          :class="{ 'is-patrolling': patrolState?.running }"
          title="一键扫描全国直飞航线未来 30 天放票日历"
          @click="$emit('open-full-patrol')"
        >
          <span
            class="filter-patrol-icon"
            :class="{ 'spin-icon': patrolState?.running }"
            v-html="ICONS.radar"
          ></span>
          <span class="filter-patrol-text">{{ fullPatrolLabel }}</span>
        </button>
    </div>

    <!-- 辅助控制区 (有票开关 + 排序药丸) -->
    <div class="filter-controls-row">
      <!-- 仅看有票航线开关 -->
      <label class="toggle-switch-wrap" title="点击切换查看有票航线或全部航线">
        <div class="switch-pill" :class="{ active: onlyAvailable }" @click="$emit('update:onlyAvailable', !onlyAvailable)">
          <div class="switch-dot"></div>
        </div>
        <span class="switch-text" @click="$emit('update:onlyAvailable', !onlyAvailable)">
          {{ onlyAvailable ? `有票 (${availableCount})` : `全部 (${totalCount})` }}
        </span>
      </label>

      <!-- 排序工具栏 -->
      <div class="sort-group">
        <span class="sort-label hide-on-mobile">排序:</span>
        <button 
          type="button" 
          class="sort-btn" 
          :class="{ active: sortBy === 'recent-first' }"
          @click="setSort('recent-first')"
        >
          最近可兑
        </button>
        <button 
          type="button" 
          class="sort-btn" 
          :class="{ active: sortBy === 'time-asc' }"
          @click="setSort('time-asc')"
        >
          起飞时间
        </button>
        <button 
          type="button" 
          class="sort-btn" 
          :class="{ active: sortBy === 'dist-desc' }"
          @click="setSort('dist-desc')"
        >
          航距最长
        </button>
      </div>

      <!-- 重置按钮 -->
      <button 
        type="button" 
        class="btn-filter-reset" 
        :class="{ 'is-modified': isModified }"
        title="重置为默认「杭州 ➔ 全部直飞」"
        @click="resetFilter"
      >
        <svg viewBox="0 0 24 24" width="12" height="12" stroke="currentColor" stroke-width="2.2" fill="none" stroke-linecap="round" stroke-linejoin="round">
          <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
          <path d="M3 3v5h5"/>
        </svg>
        <span>重置</span>
      </button>

        <!-- 全局操作指引徽章 (统一显示一次，避免每个卡片重复) -->
        <div class="filter-tip-badge hide-on-mobile">
          <span class="tip-icon">💡</span>
          <span>点击卡片出行日可查验具体班次机位余票</span>
        </div>

        <!-- 移动端专属：紧凑全网普查入口（仅登录后显示，置于第二行最右侧不增高） -->
        <button
          v-if="authStatus?.is_logged_in"
          type="button"
          class="btn-filter-patrol-mobile show-on-mobile"
          :class="{ 'is-patrolling': patrolState?.running }"
          title="一键扫描全国直飞航线未来 30 天放票日历"
          @click="$emit('open-full-patrol')"
        >
          <span
            class="filter-patrol-icon"
            :class="{ 'spin-icon': patrolState?.running }"
            v-html="ICONS.radar"
          ></span>
          <span>{{ mobilePatrolLabel }}</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue';
import { DIRECT_MAP } from '../data/routes-network.js';
import { ICONS } from '../data/icons.js';
import { filterAndRankCities, recognizeUnlistedCities, getCityBriefMeta } from '../data/city-search.js';

const props = defineProps({
  origin: {
    type: String,
    default: '杭州'
  },
  destination: {
    type: String,
    default: '全部'
  },
  onlyAvailable: {
    type: Boolean,
    default: true
  },
  sortBy: {
    type: String,
    default: 'time-asc'
  },
  availableCount: {
    type: Number,
    default: 0
  },
  totalCount: {
    type: Number,
    default: 0
  },
  routes: {
    type: Array,
    default: () => []
  },
  authStatus: {
    type: Object,
    default: () => ({ is_logged_in: false })
  },
  patrolState: {
    type: Object,
    default: () => ({ running: false, completed: 0, total: 0, percent: 0 })
  }
});

const emit = defineEmits([
  'update:origin', 
  'update:destination', 
  'update:onlyAvailable', 
  'update:sortBy',
  'update:sort-by',
  'swap-failed',
  'reset',
  'open-full-patrol'
]);

const fullPatrolLabel = computed(() => {
  if (props.patrolState?.running) {
    const { completed, total, percent } = props.patrolState;
    const safeTotal = total > 0 ? total : (props.routes?.length || 397);
    const pct = percent !== undefined && percent !== null ? ` (${percent}%)` : '';
    return `普查中 ${completed}/${safeTotal}${pct}`;
  }
  return '全网普查';
});

const mobilePatrolLabel = computed(() => {
  if (props.patrolState?.running) {
    const pct = props.patrolState.percent;
    return pct !== undefined && pct !== null ? `${pct}%` : '普查中';
  }
  return '普查';
});

const isModified = computed(() => {
  return props.origin !== '杭州' || props.destination !== '全部';
});

function resetFilter() {
  emit('update:origin', '杭州');
  emit('update:destination', '全部');
  emit('update:onlyAvailable', true);
  setSort('recent-first');
  emit('reset');
}

function setSort(type) {
  emit('update:sortBy', type);
  emit('update:sort-by', type);
}

// 拼音/文字搜索状态
const originQuery = ref('');
const destQuery = ref('');

// 动态航网直飞映射：优先使用后端数据库实时航线（支持新增/删除航线即时生效），空数据时兜底静态 DIRECT_MAP
const dynamicDirectMap = computed(() => {
  if (Array.isArray(props.routes) && props.routes.length > 0) {
    const m = {};
    for (const r of props.routes) {
      if (!r?.from || !r?.to) continue;
      if (!m[r.from]) m[r.from] = [];
      if (!m[r.from].includes(r.to)) m[r.from].push(r.to);
    }
    return m;
  }
  return DIRECT_MAP;
});

// 所有可出发城市列表 (按直达航线数量由多到少排序，兼容数据库新增的新城市)
const allOriginCities = computed(() => {
  const map = dynamicDirectMap.value;
  return Object.keys(map)
    .filter(c => (map[c] || []).length > 0)
    .sort((a, b) => (map[b] || []).length - (map[a] || []).length);
});

// 支持简拼(bj/sh)/全拼/中文/省份/三字码智能权重排序搜索的出发城市
const filteredOrigins = computed(() => filterAndRankCities(allOriginCities.value, originQuery.value));
const unlistedOriginHints = computed(() => {
  if (!originQuery.value.trim() || filteredOrigins.value.length > 0) return [];
  return recognizeUnlistedCities(originQuery.value, allOriginCities.value, 2);
});

// 当前出发地可直达的目的地列表 (严格级联)
const availableDests = computed(() => {
  const map = dynamicDirectMap.value;
  if (props.origin === '全部') {
    const destSet = new Set();
    for (const list of Object.values(map)) {
      for (const d of list) destSet.add(d);
    }
    return Array.from(destSet);
  }
  return map[props.origin] || [];
});

// 支持简拼(bj/sh)/全拼/中文/省份/三字码智能权重排序搜索的目的地
const filteredDests = computed(() => filterAndRankCities(availableDests.value, destQuery.value));
const unlistedDestHints = computed(() => {
  if (!destQuery.value.trim() || filteredDests.value.length > 0) return [];
  return recognizeUnlistedCities(destQuery.value, availableDests.value, 2);
});

function filterOriginMethod(query) {
  originQuery.value = query || '';
}

function filterDestMethod(query) {
  destQuery.value = query || '';
}

function onOriginChange(newOrigin) {
  originQuery.value = '';
  emit('update:origin', newOrigin);
  const map = dynamicDirectMap.value;
  const nextDests = (newOrigin === '全部') ? availableDests.value : (map[newOrigin] || []);
  if (!nextDests.includes(props.destination)) {
    emit('update:destination', '全部');
  }
}

function onDestChange(newDest) {
  destQuery.value = '';
  emit('update:destination', newDest);
}

function swapCity() {
  if (props.destination === '全部') {
    emit('swap-failed', '请先选择一个具体目的地再进行互换');
    return;
  }
  const oldOrigin = props.origin;
  const oldDest = props.destination;

  // 互换
  emit('update:origin', oldDest);
  const canFlyBack = (dynamicDirectMap.value[oldDest] || []).includes(oldOrigin);
  emit('update:destination', canFlyBack ? oldOrigin : '全部');
}
</script>

<style scoped>
:deep(.custom-el-select .el-select__wrapper) {
  border-radius: var(--radius-md) !important;
  font-weight: 700;
  box-shadow: 0 0 0 1px var(--border-subtle) inset !important;
}

:deep(.custom-el-select .el-select__wrapper.is-focused) {
  box-shadow: 0 0 0 1.5px var(--accent-cyan) inset !important;
}

/* 桌面端筛选栏右侧：全网普查按钮 */
.btn-filter-patrol {
  margin-left: auto;
  height: 36px;
  padding: 0 14px;
  border-radius: var(--radius-md);
  border: 1px solid #bae6fd;
  background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
  color: #0369a1;
  font-size: 0.82rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  transition: all 0.18s ease;
  box-shadow: 0 1px 3px rgba(2, 132, 199, 0.08);
}

.btn-filter-patrol:hover {
  background: linear-gradient(135deg, #e0f2fe 0%, #bae6fd 100%);
  border-color: #7dd3fc;
  transform: translateY(-1px);
  box-shadow: 0 4px 10px rgba(2, 132, 199, 0.16);
}

.btn-filter-patrol:active {
  transform: translateY(0);
}

.btn-filter-patrol.is-patrolling,
.btn-filter-patrol-mobile.is-patrolling {
  border-color: #86efac;
  background: linear-gradient(135deg, #f0fdf4 0%, #dcfce7 100%);
  color: #166534;
}

.filter-patrol-icon {
  width: 14px;
  height: 14px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #0284c7;
  flex-shrink: 0;
}

.btn-filter-patrol.is-patrolling .filter-patrol-icon,
.btn-filter-patrol-mobile.is-patrolling .filter-patrol-icon {
  color: #16a34a;
}

.filter-patrol-icon :deep(svg) {
  width: 14px;
  height: 14px;
  display: block;
}

.spin-icon {
  animation: filterRadarSpin 1.2s linear infinite;
  transform-origin: center center;
}

@keyframes filterRadarSpin {
  100% { transform: rotate(360deg); }
}

.show-on-mobile {
  display: none;
}

@media (max-width: 768px) {
  .show-on-mobile {
    display: inline-flex;
  }

  .btn-filter-patrol-mobile {
    height: 26px;
    padding: 0 8px;
    border-radius: 6px;
    border: 1px solid #bae6fd;
    background: #f0f9ff;
    color: #0369a1;
    font-size: 0.72rem;
    font-weight: 700;
    align-items: center;
    gap: 4px;
    cursor: pointer;
    white-space: nowrap;
    flex-shrink: 0;
  }

  .btn-filter-patrol-mobile .filter-patrol-icon {
    width: 12px;
    height: 12px;
  }

  .btn-filter-patrol-mobile .filter-patrol-icon :deep(svg) {
    width: 12px;
    height: 12px;
  }
}

.city-empty-hint {
  padding: 12px 14px;
  text-align: center;
  line-height: 1.45;
}

.city-empty-title {
  font-size: 0.8rem;
  font-weight: 700;
  color: #0f172a;
  margin-bottom: 3px;
}

.city-empty-sub {
  font-size: 0.72rem;
  color: #64748b;
}
</style>
