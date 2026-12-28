<template>
  <div class="evolution-page operations-page">
    <PageHeader title="平台运营中心" back-to="/admin/home" />
    <main class="evolution-content">
      <nav class="evolution-actions">
        <router-link to="/admin/loyalty">会员、抽奖、促销与通知设置</router-link>
      </nav>
      <section class="evolution-hero operations-intro">
        <span class="evolution-eyebrow">资产 · 营销 · 运行状态</span>
        <h2>运营中心</h2>
        <p>管理钱包和积分规则，查看接口流量、告警和积分事件。</p>
      </section>
      <p v-if="message" role="status" class="evolution-message">{{ message }}</p>
      <nav class="evolution-tabs">
        <button
          v-for="item in tabs"
          :key="item.id"
          :class="{ active: tab === item.id }"
          :disabled="busy"
          @click="openTab(item.id)"
        >
          {{ item.label }}
        </button>
        <button @click="load" :disabled="busy">刷新</button>
      </nav>
      <template v-if="tab === 'wallet' && policies">
        <section class="evolution-panel policy-panel wallet-policy">
          <h2>钱包规则</h2>
          <form @submit.prevent="save('/wallet-policy', policies.wallet)">
            <fieldset class="policy-group">
              <legend>充值与提现</legend>
              <div class="policy-fields">
                <label>
                  充值赠送门槛（元）
                  <input
                    v-model.number="policies.wallet.rechargeThreshold"
                    type="number"
                    min="0.01"
                    max="1000000"
                    step="0.01"
                    required
                  />
                </label>
                <label>
                  赠送比例（0—1）
                  <span class="rate-field">
                    <input
                      v-model.number="policies.wallet.rewardRate"
                      type="number"
                      min="0"
                      max="1"
                      step="0.01"
                      required
                    />
                    <span aria-hidden="true">{{ percentage(policies.wallet.rewardRate) }}</span>
                  </span>
                </label>
                <label>
                  提现手续费率（0—0.5）
                  <span class="rate-field">
                    <input
                      v-model.number="policies.wallet.withdrawalFeeRate"
                      type="number"
                      min="0"
                      max="0.5"
                      step="0.01"
                      required
                    />
                    <span aria-hidden="true">{{ percentage(policies.wallet.withdrawalFeeRate) }}</span>
                  </span>
                </label>
              </div>
              <p>提现时按本金比例回收未用的充值奖励，手续费从提现本金中扣除。</p>
            </fieldset>
            <fieldset class="policy-group">
              <legend>透支计息</legend>
              <div class="policy-fields">
                <label>
                  免息天数（0 至 365 的整数）
                  <input
                    v-model.number="policies.wallet.graceDays"
                    type="number"
                    min="0"
                    max="365"
                    step="1"
                    required
                  />
                </label>
                <label>
                  逾期日利率
                  <span class="rate-field">
                    <input
                      v-model.number="policies.wallet.dailyInterestRate"
                      type="number"
                      min="0"
                      max="0.01"
                      step="0.0001"
                      required
                    />
                    <span aria-hidden="true">{{ percentage(policies.wallet.dailyInterestRate) }}</span>
                  </span>
                </label>
              </div>
              <p>调整从新透支周期生效。未结清时追加借款，沿用本周期的到期日和日利率。</p>
            </fieldset>
            <div class="policy-actions">
              <span>仅在会员有效期内可新增透支。</span>
              <button :disabled="busy">保存钱包规则</button>
            </div>
          </form>
        </section>
      </template>
      <template v-if="tab === 'points' && policies">
        <section class="evolution-panel">
          <h2>积分抵扣规则</h2>
          <form class="evolution-form" @submit.prevent="save('/points-policy', policies.points)">
            <label>
              抵扣1元所需积分
              <input
                v-model.number="policies.points.pointsPerYuan"
                type="number"
                min="1"
                max="100000"
                step="1"
                required
              />
            </label>
            <label>
              订单抵扣比例上限
              <input
                v-model.number="policies.points.maxDiscountRate"
                type="number"
                min="0"
                max="1"
                step="0.01"
                required
              />
            </label>
            <button :disabled="busy">保存抵扣规则</button>
          </form>
        </section>
        <section class="evolution-panel">
          <h2>积分获取规则</h2>
          <p class="evolution-hint">
            同一事件只应用优先级最高的一条有效规则，生效时间包含开始时刻，不含结束时刻。
          </p>
          <p class="evolution-hint">
            订单积分 = 实付金额 × 基础每元积分 × 会员等级倍率 × 促销倍率 + 固定积分。结果向下取整，单次最多
            1000 万分。默认规则下，普通用户无促销时实付 100 元可得 10 分。
          </p>
          <p class="evolution-hint">
            支付后奖励先冻结，确认收货后解冻，退款时撤销。评价和签到只发固定积分，不设消费门槛。
          </p>
          <form class="evolution-form" @submit.prevent="saveRule">
            <label>
              名称
              <input v-model="rule.name" required maxlength="100" />
            </label>
            <label>
              来源
              <select v-model="rule.source">
                <option value="ORDER">订单支付</option>
                <option value="REVIEW">订单评价</option>
                <option value="ACTIVITY">每日签到</option>
              </select>
            </label>
            <label v-if="rule.source === 'ORDER'">
              基础每元积分（最多四位小数）
              <input
                v-model.number="rule.pointsPerYuan"
                type="number"
                min="0"
                max="1000"
                step="0.0001"
                required
              />
            </label>
            <label>
              固定积分
              <input v-model.number="rule.fixedPoints" type="number" min="0" max="1000000" required />
            </label>
            <label v-if="rule.source === 'ORDER'">
              最低实付（元，最多两位小数）
              <input
                v-model.number="rule.minimumAmount"
                type="number"
                min="0"
                max="1000000"
                step="0.01"
                required
              />
            </label>
            <p v-else class="evolution-hint">
              保存时每元积分和最低实付均设为 0。
              <span v-if="rule.fixedPoints === 0">当前固定积分为 0，命中该规则时不会发放积分。</span>
            </p>
            <label>
              有效天数
              <input v-model.number="rule.validityDays" type="number" min="1" max="3650" required />
            </label>
            <label>
              优先级
              <input v-model.number="rule.priority" type="number" min="0" max="100000" required />
            </label>
            <label>
              开始时间
              <input v-model="rule.startsAt" type="datetime-local" />
            </label>
            <label>
              结束时间
              <input v-model="rule.endsAt" type="datetime-local" />
            </label>
            <label>
              启用
              <input v-model="rule.enabled" type="checkbox" />
            </label>
            <button :disabled="busy">{{ rule.id ? '更新规则' : '新增规则' }}</button>
            <button type="button" class="secondary" :disabled="busy" @click="rule = newRule()">清空</button>
          </form>
          <div class="evolution-scroll">
            <table class="evolution-table">
              <thead>
                <tr>
                  <th>规则</th>
                  <th>来源</th>
                  <th>每元积分 / 固定积分</th>
                  <th>最低实付</th>
                  <th>有效期</th>
                  <th>优先级</th>
                  <th>状态</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in rules" :key="item.id">
                  <td>{{ item.name }}</td>
                  <td>{{ item.source }}</td>
                  <td>{{ item.source === 'ORDER' ? item.pointsPerYuan : '—' }} / {{ item.fixedPoints }}</td>
                  <td>
                    <span v-if="item.source === 'ORDER'">¥{{ item.minimumAmount }}</span>
                    <span v-else-if="item.minimumAmount > 0">门槛无效，请编辑并保存</span>
                    <span v-else>—</span>
                  </td>
                  <td>{{ item.validityDays }}天</td>
                  <td>{{ item.priority }}</td>
                  <td>{{ item.enabled ? '启用' : '禁用' }}</td>
                  <td>
                    <button class="secondary" :disabled="busy" @click="rule = { ...item }">编辑</button>
                    <button class="secondary" :disabled="busy" @click="remove('/points-rules/' + item.id)">
                      删除
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </template>
      <template v-if="tab === 'mall'">
        <section class="evolution-panel">
          <h2>兑换商品</h2>
          <form class="evolution-form" @submit.prevent="saveProduct">
            <label>
              商品名称
              <input v-model="product.name" required maxlength="100" />
            </label>
            <label>
              所需积分
              <input
                v-model.number="product.pointsCost"
                type="number"
                step="1"
                min="1"
                max="1000000"
                required
              />
            </label>
            <label>
              库存
              <input v-model.number="product.stock" type="number" step="1" min="0" max="1000000" required />
            </label>
            <label>
              上架
              <input v-model="product.enabled" type="checkbox" />
            </label>
            <button :disabled="busy">{{ product.id ? '更新商品' : '新增商品' }}</button>
            <button type="button" class="secondary" @click="product = newProduct()">清空</button>
          </form>
          <div class="evolution-scroll">
            <table class="evolution-table">
              <thead>
                <tr>
                  <th>商品</th>
                  <th>积分</th>
                  <th>库存</th>
                  <th>状态</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in products" :key="item.id">
                  <td>{{ item.name }}</td>
                  <td>{{ item.pointsCost }}</td>
                  <td>{{ item.stock }}</td>
                  <td>{{ item.enabled ? '上架' : '下架' }}</td>
                  <td>
                    <button class="secondary" :disabled="busy" @click="editProduct(item)">编辑</button>
                    <button class="secondary" :disabled="busy" @click="remove('/products/' + item.id)">
                      下架
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </template>
      <template v-if="tab === 'monitor'">
        <section class="evolution-panel">
          <h2>接口监控</h2>
          <p class="evolution-hint">
            最近60秒窗口，每3秒刷新。独立监控页位于后端主机的8888端口，路径 /apistat。
          </p>
          <div class="evolution-scroll">
            <table class="evolution-table">
              <thead>
                <tr>
                  <th>接口</th>
                  <th>TPS</th>
                  <th>峰值 TPS</th>
                  <th>平均延迟（ms）</th>
                  <th>最大延迟（ms）</th>
                  <th>错误率</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in dashboard?.endpoints || []" :key="item.endpoint">
                  <td>{{ item.endpoint }}</td>
                  <td>{{ item.tps }}</td>
                  <td>{{ item.peakTps }}</td>
                  <td>{{ item.averageLatencyMs.toFixed(1) }}</td>
                  <td>{{ item.maxLatencyMs.toFixed(1) }}</td>
                  <td>{{ (item.errorRate * 100).toFixed(1) }}%</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
        <section class="evolution-panel">
          <h2>告警规则</h2>
          <p class="evolution-hint">
            接口填写请求方法和路由模板，如 GET /api/orders/detail。请省略查询参数。*
            表示所有接口。同一指标优先使用已启用的指定接口规则，禁用后使用通配规则。TPS
            按完整秒统计，超过阈值时告警。错误率请填 0 到 1 之间的小数，例如 0.05 表示 5%。
          </p>
          <form @submit.prevent="save('/monitoring-rules', { rules: monitorRules })">
            <div
              v-for="(item, index) in monitorRules"
              :key="index"
              class="evolution-form"
              style="margin: 16px 0"
            >
              <label>
                接口
                <input
                  v-model.trim="item.endpoint"
                  required
                  maxlength="200"
                  placeholder="GET /api/orders/detail"
                />
              </label>
              <label>
                指标
                <select v-model="item.metric">
                  <option>TPS</option>
                  <option>ERROR_RATE</option>
                  <option value="LATENCY_MS">平均延迟（ms）</option>
                  <option value="MAX_LATENCY_MS">最大延迟（ms）</option>
                </select>
              </label>
              <label>
                阈值
                <input
                  v-model.number="item.threshold"
                  type="number"
                  min="0"
                  :max="item.metric === 'ERROR_RATE' ? 1 : 1000000"
                  step="any"
                  required
                />
              </label>
              <label>
                冷却（秒）
                <input
                  v-model.number="item.cooldownSeconds"
                  type="number"
                  step="1"
                  min="1"
                  max="86400"
                  required
                />
              </label>
              <label>
                启用
                <input v-model="item.enabled" type="checkbox" />
              </label>
              <button type="button" class="secondary" @click="monitorRules.splice(index, 1)">移除</button>
            </div>
            <div class="evolution-actions">
              <button
                type="button"
                class="secondary"
                @click="
                  monitorRules.push({
                    endpoint: '*',
                    metric: 'TPS',
                    threshold: 100,
                    cooldownSeconds: 60,
                    enabled: true
                  })
                "
              >
                添加
              </button>
              <button :disabled="busy">保存告警规则</button>
            </div>
          </form>
        </section>
        <section class="evolution-panel">
          <h2>最近告警</h2>
          <p v-for="(item, index) in dashboard?.alerts || []" :key="index" class="evolution-inline-error">
            {{ date(item.time) }} · {{ item.endpoint }} · {{ item.metric }} {{ item.actual.toFixed(2) }} &gt;
            {{ item.threshold }}
          </p>
          <p v-if="!dashboard?.alerts?.length" class="evolution-hint">暂无告警</p>
        </section>
      </template>
      <section v-if="tab === 'events'" class="evolution-panel policy-panel event-queue">
        <div class="evolution-section-heading">
          <h2>积分事件队列</h2>
          <div class="evolution-tabs" role="group" aria-label="按积分事件状态筛选">
            <button
              v-for="filter in eventFilters"
              :key="filter.status"
              type="button"
              :class="{ active: eventStatus === filter.status }"
              :aria-pressed="eventStatus === filter.status"
              :disabled="busy"
              @click="loadEvents(filter.status)"
            >
              {{ filter.label }}
            </button>
          </div>
        </div>
        <div v-if="events.length" class="evolution-scroll">
          <table class="evolution-table">
            <thead>
              <tr>
                <th>事件</th>
                <th>状态</th>
                <th>失败次数</th>
                <th>错误</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in events" :key="item.id">
                <td class="event-key"><small>#{{ item.id }}</small> {{ item.eventKey }}</td>
                <td>
                  <span
                    class="evolution-status"
                    :class="{
                      'is-success': item.status === 'DONE',
                      'is-pending': item.status === 'PENDING',
                      'is-failed': item.status === 'FAILED'
                    }"
                  >
                    {{ eventLabels[item.status] || item.status }}
                  </span>
                  <small v-if="eventLabels[item.status]">{{ item.status }}</small>
                </td>
                <td>{{ item.attempts }}</td>
                <td>{{ item.lastError || '—' }}</td>
                <td>
                  <button v-if="item.status === 'FAILED'" :disabled="busy" @click="retryEvent(item)">
                    重试
                  </button>
                  <span v-else>—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else-if="busy" role="status">正在读取事件…</p>
        <p v-else-if="eventsReady && !eventsHaveMore" class="evolution-hint">当前筛选条件下没有事件。</p>
        <div v-if="eventsHaveMore" class="evolution-actions">
          <button type="button" :disabled="busy" @click="loadEvents(eventStatus, true)">
            加载更早的事件
          </button>
        </div>
        <p class="policy-note">连续失败 10 次后可手动重试。选择“失败”可查找较早的失败事件。</p>
      </section>
    </main>
    <AdminFooter />
  </div>
