const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

export async function apiRequest(path, method = 'GET', data, signal) {
  const response = await fetch(`${API_BASE_URL}/api/v1${path}`, {
    method, credentials: 'include',
    signal: AbortSignal.any([AbortSignal.timeout(15000), ...(signal ? [signal] : [])]),
    headers: data === undefined ? {} : { 'Content-Type': 'application/json' },
    ...(data === undefined ? {} : { body: JSON.stringify(data) }),
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(body.detail) ? body.detail[0]?.msg : body.detail;
    const error = new Error(typeof detail === 'string' ? detail : 'The request could not be completed. Please try again.');
    error.status = response.status;
    throw error;
  }
  return body;
}

export const authApi = {
  me: () => apiRequest('/auth/me'),
  login: data => apiRequest('/auth/login', 'POST', data),
  register: data => apiRequest('/auth/register', 'POST', data),
  logout: () => apiRequest('/auth/logout', 'POST'),
};
export const customerApi = {
  quote: (items, signal) => apiRequest('/customer/checkout-quote', 'POST', {items}, signal),
  fitChoice: data => apiRequest('/customer/fit-choice', 'POST', data),
  cart: () => apiRequest('/customer/cart'),
  saveCart: (items, accountId) => apiRequest('/customer/cart', 'PUT', { items, account_id: accountId }),
  summary: () => apiRequest('/customer/summary'),
  orders: () => apiRequest('/customer/orders'),
  placeOrder: data => apiRequest('/customer/orders', 'POST', data),
  cancelOrder: id => apiRequest(`/customer/orders/${encodeURIComponent(id)}/cancel`, 'POST'),
  returnItem: (id, data) => apiRequest(`/customer/order-lines/${encodeURIComponent(id)}/return`, 'POST', data),
  decision: data => apiRequest('/customer/guidance-decisions', 'POST', data),
};
export const merchantApi = {
  activity: () => apiRequest('/merchant/activity'),
  deliver: id => apiRequest(`/merchant/orders/${encodeURIComponent(id)}/deliver`, 'POST'),
};

export async function evaluateCart({ sessionId, userId, userHistReturnRate, historySource = 'simulated', context = 'checkout', items, signal }) {
  return apiRequest('/evaluate-cart', 'POST', {
    context, session_id: sessionId, user_id: userId, user_hist_return_rate: userHistReturnRate,
    history_source: historySource,
    items: items.map(({ sku_id, size, quantity }) => ({ sku_id, size, quantity })),
  }, signal);
}

export async function serviceHealth() {
  const response = await fetch(`${API_BASE_URL}/health`, {signal:AbortSignal.timeout(8000)});
  if(!response.ok) throw new Error('The project API is not responding. Check the local backend and retry.');
  const data=await response.json();
  return {...data, checkedAt:new Date().toISOString()};
}
