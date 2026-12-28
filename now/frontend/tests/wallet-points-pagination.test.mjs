import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { ref, computed, watch, nextTick } from 'vue';
import { buildPageQuery, mergeCursorPage } from '../src/utils/pagination.js';

const loadSetupScript = async viewName => {
  const source = await readFile(new URL(`../src/views/${viewName}.vue`, import.meta.url), 'utf8');
  return source
    .match(/<script setup>([\s\S]*?)<\/script>/)[1]
    .replace(/^import .*;\s*$/gm, '');
};

const checkPendingFilter = async (vm, filter, expectedQuery) => {
  vm.historyHasMore.value = true;
  vm.historyNextBeforeId.value = 71;
  const requests = [];
  const request = (method, url) => new Promise(resolve => requests.push({ url, resolve }));
  vm.replaceRequest(request);
  const oldPage = vm.loadHistory(true);
  await vm.loadHistory(true);
  assert.equal(requests.length, 1);
  assert.match(requests[0].url, /beforeId=71/);
  filter();
  const filtered = vm.loadHistory(false);
  assert.doesNotMatch(requests[1].url, /beforeId=/);
  assert.match(requests[1].url, expectedQuery);
  requests[1].resolve({ items: [{ id: 85 }], hasMore: true, nextBeforeId: 85 });
  await filtered;
  requests[0].resolve({ items: [{ id: 70 }], hasMore: false, nextBeforeId: null });
  await oldPage;
  assert.deepEqual(vm.history.value.map(row => row.id), [85]);
  assert.equal(vm.historyNextBeforeId.value, 85);
  assert.equal(vm.historyHasMore.value, true);
};

async function walletView(apiData, route = { path: '/wallet', query: {} }) {
  const script = await loadSetupScript('Wallet');
  return new Function(
    'computed', 'onMounted', 'ref', 'watch', 'useRoute', 'apiData', 'errorMessage', 'requestKey', 'buildPageQuery', 'mergeCursorPage',
    `${script}\nreturn { history, historyType, historyHasMore, historyNextBeforeId, load, loadHistory,
      amount, operation, snapshot, preview, withdrawal, submit, loanStatus, loans, hasMoreLoans, loadLoans,
      replaceRequest(fn) { apiData = fn; } };`
  )(computed, () => {}, ref, watch, () => route, apiData, e => e.message, () => 'req_00000001', buildPageQuery, mergeCursorPage);
}

test('Wallet.vue filters transactions by type and loads next cursor page cleanly', async () => {
  const requestedUrls = [];
  const apiData = async (method, url) => {
    requestedUrls.push(`${method.toUpperCase()} ${url}`);
    if (url.endsWith('/me')) {
      return {
        wallet: { id: 1, balance: 200, frozen: 0, bonus: 10, debt: 0, interest: 0 },
        availableCredit: 0,
        policy: { rechargeThreshold: 1000, rewardRate: 0.1, withdrawalFeeRate: 0.1, graceDays: 30, dailyInterestRate: 0.0005 }
      };
    }
    if (url.includes('/transactions/page') && url.includes('beforeId=12')) {
      return { items: [{ id: 11, type: 'RECHARGE', amount: 50, fee: 0, bonus: 0, status: 'COMPLETED', createdAt: '2026-12-13T10:00:00' }], hasMore: false, nextBeforeId: null };
    }
    if (url.includes('/transactions/page') && url.includes('type=WITHDRAW')) {
      return { items: [{ id: 15, type: 'WITHDRAW', amount: 20, fee: 2, bonus: 0, status: 'COMPLETED', createdAt: '2026-12-13T11:00:00' }], hasMore: false, nextBeforeId: null };
    }
    if (url.includes('/transactions/page')) {
      return { items: [{ id: 13, type: 'RECHARGE', amount: 100, fee: 0, bonus: 0, status: 'COMPLETED', createdAt: '2026-12-13T10:30:00' }, { id: 12, type: 'RECHARGE', amount: 80, fee: 0, bonus: 0, status: 'COMPLETED', createdAt: '2026-12-13T10:15:00' }], hasMore: true, nextBeforeId: 12 };
    }
    return [];
  };

  const vm = await walletView(apiData);
  await vm.load();
  assert.deepEqual(vm.history.value.map(i => i.id), [13, 12]);
  assert.equal(vm.historyHasMore.value, true);

  await vm.loadHistory(true);
  assert.deepEqual(vm.history.value.map(i => i.id), [13, 12, 11]);
  assert.equal(vm.historyHasMore.value, false);

  vm.historyType.value = 'WITHDRAW';
  await vm.loadHistory(false);
  assert.deepEqual(vm.history.value.map(i => i.id), [15]);
  assert.ok(requestedUrls.some(u => u.includes('/api/v1/wallet/transactions/page?type=WITHDRAW&limit=20')));
  await checkPendingFilter(vm, () => { vm.historyType.value = 'RECHARGE'; }, /type=RECHARGE/);
});