</template>
<script setup>
import { onMounted, onUnmounted, ref } from 'vue';
import PageHeader from '../components/PageHeader.vue';
import AdminFooter from '../components/AdminFooter.vue';
import { apiData, errorMessage } from '../services/evolutionService';
import { buildPageQuery, mergeCursorPage } from '../utils/pagination';
import '../assets/styles/evolution.css';
import '../assets/styles/operations.css';
const rateFormat = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 4 });
const percentage = (value) => (typeof value === 'number' ? rateFormat.format(value) : '—');
const base = '/api/v1/admin/evolution';
const tab = ref('wallet'),
  busy = ref(false),
  message = ref(''),
  policies = ref(null),
  rules = ref([]),
  products = ref([]),
  events = ref([]),
  dashboard = ref(null),
  monitorRules = ref([]);
const eventStatus = ref(''),
  eventsReady = ref(false),
  eventsHaveMore = ref(false),
  nextEventId = ref(null);
const eventLabels = { FAILED: '失败', PENDING: '待处理', DONE: '已完成' };
const eventFilters = [
  { status: '', label: '全部' },
  ...Object.entries(eventLabels).map(([status, label]) => ({ status, label }))
];
const tabs = [
  { id: 'wallet', label: '钱包规则' },
  { id: 'points', label: '积分营销' },
  { id: 'mall', label: '兑换商品' },
  { id: 'monitor', label: '监控告警' },
  { id: 'events', label: '事件队列' }
];
const newRule = () => ({
  name: '',
  source: 'ORDER',
  pointsPerYuan: 1,
  fixedPoints: 0,
  minimumAmount: 0,
  validityDays: 30,
  priority: 10,
  startsAt: '',
  endsAt: '',
  enabled: true
});
const newProduct = () => ({ name: '', pointsCost: 200, stock: 100, enabled: true });
const rule = ref(newRule()),
  product = ref(newProduct());
