import request from '../utils/request';

export async function apiData(method, url, data) {
  const result = await request({ method, url, data });
  if (!result?.success) throw new Error(result?.message || '操作失败，请重试');
  return result.data;
}

export function requestKey() {
  const bytes = new Uint8Array(16);
  globalThis.crypto.getRandomValues(bytes);
  return Array.from(bytes, value => value.toString(16).padStart(2, '0')).join('');
}

export function errorMessage(error) {
  return error?.response?.data?.message || error?.message || '请求失败，请重试';
}