test('Points.vue loads paginated operation history and appends next cursor page', async () => {
  const script = await loadSetupScript('Points');
  const apiData = async (method, url) => {
    if (url.includes('/points/transactions/page') && url.includes('beforeId=20')) {
      return { items: [{ id: 19, description: '签到奖励', pointsDelta: 5, createdAt: '2026-12-12T08:00:00' }], hasMore: false, nextBeforeId: null };
    }
    if (url.includes('/points/transactions/page')) {
      return { items: [{ id: 21, description: '订单消费', pointsDelta: 20, createdAt: '2026-12-13T09:00:00' }, { id: 20, description: '评价奖励', pointsDelta: 10, createdAt: '2026-12-13T08:00:00' }], hasMore: true, nextBeforeId: 20 };
    }
    if (url === '/api/v1/points/me') {
      return { available: 35, frozen: 0, total: 35, expiringSoon: 0, batches: [], frozenBatches: [], policy: { pointsPerYuan: 100, maxDiscountRate: 0.2 } };
    }
    return [];
  };

  const vm = new Function(
    'onMounted', 'ref', 'apiData', 'errorMessage', 'requestKey', 'buildPageQuery', 'mergeCursorPage',
    `${script}\nreturn { history, kind, source, historyHasMore, historyNextBeforeId, load, loadHistory, replaceRequest(fn) { apiData = fn; } };`
  )(() => {}, ref, apiData, e => e.message, () => 'req_00000002', buildPageQuery, mergeCursorPage);

  await vm.load();
  assert.deepEqual(vm.history.value.map(i => i.id), [21, 20]);
  assert.equal(vm.historyHasMore.value, true);

  await vm.loadHistory(true);
  assert.deepEqual(vm.history.value.map(i => i.id), [21, 20, 19]);
  assert.equal(vm.historyHasMore.value, false);
  await checkPendingFilter(vm, () => {
    vm.kind.value = 'EARN';
    vm.source.value = 'ORDER';
  }, /kind=EARN&source=ORDER/);
});

test('withdrawal uses the latest server quote and blocks submission while waiting for it', async () => {
  const requests = [];
  const vm = await walletView((method, url) => new Promise(resolve => requests.push({ method, url, resolve })));
  vm.snapshot.value = { wallet: { balance: 10, bonus: 0 }, policy: { withdrawalFeeRate: 0.1 } };
  vm.operation.value = 'withdraw';
  vm.amount.value = 7;
  await new Promise(resolve => setTimeout(resolve, 300));
  assert.equal(requests[0].url, '/api/v1/wallet/withdraw/preview?amount=7');
  vm.amount.value = 3;
  await nextTick();
  await vm.submit();
  assert.equal(requests.length, 1);
  await new Promise(resolve => setTimeout(resolve, 300));
  assert.equal(requests[1].url, '/api/v1/wallet/withdraw/preview?amount=3');
  requests[1].resolve({ withdrawablePrincipal: 10, netReceived: 2.7, fee: 0.3, reclaimedBonus: 0 });
  await nextTick();
  requests[0].resolve({ netReceived: 6.3, fee: 0.7 });
  await nextTick();
  assert.match(vm.preview.value, /到账 ¥2\.70，手续费 ¥0\.30/);
  vm.amount.value = 0.001;
  await nextTick();
  assert.equal(vm.withdrawal.value, null);
});

test('a zero-net withdrawal quote never enables a merchant payout', async () => {
  const methods = [];
  const vm = await walletView(async method => {
    methods.push(method);
    return { withdrawablePrincipal: 1, netReceived: 0, fee: 0.01, reclaimedBonus: 0 };
  }, { path: '/merchant/wallet', query: { businessId: 10 } });
  vm.snapshot.value = { wallet: { balance: 1 }, policy: {} };
  vm.amount.value = 0.01;
  await new Promise(resolve => setTimeout(resolve, 300));
  await vm.submit();
  assert.deepEqual(methods, ['get']);
  assert.match(vm.preview.value, /请提高提现金额/);
});

