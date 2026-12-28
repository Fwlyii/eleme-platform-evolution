<template>
  <div class="evolution-page wallet-page">
    <PageHeader :title="merchant ? '商家资金账户' : '我的钱包'">
      <span class="evolution-header-mark">资产中心</span>
    </PageHeader>
    <main class="evolution-content">
      <div class="evolution-intro">
        <div>
          <span class="evolution-eyebrow">{{ merchant ? '商家结算' : '我的资产' }}</span>
          <h2>资金总览</h2>
          <p>余额、奖励与交易记录，清楚掌握每一笔变化。</p>
        </div>
        <nav v-if="!merchant" class="evolution-actions">
          <router-link to="/membership">
            <i class="fa fa-diamond" aria-hidden="true"></i>
            会员权益
          </router-link>
          <router-link to="/points">
            积分中心
            <span aria-hidden="true">↗</span>
          </router-link>
        </nav>
      </div>
      <p v-if="message" class="evolution-message" role="status">{{ message }}</p>
      <button v-if="failed" @click="load" :disabled="busy">重新加载</button>
      <template v-if="snapshot">
        <div class="wallet-overview" :class="{ 'is-merchant': merchant }">
          <section class="wallet-balance">
            <span><i class="fa fa-credit-card" aria-hidden="true"></i> 可用余额</span>
            <h2><small>¥</small>{{ money(snapshot.wallet.balance) }}</h2>
            <small v-if="!merchant">含可消费的奖励金，提现时按规则回收</small>
            <span class="account-tag">课程演示账户</span>
          </section>
          <section v-if="merchant" class="wallet-metrics merchant-frozen" aria-label="账户明细">
            <span><i class="fa fa-snowflake-o" aria-hidden="true"></i> 冻结货款</span>
            <strong>¥{{ money(snapshot.wallet.frozen) }}</strong>
            <small>顾客确认收货后转入可用余额</small>
          </section>
        </div>
        <section v-if="!merchant" class="evolution-panel evolution-grid wallet-metrics" aria-label="账户明细">
          <div>
            <span>
              <i class="fa fa-snowflake-o" aria-hidden="true"></i>
              冻结货款
            </span>
            <strong>¥{{ money(snapshot.wallet.frozen) }}</strong>
            <small>待顾客确认收货</small>
          </div>
          <div>
            <span>
              <i class="fa fa-gift" aria-hidden="true"></i>
              未用奖励
            </span>
            <strong>¥{{ money(snapshot.wallet.bonus) }}</strong>
            <small>可消费，不可直接提现</small>
          </div>
          <div>
            <span>
              <i class="fa fa-credit-card" aria-hidden="true"></i>
              可用透支
            </span>
            <strong>¥{{ money(snapshot.availableCredit) }}</strong>
            <small>有效会员专属额度</small>
          </div>
          <div>
            <span>
              <i class="fa fa-clock-o" aria-hidden="true"></i>
              待还本金 / 利息
            </span>
            <strong>
              ¥{{ money(snapshot.wallet.debt) }}
              <small>/ {{ money(snapshot.wallet.interest) }}</small>
            </strong>
            <small>还款优先偿还利息</small>
          </div>
        </section>
        <section class="evolution-panel wallet-operation">
          <div class="wallet-calculator">
            <div class="evolution-section-heading">
              <h2>{{ merchant ? '提现' : '资金操作' }}</h2>
              <span class="evolution-badge">模拟交易</span>
            </div>
            <form class="evolution-form" @submit.prevent="submit">
              <label>
                操作
                <select v-model="operation" aria-label="操作" :disabled="busy">
                  <option v-if="!merchant" value="recharge">模拟充值</option>
                  <option value="withdraw">模拟提现</option>
                  <option v-if="!merchant" value="repay">归还透支</option>
                </select>
              </label>
              <label class="wallet-amount-label">
                金额（元）
                <input
                  v-model="amount"
                  type="number"
                  min="0.01"
                  max="1000000"
                  step="0.01"
                  required
                  :disabled="busy"
                />
              </label>
              <button :disabled="busy || !readyToSubmit">
                {{ busy ? '处理中…' : '确认' }}
              </button>
            </form>
            <div class="evolution-preview" aria-live="polite" aria-atomic="true">
              <div v-if="withdrawal" class="wallet-quote">
                <div>
                  <div class="quote-total">预计到账 <strong>¥{{ money(withdrawal.netReceived) }}</strong></div>
                  <div class="quote-line">申请提现 <b>¥{{ money(withdrawal.requestedAmount) }}</b></div>
                  <div class="quote-line">扣除手续费 <b>− ¥{{ money(withdrawal.fee) }}</b></div>
                </div>
                <div>
                  <div class="quote-total">钱包合计扣减 <strong>¥{{ sumMoney(withdrawal.requestedAmount, withdrawal.reclaimedBonus) }}</strong></div>
                  <div class="quote-line">提取本金 <b>¥{{ money(withdrawal.requestedAmount) }}</b></div>
                  <div class="quote-line">另行回收奖励 <b>+ ¥{{ money(withdrawal.reclaimedBonus) }}</b></div>
                </div>
                <footer>
                  <span>可提现本金 <b>¥{{ money(withdrawal.withdrawablePrincipal) }}</b></span>
                  <span>预计余额 <b>¥{{ money(withdrawal.remainingBalance) }}</b></span>
                  <span v-if="!merchant">其中剩余奖励 <b>¥{{ money(withdrawal.remainingBonus) }}</b></span>
                </footer>
              </div>
              <div v-else-if="rechargeQuote?.reward != null" class="wallet-quote recharge">
                <div>
                  <div class="quote-total">预计入账 <strong>¥{{ sumMoney(amount, rechargeQuote.reward) }}</strong></div>
                </div>
                <div>
                  <div class="quote-line">充值本金 <b>¥{{ money(amount) }}</b></div>
                  <div class="quote-line">充值奖励 <b>¥{{ money(rechargeQuote.reward) }}</b></div>
                </div>
              </div>
              <div v-else class="wallet-notice" :class="{ 'is-error': previewError || !validAmount }">
                <i :class="previewError || !validAmount ? 'fa fa-exclamation-circle' : 'fa fa-info-circle'" aria-hidden="true"></i>
                <span>{{ preview }}</span>
                <button
                  v-if="previewError"
                  type="button"
                  class="secondary"
                  :disabled="busy"
                  @click="previewRetry++"
                >
                  重新试算
                </button>
              </div>
            </div>
          </div>
          <div class="wallet-guidance">
            <span v-if="operation === 'recharge'">
              充值满 ¥{{ money(rechargeQuote?.rechargeThreshold ?? snapshot.policy.rechargeThreshold) }} 奖励
              {{ percent(rechargeQuote?.rewardRate ?? snapshot.policy.rewardRate) }}。
            </span>
            <span v-if="operation === 'repay'">奖励余额不能用于还款。</span>
            课程演示资金，不连接银行或第三方支付。
          </div>
        </section>
        <section class="evolution-panel wallet-history">
          <div class="evolution-section-heading">
            <h2>交易流水</h2>
            <span class="wallet-count">已加载 {{ history.length }} 条</span>
            <label class="wallet-filter">
              交易类型
              <select v-model="historyType" :disabled="busy" @change="loadHistory(false)">
                <option value="">全部</option>
                <option v-for="(label, code) in types" :key="code" :value="code">{{ label }}</option>
              </select>
            </label>
          </div>
          <div class="evolution-scroll" tabindex="0" aria-label="交易流水，可横向滚动">
            <table class="evolution-table">
              <thead>
                <tr>
                  <th>类型 / 时间</th>
                  <th>交易金额</th>
                  <th>手续费</th>
                  <th>奖励 / 回收</th>
                  <th>出账 → 入账</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in history" :key="item.id">
                  <td>
                    {{ types[item.type] || item.type }}
                    <br />
                    <small>{{ date(item.createdAt) }}</small>
                  </td>
                  <td class="evolution-number">¥{{ money(item.amount) }}</td>
                  <td>¥{{ money(item.fee) }}</td>
                  <td>
                    <span v-if="Number(item.bonus) > 0 && item.type === 'WITHDRAW'">回收 </span>
                    <span v-if="Number(item.bonus) > 0 && item.type === 'RECHARGE'">奖励 </span>
                    ¥{{ money(item.bonus) }}
                  </td>
                  <td>{{ item.fromWalletId || '外部' }} → {{ item.toWalletId || '外部' }}</td>
                  <td>
                    <span
                      class="evolution-status"
                      :class="{
                        'is-success': item.status === 'COMPLETED',
                        'is-pending': item.status === 'FROZEN'
                      }"
                    >
                      {{ statuses[item.status] || item.status }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
            <p v-if="!history.length" class="evolution-empty">暂无交易，完成资金操作后会在这里留下记录。</p>
          </div>
          <div v-if="historyHasMore" class="evolution-actions" style="margin-top: 12px">
            <button type="button" :disabled="busy || loadingMore" @click="loadHistory(true)">
              {{ loadingMore ? '加载中…' : '加载更多流水' }}
            </button>
          </div>
        </section>
        <section v-if="!merchant" class="evolution-panel wallet-loans">
          <div class="evolution-section-heading">
            <h2>透支借款记录</h2>
            <label class="wallet-filter">
              状态
              <select v-model="loanStatus" :disabled="busy" @change="loadLoans(false)">
                <option value="">全部</option>
                <option v-for="(label, code) in loanLabels" :key="code" :value="code">{{ label }}</option>
              </select>
            </label>
          </div>
          <div class="evolution-scroll" tabindex="0" aria-label="借款明细，可横向滚动">
            <table class="evolution-table">
              <thead>
                <tr>
                  <th>关联支付</th>
                  <th>借款本金</th>
                  <th>未还本金</th>
                  <th>借款日</th>
                  <th>免息截止日</th>
                  <th>逾期日利率</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in loans" :key="item.id">
                  <td>{{ item.paymentKey }}</td>
                  <td>¥{{ money(item.principal) }}</td>
                  <td>¥{{ money(item.outstanding) }}</td>
                  <td>{{ item.borrowedOn }}</td>
                  <td class="evolution-number">{{ item.dueDate }}</td>
                  <td>{{ percent(item.dailyRate) }}</td>
                  <td>
                    <span
                      class="evolution-status"
                      :class="{ 'is-pending': item.status === 'PENDING', 'is-overdue': item.status === 'OVERDUE' }"
                    >{{ loanLabels[item.status] }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
            <p v-if="!loans.length && !loadingLoans && !loanError">暂无借款记录</p>
          </div>
          <details class="wallet-terms">
            <summary>透支与还款规则</summary>
            <p>透支限有效会员，支付时自动使用可用额度。新透支周期免息 {{ snapshot.policy.graceDays }} 天，逾期日利率 {{ percent(snapshot.policy.dailyInterestRate) }}。</p>
            <p>同一周期追加借款沿用首次透支的免息截止日和日利率。退款只抵扣原订单未还本金，余款退回余额。还款先付利息，再按借款顺序偿还本金。</p>
          </details>
          <p v-if="loanError" role="alert">{{ loanError }}</p>
          <button
            v-if="hasMoreLoans || loanError"
            type="button"
            :disabled="busy || loadingLoans"
            @click="loadLoans(loans.length > 0)"
          >
            {{ loadingLoans ? '加载中…' : loanError ? '重试' : '加载更多借款' }}
          </button>
        </section>
      </template>
    </main>
  </div>
</template>
<script setup>
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import PageHeader from '../components/PageHeader.vue';
import { apiData, errorMessage, requestKey } from '../services/evolutionService';
import { buildPageQuery, mergeCursorPage } from '../utils/pagination';
import '../assets/styles/evolution.css';
const route = useRoute();
const merchant = computed(() => route.path === '/merchant/wallet');
const base = computed(() =>
  merchant.value ? `/api/v1/wallet/business/${route.query.businessId}` : '/api/v1/wallet'
);
const snapshot = ref(null),
  history = ref([]),
  busy = ref(false),
  failed = ref(false),
  message = ref('');
const historyType = ref(''),
  historyHasMore = ref(false),
  historyNextBeforeId = ref(null),
  loadingMore = ref(false);
const loans = ref([]),
  loanStatus = ref(''),
  hasMoreLoans = ref(false),
  loadingLoans = ref(false),
  loanError = ref('');
const loanLabels = { PENDING: '待还款', OVERDUE: '已逾期', REPAID: '已还清' };
const operation = ref(merchant.value ? 'withdraw' : 'recharge'),
  amount = ref('100');
const pending = new Map();
const types = {
  RECHARGE: '充值',
  WITHDRAW: '提现',
  REPAY: '还款',
  PAYMENT: '订单支付',
  REFUND: '订单退款',
  MEMBERSHIP: '会员购买'
};
const statuses = { FROZEN: '冻结中', COMPLETED: '已完成', REFUNDED: '已退款' };
const money = (value) => Number(value || 0).toFixed(2);
// 只合计界面上已确认到分的两项金额，费率及净额均由服务端试算。
const sumMoney = (a, b) => money((Math.round(Number(a) * 100) + Math.round(Number(b) * 100)) / 100);
const percent = (value) => `${Number((Number(value) * 100).toFixed(4))}%`;
const date = (value) => new Date(value).toLocaleString('zh-CN');
const rechargeQuote = ref(null);
const withdrawal = ref(null),
  previewError = ref(''),
  previewRetry = ref(0);
const validAmount = computed(() => {
  const value = Number(amount.value);
  return value > 0 && value <= 1000000 && Number(value.toFixed(2)) === value;
});

const readyToSubmit = computed(() => {
  if (!snapshot.value || !validAmount.value) return false;
  if (operation.value === 'withdraw') return withdrawal.value != null;
  if (operation.value === 'recharge') return rechargeQuote.value?.reward != null;
  return operation.value === 'repay';
});

// 金额、店铺或账户变化后，旧请求即使晚到也不能覆盖新试算。
watch([operation, amount, base, snapshot, previewRetry], ([action, value, path, account], _, onCleanup) => {
  withdrawal.value = null;
  rechargeQuote.value = null;
  previewError.value = '';
  if (!account || action === 'repay' || !validAmount.value) return;
  let active = true;
  const timer = setTimeout(async () => {
    try {
      const result = await apiData('get', buildPageQuery(`${path}/${action}/preview`, { amount: value }));
      if (!active) return;
      if (action === 'recharge') rechargeQuote.value = result;
      else if (Number(result?.netReceived) > 0) withdrawal.value = result;
      else previewError.value = '扣除手续费后到账金额须大于 0 元，请提高提现金额';
    } catch (error) {
      if (active) previewError.value = errorMessage(error);
    }
  }, 250);
  onCleanup(() => {
    active = false;
    clearTimeout(timer);
  });
});

const preview = computed(() => {
  if (!snapshot.value) return '';
  if (!validAmount.value) return '金额须大于 0、不超过 1000000 元，且最多两位小数';
  const { wallet } = snapshot.value;
  if (operation.value === 'recharge') {
    if (rechargeQuote.value?.reward == null) return previewError.value || '正在试算充值奖励…';
    return '充值奖励 ¥' + money(rechargeQuote.value.reward);
  }
  if (operation.value === 'repay')
    return `待还本息 ¥${money(Number(wallet.debt) + Number(wallet.interest))}，先还利息。`;
  const quote = withdrawal.value;
  if (!quote) return previewError.value || '正在试算提现金额…';
  return `可提现本金 ¥${money(quote.withdrawablePrincipal)}；预计到账 ¥${money(
    quote.netReceived
  )}，手续费 ¥${money(quote.fee)}，另回收奖励 ¥${money(quote.reclaimedBonus)}。`;
});

const loanPageSize = 20;
let loanRequest = 0;
async function loadLoans(append) {
  if (append && (loadingLoans.value || !hasMoreLoans.value)) return;
  const request = ++loanRequest;
  if (!append) {
    loans.value = [];
    hasMoreLoans.value = false;
  }
  loadingLoans.value = true;
  loanError.value = '';
  try {
    const rows = await apiData(
      'get',
      buildPageQuery('/api/v1/wallet/loans', {
        status: loanStatus.value,
        beforeId: append ? loans.value[loans.value.length - 1].id : null,
        limit: loanPageSize + 1
      })
    );
    if (request !== loanRequest) return;
    hasMoreLoans.value = rows.length > loanPageSize;
    loans.value.push(...rows.slice(0, loanPageSize));
  } catch (error) {
    if (request === loanRequest) loanError.value = errorMessage(error);
  } finally {
    if (request === loanRequest) loadingLoans.value = false;
  }
}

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
    const url = buildPageQuery(`${base.value}/transactions/page`, {
      type: historyType.value,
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
  const request = ++historyRequest;
  loadingMore.value = false;
  const [snap, firstPage] = await Promise.all([
    apiData('get', merchant.value ? base.value : `${base.value}/me`),
    apiData('get', buildPageQuery(`${base.value}/transactions/page`, { type: historyType.value, limit: 20 }))
  ]);
  snapshot.value = snap;
  if (request === historyRequest) {
    const page = mergeCursorPage([], firstPage, false);
    history.value = page.items;
    historyHasMore.value = page.hasMore;
    historyNextBeforeId.value = page.nextBeforeId;
  }
  if (!merchant.value) await loadLoans(false);
}
async function load() {
  if (busy.value) return;
  busy.value = true;
  failed.value = false;
  try {
    await fetchState();
    message.value = '';
  } catch (error) {
    failed.value = true;
    message.value = errorMessage(error);
  } finally {
    busy.value = false;
  }
}
async function submit() {
  if (busy.value || !readyToSubmit.value) return;
  busy.value = true;
  const fingerprint = `${base.value}:${operation.value}:${Number(amount.value).toFixed(2)}`;
  if (!pending.has(fingerprint)) pending.set(fingerprint, requestKey());
  let committed = false;
  try {
    const payload = { amount: Number(amount.value), requestKey: pending.get(fingerprint) };
    if (operation.value === 'recharge') payload.expectedBonus = rechargeQuote.value.reward;
    if (operation.value === 'withdraw') {
      payload.expectedNetReceived = withdrawal.value.netReceived;
      payload.expectedReclaimedBonus = withdrawal.value.reclaimedBonus;
    }
    snapshot.value = await apiData('post', `${base.value}/${operation.value}`, payload);
    committed = true;
    pending.delete(fingerprint);
    await fetchState();
    message.value = '操作成功，账户已更新。';
  } catch (error) {
    if (!committed && error?.response?.data?.code === 'QUOTE_CHANGED') {
      pending.delete(fingerprint);
      withdrawal.value = null;
      rechargeQuote.value = null;
      previewRetry.value++;
      message.value =
        operation.value === 'recharge'
          ? '充值奖励已变化，本次未入账。请核对新奖励后重新确认。'
          : '提现条件已变化，本次未扣款。请核对新的试算结果后重新确认。';
      return;
    }
    message.value = committed ? '资金操作已成功，流水刷新失败。请重新加载页面查看。' : errorMessage(error);
  } finally {
    busy.value = false;
  }
}
onMounted(load);
</script>

<style scoped>
.wallet-page {
  --wallet-pad: clamp(16px, 2.6vw, 26px);
  font-variant-numeric: tabular-nums;
}
.wallet-overview { display: grid; gap: 12px; }
.wallet-overview.is-merchant { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.wallet-balance, .merchant-frozen {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 22px var(--wallet-pad);
  border: 1px solid var(--finance-line);
  border-radius: 15px;
  background: var(--finance-soft);
  color: var(--finance-ink);
  font-size: 16px;
  font-weight: 600;
}
.wallet-balance { background: linear-gradient(115deg, var(--finance-strong), var(--finance-accent)); color: var(--finance-on-accent); border-color: transparent; }
.wallet-balance h2, .merchant-frozen strong {
  margin: 6px 0;
  font-size: clamp(26px, 4.6vw, 40px);
  font-weight: 700;
  line-height: 1.25;
  overflow-wrap: anywhere;
  white-space: normal;
}
.wallet-balance > small, .merchant-frozen small { font-size: 13px; font-weight: 400; color: inherit; }
.wallet-balance i { margin-right: 6px; }
.account-tag { position: absolute; top: 25px; right: var(--wallet-pad); color: inherit; font-size: 12px; font-weight: 400; }
.wallet-metrics.evolution-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.wallet-metrics.evolution-grid strong { white-space: normal; overflow-wrap: anywhere; }
.wallet-operation, .wallet-history, .wallet-loans {
  padding: var(--wallet-pad);
  border-radius: 15px;
  border-color: var(--finance-line);
  color: var(--finance-ink);
}
.wallet-operation { padding: 0; overflow: hidden; }
.wallet-calculator { padding: var(--wallet-pad); }
.evolution-section-heading { gap: 10px; margin-bottom: 15px; }
.evolution-section-heading h2 { border-left: 4px solid var(--finance-accent); padding-left: 10px; line-height: 1.2; font-size: 20px; }
.wallet-calculator .evolution-badge, .wallet-count { color: var(--finance-muted); font-size: 13px; }
.wallet-calculator .evolution-form { display: grid; grid-template-columns: 1fr 1.7fr minmax(110px,.65fr); gap: 14px; }
.wallet-calculator label { color: var(--finance-muted); font-size: 14px; gap: 4px; }
.wallet-calculator form :is(select, input, button) { height: 44px; padding-block: 6px; }
.wallet-calculator form button { background: var(--finance-accent); color: var(--finance-on-accent); }
.wallet-calculator .evolution-preview { display: block; margin: 18px 0 0; background: none; padding: 0; border: none; }
.wallet-quote {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  overflow: hidden;
  border-radius: 10px;
  border: 1px solid var(--finance-line);
}
.wallet-quote > div { padding: 15px 20px; display: grid; align-content: center; gap: 3px; }
.wallet-quote > div:first-child { background: var(--finance-soft); }
.quote-total, .quote-line, .wallet-quote footer { display: flex; justify-content: space-between; align-items: baseline; gap: 4px 12px; flex-wrap: wrap; }
.quote-total { font-size: 15px; font-weight: 600; }
.wallet-quote:not(.recharge) .quote-total { margin-bottom: 5px; }
.quote-total strong { font-size: clamp(23px, 3vw, 30px); line-height: 1.45; letter-spacing: -.6px; overflow-wrap: anywhere; }
.wallet-quote > div:first-child strong { color: var(--finance-accent); }
.quote-line { color: var(--finance-muted); font-size: 14px; }
.wallet-quote b { font-weight: 600; color: var(--finance-ink); }
.wallet-quote footer { grid-column: 1 / -1; padding: 10px 20px; background: var(--finance-pale); border-top: 1px solid var(--finance-line); color: var(--finance-muted); }
.wallet-notice { display: flex; align-items: center; gap: 12px; padding: 15px 18px; background: var(--finance-soft); border-radius: 10px; }
.wallet-notice.is-error { color: var(--finance-error); background: var(--finance-error-fill); }
.wallet-notice i { font-size: 19px; color: inherit; }
.wallet-notice button { margin-left: auto; flex-shrink: 0; padding: 6px 12px; min-height: 38px; }
.wallet-guidance { padding: 12px var(--wallet-pad); border-top: 1px solid var(--finance-line); background: var(--finance-pale); color: var(--finance-muted); font-size: 13px; }
.wallet-filter { margin-left: auto; color: var(--finance-muted); display: flex; gap: 10px; align-items: center; }
.wallet-filter select { color: var(--finance-ink); min-height: 36px; padding: 5px 12px; min-width: 104px; }
.evolution-scroll { border: 1px solid var(--finance-line); border-radius: 10px; }
.evolution-table :is(th, td) { padding: 12px clamp(8px, 1.35vw, 16px); font-size: 14px; text-align: center; }
.evolution-table th { color: var(--finance-ink); font-weight: 600; background: var(--finance-soft); padding-block: 10px; }
.evolution-table tr > :first-child { text-align: left; }
.evolution-table tr > :is(:nth-child(2), :nth-child(3)), .wallet-history tr > :nth-child(4) { text-align: right; }
.evolution-table td small { color: var(--finance-muted); font-size: 12px; }
.evolution-table .evolution-number { color: var(--finance-accent); font-size: 15px; }
.evolution-table .evolution-status { font-size: 13px; color: var(--finance-accent); background: var(--finance-soft); font-weight: 600; }
.evolution-table .is-pending { color: var(--finance-ink); background: var(--finance-pale); box-shadow: inset 0 0 0 1px var(--finance-line); }
.evolution-table .is-overdue { color: var(--finance-error); background: var(--finance-error-fill); }
.wallet-terms { margin-top: 12px; color: var(--finance-muted); font-size: 13px; }
.wallet-terms summary { cursor: pointer; }
@media (max-width: 929px) {
  .wallet-metrics.evolution-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 630px) {
  .wallet-overview.is-merchant, .wallet-quote { grid-template-columns: minmax(0, 1fr); }
  .wallet-calculator .evolution-form { grid-template-columns: 1fr 1.3fr; gap: 10px; }
  .wallet-calculator form button { grid-column: 1 / -1; }
  .wallet-calculator form :is(select, input) { width: 100%; padding-inline: 8px; }
  .wallet-notice { flex-wrap: wrap; padding: 14px; }
  .wallet-notice span { flex: 1 1 170px; }
  .wallet-quote > div, .wallet-quote footer { padding: 12px 14px; }
  .wallet-quote footer span { display: flex; width: 100%; justify-content: space-between; }
  .wallet-filter select { min-width: 82px; padding-inline: 5px; }
  .wallet-count { display: none; }
  .evolution-section-heading h2 { font-size: 17px; }
}
</style>
