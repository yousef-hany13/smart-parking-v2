import axios from 'axios';

// ─────────────────────────────────────────────────────────────────────────────
// API Base URL
//
// In development (npm run dev):
//   Vite proxies /api → http://localhost:5003  (see vite.config.js)
//   So we use a relative URL here — no CORS issues.
//
// In production (npm run build):
//   Set VITE_API_URL in a .env file, e.g.
//   VITE_API_URL=http://192.168.1.100:5003/api/v1
//
// For Flutter / Mobile:
//   Use the full network URL directly in your Dart code.
// ─────────────────────────────────────────────────────────────────────────────
const API_URL = import.meta.env.VITE_API_URL || '/api/v1';

const api = axios.create({
  baseURL: API_URL,
  timeout: 10000, // 10 second timeout
});

// ── Attach JWT token to every request ────────────────────────────────────────
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ── Global error handler ─────────────────────────────────────────────────────
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Token expired or invalid → force re-login
      localStorage.removeItem('token');
      localStorage.removeItem('user');
      window.location.href = '/auth';
    }
    return Promise.reject(error);
  }
);

// ─────────────────────────────────────────────────────────────────────────────
// Auth
// ─────────────────────────────────────────────────────────────────────────────
export const auth = {
  login:          (email, password)   => api.post('/auth/web_login', { email, password }),
  signup:         (userData)          => api.post('/auth/signup', userData),
  changePassword: (oldPassword, newPassword) =>
    api.post('/auth/change_password', { old_password: oldPassword, new_password: newPassword }),
};

// ─────────────────────────────────────────────────────────────────────────────
// Parking
// ─────────────────────────────────────────────────────────────────────────────
export const parking = {
  getStatus:   () => api.get('/parking/status'),
  getFloors:   () => api.get('/parking/floors'),
  getPricing:  () => api.get('/pricing/current'),
  getStats:    () => api.get('/stats'),
  getSessions: (limit = 50) => api.get(`/sessions?limit=${limit}`),
};

export const sessions = {
  history: (plate, limit = 30) => api.get(`/sessions/history?plate=${plate}&limit=${limit}`),
};

// ─────────────────────────────────────────────────────────────────────────────
// Bookings
// ─────────────────────────────────────────────────────────────────────────────
export const booking = {
  create: (bookingData) => api.post('/booking/create', bookingData),
  list:   (plate)       => api.get(`/booking/list${plate ? `?plate=${plate}` : ''}`),
  cancel: (id)          => api.post('/booking/cancel', { id }),
};

// ─────────────────────────────────────────────────────────────────────────────
// Payments
// ─────────────────────────────────────────────────────────────────────────────
export const payment = {
  initiate: (paymentData) => api.post('/payment/initiate', paymentData),
  verify:   (ref)         => api.post('/payment/verify', { payment_ref: ref }),
};

// ─────────────────────────────────────────────────────────────────────────────
// Customer / Profile
// ─────────────────────────────────────────────────────────────────────────────
export const customer = {
  profile: (plate)    => api.get(`/customer/profile?plate=${plate}`),
  update:  (userData) => api.post('/customer/update', userData),
};

// ─────────────────────────────────────────────────────────────────────────────
// Valet
// ─────────────────────────────────────────────────────────────────────────────
export const valet = {
  request: (plate, notes) => api.post('/valet/request', { plate, notes }),
  status:  (plate)        => api.get(`/valet/status?plate=${plate}`),
};

// ─────────────────────────────────────────────────────────────────────────────
// Health check — useful to verify API is reachable on startup
// ─────────────────────────────────────────────────────────────────────────────
export const health = {
  check: () => api.get('/health'),
};

export default api;
