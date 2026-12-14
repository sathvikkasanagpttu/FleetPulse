import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./hooks/useAuth";
import DashboardLayout from "./layouts/DashboardLayout";
import DashboardPage from "./pages/DashboardPage";
import DriversPage from "./pages/DriversPage";
import FuelAnalyticsPage from "./pages/FuelAnalyticsPage";
import LiveTracking from "./pages/LiveTracking";
import LoginPage from "./pages/LoginPage";
import MaintenancePage from "./pages/MaintenancePage";
import ReportsPage from "./pages/ReportsPage";
import RouteOptimizationPage from "./pages/RouteOptimizationPage";
import SettingsPage from "./pages/SettingsPage";
import TripsPage from "./pages/TripsPage";
import VehiclesPage from "./pages/VehiclesPage";

function ProtectedRoute({ children }) {
  const { user } = useAuth();
  if (!user && !localStorage.getItem("fp_access_token")) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <DashboardLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<DashboardPage />} />
            <Route path="tracking" element={<LiveTracking />} />
            <Route path="vehicles" element={<VehiclesPage />} />
            <Route path="drivers" element={<DriversPage />} />
            <Route path="trips" element={<TripsPage />} />
            <Route path="fuel" element={<FuelAnalyticsPage />} />
            <Route path="routes" element={<RouteOptimizationPage />} />
            <Route path="maintenance" element={<MaintenancePage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
