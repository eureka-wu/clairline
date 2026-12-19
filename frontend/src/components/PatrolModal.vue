<template>
  <div v-if="visible" class="modal-overlay" @click.self="$emit('close')">
    <div class="modal-card">
      <!-- 模态框头部 -->
      <div class="modal-header">
        <div class="header-title-box">
          <span class="header-radar-icon" v-html="ICONS.radar"></span>
          <span>秒级抢票监控与通知</span>
          <span class="autosave-pill" :class="{ saving: autoSaving }">
            {{ autoSaving ? '同步中...' : '✓ 即点即生效' }}
          </span>
        </div>
        <button type="button" class="btn-modal-close" @click="$emit('close')">&times;</button>
      </div>

      <!-- 现代分段切换器 (Segmented Pills: 3 Tabs) -->
      <div class="modal-tabs-wrapper">
        <div class="modal-tab-segmented">
          <button 
            type="button" 
            class="tab-pill"
            :class="{ active: activeTab === 'hot' }"
            @click="activeTab = 'hot'"
          >
            <span v-html="ICONS.zap"></span>
            <span>秒级盯盘占座 ({{ routes.length }})</span>
          </button>
          <button 
            type="button" 
            class="tab-pill"
            :class="{ active: activeTab === 'webhook' }"
            @click="activeTab = 'webhook'"
          >
            <span v-html="ICONS.bell"></span>
            <span>Webhook 通知</span>
            <span v-if="webhook.enabled && webhook.url" class="webhook-on-dot" title="Webhook 通知已启用"></span>
          </button>
          <button 
            type="button" 
            class="tab-pill"
            :class="{ active: activeTab === 'all' }"
            @click="activeTab = 'all'"
          >
            <span v-html="ICONS.globe"></span>
            <span>全网普查 ({{ totalAllRoutesCount }}条)</span>
          </button>
        </div>
      </div>

      <!-- 模态框主体 -->
      <div class="modal-body">
        
        <!-- ==================== TAB 1：极简秒级特定航线自动抢票 ==================== -->
        <div v-show="activeTab === 'hot'" class="tab-content">
          <!-- 极简一行式状态与档位栏（砍掉多余总开关、慢速轮巡开关与滚轮易误触输入框） -->
          <div class="sniper-config-card" :class="{ 'is-sniper-active': hasActiveGrabRoutes }">
            <div class="sniper-top-row">
              <div class="sniper-live-left">
                <span class="live-dot" :class="{ running: hasActiveGrabRoutes }"></span>
                <span class="sniper-live-text">
                  <template v-if="hasActiveGrabRoutes">
                    {{ (sniperState?.running && sniperState?.last_summary)
                      ? `盯盘中 (${sniperState.total_checks || 0}次) · ${sniperState.last_summary}`
                      : '⚡ 自动盯盘已就绪，正在发起秒级核验...' }}
                  </template>
                  <template v-else>
                    待命中 · 添加航线即自动启动秒级核验占座（内置10点卡点冲刺+凌晨防封）
                  </template>
                </span>
              </div>

              <div class="sniper-interval-box">
                <div class="quick-sec-pills">
                  <button
                    v-for="preset in speedPresets"
                    :key="preset.sec"
                    type="button"
                    class="sec-preset-btn"
                    :class="{ active: Number(secIntervalSeconds) === preset.sec }"
                    :title="preset.tip"
                    @click="selectIntervalPreset(preset.sec)"
                  >{{ preset.label }}</button>
                </div>
                <button
                  type="button"
                  class="btn-gear-toggle"
                  :class="{ active: showAdvanced || isCustomInterval }"
                  title="展开高级微调（支持 30~7200 秒自定义间隔；已默认开启：北京时间 10:00 放票冲刺 + 凌晨休眠防封）"
                  @click="showAdvanced = !showAdvanced"
                >{{ isCustomInterval ? `⚙️ ${secIntervalSeconds}s` : '⚙️ 高级' }}</button>
              </div>
            </div>

            <!-- 默认折叠的高级微调抽屉：平时完全隐藏不打扰，点 ⚙️ 才展开 -->
            <div v-if="showAdvanced" class="sniper-release-row">
              <div class="release-time-box" title="长龙畅飞卡提前30天滚动放票时刻（强制锁定北京时间 UTC+8）：未到该时刻保持 0 发包静默倒计时，到点自动高频冲刺秒锁">
                <span class="release-tag">🎯 30天放票点(北京时间)</span>
                <input type="time" v-model="secReleaseTime" class="input-release-time" @change="autoSaveSwitches()">
              </div>

              <div class="release-time-box" title="单次查票间隔：多条航线自动按第1条+间隔→第2条+间隔错峰轮询；遇查询超限自动静默冷却12分钟（最低30秒，最高2小时）">
                <span class="release-tag">单次间隔(30~7200s)</span>
                <input
                  type="number"
                  v-model.number="secIntervalSeconds"
                  min="30"
                  max="7200"
                  step="1"
                  class="input-seconds"
                  style="width: 62px;"
                  @wheel.prevent
                  @change="handleCustomIntervalChange"
                >
                <span>秒</span>
              </div>

              <label class="toggle-control-label night-guard-label" title="开启后北京时间凌晨 00:30~07:00 自动暂停查票（仅每20分钟保活登录态），避免半夜无票空刷触发易盾WAF">
                <input type="checkbox" v-model="secNightPause" class="custom-chk" @change="autoSaveSwitches()">
                <span>🌙 凌晨休眠防封(00:30~07:00)</span>
              </label>
            </div>
          </div>

          <!-- 添加新航线录入框（点击一次直接开抢，无需再点保存） -->
          <div class="add-route-strip">
            <div class="city-pickers-row">
              <el-select
                v-model="newFrom"
                filterable
                :filter-method="filterOriginMethod"
                placeholder="出发地"
                class="custom-el-select modal-city-select"
              >
                <el-option
                  v-for="c in filteredOrigins"
                  :key="c"
                  :label="`${c} (${CITY_METADATA[c]?.province || ''})`"
                  :value="c"
                >
                  <div style="display:flex; justify-content:space-between; align-items:center; width:100%;">
                    <span style="font-weight:700;">{{ c }}</span>
                    <span style="font-size:0.75rem; color:#64748b;">{{ CITY_METADATA[c]?.province || '' }}</span>
                  </div>
                </el-option>
              </el-select>

              <span class="route-arrow-icon">➔</span>

              <el-select
                v-model="newTo"
                filterable
                :filter-method="filterDestMethod"
                placeholder="目的地"
                class="custom-el-select modal-city-select"
              >
                <el-option
                  v-for="c in filteredDests"
                  :key="c"
                  :label="`${c} (${CITY_METADATA[c]?.province || ''})`"
                  :value="c"
                >
                  <div style="display:flex; justify-content:space-between; align-items:center; width:100%;">
                    <span style="font-weight:700;">{{ c }}</span>
                    <span style="font-size:0.75rem; color:#64748b;">{{ CITY_METADATA[c]?.province || '' }}</span>
                  </div>
                </el-option>
              </el-select>
            </div>

            <el-date-picker
              v-model="newDate"
              type="date"
              placeholder="出行日期(选填)"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
              size="small"
              :clearable="true"
              class="patrol-el-date-picker add-date-picker"
            />

            <input 
              type="text" 
              v-model="newFlightNum" 
              placeholder="航班号(选填)"
              class="input-flightnum-clean"
              @keydown.enter="addRoute"
            >

            <button 
              type="button" 
              class="btn-add-action" 
              :disabled="!newFrom || !newTo"
              @click="addRoute"
            >
              + 添加开抢
            </button>
          </div>

          <!-- 航线卡片列表流 (所有修改即点即存，实时生效) -->
          <div class="route-cards-list">
            <div 
              v-for="(r, idx) in routes" 
              :key="r.id || `${r.from}-${r.to}-${r.target_date}-${idx}`"
              class="route-card-item"
              :class="{ 'is-locked-card': r.grab_status === 'locked', 'is-sniper-row': r.auto_grab === 1 && r.grab_status !== 'locked' }"
            >
              <div class="route-row-main">
                <span class="route-index">{{ String(idx + 1).padStart(2, '0') }}</span>
                <div class="route-cities">
                  <span class="city-name">{{ r.from }}</span>
                  <span class="plane-sym">➔</span>
                  <span class="city-name">{{ r.to }}</span>
                </div>

                <!-- 抢票日期与航班号筛选 -->
                <div class="route-grab-options">
                  <el-date-picker
                    v-model="r.target_date"
                    type="date"
                    placeholder="全期可兑日"
                    format="YYYY-MM-DD"
                    value-format="YYYY-MM-DD"
                    size="small"
                    :clearable="true"
                    class="patrol-el-date-picker"
                    title="修改日期后自动生效"
                    @change="autoSaveRoutes()"
                  />
                  <input
                    type="text"
                    v-model="r.flight_num"
                    class="route-inline-fnum"
                    placeholder="不限航班号"
                    title="选填指定航班号（如 GJ8881），输入后自动生效"
                    @input="debouncedSaveRoutes()"
                    @change="autoSaveRoutes()"
                  >
                  <button 
                    type="button" 
                    class="btn-grab-switch"
                    :class="{ active: r.auto_grab === 1 && r.grab_status !== 'locked', locked: r.grab_status === 'locked' }"
                    @click="toggleGrab(r)"
                    :title="r.grab_status === 'locked' ? '已成功占座锁单' : (r.auto_grab === 1 ? '正在秒级盯盘中，点击可暂停' : '已暂停，点击立即恢复秒级抢票')"
                  >
                    <span v-if="r.grab_status === 'locked'">🎉 已占座</span>
                    <span v-else-if="r.auto_grab === 1">⚡ 抢票中</span>
                    <span v-else>⏸ 已暂停</span>
                  </button>
                </div>

                <!-- 锁单成功动作区：直接扫码支付 -->
                <div v-if="r.grab_status === 'locked'" class="route-locked-actions">
                  <button type="button" class="btn-pay-now" @click="openPayQr(r)">
                    📱 扫码付款
                  </button>
                  <button type="button" class="btn-reset-grab" @click="resetGrab(r)" title="重置状态继续监控抢票">
                    重置
                  </button>
                </div>

                <button 
                  type="button" 
                  class="btn-remove-icon" 
                  @click="removeRoute(idx)"
                  title="移除此抢票航线（立即生效）"
                >
                  &times;
                </button>
              </div>

              <!-- 底部微状态栏：实时显示最近一次核验时间、开闸倒计时、WAF冷却或锁单单号 -->
              <div v-if="r.last_check_info || r.order_id" class="route-check-subline">
                <span 
                  class="check-info-badge" 
                  :class="{
                    'locked-badge': r.grab_status === 'locked',
                    'waiting-badge': r.grab_status !== 'locked' && ((r.last_check_info || '').includes('待放票') || (r.last_check_info || '').includes('待开闸') || (r.last_check_info || '').includes('休眠中')),
                    'waf-badge': r.grab_status !== 'locked' && (r.last_check_info || '').includes('限流保护')
                  }"
                >
                  {{ r.last_check_info || `已锁定订单: ${r.order_id}` }}
                </span>
                <input 
                  type="text" 
                  v-model="r.name" 
                  class="route-inline-remark"
                  placeholder="备注"
                  @input="debouncedSaveRoutes()"
                  @change="autoSaveRoutes()"
                >
              </div>
            </div>

            <div v-if="routes.length === 0" class="empty-state-box">
              <div class="empty-title">暂未添加抢票航线</div>
              <div class="empty-sub">在上方选择出发地、目的地与日期后点击「+ 添加开抢」，无需额外开关，添加即自动秒级盯盘占座</div>
            </div>
          </div>
        </div>

        <!-- ==================== TAB 2：Webhook 通知配置 (自动保存) ==================== -->
        <div v-show="activeTab === 'webhook'" class="tab-content">
          <div class="patrol-unified-card webhook-card">
            <div class="unified-card-row">
              <label class="toggle-control-label">
                <input 
                  type="checkbox" 
                  v-model="webhook.enabled"
                  class="custom-chk"
                  @change="autoSaveWebhook()"
                >
                <span class="bold-label">启用占座成功 Webhook 实时通知</span>
              </label>
              <span class="count-tag" :class="{ 'green-tag': webhook.enabled }">
                {{ webhook.enabled ? '已开启推送' : '未开启' }}
              </span>
            </div>

            <div class="webhook-form-grid">
              <div class="form-field-row">
                <label class="field-label">推送平台类型</label>
                <select v-model="webhook.type" class="webhook-select" @change="autoSaveWebhook()">
                  <option value="auto">自动识别 (推荐 · 支持企微/飞书/钉钉/Bark/通用JSON)</option>
                  <option value="wecom">企业微信群机器人 (qyapi.weixin.qq.com)</option>
                  <option value="feishu">飞书群机器人 (open.feishu.cn)</option>
                  <option value="dingtalk">钉钉群机器人 (oapi.dingtalk.com)</option>
                  <option value="bark">Bark 苹果推送 (api.day.app)</option>
                  <option value="custom">通用自定义 JSON POST Webhook</option>
                </select>
              </div>

              <div class="form-field-row">
                <label class="field-label">Webhook 地址 (填写后自动保存，支持多 URL 换行分隔)</label>
                <textarea
                  v-model="webhook.url"
                  rows="3"
                  class="webhook-textarea"
                  placeholder="例如：https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxxxxx&#10;或飞书 / 钉钉 / Bark / 自定义 Webhook URL"
                  @input="debouncedSaveWebhook()"
                  @blur="autoSaveWebhook()"
                ></textarea>
              </div>

              <div v-if="['auto', 'feishu', 'dingtalk'].includes(webhook.type)" class="form-field-row">
                <label class="field-label">加签密钥 Secret <span class="muted-hint">(选填，仅飞书/钉钉机器人开启签名校验时填写)</span></label>
                <input
                  type="password"
                  v-model="webhook.secret"
                  class="webhook-input"
                  placeholder="SEC... (未开启加签请留空)"
                  @input="debouncedSaveWebhook()"
                  @blur="autoSaveWebhook()"
                >
              </div>

              <div class="webhook-extra-row">
                <label class="toggle-control-label">
                  <input type="checkbox" v-model="webhook.notify_fail" class="custom-chk" @change="autoSaveWebhook()">
                  <span>核验到余票但占座受阻时（如账号存在未支付订单）也推送告警</span>
                </label>

                <button
                  type="button"
                  class="btn-test-webhook"
                  :disabled="testingWebhook || !webhook.url.trim()"
                  @click="handleTestWebhook"
                >
                  {{ testingWebhook ? '正在发送...' : '📨 发送测试通知' }}
                </button>
              </div>
            </div>

            <div class="webhook-tips-box">
              推送内容包含：监控航线、出行日期、核验真实航班号、起降时刻、乘机人、锁单订单号、待付税费金额及 30 分钟内微信收银台直达链接。
            </div>
          </div>
        </div>

        <!-- ==================== TAB 3：全网普查 (极简一体化) ==================== -->
        <div v-show="activeTab === 'all'" class="tab-content">
          <div class="patrol-unified-card">
            <div class="unified-card-row">
              <label class="toggle-control-label">
                <input 
                  type="checkbox" 
                  :checked="switches.all_enabled" 
                  @change="onSwitchChange('all_enabled', $event.target.checked)"
                  class="custom-chk green-chk"
                >
                <span class="bold-label">每日定时自动普查 (全网 {{ totalAllRoutesCount }} 航线)</span>
              </label>

              <button 
                type="button" 
                class="btn-trigger-action all-trigger-btn"
                :disabled="patrolState.running"
                @click="triggerManual('all')"
                :title="`立即对全网 ${totalAllRoutesCount} 条直飞航线发起全量普查`"
              >
                <span>{{ patrolState.running && patrolState.mode === 'all' ? '普查中...' : '▶ 立即全网普查' }}</span>
              </button>
            </div>

            <div class="unified-card-row time-row-sub">
              <span class="time-label-clean">执行时间:</span>
              <div class="time-pills-row">
                <span 
                  v-for="(t, idx) in patrolTimes" 
                  :key="idx"
                  class="time-badge"
                >
                  <span>{{ t }}</span>
                  <button type="button" class="btn-time-remove" @click="removeTime(idx)">&times;</button>
                </span>

                <div v-if="patrolTimes.length < 3" class="time-add-wrap">
                  <input type="time" v-model="newTime" class="input-time-picker">
                  <button type="button" class="btn-time-add" @click="addTime">+ 添加</button>
                </div>
              </div>
            </div>
          </div>

          <!-- 实时进度条（区分运行中与本轮已完成，避免跑完 100% 仍显示「普查中」） -->
          <div
            v-if="patrolState.mode === 'all' && (patrolState.running || patrolState.percent > 0)"
            class="running-progress-card"
            :class="{ 'is-completed': !patrolState.running && patrolState.percent >= 100 }"
          >
            <div class="running-header">
              <span v-if="patrolState.running" class="running-text">
                🌐 全网大普查中: {{ currentRouteDisplay }} ({{ patrolState.completed }}/{{ patrolState.total || totalAllRoutesCount }})
              </span>
              <span v-else class="running-text">
                ✅ 本轮全网普查已完成 ({{ patrolState.completed || totalAllRoutesCount }}/{{ patrolState.total || totalAllRoutesCount }} · 已同步入库)
              </span>
              <span class="running-pct">{{ patrolState.percent }}%</span>
            </div>
            <div class="progress-track">
              <div class="progress-bar-inner all-bar" :style="{ width: `${patrolState.percent}%` }"></div>
            </div>
          </div>
        </div>

      </div>
    </div>

    <!-- 付款二维码弹窗 -->
    <PayQrModal 
      :visible="showPayModal"
      :order="currentPayingOrder"
      @close="showPayModal = false"
      @cancelled="onOrderCancelled"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue';
