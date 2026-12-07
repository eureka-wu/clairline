<template>
  <Teleport to="body">
    <div v-if="visible" class="rm-overlay" @click.self="$emit('close')">
      <div class="rm-modal">
        <!-- 顶栏 -->
        <div class="rm-header">
          <div class="rm-header-left">
            <span class="rm-header-badge" v-html="ICONS.plane"></span>
            <div>
              <div class="rm-title">长龙航线库管理</div>
              <div class="rm-subtitle">
                共收录 <strong>{{ totalCount }}</strong> 条航线
                <span class="rm-sep">·</span>
                系统内置 {{ seedCount }} 条
                <span class="rm-sep">·</span>
                新增收录 <strong style="color:#0284c7;">{{ customCount }}</strong> 条
              </div>
            </div>
          </div>
          <button type="button" class="rm-close-btn" @click="$emit('close')" v-html="ICONS.close"></button>
        </div>

        <div class="rm-body">
          <!-- 规则说明卡片（所有访客可见） -->
          <div class="rm-rule-box">
            <div class="rm-rule-title">
              <span class="rm-rule-icon" v-html="ICONS.shield"></span>
              <span>航线收录与官方验真规则</span>
            </div>
            <ul class="rm-rule-list">
              <li><strong>有真实航线才可添加：</strong>添加前将实时调用长龙航空官方畅飞卡接口核验，若无执飞航班或航线不存在，将直接提示<strong>查询失败并拒绝入库</strong>。</li>
              <li><strong>公开查看 · 登录操作：</strong>所有访客均可浏览完整航线库；新增或删除航线需先登录长龙会员账号（用于调用官方接口验真）。</li>
              <li><strong>实时生效与删除预警：</strong>新增成功后自动同步近 60 天放票日历并立即纳入筛选器、大盘与全网普查；删除航线会影响大盘与普查范围，请确认后谨慎操作。</li>
            </ul>
          </div>

          <!-- 添加航线表单 -->
          <div class="rm-add-card">
            <div class="rm-section-head">
              <span class="rm-section-title">添加长龙新航线（官方接口实时验真）</span>
              <span v-if="!authStatus?.is_logged_in" class="rm-guest-tip">
                当前未登录，
                <button type="button" class="rm-inline-link" @click="$emit('open-auth')">点此登录</button>
                后可验真添加
              </span>
            </div>

            <div class="rm-form-grid">
              <div class="rm-field">
                <label class="rm-label">出发城市</label>
                <div class="rm-input-row">
                  <el-select
                    v-model="fromCity"
                    filterable
                    allow-create
                    default-first-option
                    clearable
                    :filter-method="filterFromCity"
                    placeholder="搜索出发城市/拼音/三字码..."
                    class="custom-el-select rm-city-select"
                    popper-class="rm-city-select-popper"
                    :disabled="submitting"
                    @visible-change="(v) => { if (!v) fromCityQuery = ''; }"
                  >
                    <el-option
                      v-for="item in filteredFromCities"
                      :key="item.city"
                      :label="item.province ? `${item.city} (${item.province})` : `${item.city} (${item.iata})`"
                      :value="item.city"
                    >
                      <div class="rm-opt-row">
                        <span class="rm-opt-city">{{ item.city }}</span>
                        <span class="rm-opt-sub">{{ item.province ? `${item.province} · ${item.iata}` : item.iata }}</span>
                      </div>
                    </el-option>
                  </el-select>
                  <input
                    v-model.trim="fromIataInput"
                    class="rm-iata-input"
                    maxlength="3"
                    :placeholder="autoFromIata || '三字码'"
                    :title="autoFromIata ? `已自动匹配 ${autoFromIata}` : '若未自动匹配请填3位大写三字码如 HGH'"
                    :disabled="submitting"
                  />
                </div>
              </div>

              <button
                type="button"
                class="rm-swap-btn"
                title="互换出发与到达城市"
                :disabled="submitting"
                @click="swapAddCities"
              >⇄</button>

              <div class="rm-field">
                <label class="rm-label">目的城市</label>
                <div class="rm-input-row">
                  <el-select
                    v-model="toCity"
                    filterable
                    allow-create
                    default-first-option
                    clearable
                    :filter-method="filterToCity"
                    placeholder="搜索目的城市/拼音/三字码..."
                    class="custom-el-select rm-city-select"
                    popper-class="rm-city-select-popper"
                    :disabled="submitting"
                    @visible-change="(v) => { if (!v) toCityQuery = ''; }"
                  >
                    <el-option
                      v-for="item in filteredToCities"
                      :key="item.city"
                      :label="item.province ? `${item.city} (${item.province})` : `${item.city} (${item.iata})`"
                      :value="item.city"
                    >
                      <div class="rm-opt-row">
                        <span class="rm-opt-city">{{ item.city }}</span>
                        <span class="rm-opt-sub">{{ item.province ? `${item.province} · ${item.iata}` : item.iata }}</span>
                      </div>
                    </el-option>
                  </el-select>
                  <input
                    v-model.trim="toIataInput"
                    class="rm-iata-input"
                    maxlength="3"
                    :placeholder="autoToIata || '三字码'"
                    :title="autoToIata ? `已自动匹配 ${autoToIata}` : '若未自动匹配请填3位大写三字码如 XMN'"
                    :disabled="submitting"
                  />
                </div>
              </div>
            </div>

            <div class="rm-form-footer">
              <label class="rm-checkbox-label">
                <input type="checkbox" v-model="includeReturn" :disabled="submitting" />
                <span>同时校验并添加返程（双向）</span>
              </label>

              <button
                type="button"
                class="rm-submit-btn"
                :disabled="submitting"
                @click="handleAddRoute"
              >
                <span v-if="submitting" class="rm-btn-spinner"></span>
                <span>{{ submitting ? '正在向长龙官方验真...' : '官方验真并添加' }}</span>
              </button>
            </div>

            <div v-if="feedback.text" class="rm-feedback" :class="feedback.type">
              {{ feedback.text }}
            </div>
          </div>

          <!-- 已收录航线列表 -->
          <div class="rm-list-section">
            <div class="rm-list-toolbar">
              <div class="rm-search-wrap">
                <span class="rm-search-icon" v-html="ICONS.search"></span>
                <input
                  v-model.trim="searchQuery"
                  class="rm-search-input"
                  placeholder="搜索城市、三字码或航班号（如 杭州 / HGH / GJ8）..."
                />
              </div>
              <div class="rm-filter-pills">
                <button
                  type="button"
                  class="rm-filter-pill"
                  :class="{ active: filterMode === 'all' }"
                  @click="filterMode = 'all'"
                >
                  全部 ({{ routes.length }})
                </button>
                <button
                  type="button"
                  class="rm-filter-pill"
                  :class="{ active: filterMode === 'custom' }"
                  @click="filterMode = 'custom'"
                >
                  仅看新增 ({{ customCount }})
                </button>
              </div>
            </div>

            <div v-if="loading" class="rm-empty">正在加载数据库航线列表...</div>
            <div v-else-if="filteredRoutes.length === 0" class="rm-empty">
              未匹配到符合条件的航线
            </div>
            <div v-else class="rm-list-scroll">
              <div
                v-for="item in filteredRoutes"
                :key="`${item.from}-${item.to}`"
                class="rm-route-row"
              >
                <div class="rm-route-main">
                  <div class="rm-route-cities">
                    <span class="rm-city-name">{{ item.from }}</span>
                    <span v-if="item.fromIata" class="rm-iata-badge">{{ item.fromIata }}</span>
                    <span class="rm-arrow">➔</span>
                    <span class="rm-city-name">{{ item.to }}</span>
                    <span v-if="item.toIata" class="rm-iata-badge">{{ item.toIata }}</span>
                    <span class="rm-source-tag" :class="item.source === 'custom' ? 'is-custom' : 'is-seed'">
                      {{ item.source === 'custom' ? '新增' : '内置' }}
                    </span>
                  </div>
                  <div class="rm-route-meta">
                    <span v-if="item.availableDaysCount > 0" class="rm-avail-tag">
                      {{ item.availableDaysCount }} 天可兑
                    </span>
                    <span v-else class="rm-noavail-tag">暂无可兑日</span>
                    <span v-if="item.flights && item.flights.length > 0" class="rm-flights-text">
                      班次: {{ item.flights.slice(0, 3).map(f => f.flightNo).join(' / ') }}{{ item.flights.length > 3 ? ` 等${item.flights.length}班` : '' }}
                    </span>
                    <span v-else class="rm-flights-text">已通过官方验真（班次随查票自动补充）</span>
                  </div>
                </div>

                <button
                  type="button"
                  class="rm-del-btn"
                  :disabled="deletingKey === `${item.from}-${item.to}`"
                  @click="handleDeleteRoute(item)"
                  title="删除该航线（需登录并确认）"
                >
                  {{ deletingKey === `${item.from}-${item.to}` ? '删除中...' : '删除' }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch } from 'vue';
