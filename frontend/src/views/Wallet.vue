<template>
  <div class="evolution-page">
    <PageHeader :title="merchant ? '商家资金账户' : '我的钱包'" />
    <main class="evolution-content">
      <nav v-if="!merchant" class="evolution-actions"><router-link to="/membership">会员权益与抽奖</router-link><router-link to="/points">积分中心</router-link></nav>
      <p v-if="message" class="evolution-message" role="status">{{ message }}</p>
      <button v-if="failed" @click="load" :disabled="busy">重新加载</button>
      <template v-if="snapshot">
        <section class="evolution-hero"><span>可用余额</span><h2>¥{{ money(snapshot.wallet.balance) }}</h2><p>{{ merchant ? '订单支付后货款冻结，顾客确认收货后可提现。' : '奖励金可消费；提现时按比例收回关联奖励。' }}</p></section>
        <section class="evolution-panel evolution-grid">
          <div>冻结货款<strong>¥{{ money(snapshot.wallet.frozen) }}</strong></div>
          <div v-if="!merchant">未用奖励<strong>¥{{ money(snapshot.wallet.bonus) }}</strong></div>
          <div v-if="!merchant">可用透支<strong>¥{{ money(snapshot.availableCredit) }}</strong></div>
          <div v-if="!merchant">待还本金 / 利息<strong>¥{{ money(snapshot.wallet.debt) }} / {{ money(snapshot.wallet.interest) }}</strong></div>
        </section>
        <section class="evolution-panel">
          <h2>{{ merchant ? '提现' : '资金操作' }}</h2>
          <form class="evolution-form" @submit.prevent="submit">
            <label>操作<select v-model="operation" :disabled="busy"><option v-if="!merchant" value="recharge">模拟充值</option><option value="withdraw">模拟提现</option><option v-if="!merchant" value="repay">归还透支</option></select></label>
            <label>金额（元）<input v-model="amount" type="number" min="0.01" max="1000000" step="0.01" required :disabled="busy"></label>
            <button :disabled="busy">{{ busy ? '处理中…' : '确认' }}</button>
          </form>
          <p class="evolution-hint">{{ preview }}</p>
          <p v-if="!merchant" class="evolution-hint">满 ¥{{ money(snapshot.policy.rechargeThreshold) }} 奖励 {{ percent(snapshot.policy.rewardRate) }}；透支免息 {{ snapshot.policy.graceDays }} 天，逾期日利率 {{ percent(snapshot.policy.dailyInterestRate) }}。奖励余额不能用于还款。</p>
          <p class="evolution-hint">课程演示资金，不连接银行或第三方支付。透支限有效会员使用，支付时自动使用可用额度。</p>
        </section>
        <section class="evolution-panel"><h2>交易流水</h2><div class="evolution-scroll"><table class="evolution-table"><thead><tr><th>类型 / 时间</th><th>金额</th><th>手续费</th><th>奖励 / 回收</th><th>出账 → 入账钱包</th><th>状态</th></tr></thead><tbody><tr v-for="item in history" :key="item.id"><td>{{ types[item.type] || item.type }}<br><small>{{ date(item.createdAt) }}</small></td><td>¥{{ money(item.amount) }}</td><td>{{ money(item.fee) }}</td><td>{{ money(item.bonus) }}</td><td>{{ item.fromWalletId || '外部' }} → {{ item.toWalletId || '外部' }}</td><td>{{ statuses[item.status] || item.status }}</td></tr></tbody></table><p v-if="!history.length" class="evolution-hint">暂无交易</p></div></section>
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
import '../assets/styles/evolution.css';
const route = useRoute();
const merchant = computed(() => route.path === '/merchant/wallet');
const base = computed(() => merchant.value ? `/api/v1/wallet/business/${route.query.businessId}` : '/api/v1/wallet');
const snapshot = ref(null), history = ref([]), busy = ref(false), failed = ref(false), message = ref('');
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
async function fetchState() {
  [snapshot.value, history.value] = await Promise.all([
    apiData('get', merchant.value ? base.value : `${base.value}/me`), apiData('get', `${base.value}/transactions`)
  ]);
  if(!merchant.value)loans.value=await apiData('get','/api/v1/wallet/loans');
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
