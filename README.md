# Nivarana AI — Intelligent Manufacturing Early Warning System

Production-hardened manufacturing disruption early warning & predictive intelligence platform built with **FastAPI**, **XGBoost / Scikit-learn**, **SQLAlchemy (SQLite / PostgreSQL + Alembic)**, **WebSockets**, and **React + Vite**.

## Key Capabilities
- **Multi-Plant Support**: Switch live between `PLANT-NORTH` (Automotive Mfg) and `PLANT-SOUTH` (EV Battery & Electronics) with plant-scoped telemetry, alerts, predictions, OEE, and What-If simulations.
- **JWT Authentication & RBAC**: Bcrypt-hashed accounts across `Plant Manager`, `Production Supervisor`, and `Maintenance Engineer`. Only `Plant Manager` may approve/reject recommendations or retrain models (`403 Forbidden` enforced server-side).
- **Persisted ML Pipeline & Evaluation**: Stratified train/test evaluation (Precision, Recall, F1-score, ROC-AUC, Confusion Matrices) on `backend/data/historical_training.csv` with artifacts saved to `backend/ml_artifacts/` (loaded on startup instead of retraining every boot).
- **7-Dataset Ingestion with Atomic Rollback**: Validates `.csv` files, file size (`<=5 MB`), required columns, and numeric dtypes across `machines`, `machine_status`, `production_logs`, `maintenance_records`, `material_inventory`, `quality_inspections`, and `shift_schedules`.
- **Live WebSocket Telemetry (`/ws/telemetry/{plant_id}`)**: Streams timestamped simulated ticks (`data_source: simulated_stream`), evaluates thresholds, recalculates risks, and raises live threshold notifications.
- **Hardened Security**: Environment-driven secrets (`.env.example`), restricted CORS (`ALLOWED_ORIGINS`), API rate limiting, structured logging, consistent JSON error responses, and user-attributed audit logs.

## Demo Login Credentials
| Role | Email | Password |
| :--- | :--- | :--- |
| Plant Manager | `ananya.rao@nivarana.ai` | `Plant@123` |
| Production Supervisor | `vikram.mehta@nivarana.ai` | `Super@123` |
| Maintenance Engineer | `karthik.nair@nivarana.ai` | `Maint@123` |

See [SETUP.md](SETUP.md) for local startup, Docker Compose + PostgreSQL deployment, and test commands.