import { ICONS } from '../data/icons.js';
import { CITY_METADATA } from '../data/city-meta.js';
import { fetchManagedRoutes, addVerifiedRoute, deleteManagedRoute } from '../api/routes.js';

const props = defineProps({
  visible: Boolean,
  authStatus: {
    type: Object,
    default: () => ({ is_logged_in: false })
  }
});

const emit = defineEmits(['close', 'updated', 'open-auth']);

const loading = ref(false);
const routes = ref([]);
const citiesCatalog = ref([]);
const totalCount = ref(0);
const seedCount = ref(0);
const customCount = ref(0);

const fromCity = ref('');
const toCity = ref('');
const fromIataInput = ref('');
const toIataInput = ref('');
const fromCityQuery = ref('');
const toCityQuery = ref('');
const includeReturn = ref(true);
const submitting = ref(false);
const deletingKey = ref('');
const searchQuery = ref('');
const filterMode = ref('all');
const feedback = ref({ type: '', text: '' });

// 与外部筛选栏保持一致的城市排序与拼音/省份检索体验（长龙核心枢纽排在前面）
const enrichedCities = computed(() => {
  const hubOrder = Object.keys(CITY_METADATA);
  const rankMap = {};
  hubOrder.forEach((c, idx) => { rankMap[c] = idx; });

  return citiesCatalog.value
    .map(c => {
      const meta = CITY_METADATA[c.city] || {};
      return {
        city: c.city,
        iata: c.iata,
        province: meta.province || '',
        pinyin: (meta.pinyin || '').toLowerCase(),
        rank: rankMap[c.city] !== undefined ? rankMap[c.city] : 9999
      };
    })
    .sort((a, b) => (a.rank !== b.rank ? a.rank - b.rank : a.city.localeCompare(b.city, 'zh-CN')));
});

