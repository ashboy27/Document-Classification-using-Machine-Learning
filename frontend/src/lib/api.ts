const API_BASE = (import.meta.env.VITE_API_BASE as string) || "http://127.0.0.1:8000";

function getAuthHeaders(): HeadersInit {
  const creds = localStorage.getItem("auth_credentials");
  if (!creds) return {};
  return { Authorization: `Basic ${creds}` };
}

export function setAuthCredentials(username: string, password: string) {
  const encoded = btoa(`${username}:${password}`);
  localStorage.setItem("auth_credentials", encoded);
  localStorage.setItem("auth_username", username);
}

export function clearAuth() {
  localStorage.removeItem("auth_credentials");
  localStorage.removeItem("auth_username");
}

export function isAuthenticated(): boolean {
  return !!localStorage.getItem("auth_credentials");
}

export function getUsername(): string {
  return localStorage.getItem("auth_username") || "";
}

async function request(path: string, options: RequestInit = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...getAuthHeaders(),
      ...options.headers,
    },
  });
  if (res.status === 401) {
    clearAuth();
    window.location.href = "/login";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res.json();
}

// Auth
export async function registerUser(data: { username: string; email: string; password: string }) {
  const res = await fetch(`${API_BASE}/api/users/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

  if (res.status >= 500) {
    throw new Error("Server error. Please try again later.");
  }

  if (!res.ok) {
    // Try parse field errors returned by DRF serializer
    const text = await res.text();
    try {
      const payload = JSON.parse(text || "{}");
      if (payload && typeof payload === "object") {
        if (payload.username) throw new Error(payload.username.join(" "));
        if (payload.email) throw new Error(payload.email.join(" "));
        if (payload.password) throw new Error("Password invalid or too weak.");
        if (payload.detail) throw new Error("Registration failed. " + payload.detail);
      }
    } catch (e: any) {
      // If parsing failed with SyntaxError, ignore and fall back; rethrow other Errors we intentionally threw above
      if (e && e.name !== "SyntaxError") throw e;
    }
    throw new Error("Registration failed. Please check your input.");
  }

  return res.json();
}

export async function testLogin(username: string, password: string) {
  const encoded = btoa(`${username}:${password}`);
  const res = await fetch(`${API_BASE}/api/documents/`, {
    headers: { Authorization: `Basic ${encoded}` },
  });

  if (res.status >= 500) {
    throw new Error("Server error. Please try again later.");
  }

  if (res.status === 401) {
    throw new Error("Incorrect username or password.");
  }

  if (!res.ok) {
    throw new Error("Login failed. Please try again.");
  }

  return true;
}

// Documents
export async function uploadDocuments(files: File[]) {
  const formData = new FormData();
  files.forEach((f) => formData.append("files", f));
  return request("/api/documents/upload/", { method: "POST", body: formData });
}

export async function classifyDocuments(documentIds: number[]) {
  return request("/api/documents/classify/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_ids: documentIds }),
  });
}

export interface GetDocumentsParams {
  name?: string;
  page?: number;
  page_size?: number;
}

export interface PaginatedResponse<T> {
  count: number;
  next?: string | null;
  previous?: string | null;
  results: T[];
}

export interface ClassificationOption {
  id: number;
  name: string;
  description?: string | null;
}

export async function getDocuments(params: GetDocumentsParams = {}) {
  const query = new URLSearchParams();
  if (params.name) query.set("name", params.name);
  if (typeof params.page === "number") query.set("page", String(params.page));
  if (typeof params.page_size === "number") query.set("page_size", String(params.page_size));

  const qs = query.toString();
  return request(`/api/documents/${qs ? `?${qs}` : ""}`);
}

export async function saveClassifications(data: any) {
  return request("/api/documents/save-classifications/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

// Classifications
export async function getClassificationOptions(): Promise<ClassificationOption[]> {
  return request("/api/classification-options/");
}

export async function createClassificationOption(data: { name: string; description?: string }) {
  return request("/api/classification-options/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export async function getDocumentClassifications() {
  return request("/api/document-classifications/");
}

// Required Fields
export async function getRequiredFieldConfigs() {
  return request("/api/required-field-configs/");
}

export async function createRequiredFieldConfig(data: any) {
  return request("/api/required-field-configs/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export async function updateRequiredFieldConfig(id: number, data: any) {
  return request(`/api/required-field-configs/${id}/`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export async function deleteRequiredFieldConfig(id: number) {
  return request(`/api/required-field-configs/${id}/`, { method: "DELETE" });
}

// Search
export async function searchByText(text: string) {
  return request(`/api/search/by-text/?text=${encodeURIComponent(text)}`);
}

export async function searchByFace(file: File) {
  const formData = new FormData();
  formData.append("file", file);
  return request("/api/search/by-face/", { method: "POST", body: formData });
}

export function getFileUrl(filePath: string): string {
  if (filePath.startsWith("http")) return filePath;
  return `${API_BASE}/media/${filePath}`;
}
