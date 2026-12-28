<template>
  <div class="evolution-page operations-page"><PageHeader title="会员与营销设置" back-to="/admin/evolution" /><main class="evolution-content">
    <section class="evolution-hero"><span>运营配置</span><h2>会员 · 活动 · 通知</h2><p>会员积分比例与基础积分规则相乘，多个促销按优先级择一。每个等级的奖池概率合计必须为100%。</p></section>
    <p v-if="message" role="status" class="evolution-message">{{ message }}</p>
    <nav class="evolution-tabs"><button v-for="item in tabs" :key="item.id" :class="{active:tab===item.id}" @click="tab=item.id">{{ item.label }}</button><button :disabled="busy" @click="load">刷新</button></nav>
    <template v-if="settings">
      <form v-if="tab==='membership'" @submit.prevent="savePolicy" class="settings-stack">
        <section class="evolution-panel" v-for="tier in settings.loyalty.tiers" :key="tier.level"><h2>{{ tier.level }} · {{ tier.name }}</h2><div class="evolution-form"><label>名称<input v-model="tier.name" required maxlength="30"></label><label>30天价格<input v-model.number="tier.price" type="number" min="0" max="100000" step="0.01" required></label><label>透支额度<input v-model.number="tier.creditLimit" type="number" min="0" max="1000000" step="0.01" required></label><label>每元积分<input v-model.number="tier.pointsPerYuan" type="number" min="0" max="1000" step="0.01" required></label><label>开通奖励<input v-model.number="tier.signupPoints" type="number" min="0" max="1000000" required></label><label>月抽奖次数<input v-model.number="tier.monthlyDraws" type="number" min="0" max="100" required></label><label>行为奖励<input v-model.number="tier.behaviorPoints" type="number" min="0" max="1000000" required></label><label>生日奖励<input v-model.number="tier.birthdayPoints" type="number" min="0" max="1000000" required></label></div></section>
        <section class="evolution-panel"><h2>有效期</h2><div class="evolution-form"><label>会员行为及开通奖励天数<input v-model.number="settings.loyalty.rewardValidityDays" type="number" min="1" max="3650" required></label><label>抽奖奖励天数<input v-model.number="settings.loyalty.lotteryValidityDays" type="number" min="1" max="3650" required></label></div><button :disabled="busy">保存会员及奖池设置</button></section>
      </form>
      <section v-if="tab==='lottery'" class="evolution-panel"><h2>会员奖池</h2><p class="evolution-hint">概率单位为万分之一，100=1%。倍数为1表示仅发固定积分；大于1时额外奖励可用积分×(倍数−1)。</p><form @submit.prevent="savePolicy"><div class="evolution-scroll"><table class="evolution-table"><thead><tr><th>等级</th><th>奖项名</th><th>固定积分</th><th>倍数</th><th>概率（万分比）</th><th>操作</th></tr></thead><tbody><tr v-for="(item,index) in settings.loyalty.prizes" :key="index"><td><select v-model="item.level"><option v-for="level in memberLevels" :key="level">{{ level }}</option></select></td><td><input v-model="item.name" maxlength="100" required></td><td><input v-model.number="item.points" type="number" min="0" max="1000000" required></td><td><input v-model.number="item.multiplier" type="number" min="1" max="10" step="0.01" required></td><td><input v-model.number="item.probabilityBps" type="number" min="1" max="10000" required></td><td><button type="button" :disabled="busy" @click="settings.loyalty.prizes.splice(index,1)">删除</button></td></tr></tbody></table></div><p v-for="level in memberLevels" :key="level">{{ level }} 当前合计 {{ probability(level)/100 }}%</p><div class="evolution-actions"><button type="button" :disabled="busy" @click="addPrize">新增奖项</button><button :disabled="busy">保存会员及奖池设置</button></div></form></section>
      <template v-if="tab==='notifications'">
        <section class="evolution-panel policy-panel warning-policy">
          <form @submit.prevent="save('/warning-policy',settings.warning)">
            <div class="evolution-section-heading">
              <h2>积分到期站内提醒</h2>
              <label class="policy-toggle">
                <input v-model="settings.warning.enabled" type="checkbox" aria-label="启用">
                {{ settings.warning.enabled ? '已启用' : '已停用' }}
              </label>
            </div>
            <div class="policy-fields">
              <label>
                提前天数
                <input v-model.number="settings.warning.daysAhead" type="number" min="1" max="365" required>
              </label>
              <label>
                检查间隔（分钟）
                <input v-model.number="settings.warning.intervalMinutes" type="number" min="1" max="1440" required>
              </label>
              <label class="message-template">
                模板
                <textarea v-model="settings.warning.template" rows="2" maxlength="300" required></textarea>
              </label>
            </div>
            <div class="policy-actions">
              <span>可使用 <code>{points}</code> 和 <code>{expiresAt}</code>，每个积分批次只提醒一次。</span>
              <button :disabled="busy">保存提醒</button>
            </div>
          </form>
        </section>
        <section class="evolution-panel"><h2>API告警邮件</h2><form class="evolution-form" @submit.prevent="saveEmail"><label>启用<input v-model="settings.email.enabled" type="checkbox"></label><label>发件邮箱<input v-model="settings.email.from" type="email" required></label><label>收件邮箱（逗号分隔）<input v-model="recipients" required></label><button :disabled="busy">保存邮件设置</button></form><p class="evolution-hint">演示部署默认投递至本地邮件收件箱。SMTP服务器、认证和TLS由部署环境配置。</p></section>
      </template>
      <template v-if="tab==='promotions'">
        <section class="evolution-panel"><h2>{{ promotion.id?'编辑活动':'创建活动' }}</h2><form class="evolution-form" @submit.prevent="savePromotion"><label>名称<input v-model="promotion.name" maxlength="100" required></label><label>描述<input v-model="promotion.description" maxlength="500"></label><label>最低会员等级<select v-model="promotion.minimumLevel"><option v-for="level in levels" :key="level">{{ level }}</option></select></label><label>实付下限<input v-model.number="promotion.minimumAmount" type="number" min="0" max="1000000" step="0.01" required></label><label>实付上限（留空不限）<input v-model="promotion.maximumAmount" type="number" min="0" max="1000000" step="0.01"></label><label>指定商品ID（逗号分隔，留空不限）<input v-model="foodIds" pattern="[0-9,， ]*"></label><label>积分倍率<input v-model.number="promotion.multiplier" type="number" min="1" max="100" step="0.001" required></label><label>优先级<input v-model.number="promotion.priority" type="number" min="0" max="100000" required></label><label>开始时间<input v-model="promotion.startsAt" type="datetime-local"></label><label>结束时间<input v-model="promotion.endsAt" type="datetime-local"></label><label>启用<input v-model="promotion.enabled" type="checkbox"></label><button :disabled="busy">保存活动</button><button type="button" :disabled="busy" @click="resetPromotion">新建活动</button></form></section>
        <section class="evolution-panel"><h2>全部促销活动</h2><div class="evolution-scroll"><table class="evolution-table"><thead><tr><th>名称</th><th>等级</th><th>金额区间</th><th>倍率</th><th>状态</th><th>操作</th></tr></thead><tbody><tr v-for="item in promotions" :key="item.id"><td>{{ item.name }}</td><td>{{ item.minimumLevel }}</td><td>{{ item.minimumAmount }} ~ {{ item.maximumAmount??'不限' }}</td><td>{{ item.multiplier }}</td><td>{{ item.enabled?'启用':'停用' }}</td><td><button :disabled="busy" @click="editPromotion(item)">编辑</button> <button :disabled="busy" @click="removePromotion(item.id)">删除</button></td></tr></tbody></table></div></section>
      </template>
    </template>
  </main></div>