function matchCityQuery(item, q) {
  if (!q) return true;
  return (
    item.city.toLowerCase().includes(q) ||
    item.iata.toLowerCase().includes(q) ||
    item.province.toLowerCase().includes(q) ||
    item.pinyin.includes(q)
  );
}

const filteredFromCities = computed(() => {
  const q = fromCityQuery.value.trim().toLowerCase();
  return enrichedCities.value.filter(item => matchCityQuery(item, q));
});

const filteredToCities = computed(() => {
  const q = toCityQuery.value.trim().toLowerCase();
  return enrichedCities.value.filter(item => matchCityQuery(item, q));
});

function filterFromCity(q) {
  fromCityQuery.value = q || '';
}

function filterToCity(q) {
  toCityQuery.value = q || '';
}

const cityToIataMap = computed(() => {
  const m = {};
  for (const item of citiesCatalog.value) {
    if (item.city && item.iata) m[item.city] = item.iata;
  }
  return m;
});

const autoFromIata = computed(() => cityToIataMap.value[fromCity.value] || '');
const autoToIata = computed(() => cityToIataMap.value[toCity.value] || '');

const filteredRoutes = computed(() => {
  let list = routes.value;
  if (filterMode.value === 'custom') {
    list = list.filter(r => r.source === 'custom');
  }
  const q = searchQuery.value.trim().toLowerCase();
  if (!q) return list;
  return list.filter(r => {
    const fStr = (r.flights || []).map(f => f.flightNo).join(' ');
    return (
      (r.from || '').toLowerCase().includes(q) ||
      (r.to || '').toLowerCase().includes(q) ||
      (r.fromIata || '').toLowerCase().includes(q) ||
      (r.toIata || '').toLowerCase().includes(q) ||
      fStr.toLowerCase().includes(q)
    );
  });
});

