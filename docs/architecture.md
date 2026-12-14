# FleetPulse System Architecture

```mermaid
flowchart LR
    UI["React + Vite + Tailwind\nLeaflet Maps & Recharts"] -->|REST + JWT| DRF["Django REST Framework"]
    UI <-->|WebSocket /ws/tracking/| CH["Django Channels + Daphne"]
    GPS["GPS Devices / Simulator"] -->|POST /api/tracking/update/| DRF
    DRF --> SVC["Domain Services\n(Trips, Fuel, Alerts, 2-Opt Routing)"]
    SVC -->|Broadcast Telemetry| CH
    SVC -->|Feature Vector| ML["Scikit-learn RandomForest\nMaintenance Risk Predictor"]
    SVC --> DB[("PostgreSQL / SQLite")]
    CH <--> REDIS[("Redis Channel Layer / InMemory")]
    DRF --> RPT["OpenPyXL & ReportLab\nExcel / PDF Reports"]
```
