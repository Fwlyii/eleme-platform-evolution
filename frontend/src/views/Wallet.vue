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
        <section class="evolution-hero wallet-balance">
          <div>
            <span class="evolution-eyebrow">可用余额</span>
            <h2>
              <small>¥</small>
              {{ money(snapshot.wallet.balance) }}
            </h2>
            <p>
              {{
                merchant
                  ? '顾客确认收货后，冻结货款转入可用余额。'
                  : '包含可消费奖励金；提现时按规则回收关联奖励。'
              }}
            </p>
          </div>
          <span class="evolution-hero-symbol" aria-hidden="true"><i class="fa fa-credit-card"></i></span>
          <span class="evolution-demo-tag">课程演示账户</span>
        </section>
        <section class="evolution-panel evolution-grid wallet-metrics" aria-label="账户明细">
          <div>
            <span>
              <i class="fa fa-snowflake-o" aria-hidden="true"></i>
              冻结货款
            </span>
            <strong>¥{{ money(snapshot.wallet.frozen) }}</strong>
            <small>待顾客确认收货</small>
          </div>
          <div v-if="!merchant">
            <span>
              <i class="fa fa-gift" aria-hidden="true"></i>
              未用奖励
            </span>
            <strong>¥{{ money(snapshot.wallet.bonus) }}</strong>
            <small>可消费，不可直接提现</small>
          </div>
          <div v-if="!merchant">
            <span>
              <i class="fa fa-credit-card" aria-hidden="true"></i>
              可用透支
            </span>
            <strong>¥{{ money(snapshot.availableCredit) }}</strong>
            <small>有效会员专属额度</small>
          </div>
          <div v-if="!merchant">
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
        <section class="evolution-panel">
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
          <p class="evolution-preview">
            <i class="fa fa-info-circle" aria-hidden="true"></i>
            <span role="status">{{ preview }}</span>
            <button
              v-if="previewError"
              type="button"
              class="secondary"
              :disabled="busy"
              @click="previewRetry++"
            >
              重新试算
            </button>
          </p>
          <p v-if="!merchant" class="evolution-hint">
            满 ¥{{ money(rechargeQuote?.rechargeThreshold ?? snapshot.policy.rechargeThreshold) }} 奖励
            {{ percent(rechargeQuote?.rewardRate ?? snapshot.policy.rewardRate) }}。新透支周期免息
            {{ snapshot.policy.graceDays }} 天，逾期日利率
            {{ percent(snapshot.policy.dailyInterestRate) }}。奖励余额不能用于还款。
          </p>
          <p class="evolution-hint">
            课程演示资金，不连接银行或第三方支付。透支限有效会员使用，支付时自动使用可用额度。
          </p>
        </section>
        <section class="evolution-panel">
          <div class="evolution-section-heading">
            <h2>交易流水</h2>
            <span class="evolution-hint">{{ history.length }} 条记录</span>
          </div>
          <div class="evolution-form">
            <label>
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
                  <th>金额</th>
                  <th>手续费</th>
                  <th>奖励 / 回收</th>
                  <th>出账 → 入账钱包</th>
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
                  <td>{{ money(item.fee) }}</td>
                  <td>{{ money(item.bonus) }}</td>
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
        <section v-if="!merchant" class="evolution-panel">
          <h2>透支借款记录</h2>
          <label>
            状态
            <select v-model="loanStatus" :disabled="busy" @change="loadLoans(false)">
              <option value="">全部</option>
              <option v-for="(label, code) in loanLabels" :key="code" :value="code">{{ label }}</option>
            </select>
          </label>
          <p class="evolution-hint">
            同一周期追加借款沿用首次透支的免息截止日和日利率。退款只抵扣原订单未还本金，余款退回余额。还款先付利息，再按借款顺序偿还本金。
          </p>
          <div class="evolution-scroll">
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
                  <td>{{ item.dueDate }}</td>
                  <td>{{ percent(item.dailyRate) }}</td>
                  <td>{{ loanLabels[item.status] }}</td>
                </tr>
              </tbody>
            </table>
            <p v-if="!loans.length && !loadingLoans && !loanError">暂无借款记录</p>
          </div>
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
