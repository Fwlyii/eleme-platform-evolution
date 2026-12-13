<template>
  <div class="evolution-page wallet-page">
    <PageHeader :title="merchant ? '商家资金账户' : '我的钱包'"><span class="evolution-header-mark">资产中心</span></PageHeader>
    <main class="evolution-content">
      <div class="evolution-intro"><div><span class="evolution-eyebrow">{{ merchant ? '商家结算' : '我的资产' }}</span><h2>资金总览</h2><p>余额、奖励与交易记录，清楚掌握每一笔变化。</p></div><nav v-if="!merchant" class="evolution-actions"><router-link to="/membership"><i class="fa fa-diamond" aria-hidden="true"></i>会员权益</router-link><router-link to="/points">积分中心 <span aria-hidden="true">↗</span></router-link></nav></div>
      <p v-if="message" class="evolution-message" role="status">{{ message }}</p>
      <button v-if="failed" @click="load" :disabled="busy">重新加载</button>
      <template v-if="snapshot">
        <section class="evolution-hero wallet-balance"><div><span class="evolution-eyebrow">可用余额</span><h2><small>¥</small>{{ money(snapshot.wallet.balance) }}</h2><p>{{ merchant ? '顾客确认收货后，冻结货款转入可用余额。' : '包含可消费奖励金；提现时按规则回收关联奖励。' }}</p></div><span class="evolution-hero-symbol" aria-hidden="true"><i class="fa fa-credit-card"></i></span><span class="evolution-demo-tag">课程演示账户</span></section>
        <section class="evolution-panel evolution-grid wallet-metrics" aria-label="账户明细">
          <div><span><i class="fa fa-snowflake-o" aria-hidden="true"></i>冻结货款</span><strong>¥{{ money(snapshot.wallet.frozen) }}</strong><small>待顾客确认收货</small></div>
          <div v-if="!merchant"><span><i class="fa fa-gift" aria-hidden="true"></i>未用奖励</span><strong>¥{{ money(snapshot.wallet.bonus) }}</strong><small>可消费，不可直接提现</small></div>
          <div v-if="!merchant"><span><i class="fa fa-credit-card" aria-hidden="true"></i>可用透支</span><strong>¥{{ money(snapshot.availableCredit) }}</strong><small>有效会员专属额度</small></div>
          <div v-if="!merchant"><span><i class="fa fa-clock-o" aria-hidden="true"></i>待还本金 / 利息</span><strong>¥{{ money(snapshot.wallet.debt) }} <small>/ {{ money(snapshot.wallet.interest) }}</small></strong><small>还款优先偿还利息</small></div>
        </section>
        <section class="evolution-panel">
          <div class="evolution-section-heading"><h2>{{ merchant ? '提现' : '资金操作' }}</h2><span class="evolution-badge">模拟交易</span></div>
          <form class="evolution-form" @submit.prevent="submit">
            <label>操作<select v-model="operation" aria-label="操作" :disabled="busy"><option v-if="!merchant" value="recharge">模拟充值</option><option value="withdraw">模拟提现</option><option v-if="!merchant" value="repay">归还透支</option></select></label>
            <label class="wallet-amount-label">金额（元）<input v-model="amount" type="number" min="0.01" max="1000000" step="0.01" required :disabled="busy"></label>
            <button :disabled="busy">{{ busy ? '处理中…' : '确认' }}</button>
          </form>
          <p class="evolution-preview"><i class="fa fa-info-circle" aria-hidden="true"></i><span>{{ preview }}</span></p>
          <p v-if="!merchant" class="evolution-hint">满 ¥{{ money(snapshot.policy.rechargeThreshold) }} 奖励 {{ percent(snapshot.policy.rewardRate) }}；透支免息 {{ snapshot.policy.graceDays }} 天，逾期日利率 {{ percent(snapshot.policy.dailyInterestRate) }}。奖励余额不能用于还款。</p>
          <p class="evolution-hint">课程演示资金，不连接银行或第三方支付。透支限有效会员使用，支付时自动使用可用额度。</p>
        </section>
        <section class="evolution-panel"><div class="evolution-section-heading"><h2>交易流水</h2><span class="evolution-hint">{{ history.length }} 条记录</span></div><div class="evolution-form"><label>交易类型<select v-model="historyType" :disabled="busy" @change="loadHistory(false)"><option value="">全部</option><option v-for="(label, code) in types" :key="code" :value="code">{{ label }}</option></select></label></div><div class="evolution-scroll" tabindex="0" aria-label="交易流水，可横向滚动"><table class="evolution-table"><thead><tr><th>类型 / 时间</th><th>金额</th><th>手续费</th><th>奖励 / 回收</th><th>出账 → 入账钱包</th><th>状态</th></tr></thead><tbody><tr v-for="item in history" :key="item.id"><td>{{ types[item.type] || item.type }}<br><small>{{ date(item.createdAt) }}</small></td><td class="evolution-number">¥{{ money(item.amount) }}</td><td>{{ money(item.fee) }}</td><td>{{ money(item.bonus) }}</td><td>{{ item.fromWalletId || '外部' }} → {{ item.toWalletId || '外部' }}</td><td><span class="evolution-status" :class="{ 'is-success': item.status==='COMPLETED', 'is-pending': item.status==='FROZEN' }">{{ statuses[item.status] || item.status }}</span></td></tr></tbody></table><p v-if="!history.length" class="evolution-empty">暂无交易，完成资金操作后会在这里留下记录。</p></div><div v-if="historyHasMore" class="evolution-actions" style="margin-top:12px"><button type="button" :disabled="busy || loadingMore" @click="loadHistory(true)">{{ loadingMore ? '加载中…' : '加载更多流水' }}</button></div></section>
        <section v-if="!merchant" class="evolution-panel"><h2>透支借款记录</h2><label>状态 <select v-model="loanStatus"><option value="">全部</option><option value="PENDING">待还款</option><option value="OVERDUE">已逾期</option><option value="REPAID">已还清</option></select></label><p class="evolution-hint">透支自动发生于余额不足的订单支付，还款先付利息再按借款顺序偿还本金；计息规则以钱包规则为准。</p><div class="evolution-scroll"><table class="evolution-table"><thead><tr><th>关联支付</th><th>借款本金</th><th>未还本金</th><th>借款日</th><th>免息截至</th><th>状态</th></tr></thead><tbody><tr v-for="item in filteredLoans" :key="item.id"><td>{{ item.paymentKey }}</td><td>¥{{ money(item.principal) }}</td><td>¥{{ money(item.outstanding) }}</td><td>{{ item.borrowedOn }}</td><td>{{ item.dueDate }}</td><td>{{ loanLabels[loanState(item)] }}</td></tr></tbody></table><p v-if="!filteredLoans.length">暂无借款记录</p></div></section>
      </template>
    </main>
  </div>
