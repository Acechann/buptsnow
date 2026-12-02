import { config } from './config.js';

async function request(path, options = {}) {
  const { signal, ...settings } = options;
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (signal?.aborted) cancel();
  signal?.addEventListener('abort', cancel, { once: true });
  const timer = setTimeout(cancel, 10000);
  try {
    const response = await fetch(config.api + path, {
      ...settings, signal: controller.signal, credentials: 'omit',
    });
    const result = await response.json().catch(() => null);
    if (!response.ok || result?.success !== true) {
      const error = new Error(result?.error?.message || '暂时无法连接邮园，请稍后再试。');
      error.status = response.status;
      throw error;
    }
    return result.data;
  } catch (error) {
    if (signal?.aborted) throw error;
    if (controller.signal.aborted) throw new Error('连接超时，请重试。');
    if (error instanceof TypeError) throw new Error('网络连接中断，请检查网络后重试。');
    throw error;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', cancel);
  }
}

export const api = {
  stats: signal => request('/stats', { signal, cache: 'no-store' }),
  detail: (id, signal) => request(`/snowflakes/${id}`, { signal }),
  listing: (params, signal) => request(`/snowflakes?${new URLSearchParams(params)}`, { signal }),
  submit: data => request('/snowflakes', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data),
  }),
};

