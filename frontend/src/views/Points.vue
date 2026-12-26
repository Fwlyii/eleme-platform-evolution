<template>
  <div class="evolution-page points-page rewards-view">
    <PageHeader title="我的积分" back-to="/assets" />
    <main class="evolution-content">
      <div class="evolution-intro">
        <div>
          <span class="evolution-eyebrow">消费与回馈</span>
          <h2>每一分，都有用处</h2>
          <p>查看积分、兑换好物，也别错过即将到期的奖励。</p>
        </div>
        <nav class="evolution-actions">
          <router-link to="/membership">
            会员权益
            <span aria-hidden="true">↗</span>
          </router-link>
          <router-link to="/promotions">积分活动</router-link>
        </nav>
      </div>
      <section v-if="snapshot" class="evolution-panel points-overview">
        <div class="evolution-section-heading">
          <h2>积分账户</h2>
          <span class="balance-total">总积分 <strong>{{ snapshot.total }}</strong></span>
        </div>
        <div class="balance-breakdown">
          <div>
            <span>可用积分</span>
            <strong>{{ snapshot.available }}</strong>
          </div>
          <div>
            <span>冻结积分</span>
            <strong>{{ snapshot.frozen }}</strong>
          </div>
          <div v-if="snapshot.total > 0" class="balance-bar" aria-hidden="true">
            <span :style="{ flexGrow: snapshot.available }"></span>
            <span :style="{ flexGrow: snapshot.frozen }"></span>
          </div>
          <small>可用于抵扣或兑换</small>
          <small>确认收货后解冻</small>
        </div>
        <div
          v-if="snapshot.frozenBatches?.length"
          class="evolution-scroll"
          tabindex="0"
          aria-label="冻结积分明细"
        >
          <table class="evolution-table">
            <thead>
              <tr>
                <th>冻结来源</th>
                <th>冻结积分</th>
                <th>到期时间</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in snapshot.frozenBatches" :key="item.id">
                <td>{{ sources[item.source] || item.source }}</td>
                <td><strong>{{ item.amount }}</strong></td>
                <td>{{ date(item.expiresAt) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="evolution-hint">支付订单后，奖励积分先冻结，取消订单时撤销。冻结期间积分也会到期。</p>
      </section>
      <p v-if="message" role="status" class="evolution-message">{{ message }}</p>
      <div class="evolution-actions">
        <button @click="load" :disabled="busy">刷新账户</button>
        <button @click="checkin" :disabled="busy">每日签到</button>
      </div>
      <section v-if="snapshot" class="evolution-panel points-policy" aria-label="积分使用规则">
        <div>
          <i class="fa fa-clock-o" aria-hidden="true"></i>
          <span>
            3 天内到期
            <strong>{{ snapshot.expiringSoon }} 积分</strong>
          </span>
        </div>
        <div>
          <i class="fa fa-exchange" aria-hidden="true"></i>
          <span>
            订单抵扣
            <strong>{{ snapshot.policy.pointsPerYuan }} 分抵 1 元</strong>
          </span>
        </div>
        <div>
          <i class="fa fa-shopping-bag" aria-hidden="true"></i>
          <span>
            每单最高抵扣
            <strong>{{ Number(snapshot.policy.maxDiscountRate) * 100 }}%</strong>
          </span>
        </div>
      </section>
      <section class="evolution-panel points-mall">
        <h2>积分商城</h2>
        <p class="evolution-hint">
          兑换即时扣减积分与库存，确认后不可取消。订单奖励在支付后冻结，确认收货后可用。评价和签到奖励异步到账。
        </p>
        <label>
          配送地址
          <select v-model="addressId">
            <option value="">请选择地址</option>
            <option v-for="address in addresses" :key="address.id" :value="address.id">
              {{ address.contactName }} · {{ address.address }}
            </option>
          </select>
        </label>
        <router-link to="/userAddress">管理地址</router-link>
        <div class="evolution-grid" style="margin-top: 18px">
          <article v-for="product in products" :key="product.id" class="evolution-product"
                   :class="{ 'sold-out': product.stock < 1 }">
            <div class="product-name">
              <span class="points-product-icon" aria-hidden="true"><i class="fa fa-gift"></i></span>
              <h3>{{ product.name }}</h3>
            </div>
            <div class="points-product-price">
              <strong>
                {{ product.pointsCost }}
                <small>积分</small>
              </strong>
              <span class="stock-count">库存 <b>{{ product.stock }}</b> 件</span>
            </div>
            <button :disabled="busy || !addressId || product.stock < 1" @click="redeem(product)">
              {{ product.stock < 1 ? '已售罄' : '确认兑换' }}
            </button>
          </article>
        </div>
      </section>
      <section v-if="snapshot" class="evolution-panel points-batches">
        <div class="evolution-section-heading">
          <h2>积分批次<span class="batch-rule"> · 优先使用临近过期的积分</span></h2>
          <span class="balance-total">可用积分 <strong>{{ snapshot.available }}</strong></span>
        </div>
        <div class="evolution-scroll" tabindex="0" aria-label="可用积分批次">
          <table class="evolution-table">
            <thead>
              <tr>
                <th>来源</th>
                <th>剩余积分</th>
                <th>到期时间</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="batch in snapshot.batches" :key="batch.id">
                <td>{{ sources[batch.source] || batch.source }}</td>
                <td><strong>{{ batch.remaining }}</strong></td>
                <td>{{ date(batch.expiresAt) }}</td>
              </tr>
              <tr v-if="!snapshot.batches?.length"><td colspan="3">暂无可用批次</td></tr>
            </tbody>
          </table>
        </div>
      </section>
      <section class="evolution-panel points-history">
        <h2>积分明细</h2>
        <div class="evolution-form">
          <label>
            类型
            <select v-model="kind" @change="loadHistory(false)">
              <option value="">全部</option>
              <option value="EARN">获得</option>
              <option value="SPEND">消费</option>
              <option value="REFUND">退款</option>
              <option value="EXPIRE">过期</option>
              <option value="UNFREEZE">解冻</option>
              <option value="REVOKE">撤销</option>
            </select>
          </label>
          <label>
            来源
            <select v-model="source" @change="loadHistory(false)">
              <option value="">全部</option>
              <option v-for="(label, value) in sources" :key="value" :value="value">{{ label }}</option>
            </select>
          </label>
        </div>
        <div class="evolution-scroll" tabindex="0" aria-label="积分变动流水">
          <table class="evolution-table">
            <thead>
              <tr>
                <th>说明</th>
                <th>积分变动</th>
                <th>时间</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in history" :key="item.id">
                <td>{{ item.description }}</td>
                <td>
                  <strong :class="{ 'positive-delta': item.pointsDelta > 0 }">
                    {{ item.pointsDelta > 0 ? '+' : '' }}{{ item.pointsDelta }}
                  </strong>
                </td>
                <td>{{ date(item.createdAt) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="historyHasMore" class="evolution-actions" style="margin-top: 12px">
          <button type="button" :disabled="busy || loadingMore" @click="loadHistory(true)">
            {{ loadingMore ? '加载中…' : '加载更多明细' }}
          </button>
        </div>
      </section>
      <section class="evolution-panel">
        <h2>兑换记录</h2>
        <p v-for="item in redemptions" :key="item.id">
          {{ item.productName }} · {{ item.pointsCost }}积分 · {{ item.addressSnapshot }} ·
          {{ date(item.createdAt) }}
        </p>
        <p v-if="!redemptions.length" class="evolution-hint">暂无兑换记录</p>
      </section>
    </main>
  </div>
</template>
<script setup>
import { onMounted, ref } from 'vue';
import PageHeader from '../components/PageHeader.vue';
import { apiData, errorMessage, requestKey } from '../services/evolutionService';
import { buildPageQuery, mergeCursorPage } from '../utils/pagination';
import '../assets/styles/evolution.css';
import '../assets/styles/rewards.css';
const snapshot = ref(null),
  products = ref([]),
  addresses = ref([]),
  redemptions = ref([]),
  history = ref([]);
const addressId = ref(''),
  kind = ref(''),
  source = ref(''),
  busy = ref(false),
  message = ref('');
const historyHasMore = ref(false),
  historyNextBeforeId = ref(null),
  loadingMore = ref(false);
const sources = {
  ORDER: '订单消费',
  MALL: '商城兑换',
  REVIEW: '订单评价',
  ACTIVITY: '活动签到',
  MEMBERSHIP: '开通会员',
  LOTTERY: '会员抽奖',
  LIKE: '首次点赞',
  COLLECT: '首次收藏',
  REPAY: '还款奖励',
  BIRTHDAY: '生日礼遇',
  LEGACY: '原有积分',
  LEGACY_REFUND: '原有订单退款'
};
const pending = new Map();
const date = (value) => new Date(value).toLocaleString('zh-CN');
let historyRequest = 0;
async function loadHistory(append = false) {
  if (append && (!historyHasMore.value || loadingMore.value)) return;
  const request = ++historyRequest;
  if (!append) {
    history.value = [];
    historyNextBeforeId.value = null;
    historyHasMore.value = false;
  }
  loadingMore.value = true;
  try {
    const url = buildPageQuery('/api/v1/points/transactions/page', {
      kind: kind.value,
      source: source.value,
      beforeId: append ? historyNextBeforeId.value : null,
      limit: 20
    });
    const payload = await apiData('get', url);
    // A later filter change or refresh owns the list and its cursor.
    if (request !== historyRequest) return;
    const page = mergeCursorPage(history.value, payload, append);
    history.value = page.items;
    historyHasMore.value = page.hasMore;
    historyNextBeforeId.value = page.nextBeforeId;
  } catch (error) {
    if (request === historyRequest) message.value = errorMessage(error);
  } finally {
    if (request === historyRequest) loadingMore.value = false;
  }
}
async function fetchState() {
  [snapshot.value, products.value, redemptions.value, addresses.value] = await Promise.all([
    apiData('get', '/api/v1/points/me'),
    apiData('get', '/api/v1/points/products'),
    apiData('get', '/api/v1/points/redemptions'),
    apiData('get', '/api/addresses/me')
  ]);
  await loadHistory();
}
async function load() {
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
async function checkin() {
  if (busy.value) return;
  busy.value = true;
  try {
    await apiData('post', '/api/v1/points/check-in');
    message.value = '签到已提交，积分将在数秒内到账；每日仅奖励一次。';
  } catch (error) {
    message.value = errorMessage(error);
  } finally {
    busy.value = false;
  }
}
async function redeem(product) {
  if (busy.value) return;
  busy.value = true;
  const fingerprint = `${product.id}:${addressId.value}`;
  if (!pending.has(fingerprint)) pending.set(fingerprint, requestKey());
  let committed = false;
  try {
    await apiData('post', '/api/v1/points/redemptions', {
      productId: product.id,
      expectedPointsCost: product.pointsCost,
      expectedProductName: product.name,
      addressId: Number(addressId.value),
      requestKey: pending.get(fingerprint)
    });
    committed = true;
    pending.delete(fingerprint);
    await fetchState();
    message.value = '兑换成功，可在兑换记录中查看。';
  } catch (error) {
    const code = error?.response?.data?.code;
    if (!committed && (code === 'QUOTE_CHANGED' || code === 'PRODUCT_UNAVAILABLE')) {
      pending.delete(fingerprint);
      products.value = [];
      try {
        await fetchState();
        message.value =
          code === 'PRODUCT_UNAVAILABLE'
            ? '商品已售罄或下架，本次未扣积分。商品列表已刷新。'
            : '商品信息已更新，本次未扣积分。请核对后重新兑换。';
      } catch {
        message.value = '商品已变化，本次未扣积分。请刷新后重试。';
      }
      return;
    }
    message.value = committed ? '兑换已成功，记录刷新失败。请点击刷新账户查看。' : errorMessage(error);
  } finally {
    busy.value = false;
  }
}
onMounted(load);
</script>
<style scoped>
.balance-total, .batch-rule {
  color: var(--finance-muted);
  font-size: 14px;
  font-weight: 400;
}
.balance-total strong { margin-left: 5px; font-size: 21px; color: var(--finance-ink); }
.balance-breakdown {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: end;
  gap: 8px 10px;
  padding: 15px 19px;
  margin-bottom: 16px;
  border-radius: 10px;
  background: var(--finance-soft);
}
.balance-breakdown div:nth-child(2), .balance-breakdown small:last-child { text-align: right; }
.balance-breakdown strong {
  margin-left: 10px;
  line-height: 1.2;
  font-size: 30px;
  letter-spacing: -.03em;
  overflow-wrap: anywhere;
}
.balance-breakdown small { font-size: 13px; color: var(--finance-muted); }
.balance-breakdown span, .balance-breakdown div { --segment: var(--finance-accent); }
.balance-breakdown div:nth-child(2), .balance-bar span:nth-child(2) { --segment: var(--finance-mid); }
.balance-breakdown div:not(.balance-bar)::before {
  content: "";
  display: inline-block;
  width: 10px;
  height: 10px;
  margin-right: 7px;
  border-radius: 2px;
  background: var(--segment);
}
.balance-bar { grid-column: 1 / -1; display: flex; height: 12px; border-radius: 3px; overflow: hidden; }
.balance-bar span { background: var(--segment); }
.points-history { display: flex; align-items: center; flex-wrap: wrap; gap: 14px; }
.points-history h2 { margin: 0 auto 0 0; }
.points-history .evolution-form { gap: 12px; flex-wrap: wrap; }
.points-history .evolution-form label { display: flex; align-items: center; flex-basis: auto; color: var(--finance-muted); }
.points-history .evolution-form select { padding: 5px 9px; min-height: 36px; }
.points-history .evolution-scroll { flex: 1 0 100%; }
.points-history .evolution-table :is(td,th):last-child { width: 31%; }
.points-mall .evolution-hint { margin-bottom: 16px; }
.points-mall .evolution-product {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 18px;
  border-color: var(--finance-line);
  background: linear-gradient(135deg, var(--finance-soft), transparent 70%), var(--finance-paper);
}
.product-name { display: flex; align-items: center; gap: 11px; }
.product-name h3 { margin: 0; font-size: 18px; overflow-wrap: anywhere; }
.product-name .points-product-icon {
  flex: none;
  width: 38px;
  height: 38px;
  margin: 0;
  border-radius: 10px;
  font-size: 21px;
  color: var(--finance-on-accent);
  background: var(--finance-accent);
}
.points-product-price { margin: auto 0 0; flex-wrap: wrap; gap: 6px; align-items: baseline; }
.points-product-price strong { margin: 0; font-size: 27px; line-height: 1.3; color: var(--finance-ink); }
.points-product-price small { font-size: 14px; }
.stock-count { color: var(--finance-muted); }
.stock-count b { color: var(--finance-ink); font-size: 20px; }
.points-mall .evolution-product button { margin: 0; }
.points-mall .sold-out button:disabled {
  opacity: 1;
  border: 1px solid var(--finance-line);
  color: var(--finance-muted);
  background: var(--finance-soft);
}
@media (max-width: 520px) {
  .balance-breakdown { padding: 12px; }
  .balance-breakdown strong { display: block; font-size: 24px; margin: 6px 0 0; }
  .balance-breakdown small { font-size: 12px; }
}
</style>
