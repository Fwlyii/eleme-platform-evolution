<template>
  <div class="assets-page">
    <PageHeader title="钱包与优惠" back-to="/myInformation" />
    <p v-if="loading" class="hint" role="status">加载资产中…</p>
    <p v-else-if="loadError" class="hint" role="alert">
      {{ loadError }}
      <button @click="refresh">重新加载</button>
    </p>
    <main v-else>
      <div class="asset-evolution-links">
        <router-link to="/wallet">钱包管理 · 提现与透支</router-link>
        <router-link to="/points">积分中心 · 有效期与兑换</router-link>
      </div>
      <section class="balance-card">
        <div>
          <span>账户余额</span>
          <strong>¥{{ money(asset.balance) }}</strong>
        </div>
        <button @click="recharge" :disabled="busy">模拟充值</button>
      </section>
      <section class="asset-grid">
        <div>
          <b>{{ asset.points || 0 }}</b>
          <span>积分</span>
        </div>
        <div>
          <b>{{ asset.availableCoupons || 0 }}</b>
          <span>可用优惠券</span>
        </div>
        <div>
          <b>{{ asset.member ? '会员中' : '普通用户' }}</b>
          <span>{{ asset.member ? '到期 ' + formatDate(asset.membershipExpire) : '95折会员' }}</span>
        </div>
      </section>
      <section class="coupon-card">
        <div class="coupon-heading">
          <div>
            <h2>我的红包</h2>
            <p>结算时会按门槛展示可用红包</p>
          </div>
          <button @click="claimCoupon" :disabled="busy || welcomeClaimed">
            {{ busy ? '处理中' : welcomeClaimed ? '新人券已领取' : '领取新人券' }}
          </button>
        </div>
        <div v-if="coupons.length" class="coupon-list">
          <div v-for="coupon in coupons" :key="coupon.id" class="coupon-item">
            <strong>
              <small>¥</small>
              {{ money(coupon.discountAmount) }}
            </strong>
            <span>
              <b>{{ coupon.name }}</b>
              <small>
                满 ¥{{ money(coupon.minOrderAmount) }} 可用 · {{ formatDate(coupon.expiresAt) }} 到期
              </small>
            </span>
          </div>
        </div>
        <p v-else class="empty-coupon">暂无可用红包</p>
      </section>
      <section class="membership-card">
        <div>
          <h2>白银 · 黄金 · 钻石会员</h2>
          <p>消费积分、会员抽奖、生日礼遇与专属透支额度</p>
        </div>
        <router-link to="/membership">开通与续费</router-link>
      </section>
      <section class="stats-card">
        <h2>我的消费</h2>
        <div class="stats-row">
          <span>
            已完成订单
            <b>{{ spending.completedOrderCount || 0 }}</b>
          </span>
          <span>
            累计消费
            <b>¥{{ money(spending.totalSpent) }}</b>
          </span>
          <span>
            常去店铺
            <b>{{ spending.visitedBusinessCount || 0 }}</b>
          </span>
        </div>
      </section>
      <section class="ledger-card">
        <h2>资产流水</h2>
        <div v-if="!ledger.length" class="empty-ledger">暂无资产变更</div>
        <div v-for="item in ledger" :key="item.source + '-' + item.id" class="ledger-item">
          <span>
            {{ ledgerLabel(item.type) }}
            <small>{{ item.reason }}</small>
          </span>
          <b :class="{ positive: item.amount > 0 || item.pointsDelta > 0 }">{{ ledgerDelta(item) }}</b>
        </div>
      </section>
      <p class="hint">订单奖励支付后冻结，确认收货后可用。充值为课堂演示用模拟操作。</p>
    </main>
  </div>
</template>
<script setup>
import '../assets/styles/evolution.css';
import PageHeader from '../components/PageHeader.vue';
import { computed, ref, onMounted } from 'vue';
import { requestKey } from '../services/evolutionService';
import request from '../utils/request';
import { toast } from '../utils/toast';

const asset = ref({ balance: 0, points: 0, availableCoupons: 0, member: false });
const spending = ref({ completedOrderCount: 0, totalSpent: 0, visitedBusinessCount: 0 });
const ledger = ref([]);
const coupons = ref([]);
const busy = ref(false);
const loading = ref(true);
const loadError = ref('');
const welcomeClaimed = computed(
  () => Boolean(asset.value.welcomeCouponClaimed) || coupons.value.some((coupon) => coupon.name === '新人券')
);
const errorMessage = (error) => error?.response?.data?.message || error?.message || '操作失败，请重试';
const result = (response) => {
  if (!response?.success) throw new Error(response?.message || '请求失败，请重试');
  return response.data;
};

