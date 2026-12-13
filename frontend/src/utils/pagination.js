export function buildPageQuery(basePath, params = {}) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') {
      continue;
    }
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `${basePath}?${query}` : basePath;
}

export function normalizePageResponse(payload) {
  if (Array.isArray(payload)) {
    return { items: payload, hasMore: false, nextBeforeId: null };
  }
  const items = Array.isArray(payload?.items) ? payload.items : [];
  const hasMore = Boolean(payload?.hasMore);
  const nextBeforeId = payload?.nextBeforeId ?? null;
  return { items, hasMore, nextBeforeId };
}

export function mergeCursorPage(existing, payload, append = false) {
  const page = normalizePageResponse(payload);
  if (!append) {
    return {
      items: [...page.items],
      hasMore: page.hasMore,
      nextBeforeId: page.nextBeforeId
    };
  }
  const seen = new Set(existing.map(item => item?.id));
  const merged = [...existing];
  for (const item of page.items) {
    if (item?.id !== undefined && seen.has(item.id)) {
      continue;
    }
    if (item?.id !== undefined) {
      seen.add(item.id);
    }
    merged.push(item);
  }
  return {
    items: merged,
    hasMore: page.hasMore,
    nextBeforeId: page.nextBeforeId
  };
}
