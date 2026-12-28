<template>
  <div class="evolution-page"><PageHeader title="积分促销活动" back-to="/index" /><main class="evolution-content">
    <section class="evolution-hero"><span>消费积分加倍</span><h2>发现积分好礼</h2><p>会员、实付金额、时间和指定商品条件同时满足时享受活动倍率；多场活动按优先级选一场。奖励支付后冻结，确认收货后可用。</p></section>
    <p v-if="message" class="evolution-message" role="status">{{ message }}</p><button :disabled="busy" @click="load">刷新活动</button>
    <section v-for="item in promotions" :key="item.id" class="evolution-panel"><h2>{{ item.name }} · {{ item.multiplier }}倍积分</h2><p>{{ item.description }}</p><p>{{ levels[item.minimumLevel] }}及以上 · 实付满 ¥{{ item.minimumAmount }}{{ item.maximumAmount==null?'':'，不超过 ¥'+item.maximumAmount }} · 优先级 {{ item.priority }}</p><p class="evolution-hint">{{ item.startsAt?date(item.startsAt):'即日起' }} — {{ item.endsAt?date(item.endsAt):'长期有效' }}</p>
      <button v-if="item.foodIds.length" :disabled="busy" @click="showFoods(item)">查看活动商品</button><router-link v-else to="/index">去首页选购</router-link>
      <div v-if="selected===item.id" class="evolution-grid"><article v-for="food in foods" :key="food.id" class="evolution-product"><h3>{{ food.foodName }}</h3><p>¥{{ Number(food.foodPrice).toFixed(2) }}</p><button :disabled="busy" @click="buyNow(food)">立即购买</button> <router-link :to="{path:'/businessInfo',query:{businessId:food.businessId}}">进入店铺选购</router-link></article><p v-if="!foods.length">活动商品暂时售罄或已下架</p></div>
    </section><p v-if="!busy && !promotions.length" class="evolution-hint">暂无进行中的积分活动</p>
  </main></div>
</template>
<script setup>
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { listCartItems,addCartItem } from '../services/cartService';
import PageHeader from '../components/PageHeader.vue';
import { apiData,errorMessage } from '../services/evolutionService';
import '../assets/styles/evolution.css';
const promotions=ref([]),foods=ref([]),selected=ref(null),busy=ref(false),message=ref('');
const router=useRouter();
const levels={NORMAL:'普通用户',SILVER:'白银会员',GOLD:'黄金会员',DIAMOND:'钻石会员'};
const date=value=>new Date(value).toLocaleString('zh-CN');
async function load(){busy.value=true;try{promotions.value=await apiData('get','/api/v1/loyalty/promotions');message.value='';}catch(error){message.value=errorMessage(error);}finally{busy.value=false;}}
async function showFoods(item){busy.value=true;try{foods.value=await apiData('get',`/api/v1/loyalty/promotions/${item.id}/foods`);selected.value=item.id;}catch(error){message.value=errorMessage(error);}finally{busy.value=false;}}
async function buyNow(food){if(busy.value)return;busy.value=true;try{const cart=await listCartItems(food.businessId);if(!cart.some(item=>Number(item.foodId)===Number(food.id)))await addCartItem(food.id,1);await router.push({path:'/userAddress',query:{businessId:food.businessId,foodIds:String(food.id),serviceMode:'delivery'}});}catch(error){message.value=errorMessage(error);}finally{busy.value=false;}}
onMounted(load);
</script>
