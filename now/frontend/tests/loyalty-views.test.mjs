import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { ref,computed } from 'vue';

const source=async name=>(await readFile(new URL(`../src/views/${name}.vue`,import.meta.url),'utf8')).match(/<script setup>([\s\S]*?)<\/script>/)[1].replace(/^import .*;\s*$/gm,'');
const membershipSource=await source('Membership');
function membership(apiData){
  let counter=0;
  return new Function('ref','computed','onMounted','apiData','errorMessage','requestKey',membershipSource+'\nreturn {status,busy,message,pending,records,prize,purchase,draw,load};')(
    ref,computed,()=>{},apiData,error=>error.message,()=>`request_${++counter}`);
}
const status={level:'SILVER',tier:{name:'白银'},birthday:null,policy:{prizes:[]}};
test('membership payment retains request key on ambiguous failure and rotates it after success',async()=>{
  const writes=[];let fail=true;
  const view=membership(async(method,path,data)=>{
    if(method==='post'){writes.push({...data});if(fail)throw new Error('network disconnected');return status;}
    return path.endsWith('/membership')?status:[];
  });
  await view.purchase({level:'SILVER',price:9.9});assert.equal(view.message.value,'network disconnected');
  fail=false;await view.purchase({level:'SILVER',price:9.9});
  assert.equal(writes[0].requestKey,writes[1].requestKey);
  await view.purchase({level:'SILVER',price:9.9});assert.notEqual(writes[1].requestKey,writes[2].requestKey);
});
test('lottery is single flight and preserves successful prize when refresh fails',async()=>{
  let complete;let writes=0;
  const view=membership(async method=>{
    if(method==='post'){writes++;return new Promise(resolve=>{complete=resolve;});}
    throw new Error('refresh failed');
  });
  const first=view.draw();await view.draw();assert.equal(writes,1);
  complete({prizeName:'100积分',pointsAwarded:100});await first;
  assert.equal(view.prize.value.pointsAwarded,100);assert.equal(view.pending.size,0);
  assert.match(view.message.value,/操作已成功/);
});
test('promotion immediate purchase selects only the designated food and preserves an existing cart quantity',async()=>{
  const script=await source('Promotions');
  const navigations=[],additions=[];
  const view=new Function('ref','onMounted','useRouter','apiData','errorMessage','listCartItems','addCartItem',script+'\nreturn {buyNow,busy,message};')(
    ref,()=>{},()=>({push:location=>navigations.push(location)}),async()=>[],error=>error.message,
    async()=>[{foodId:40,quantity:3},{foodId:41,quantity:2}],async(...args)=>additions.push(args));
  await view.buyNow({id:40,businessId:10});assert.equal(additions.length,0);
  assert.deepEqual(navigations[0],{path:'/userAddress',query:{businessId:10,foodIds:'40',serviceMode:'delivery'}});
  await view.buyNow({id:42,businessId:10});assert.deepEqual(additions,[[42,1]]);
});
test('promotion purchase failure stays on the activity page and displays the server error',async()=>{
  const script=await source('Promotions');let navigated=false;
  const view=new Function('ref','onMounted','useRouter','apiData','errorMessage','listCartItems','addCartItem',script+'\nreturn {buyNow,busy,message};')(
    ref,()=>{},()=>({push:()=>{navigated=true;}}),async()=>[],error=>error.message,async()=>[],async()=>{throw new Error('库存不足');});
  await view.buyNow({id:40,businessId:10});assert.equal(navigated,false);assert.equal(view.message.value,'库存不足');assert.equal(view.busy.value,false);
});

test('membership renewal sends the displayed price and refreshes a changed price without charging again', async () => {
  const writes = [];
  const view = membership(async (method, path, data) => {
    if (method === 'post') {
      writes.push(data);
      throw { response: { data: { code: 'QUOTE_CHANGED' } } };
    }
    return path.endsWith('/membership')
      ? { ...status, policy: { tiers: [{ level: 'SILVER', price: 19.9 }], prizes: [] } }
      : [];
  });
  await view.purchase({ level: 'SILVER', price: 9.9 });
  assert.deepEqual(writes, [{ level: 'SILVER', expectedPrice: 9.9, requestKey: 'request_1' }]);
  assert.equal(view.pending.size, 0);
  assert.equal(view.status.value.policy.tiers[0].price, 19.9);
  assert.match(view.message.value, /未扣款/);
});
