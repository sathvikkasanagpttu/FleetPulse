# FleetPulse — Intelligent Fleet Management & Predictive Telematics Platform

**Version:** `v1.1.0`  
**Stack:** Python · Django 5 · Django REST Framework · Django Channels · Redis · PostgreSQL · React 18 · Vite · Tailwind CSS · React-Leaflet · Recharts · Scikit-learn · Docker

---

## Overview

**FleetPulse** is a full-stack enterprise fleet management, real-time GPS telematics, route optimization, fuel analytics, and AI/ML predictive maintenance platform. Instead of managing fleets with disconnected spreadsheets, manual logs, and isolated GPS dashboards, FleetPulse unifies every operational workflow into one connected platform—so completing a trip automatically updates vehicle odometers, driver performance scores, fuel efficiency metrics, and machine-learning maintenance risk predictions.

---

## Problem Statement & Objectives

Transportation and logistics operators face six core challenges:
1. **Fragmented Vehicle Tracking** — Inability to monitor live fleet locations, speeds, and route deviations in real time.
2. **Driver Performance Blind Spots** — Difficulty tracking licence expiries, attendance, speeding violations, idling, and on-time delivery rates.
3. **Uncontrolled Fuel Spend** — Lack of automated mileage (`km/l`), cost-per-kilometre (`₹/km`), and abnormal fuel consumption detection.
4. **Suboptimal Multi-Stop Routing** — Manual stop ordering leading to wasted kilometres, excess fuel burn, and late deliveries.
5. **Reactive Vehicle Maintenance** — Breakdowns occurring between fixed service intervals due to unmonitored engine temperature, battery degradation, or overdue mileage.
6. **Manual Reporting Overhead** — Hours spent compiling monthly operational and financial reports.

**FleetPulse solves all six** through connected Django services, WebSocket live streaming, a 2-Opt TSP / OSRM route optimizer, a trained Scikit-learn `RandomForestClassifier`, and automated Excel/PDF reporting.

---

## System Architecture

```mermaid
flowchart LR
    UI["React + Vite + Tailwind\nReact-Leaflet Maps & Recharts"] -->|REST + JWT| DRF["Django REST Framework"]
    UI <-->|WebSocket /ws/tracking/| CH["Django Channels + Daphne ASGI"]
    GPS["GPS Devices / simulate_fleet CLI"] -->|POST /api/tracking/update/| DRF
    DRF --> SVC["Connected Domain Services\n(Trips, Fuel, Alerts, 2-Opt Routing)"]
    SVC -->|Broadcast fleet_live| CH
    SVC -->|Cache vehicle_live:id| REDIS[("Redis Cache & Channel Layer")]
    SVC -->|Feature Vector| ML["Scikit-learn RandomForest\nMaintenance Risk Predictor"]
    SVC --> DB[("PostgreSQL / SQLite")]
    DRF --> RPT["OpenPyXL & ReportLab\nExcel / PDF Reports"]
```

---

## Complete System Modules

### 1. Role-Based Access Control & Security (`apps/accounts`)
- **JWT Authentication** (`SimpleJWT`) with access/refresh token rotation and blacklisting.
- **4 User Roles**:
  - `SUPER_ADMIN`: Full platform access, user CRUD, company threshold settings, audit logs.
  - `FLEET_MANAGER`: Manages vehicles, drivers, trips, fuel, route optimization, maintenance, and alerts.
  - `DRIVER`: Views assigned trips, updates delivery/trip status, submits fuel/maintenance entries.
  - `ANALYST`: Read-only access to fleet analytics, fuel trends, ML insights, and Excel/PDF exports.
- **Company Settings & Audit Trail**: Configurable speed limit (`80 km/h`), fuel anomaly threshold (`25%`), route deviation distance (`1500m`), maintenance interval (`15,000 km`), and immutable `AuditLog` entries.

### 2. Vehicle Management (`apps/vehicles`)
- Full vehicle registry (`VH-1001`, registration number, manufacturer, model, fuel type, capacity, status).
- Insurance & registration expiry compliance badges (`compliance_warning` within 30 days).
- Driver assignment/reassignment (`POST /api/vehicles/<id>/assign-driver/`).
- Complete vehicle history endpoint (`GET /api/vehicles/<id>/history/`) aggregating trips, fuel fills, maintenance logs, and AI risk predictions.

