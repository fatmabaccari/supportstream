import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api/v1",
  timeout: 10000,
});
export const resolveAlert = (id) =>
  api.post(`/alerts/${encodeURIComponent(id)}/resolve`).then((r) => r.data);
export const getStats = () => api.get("/stats/").then((r) => r.data);
export const getMetrics = (limit = 60) =>
  api.get("/metrics/", { params: { limit } }).then((r) => r.data.items);
export const getAlerts = (limit = 20) =>
  api.get("/alerts/", { params: { limit } }).then((r) => r.data.items);
export const getTickets = (params) =>
  api.get("/tickets/", { params }).then((r) => r.data);

// The RAG call can take several seconds (LLM retries), so a longer timeout.
export const askRag = (question) =>
  api.post("/rag/ask", { question }, { timeout: 90000 }).then((r) => r.data);

export default api;