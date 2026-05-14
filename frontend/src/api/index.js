import axios from 'axios';

const API = axios.create({
  baseURL: 'http://localhost:8000',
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

export const getServicePerformance = () =>
  API.get('/api/services/performance');

// ── STATS ──────────────────────────────────────────

export const getTimeline = (days = 7) =>
  API.get('/api/stats/timeline', { params: { days } });

export const getResponseTimes = () =>
  API.get('/api/stats/response_times');

// ── MAP ────────────────────────────────────────────

export const getActiveIncidentsMap = () =>
  API.get('/api/map/active');