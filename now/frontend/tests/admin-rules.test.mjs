import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { ref } from 'vue';
import { buildPageQuery, mergeCursorPage } from '../src/utils/pagination.js';

const source = await readFile(new URL('../src/views/AdminEvolution.vue', import.meta.url), 'utf8');
const script = source.match(/<script setup>([\s\S]*?)<\/script>/)[1].replace(/^import .*;\s*$/gm, '');

function adminView(failAt) {
  const writes = [];
  const apiData = async (method, url, data) => {
    if (method === 'get') {
      if (failAt === 'refresh') throw new Error('读取失败');
      return url.endsWith('/monitoring') ? { rules: [] } : [];
    }
    writes.push({ method, url, data });
    if (failAt === 'save') throw new Error('保存失败');
  };
  const vm = new Function(
    'ref',
    'onMounted',
    'onUnmounted',
    'apiData',
    'errorMessage',
    script + '\nreturn { rule, saveRule, message };'
  )(
    ref,
    () => {},
    () => {},
    apiData,
    (e) => e.message
  );
  return { ...vm, writes };
}

for (const source of ['ACTIVITY', 'REVIEW']) {
  test(source + ' saves fixed points without inheriting order thresholds or multipliers', async () => {
    const vm = adminView();
    vm.rule.value = {
      ...vm.rule.value,
      name: '积分奖励',
      source,
      fixedPoints: 80,
      minimumAmount: 10,
      pointsPerYuan: 2
    };
    await vm.saveRule();
    assert.equal(vm.writes.length, 1);
    const [{ method, data }] = vm.writes;
    assert.equal(method, 'post');
    assert.equal(data.source, source);
    assert.equal(data.fixedPoints, 80);
    assert.equal(data.minimumAmount, 0);
    assert.equal(data.pointsPerYuan, 0);
    assert.equal(vm.rule.value.name, '');
  });
}

test('editing an order reward preserves all four rate digits and both amount digits', async () => {
  const vm = adminView();
  Object.assign(vm.rule.value, { id: 17, name: '订单积分', pointsPerYuan: 0.1234, minimumAmount: 20.01 });
  await vm.saveRule();
  const [{ method, url, data }] = vm.writes;
  assert.equal(method, 'put');
  assert.equal(url, '/api/v1/admin/evolution/points-rules/17');
  assert.equal(data.pointsPerYuan, 0.1234);
  assert.equal(data.minimumAmount, 20.01);
});

test('a rejected rule remains editable, a saved rule is cleared even when the list fails to reload', async () => {
  for (const failAt of ['save', 'refresh']) {
    const vm = adminView(failAt);
    vm.rule.value.name = '新规则';
    await vm.saveRule();
    assert.equal(vm.writes.length, 1);
    assert.equal(vm.rule.value.name, failAt === 'save' ? '新规则' : '');
    assert.match(vm.message.value, failAt === 'save' ? /保存失败/ : /设置已保存/);
  }
});

function eventView(apiData) {
  return new Function(
    'ref',
    'onMounted',
    'onUnmounted',
    'apiData',
    'errorMessage',
    'buildPageQuery',
    'mergeCursorPage',
    script +
      '\nreturn { events, load, openTab, loadEvents, retryEvent, eventStatus, eventsHaveMore, nextEventId, message };'
  )(
    ref,
    () => {},
    () => {},
    apiData,
    (e) => e.message,
    buildPageQuery,
    mergeCursorPage
  );
}

test('event status filter, older pages and refresh use the right cursor', async () => {
  const urls = [];
  const vm = eventView(async (method, url) => {
    urls.push(url);
    if (url.includes('beforeId=9')) return { items: [{ id: 8, status: 'FAILED' }], hasMore: false };
    if (url.includes('status=FAILED'))
      return { items: [{ id: 9, status: 'FAILED' }], hasMore: true, nextBeforeId: 9 };
    return { items: [{ id: 210, status: 'DONE' }], hasMore: true, nextBeforeId: 210 };
  });
  await vm.openTab('events');
  assert.deepEqual(
    vm.events.value.map((e) => e.id),
    [210]
  );
  await vm.loadEvents('FAILED');
  await vm.loadEvents('FAILED', true);
  assert.deepEqual(
    vm.events.value.map((e) => e.id),
    [9, 8]
  );
  assert.equal(vm.eventsHaveMore.value, false);
  await vm.load();
  assert.equal(vm.eventStatus.value, 'FAILED');
  assert.deepEqual(urls, [
    '/api/v1/admin/evolution/events/page?limit=20',
    '/api/v1/admin/evolution/events/page?status=FAILED&limit=20',
    '/api/v1/admin/evolution/events/page?status=FAILED&beforeId=9&limit=20',
    '/api/v1/admin/evolution/events/page?status=FAILED&limit=20'
  ]);
});

test('retrying the last visible failure keeps the cursor and sends one retry', async () => {
  const writes = [];
  let complete;
  const vm = eventView(async (method, url) => {
    if (method === 'post') {
      writes.push(url);
      return new Promise((resolve) => {
        complete = resolve;
      });
    }
    if (url.includes('beforeId=10')) return { items: [{ id: 7, status: 'FAILED' }], hasMore: false };
    return { items: [{ id: 10, status: 'FAILED' }], hasMore: true, nextBeforeId: 10 };
  });
  await vm.loadEvents('FAILED');
  const item = vm.events.value[0];
  const pending = vm.retryEvent(item);
  await vm.retryEvent(item);
  complete();
  await pending;
  await vm.retryEvent(item);
  assert.deepEqual(writes, ['/api/v1/admin/evolution/events/10/retry']);
  assert.deepEqual(
    vm.events.value.map((e) => e.id),
    [7]
  );
  assert.match(vm.message.value, /重新入队/);
});

test('failed retry keeps the event visible and successful retry shows pending, not done', async () => {
  let fail = true;
  const vm = eventView(async (method) => {
    if (method === 'get') return { items: [{ id: 3, status: 'FAILED', attempts: 10, lastError: '故障' }] };
    if (fail) throw new Error('暂时无法重试');
  });
  await vm.openTab('events');
  await vm.retryEvent(vm.events.value[0]);
  assert.equal(vm.events.value[0].status, 'FAILED');
  assert.equal(vm.events.value[0].attempts, 10);
  assert.match(vm.message.value, /暂时无法重试/);
  fail = false;
  await vm.retryEvent(vm.events.value[0]);
  assert.deepEqual(vm.events.value[0], { id: 3, status: 'PENDING', attempts: 0, lastError: null });
});

test('a failed older-page read never resubmits a successful retry', async () => {
  let writes = 0;
  const vm = eventView(async (method, url) => {
    if (method === 'post') {
      writes++;
      return;
    }
    if (url.includes('beforeId')) throw new Error('读取失败');
    return { items: [{ id: 2, status: 'FAILED' }], hasMore: true, nextBeforeId: 2 };
  });
  await vm.loadEvents('FAILED');
  await vm.retryEvent(vm.events.value[0]);
  assert.match(vm.message.value, /已重新入队.*加载后续事件失败/);
  assert.equal(vm.events.value.length, 0);
  assert.equal(vm.eventsHaveMore.value, true);
  assert.equal(writes, 1);
});