### 3. Real-Time Vehicle Tracking (`apps/tracking` & `config/asgi.py`)
- **Database Models**:
  - `TrackerDevice`: Per-device hardware binding (`AIS140`, `TELTONIKA`, `CONCOX`, `MOBILE_APP`, `SIMULATOR`) mapped to a `Vehicle` via `imei` and SHA-256 hashed API tokens (`X-Tracker-Token` / `Authorization: Tracker <token>`).
  - `GPSLocation`: `vehicle`, `trip` (nullable), `tracker_device`, `latitude` & `longitude` (`DecimalField`), `speed_kmh`, `heading` (`0–360°`), `ignition_on`, `status` (`MOVING`, `IDLE`, `STOPPED`, `OFFLINE`), `engine_temp_c`, `battery_health_pct`, `fuel_level_pct`, `is_outlier`, `outlier_reason`, `idempotency_key`, and indexed `device_timestamp` / `timestamp`.
  - `TrackingAlert`: `OVERSPEED`, `ROUTE_DEVIATION`, `UNEXPECTED_STOP`, `PROLONGED_IDLE`, `GEOFENCE_BREACH`, `GEOFENCE_ENTRY`, `GEOFENCE_EXIT`, `VEHICLE_OFFLINE`, `HIGH_ENGINE_TEMP`, `LOW_BATTERY`.
  - `Geofence`: `HUB`, `DEPOT`, and `RESTRICTED` circular zones.
- **Hardware Security & Telemetry Hygiene**:
  - Rejects unauthenticated (`401`) and mismatched device/vehicle/IMEI spoof attempts (`403`), as well as `DRIVER` submissions for unassigned vehicles.
  - Filters null-island `(0.0, 0.0)` / invalid coordinates, deduplicates retries via `idempotency_key`, protects live Redis state against out-of-order delayed `device_timestamp` packets, filters impossible GPS jumps exceeding `MAX_IMPLIED_SPEED_KMH` (`200 km/h`) as outliers, and ignores sub-15m stationary GPS drift.
  - Detects stale trackers past `offline_threshold_seconds` via `POST /api/tracking/check-offline/` or `python manage.py check_fleet_health`, marking them `OFFLINE` and emitting `VEHICLE_OFFLINE` alerts.
- **Redis Live State Cache**: Latest vehicle telemetry is cached under `vehicle_live:{id}` in Redis (with automatic `LocMemCache` fallback when `USE_REDIS=False`).
- **WebSockets (`ws://.../ws/tracking/`)**: `FleetTrackingConsumer(AsyncWebsocketConsumer)` joins the `fleet_live` channel group, pushes `initial_snapshot` on connect, and streams `location_update` and `new_alert` payloads in real time.
- **Frontend Command Center (`LiveTracking.jsx` + `useFleetSocket.js`)**:
  - Top live KPI strip (**Moving**, **Idle**, **Stopped / Offline**, **Total Active Fleet**).
  - Left vehicle list with search + `All / Moving / Idle / Stopped` filter pills and click-to-`flyTo`.
  - Center `react-leaflet` dark-mode map (**CartoDB Dark Matter** / **OSM Dark** toggle, env-configurable via `VITE_MAP_TILE_URL`) with heading-rotated SVG markers, `requestAnimationFrame` coordinate/heading interpolation, pulsing moving indicators, geofence circles, and **Trip History Replay** scrubber (`Play/Pause`, `1x/2x/4x`, `S`/`E` pins).
  - Right live alerts feed with **Locate on Map** and **Resolve** actions.
- **CLI GPS Simulator (`simulate_fleet`)**: Shares the canonical waypoint & bearing generator in `simulator.py` and streams Hyderabad corridor vehicles hitting `POST /api/tracking/update/` every 2 seconds (or `--direct` in-process).

### 4. Driver Management & Performance Scoring (`apps/drivers`)
- Driver registration, licence number & 30-day expiry alerts, and attendance toggling (`PRESENT`, `ON_LEAVE`, `ABSENT`).
- Automated weighted `performance_score` (`0–100`) calculated from on-time delivery %, fuel efficiency (`km/l`), speed violations, and idle minutes.

### 5. Connected Trip Lifecycle (`apps/trips`)
- Multi-stop `Trip` and `RouteStop` models (`PLANNED` → `IN_PROGRESS` → `COMPLETED`).
- **Cross-Module Automation**: Completing a trip (`POST /api/trips/<id>/complete/`) atomically updates:
  1. Vehicle `total_distance_km`, latest coordinates, and `tank_level_pct`
  2. Driver `completed_trips`, `on_time_trips`, `fuel_efficiency_kmpl`, and `performance_score`
  3. Vehicle's **ML Predictive Maintenance** risk prediction