import { ICONS } from '../data/icons.js';
import { DIRECT_MAP } from '../data/routes-network.js';
import { CITY_METADATA } from '../data/city-meta.js';
import PayQrModal from './PayQrModal.vue';
import { 
  fetchPatrolHotRoutes,
  savePatrolHotRoutes,
  fetchPatrolTimes, 
  savePatrolTimes, 
  fetchPatrolSwitches, 
  savePatrolSwitches,
  fetchWebhookConfig,
  saveWebhookConfig,
  testWebhookPush,
  triggerPatrol,
  resetGrabStatus
} from '../api/patrol.js';
import { filterAndRankCities } from '../data/city-search.js';

const props = defineProps({
  visible: Boolean,
  patrolState: {
    type: Object,
    default: () => ({ running: false, mode: 'idle', completed: 0, total: 0, percent: 0, current_route: '' })
  },
  sniperState: {
    type: Object,
    default: () => ({ running: false, enabled: false, interval_seconds: 30, total_checks: 0, last_summary: '' })
  },
  routes: {
    type: Array,
    default: () => []
  }
});

const emit = defineEmits(['close', 'saved', 'triggered', 'expand-full']);

const activeTab = ref('hot');
const routes = ref([]);
const patrolTimes = ref(['09:00', '20:00']);
const switches = ref({ hot_enabled: false, all_enabled: false, sec_enabled: true });
const hotIntervalMinutes = ref(25);
const secIntervalSeconds = ref(30);
const secReleaseTime = ref('10:00');
const secNightPause = ref(true);
const showAdvanced = ref(false);
const autoSaving = ref(false);

