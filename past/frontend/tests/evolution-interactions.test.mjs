import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const orderListSource = readFileSync(new URL('../src/views/OrderList.vue', import.meta.url), 'utf8');

test('order list identifies waiting-merchant-accept state and guards duplicate cancel clicks', async () => {
  const waitingMatch = orderListSource.match(/const isWaitingMerchant = [^\n]+/);
  assert.ok(waitingMatch, 'expected isWaitingMerchant helper in OrderList.vue');
  const isWaitingMerchant = new Function(
    'state',
    'ORDER_STATUS',
    `${waitingMatch[0]}; return isWaitingMerchant;`
  )(order => order.orderState, { WAITING_MERCHANT_ACCEPT: 1 });

  assert.equal(isWaitingMerchant({ orderState: 1 }), true);
  assert.equal(isWaitingMerchant({ orderState: 0 }), false);
  assert.equal(isWaitingMerchant({ orderState: 2 }), false);

  const confirmCode = orderListSource.slice(
    orderListSource.indexOf('const confirmCanceled ='),
    orderListSource.indexOf('const confirmFinished =')
  );
  const calls = [];
  const busy = { value: false };
  const confirmCanceled = new Function(
    'selectId', 'cancelling', 'request', 'ORDER_STATUS', 'toast', 'fetchOrders', 'closeModal',
    `${confirmCode}; return confirmCanceled;`
  )(
    { value: 1035 },
    busy,
    { put: async (...args) => { calls.push(args); return { success: true }; } },
    { CANCELLED: 8 },
    { success() {}, error() {} },
    async () => {},
    () => {}
  );

  await Promise.all([confirmCanceled(), confirmCanceled()]);
  assert.equal(calls.length, 1);
  assert.equal(calls[0][2].params.orderId, 1035);
  assert.equal(busy.value, false);
});