### 6. Fuel Consumption Analytics (`apps/fuel`)
- Automatic calculation of `total_cost = litres × price_per_litre`, `calculated_mileage_kmpl = distance / litres`, and `cost_per_km = total_cost / distance`.
- Automatically creates a linked `Expense` record and flags **Abnormal Fuel Consumption** when mileage drops below the configured threshold (default `25%`) compared to the vehicle's historical baseline.

### 7. Multi-Stop Route Optimization (`apps/routing`)
- Accepts origin, destination, and multi-stop waypoints with priority (`P1–P3`) and cargo demand (`kg`).
- Queries **OSRM** (`router.project-osrm.org`) when enabled/reachable and includes a built-in **Nearest-Neighbor + 2-Opt TSP** solver and **Priority-First** routing engine.
- Compares 3 strategies side-by-side (`Optimal Shortest Route`, `Priority-First`, `Original Unoptimized Order`), computes distance/time/fuel savings %, validates vehicle capacity, and converts any plan into a live `Trip` with one click (`POST /api/routes/create-trip/`).

### 8. AI/ML Predictive Maintenance (`backend/ml_models` & `apps/maintenance`)
- **Dataset & Training**: `ml_models/generate_dataset.py` produces a 1,500-row labeled historical maintenance dataset (`dataset/vehicle_maintenance_history.csv`). `ml_models/train_model.py` trains a `StandardScaler + RandomForestClassifier` pipeline (`88.3%` test accuracy, `89.5%` 5-fold CV accuracy) and saves `saved_models/maintenance_rf.joblib` + `model_metrics.json`.
- **8 Input Features**: `vehicle_age_years`, `total_distance_km`, `km_since_last_service`, `days_since_last_service`, `historical_breakdowns`, `engine_temp_c`, `battery_health_pct`, `previous_maintenance_cost`.
- **Outputs**: `risk_level` (`LOW`, `MEDIUM`, `HIGH`), calibrated `risk_score` (`0–100`), class probabilities, top risk factors, and actionable recommendations, plus an interactive **What-If Risk Simulator** in the UI.

### 9. Executive Analytics & Automated Reports (`apps/analytics`)
- Unified KPI dashboard (`/api/analytics/dashboard/`) and monthly summaries (`/api/reports/monthly/`).
- Downloadable multi-sheet **Excel (`.xlsx`)** via `openpyxl` and formatted **PDF (`.pdf`)** reports via `reportlab`.

---

## Project Structure

```text
FleetPulse/
├── backend/
│   ├── manage.py
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── config/
│   │   ├── settings.py
│   │   ├── urls.py
│   │   ├── asgi.py
│   │   └── wsgi.py
│   ├── apps/
│   │   ├── accounts/       # Custom User, RBAC, CompanySettings, AuditLog, seed_fleetpulse
│   │   ├── vehicles/       # Vehicle registry, driver assignment, Expense
│   │   ├── drivers/        # Driver profiles, attendance, performance scoring
│   │   ├── trips/          # Trip & RouteStop lifecycle services
│   │   ├── tracking/       # GPSLocation, TrackerDevice, TrackingAlert, Geofence, Redis cache, WS consumer, simulate_fleet, check_fleet_health
│   │   ├── fuel/           # FuelRecord mileage & anomaly analytics
│   │   ├── routing/        # 2-Opt TSP + OSRM multi-stop route optimizer
│   │   ├── maintenance/    # MaintenanceRecord, MaintenancePrediction, ML service
│   │   └── analytics/      # Dashboard KPIs, Excel/PDF exports, integration tests
│   └── ml_models/
│       ├── generate_dataset.py
│       ├── train_model.py
│       ├── predict.py
│       └── saved_models/
├── frontend/
│   ├── package.json
│   ├── Dockerfile
│   ├── vite.config.js
│   └── src/
│       ├── components/     # LiveMap, KPICard, CircularRing
│       ├── hooks/          # useAuth, useFleetSocket
│       ├── layouts/        # DashboardLayout (dark-navy sidebar & header)
│       ├── pages/          # Dashboard, LiveTracking, Vehicles, Drivers, Trips, Fuel, Routes, Maintenance, Reports, Settings, Login
│       └── services/       # Axios JWT client & WebSocket URL helper
├── dataset/
├── docs/
│   └── architecture.md
├── docker-compose.yml
├── .env.example
├── VERSION
└── README.md
```

---