async function loadRoutes() {
  loading.value = true;
  try {
    const res = await fetchManagedRoutes();
    if (res && res.ok) {
      routes.value = res.routes || [];
      citiesCatalog.value = res.cities || [];
      totalCount.value = res.total ?? routes.value.length;
      seedCount.value = res.seedCount ?? 0;
      customCount.value = res.customCount ?? 0;
    }
  } catch (e) {
    feedback.value = { type: 'error', text: '加载航线列表失败: ' + (e.message || '网络异常') };
  } finally {
    loading.value = false;
  }
}

watch(() => props.visible, (val) => {
  if (val) {
    feedback.value = { type: '', text: '' };
    loadRoutes();
  }
});

function swapAddCities() {
  const tmpC = fromCity.value;
  const tmpI = fromIataInput.value;
  fromCity.value = toCity.value;
  fromIataInput.value = toIataInput.value;
  toCity.value = tmpC;
  toIataInput.value = tmpI;
}

async function handleAddRoute() {
  feedback.value = { type: '', text: '' };
  if (!props.authStatus?.is_logged_in) {
    if (window.$toast) window.$toast('请先登录长龙会员账号后再执行官方验真添加！');
    emit('open-auth');
    return;
  }
  if (!fromCity.value || !toCity.value) {
    feedback.value = { type: 'error', text: '请填写完整的出发城市与目的城市' };
    return;
  }
  if (fromCity.value === toCity.value) {
    feedback.value = { type: 'error', text: '出发城市与目的城市不能相同' };
    return;
  }

  submitting.value = true;
  try {
    const res = await addVerifiedRoute({
      fromCity: fromCity.value,
      toCity: toCity.value,
      fromIata: (fromIataInput.value || autoFromIata.value || '').toUpperCase(),
      toIata: (toIataInput.value || autoToIata.value || '').toUpperCase(),
      includeReturn: includeReturn.value
    });
    if (res && res.ok) {
      feedback.value = { type: 'success', text: res.message || '航线验真通过并添加成功！' };
      fromIataInput.value = '';
      toIataInput.value = '';
      await loadRoutes();
      emit('updated');
    } else {
      feedback.value = { type: 'error', text: res?.error || '查询失败：无法添加该航线' };
      if (res?.needLogin || res?.authExpired) {
        emit('open-auth');
      }
    }
  } catch (e) {
    feedback.value = { type: 'error', text: '请求异常：' + (e.message || '网络错误') };
  } finally {
    submitting.value = false;
  }
}

async function handleDeleteRoute(item) {
  if (!props.authStatus?.is_logged_in) {
    if (window.$toast) window.$toast('删除航线需先登录长龙会员账号！');
    emit('open-auth');
    return;
  }

  const isSeed = item.source !== 'custom';
  const warnTitle = isSeed ? '高危操作预警：删除系统内置航线' : '确认删除航线';
  const warnMessage = isSeed
    ? `⚠️ 您正在删除【系统内置航线：${item.from} ➔ ${item.to}】！\n\n删除后，该航线将从首页大盘、城市筛选框与全网普查中彻底移除（网页端将同步影响所有访客；本地桌面版仅影响当前电脑），且对应放票日历缓存也会一并清理。如需恢复需重新通过官方验真添加。\n\n确定要继续删除吗？`
    : `⚠️ 确定要删除新增航线【${item.from} ➔ ${item.to}】吗？\n\n删除后该航线及对应放票日历缓存将被立即移除。`;

  const confirmed = window.$confirm
    ? await window.$confirm({
        title: warnTitle,
        message: warnMessage,
        type: 'warning',
        confirmText: isSeed ? '我已知晓风险，确认删除' : '确认删除',
        cancelText: '取消'
      })
    : window.confirm(warnMessage);

  if (!confirmed) return;

  const key = `${item.from}-${item.to}`;
  deletingKey.value = key;
  feedback.value = { type: '', text: '' };
  try {
    const res = await deleteManagedRoute(item.from, item.to);
    if (res && res.ok) {
      feedback.value = { type: 'success', text: res.message || `已删除航线【${item.from} ➔ ${item.to}】` };
      await loadRoutes();
      emit('updated');
    } else {
      feedback.value = { type: 'error', text: res?.error || '删除失败' };
      if (res?.needLogin) emit('open-auth');
    }
  } catch (e) {
    feedback.value = { type: 'error', text: '删除请求异常：' + (e.message || '网络错误') };
  } finally {
    deletingKey.value = '';
  }
}
</script>