const speedPresets = [
  { sec: 30, label: '🌿 30s', tip: '单次间隔30秒错峰轮询（多航线逐条+30s，遇超限自动静默冷却12分钟；10:00放票点自动卡点冲刺）' },
  { sec: 60, label: '🛡️ 60s', tip: '推荐长时间防风控档位（单次间隔60秒错峰轮询，稳定不触发查询次数超限）' },
  { sec: 300, label: '🐢 300s', tip: '5分钟超低频全天挂机养号（到10:00放票点依然会自动卡点冲刺！）' }
];

const isCustomInterval = computed(() =>
  !speedPresets.some(p => p.sec === Number(secIntervalSeconds.value))
);

const hasActiveGrabRoutes = computed(() =>
  routes.value.some(r => Number(r.auto_grab) === 1 && r.grab_status !== 'locked')
);

const totalAllRoutesCount = computed(() =>
  (props.routes && props.routes.length > 0)
    ? props.routes.length
    : (props.patrolState?.total > 0 ? props.patrolState.total : 397)
);

const webhook = ref({
  enabled: false,
  url: '',
  type: 'auto',
  secret: '',
  notify_fail: true
});
const testingWebhook = ref(false);

const newFrom = ref('杭州');
const newTo = ref('阿勒泰');
const newDate = ref('');
const newFlightNum = ref('');
const newTime = ref('12:00');

