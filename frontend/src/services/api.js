import { Capacitor } from "@capacitor/core";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");

function getCitizenToken() {
  return localStorage.getItem("ss_citizen_token") || sessionStorage.getItem("ss_guest_token") || "";
}

function getAdminToken() {
  return sessionStorage.getItem("ss_admin_token") || "";
}

async function request(path, options = {}, { useAdmin = false, isFormData = false } = {}) {
  if (Capacitor.isNativePlatform() && !API_BASE) {
    throw new Error("Backend URL is not configured for this app. Set VITE_API_BASE_URL and rebuild.");
  }

  const headers = { ...(options.headers || {}) };
  const token = useAdmin ? getAdminToken() : getCitizenToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (!isFormData && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Unable to reach the SchemeSaathi backend. Check the server and VITE_API_BASE_URL.");
  }

  let data = {};
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      data = {};
    }
  }
  if (!response.ok) {
    const err = new Error(data.error || `Request failed (${response.status})`);
    err.status = response.status;
    err.data = data;
    throw err;
  }
  return data;
}

export const api = {
  // Auth & Guest
  createGuestSession: (language = "en") =>
    request("/api/auth/guest", { method: "POST", body: JSON.stringify({ language }) }),
  requestOtp: (mobileNumber) =>
    request("/api/auth/otp/request", { method: "POST", body: JSON.stringify({ mobile_number: mobileNumber }) }),
  verifyOtp: (payload) =>
    request("/api/auth/otp/verify", { method: "POST", body: JSON.stringify(payload) }),
  logout: () => request("/api/auth/logout", { method: "POST" }),
  deleteAccount: () => request("/api/auth/account", { method: "DELETE" }),

  // Profile & Sample cases
  getProfile: (masked = false) => request(`/api/profile?masked=${masked}`),
  updateProfile: (payload) => request("/api/profile", { method: "PUT", body: JSON.stringify(payload) }),
  confirmProfile: (payload = {}) =>
    request("/api/profile/confirm", { method: "POST", body: JSON.stringify(payload) }),
  clearProfile: () => request("/api/profile", { method: "DELETE" }),
  listSampleCases: () => request("/api/profile/sample-cases"),
  loadSampleCase: (caseId) => request(`/api/profile/load-sample/${caseId}`, { method: "POST" }),

  // AI & Voice
  detectLanguage: (text, fallback = "en") =>
    request("/api/ai/detect-language", { method: "POST", body: JSON.stringify({ text, fallback }) }),
  startVoiceRegistration: (language, sessionKey) =>
    request("/api/ai/registration/start", {
      method: "POST",
      body: JSON.stringify({ language, session_key: sessionKey }),
    }),
  sendChat: (payload) => request("/api/ai/chat", { method: "POST", body: JSON.stringify(payload) }),
  getReadback: (language) => request(`/api/ai/readback?language=${language}`),
  scamCheck: (content, language = "en") =>
    request("/api/ai/scam-check", { method: "POST", body: JSON.stringify({ content, language }) }),

  // Schemes & Deadlines
  listSchemes: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/schemes?${qs}`);
  },
  getSchemeDetail: (id, language = "en") => request(`/api/schemes/${id}?language=${language}`),
  getDeadlines: (language = "en") => request(`/api/schemes/deadlines?language=${language}`),

  // Eligibility
  evaluateEligibility: (language = "en") => request(`/api/eligibility/evaluate?language=${language}`),
  getGapAnalysis: (schemeId, language = "en") => request(`/api/eligibility/gap/${schemeId}?language=${language}`),

  // Documents
  listDocuments: () => request("/api/documents"),
  uploadDocument: (formData, onProgress = null) => {
    if (!onProgress) {
      return request("/api/documents/upload", { method: "POST", body: formData }, { isFormData: true });
    }
    if (Capacitor.isNativePlatform() && !API_BASE) {
      return Promise.reject(new Error("Backend URL is not configured for this app. Set VITE_API_BASE_URL and rebuild."));
    }
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE}/api/documents/upload`);
      const token = getCitizenToken();
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };
      xhr.onload = () => {
        let data = {};
        try {
          data = JSON.parse(xhr.responseText || "{}");
        } catch {
          data = {};
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          onProgress(100);
          resolve(data);
        } else {
          const err = new Error(data.error || `Upload failed (${xhr.status})`);
          err.status = xhr.status;
          err.data = data;
          reject(err);
        }
      };
      xhr.onerror = () => reject(new Error("Network error while uploading document."));
      xhr.send(formData);
    });
  },
  updateDocumentFields: (id, payload) =>
    request(`/api/documents/${id}`, { method: "PUT", body: JSON.stringify(payload) }),
  applyDocumentToProfile: (id) =>
    request(`/api/documents/${id}/apply-to-profile`, { method: "POST" }),
  fetchDocumentPreviewUrl: async (id) => {
    const token = getCitizenToken();
    const res = await fetch(`${API_BASE}/api/documents/${id}/file`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error("Unable to load document preview.");
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },
  markDocumentReviewed: (id) => request(`/api/documents/${id}/manual-review`, { method: "POST" }),
  deleteDocument: (id) => request(`/api/documents/${id}`, { method: "DELETE" }),
  getSchemeChecklist: (schemeId, language = "en") =>
    request(`/api/documents/checklist/${schemeId}?language=${language}`),
  updateChecklistStatus: (schemeId, docId, status) =>
    request(`/api/documents/checklist/${schemeId}/${docId}`, {
      method: "PUT",
      body: JSON.stringify({ status }),
    }),

  // Family
  listFamily: () => request("/api/family"),
  addFamilyMember: (payload) => request("/api/family", { method: "POST", body: JSON.stringify(payload) }),
  deleteFamilyMember: (id) => request(`/api/family/${id}`, { method: "DELETE" }),
  getFamilyRecommendations: (id) => request(`/api/family/${id}/recommendations`),

  // Tracker & Saved
  getTracker: (language = "en") => request(`/api/tracker?language=${language}`),
  updateJourney: (schemeId, payload) =>
    request(`/api/tracker/${schemeId}`, { method: "PUT", body: JSON.stringify(payload) }),
  saveScheme: (schemeId) => request(`/api/tracker/save/${schemeId}`, { method: "POST" }),
  unsaveScheme: (schemeId) => request(`/api/tracker/save/${schemeId}`, { method: "DELETE" }),

  // Admin
  adminLogin: (username, password) =>
    request("/api/admin/login", { method: "POST", body: JSON.stringify({ username, password }) }, { useAdmin: true }),
  adminDashboard: () => request("/api/admin/dashboard", {}, { useAdmin: true }),
  adminListSchemes: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/admin/schemes?${qs}`, {}, { useAdmin: true });
  },
  adminCreateScheme: (payload) =>
    request("/api/admin/schemes", { method: "POST", body: JSON.stringify(payload) }, { useAdmin: true }),
  adminUpdateScheme: (id, payload) =>
    request(`/api/admin/schemes/${id}`, { method: "PUT", body: JSON.stringify(payload) }, { useAdmin: true }),
  adminVerifyScheme: (id, decision, notes = "") =>
    request(
      `/api/admin/schemes/${id}/verify`,
      { method: "POST", body: JSON.stringify({ decision, verification_notes: notes }) },
      { useAdmin: true }
    ),
  adminToggleSchemeStatus: (id, currentStatus) =>
    request(
      `/api/admin/schemes/${id}/status`,
      { method: "POST", body: JSON.stringify({ current_status: currentStatus }) },
      { useAdmin: true }
    ),
  adminDeleteScheme: (id) => request(`/api/admin/schemes/${id}`, { method: "DELETE" }, { useAdmin: true }),
  adminSchemeVersions: (id) => request(`/api/admin/schemes/${id}/versions`, {}, { useAdmin: true }),
  adminAddSource: (id, payload) =>
    request(`/api/admin/schemes/${id}/sources`, { method: "POST", body: JSON.stringify(payload) }, { useAdmin: true }),
  adminUpdateSource: (srcId, payload) =>
    request(`/api/admin/sources/${srcId}`, { method: "PUT", body: JSON.stringify(payload) }, { useAdmin: true }),
  adminListUsers: () => request("/api/admin/users", {}, { useAdmin: true }),
  adminToggleUser: (id) => request(`/api/admin/users/${id}/toggle`, { method: "PUT" }, { useAdmin: true }),
  adminAuditLogs: () => request("/api/admin/audit-logs", {}, { useAdmin: true }),
};
