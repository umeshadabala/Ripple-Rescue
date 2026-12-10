import type {
  Coordinates,
  DashboardResponse,
  DeliveryProposal,
  DeliveryStatus,
  DemandWeights,
  WeatherObservation,
} from "../types/api";

async function apiRequest<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers ?? {}),
    },
    ...options,
  });

  if (!response.ok) {
    let detail = `Request failed with HTTP ${response.status}`;
    try {
      const errBody = await response.json();
      if (errBody?.detail) {
        detail = String(errBody.detail);
      }
    } catch {
      // keep default HTTP message
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export const apiClient = {
  getDashboard: () => apiRequest<DashboardResponse>("/api/dashboard"),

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

  approveDelivery: (deliveryId: string) =>
    apiRequest<DeliveryProposal>(`/api/deliveries/${encodeURIComponent(deliveryId)}/approve`, {
      method: "POST",
    }),

  updateDeliveryStatus: (deliveryId: string, status: DeliveryStatus) =>
    apiRequest<DeliveryProposal>(`/api/deliveries/${encodeURIComponent(deliveryId)}/status`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),
};