const load = async () => {
  const responses = await Promise.all([
    request.get('/api/v1/assets/me'),
    request.get('/api/v1/assets/spending-stats'),
    request.get('/api/v1/assets/ledger'),
    request.get('/api/v1/assets/coupons')
  ]);
  const [nextAsset, nextSpending, nextLedger, nextCoupons] = responses.map(result);
  asset.value = nextAsset;
  spending.value = nextSpending || {};
  ledger.value = nextLedger || [];
  coupons.value = nextCoupons || [];
  loadError.value = '';
};

const refresh = async () => {
  loading.value = true;
  try {
    await load();
  } catch (error) {
    loadError.value = errorMessage(error);
  } finally {
    loading.value = false;
  }
};

const mutate = async (action, message) => {
  if (busy.value) return;
  busy.value = true;
  try {
    const response = await action();
    if (response === null) return;
    asset.value = result(response) || asset.value;
    toast.success(message);
    try {
      await load();
    } catch (_) {
      loadError.value = '操作已成功，但列表刷新失败，请重新加载';
    }
  } catch (error) {
    toast.error(errorMessage(error));
  } finally {
    busy.value = false;
  }
};

// 响应丢失时，相同金额的重试沿用原编号。收到成功响应后才能开始下一笔。
const pendingRecharges = new Map();
const recharge = () => {
  if (busy.value) return;
  const input = window.prompt('输入充值金额（1-500元）', '20');
  if (!input) return;
  const value = Number(input);
  if (value < 1 || value > 500 || Number(value.toFixed(2)) !== value) {
    return toast.warning('充值金额须为 1 至 500 元，最多两位小数');
  }
  const amount = value.toFixed(2);
  return mutate(async () => {
    if (!pendingRecharges.has(amount)) {
      const quote = result(await request.get('/api/v1/wallet/recharge/preview', { params: { amount } }));
      if (quote?.reward == null) throw new Error('暂时无法试算充值奖励，请重试');
      if (
        quote.reward > 0 &&
        !window.confirm('充值 ¥' + amount + '，奖励 ¥' + money(quote.reward) + '，确认充值？')
      )
        return null;
      pendingRecharges.set(amount, { amount, expectedBonus: quote.reward, requestKey: requestKey() });
    }
    try {
      const response = await request.post('/api/v1/assets/recharge', null, {
        params: pendingRecharges.get(amount)
      });
      if (response?.success) pendingRecharges.delete(amount);
      return response;
    } catch (error) {
      if (error?.response?.data?.code === 'QUOTE_CHANGED') pendingRecharges.delete(amount);
      throw error;
    }
  }, '充值成功');
};
const claimCoupon = () => {
  if (welcomeClaimed.value) return toast.info('新人券每个账号只能领取一次');
  return mutate(() => request.post('/api/v1/assets/welcome-coupon'), '优惠券已放入卡包');
};
const money = (value) => Number(value || 0).toFixed(2);
const formatDate = (value) => (value ? new Date(value).toLocaleDateString('zh-CN') : '-');
const ledgerLabel = (type) =>
  ({
    RECHARGE: '充值',
    COUPON_GRANT: '优惠券',
    MEMBERSHIP: '会员',
    POINT_EARN: '积分奖励',
    POINT_REFUND: '积分退回',
    POINT_USE: '积分抵扣',
    WALLET_REFUND: '钱包退款',
    WALLET_PAY: '钱包支付',
    WITHDRAW: '提现',
    REPAY: '透支还款',
    PAYMENT: '钱包支付',
    REFUND: '钱包退款',
    POINT_SPEND: '积分消费',
    POINT_EXPIRE: '积分过期',
    POINT_REVOKE: '奖励撤销',
    POINT_UNFREEZE: '积分解冻'
  }[type] || '资产变更');