const originQuery = ref('');
const destQuery = ref('');

function filterOriginMethod(query) {
  originQuery.value = query;
}

function filterDestMethod(query) {
  destQuery.value = query;
}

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
const availableOrigins = computed(() => {
  const map = dynamicDirectMap.value;
  return Object.keys(map)
    .filter(c => (map[c] || []).length > 0)
    .sort((a, b) => (map[b] || []).length - (map[a] || []).length);
});

const filteredOrigins = computed(() => filterAndRankCities(availableOrigins.value, originQuery.value));

const availableDestsForNew = computed(() => dynamicDirectMap.value[newFrom.value] || []);

const filteredDests = computed(() => filterAndRankCities(availableDestsForNew.value, destQuery.value));

const currentRouteDisplay = computed(() => {
  const cr = props.patrolState.current_route;
  if (!cr) return '准备中...';
  if (Array.isArray(cr) && cr.length >= 2) {
    return `${cr[0]} ➔ ${cr[1]}`;
  }
  return String(cr);
});

watch(newFrom, (val) => {
  const dests = dynamicDirectMap.value[val] || [];
  if (!dests.includes(newTo.value)) {
    newTo.value = dests[0] || '';
  }
});

const showPayModal = ref(false);
const currentPayingOrder = ref({});

function toggleGrab(r) {
  if (r.grab_status === 'locked') return;
  r.auto_grab = r.auto_grab === 1 ? 0 : 1;
  if (r.auto_grab === 0) {
    r.last_check_info = '⏸ 已手动暂停盯盘';
  } else {
    r.last_check_info = '⚡ 已恢复，等待下一轮秒级核验...';
  }
  autoSaveRoutes(r.auto_grab === 1 ? '已开启该航线自动抢票' : '已暂停该航线抢票');
}

function openPayQr(r) {
  currentPayingOrder.value = {
    orderId: r.order_id,
    fromCity: r.from,
    toCity: r.to,
    flightDate: r.target_date || '已锁定出行日'
  };
  showPayModal.value = true;
}

function onOrderCancelled(ord) {
  const hit = routes.value.find(r => r.order_id === ord.orderId || (r.from === ord.fromCity && r.to === ord.toCity));
  if (hit) {
    hit.grab_status = 'idle';
    hit.order_id = '';
    hit.pay_url = '';
    hit.last_check_info = '订单已取消，恢复待命';
  }
}

async function resetGrab(r) {
  const doReset = async () => {
    try {
      await resetGrabStatus(r.from, r.to, r.id || null, r.target_date || null);
      r.grab_status = 'idle';
      r.order_id = '';
      r.pay_url = '';
      r.last_check_info = '已重置待命';
      if (typeof window !== 'undefined' && window.$toast) {
        window.$toast(`已重置【${r.from} ➔ ${r.to}】抢票状态`);
      }
    } catch (err) {
      alert('重置异常: ' + err.message);
    }
  };
  if (typeof window !== 'undefined' && window.$confirm) {
    const ok = await window.$confirm({
      title: '重置抢票状态',
      message: `确定要重置【${r.from} ➔ ${r.to}】的抢票锁单状态以继续监控吗？`,
      type: 'warning'
    });
    if (ok) await doReset();
  } else if (confirm(`确定要重置【${r.from} ➔ ${r.to}】的抢票锁单状态吗？`)) {
    await doReset();
  }
}

function mapRouteItem(item) {
  if (typeof item === 'object' && item !== null && !Array.isArray(item)) {
    return {
      id: item.id || null,
      from: item.from,
      to: item.to,
      name: item.name || `${item.from} ➔ ${item.to}`,
      target_date: item.target_date || '',
      flight_num: item.flight_num || '',
      auto_grab: Number(item.auto_grab) || 0,
      grab_status: item.grab_status || 'idle',
      order_id: item.order_id || '',
      pay_url: item.pay_url || '',
      locked_at: item.locked_at || '',
      last_check_info: item.last_check_info || ''
    };
  }
  if (Array.isArray(item) && item.length >= 2) {
    return {
      id: null,
      from: item[0],
      to: item[1],
      name: `${item[0]} ➔ ${item[1]}`,
      target_date: '',
      flight_num: '',
      auto_grab: 0,
      grab_status: 'idle',
      order_id: '',
      pay_url: '',
      locked_at: '',
      last_check_info: ''
    };
  }
  return null;
}

async function loadData() {
  try {
    const [hotRes, timesRes, swRes, whRes] = await Promise.all([
      fetchPatrolHotRoutes(),
      fetchPatrolTimes(),
      fetchPatrolSwitches(),
      fetchWebhookConfig().catch(() => null)
    ]);
    if (hotRes?.routes && Array.isArray(hotRes.routes)) {
      routes.value = hotRes.routes.map(mapRouteItem).filter(Boolean);
      if (hotRes.interval) {
        hotIntervalMinutes.value = hotRes.interval;
      }
    }
    if (timesRes?.times && Array.isArray(timesRes.times)) {
      patrolTimes.value = timesRes.times;
    }
    if (swRes?.switches) {
      switches.value = {
        hot_enabled: !!swRes.switches.hot_enabled,
        all_enabled: !!swRes.switches.all_enabled,
        sec_enabled: !!swRes.switches.sec_enabled
      };
      if (swRes.switches.sec_interval) {
        secIntervalSeconds.value = Math.max(30, Number(swRes.switches.sec_interval) || 30);
      }
      if (swRes.switches.sec_release_time) {
        secReleaseTime.value = swRes.switches.sec_release_time;
      }
      if (swRes.switches.sec_night_pause !== undefined) {
        secNightPause.value = !!swRes.switches.sec_night_pause;
      }
    }
    if (whRes?.webhook) {
      webhook.value = {
        enabled: !!whRes.webhook.enabled,
        url: whRes.webhook.url || '',
        type: whRes.webhook.type || 'auto',
        secret: whRes.webhook.secret || '',
        notify_fail: whRes.webhook.notify_fail !== false
      };
    }
  } catch (e) {
    console.error('加载监控配置异常:', e);
  }
}