## Core API & WebSocket Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/auth/login/` | JWT login returning access/refresh tokens + user role |
| `POST` | `/api/auth/refresh/` | Refresh JWT access token |
| `GET` | `/api/vehicles/` | List/filter vehicles; `POST` registers a new vehicle |
| `POST` | `/api/vehicles/<id>/assign-driver/` | Assign or unassign a driver |
| `GET` | `/api/drivers/` | List/manage drivers and performance scores |
| `POST` | `/api/trips/<id>/start/` | Start a planned trip |
| `POST` | `/api/trips/<id>/complete/` | Complete trip & cascade updates to Vehicle, Driver, and ML Risk |
| `GET` | `/api/tracking/live/` | Fetch live fleet snapshot from Redis cache / DB |
| `POST` | `/api/tracking/update/` | Ingest GPS packet (`JWT` or `X-Tracker-Token` device auth, hygiene & ordering) |
| `POST` | `/api/tracking/devices/` | Register GPS tracker IMEI & issue token (`POST .../rotate-token/` to rotate) |
| `POST` | `/api/tracking/check-offline/` | Mark stale vehicles `OFFLINE` and emit connectivity alerts |
| `GET` | `/api/tracking/history/<vehicle_id>/?trip_id=<id>` | Ordered `[lat, lng, speed, timestamp]` polyline for replay |
| `GET` | `/api/tracking/alerts/` | Unresolved tracking alerts (`POST .../resolve/` to resolve) |
| `WS` | `/ws/tracking/?token=<jwt>` | Real-time WebSocket stream (`location_update`, `new_alert`) |
| `POST` | `/api/fuel/` | Log fuel fill & compute mileage / anomaly flags |
| `GET` | `/api/fuel/analytics/` | Fuel cost, mileage, and anomaly summary |
| `POST` | `/api/routes/optimize/` | Multi-stop route optimization & strategy comparison |
| `POST` | `/api/routes/create-trip/` | Dispatch optimized route as an active trip |
| `POST` | `/api/maintenance/predict/` | Run Random Forest maintenance risk prediction |
| `GET` | `/api/analytics/dashboard/` | Full KPIs and chart datasets |
| `GET` | `/api/reports/export/excel/` | Download multi-sheet `.xlsx` report |
| `GET` | `/api/reports/export/pdf/` | Download formatted `.pdf` executive report |
| `GET` | `/api/docs/` | Interactive Swagger / OpenAPI documentation |

---

## Installation & Running Locally

### Option A: Local Development (SQLite + In-Memory Channels by default)

#### 1. Backend Setup
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python manage.py migrate
python manage.py seed_fleetpulse
daphne -b 127.0.0.1 -p 8000 config.asgi:application
```

#### 2. Run the Live GPS Telemetry Simulator (New Terminal)
```bash
cd backend
source .venv/bin/activate
python manage.py simulate_fleet --interval 2
```

#### 3. Check Stale / Offline Trackers (Optional)
```bash
cd backend
source .venv/bin/activate
python manage.py check_fleet_health --offline-seconds 300
```

#### 4. Frontend Setup (New Terminal)
```bash
cd frontend
npm install
npm run dev -- --port 5173
```

Open **`http://localhost:5173`** in your browser.

---

### Option B: Full Production Stack with Docker Compose (PostgreSQL + Redis + Daphne + React)

```bash
cp .env.example .env
# Edit .env to set USE_SQLITE=False and USE_REDIS=True if running outside compose overrides
docker compose up --build
```

---

## Running Tests

```bash
cd backend
source .venv/bin/activate
python manage.py test apps.analytics.tests -v 2
```

Includes integration tests for RBAC, connected trip completion, fuel mileage & anomaly detection, 2-Opt route optimization, ML maintenance prediction, Excel/PDF report generation, GPS ingestion & alerts, and Django Channels WebSocket streaming.

---

## Demo Credentials

| Role | Username | Password |
|---|---|---|
| Super Admin | `admin` | `Password@123` |
| Fleet Manager | `manager` | `Password@123` |
| Driver | `driver1` | `Password@123` |
| Analyst | `analyst` | `Password@123` |

---

## Release History

- **`v1.1.0`** — Hardened real-world telematics & consolidation: unified `LiveTracking.jsx` + `useFleetSocket.js` + `simulator.py`, added `TrackerDevice` IMEI/token auth (`X-Tracker-Token`), packet idempotency, out-of-order timestamp protection, impossible GPS jump filtering, geofence entry/exit & prolonged idling alerts, stale-vehicle `OFFLINE` detection (`check_fleet_health`), and env-parameterized Docker/Django configuration.
- **`v1.0.0`** — Initial full-stack release with 9 Django apps, real-time WebSocket GPS tracking + Redis live state cache, `simulate_fleet` CLI simulator, `react-leaflet` dark-navy command center with trip history replay, 2-Opt/OSRM route optimization, Scikit-learn Random Forest predictive maintenance, and Excel/PDF reporting.