const ledgerDelta = (item) => {
  const amount = Number(item.amount || 0);
  const points = Number(item.pointsDelta || 0);
  return (
    [
      amount ? (amount > 0 ? '+' : '') + money(amount) + '元' : '',
      points ? (points > 0 ? '+' : '') + points + '分' : ''
    ]
      .filter(Boolean)
      .join(' / ') || '已记录'
  );
};
onMounted(refresh);
</script>
<style scoped>
.assets-page {
  min-height: 100vh;
  background: var(--skin-surface, #f5f8fc);
  color: var(--skin-ink, #29445d);
}
header {
  height: 56px;
  background: var(--skin-brand, #168bd1);
  color: #fff;
  display: flex;
  align-items: center;
  padding: 0 16px;
  gap: 12px;
  position: sticky;
  top: 0;
  z-index: 2;
}
header button {
  border: 0;
  background: none;
  color: #fff;
  font-size: 30px;
  line-height: 1;
}
h1 {
  font-size: 18px;
  margin: 0;
}
main {
  max-width: 640px;
  margin: auto;
  padding: 20px 16px;
}
.balance-card,
.coupon-card,
.membership-card {
  background: #fff;
  border: 1px solid var(--skin-border, #e0ebf4);
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 3px 12px rgba(var(--skin-brand-strong-rgb, 45, 95, 130), 0.06);
}
.balance-card,
.membership-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.balance-card span,
.asset-grid span {
  display: block;
  color: var(--skin-muted, #7d93a6);
  font-size: 13px;
}
.balance-card strong {
  display: block;
  font-size: 32px;
  color: var(--skin-brand, #168bd1);
  margin-top: 8px;
}
.balance-card button,
.coupon-card button,
.membership-card button {
  border: 0;
  background: var(--skin-brand, #168bd1);
  color: #fff;
  border-radius: 7px;
  padding: 9px 14px;
}
.asset-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
  margin: 14px 0;
}
.asset-grid > div {
  background: #fff;
  border: 1px solid var(--skin-border, #e0ebf4);
  border-radius: 10px;
  padding: 16px 10px;
  text-align: center;
}
.asset-grid b {
  display: block;
  font-size: 20px;
  color: var(--skin-brand-strong, #2f628a);
  margin-bottom: 6px;
}
.coupon-card h2,
.membership-card h2 {
  font-size: 16px;
  margin: 0 0 7px;
}
.coupon-card p,
.membership-card p {
  color: var(--skin-muted, #8094a5);
  font-size: 12px;
  margin: 0;
}
.coupon-card button:disabled,
.membership-card button:disabled {
  opacity: 0.6;
}
.coupon-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.coupon-list {
  margin-top: 14px;
  border-top: 1px solid var(--skin-surface, #edf3f7);
}
.coupon-item {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 0;
  border-bottom: 1px solid var(--skin-surface, #edf3f7);
}
.coupon-item:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}
.coupon-item > strong {
  min-width: 66px;
  color: var(--skin-brand, #168bd1);
  font-size: 23px;
}
.coupon-item > strong small {
  font-size: 12px;
  margin-right: 2px;
}
.coupon-item span {
  min-width: 0;
}
.coupon-item span b,
.coupon-item span small {
  display: block;
}
.coupon-item span b {
  font-size: 13px;
  color: var(--skin-ink, #29445d);
  margin-bottom: 4px;
}
.coupon-item span small {
  font-size: 11px;
  color: var(--skin-muted, #8aa0b2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.empty-coupon {
  padding-top: 14px !important;
  margin-top: 14px !important;
  border-top: 1px solid var(--skin-surface, #edf3f7);
}
.membership-card {
  margin-top: 12px;
}
.hint {
  font-size: 12px;
  color: var(--skin-muted, #8aa0b2);
  line-height: 1.7;
  margin: 18px 4px;
}
@media (max-width: 375px) {
  .asset-grid b {
    font-size: 16px;
  }
  .balance-card strong {
    font-size: 26px;
  }
  .coupon-heading {
    align-items: flex-start;
    flex-direction: column;
  }
  .coupon-heading button {
    width: 100%;
  }
}
.stats-card {
  background: #fff;
  border: 1px solid var(--skin-border, #e0ebf4);
  border-radius: 12px;
  padding: 18px 20px;
  margin-top: 12px;
  box-shadow: 0 3px 12px rgba(var(--skin-brand-strong-rgb, 45, 95, 130), 0.06);
}
.stats-card h2 {
  font-size: 16px;
  margin: 0 0 10px;
}
.stats-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  color: var(--skin-muted, #7d93a6);
  font-size: 12px;
  text-align: center;
}
.stats-row b {
  display: block;
  color: var(--skin-brand-strong, #2f628a);
  font-size: 18px;
  margin-top: 5px;
}
.ledger-card {
  background: #fff;
  border: 1px solid var(--skin-border, #e0ebf4);
  border-radius: 12px;
  padding: 18px 20px;
  margin-top: 12px;
  box-shadow: 0 3px 12px rgba(var(--skin-brand-strong-rgb, 45, 95, 130), 0.06);
}
.ledger-card h2 {
  font-size: 16px;
  margin: 0 0 10px;
}
.ledger-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 9px 0;
  border-bottom: 1px solid var(--skin-surface, #eef3f7);
  font-size: 13px;
}
.ledger-item:last-child {
  border-bottom: 0;
}
.ledger-item small {
  display: block;
  color: var(--skin-muted, #94a6b4);
  font-size: 11px;
  margin-top: 3px;
}
.ledger-item b {
  color: var(--skin-muted, #7f94a4);
  font-size: 12px;
}
.ledger-item b.positive {
  color: var(--skin-brand, #168bd1);
}
.empty-ledger {
  font-size: 12px;
  color: var(--skin-muted, #8aa0b2);
}
</style>
