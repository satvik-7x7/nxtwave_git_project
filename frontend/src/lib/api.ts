import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from "axios";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const api: AxiosInstance = axios.create({
  baseURL: API_BASE,
  withCredentials: true, // Send httpOnly cookies
});

// Auto-refresh on 401
let isRefreshing = false;
let refreshWaiters: Array<(success: boolean) => void> = [];

function queueRefresh(): Promise<boolean> {
  return new Promise((resolve) => refreshWaiters.push(resolve));
}

function notifyRefreshWaiters(success: boolean) {
  refreshWaiters.forEach((w) => w(success));
  refreshWaiters = [];
}

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean };

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !originalRequest.url?.includes("/api/auth/login") &&
      !originalRequest.url?.includes("/api/auth/signup") &&
      !originalRequest.url?.includes("/api/auth/refresh")
    ) {
      originalRequest._retry = true;

      if (isRefreshing) {
        const ok = await queueRefresh();
        if (ok) return api(originalRequest);
        return Promise.reject(error);
      }

      isRefreshing = true;
      try {
        await axios.post(`${API_BASE}/api/auth/refresh`, {}, { withCredentials: true });
        isRefreshing = false;
        notifyRefreshWaiters(true);
        return api(originalRequest);
      } catch (refreshError) {
        isRefreshing = false;
        notifyRefreshWaiters(false);
        if (typeof window !== "undefined") {
          window.location.href = "/signin";
        }
        return Promise.reject(refreshError);
      }
    }

    return Promise.reject(error);
  }
);

// Auth
export const signup = (data: { username: string; email?: string; password: string; role: string }) =>
  api.post("/api/auth/signup", data);

export const login = (data: { username: string; password: string }) =>
  api.post("/api/auth/login", data);

export const logout = () => api.post("/api/auth/logout");

export const getMe = () => api.get("/api/auth/me");

// Policies
export const uploadPolicy = (file: File) => {
  const fd = new FormData();
  fd.append("file", file);
  return api.post("/api/policy/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
};

export const listPolicies = () => api.get("/api/policy/list");
export const deletePolicy = (id: string) => api.delete(`/api/policy/${id}`);
export const queryPolicy = (id: string, question: string, top_k = 5) =>
  api.post(`/api/policy/${id}/query`, { question, top_k });
export const policyHistory = (id: string) => api.get(`/api/policy/${id}/history`);

// Claims
export const fileClaim = (data: any) => api.post("/api/claims/file", data);
export const listClaims = () => api.get("/api/claims/list");
export const getClaim = (id: string) => api.get(`/api/claims/${id}`);
export const addClaimMessage = (id: string, content: string) =>
  api.post(`/api/claims/${id}/message`, { content });

// Adjuster
export const getAdjusterQueue = (status?: string) =>
  api.get("/api/adjuster/queue", { params: status ? { status } : {} });
export const getAdjusterClaim = (id: string) => api.get(`/api/adjuster/claim/${id}`);
export const submitDecision = (id: string, data: { decision: string; notes?: string; settlement_amount?: number }) =>
  api.post(`/api/adjuster/claim/${id}/decision`, data);
export const getAdjusterStats = () => api.get("/api/adjuster/stats");

export default api;
