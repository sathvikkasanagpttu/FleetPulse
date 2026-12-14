import { useCallback, useEffect, useRef, useState } from "react";
import api, { getWsUrl } from "../services/api";

export function useLiveTracking() {
  const [vehicles, setVehicles] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [geofences, setGeofences] = useState([]);
  const [simulator, setSimulator] = useState({ running: false, tick_count: 0, interval_seconds: 2 });
  const [wsConnected, setWsConnected] = useState(false);
  const [trails, setTrails] = useState({});
  const wsRef = useRef(null);
  const reconnectTimer = useRef(null);

  const fetchSnapshot = useCallback(async () => {
    try {
      const res = await api.get("/tracking/live/");
      setVehicles(res.data.vehicles || []);
      setAlerts(res.data.alerts || []);
      setGeofences(res.data.geofences || []);
      if (res.data.simulator) setSimulator(res.data.simulator);
      setTrails((prev) => {
        const next = { ...prev };
        (res.data.vehicles || []).forEach((v) => {
          if (v.latitude && v.longitude) {
            const existing = next[v.id] || [];
            const last = existing[existing.length - 1];
            if (!last || last[0] !== v.latitude || last[1] !== v.longitude) {
              next[v.id] = [...existing.slice(-25), [v.latitude, v.longitude]];
            }
          }
        });
        return next;
      });
    } catch {
      // handled gracefully
    }
  }, []);

  useEffect(() => {
    fetchSnapshot();

    let closedByCleanup = false;
    const connectWs = () => {
      try {
        const ws = new WebSocket(getWsUrl());
        wsRef.current = ws;

        ws.onopen = () => setWsConnected(true);
        ws.onclose = () => {
          setWsConnected(false);
          if (!closedByCleanup) {
            reconnectTimer.current = setTimeout(connectWs, 3000);
          }
        };
        ws.onerror = () => {
          ws.close();
        };
        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data);
            if (msg.event === "initial_snapshot") {
              setVehicles(msg.vehicles || []);
              setAlerts(msg.alerts || []);
              if (msg.simulator) setSimulator(msg.simulator);
            } else if (msg.event === "telemetry_update" && msg.vehicle) {
              const uv = msg.vehicle;
              setVehicles((prev) => {
                const idx = prev.findIndex((p) => p.id === uv.id);
                if (idx === -1) return [...prev, uv];
                const copy = [...prev];
                copy[idx] = { ...copy[idx], ...uv };
                return copy;
              });
              if (uv.latitude && uv.longitude) {
                setTrails((prev) => {
                  const arr = prev[uv.id] || [];
                  return { ...prev, [uv.id]: [...arr.slice(-30), [uv.latitude, uv.longitude]] };
                });
              }
              if (msg.alerts && msg.alerts.length > 0) {
                setAlerts((prev) => [...msg.alerts, ...prev].slice(0, 30));
              }
            } else if (msg.event === "simulator_status" && msg.status) {
              setSimulator(msg.status);
            }
          } catch {
            // ignore malformed ws frame
          }
        };
      } catch {
        setWsConnected(false);
      }
    };

    connectWs();

    return () => {
      closedByCleanup = true;
      clearTimeout(reconnectTimer.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, [fetchSnapshot]);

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
    await fetchSnapshot();
  };

  const resolveAlert = async (alertId) => {
    await api.post(`/tracking/alerts/${alertId}/resolve/`);
    setAlerts((prev) => prev.filter((a) => a.id !== alertId));
  };

  return {
    vehicles,
    alerts,
    geofences,
    trails,
    simulator,
    wsConnected,
    refresh: fetchSnapshot,
    startSimulator,
    stopSimulator,
    stepSimulator,
    resolveAlert,
  };
}