// 弹窗打开时，每 1.8 秒静默同步每行最新核验状态与锁单结果（正在保存中时跳过以防竞态覆盖）
let modalRefreshTimer = null;
let routeDebounceTimer = null;
let webhookDebounceTimer = null;
let isSavingRoutes = false;

async function refreshCheckStatusSilently() {
  if (!props.visible || isSavingRoutes) return;
  if (!hasActiveGrabRoutes.value && !props.sniperState?.running) return;
  try {
    const hotRes = await fetchPatrolHotRoutes();
    if (hotRes?.routes && Array.isArray(hotRes.routes)) {
      hotRes.routes.forEach(srv => {
        const local = routes.value.find(
          r => (r.id && srv.id && r.id === srv.id) ||
               (r.from === srv.from && r.to === srv.to && (r.target_date || '') === (srv.target_date || '') && (r.flight_num || '').toUpperCase() === (srv.flight_num || '').toUpperCase())
        );
        if (local) {
          if (srv.id && !local.id) local.id = srv.id;
          if (srv.last_check_info) local.last_check_info = srv.last_check_info;
          if (srv.grab_status === 'locked') {
            local.grab_status = 'locked';
            local.order_id = srv.order_id || local.order_id;
            local.pay_url = srv.pay_url || local.pay_url;
            local.locked_at = srv.locked_at || local.locked_at;
          }
        }
      });
    }
  } catch (_) {}
}

onMounted(() => {
  loadData();
});

watch(() => props.visible, (val) => {
  if (val) {
    loadData();
    if (!modalRefreshTimer) {
      modalRefreshTimer = setInterval(refreshCheckStatusSilently, 1800);
    }
  } else if (modalRefreshTimer) {
    clearInterval(modalRefreshTimer);
    modalRefreshTimer = null;
  }
});

onUnmounted(() => {
  if (modalRefreshTimer) {
    clearInterval(modalRefreshTimer);
    modalRefreshTimer = null;
  }
  if (routeDebounceTimer) clearTimeout(routeDebounceTimer);
  if (webhookDebounceTimer) clearTimeout(webhookDebounceTimer);
});

function buildRoutesPayload() {
  return routes.value.map(r => ({
    from: r.from,
    to: r.to,
    name: r.name || `${r.from} ➔ ${r.to}`,
    target_date: r.target_date || '',
    flight_num: (r.flight_num || '').trim().toUpperCase(),
    auto_grab: r.auto_grab ? 1 : 0,
    grab_status: r.grab_status || 'idle',
    order_id: r.order_id || '',
    pay_url: r.pay_url || '',
    locked_at: r.locked_at || '',
    last_check_info: r.last_check_info || ''
  }));
}

async function autoSaveRoutes(toastMsg = '') {
  if (routeDebounceTimer) {
    clearTimeout(routeDebounceTimer);
    routeDebounceTimer = null;
  }
  isSavingRoutes = true;
  autoSaving.value = true;
  try {
    const res = await savePatrolHotRoutes(buildRoutesPayload(), hotIntervalMinutes.value);
    if (res?.routes && Array.isArray(res.routes)) {
      res.routes.forEach(srv => {
        const local = routes.value.find(
          r => r.from === srv.from && r.to === srv.to && (r.target_date || '') === (srv.target_date || '') && (r.flight_num || '').toUpperCase() === (srv.flight_num || '').toUpperCase()
        );
        if (local && srv.id) local.id = srv.id;
      });
    }
    emit('saved');
    if (toastMsg && typeof window !== 'undefined' && window.$toast) {
      window.$toast(toastMsg);
    }
  } catch (e) {
    console.error('自动保存监控航线失败:', e);
  } finally {
    isSavingRoutes = false;
    setTimeout(() => { autoSaving.value = false; }, 260);
  }
}

function debouncedSaveRoutes() {
  if (routeDebounceTimer) clearTimeout(routeDebounceTimer);
  routeDebounceTimer = setTimeout(() => {
    autoSaveRoutes();
  }, 450);
}

async function autoSaveSwitches(toastMsg = '') {
  const safeSec = Math.max(30, Math.min(7200, Number(secIntervalSeconds.value) || 30));
  secIntervalSeconds.value = safeSec;
  const cleanRelTime = (secReleaseTime.value || '10:00').trim() || '10:00';
  autoSaving.value = true;
  try {
    await savePatrolSwitches(
      false,
      switches.value.all_enabled,
      hasActiveGrabRoutes.value,
      safeSec,
      cleanRelTime,
      secNightPause.value
    );
    emit('saved');
    if (toastMsg && typeof window !== 'undefined' && window.$toast) {
      window.$toast(toastMsg);
    }
  } catch (e) {
    console.error('自动保存抢票策略失败:', e);
  } finally {
    setTimeout(() => { autoSaving.value = false; }, 260);
  }
}

function handleCustomIntervalChange() {
  const raw = Number(secIntervalSeconds.value);
  if (!Number.isFinite(raw) || raw < 30) {
    secIntervalSeconds.value = 30;
    autoSaveSwitches('为防止触发长龙账号风控，查票间隔最低为 30 秒，已自动设为 30s');
    return;
  }
  const clamped = Math.min(7200, Math.round(raw));
  secIntervalSeconds.value = clamped;
  autoSaveSwitches(`已切换为 ${clamped}s 自定义间隔`);
}

function selectIntervalPreset(sec) {
  const safeSec = Math.max(30, Number(sec) || 30);
  secIntervalSeconds.value = safeSec;
  autoSaveSwitches(`已切换为 ${safeSec}s 查票间隔`);
}

