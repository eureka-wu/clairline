/**
 * 巡检配置、定时调度与实时监控 API 接口层 (多用户 Token 鉴权平台版)
 */
import { getAuthHeaders } from './auth.js';

export async function fetchPatrolHotRoutes() {
  const res = await fetch('/api/patrol/hot-routes', {
    headers: { ...getAuthHeaders() }
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function savePatrolHotRoutes(routes, interval) {
  const res = await fetch('/api/patrol/hot-routes', {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify({ routes, interval })
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function fetchPatrolConfig() {
  const res = await fetch('/api/patrol/config', {
    headers: { ...getAuthHeaders() }
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function savePatrolConfig(config) {
  const res = await fetch('/api/patrol/config', {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify({ config })
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function fetchPatrolTimes() {
  const res = await fetch('/api/patrol/times', {
    headers: { ...getAuthHeaders() }
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function savePatrolTimes(times) {
  const res = await fetch('/api/patrol/times', {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify({ times })
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function fetchPatrolSwitches() {
  const res = await fetch('/api/patrol/switches', {
    headers: { ...getAuthHeaders() }
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function savePatrolSwitches(
  hotEnabled,
  allEnabled,
  secEnabled = undefined,
  secInterval = undefined,
  secReleaseTime = undefined,
  secNightPause = undefined
) {
  const payload = { hot_enabled: hotEnabled, all_enabled: allEnabled };
  if (secEnabled !== undefined) payload.sec_enabled = secEnabled;
  if (secInterval !== undefined) payload.sec_interval = secInterval;
  if (secReleaseTime !== undefined) payload.sec_release_time = secReleaseTime;
  if (secNightPause !== undefined) payload.sec_night_pause = secNightPause;
  const res = await fetch('/api/patrol/switches', {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify(payload)
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function fetchWebhookConfig() {
  const res = await fetch('/api/patrol/webhook', {
    headers: { ...getAuthHeaders() }
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function saveWebhookConfig(webhook) {
  const res = await fetch('/api/patrol/webhook', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify({ webhook })
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function testWebhookPush(webhook) {
  const res = await fetch('/api/patrol/webhook/test', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify({ webhook })
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.ok) {
    throw new Error(data.error || `测试推送失败 (HTTP ${res.status})`);
  }
  return data;
}

export async function triggerPatrol(mode) {
  const res = await fetch(`/api/patrol/trigger?mode=${encodeURIComponent(mode)}`, {
    method: 'POST',
    headers: { 
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify({ mode })
  });
  if (!res.ok) {
    let errDetail = `请求未成功 (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (data && data.error) errDetail = data.error;
    } catch (_) {}
    throw new Error(errDetail);
  }
  return await res.json();
}

export async function fetchPatrolStatus() {
  const res = await fetch('/api/patrol/status', {
    headers: { ...getAuthHeaders() }
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function fetchOrderPayInfo(orderId) {
  const res = await fetch(`/api/order/pay-info?orderId=${encodeURIComponent(orderId)}`, {
    headers: { ...getAuthHeaders() }
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function createManualOrder(flight, passenger = null) {
  const res = await fetch('/api/order/create', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify({ flight, passenger })
  });
  if (!res.ok) {
    let errDetail = `提单失败 (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (data && data.error) errDetail = data.error;
    } catch (_) {}
    throw new Error(errDetail);
  }
  return await res.json();
}

export async function resetGrabStatus(fromCity, toCity, routeId = null, targetDate = null) {
  const res = await fetch('/api/order/reset-grab', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify({ from: fromCity, to: toCity, routeId, targetDate })
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

export async function cancelLockedOrder(orderId, fromCity = '', toCity = '') {
  const res = await fetch('/api/order/cancel', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders()
    },
    body: JSON.stringify({ orderId, from: fromCity, to: toCity })
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}
