import axios from 'axios';

const API = axios.create({
  baseURL: process.env.REACT_APP_API_URL || 'http://localhost:8000',
  withCredentials: true,
});

// ── INCIDENTS ──────────────────────────────────────

export const getOverviewStats = () =>
  API.get('/api/stats/overview');

export const getRecentIncidents = (status = '') =>
  API.get('/api/incidents/recent', { params: { status } });

export const getIncidentById = (id) =>
  API.get(`/api/incidents/${id}`);

export const createReport = (reportData) =>
  API.post('/api/report', reportData);

// ── SERVICES ───────────────────────────────────────

export const getServiceAvailability = () =>
  API.get('/api/services/availability');

export const getServicesByIds = (ids) =>
  API.post('/api/services/by-ids', { ids });

export const getServicePerformance = () =>
  API.get('/api/services/performance');

export const getAllServices = () =>
  API.get('/api/services/all');

// ── STATS ──────────────────────────────────────────

export const getTimeline = (days = 7) =>
  API.get('/api/stats/timeline', { params: { days } });

export const getResponseTimes = () =>
  API.get('/api/stats/response_times');

// ── MAP ────────────────────────────────────────────

export const getActiveIncidentsMap = () =>
  API.get('/api/map/active');

// ── AUTH ───────────────────────────────────────────
export const getMe = () =>
  API.get('/auth/me', { withCredentials: true });

export const register = (full_name, phone) =>
  API.post('/auth/register', { full_name, phone });

export const login = (phone) =>
  API.post('/auth/login', { phone });

export const verifyOtp = (phone, code) =>
  API.post('/auth/verify-otp', { phone, code }, { withCredentials: true });

export const logout = () =>
  API.post('/auth/logout', {}, { withCredentials: true });