async function autoSaveWebhook() {
  if (webhookDebounceTimer) {
    clearTimeout(webhookDebounceTimer);
    webhookDebounceTimer = null;
  }
  // 若粘贴了有效 Webhook 地址且原本尚未开启，自动顺手勾上推送开关省一次点击
  if (webhook.value.url.trim().startsWith('http') && !webhook.value.enabled) {
    webhook.value.enabled = true;
  }
  autoSaving.value = true;
  try {
    await saveWebhookConfig(webhook.value);
  } catch (e) {
    console.error('自动保存 Webhook 失败:', e);
  } finally {
    setTimeout(() => { autoSaving.value = false; }, 260);
  }
}

function debouncedSaveWebhook() {
  if (webhookDebounceTimer) clearTimeout(webhookDebounceTimer);
  webhookDebounceTimer = setTimeout(() => {
    autoSaveWebhook();
  }, 500);
}

function addRoute() {
  if (!newFrom.value || !newTo.value) return;
  const cleanDate = (newDate.value || '').trim();
  const cleanFnum = (newFlightNum.value || '').trim().toUpperCase();
  const exists = routes.value.some(
    r => r.from === newFrom.value && r.to === newTo.value && (r.target_date || '') === cleanDate && (r.flight_num || '').toUpperCase() === cleanFnum
  );
  if (exists) {
    if (typeof window !== 'undefined' && window.$toast) {
      window.$toast(`该监控项已存在: ${newFrom.value} ➔ ${newTo.value} ${cleanDate}`);
    }
    return;
  }
  routes.value.unshift({
    id: null,
    from: newFrom.value,
    to: newTo.value,
    name: `${newFrom.value} ➔ ${newTo.value}`,
    target_date: cleanDate,
    flight_num: cleanFnum,
    auto_grab: 1,
    grab_status: 'idle',
    order_id: '',
    pay_url: '',
    locked_at: '',
    last_check_info: '⚡ 已启动，正在发起秒级核验...'
  });
  newFlightNum.value = '';
  autoSaveRoutes(`⚡ 已添加【${newFrom.value} ➔ ${newTo.value}】并自动启动秒级抢票！`);
}

function removeRoute(idx) {
  const removed = routes.value[idx];
  routes.value.splice(idx, 1);
  autoSaveRoutes(removed ? `已移除【${removed.from} ➔ ${removed.to}】` : '');
}

async function addTime() {
  if (!newTime.value) return;
  if (patrolTimes.value.includes(newTime.value)) return;
  if (patrolTimes.value.length >= 3) return;
  patrolTimes.value.push(newTime.value);
  patrolTimes.value.sort();
  autoSaving.value = true;
  try {
    await savePatrolTimes(patrolTimes.value);
  } finally {
    setTimeout(() => { autoSaving.value = false; }, 260);
  }
}

async function removeTime(idx) {
  patrolTimes.value.splice(idx, 1);
  autoSaving.value = true;
  try {
    await savePatrolTimes(patrolTimes.value);
  } finally {
    setTimeout(() => { autoSaving.value = false; }, 260);
  }
}

function onSwitchChange(key, checked) {
  switches.value[key] = checked;
  autoSaveSwitches();
}

async function handleTestWebhook() {
  if (!webhook.value.url.trim()) return;
  testingWebhook.value = true;
  try {
    await autoSaveWebhook();
    await testWebhookPush(webhook.value);
    if (typeof window !== 'undefined' && window.$dialog) {
      window.$dialog('测试推送成功', 'Webhook 测试消息已成功送达目标地址（配置已自动保存），请查看群机器人或手机通知！', 'success');
    } else if (typeof window !== 'undefined' && window.$toast) {
      window.$toast('Webhook 测试消息发送成功！');
    }
  } catch (err) {
    if (typeof window !== 'undefined' && window.$dialog) {
      window.$dialog('Webhook 测试失败', err.message || '请检查 Webhook URL 或加签密钥是否正确', 'error');
    } else {
      alert('测试失败: ' + err.message);
    }
  } finally {
    testingWebhook.value = false;
  }
}

async function triggerManual(mode) {
  try {
    const res = await triggerPatrol(mode);
    if (res && res.ok) {
      emit('triggered', mode);
      if (mode === 'all') {
        emit('expand-full');
      }
    } else {
      const err = res?.error || '';
      if (err.includes('过期') || err.includes('100001') || err.includes('未登录') || err.includes('失效') || err.includes('授权') || err.includes('400')) {
        emit('close');
        if (typeof window !== 'undefined' && window.$openAuthModal) {
          window.$openAuthModal(true);
        }
        return;
      }
      if (typeof window !== 'undefined' && window.$dialog) {
        window.$dialog('提示', err || '未能成功触发巡检', 'warning');
      } else {
        alert(err || '未能成功触发巡检');
      }
    }
  } catch (e) {
    const msg = e.message || '';
    if (typeof window !== 'undefined' && window.$dialog) {
      window.$dialog('操作失败', msg || '网络请求异常', 'error');
    } else {
      alert(msg || '触发失败');
    }
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.6);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
}

.modal-card {
  background: #ffffff;
  border-radius: 16px;
  box-shadow: 0 24px 48px -12px rgba(15, 23, 42, 0.25);
  border: 1px solid rgba(226, 232, 240, 0.8);
  width: 100%;
  max-width: 680px;
  max-height: 88vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  animation: modalPop 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}

.modal-header {
  padding: 14px 18px;
  border-bottom: 1px solid #f1f5f9;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-title-box {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 800;
  font-size: 1.02rem;
  color: #0f172a;
}

.header-radar-icon {
  display: inline-flex;
  color: #0284c7;
}

.autosave-pill {
  font-size: 0.7rem;
  font-weight: 700;
  color: #059669;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  padding: 2px 8px;
  border-radius: 999px;
  transition: all 0.2s;
}
.autosave-pill.saving {
  color: #0284c7;
  background: #e0f2fe;
  border-color: #7dd3fc;
}

.btn-gear-toggle {
  height: 26px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid #cbd5e1;
  background: #ffffff;
  font-size: 0.72rem;
  font-weight: 700;
  color: #475569;
  cursor: pointer;
  transition: all 0.18s;
}
.btn-gear-toggle:hover,
.btn-gear-toggle.active {
  border-color: #0284c7;
  color: #0284c7;
  background: #f0f9ff;
}

.btn-modal-close {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: none;
  background: #f1f5f9;
  color: #64748b;
  font-size: 1.2rem;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}
.btn-modal-close:hover {
  background: #e2e8f0;
  color: #0f172a;
}

.modal-tabs-wrapper {
  padding: 10px 18px 0;
  background: #ffffff;
}

.modal-tab-segmented {
  display: flex;
  background: #f1f5f9;
  padding: 3px;
  border-radius: 10px;
  gap: 4px;
}