<style scoped>
.rm-overlay {
  position: fixed;
  inset: 0;
  z-index: 2000;
  background: rgba(15, 23, 42, 0.56);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}

.rm-modal {
  width: 100%;
  max-width: 760px;
  max-height: 88vh;
  background: #ffffff;
  border-radius: 16px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 24px 54px rgba(15, 23, 42, 0.24);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.rm-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid #f1f5f9;
  background: #f8fafc;
}

.rm-header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.rm-header-badge {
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

.rm-title {
  font-size: 1.02rem;
  font-weight: 800;
  color: #0f172a;
}

.rm-subtitle {
  font-size: 0.76rem;
  color: #64748b;
  margin-top: 2px;
}

.rm-sep {
  margin: 0 5px;
  color: #cbd5e1;
}

.rm-close-btn {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  border: none;
  background: #e2e8f0;
  color: #475569;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
}
.rm-close-btn:hover {
  background: #cbd5e1;
  color: #0f172a;
}

.rm-body {
  padding: 16px 20px 18px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* 规则卡片 */
.rm-rule-box {
  background: linear-gradient(135deg, #f0f9ff 0%, #f8fafc 100%);
  border: 1px solid #bae6fd;
  border-radius: 12px;
  padding: 12px 14px;
}

.rm-rule-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.84rem;
  font-weight: 800;
  color: #0369a1;
  margin-bottom: 6px;
}

.rm-rule-icon {
  display: inline-flex;
  align-items: center;
}

.rm-rule-list {
  margin: 0;
  padding-left: 18px;
  font-size: 0.76rem;
  color: #334155;
  line-height: 1.55;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

/* 添加表单 */
.rm-add-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 14px;
}

.rm-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}

.rm-section-title {
  font-size: 0.86rem;
  font-weight: 800;
  color: #0f172a;
}

.rm-guest-tip {
  font-size: 0.74rem;
  color: #b45309;
  background: #fef3c7;
  padding: 2px 8px;
  border-radius: 6px;
}

.rm-inline-link {
  border: none;
  background: none;
  padding: 0;
  color: #0284c7;
  font-weight: 800;
  cursor: pointer;
  text-decoration: underline;
  font-size: inherit;
}

.rm-form-grid {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: end;
  gap: 10px;
}

.rm-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.rm-label {
  font-size: 0.74rem;
  font-weight: 700;
  color: #475569;
}

.rm-input-row {
  display: flex;
  align-items: center;
  gap: 6px;
}

.rm-city-select {
  flex: 1;
  min-width: 0;
}

:deep(.rm-city-select .el-select__wrapper) {
  height: 36px;
  min-height: 36px;
  border-radius: 8px !important;
  font-weight: 700;
  box-shadow: 0 0 0 1px #cbd5e1 inset !important;
}

:deep(.rm-city-select .el-select__wrapper.is-focused) {
  box-shadow: 0 0 0 1.5px #0284c7 inset !important;
}

.rm-opt-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  gap: 10px;
}

.rm-opt-city {
  font-weight: 700;
  color: #0f172a;
}

.rm-opt-sub {
  font-size: 0.74rem;
  color: #64748b;
}

.rm-iata-input {
  width: 72px;
  height: 36px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 0 8px;
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
  text-align: center;
  color: #0369a1;
  background: #f8fafc;
  outline: none;
}
.rm-iata-input:focus {
  border-color: #0284c7;
  background: #ffffff;
}

.rm-swap-btn {
  height: 36px;
  width: 36px;
  border-radius: 8px;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #475569;
  font-size: 1rem;
  cursor: pointer;
  transition: all 0.15s;
}
.rm-swap-btn:hover {
  background: #e0f2fe;
  border-color: #38bdf8;
  color: #0284c7;
}

.rm-form-footer {
  margin-top: 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.rm-checkbox-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.78rem;
  color: #334155;
  cursor: pointer;
  user-select: none;
}

.rm-submit-btn {
  height: 36px;
  padding: 0 18px;
  border-radius: 8px;
  border: none;
  background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
  color: #ffffff;
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  box-shadow: 0 4px 12px rgba(2, 132, 199, 0.25);
  transition: all 0.15s;
}
.rm-submit-btn:hover:not(:disabled) {
  filter: brightness(1.06);
  transform: translateY(-1px);
}
.rm-submit-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.rm-btn-spinner {
  width: 13px;
  height: 13px;
  border: 2px solid rgba(255, 255, 255, 0.45);
  border-top-color: #ffffff;
  border-radius: 50%;
  animation: rmSpin 0.75s linear infinite;
}

