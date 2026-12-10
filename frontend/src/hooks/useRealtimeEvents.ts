import { useEffect, useRef, useState } from "react";
import type { RealtimeEvent } from "../types/api";

export type WsConnectionState = "connected" | "reconnecting" | "offline";

const DOMAIN_SYNC_EVENTS = new Set([
  "orchestration.completed",
  "scenario.switched",
  "scenario.reset",
  "incident.created",
  "incident.updated",
  "weather.updated",
  "inventory.updated",
  "fleet.updated",
  "routes.recalculated",
  "delivery.approved",
  "delivery.rejected",
  "delivery.status_changed",
]);

export function useRealtimeEvents(onDomainUpdate: (event: RealtimeEvent) => void) {
  const [connectionState, setConnectionState] = useState<WsConnectionState>("reconnecting");
  const [recentEvents, setRecentEvents] = useState<RealtimeEvent[]>([]);
  const [liveAgentBanner, setLiveAgentBanner] = useState<string | null>(null);
  const seenIdsRef = useRef<Set<string>>(new Set());
  const callbackRef = useRef(onDomainUpdate);
  callbackRef.current = onDomainUpdate;

  useEffect(() => {
    if (typeof WebSocket === "undefined") {
      setConnectionState("offline");
      return;
    }

    let closedByCleanup = false;
    let socket: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let attempt = 0;

    const connect = () => {
      if (closedByCleanup) return;
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${proto}//${window.location.host}/api/ws`;
      try {
        socket = new WebSocket(wsUrl);
      } catch {
        setConnectionState("offline");
        return;
      }

      socket.onopen = () => {
        attempt = 0;
        setConnectionState("connected");
      };

      socket.onmessage = (msg) => {
        try {
          const parsed = JSON.parse(String(msg.data)) as RealtimeEvent;
          if (!parsed.event_type) return;

          if (parsed.event_type === "heartbeat" || parsed.event_type === "connection.established") {
            return;
          }

          // Duplicate-event protection via event_id
          if (seenIdsRef.current.has(parsed.event_id)) {
            return;
          }
          seenIdsRef.current.add(parsed.event_id);
          if (seenIdsRef.current.size > 300) {
            const first = seenIdsRef.current.values().next().value;
            if (first) seenIdsRef.current.delete(first);
          }

          setRecentEvents((prev) => [parsed, ...prev].slice(0, 30));

          if (parsed.event_type === "agent.progress") {
            const name = String(parsed.payload.agent_name ?? "Agent");
            const st = String(parsed.payload.status ?? "");
            setLiveAgentBanner(`${name}: ${st}`);
          } else if (DOMAIN_SYNC_EVENTS.has(parsed.event_type)) {
            if (parsed.event_type === "orchestration.completed") {
              setLiveAgentBanner(null);
            }
            callbackRef.current(parsed);
          }
        } catch {
          // Ignore malformed frame
        }
      };

      socket.onclose = () => {
        if (closedByCleanup) return;
        setConnectionState("reconnecting");
        const delayMs = Math.min(10000, 1000 * Math.pow(2, attempt));
        attempt += 1;
        retryTimer = setTimeout(connect, delayMs);
      };

      socket.onerror = () => {
        socket?.close();
      };
    };

    connect();

    return () => {
      closedByCleanup = true;
      if (retryTimer) clearTimeout(retryTimer);
      socket?.close();
    };
  }, []);

  return {
    connectionState,
    recentEvents,
    liveAgentBanner,
  };
}
