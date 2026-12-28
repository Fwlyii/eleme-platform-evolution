export function pointLimit(total, available, pointsPerYuan, maximumRate) {
  const ratio = Math.max(1, Number(pointsPerYuan) || 100);
  const cap = Math.floor(Math.max(0, Number(total)) * Number(maximumRate) * ratio + 1e-7);
  return Math.floor(Math.min(cap, Math.max(0, Number(available))) / ratio) * ratio;
}

export function normalizePointAmount(amount, maximum, ratio) {
  return Math.min(maximum, Math.max(0, Math.floor((Number(amount) || 0) / ratio) * ratio));
}
