/**
 * 航线库管理 API 接口层（支持公开查询与官方验真添加）
 */
import { getAuthHeaders } from './auth.js';

export async function fetchManagedRoutes(keyword = '') {
  const qs = keyword ? `?q=${encodeURIComponent(keyword)}` : '';
  const res = await fetch(`/api/routes/manage${qs}`, {
    headers: { ...getAuthHeaders() }
  });
  const data = await res.json().catch(() => ({ ok: false, error: `HTTP ${res.status}` }));
  if (!res.ok) {
    return { ok: false, status: res.status, ...data };
  }
  return data;
}

export async function addVerifiedRoute(payload) {
  const res = await fetch('/api/routes/add', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify(payload)
  });
  const data = await res.json().catch(() => ({ ok: false, error: `HTTP ${res.status}` }));
  return { status: res.status, ...data };
}