</template>
<script setup>
import { computed, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
import PageHeader from '../components/PageHeader.vue';
import { apiData, errorMessage, requestKey } from '../services/evolutionService';
import { buildPageQuery, mergeCursorPage } from '../utils/pagination';
import '../assets/styles/evolution.css';
const route = useRoute();
const merchant = computed(() => route.path === '/merchant/wallet');
const base = computed(() => merchant.value ? `/api/v1/wallet/business/${route.query.businessId}` : '/api/v1/wallet');
const snapshot = ref(null), history = ref([]), busy = ref(false), failed = ref(false), message = ref('');
const historyType = ref(''), historyHasMore = ref(false), historyNextBeforeId = ref(null), loadingMore = ref(false);
const loans=ref([]),loanStatus=ref('');
const loanLabels={PENDING:'待还款',OVERDUE:'已逾期',REPAID:'已还清'};
const loanState=item=>Number(item.outstanding)===0?'REPAID':item.dueDate<new Date().toLocaleDateString('en-CA')?'OVERDUE':'PENDING';
const filteredLoans=computed(()=>loans.value.filter(item=>!loanStatus.value||loanState(item)===loanStatus.value));
const operation = ref(merchant.value ? 'withdraw' : 'recharge'), amount = ref('100');
const pending = new Map();
const types = {RECHARGE:'充值',WITHDRAW:'提现',REPAY:'还款',PAYMENT:'订单支付',REFUND:'订单退款',MEMBERSHIP:'会员购买'};
const statuses = {FROZEN:'冻结中',COMPLETED:'已完成',REFUNDED:'已退款'};
const money = value => Number(value || 0).toFixed(2);
const percent = value => `${Number((Number(value)*100).toFixed(4))}%`;
const date = value => new Date(value).toLocaleString('zh-CN');
const preview = computed(() => {
  if (!snapshot.value) return '';
  const number = Number(amount.value), policy = snapshot.value.policy, wallet = snapshot.value.wallet;
  if (!(number > 0)) return '请输入有效金额';
  if (operation.value === 'recharge') return `充值奖励 ¥${money(number >= policy.rechargeThreshold ? Math.floor(number * policy.rewardRate * 100)/100 : 0)}`;
  if (operation.value === 'repay') return `待还本息 ¥${money(Number(wallet.debt) + Number(wallet.interest))}，先还利息。`;
  const principal = Number(wallet.balance) - Number(wallet.bonus);
  const bonus = principal > 0 ? Math.min(Number(wallet.bonus), Math.ceil(Number(wallet.bonus)*number/principal*100)/100) : 0;
  const fee = Math.min(number, Math.ceil(number * policy.withdrawalFeeRate*100)/100);
  return `可提现本金 ¥${money(principal)}；预计到账 ¥${money(number-fee)}，手续费 ¥${money(fee)}，另回收奖励 ¥${money(bonus)}。`;
});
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
  if (!merchant.value) loans.value = await apiData('get', '/api/v1/wallet/loans');
}
async function load() {
  if (busy.value) return;
  busy.value = true; failed.value = false;
  try { await fetchState(); message.value = ''; } catch (error) { failed.value = true; message.value = errorMessage(error); }
  finally { busy.value = false; }
}
async function submit() {
  if (busy.value) return;
  busy.value = true;
  const fingerprint = `${operation.value}:${Number(amount.value).toFixed(2)}`;
  if (!pending.has(fingerprint)) pending.set(fingerprint, requestKey());
  let committed = false;
  try {
    snapshot.value = await apiData('post', `${base.value}/${operation.value}`, {amount:Number(amount.value),requestKey:pending.get(fingerprint)});
    committed = true;
    pending.delete(fingerprint); await fetchState(); message.value = '操作成功，账户已更新。';
  } catch (error) { message.value = committed ? '资金操作已成功，流水刷新失败；请重新加载页面查看。' : errorMessage(error); }
  finally { busy.value = false; }
}
onMounted(load);
</script>
