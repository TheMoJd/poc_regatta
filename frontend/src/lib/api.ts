import axios from "axios";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const api = axios.create({
  baseURL: API_URL,
  headers: { "Content-Type": "application/json" },
});

// Intercepteur : injecte le token JWT dans chaque requête
api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// Intercepteur : refresh automatique si 401
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      const refreshToken = localStorage.getItem("refresh_token");
      if (refreshToken) {
        try {
          const res = await axios.post(`${API_URL}/api/auth/refresh`, {
            refresh_token: refreshToken,
          });
          const { access_token, refresh_token } = res.data;
          localStorage.setItem("access_token", access_token);
          localStorage.setItem("refresh_token", refresh_token);
          originalRequest.headers.Authorization = `Bearer ${access_token}`;
          return api(originalRequest);
        } catch {
          localStorage.removeItem("access_token");
          localStorage.removeItem("refresh_token");
          window.location.href = "/login";
        }
      }
    }
    return Promise.reject(error);
  }
);

// ── Auth ──

export async function register(data: {
  email: string;
  password: string;
  full_name: string;
  organization_name: string;
}) {
  const res = await api.post("/api/auth/register", data);
  return res.data;
}

export async function login(email: string, password: string) {
  // OAuth2PasswordRequestForm attend du form-data avec "username" (pas "email")
  const formData = new URLSearchParams();
  formData.append("username", email);
  formData.append("password", password);
  const res = await api.post("/api/auth/login", formData, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  const { access_token, refresh_token } = res.data;
  localStorage.setItem("access_token", access_token);
  localStorage.setItem("refresh_token", refresh_token);
  return res.data;
}

export async function getMe() {
  const res = await api.get("/api/auth/me");
  return res.data;
}

export function logout() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  window.location.href = "/login";
}

// ── Documents ──

export async function uploadDocument(file: File) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await api.post("/api/documents/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function getDocuments(page = 1, pageSize = 20) {
  const res = await api.get("/api/documents", {
    params: { page, page_size: pageSize },
  });
  return res.data;
}

export async function getDocument(id: string) {
  const res = await api.get(`/api/documents/${id}`);
  return res.data;
}

export async function deleteDocument(id: string) {
  await api.delete(`/api/documents/${id}`);
}

export async function getDocumentDownloadUrl(id: string) {
  const res = await api.get(`/api/documents/${id}/download`);
  return res.data;
}

// ── Audits ──

export async function startAudit(documentId: string) {
  const res = await api.post(`/api/documents/${documentId}/audit`);
  return res.data;
}

export async function getAuditProgress(auditId: string) {
  const res = await api.get(`/api/audits/${auditId}/progress`);
  return res.data;
}

export async function getAudit(auditId: string) {
  const res = await api.get(`/api/audits/${auditId}`);
  return res.data;
}

export async function getAuditReport(auditId: string) {
  const res = await api.get(`/api/audits/${auditId}/report`);
  return res.data;
}

export async function getAuditPdfUrl(auditId: string) {
  const res = await api.get(`/api/audits/${auditId}/pdf`);
  return res.data;
}

export async function getAudits(page = 1, pageSize = 20) {
  const res = await api.get("/api/audits", {
    params: { page, page_size: pageSize },
  });
  return res.data;
}
