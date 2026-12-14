# NIVARANA AI
### AI-Powered Industrial Intelligence & Production Disruption Early Warning System

<p align="center">
  <b>Predict Early. Prevent Disruptions. Improve Production.</b>
</p>

<p align="center">
  An intelligent manufacturing platform that monitors machine health, detects operational anomalies, predicts potential production disruptions, and recommends preventive actions using Artificial Intelligence and Machine Learning.
</p>

---

## Overview

**NIVARANA AI** is an AI-enabled manufacturing intelligence platform designed to identify potential production disruptions before they significantly impact industrial operations.

Manufacturing industries depend on several interconnected factors, including machine performance, raw material availability, workforce availability, production schedules, and equipment maintenance.

Unexpected problems in any of these areas can lead to production downtime, financial losses, and delayed deliveries.

Traditional monitoring systems primarily focus on identifying problems after they occur. NIVARANA AI aims to move manufacturing from reactive monitoring towards proactive and predictive decision-making.

The platform combines machine telemetry, production information, inventory records, maintenance data, and workforce information to identify potential risks and generate early warnings.

## Problem Statement

Manufacturing industries face several operational challenges:

- Unexpected machine failures and equipment breakdowns.
- Abnormal temperature, vibration, and pressure readings.
- Raw material shortages affecting production schedules.
- Workforce and operator availability constraints.
- Unplanned maintenance and production downtime.
- Delayed identification of operational risks.
- Lack of visibility into interconnected production disruptions.

These challenges can affect the entire manufacturing process.

**Our solution:** Develop an AI-powered early warning platform that detects abnormal patterns, estimates disruption risks, and provides actionable preventive recommendations.

## Key Objectives

1. Detect unusual machine operating conditions.
2. Predict potential production disruptions.
3. Identify possible component failure categories.
4. Monitor machine health and production performance.
5. Analyze material and workforce-related risks.
6. Generate prioritized alerts and recommendations.
7. Simulate the impact of potential disruptions.
8. Support faster and more informed operational decisions.

## Key Features

### 1. Plant Overview Dashboard
- Centralized manufacturing dashboard.
- Multi-plant monitoring.
- Machine health overview.
- Production output monitoring.
- Overall Equipment Effectiveness (OEE).
- Plant-level disruption risk indicators.
- Active alert summaries.

### 2. Assets & Telemetry
- Machine-level monitoring.
- Temperature, vibration, pressure, and RPM readings.
- Machine health indicators.
- Timestamped telemetry.
- Abnormal operating condition detection.

### 3. AI-Based Anomaly Detection
- Detects unusual machine behaviour.
- Identifies abnormal sensor readings.
- Uses Isolation Forest for anomaly detection.
- Generates alerts when configured thresholds are exceeded.

### 4. Production Disruption Prediction
- Uses machine and operational information.
- Applies Random Forest for disruption prediction.
- Estimates potential disruption risk.
- Supports preventive decision-making.

### 5. Component Failure Classification
- Uses XGBoost classification.
- Identifies potential component failure categories.
- Supports maintenance planning.

### 6. Alerts & Workflow Automation
- Critical, High, Medium, and Low severity alerts.
- Alert acknowledgement.
- Escalation and resolution workflows.
- Recommendation approval and rejection.
- User-attributed audit logs.

### 7. What-If & Ripple Simulation
- Simulates potential production disruptions.
- Evaluates downstream operational effects.
- Analyzes production rerouting possibilities.
- Evaluates workforce and material constraints.
- Supports cost-of-inaction analysis.

### 8. AI Insights & Copilot
- Manufacturing-related insights.
- Context-based operational questions.
- Risk explanations.
- Preventive recommendations.
- Shift handover summaries.

### 9. Data Ingestion
Supports seven manufacturing CSV dataset categories:

- Machines
- Machine Status
- Production Logs
- Maintenance Records
- Material Inventory
- Quality Inspections
- Shift Schedules

Includes data validation, required-column checking, numeric validation, and atomic rollback for failed ingestion.

### 10. Authentication & Role-Based Access
Supports three user roles:

