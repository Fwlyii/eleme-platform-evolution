import test from 'node:test';
import assert from 'node:assert/strict';
import { buildPageQuery, normalizePageResponse, mergeCursorPage } from '../src/utils/pagination.js';

test('buildPageQuery omits empty filters and serializes cursor parameters', () => {
  assert.equal(
    buildPageQuery('/api/v1/wallet/transactions/page', { type: '', beforeId: null, limit: 20 }),
    '/api/v1/wallet/transactions/page?limit=20'
  );
  assert.equal(
    buildPageQuery('/api/v1/points/transactions/page', { kind: 'EARN', source: 'ORDER', beforeId: 42, limit: 20 }),
    '/api/v1/points/transactions/page?kind=EARN&source=ORDER&beforeId=42&limit=20'
  );
});

test('normalizePageResponse supports both array and cursor page envelopes', () => {
  const fromArray = normalizePageResponse([{ id: 3 }, { id: 2 }]);
  assert.deepEqual(fromArray, { items: [{ id: 3 }, { id: 2 }], hasMore: false, nextBeforeId: null });

  const fromPage = normalizePageResponse({ items: [{ id: 10 }], hasMore: true, nextBeforeId: 10 });
  assert.deepEqual(fromPage, { items: [{ id: 10 }], hasMore: true, nextBeforeId: 10 });
});

test('mergeCursorPage deduplicates items across appended pages and resets on reload', () => {
  const first = mergeCursorPage([], { items: [{ id: 5 }, { id: 4 }], hasMore: true, nextBeforeId: 4 }, false);
  const appended = mergeCursorPage(first.items, { items: [{ id: 4 }, { id: 3 }], hasMore: false, nextBeforeId: null }, true);
  assert.deepEqual(appended.items.map(item => item.id), [5, 4, 3]);
  assert.equal(appended.hasMore, false);
  assert.equal(appended.nextBeforeId, null);

  const reset = mergeCursorPage(appended.items, { items: [{ id: 9 }], hasMore: false, nextBeforeId: null }, false);
  assert.deepEqual(reset.items.map(item => item.id), [9]);
});