test('merchant withdrawal preview uses the selected shop and reports quote failures', async () => {
  let requested;
  const vm = await walletView(async (method, url) => {
    requested = url;
    throw new Error('可提现本金不足');
  }, { path: '/merchant/wallet', query: { businessId: 10 } });
  vm.snapshot.value = { wallet: {}, policy: {} };
  await new Promise(resolve => setTimeout(resolve, 300));
  assert.equal(requested, '/api/v1/wallet/business/10/withdraw/preview?amount=100');
  assert.equal(vm.preview.value, '可提现本金不足');
  assert.equal(vm.withdrawal.value, null);
});

test('loan pages request the selected status and advance from the last visible row', async () => {
  const urls = [];
  const vm = await walletView(async (method, url) => {
    urls.push(url);
    if (url.includes('beforeId=')) return [{ id: 10 }];
    return Array.from({ length: 21 }, (_, index) => ({ id: 30 - index }));
  });
  vm.loanStatus.value = 'OVERDUE';
  await vm.loadLoans(false);
  assert.equal(vm.loans.value.length, 20);
  assert.equal(vm.hasMoreLoans.value, true);
  await vm.loadLoans(true);
  assert.match(urls[1], /status=OVERDUE&beforeId=11&limit=21/);
  assert.equal(vm.loans.value.length, 21);
  assert.equal(vm.hasMoreLoans.value, false);
});

test('Assets.vue reuses the recharge key on a lost response and rotates it after success', async () => {
  const script = await loadSetupScript('Assets');
  const calls = [];
  const prompts = ['20', '20.00', '20'];
  let counter = 0;
  const request = {
    async post(url, body, { params }) {
      assert.equal(url, '/api/v1/assets/recharge');
      calls.push(params);
      if (calls.length === 1) throw new Error('lost response');
      return { success: true, data: {} };
    },
    async get(url) {
      return { success: true, data: url.endsWith('/recharge/preview') ? { reward: 0 } : [] };
    }
  };
  const recharge = new Function(
    'requestKey', 'request', 'onMounted', 'ref', 'computed', 'window', 'toast',
    script + '\nreturn recharge;'
  )(() => 'recharge_' + ++counter, request, () => {}, ref, computed,
    { prompt: () => prompts.shift() }, { error() {}, success() {} });
  await recharge();
  await recharge();
  await recharge();
  assert.deepEqual(calls, [
    { amount: '20.00', expectedBonus: 0, requestKey: 'recharge_1' },
    { amount: '20.00', expectedBonus: 0, requestKey: 'recharge_1' },
    { amount: '20.00', expectedBonus: 0, requestKey: 'recharge_2' }
  ]);
});

test('a stale withdrawal posts the confirmed values and refreshes without automatic resubmission', async () => {
  const posts = [];
  let previews = 0;
  const vm = await walletView(async (method, url, payload) => {
    if (method === 'post') {
      posts.push(payload);
      throw { response: { data: { code: 'QUOTE_CHANGED' } } };
    }
    previews++;
    const fee = previews === 1 ? 10 : 20;
    return { withdrawablePrincipal: 100, netReceived: 100 - fee, fee, reclaimedBonus: 10 };
  });
  vm.snapshot.value = { wallet: { balance: 110, bonus: 10 }, policy: {} };
  vm.operation.value = 'withdraw';
  vm.amount.value = '100';
  await new Promise(resolve => setTimeout(resolve, 300));
  await vm.submit();
  assert.equal(vm.withdrawal.value, null);
  assert.deepEqual(posts, [{
    amount: 100, requestKey: 'req_00000001', expectedNetReceived: 90, expectedReclaimedBonus: 10
  }]);
  await new Promise(resolve => setTimeout(resolve, 300));
  assert.equal(vm.withdrawal.value.netReceived, 80);
  assert.equal(posts.length, 1);
});