const date = (value) => new Date(value).toLocaleString('zh-CN');
let timer;
function openTab(id) {
  if (busy.value) return;
  tab.value = id;
  message.value = '';
  if (id === 'events') return loadEvents();
}

async function fetchEventPage(append) {
  const url = buildPageQuery(base + '/events/page', {
    status: eventStatus.value,
    beforeId: append ? nextEventId.value : null,
    limit: 20
  });
  const page = mergeCursorPage(events.value, await apiData('get', url), append);
  events.value = page.items;
  nextEventId.value = page.nextBeforeId;
  eventsHaveMore.value = page.hasMore;
  eventsReady.value = true;
}

async function loadEvents(status = eventStatus.value, append = false) {
  if (busy.value || (append && !eventsHaveMore.value)) return;
  busy.value = true;
  message.value = '';
  if (!append) {
    eventStatus.value = status;
    events.value = [];
    eventsHaveMore.value = false;
    eventsReady.value = false;
    nextEventId.value = null;
  }
  try {
    await fetchEventPage(append);
  } catch (error) {
    message.value = errorMessage(error);
  } finally {
    busy.value = false;
  }
}

async function retryEvent(item) {
  if (busy.value || item.status !== 'FAILED') return;
  busy.value = true;
  let submitted = false;
  try {
    await apiData('post', base + '/events/' + item.id + '/retry');
    submitted = true;
    // 保留已翻到的位置，重试成功只代表入队，积分到账以消费结果为准。
    Object.assign(item, { status: 'PENDING', attempts: 0, lastError: null });
    if (eventStatus.value === 'FAILED') {
      events.value = events.value.filter((row) => row.id !== item.id);
      if (!events.value.length && eventsHaveMore.value) await fetchEventPage(true);
    }
    message.value = '事件已重新入队，请刷新查看处理结果。';
  } catch (error) {
    message.value = submitted ? '事件已重新入队，加载后续事件失败。请刷新列表。' : errorMessage(error);
  } finally {
    busy.value = false;
  }
}

