<template>
  <div class="evolution-page operations-page"><PageHeader title="平台运营中心" back-to="/admin/home" />
    <main class="evolution-content">
      <nav class="evolution-actions"><router-link to="/admin/loyalty">会员、抽奖、促销与通知设置</router-link></nav>
      <section class="evolution-hero operations-intro"><span class="evolution-eyebrow">资产 · 营销 · 运行状态</span><h2>运营中心</h2><p>管理钱包和积分规则，查看接口流量、告警和积分事件。</p></section>
      <p v-if="message" role="status" class="evolution-message">{{ message }}</p>
      <nav class="evolution-tabs"><button v-for="item in tabs" :key="item.id" :class="{active:tab===item.id}" @click="tab=item.id">{{ item.label }}</button><button @click="load" :disabled="busy">刷新</button></nav>
      <template v-if="tab==='wallet' && policies">
        <section class="evolution-panel"><h2>钱包规则</h2><form class="evolution-form" @submit.prevent="save('/wallet-policy',policies.wallet)">
          <label>充值赠送门槛（元）<input v-model.number="policies.wallet.rechargeThreshold" type="number" min="0.01" max="1000000" step="0.01" required></label>
          <label>赠送比例（0—1）<input v-model.number="policies.wallet.rewardRate" type="number" min="0" max="1" step="0.01" required></label>
          <label>提现手续费率（0—0.5）<input v-model.number="policies.wallet.withdrawalFeeRate" type="number" min="0" max="0.5" step="0.01" required></label>
          <label>免息天数<input v-model.number="policies.wallet.graceDays" type="number" min="0" max="365" required></label>
          <label>逾期日利率<input v-model.number="policies.wallet.dailyInterestRate" type="number" min="0" max="0.01" step="0.0001" required></label>
          <button :disabled="busy">保存钱包规则</button>
        </form><p class="evolution-hint">提现按本金比例回收尚未使用的充值奖励，手续费另从提现本金内扣除。会员额度仅在会员有效期内可新增使用。</p></section>
      </template>
      <template v-if="tab==='points' && policies">
        <section class="evolution-panel"><h2>积分抵扣规则</h2><form class="evolution-form" @submit.prevent="save('/points-policy',policies.points)"><label>抵扣1元所需积分<input v-model.number="policies.points.pointsPerYuan" type="number" min="1" max="100000" required></label><label>订单抵扣比例上限<input v-model.number="policies.points.maxDiscountRate" type="number" min="0" max="1" step="0.01" required></label><button :disabled="busy">保存抵扣规则</button></form></section>
        <section class="evolution-panel"><h2>积分获取规则</h2><p class="evolution-hint">同一事件仅应用优先级最高的一条有效规则；数量 = 实付金额 × 每元积分 + 固定积分，向下取整。开始时间包含，结束时间不包含。</p>
          <form class="evolution-form" @submit.prevent="saveRule">
            <label>名称<input v-model="rule.name" required maxlength="100"></label><label>来源<select v-model="rule.source"><option value="ORDER">完成订单</option><option value="REVIEW">订单评价</option><option value="ACTIVITY">每日签到</option></select></label>
            <label>每元积分<input v-model.number="rule.pointsPerYuan" type="number" min="0" max="1000" step="0.0001" required></label><label>固定积分<input v-model.number="rule.fixedPoints" type="number" min="0" max="1000000" required></label><label>最低实付（元）<input v-model.number="rule.minimumAmount" type="number" min="0" max="1000000" step="0.01" required></label>
            <label>有效天数<input v-model.number="rule.validityDays" type="number" min="1" max="3650" required></label><label>优先级<input v-model.number="rule.priority" type="number" min="0" max="100000" required></label><label>开始时间<input v-model="rule.startsAt" type="datetime-local"></label><label>结束时间<input v-model="rule.endsAt" type="datetime-local"></label><label>启用<input v-model="rule.enabled" type="checkbox"></label>
            <button :disabled="busy">{{ rule.id ? '更新规则' : '新增规则' }}</button><button type="button" class="secondary" @click="rule=newRule()">清空</button>
          </form>
          <div class="evolution-scroll"><table class="evolution-table"><thead><tr><th>规则</th><th>来源</th><th>比例 / 固定</th><th>有效期</th><th>优先级</th><th>状态</th><th>操作</th></tr></thead><tbody><tr v-for="item in rules" :key="item.id"><td>{{ item.name }}</td><td>{{ item.source }}</td><td>{{ item.pointsPerYuan }} / {{ item.fixedPoints }}</td><td>{{ item.validityDays }}天</td><td>{{ item.priority }}</td><td>{{ item.enabled?'启用':'禁用' }}</td><td><button class="secondary" @click="rule={...item}">编辑</button> <button class="secondary" :disabled="busy" @click="remove('/points-rules/'+item.id)">删除</button></td></tr></tbody></table></div>
        </section>
      </template>
      <template v-if="tab==='mall'">
        <section class="evolution-panel"><h2>兑换商品</h2><form class="evolution-form" @submit.prevent="saveProduct"><label>商品名称<input v-model="product.name" required maxlength="100"></label><label>所需积分<input v-model.number="product.pointsCost" type="number" min="1" max="1000000" required></label><label>库存<input v-model.number="product.stock" type="number" min="0" max="1000000" required></label><label>上架<input v-model="product.enabled" type="checkbox"></label><button :disabled="busy">{{ product.id?'更新商品':'新增商品' }}</button><button type="button" class="secondary" @click="product=newProduct()">清空</button></form>
          <div class="evolution-scroll"><table class="evolution-table"><thead><tr><th>商品</th><th>积分</th><th>库存</th><th>状态</th><th>操作</th></tr></thead><tbody><tr v-for="item in products" :key="item.id"><td>{{ item.name }}</td><td>{{ item.pointsCost }}</td><td>{{ item.stock }}</td><td>{{ item.enabled?'上架':'下架' }}</td><td><button class="secondary" @click="product={...item}">编辑</button> <button class="secondary" :disabled="busy" @click="remove('/products/'+item.id)">下架</button></td></tr></tbody></table></div>
        </section>
      </template>
      <template v-if="tab==='monitor'">
        <section class="evolution-panel"><h2>接口监控</h2><p class="evolution-hint">最近60秒窗口，每3秒刷新。独立监控页位于后端主机的8888端口，路径 /apistat。</p><div class="evolution-scroll"><table class="evolution-table"><thead><tr><th>接口</th><th>TPS</th><th>峰值</th><th>延迟（ms）</th><th>错误率</th></tr></thead><tbody><tr v-for="item in dashboard?.endpoints || []" :key="item.endpoint"><td>{{ item.endpoint }}</td><td>{{ item.tps }}</td><td>{{ item.peakTps }}</td><td>{{ item.averageLatencyMs.toFixed(1) }}</td><td>{{ (item.errorRate*100).toFixed(1) }}%</td></tr></tbody></table></div></section>
        <section class="evolution-panel"><h2>告警规则</h2><p class="evolution-hint">接口填写“GET /api/orders/detail”等路由模板，* 表示所有接口。TPS 为上一完整秒计数，阈值超过后记录日志。</p><form @submit.prevent="save('/monitoring-rules',{rules:monitorRules})"><div v-for="(item,index) in monitorRules" :key="index" class="evolution-form" style="margin:16px 0"><label>接口<input v-model="item.endpoint" required maxlength="200"></label><label>指标<select v-model="item.metric"><option>TPS</option><option>ERROR_RATE</option><option>LATENCY_MS</option></select></label><label>阈值<input v-model.number="item.threshold" type="number" min="0" max="1000000" step="0.01" required></label><label>冷却（秒）<input v-model.number="item.cooldownSeconds" type="number" min="1" max="86400" required></label><label>启用<input v-model="item.enabled" type="checkbox"></label><button type="button" class="secondary" @click="monitorRules.splice(index,1)">移除</button></div><div class="evolution-actions"><button type="button" class="secondary" @click="monitorRules.push({endpoint:'*',metric:'TPS',threshold:100,cooldownSeconds:60,enabled:true})">添加</button><button :disabled="busy">保存告警规则</button></div></form></section>
        <section class="evolution-panel"><h2>最近告警</h2><p v-for="(item,index) in dashboard?.alerts || []" :key="index" class="evolution-inline-error">{{ date(item.time) }} · {{ item.endpoint }} · {{ item.metric }} {{ item.actual.toFixed(2) }} &gt; {{ item.threshold }}</p><p v-if="!dashboard?.alerts?.length" class="evolution-hint">暂无告警</p></section>
      </template>
      <section v-if="tab==='events'" class="evolution-panel"><h2>积分事件队列</h2><p class="evolution-hint">事件与业务事务一同提交；失败自动重试，达到10次后可手动重试。按事件编号幂等发放。</p><div class="evolution-scroll"><table class="evolution-table"><thead><tr><th>事件</th><th>状态</th><th>重试次数</th><th>错误</th><th>操作</th></tr></thead><tbody><tr v-for="item in events" :key="item.id"><td class="event-key">{{ item.eventKey }}</td><td><span class="evolution-status" :class="{ 'is-success': item.status==='DONE', 'is-pending': item.status==='PENDING' }">{{ item.status }}</span></td><td>{{ item.attempts }}</td><td>{{ item.lastError }}</td><td><button v-if="item.status==='FAILED'" :disabled="busy" @click="mutate('post','/events/'+item.id+'/retry')">重试</button></td></tr></tbody></table></div></section>
    </main><AdminFooter />
  </div>