.tab-pill {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 7px 10px;
  border-radius: 8px;
  border: none;
  background: transparent;
  font-size: 0.8rem;
  font-weight: 700;
  color: #64748b;
  cursor: pointer;
  transition: all 0.2s ease;
}

.tab-pill.active {
  background: #ffffff;
  color: #0284c7;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.webhook-on-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #10b981;
  display: inline-block;
}

.modal-body {
  padding: 14px 18px;
  overflow-y: auto;
  flex: 1;
}

.tab-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* 秒级监控控制卡片 */
.sniper-config-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  transition: all 0.2s;
}

.sniper-config-card.is-sniper-active {
  background: linear-gradient(135deg, #f0f9ff 0%, #ecfdf5 100%);
  border-color: #7dd3fc;
}

.sniper-top-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.sniper-title-text {
  font-size: 0.84rem;
  font-weight: 800;
  color: #0f172a;
}

.sniper-interval-box {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 0.76rem;
  color: #475569;
  font-weight: 600;
}

.input-seconds {
  width: 48px;
  height: 26px;
  text-align: center;
  border: 1px solid #94a3b8;
  border-radius: 6px;
  font-size: 0.8rem;
  font-weight: 800;
  color: #0284c7;
  background: #ffffff;
  outline: none;
}
.input-seconds:focus {
  border-color: #0284c7;
}

.quick-sec-pills {
  display: inline-flex;
  gap: 3px;
  margin-left: 2px;
}

.sec-preset-btn {
  height: 24px;
  padding: 0 6px;
  border-radius: 5px;
  border: 1px solid #cbd5e1;
  background: #ffffff;
  font-size: 0.7rem;
  font-weight: 700;
  color: #475569;
  cursor: pointer;
}
.sec-preset-btn.active {
  background: #0284c7;
  color: #ffffff;
  border-color: #0284c7;
}

.sniper-release-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding: 5px 8px;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid rgba(186, 230, 253, 0.75);
  border-radius: 7px;
  font-size: 0.74rem;
}

.release-time-box {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.release-tag {
  font-weight: 700;
  color: #0369a1;
}

.input-release-time {
  height: 24px;
  padding: 0 6px;
  border: 1px solid #7dd3fc;
  border-radius: 5px;
  font-size: 0.76rem;
  font-weight: 800;
  color: #0284c7;
  background: #ffffff;
  outline: none;
}

.release-sub-hint {
  font-size: 0.7rem;
  color: #059669;
  font-weight: 600;
}

.night-guard-label {
  font-size: 0.73rem;
  font-weight: 600;
  color: #475569;
}

.sniper-live-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 6px;
  border-top: 1px dashed rgba(148, 163, 184, 0.35);
  font-size: 0.73rem;
  color: #475569;
}

.sniper-live-left {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  flex: 1;
}

.sniper-live-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.live-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #94a3b8;
  flex-shrink: 0;
}
.live-dot.running {
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.22);
}

.slow-label {
  font-size: 0.72rem !important;
  color: #64748b !important;
}

.count-tag {
  font-size: 0.75rem;
  font-weight: 700;
  color: #0369a1;
  background: #e0f2fe;
  padding: 2px 8px;
  border-radius: 6px;
}
.count-tag.green-tag {
  background: #ecfdf5;
  color: #047857;
}

.toggle-control-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.78rem;
  font-weight: 600;
  color: #334155;
  cursor: pointer;
}

.custom-chk {
  accent-color: #0284c7;
  width: 15px;
  height: 15px;
}
.custom-chk.green-chk {
  accent-color: #059669;
}

/* 添加航线栏 */
.add-route-strip {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  flex-wrap: wrap;
}

.city-pickers-row {
  display: flex;
  align-items: center;
  gap: 5px;
}

.modal-city-select {
  width: 126px;
  flex-shrink: 0;
}

:deep(.modal-city-select .el-select__wrapper) {
  min-height: 30px !important;
  height: 30px !important;
  padding: 0 8px !important;
  font-size: 0.8rem !important;
  font-weight: 700;
  border-radius: 6px !important;
  box-shadow: 0 0 0 1px #cbd5e1 inset !important;
}

.route-arrow-icon {
  font-size: 0.75rem;
  color: #94a3b8;
  font-weight: 700;
}

.add-date-picker {
  width: 132px !important;
}

.input-flightnum-clean {
  width: 92px;
  height: 30px;
  padding: 0 8px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 0.76rem;
  text-transform: uppercase;
  outline: none;
}
.input-flightnum-clean:focus {
  border-color: #0284c7;
}

.btn-add-action {
  height: 30px;
  padding: 0 12px;
  border: none;
  background: #0284c7;
  color: #ffffff;
  font-size: 0.78rem;
  font-weight: 700;
  border-radius: 6px;
  cursor: pointer;
  white-space: nowrap;
  margin-left: auto;
}
.btn-add-action:hover:not(:disabled) {
  background: #0369a1;
}
.btn-add-action:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 航线卡片列表 */
.route-cards-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 265px;
  overflow-y: auto;
  padding-right: 2px;
}

.route-card-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 8px 10px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  transition: all 0.2s;
}
.route-card-item.is-sniper-row {
  border-color: #bae6fd;
  background: #f8fdff;
}
.route-card-item.is-locked-card {
  border-color: #fda4af;
  background: #fff1f2;
}

.route-row-main {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.route-index {
  font-size: 0.72rem;
  font-weight: 800;
  color: #94a3b8;
  width: 18px;
}

.route-cities {
  display: flex;
  align-items: center;
  gap: 5px;
  font-weight: 800;
  font-size: 0.84rem;
  color: #0f172a;
  min-width: 108px;
}

.plane-sym {
  font-size: 0.74rem;
  color: #0284c7;
}

.route-grab-options {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
}

.patrol-el-date-picker {
  width: 132px !important;
}

.patrol-el-date-picker :deep(.el-input__wrapper) {
  height: 28px !important;
  line-height: 28px !important;
  padding: 0 6px !important;
  border-radius: 6px !important;
  font-size: 0.74rem !important;
  background-color: #ffffff !important;
  box-shadow: 0 0 0 1px #cbd5e1 inset !important;
}

.route-inline-fnum {
  width: 82px;
  height: 26px;
  padding: 0 6px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 0.73rem;
  font-weight: 700;
  color: #0f172a;
  text-transform: uppercase;
  background: #ffffff;
  outline: none;
}
.route-inline-fnum:focus {
  border-color: #0284c7;
}

.btn-grab-switch {
  height: 26px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #64748b;
  font-size: 0.72rem;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}
.btn-grab-switch.active {
  background: #0284c7;
  color: #ffffff;
  border-color: #0284c7;
}
.btn-grab-switch.locked {
  background: #e11d48;
  color: #ffffff;
  border-color: #e11d48;
}

.route-locked-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.btn-pay-now {
  height: 26px;
  padding: 0 9px;
  border-radius: 6px;
  border: none;
  background: #e11d48;
  color: #ffffff;
  font-size: 0.73rem;
  font-weight: 800;
  cursor: pointer;
}

.btn-reset-grab {
  height: 26px;
  padding: 0 6px;
  border-radius: 6px;
  border: 1px solid #fca5a5;
  background: #ffffff;
  color: #e11d48;
  font-size: 0.71rem;
  cursor: pointer;
}

.btn-remove-icon {
  width: 22px;
  height: 22px;
  border: none;
  background: transparent;
  color: #94a3b8;
  font-size: 1.1rem;
  cursor: pointer;
  border-radius: 4px;
  margin-left: auto;
}
.btn-remove-icon:hover {
  background: #fee2e2;
  color: #ef4444;
}

.route-check-subline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-left: 26px;
}

