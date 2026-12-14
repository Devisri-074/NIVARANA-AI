# Setup, Testing & Deployment Guide — Nivarana AI

## 1. Local Development
1. **Configure Environment (optional for local SQLite)**:
   Copy `.env.example` to `.env` and set `NIVARANA_JWT_SECRET` for production.
2. **Start Backend (FastAPI on port 8000)**:
   ```powershell
   cd c:\Projects\tcs\backend
   C:\Users\devis\AppData\Local\Python\bin\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
3. **Start Frontend (React + Vite on port 5173)**:
   ```powershell
   cd c:\Projects\tcs\frontend
   npm install
   npm run dev
   ```
   Open `http://127.0.0.1:5173`.

## 2. Production Deployment (Docker Compose + PostgreSQL)
```bash
cp .env.example .env
# Edit NIVARANA_JWT_SECRET in .env
docker compose up -d --build
```
- Frontend (Nginx): `http://localhost`
- Backend API: `http://localhost:8000`
- PostgreSQL 16: `localhost:5432`

### Database Migrations (Alembic)
```bash
cd backend
alembic upgrade head
```

## 3. Running Tests
### Backend Suite (Unit, ML Evaluation, Auth/RBAC, CSV Validation, Integration & WebSocket)
```powershell
cd c:\Projects\tcs
C:\Users\devis\AppData\Local\Python\bin\python.exe -m pytest backend/tests -v
```

### Frontend Suite & Production Build
```powershell
cd c:\Projects\tcs
npm --prefix frontend test -- --run
npm --prefix frontend run build
```
