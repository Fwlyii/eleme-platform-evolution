<template>
  <main class="payment-page rewards-view">
    <header class="payment-masthead"><button type="button" aria-label="返回" @click="router.push('/orderList')">‹</button><h1>在线支付</h1></header>
    <div v-if="loading || quoteLoading" class="payment-unavailable" role="status">正在核对订单…</div>
    <div v-else-if="loadError" class="payment-unavailable" role="alert">
      <h2>暂时无法加载订单</h2><p>{{ loadError }}</p>
      <button @click="loadCheckout">重试</button><button @click="router.replace('/orderList')">我的订单</button>
    </div>
    <div v-else-if="!canPay" class="payment-unavailable">
      <h2>{{ Number(orderDetail.orderState) === ORDER_STATUS.CANCELLED ? '订单已取消' : '该订单无需再次支付' }}</h2>
      <p>订单状态已更新，可在详情中查看最新进度。</p>
      <button @click="router.replace({path:'/listDetail',query:{orderId}})">查看订单</button>
    </div>
    <div v-else class="payment-content" :aria-busy="paying">
      <section class="payment-hero"><div class="payment-summary"><h2>{{ orderDetail.businessName || '我的订单' }}</h2><div><small>待支付金额</small><strong>¥{{ payableAmount }}</strong></div></div>
      <div class="fulfilment-note"><i :class="orderDetail.serviceMode === 'PICKUP' ? 'fa fa-shopping-bag' : 'fa fa-map-marker'" aria-hidden="true"></i>
        <span v-if="orderDetail.serviceMode === 'PICKUP'"><strong>到店自取</strong><small>商家备餐完成后到店取餐，无需配送地址</small></span>
        <span v-else><strong>{{ orderDetail.address || '配送地址以订单信息为准' }}</strong><small>{{ orderDetail.contactName }} · {{ orderDetail.contactTel }}</small></span>
      </div>
      </section>
      <section class="section"><h3>订单详情</h3>
        <button type="button" class="payment-merchant" @click="router.push({path:'/listDetail',query:{orderId}})"><img :src="orderDetail.businessImg || require('../assets/business-default.png')" alt="商家图片" @error="handleImageError"><strong>{{ orderDetail.businessName || '我的订单' }}</strong><span aria-hidden="true">›</span></button>
        <div v-for="(item,index) in orderDetail.foodList || []" :key="item.id || index" class="detail-item">
          <span class="item-name">{{ item.foodName }} <small>×{{ item.quantity }}</small></span><span class="item-price">¥{{ (Number(item.foodPrice || 0)*Number(item.quantity || 0)).toFixed(2) }}</span>
        </div>
        <div v-if="orderDetail.serviceMode !== 'PICKUP'" class="detail-item"><span>配送费</span><span>¥{{ Number(orderDetail.deliveryPrice || 0).toFixed(2) }}</span></div>
        <div v-if="merchantDiscount > 0" class="detail-item coupon-discount"><span>商家及会员优惠</span><span>−¥{{ merchantDiscount.toFixed(2) }}</span></div>
        <div v-if="couponDiscount > 0" class="detail-item coupon-discount"><span>{{ selectedCoupon.name || '红包抵扣' }}</span><span>−¥{{ couponDiscount.toFixed(2) }}</span></div>
        <div v-if="appliedPoints > 0" class="detail-item coupon-discount"><span>积分抵扣</span><span>−¥{{ (appliedPoints/pointsPolicy.pointsPerYuan).toFixed(2) }}</span></div>
        <div class="detail-item payment-subtotal"><strong>应付金额</strong><strong>¥{{ payableAmount }}</strong></div>
      </section>
      <section class="section" aria-label="红包优惠"><div class="coupon-panel-header"><h3>红包 / 优惠券</h3></div>
        <div v-if="couponLoading" class="coupon-empty">正在查找可用红包…</div>
        <template v-else-if="usableCoupons.length">
          <button class="coupon-option" :class="{active:selectedCouponId === null}" :disabled="paying" :aria-pressed="selectedCouponId === null" @click="selectCoupon(null)"><i class="coupon-radio" aria-hidden="true"></i><span><b>不使用红包</b><small>保留本次红包</small></span></button>
          <button v-for="coupon in usableCoupons" :key="coupon.id" class="coupon-option" :class="{active:selectedCouponId === coupon.id}" :disabled="paying" :aria-pressed="selectedCouponId === coupon.id" @click="selectCoupon(coupon.id)"><i class="coupon-radio" aria-hidden="true"></i><span><b>{{ coupon.name || '红包' }} - 减 <em>¥{{ Number(coupon.discountAmount || 0).toFixed(2) }}</em></b><small>满 ¥{{ Number(coupon.minOrderAmount || 0).toFixed(2) }} 可用 · {{ formatCouponExpiry(coupon.expiresAt) }}到期</small></span></button>
        </template><p v-else class="coupon-empty">本单暂无可用红包</p>
      </section>
      <section class="section payment-methods">
        <div class="method-heading">
          <h3>选择支付方式</h3>
          <small>模拟支付 · 仅供体验</small>
        </div>
        <div class="payment-options">
          <label
            v-for="method in [{id:'alipay',label:'支付宝'},{id:'wechat',label:'微信支付'},{id:'wallet',label:'钱包余额'}]"
            :key="method.id"
            class="payment-option"
            :class="{active:selectedPayment === method.id}"
          >
            <span v-if="method.id !== 'wallet'" class="payment-provider">
              <span class="brand-mark">
                <img :src="method.id === 'alipay' ? require('../assets/alipay.png') : require('../assets/wechat.png')" alt="">
              </span>
              <span>{{ method.label }}</span>
            </span>
            <span v-else class="wallet-brand"><i class="fa fa-credit-card" aria-hidden="true"></i>钱包余额</span>
            <input type="radio" name="payment-method" :aria-label="method.label" :value="method.id"
                   v-model="selectedPayment" :disabled="paying || (method.id === 'wallet' && !assetInfo)">
          </label>
        </div>
        <div v-if="assetInfo" class="payment-assets">
          <span>余额 <b>¥{{ Number(assetInfo.balance || 0).toFixed(2) }}</b></span>
          <span>可用透支 <b>¥{{ Number(availableCredit).toFixed(2) }}</b></span>
          <span>可用积分 <b>{{ assetInfo.points || 0 }}</b></span>
        </div>
        <div v-if="maxPoints > 0" class="deduction">
          <label>积分抵扣
            <input v-model.number="pointsToUse" aria-label="抵扣积分" type="number" min="0"
                   :step="pointsPolicy.pointsPerYuan" :max="maxPoints" :disabled="paying"
                   @change="normalizePoints" @blur="normalizePoints">
          </label>
          <div class="deduction-options">
            <button type="button" :disabled="paying" :aria-pressed="appliedPoints === maxPoints"
                    @click="pointsToUse=maxPoints">使用最多积分</button>
            <button type="button" :disabled="paying" :aria-pressed="appliedPoints === 0"
                    @click="pointsToUse=0">纯现金支付</button>
          </div>
          <small>本单最多可抵 {{ maxPoints }} 积分，抵扣比例上限为 {{ Number(pointsPolicy.maxDiscountRate)*100 }}%</small>
        </div>
        <div class="payment-quote" aria-live="polite" aria-atomic="true">
          <span>{{ appliedPoints }} 积分抵扣 <b>¥{{ (appliedPoints / pointsPolicy.pointsPerYuan).toFixed(2) }}</b></span>
          <span>应付金额 <strong>¥{{ payableAmount }}</strong></span>
        </div>
      </section>
      <div class="payment-action"><div class="pay-total"><div>待支付 <strong>¥{{ payableAmount }}</strong></div><small>已优惠 ¥{{ (merchantDiscount + couponDiscount + appliedPoints / pointsPolicy.pointsPerYuan).toFixed(2) }}</small></div><button class="pay-button" :disabled="paying || couponLoading || quoteLoading" @click="handlePayment">{{ paying ? '正在支付…' : quoteLoading ? '核算优惠中…' : '确认支付' }}</button></div>
    </div>
  </main>
