import test from 'node:test';
import assert from 'node:assert/strict';
import { pointLimit, normalizePointAmount } from '../src/utils/pointsCheckout.js';

test('checkout follows configured conversion and discount limits',()=>{
  assert.equal(pointLimit(25,10000,10,0.2),50);
  assert.equal(pointLimit(25,42,10,0.2),40);
  assert.equal(pointLimit(0.99,10000,100,0.2),0);
  assert.equal(normalizePointAmount(49,40,10),40);
  assert.equal(normalizePointAmount(-10,40,10),0);
});
