import type {
  AuthUserResponse,
  Coordinates,
  DashboardResponse,
  DeliveryProposal,
  DeliveryStatus,
  DemandWeights,
  DraftNoticeResponse,
  GCPStatusResponse,
  GeocodedLocation,
  IncidentDocumentRecord,
  IncidentLifecycleStatus,
  SupplyBundle,
  TranslateResponse,
  UserRole,
  WeatherObservation,
} from "../types/api";

let activeDevRole: UserRole = "controller";

export function setActiveDevRole(role: UserRole): void {
  activeDevRole = role;
}

export function getActiveDevRole(): UserRole {
  return activeDevRole;
}

async function apiRequest<T>(url: string, options?: RequestInit): Promise<T> {
  const isFormData = typeof FormData !== "undefined" && options?.body instanceof FormData;
  const headers: Record<string, string> = {
    "X-Dev-Role": activeDevRole,
    ...((options?.headers as Record<string, string> | undefined) ?? {}),
  };
  if (!isFormData && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let detail = `Request failed with HTTP ${response.status}`;
    try {
      const errBody = await response.json();
      if (errBody?.detail) {
        detail = String(errBody.detail);
      }
    } catch {
      // keep HTTP message
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export const apiClient = {
  getDashboard: (signal?: AbortSignal) =>
    apiRequest<DashboardResponse>("/api/dashboard", { signal }),

  getAuthMe: () => apiRequest<AuthUserResponse>("/api/auth/me"),

  getGcpStatus: () => apiRequest<GCPStatusResponse>("/api/gcp/status"),

  translateNotice: (payload: {
    text: string;
    target_language: "en" | "te" | "hi";
    source_language?: "en" | "te" | "hi";
  }) =>
    apiRequest<TranslateResponse>("/api/translate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  draftReliefNotice: (payload: {
    community_name: string;
    supplies_summary: string;
    eta_minutes: number;
  }) =>
    apiRequest<DraftNoticeResponse>("/api/briefing/draft-notice", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listDocuments: (incidentId?: string) =>
    apiRequest<{ documents: IncidentDocumentRecord[] }>(
      incidentId ? `/api/documents?incident_id=${encodeURIComponent(incidentId)}` : "/api/documents"
    ),

  uploadDocument: (incidentId: string, file: File) => {
    const formData = new FormData();
    formData.append("incident_id", incidentId);
    formData.append("file", file);
    return apiRequest<IncidentDocumentRecord>("/api/documents", {
      method: "POST",
      body: formData,
    });
  },

  getDocumentDownloadUrl: (documentId: string) =>
    `/api/documents/${encodeURIComponent(documentId)}/download`,

  searchLocations: (query: string, limit = 5) =>
    apiRequest<{ query: string; results: GeocodedLocation[]; error: string | null }>(
      `/api/geocode?q=${encodeURIComponent(query)}&limit=${limit}`
    ),

  switchScenario: (scenarioId: string) =>
    apiRequest<DashboardResponse>("/api/scenarios/switch", {
      method: "POST",
      body: JSON.stringify({ scenario_id: scenarioId }),
    }),

  runSimulation: (payload?: { weights?: DemandWeights; refresh_weather?: boolean }) =>
    apiRequest<DashboardResponse>("/api/simulation/run", {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    }),

  resetScenario: () =>
    apiRequest<DashboardResponse>("/api/simulation/reset", {
      method: "POST",
    }),

  refreshWeather: () =>
    apiRequest<{ observations: WeatherObservation[]; cached_ttl_seconds: number }>(
      "/api/weather?refresh=true"
    ),

  createIncident: (payload: {
    title: string;
    incident_type: string;
    location_name: string;
    region: string;
    country: string;
    coordinates: Coordinates;
    severity_score: number;
    affected_population: number;
    notes: string;
  }) =>
    apiRequest<DashboardResponse>("/api/incidents", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateIncident: (
    incidentId: string,
    payload: {
      severity_score?: number;
      affected_population?: number;
      status?: IncidentLifecycleStatus;
    }
  ) =>
    apiRequest<DashboardResponse>(`/api/incidents/${encodeURIComponent(incidentId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  createCommunity: (payload: {
    incident_id: string;
    name: string;
    district: string;
    coordinates: Coordinates;
    population: number;
    severity_score: number;
    vulnerability_index: number;
  }) =>
    apiRequest<DashboardResponse>("/api/communities", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  createWarehouse: (payload: {
    name: string;
    region: string;
    country: string;
    coordinates: Coordinates;
    initial_stock: SupplyBundle;
  }) =>
    apiRequest<DashboardResponse>("/api/warehouses", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateWarehouseStock: (warehouseId: string, stock: SupplyBundle) =>
    apiRequest<DashboardResponse>(`/api/warehouses/${encodeURIComponent(warehouseId)}/stock`, {
      method: "PUT",
      body: JSON.stringify(stock),
    }),

  createVehicle: (payload: {
    callsign: string;
    vehicle_type: string;
    driver_name: string;
    home_warehouse_id: string;
    capacity_kg: number;
  }) =>
    apiRequest<DashboardResponse>("/api/vehicles", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  toggleRoadClosure: (hazardId: string, active?: boolean) =>
    apiRequest<DashboardResponse>("/api/simulation/scenario", {
      method: "POST",
      body: JSON.stringify({
        action: "toggle_road_closure",
        target_id: hazardId,
        active,
      }),
    }),

  addRoadClosure: (name: string, coordinates: Coordinates, radius_km: number, reason: string) =>
    apiRequest<DashboardResponse>("/api/simulation/scenario", {
      method: "POST",
      body: JSON.stringify({
        action: "add_road_closure",
        name,
        coordinates,
        radius_km,
        reason,
      }),
    }),

  toggleVehicleBreakdown: (vehicleId: string, reason?: string) =>
    apiRequest<DashboardResponse>("/api/simulation/scenario", {
      method: "POST",
      body: JSON.stringify({
        action: "toggle_vehicle_breakdown",
        target_id: vehicleId,
        reason,
      }),
    }),

  updateWeights: (weights: DemandWeights) =>
    apiRequest<DashboardResponse>("/api/simulation/scenario", {
      method: "POST",
      body: JSON.stringify({
        action: "update_weights",
        weights,
      }),
    }),

  approveDelivery: (deliveryId: string, reason?: string) =>
    apiRequest<DeliveryProposal>(`/api/deliveries/${encodeURIComponent(deliveryId)}/approve`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),

  rejectDelivery: (deliveryId: string, reason?: string) =>
    apiRequest<DeliveryProposal>(`/api/deliveries/${encodeURIComponent(deliveryId)}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),

  updateDeliveryStatus: (deliveryId: string, status: DeliveryStatus, note?: string) =>
    apiRequest<DeliveryProposal>(`/api/deliveries/${encodeURIComponent(deliveryId)}/status`, {
      method: "POST",
      body: JSON.stringify({ status, note }),
    }),
};