</template>

<script>
import { ref, onMounted, onBeforeUnmount, computed } from 'vue';
import '../assets/styles/payment.css';
import '../assets/styles/rewards.css';
import { useRoute, useRouter } from 'vue-router';
import request from '../utils/request';
import { pointLimit, normalizePointAmount } from '../utils/pointsCheckout';
import { toast } from '../utils/toast';
import { ORDER_STATUS } from '../utils/orderPresentation';
import { positiveId } from '../utils/checkout';

export default {
	name: 'Payment',
	setup() {
		let active = true;
		onBeforeUnmount(() => { active = false; });
		const orderDetail = ref({});
		const isShowDetailet = ref(true);
		const route = useRoute();
		const router = useRouter();
		const orderId = ref();
		const loading = ref(true);
		const loadError = ref('');
		const selectedPayment = ref('alipay');
		const paying = ref(false);
		const quoteLoading = ref(true);
		const assetInfo = ref(null);
		const pointsPolicy = ref(null);
		const availableCredit = ref(0);
		const pointsToUse = ref(0);
		const availableCoupons = ref([]);
		const selectedCouponId = ref(null);
		const couponLoading = ref(false);
		const canPay = computed(() => Number(orderDetail.value?.orderState) === ORDER_STATUS.WAITING_PAYMENT);
		const foodSubtotal = computed(() => (orderDetail.value?.foodList || []).reduce((sum, item) => sum
			+ Number(item.foodPrice || 0) * Number(item.quantity || 0), 0));
		const merchantDiscount = computed(() => Math.max(0, foodSubtotal.value
			+ Number(orderDetail.value?.deliveryPrice || 0) - Number(orderDetail.value?.orderTotal || 0)));
		const couponBaseAmount = computed(() => Math.max(0, Number(orderDetail.value?.orderTotal || 0) - Number(orderDetail.value?.deliveryPrice || 0)));
		const usableCoupons = computed(() => availableCoupons.value
			.filter(coupon => Number(coupon.minOrderAmount || 0) <= couponBaseAmount.value)
			.sort((a, b) => Number(b.discountAmount || 0) - Number(a.discountAmount || 0)));
		const selectedCoupon = computed(() => usableCoupons.value.find(coupon => coupon.id === selectedCouponId.value) || {});
		const couponDiscount = computed(() => {
			const discount = Number(selectedCoupon.value.discountAmount || 0);
			return Math.min(Math.max(0, discount), couponBaseAmount.value);
		});
		const maxPoints = computed(() => {
			if (!pointsPolicy.value) return 0;
			const total = Math.max(0, Number(orderDetail.value?.orderTotal || 0) - couponDiscount.value);
			const orderCap = pointLimit(total, Number(assetInfo.value?.points || 0), pointsPolicy.value.pointsPerYuan, pointsPolicy.value.maxDiscountRate);
			const available = Math.max(0, Number(assetInfo.value?.points || 0));
			return Math.min(orderCap, available);
		});
		const appliedPoints = computed(() => pointsPolicy.value
			? normalizePointAmount(pointsToUse.value, maxPoints.value, pointsPolicy.value.pointsPerYuan) : 0);
		const cents = value => Math.round(Number(value || 0) * 100);
		const payableAmount = computed(() => {
			const discount = pointsPolicy.value ? appliedPoints.value / pointsPolicy.value.pointsPerYuan : 0;
			const due = cents(orderDetail.value?.orderTotal) - cents(couponDiscount.value) - cents(discount);
			return (Math.max(0, due) / 100).toFixed(2);
		});

		// 获取订单详情
		const fetchOrderDetails = async () => {
			loading.value = true; loadError.value = '';
			try {
				if (!positiveId(orderId.value)) throw new Error('缺少有效订单编号，请从订单列表重新进入');
				const response = await request.get("/api/orders/detail", {
					params: { orderId: orderId.value }
				});
				
				if (response.success && response.data) {
					orderDetail.value = response.data;
					if (canPay.value) await fetchCoupons();
				} else {
					throw new Error(response?.message || '获取订单信息失败，请重试');
				}
			} catch (error) {
				console.error('请求错误:', error);
				loadError.value = error?.response?.data?.message || error.message || '订单信息加载失败';
			} finally {
				loading.value = false;
			}
		};
		const fetchCoupons = async () => {
			couponLoading.value = true;
			try {
				const response = await request.get('/api/v1/assets/coupons');
				availableCoupons.value = response?.success && Array.isArray(response.data) ? response.data : [];
				// 默认勾选优惠力度最大的可用红包，用户仍可手动取消或改选。
				selectedCouponId.value = usableCoupons.value[0]?.id ?? null;
			} catch (error) {
				availableCoupons.value = [];
				selectedCouponId.value = null;
			} finally {
				couponLoading.value = false;
			}
		};
		const selectCoupon = (couponId) => {
			if (paying.value) return;
			selectedCouponId.value = couponId;
			normalizePoints();
		};
		const formatCouponExpiry = (value) => value ? new Date(value).toLocaleDateString('zh-CN') : '近期';

		// 支付处理
		const handlePayment = async () => {
			if (!canPay.value) {
				toast.warning('订单状态已变化，无需再次支付');
				return;
			}
			if (paying.value || couponLoading.value || quoteLoading.value || loadError.value || !pointsPolicy.value) return;
			normalizePoints();
			const funds = cents(assetInfo.value?.balance) + cents(availableCredit.value);
			if (selectedPayment.value === 'wallet' && (!assetInfo.value || funds < cents(payableAmount.value))) {
				toast.warning('钱包余额不足，请选择其他方式');
				return;
			}
			paying.value = true;
			try {
				const response = await request.put('/api/orders/status', null, { params: {
					orderState: ORDER_STATUS.WAITING_MERCHANT_ACCEPT,
					orderId: orderId.value,
					paymentMethod: selectedPayment.value === 'wallet' ? 'wallet' : 'simulated',
					pointsToUse: Number(pointsToUse.value || 0),
					expectedPayable: payableAmount.value,
					couponId: selectedCouponId.value || undefined
				} });
				if (response.success && active) {
					// 支付成功，跳转到成功页面
					router.replace({
						path: '/successfulPayment',
						query: { orderId: orderId.value }
					});
				} else if (active) {
					toast.error(response?.message || '支付失败，请重试');
				}
			} catch (error) {
				if (error?.response?.data?.code === 'QUOTE_CHANGED' && active) {
					await loadCheckout();
					if (active && !loadError.value) toast.warning('金额已更新，本次未扣款。请核对后重新确认支付。');
					return;
				}
				toast.error(error?.response?.data?.message || error.message || '支付失败，请重试');
			} finally {
				paying.value = false;
			}
		};

		const detailetShow = () => {
			isShowDetailet.value = !isShowDetailet.value;
		};

		const selectPayment = (type) => {
			selectedPayment.value = type;
		};
		const normalizePoints = () => {
			pointsToUse.value = appliedPoints.value;
		};
		const handleImageError = (event) => {
			// 远程图片失效时回退到随前端一起部署的本地占位图，避免只显示 alt 文本。
			if (event.target.dataset.fallbackApplied) return;
			event.target.dataset.fallbackApplied = 'true';
			event.target.src = require('../assets/business-default.png');
		};

		const getAccountData = async path => {
			const response = await request.get(path);
			if (!response?.success || !response.data) throw new Error(response?.message || '账户信息加载失败，请重试');
			return response.data;
		};

		const loadCheckout = async () => {
			const hadQuote = !!pointsPolicy.value;
			const previousCoupon = selectedCouponId.value;
			quoteLoading.value = true;
			try {
				await fetchOrderDetails();
				if (!active || loadError.value || !canPay.value) return;
				const [points, wallet, assets] = await Promise.all([
					getAccountData('/api/v1/points/me'),
					getAccountData('/api/v1/wallet/me'),
					getAccountData('/api/v1/assets/me')
				]);
				if (!points.policy?.pointsPerYuan || points.policy.maxDiscountRate == null) {
					throw new Error('暂时无法获取积分抵扣规则，请重试');
				}
				pointsPolicy.value = points.policy;
				availableCredit.value = wallet.availableCredit;
				assetInfo.value = assets;
				if (hadQuote) {
					// 重新核价时保留用户的选择，抵扣积分只能按新上限调低。
					selectedCouponId.value = usableCoupons.value.some(c => c.id === previousCoupon)
						? previousCoupon : null;
					normalizePoints();
				} else {
					pointsToUse.value = maxPoints.value;
				}
			} catch (error) {
				loadError.value = error?.response?.data?.message || error.message || '结算信息加载失败，请重试';
			} finally {
				quoteLoading.value = false;
			}
		};

		onMounted(() => {
			orderId.value = route.query.orderId;
			return loadCheckout();
		});

		return {
			orderId,
			orderDetail,
			isShowDetailet,
			detailetShow,
			handlePayment,
			loading,
			loadError, fetchOrderDetails, loadCheckout,
			selectedPayment,
			selectPayment,
			paying,
			quoteLoading,
			canPay,
			router,
			assetInfo, pointsPolicy, availableCredit,
			pointsToUse,
			appliedPoints,
			maxPoints,
			payableAmount,
			normalizePoints,
			availableCoupons,
			usableCoupons,
			selectedCouponId,
			selectedCoupon,
			couponDiscount,
			merchantDiscount,
			couponLoading,
			selectCoupon,
			formatCouponExpiry,
			handleImageError,
			ORDER_STATUS,
		};
	}
}
</script>
<style scoped>
.payment-page .payment-methods {
  color: var(--finance-ink);
  padding: clamp(14px, 3vw, 24px);
  border-radius: 14px;
  border-color: var(--finance-line);
  line-height: 1.5;
}
.method-heading, .payment-assets, .deduction, .payment-quote {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.method-heading { margin-bottom: 16px; }
.method-heading h3 { margin: 0; }
.method-heading small, .deduction small { color: var(--finance-muted); font-size: 13px; }
.payment-methods .payment-option {
  border: 1px solid var(--finance-line);
  min-height: 54px;
  padding: 10px 12px;
}
.payment-methods .payment-option.active {
  background: var(--finance-soft);
  border-color: var(--finance-accent);
  box-shadow: inset 0 0 0 1px var(--finance-accent);
}
.payment-methods .payment-option input { accent-color: var(--finance-accent); }
.payment-methods .wallet-brand, .payment-methods .payment-provider { gap: 8px; font-size: 15px; }
.payment-methods .wallet-brand i { background: var(--finance-accent); color: var(--finance-on-accent); font-size: 17px; }
.payment-methods .wallet-brand i, .payment-methods .brand-mark { flex: 0 0 27px; width: 27px; height: 27px; }
.payment-assets { margin-block: 13px; font-size: 14px; color: var(--finance-muted); }
.payment-assets b { font-weight: 600; color: var(--finance-ink); }
.deduction { padding: 15px 0; border-top: 1px solid var(--finance-line); }
.deduction label { display: flex; align-items: center; gap: 12px; font-size: 15px; }
.deduction input, .deduction-options button {
  padding: 8px 12px;
  min-height: 40px;
  background: var(--finance-paper);
  color: var(--finance-ink);
  border: 1px solid var(--finance-line);
  border-radius: 7px;
}
.deduction input { width: 108px; font-size: 17px; font-weight: 600; }
.deduction small { width: 100%; }
.deduction-options { display: flex; gap: 8px; }
.deduction-options button { font-size: 14px; cursor: pointer; }
.deduction-options button[aria-pressed="true"] {
  background: var(--finance-accent);
  color: var(--finance-on-accent);
  border-color: transparent;
}
.payment-quote { background: var(--finance-soft); border-radius: 9px; padding: 12px 16px; font-size: 15px; }
.payment-quote span { display: flex; align-items: baseline; gap: 8px; }
.payment-quote strong { font-size: 26px; font-weight: 700; line-height: 1.3; }
.payment-quote b { font-size: 18px; }
@media (max-width: 540px) {
  .payment-methods .payment-option { flex-direction: column; gap: 6px; padding: 8px 4px; }
  .payment-methods .payment-option input { position: absolute; opacity: 0; }
  .payment-methods .payment-option:has(:focus-visible) { outline: 2px solid var(--finance-accent); outline-offset: 2px; }
  .payment-methods .payment-provider, .payment-methods .wallet-brand { flex-direction: column; font-size: 13px; gap: 5px; }
  .method-heading small, .deduction small { font-size: 12px; }
  .method-heading h3 { font-size: 17px; }
  .payment-assets { font-size: 13px; gap: 6px; }
  .payment-assets b { display: block; }
  .deduction label, .deduction-options { width: 100%; }
  .deduction input, .deduction-options button { flex: 1; }
  .payment-quote { font-size: 14px; padding: 10px; gap: 6px; }
  .payment-quote span { flex-direction: column; gap: 4px; }
  .payment-quote strong { font-size: 21px; }
}
</style>