</template>
<script setup>
import { onMounted,onUnmounted,ref } from 'vue';
import PageHeader from '../components/PageHeader.vue';
import AdminFooter from '../components/AdminFooter.vue';
import {apiData,errorMessage} from '../services/evolutionService';
import '../assets/styles/evolution.css';
const base='/api/v1/admin/evolution';
const tab=ref('wallet'),busy=ref(false),message=ref(''),policies=ref(null),rules=ref([]),products=ref([]),events=ref([]),dashboard=ref(null),monitorRules=ref([]);
const tabs=[{id:'wallet',label:'钱包规则'},{id:'points',label:'积分营销'},{id:'mall',label:'兑换商品'},{id:'monitor',label:'监控告警'},{id:'events',label:'事件队列'}];
const newRule=()=>({name:'',source:'ORDER',pointsPerYuan:1,fixedPoints:0,minimumAmount:0,validityDays:30,priority:10,startsAt:'',endsAt:'',enabled:true});
const newProduct=()=>({name:'',pointsCost:200,stock:100,enabled:true});
const rule=ref(newRule()),product=ref(newProduct());
const date=value=>new Date(value).toLocaleString('zh-CN');
let timer;
async function fetchState(){
  [policies.value,rules.value,products.value,events.value,dashboard.value]=await Promise.all(['/policies','/points-rules','/products','/events','/monitoring'].map(path=>apiData('get',base+path)));
  monitorRules.value=dashboard.value.rules.map(item=>({...item}));
}
async function load(){if(busy.value)return;busy.value=true;try{await fetchState();message.value='';}catch(error){message.value=errorMessage(error);}finally{busy.value=false;}}
async function mutate(method,path,data){if(busy.value)return;busy.value=true;try{await apiData(method,base+path,data);await fetchState();message.value='设置已保存。';}catch(error){message.value=errorMessage(error);}finally{busy.value=false;}}
const save=(path,data)=>mutate('put',path,data);
const remove=path=>mutate('delete',path);
async function saveRule(){const data={...rule.value,startsAt:rule.value.startsAt||null,endsAt:rule.value.endsAt||null};await mutate(data.id?'put':'post','/points-rules'+(data.id?'/'+data.id:''),data);}
async function saveProduct(){const data={...product.value};await mutate(data.id?'put':'post','/products'+(data.id?'/'+data.id:''),data);}
onMounted(()=>{load();timer=setInterval(async()=>{if(tab.value!=='monitor'||busy.value)return;try{dashboard.value=await apiData('get',base+'/monitoring');}catch(error){message.value=errorMessage(error);}},3000);});
onUnmounted(()=>clearInterval(timer));
</script>