.check-info-badge {
  font-size: 0.71rem;
  color: #0369a1;
  background: #f0f9ff;
  padding: 1px 7px;
  border-radius: 4px;
}
.check-info-badge.locked-badge {
  color: #be123c;
  background: #ffe4e6;
  font-weight: 700;
}
.check-info-badge.waiting-badge {
  color: #047857;
  background: #ecfdf5;
  font-weight: 600;
}
.check-info-badge.waf-badge {
  color: #b45309;
  background: #fef3c7;
  font-weight: 600;
}

.route-inline-remark {
  width: 110px;
  border: none;
  background: transparent;
  font-size: 0.72rem;
  color: #94a3b8;
  text-align: right;
  outline: none;
}

/* Webhook 表单样式 */
.patrol-unified-card {
  display: flex;
  flex-direction: column;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 12px 14px;
  gap: 10px;
}

.unified-card-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.webhook-form-grid {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-top: 6px;
  border-top: 1px dashed #e2e8f0;
}

.form-field-row {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.field-label {
  font-size: 0.76rem;
  font-weight: 700;
  color: #334155;
}

.muted-hint {
  font-weight: 400;
  color: #64748b;
  font-size: 0.72rem;
}

.webhook-select,
.webhook-input,
.webhook-textarea {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 7px 10px;
  font-size: 0.78rem;
  color: #0f172a;
  background: #ffffff;
  outline: none;
  font-family: inherit;
}
.webhook-select:focus,
.webhook-input:focus,
.webhook-textarea:focus {
  border-color: #0284c7;
}

.webhook-extra-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.btn-test-webhook {
  height: 30px;
  padding: 0 12px;
  border-radius: 7px;
  border: 1px solid #0284c7;
  background: #f0f9ff;
  color: #0284c7;
  font-size: 0.76rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.18s;
}
.btn-test-webhook:hover:not(:disabled) {
  background: #0284c7;
  color: #ffffff;
}
.btn-test-webhook:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.webhook-tips-box {
  font-size: 0.72rem;
  color: #64748b;
  background: #ffffff;
  border: 1px dashed #cbd5e1;
  border-radius: 8px;
  padding: 7px 10px;
  line-height: 1.45;
}

/* 全网普查与通用样式 */
.unified-card-row.time-row-sub {
  justify-content: flex-start;
  gap: 10px;
  padding-top: 10px;
  border-top: 1px dashed #e2e8f0;
  flex-wrap: wrap;
}

.bold-label {
  font-size: 0.84rem;
  font-weight: 700;
  color: #0f172a;
}

.time-label-clean {
  font-size: 0.78rem;
  font-weight: 600;
  color: #475569;
}

.time-pills-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.time-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  background: #ffffff;
  border: 1px solid #a7f3d0;
  color: #047857;
  font-weight: 700;
  font-size: 0.78rem;
  border-radius: 6px;
}
.btn-time-remove {
  border: none;
  background: transparent;
  color: #059669;
  cursor: pointer;
  font-size: 0.9rem;
  padding: 0;
}

.time-add-wrap {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.input-time-picker {
  height: 26px;
  padding: 0 4px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 0.75rem;
}
.btn-time-add {
  height: 26px;
  padding: 0 8px;
  border: 1px solid #cbd5e1;
  background: #ffffff;
  border-radius: 6px;
  font-size: 0.75rem;
  font-weight: 600;
  cursor: pointer;
}

.empty-state-box {
  padding: 28px 16px;
  text-align: center;
  background: #f8fafc;
  border-radius: 10px;
  border: 1px dashed #e2e8f0;
}
.empty-title {
  font-weight: 700;
  font-size: 0.85rem;
  color: #475569;
}
.empty-sub {
  font-size: 0.74rem;
  color: #94a3b8;
  margin-top: 4px;
}

.running-progress-card {
  padding: 8px 12px;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  border-radius: 8px;
}
.running-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.75rem;
  font-weight: 700;
  color: #15803d;
  margin-bottom: 6px;
}
.progress-track {
  width: 100%;
  height: 6px;
  background: #dcfce7;
  border-radius: 3px;
  overflow: hidden;
}
.progress-bar-inner {
  height: 100%;
  transition: width 0.3s ease;
}
.hot-bar {
  background: linear-gradient(90deg, #0284c7, #38bdf8);
}
.all-bar {
  background: linear-gradient(90deg, #10b981, #059669);
}

.modal-footer {
  padding: 12px 18px;
  border-top: 1px solid #f1f5f9;
  background: #ffffff;
  display: flex;
  align-items: center;
  justify-content: flex-end;
}

.footer-actions-group {
  display: flex;
  align-items: center;
  gap: 8px;
}

.btn-trigger-action {
  height: 34px;
  padding: 0 14px;
  border: 1px solid #bbf7d0;
  background: #f0fdf4;
  color: #15803d;
  font-size: 0.8rem;
  font-weight: 700;
  border-radius: 8px;
  cursor: pointer;
}

.btn-save-primary {
  height: 34px;
  padding: 0 18px;
  border: none;
  background: #0284c7;
  color: #ffffff;
  font-size: 0.82rem;
  font-weight: 700;
  border-radius: 8px;
  cursor: pointer;
}
.btn-save-primary:hover {
  background: #0369a1;
}

@keyframes modalPop {
  from { opacity: 0; transform: scale(0.96); }
  to { opacity: 1; transform: scale(1); }
}
</style>