async function fetchState() {
  [policies.value, rules.value, products.value, dashboard.value] = await Promise.all(
    ['/policies', '/points-rules', '/products', '/monitoring'].map((path) => apiData('get', base + path))
  );
  monitorRules.value = dashboard.value.rules.map((item) => ({ ...item }));
}
async function load() {
  if (tab.value === 'events') return loadEvents();
  if (busy.value) return;
  busy.value = true;
  try {
    await fetchState();
    message.value = '';
  } catch (error) {
    message.value = errorMessage(error);
  } finally {
    busy.value = false;
  }
}
async function mutate(method, path, data) {
  if (busy.value) return;
  busy.value = true;
  let saved = false;
  try {
    await apiData(method, base + path, data);
    saved = true;
    await fetchState();
    message.value = '设置已保存。';
  } catch (error) {
    message.value = saved ? '设置已保存，列表刷新失败。请刷新后查看。' : errorMessage(error);
  } finally {
    busy.value = false;
  }
  return saved;
}
const save = (path, data) => mutate('put', path, data);
const remove = (path) => mutate('delete', path);
async function saveRule() {
  const data = { ...rule.value, startsAt: rule.value.startsAt || null, endsAt: rule.value.endsAt || null };
  if (data.source !== 'ORDER') {
    data.minimumAmount = 0;
    data.pointsPerYuan = 0;
  }
  const saved = await mutate(
    data.id ? 'put' : 'post',
    '/points-rules' + (data.id ? '/' + data.id : ''),
    data
  );
  if (saved) rule.value = newRule();
}
function editProduct(item) {
  const { name, pointsCost, stock, enabled } = item;
  product.value = { ...item, original: { name, pointsCost, stock, enabled } };
}
async function saveProduct() {
  if (busy.value) return;
  busy.value = true;
  const data = { ...product.value };
  let saved = false;
  try {
    await apiData(data.id ? 'put' : 'post', base + '/products' + (data.id ? '/' + data.id : ''), data);
    saved = true;
    product.value = newProduct();
    products.value = await apiData('get', base + '/products');
    message.value = '商品已保存。';
  } catch (error) {
    if (error?.response?.data?.code === 'PRODUCT_CHANGED') {
      product.value = newProduct();
      try {
        products.value = await apiData('get', base + '/products');
        const latest = products.value.find((item) => item.id === data.id);
        if (latest) editProduct(latest);
        message.value = '库存或商品信息已变化，本次未保存。已加载最新数据，请核对后重新编辑。';
      } catch {
        products.value = [];
        message.value = '商品信息已变化，本次未保存。请刷新后重新编辑。';
      }
    } else {
      message.value = saved ? '商品已保存，列表刷新失败。请刷新后查看。' : errorMessage(error);
    }
  } finally {
    busy.value = false;
  }
}
onMounted(() => {
  load();
  timer = setInterval(async () => {
    if (tab.value !== 'monitor' || busy.value) return;
    try {
      dashboard.value = await apiData('get', base + '/monitoring');
    } catch (error) {
      message.value = errorMessage(error);
    }
  }, 3000);
});
onUnmounted(() => clearInterval(timer));
</script>
