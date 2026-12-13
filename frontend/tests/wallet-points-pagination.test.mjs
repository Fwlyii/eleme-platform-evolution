import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { ref, computed } from 'vue';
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

test('Wallet.vue filters transactions by type and loads next cursor page cleanly', async () => {
  const script = await loadSetupScript('Wallet');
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

  const vm = new Function(
    'computed', 'onMounted', 'ref', 'useRoute', 'apiData', 'errorMessage', 'requestKey', 'buildPageQuery', 'mergeCursorPage',
    `${script}\nreturn { history, historyType, historyHasMore, historyNextBeforeId, load, loadHistory, replaceRequest(fn) { apiData = fn; } };`
  )(computed, () => {}, ref, () => ({ path: '/wallet', query: {} }), apiData, e => e.message, () => 'req_00000001', buildPageQuery, mergeCursorPage);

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
