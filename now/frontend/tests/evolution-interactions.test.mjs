import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pointLimit, normalizePointAmount } from '../src/utils/pointsCheckout.js';

const orderListSource = readFileSync(new URL('../src/views/OrderList.vue', import.meta.url), 'utf8');
const evolutionServiceSource = readFileSync(new URL('../src/services/evolutionService.js', import.meta.url), 'utf8');

const buildEvolutionService = new Function(
  'request',
  evolutionServiceSource
    .replace(/^import .*;$/gm, '')
    .replaceAll('export function', 'function')
    .replace('export async function', 'async function')
    + '\nreturn { apiData, errorMessage };'
);

test('points checkout enforces both balance and order discount limits with rounding', () => {
  assert.equal(pointLimit(25, 10000, 10, 0.2), 50);
  assert.equal(pointLimit(25, 42, 10, 0.2), 40);
  assert.equal(normalizePointAmount(39, 40, 10), 30);
  assert.equal(normalizePointAmount(49, 40, 10), 40);
  assert.equal(normalizePointAmount(-5, 40, 10), 0);
});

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

test('evolutionService throws server business errors and prioritizes backend error details', async () => {
  const { apiData, errorMessage } = buildEvolutionService(async () => ({ success: false, message: '库存不足' }));
  const failure = await apiData('post', '/api/v1/points/redemptions').then(() => '', error => error.message);
  assert.equal(failure, '库存不足');

  assert.equal(errorMessage({ message: 'HTTP 400', response: { data: { message: '余额不足' } } }), '余额不足');
  assert.equal(errorMessage({ message: '网络连接中断' }), '网络连接中断');
  assert.equal(errorMessage(null), '请求失败，请重试');
});
