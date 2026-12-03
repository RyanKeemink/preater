export type Site = {
  id: number;
  clientName: string;
  address: string;
  latitude: number;
  longitude: number;
  roofAreaM2: number | null;
  peakKwp: number;
};

export type SiteInput = Omit<Site, "id">;

export type ApiError = Error & {
  fieldErrors?: Record<string, string>;
};

export type ProductionEstimate = {
  yearlyKwh: number;
  monthlyKwh: { month: number; kwh: number }[];
};

export type BatteryEstimate = {
  productionKwh: number;
  consumptionKwh: number;
  batteryAddsKwh: number;
  withoutBattery: BatterySummary;
  withBattery: BatterySummary;
};

export type BatterySummary = {
  selfUsedKwh: number;
  directSolarUsedKwh: number;
  batteryChargedKwh: number;
  batteryDischargedKwh: number;
  selfConsumptionPercent: number;
  selfSufficiencyPercent: number;
  gridImportKwh: number;
  gridExportKwh: number;
};

let csrfToken = sessionStorage.getItem("solar_csrf_token");

export function setCsrfToken(token: string | null) {
  csrfToken = token;
  if (token) {
    sessionStorage.setItem("solar_csrf_token", token);
  } else {
    sessionStorage.removeItem("solar_csrf_token");
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (csrfToken && init.method && init.method !== "GET") {
    headers.set("X-CSRF-Token", csrfToken);
  }
  const response = await fetch(path, {
    ...init,
    headers,
    credentials: "same-origin",
  });
  if (response.status === 204) return undefined as T;
  const body: unknown = await response.json().catch(() => ({}));
  if (!response.ok) {
    const data =
      typeof body === "object" && body !== null
        ? (body as {
            message?: unknown;
            detail?: unknown;
            fieldErrors?: Record<string, string>;
          })
        : {};
    const message =
      typeof data.message === "string"
        ? data.message
        : typeof data.detail === "string"
          ? data.detail
          : "The request could not be completed";
    const error = new Error(message) as ApiError;
    error.fieldErrors = data.fieldErrors;
    throw error;
  }
  return body as T;
}

export const api = {
  me: () => request<{ email: string }>("/api/me"),
  authenticate: (path: "/api/login" | "/api/register", email: string, password: string) =>
    request<{ email: string; csrfToken: string }>(path, {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request<void>("/api/logout", { method: "POST" }),
  listSites: () => request<Site[]>("/api/sites"),
  getSite: (id: number) => request<Site>(`/api/sites/${id}`),
  createSite: (input: SiteInput) =>
    request<Site>("/api/sites", { method: "POST", body: JSON.stringify(input) }),
  updateSite: (id: number, input: SiteInput) =>
    request<Site>(`/api/sites/${id}`, { method: "PUT", body: JSON.stringify(input) }),
  deleteSite: (id: number) => request<void>(`/api/sites/${id}`, { method: "DELETE" }),
  production: (id: number) =>
    request<ProductionEstimate>(`/api/sites/${id}/production`),
  battery: (id: number, capacityKwh: number, annualUseKwh: number) => {
    const query = new URLSearchParams({
      capacityKwh: String(capacityKwh),
      annualUseKwh: String(annualUseKwh),
    });
    return request<BatteryEstimate>(`/api/sites/${id}/battery?${query}`);
  },
};
