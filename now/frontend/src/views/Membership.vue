<template>
  <div class="evolution-page membership-page rewards-view">
    <PageHeader title="会员与抽奖" back-to="/assets" />
    <main class="evolution-content">
      <p v-if="message" class="evolution-message" role="status">{{ message }}</p>
      <nav class="evolution-actions">
        <router-link to="/wallet">充值与还款</router-link>
        <router-link to="/points">我的积分</router-link>
        <router-link to="/promotions">积分活动</router-link>
        <button :disabled="busy" @click="load">刷新</button>
      </nav>
      <template v-if="status">
        <section class="membership-pass" :data-level="status.level">
          <div class="pass-title">
            <div>
              <h2>{{ status.tier.name }}</h2>
              <p>{{ status.expiresAt ? '有效期至 ' + date(status.expiresAt) : '开通会员后享受积分和透支权益' }}</p>
            </div>
            <svg aria-hidden="true" viewBox="0 0 92 72" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M4 23 22 5H70L88 23 46 66Z" fill="currentColor" fill-opacity=".08"/>
              <path d="M4 23H88M22 5 28 23 46 66 64 23 70 5M28 23 46 5 64 23"/>
              <path d="M4 23 22 5 28 23ZM28 23H64L46 66Z" fill="currentColor" fill-opacity=".25" stroke="none"/>
            </svg>
          </div>
          <div class="pass-benefits">
            <span>本月剩余抽奖 <b>{{ status.remainingDraws }}</b> 次</span>
            <span>每消费 1 元积 <b>{{ status.tier.pointsPerYuan }}</b> 分</span>
          </div>
        </section>
        <section class="evolution-panel">
          <h2>选择会员</h2>
          <p class="evolution-hint">
            每次购买有效期延长30天，不自动续费；使用钱包支付。升级按所选等级收取费用，保留剩余有效期。每个等级的开通奖励只发一次。有效会员同时享有原有商品95折权益。
          </p>
          <div class="evolution-grid membership-tiers">
            <article
              v-for="tier in status.policy.tiers"
              :key="tier.level"
              class="evolution-product"
              :class="{ 'is-current': tier.level === status.level }"
            >
              <div class="evolution-section-heading">
                <h3>{{ tier.name }}</h3>
                <span v-if="tier.level === status.level" class="evolution-badge">当前等级</span>
              </div>
              <strong class="membership-price">
                ¥{{ Number(tier.price).toFixed(2) }}
                <small>/ 30天</small>
              </strong>
              <ul class="membership-feature-list">
                <li>消费 {{ tier.pointsPerYuan }} 积分 / 元</li>
                <li>透支额度 ¥{{ tier.creditLimit }}</li>
                <li>首次开通 {{ tier.signupPoints }} 分</li>
                <li>每月抽奖 {{ tier.monthlyDraws }} 次</li>
                <li>点赞、收藏及还款奖励 {{ tier.behaviorPoints }} 分</li>
                <li>生日礼遇 {{ tier.birthdayPoints }} 分</li>
              </ul>
              <button
                v-if="tier.level !== 'NORMAL'"
                :disabled="busy || rank(tier.level) < rank(status.level)"
                @click="purchase(tier)"
              >
                {{ tier.level === status.level ? '续费30天' : '开通' + tier.name }}
              </button>
            </article>
          </div>
        </section>
        <section class="evolution-panel membership-lottery">
          <div class="evolution-section-heading">
            <h2>月度会员抽奖</h2>
            <span>本月剩余 <b>{{ status.remainingDraws }}</b> 次</span>
          </div>
          <div class="draw-feedback">
            <div v-if="prize" role="status">
              <span>{{ prize.prizeName }}</span>
              <strong>获得 {{ prize.pointsAwarded }} 积分</strong>
            </div>
            <span v-else>{{ status.tier.name }} · {{ status.remainingDraws > 0 ? '可参与抽奖' : '本月次数已用完' }}</span>
            <button :disabled="busy || status.remainingDraws < 1" @click="draw">
              {{ busy ? '处理中…' : '抽一次' }}
            </button>
          </div>
          <p class="evolution-hint">
            中奖积分有效期 {{ status.policy.lotteryValidityDays }} 天。翻倍以抽奖时的可用积分为基数，单次最多奖励 100 万分。
          </p>
          <div class="evolution-scroll" tabindex="0" aria-label="会员奖池">
            <table class="evolution-table">
              <caption>当前等级奖池</caption>
              <thead>
                <tr>
                  <th>奖项</th>
                  <th>固定奖励</th>
                  <th>积分倍数</th>
                  <th>概率</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(item, index) in pool" :key="index">
                  <td>{{ item.name }}</td>
                  <td>{{ item.points }}</td>
                  <td>{{ item.multiplier }}</td>
                  <td>{{ item.probabilityBps / 100 }}%</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
        <section class="evolution-panel membership-birthday">
          <div class="evolution-section-heading">
            <h2>生日礼遇</h2>
            <span v-if="status.birthday" class="birthday-state">
              <i class="fa fa-check-circle" aria-hidden="true"></i> 已绑定
            </span>
          </div>
          <form class="evolution-form" @submit.prevent="saveBirthday">
            <label>
              出生日期
              <input
                v-model="birthday"
                type="date"
                :max="today"
                :disabled="!!status.birthday || busy"
                required
              />
            </label>
            <button v-if="!status.birthday" :disabled="busy">保存生日</button>
            <button type="button" :disabled="busy" @click="birthdayReward">领取今日生日奖励</button>
          </form>
          <p class="evolution-hint">
            绑定后不可修改。每年生日可领取一次，2 月 29 日出生的会员可在平年 2 月 28 日领取。奖励有效期
            {{ status.policy.rewardValidityDays }} 天。
          </p>
        </section>
        <section class="evolution-panel">
          <h2>抽奖记录</h2>
          <p v-if="!records.length" class="evolution-hint">暂无抽奖记录</p>
          <div class="evolution-scroll">
            <table class="evolution-table">
              <thead>
                <tr>
                  <th>奖项</th>
                  <th>奖励积分</th>
                  <th>时间</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in records" :key="item.id">
                  <td>{{ item.prizeName }}</td>
                  <td>{{ item.pointsAwarded }}</td>
                  <td>{{ date(item.createdAt) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </template>
    </main>
  </div>
</template>
<script setup>
import { computed, onMounted, ref } from 'vue';
import PageHeader from '../components/PageHeader.vue';
import { apiData, errorMessage, requestKey } from '../services/evolutionService';
import '../assets/styles/evolution.css';
import '../assets/styles/rewards.css';
const status = ref(null),
  records = ref([]),
  birthday = ref(''),
  busy = ref(false),
  message = ref(''),
  prize = ref(null);
const pending = new Map();
const today = new Date().toLocaleDateString('en-CA');
const rank = (level) => ['NORMAL', 'SILVER', 'GOLD', 'DIAMOND'].indexOf(level);
const date = (value) => new Date(value).toLocaleString('zh-CN');
const pool = computed(
  () => status.value?.policy.prizes.filter((item) => item.level === status.value.level) || []
);
async function fetchState() {
  [status.value, records.value] = await Promise.all([
    apiData('get', '/api/v1/loyalty/membership'),
    apiData('get', '/api/v1/loyalty/lottery/records')
  ]);
  birthday.value = status.value.birthday || '';
}
async function load() {
  if (busy.value) return;
  busy.value = true;
  try {
    await fetchState();
  } catch (error) {
    message.value = errorMessage(error);
  } finally {
    busy.value = false;
  }
}
async function action(key, path, data, method = 'post') {
  if (busy.value) return;
  busy.value = true;
  let committed = false;
  if (!pending.has(key)) pending.set(key, requestKey());
  try {
    const result = await apiData(method, '/api/v1/loyalty' + path, { ...data, requestKey: pending.get(key) });
    committed = true;
    pending.delete(key);
    if (key === 'draw') prize.value = result;
    await fetchState();
    message.value = '操作成功，权益已更新。';
  } catch (error) {
    if (!committed && error?.response?.data?.code === 'QUOTE_CHANGED') {
      pending.delete(key);
      try {
        await fetchState();
        message.value = '会员价格已更新，本次未扣款。请核对后重新确认。';
      } catch {
        message.value = '会员价格已变化，本次未扣款。请刷新后重试。';
      }
      return;
    }
    message.value = committed ? '操作已成功，刷新失败，请刷新页面查看。' : errorMessage(error);
  } finally {
    busy.value = false;
  }
}
const purchase = (tier) =>
  action('purchase:' + tier.level, '/membership', { level: tier.level, expectedPrice: tier.price });
const draw = () => action('draw', '/lottery/draw', {});
const saveBirthday = () => action('birthday', '/birthday', { birthday: birthday.value }, 'put');
const birthdayReward = () => action('birthday-reward', '/birthday-reward', {});
onMounted(load);
</script>
<style scoped>
.membership-pass {
  --pass-start: var(--finance-soft);
  --pass-end: var(--finance-line);
  --pass-gem: var(--finance-accent);
  color: var(--finance-ink);
  background: var(--finance-paper);
  border: 1px solid var(--finance-line);
  border-radius: 16px;
  overflow: hidden;
}
.membership-pass[data-level="SILVER"] { --pass-end: color-mix(in srgb, var(--finance-mid) 75%, var(--finance-paper)); }
.membership-pass[data-level="GOLD"] {
  --pass-start: color-mix(in srgb, var(--finance-mid) 45%, var(--finance-paper));
  --pass-end: color-mix(in srgb, var(--finance-accent) 45%, var(--finance-mid));
  --pass-gem: var(--finance-strong);
}
.membership-pass[data-level="DIAMOND"] {
  --pass-start: var(--finance-strong);
  --pass-end: var(--finance-accent);
  --pass-gem: var(--finance-soft);
}
.membership-pass > div { max-width: none; }
.pass-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  color: var(--finance-ink);
  padding: 25px 28px;
  background: linear-gradient(110deg, var(--pass-start) 12%, var(--pass-end));
}
.membership-pass[data-level="DIAMOND"] .pass-title { color: var(--finance-on-accent); }
.pass-title h2 { margin: 0 0 9px; font-size: 32px; line-height: 1.2; }
.pass-title p { margin: 0; font-size: 15px; }
.pass-title svg { width: clamp(50px, 15vw, 96px); flex: none; color: var(--pass-gem); }
.pass-benefits {
  display: grid;
  grid-template-columns: 1fr 1fr;
  padding: 16px 0;
  text-align: center;
  font-size: 15px;
}
.pass-benefits span + span { border-left: 1px solid var(--finance-line); }
.pass-benefits b, .membership-lottery .evolution-section-heading b {
  font-size: 22px;
  color: var(--finance-accent);
  margin-inline: 4px;
  line-height: 1.4;
}
.draw-feedback, .draw-feedback > div {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 18px;
}
.draw-feedback {
  justify-content: space-between;
  background: var(--finance-soft);
  border-left: 4px solid var(--finance-accent);
  padding: 16px 18px;
  border-radius: 8px;
  font-size: 16px;
  gap: 12px;
}
.draw-feedback strong { font-size: 22px; color: var(--finance-accent); }
.membership-lottery .evolution-scroll { margin-top: 14px; }
.membership-lottery .evolution-table :is(td,th):last-child { width: 20%; }
.membership-lottery .evolution-table :is(td,th) { padding-block: 8px; }
.membership-birthday .evolution-form {
  align-items: center;
  background: var(--finance-soft);
  padding: 16px 18px;
  border-radius: 9px;
}
.membership-birthday .evolution-form label {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 14px;
  font-size: 15px;
  color: var(--finance-ink);
}
.membership-birthday input:disabled {
  color: var(--finance-ink);
  background: transparent;
  border: none;
  font-size: 20px;
  font-weight: 600;
  padding: 0;
}
.birthday-state { color: var(--finance-accent); font-weight: 600; }
@media (max-width: 520px) {
  .pass-title { padding: 19px; }
  .pass-title h2 { font-size: 24px; }
  .pass-title p, .pass-benefits { font-size: 13px; }
  .pass-benefits b { display: inline; margin: 0; font-size: 18px; }
  .membership-birthday .evolution-form { gap: 10px; padding: 12px; }
  .membership-birthday .evolution-form button, .draw-feedback button { width: 100%; }
}
</style>