test('recharge waits for a server quote and refreshes a changed reward without resubmitting', async () => {
  const posts = [];
  let previews = 0;
  const vm = await walletView(async (method, url, payload) => {
    if (method === 'post') {
      posts.push(payload);
      throw { response: { data: { code: 'QUOTE_CHANGED' } } };
    }
    assert.equal(url, '/api/v1/wallet/recharge/preview?amount=1000');
    const reward = ++previews === 1 ? 100 : 50;
    return { reward, rechargeThreshold: 1000, rewardRate: reward / 1000 };
  });
  vm.snapshot.value = { wallet: { balance: 0 }, policy: {} };
  vm.amount.value = '1000';
  await nextTick();
  await vm.submit();
  assert.equal(posts.length, 0);
  await new Promise(resolve => setTimeout(resolve, 300));
  assert.match(vm.preview.value, /100\.00/);
  await vm.submit();
  assert.deepEqual(posts, [{ amount: 1000, requestKey: 'req_00000001', expectedBonus: 100 }]);
  await new Promise(resolve => setTimeout(resolve, 300));
  assert.match(vm.preview.value, /50\.00/);
  assert.equal(posts.length, 1);
});

async function redemptionConflict(code, latest) {
  const script = await loadSetupScript('Points');
  const posts = [];
  const product = { id: 30, name: '餐具', pointsCost: 100 };
  const apiData = async (method, url, data) => {
    if (method === 'post') {
      posts.push(data);
      throw { response: { data: { code } } };
    }
    if (url.endsWith('/products')) return latest;
    if (url.includes('/transactions/page')) return { items: [], hasMore: false, nextBeforeId: null };
    return [];
  };
  const vm = new Function(
    'onMounted', 'ref', 'apiData', 'errorMessage', 'requestKey', 'buildPageQuery', 'mergeCursorPage',
    script + '\nreturn { addressId, products, message, redeem, pending };'
  )(() => {}, ref, apiData, e => e.message, () => 'req_redeem_001', buildPageQuery, mergeCursorPage);
  vm.addressId.value = 20;
  vm.products.value = [product];
  await vm.redeem(product);
  assert.deepEqual(posts, [{
    productId: 30, expectedProductName: '餐具', expectedPointsCost: 100, addressId: 20, requestKey: 'req_redeem_001'
  }]);
  assert.equal(vm.pending.size, 0);
  assert.match(vm.message.value, /未扣积分/);
  return vm;
}

test('redemption confirms the displayed product and reloads the changed cost without redeeming again', async () => {
  const vm = await redemptionConflict('QUOTE_CHANGED', [{ id: 30, name: '餐具', pointsCost: 180 }]);
  assert.equal(vm.products.value[0].pointsCost, 180);
});

test('redemption refreshes sold-out stock and removes delisted products without a second request', async () => {
  const soldOut = await redemptionConflict('PRODUCT_UNAVAILABLE', [{ id: 30, stock: 0 }]);
  assert.equal(soldOut.products.value[0].stock, 0);
  assert.match(soldOut.message.value, /售罄/);
  const delisted = await redemptionConflict('PRODUCT_UNAVAILABLE', []);
  assert.deepEqual(delisted.products.value, []);
  assert.match(delisted.message.value, /下架/);
});

test('admin product edit keeps the original values and reloads sold stock on a conflict', async () => {
  const script = await loadSetupScript('AdminEvolution');
  const item = { id: 30, name: '餐具', stock: 1, pointsCost: 100, enabled: true };
  const writes = [];
  const apiData = async (method, url, data) => {
    if (method === 'get') return [{ ...item, stock: 0 }];
    writes.push({ method, url, data });
    throw { response: { data: { code: 'PRODUCT_CHANGED' } } };
  };
  const vm = new Function(
    'ref', 'onMounted', 'onUnmounted', 'apiData', 'errorMessage',
    script + '\nreturn { product, products, message, editProduct, saveProduct };'
  )(ref, () => {}, () => {}, apiData, e => e.message);
  vm.editProduct(item);
  vm.product.value.name = '新餐具';
  await vm.saveProduct();
  assert.equal(writes.length, 1);
  const [write] = writes;
  assert.equal(write.method, 'put');
  assert.equal(write.url, '/api/v1/admin/evolution/products/30');
  assert.equal(write.data.name, '新餐具');
  assert.equal(write.data.original.name, '餐具');
  assert.equal(write.data.original.stock, 1);
  assert.equal(vm.product.value.stock, 0);
  assert.equal(vm.product.value.original.stock, 0);
  assert.match(vm.message.value, /本次未保存/);
});
