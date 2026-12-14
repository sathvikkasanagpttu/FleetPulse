import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api";

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("fp_access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (resp) => resp,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      const refresh = localStorage.getItem("fp_refresh_token");
      if (refresh) {
        try {
          const res = await axios.post(`${API_BASE_URL}/auth/refresh/`, { refresh });
          const newAccess = res.data.access;
          localStorage.setItem("fp_access_token", newAccess);
          originalRequest.headers.Authorization = `Bearer ${newAccess}`;
          return api(originalRequest);
        } catch {
          localStorage.removeItem("fp_access_token");
          localStorage.removeItem("fp_refresh_token");
          localStorage.removeItem("fp_user");
          window.location.href = "/login";
        }
      }
    }
    return Promise.reject(error);
  }
);

export const getWsUrl = () => {
  const token = localStorage.getItem("fp_access_token") || "";
  const envWs = import.meta.env.VITE_WS_BASE_URL;
  if (envWs) {
    return `${envWs.replace(/\/$/, "")}/tracking/?token=${encodeURIComponent(token)}`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/tracking/?token=${encodeURIComponent(token)}`;
};

export default api;
