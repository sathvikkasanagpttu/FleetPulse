import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import api, { getWsUrl } from "../services/api";

/**
 * Real-time WebSocket + REST hydration hook for FleetPulse Live Tracking.
 * Supports automatic exponential-backoff reconnection and sub-second telemetry updates.
 */
export function useFleetSocket() {
  const [vehicles, setVehicles] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [geofences, setGeofences] = useState([]);
  const [trails, setTrails] = useState({});
  const [simulator, setSimulator] = useState({ running: false, tick_count: 0, interval_seconds: 2 });
  const [wsStatus, setWsStatus] = useState("connecting"); // "connected" | "connecting" | "reconnecting" | "disconnected"
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null);

  const wsRef = useRef(null);
  const reconnectTimer = useRef(null);
  const pingTimer = useRef(null);
  const retryAttempt = useRef(0);

  const fetchInitialSnapshot = useCallback(async () => {
    try {
      const [liveRes, alertsRes] = await Promise.all([
        api.get("/tracking/live/"),
        api.get("/tracking/alerts/"),
      ]);
      const vList = liveRes.data.vehicles || [];
      setVehicles(vList);
      setGeofences(liveRes.data.geofences || []);
      if (liveRes.data.simulator) setSimulator(liveRes.data.simulator);

      const alertList = alertsRes.data.results || alertsRes.data || liveRes.data.alerts || [];
      setAlerts(alertList);
      setLastUpdatedAt(new Date().toISOString());

      setTrails((prev) => {
        const next = { ...prev };
        vList.forEach((v) => {
          if (v.latitude != null && v.longitude != null) {
            const arr = next[v.id] || [];
            const last = arr[arr.length - 1];
            if (!last || last[0] !== v.latitude || last[1] !== v.longitude) {
              next[v.id] = [...arr.slice(-35), [v.latitude, v.longitude]];
            }
          }
        });
        return next;
      });
    } catch {
      // Handled gracefully if offline
    }
  }, []);

  useEffect(() => {
    fetchInitialSnapshot();
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      setWsStatus(retryAttempt.current > 0 ? "reconnecting" : "connecting");

      try {
        const ws = new WebSocket(getWsUrl());
        wsRef.current = ws;

        ws.onopen = () => {
          if (unmounted) return;
          retryAttempt.current = 0;
          setWsStatus("connected");
          clearInterval(pingTimer.current);
          pingTimer.current = setInterval(() => {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({ action: "ping" }));
            }
          }, 25000);
        };

        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data);
            const msgType = msg.type || msg.event;

            if (msgType === "initial_snapshot") {
              if (msg.vehicles) setVehicles(msg.vehicles);
              if (msg.alerts) setAlerts(msg.alerts);
              if (msg.simulator) setSimulator(msg.simulator);
              setLastUpdatedAt(new Date().toISOString());
            } else if ((msgType === "location_update" || msgType === "telemetry_update") && msg.vehicle) {
              const uv = msg.vehicle;
              setVehicles((prev) => {
                const idx = prev.findIndex((p) => p.id === uv.id);
                if (idx === -1) return [...prev, uv];
                const next = [...prev];
                next[idx] = { ...next[idx], ...uv };
                return next;
              });
              if (uv.latitude != null && uv.longitude != null) {
                setTrails((prev) => {
                  const arr = prev[uv.id] || [];
                  return { ...prev, [uv.id]: [...arr.slice(-40), [uv.latitude, uv.longitude]] };
                });
              }
              if (Array.isArray(msg.alerts) && msg.alerts.length > 0) {
                setAlerts((prev) => {
                  const existingIds = new Set(prev.map((a) => a.id));
                  const fresh = msg.alerts.filter((a) => !existingIds.has(a.id));
                  return [...fresh, ...prev].slice(0, 40);
                });
              }
              setLastUpdatedAt(new Date().toISOString());
            } else if (msgType === "new_alert" && msg.alert) {
              setAlerts((prev) => {
                if (prev.some((a) => a.id === msg.alert.id)) return prev;
                return [msg.alert, ...prev].slice(0, 40);
              });
            } else if (msgType === "simulator_status" && msg.status) {
              setSimulator(msg.status);
            }
          } catch {
            // ignore non-JSON frame
          }
        };

        ws.onclose = () => {
          clearInterval(pingTimer.current);
          if (unmounted) return;
          setWsStatus("reconnecting");
          const delay = Math.min(15000, 1000 * Math.pow(2, retryAttempt.current));
          retryAttempt.current += 1;
          reconnectTimer.current = setTimeout(connect, delay);
        };

        ws.onerror = () => {
          ws.close();
        };
      } catch {
        setWsStatus("disconnected");
      }
    };

    connect();

    return () => {
      unmounted = true;
      clearTimeout(reconnectTimer.current);
      clearInterval(pingTimer.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, [fetchInitialSnapshot]);

  const counts = useMemo(() => {
    let moving = 0;
    let idle = 0;
    let stopped = 0;
    vehicles.forEach((v) => {
      const ts = v.telemetry_status || (v.status === "ACTIVE" ? "MOVING" : v.status === "IDLE" ? "IDLE" : "STOPPED");
      if (ts === "MOVING") moving += 1;
      else if (ts === "IDLE") idle += 1;
      else stopped += 1;
    });
    return {
      moving,
      idle,
      stopped,
      total: vehicles.length,
    };
  }, [vehicles]);

  const startSimulator = async (intervalSeconds = 2) => {
    const res = await api.post("/tracking/simulator/start/", { interval_seconds: intervalSeconds });
    setSimulator(res.data);
  };

  const stopSimulator = async () => {
    const res = await api.post("/tracking/simulator/stop/");
    setSimulator(res.data);
  };

  const stepSimulator = async () => {
    const res = await api.post("/tracking/simulator/step/");
    if (res.data.simulator) setSimulator(res.data.simulator);
    await fetchInitialSnapshot();
  };

  const resolveAlert = async (alertId) => {
    await api.post(`/tracking/alerts/${alertId}/resolve/`);
    setAlerts((prev) => prev.filter((a) => a.id !== alertId));
  };

  return {
    vehicles,
    counts,
    alerts,
    geofences,
    trails,
    simulator,
    wsStatus,
    wsConnected: wsStatus === "connected",
    lastUpdatedAt,
    refresh: fetchInitialSnapshot,
    startSimulator,
    stopSimulator,
    stepSimulator,
    resolveAlert,
  };
}