</template>
<script setup>
import { onMounted,ref } from 'vue';
import PageHeader from '../components/PageHeader.vue';
import { apiData,errorMessage } from '../services/evolutionService';
import '../assets/styles/evolution.css';
import '../assets/styles/operations.css';
const base='/api/v1/admin/evolution/optional';
const settings=ref(null),promotions=ref([]),busy=ref(false),message=ref(''),tab=ref('membership'),recipients=ref(''),foodIds=ref('');
const levels=['NORMAL','SILVER','GOLD','DIAMOND'],memberLevels=levels.slice(1);
const tabs=[{id:'membership',label:'会员等级'},{id:'lottery',label:'抽奖奖池'},{id:'promotions',label:'促销活动'},{id:'notifications',label:'提醒与邮件'}];
const newPromotion=()=>({name:'',description:'',minimumLevel:'NORMAL',minimumAmount:0,maximumAmount:'',foodIds:[],multiplier:2,priority:10,startsAt:'',endsAt:'',enabled:true});
const promotion=ref(newPromotion());
const probability=level=>settings.value.loyalty.prizes.filter(item=>item.level===level).reduce((sum,item)=>sum+Number(item.probabilityBps),0);
const addPrize=()=>settings.value.loyalty.prizes.push({level:'SILVER',name:'新奖项',points:0,multiplier:1,probabilityBps:100});
async function load(){if(busy.value)return;busy.value=true;try{[settings.value,promotions.value]=await Promise.all([apiData('get',base+'/settings'),apiData('get',base+'/promotions')]);recipients.value=settings.value.email.recipients.join(', ');}catch(error){message.value=errorMessage(error);}finally{busy.value=false;}}
async function save(path,data,method='put'){if(busy.value)return;busy.value=true;try{await apiData(method,base+path,data);message.value='设置已保存。';promotions.value=await apiData('get',base+'/promotions');}catch(error){message.value=errorMessage(error);}finally{busy.value=false;}}
const savePolicy=()=>save('/loyalty-policy',settings.value.loyalty);
const saveEmail=()=>save('/email-policy',{...settings.value.email,recipients:recipients.value.split(/[,，]/).map(value=>value.trim()).filter(Boolean)});
function savePromotion(){const data={...promotion.value,maximumAmount:promotion.value.maximumAmount===''?null:Number(promotion.value.maximumAmount),startsAt:promotion.value.startsAt||null,endsAt:promotion.value.endsAt||null,foodIds:foodIds.value.split(/[,，]/).map(value=>value.trim()).filter(Boolean).map(Number)};return save('/promotions'+(data.id?'/'+data.id:''),data,data.id?'put':'post');}
function editPromotion(item){promotion.value={...item,maximumAmount:item.maximumAmount??'',startsAt:item.startsAt?.slice(0,16)||'',endsAt:item.endsAt?.slice(0,16)||''};foodIds.value=item.foodIds.join(',');}
function resetPromotion(){promotion.value=newPromotion();foodIds.value='';}
const removePromotion=id=>save('/promotions/'+id,undefined,'delete');
onMounted(load);
</script>
<style scoped>.settings-stack{display:grid;gap:20px}.evolution-table input{width:150px}.evolution-panel:not(.policy-panel) button{margin-top:12px}</style>