@keyframes rmSpin {
  to { transform: rotate(360deg); }
}

.rm-feedback {
  margin-top: 10px;
  padding: 8px 11px;
  border-radius: 8px;
  font-size: 0.78rem;
  font-weight: 600;
  line-height: 1.45;
}
.rm-feedback.success {
  background: #f0fdf4;
  border: 1px solid #86efac;
  color: #166534;
}
.rm-feedback.error {
  background: #fef2f2;
  border: 1px solid #fca5a5;
  color: #b91c1c;
}

/* 列表区 */
.rm-list-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.rm-list-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.rm-search-wrap {
  flex: 1;
  min-width: 220px;
  position: relative;
  display: flex;
  align-items: center;
}

.rm-search-icon {
  position: absolute;
  left: 10px;
  color: #94a3b8;
  display: inline-flex;
  pointer-events: none;
}

.rm-search-input {
  width: 100%;
  height: 34px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 0 10px 0 32px;
  font-size: 0.8rem;
  color: #0f172a;
  outline: none;
}
.rm-search-input:focus {
  border-color: #0284c7;
}

.rm-filter-pills {
  display: inline-flex;
  gap: 6px;
}

.rm-filter-pill {
  height: 32px;
  padding: 0 10px;
  border-radius: 8px;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #475569;
  font-size: 0.75rem;
  font-weight: 700;
  cursor: pointer;
}
.rm-filter-pill.active {
  background: #e0f2fe;
  border-color: #7dd3fc;
  color: #0369a1;
}

.rm-list-scroll {
  max-height: 290px;
  overflow-y: auto;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  divide-y: 1px solid #f1f5f9;
}

.rm-route-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border-bottom: 1px solid #f1f5f9;
  background: #ffffff;
}
.rm-route-row:last-child {
  border-bottom: none;
}
.rm-route-row:hover {
  background: #f8fafc;
}

.rm-route-main {
  min-width: 0;
  flex: 1;
}

.rm-route-cities {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.rm-city-name {
  font-size: 0.86rem;
  font-weight: 800;
  color: #0f172a;
}

.rm-iata-badge {
  font-size: 0.68rem;
  font-weight: 700;
  color: #64748b;
  background: #f1f5f9;
  padding: 1px 5px;
  border-radius: 4px;
}

.rm-arrow {
  color: #94a3b8;
  font-size: 0.8rem;
}

.rm-source-tag {
  font-size: 0.68rem;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 999px;
  margin-left: 4px;
}
.rm-source-tag.is-custom {
  background: #e0f2fe;
  color: #0369a1;
}
.rm-source-tag.is-seed {
  background: #f1f5f9;
  color: #64748b;
}

.rm-route-meta {
  margin-top: 4px;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 0.73rem;
}

.rm-avail-tag {
  color: #15803d;
  background: #dcfce7;
  padding: 1px 6px;
  border-radius: 4px;
  font-weight: 700;
}

.rm-noavail-tag {
  color: #94a3b8;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  padding: 1px 6px;
  border-radius: 4px;
}

.rm-flights-text {
  color: #64748b;
}

.rm-del-btn {
  height: 28px;
  padding: 0 10px;
  border-radius: 6px;
  border: 1px solid #fecaca;
  background: #fef2f2;
  color: #dc2626;
  font-size: 0.74rem;
  font-weight: 700;
  cursor: pointer;
  flex-shrink: 0;
  transition: all 0.15s;
}
.rm-del-btn:hover:not(:disabled) {
  background: #fee2e2;
  border-color: #f87171;
}
.rm-del-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.rm-empty {
  text-align: center;
  padding: 28px 16px;
  color: #64748b;
  font-size: 0.82rem;
  border: 1px dashed #cbd5e1;
  border-radius: 10px;
}

@media (max-width: 640px) {
  .rm-form-grid {
    grid-template-columns: 1fr;
  }
  .rm-swap-btn {
    width: 100%;
    height: 30px;
  }
}
</style>

<style>
.rm-city-select-popper {
  z-index: 3200 !important;
}
</style>
