<template><aside v-if="promotions.length" class="promotions-strip" aria-label="积分促销"><router-link v-for="item in promotions" :key="item.id" to="/promotions"><strong>{{ item.name }}</strong><span>{{ item.multiplier }}倍消费积分 · 查看活动条件 ›</span></router-link></aside></template>
<script setup>
import { onMounted,ref } from 'vue';
import { apiData } from '../services/evolutionService';
import { getToken } from '../utils/auth';
const promotions=ref([]);
onMounted(async()=>{if(!getToken())return;try{promotions.value=await apiData('get','/api/v1/loyalty/promotions');}catch{promotions.value=[];}});
</script>
<style scoped>
.promotions-strip{display:flex;overflow:auto;gap:12px;padding:12px 16px}.promotions-strip a{flex:0 0 260px;padding:16px;border-radius:14px;background:linear-gradient(125deg,var(--skin-brand-soft,#e6f7ff),var(--skin-surface,#f0eaff));color:var(--skin-ink,#254b73);text-decoration:none}.promotions-strip strong,.promotions-strip span{display:block}.promotions-strip span{margin-top:8px;font-size:13px}
</style>