| Role | Responsibility |
|---|---|
| Plant Manager | Plant monitoring and recommendation approvals |
| Production Supervisor | Production monitoring and operational workflows |
| Maintenance Engineer | Machine monitoring and maintenance workflows |

JWT-based authentication and role-based API permissions are implemented.

---

## Machine Learning Algorithms

NIVARANA AI uses three primary machine learning algorithms.

| Algorithm | Application | Purpose |
|---|---|---|
| Isolation Forest | Anomaly Detection | Identifies unusual machine behaviour |
| Random Forest | Disruption Prediction | Estimates potential production disruption |
| XGBoost | Failure Classification | Classifies potential component failure categories |

### Machine Learning Workflow

1. Collect manufacturing data.
2. Perform data preprocessing and validation.
3. Extract relevant operational features.
4. Train machine learning models.
5. Evaluate model performance.
6. Save trained model artifacts.
7. Generate predictions.
8. Calculate risk indicators.
9. Generate alerts and recommendations.

Model evaluation includes:

- Precision
- Recall
- F1-score
- ROC-AUC
- Confusion Matrix

**Note:** The current prototype includes synthetic historical training data and simulated telemetry. Model performance on demonstration data should not be interpreted as validated real-world manufacturing accuracy.

---

## System Architecture

```text
             NIVARANA AI
                   |
                   v
          DATA COLLECTION
                   |
      +------------+-------------+
      |            |             |
  Machine       Production    Inventory &
  Telemetry      Records      Workforce
      |            |             |
      +------------+-------------+
                   |
                   v
          DATA PREPROCESSING
                   |
                   v
          FEATURE ENGINEERING
                   |
                   v
          AI / ML ENGINE
                   |
       +-----------+-----------+
       |           |           |
   Isolation    Random       XGBoost
    Forest      Forest
       |           |           |
       +-----------+-----------+
                   |
                   v
          RISK ASSESSMENT
                   |
                   v
          ALERT GENERATION
                   |
                   v
       PREVENTIVE RECOMMENDATIONS
                   |
                   v
          WORKFLOW AUTOMATION
                   |
                   v
         REACT DASHBOARD
```

## Technology Stack

### Frontend
- React.js
- Vite
- JavaScript
- Recharts
- Lucide React
- CSS

### Backend
- Python
- FastAPI
- SQLAlchemy
- Pydantic
- REST APIs
- WebSockets

### Artificial Intelligence & Machine Learning
- Scikit-learn
- Isolation Forest
- Random Forest
- XGBoost
- Pandas
- NumPy
- Joblib

### Database & Security
- SQLite
- PostgreSQL
- Alembic
- JWT Authentication
- Bcrypt Password Hashing
- Role-Based Access Control

### Testing & Deployment
- Pytest
- Vitest
- React Testing Library
- Docker
- Docker Compose
- GitHub Actions

---

## Project Structure

```text
NIVARANA-AI/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── auth.py
│   │   ├── assistant.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── data_generator.py
│   │   ├── ml_engine.py
│   │   ├── preprocessing.py
│   │   └── simulator.py
│   │
│   ├── data/
│   │   ├── historical_training.csv
│   │   ├── machines.csv
│   │   ├── machine_status.csv
│   │   ├── production_logs.csv
│   │   ├── maintenance_records.csv
│   │   ├── material_inventory.csv
│   │   ├── quality_inspections.csv
│   │   └── shift_schedules.csv
│   │
│   ├── ml_artifacts/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── __tests__/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   ├── main.jsx
│   │   └── index.css
│   │
│   ├── Dockerfile
│   ├── package.json
│   └── vite.config.js
│
├── .github/
├── .env.example
├── docker-compose.yml
├── README.md
├── SETUP.md
└── .gitignore
```

## Installation & Setup

### Prerequisites

Make sure you have installed:

- Python 3.10 or later.
- Node.js and npm.
- Git.
- Docker Desktop (optional, for containerized deployment).

### 1. Clone the Repository

```bash
git clone https://github.com/Devisri-074/NIVARANA-AI.git

cd NIVARANA-AI
```

### 2. Backend Setup

Open a terminal:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure environment variables using the provided `.env.example` file.

Start the backend:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URL:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

Frontend URL:

```text
http://127.0.0.1:5173
```

### 4. Docker Deployment

Configure your production environment variables before deploying.

Run:

```bash
docker compose up -d --build
```

Services:

| Service | URL |
|---|---|
| Frontend | http://localhost |
| Backend API | http://localhost:8000 |
| PostgreSQL | localhost:5432 |

For detailed instructions, refer to [SETUP.md](SETUP.md).

---

## API Endpoints

The backend exposes REST APIs for the major application features.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Backend health check |
| POST | `/api/auth/login` | User authentication |
| GET | `/api/auth/me` | Current user information |
| GET | `/api/plants` | Retrieve available plants |
| GET | `/api/overview` | Plant overview metrics |
| GET | `/api/machines` | Retrieve machine information |
| GET | `/api/alerts` | Retrieve alerts |
| POST | `/api/alerts/{alert_id}/action` | Update alert workflow |
| POST | `/api/ingest/upload` | Upload manufacturing CSV data |
| POST | `/api/simulate/anomaly` | Simulate machine anomaly |
| POST | `/api/simulate/whatif` | Run What-If simulation |
| POST | `/api/assistant` | Ask the AI Copilot |
| GET | `/api/model/health` | Model health information |
| POST | `/api/model/retrain` | Retrain machine learning models |
| WS | `/ws/telemetry/{plant_id}` | Live telemetry stream |

For interactive API exploration, open the FastAPI Swagger documentation at `/docs`.

---

## Testing

### Backend Tests

```bash
pytest backend/tests -v
```

### Frontend Tests

```bash
npm --prefix frontend test -- --run
```

### Frontend Production Build

```bash
npm --prefix frontend run build
```

The project includes tests for API functionality, authentication, role permissions, CSV ingestion, ML evaluation, and frontend interactions.

---

## Security Considerations

- JWT-based authentication.
- Bcrypt password hashing.
- Role-based API access.
- Configurable CORS origins.
- Environment-based secret configuration.
- API rate limiting.
- Input validation.
- User-attributed audit logs.

Never commit `.env` files, production credentials, database passwords, or private API keys to GitHub.

Change all demo credentials and configure strong production secrets before deployment.

---

## Current Limitations

NIVARANA AI is currently a functional prototype intended to demonstrate AI-powered manufacturing disruption intelligence.

The current implementation includes:

- Simulated machine telemetry.
- Synthetic historical ML training data.
- Demonstration manufacturing datasets.
- Predictive models requiring validation against real industrial records.
- A configurable PostgreSQL deployment.

Actual factory sensor integration and real-world model validation are future deployment requirements.

---

## Future Enhancements

- Integration with real-time IoT sensors.
- Industrial protocols such as MQTT and OPC UA.
- Real manufacturing historical datasets.
- Improved predictive model validation.
- Cloud-based industrial monitoring.
- Advanced digital twin visualization.
- Automated maintenance notifications.
- Integration with ERP and MES systems.
- Advanced production optimization.

---

## Expected Impact

NIVARANA AI aims to help manufacturing industries:

- Identify potential disruptions earlier.
- Reduce unexpected machine downtime.
- Improve production visibility.
- Support preventive maintenance planning.
- Understand interconnected operational risks.
- Improve resource utilization.
- Make data-driven manufacturing decisions.

---

## Project Information

**Project Name:** NIVARANA AI

**Domain:** Artificial Intelligence | Machine Learning | Industrial Automation | Predictive Maintenance

**Application Type:** Full-Stack AI-Powered Web Application

**Repository:** https://github.com/Devisri-074/NIVARANA-AI

---

## Acknowledgement

Developed as an AI-powered manufacturing intelligence solution to demonstrate how Artificial Intelligence and Machine Learning can support predictive, proactive, and data-driven industrial operations.

**NIVARANA AI – Predict Early. Prevent Disruptions. Improve Production.**
