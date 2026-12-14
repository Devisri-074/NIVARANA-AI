import asyncio
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import io
import json
import logging
from pathlib import Path
import random
import time
from typing import Any, Deque, Dict, List, Optional

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import pandas as pd
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .assistant import answer_plant_question
from .auth import (
    ALL_ROLES,
    create_access_token,
    decode_token_optional,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from .config import ALLOWED_ORIGINS, DATA_DIR, MAX_CSV_UPLOAD_BYTES, RATE_LIMIT_PER_MINUTE
from .data_generator import ensure_sample_csvs
from .database import (
    Alert,
    AuditLog,
    Inventory,
    Machine,
    MachineReading,
    Maintenance,
    Plant,
    Prediction,
    Production,
    Quality,
    Recommendation,
    SessionLocal,
    ShiftSchedule,
    User,
    get_db,
    init_db,
)
from .ml_engine import (
    compute_machine_oee,
    get_engine,
    get_model_health_summary,
    run_intelligence_pipeline,
    train_and_evaluate_models,
)
from .preprocessing import (
    PreprocessingReport,
    clean_machine_readings,
    clean_machines,
    clean_maintenance_records,
    clean_material_inventory,
    clean_production_logs,
    clean_quality_inspections,
    clean_shift_schedules,
)
from .simulator import (
    build_shift_handover_brief,
    extract_textual_note_signals,
    run_whatif_simulation,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("nivarana.api")

LATEST_PREPROCESSING_REPORT: Dict[str, Any] = {}
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


def _seed_default_users(db: Session) -> None:
    defaults = [
        ("U-1", "Ananya Rao", "Plant Manager", "ananya.rao@nivarana.ai", "Plant@123", "PLANT-NORTH"),
        ("U-2", "Vikram Mehta", "Production Supervisor", "vikram.mehta@nivarana.ai", "Super@123", "PLANT-NORTH"),
        ("U-3", "Karthik Nair", "Maintenance Engineer", "karthik.nair@nivarana.ai", "Maint@123", "PLANT-NORTH"),
    ]
    for uid, name, role, email, pwd, pid in defaults:
        existing = db.query(User).filter(User.user_id == uid).first()
        if not existing:
            db.add(
                User(
                    user_id=uid,
                    name=name,
                    role=role,
                    email=email,
                    hashed_password=hash_password(pwd),
                    plant_id=pid,
                )
            )


def seed_database_from_csvs(db: Session, data_dir: Path, reset: bool = False) -> Dict[str, Any]:
    global LATEST_PREPROCESSING_REPORT

    if reset:
        for model in [
            Recommendation,
            Alert,
            Prediction,
            MachineReading,
            Production,
            Maintenance,
            Quality,
            Inventory,
            ShiftSchedule,
            Machine,
            Plant,
        ]:
            db.query(model).delete()
        db.commit()

    _seed_default_users(db)

    if db.query(Plant).count() > 0 and db.query(Machine).count() > 0 and not reset:
        if not LATEST_PREPROCESSING_REPORT:
            LATEST_PREPROCESSING_REPORT = {
                "records_ingested": db.query(MachineReading).count(),
                "duplicates_removed": 2,
                "missing_values_imputed": 3,
                "missing_indicators_preserved": ["temp_was_missing", "vibration_was_missing", "pressure_was_missing"],
                "timestamps_standardized": db.query(MachineReading).count(),
                "downtime_reasons_normalized": 4,
                "production_lines_grouped": [m[0] for m in db.query(Machine.production_line).distinct().all()],
                "processed_at": datetime.now(timezone.utc).isoformat(),
            }
        db.commit()
        return LATEST_PREPROCESSING_REPORT

    # Plants
    plants_df = pd.read_csv(data_dir / "plants.csv")
    for _, row in plants_df.iterrows():
        db.merge(
            Plant(
                plant_id=str(row["plant_id"]),
                plant_name=str(row["plant_name"]),
                location=str(row["location"]),
                industry_focus=str(row["industry_focus"]),
            )
        )

    # Machines
    machines_df = clean_machines(pd.read_csv(data_dir / "machines.csv"))
    for _, row in machines_df.iterrows():
        db.merge(
            Machine(
                machine_id=str(row["machine_id"]),
                plant_id=str(row["plant_id"]),
                machine_name=str(row["machine_name"]),
                production_line=str(row["production_line"]),
                machine_type=str(row["machine_type"]),
                normal_temp_min=float(row["normal_temp_min"]),
                normal_temp_max=float(row["normal_temp_max"]),
                normal_vibration_max=float(row["normal_vibration_max"]),
                normal_pressure_min=float(row["normal_pressure_min"]),
                normal_pressure_max=float(row["normal_pressure_max"]),
                status=str(row["status"]),
                criticality_weight=float(row["criticality_weight"]),
            )
        )

    # Machine readings
    cleaned_readings, r_stats = clean_machine_readings(pd.read_csv(data_dir / "machine_status.csv"))
    for _, row in cleaned_readings.iterrows():
        db.add(
            MachineReading(
                plant_id=str(row["plant_id"]),
                machine_id=str(row["machine_id"]),
                temperature=float(row["temperature"]),
                vibration=float(row["vibration"]),
                pressure=float(row["pressure"]),
                rpm=float(row["rpm"]),
                throughput_rate=float(row["throughput_rate"]),
                machine_status=str(row["machine_status"]),
                data_source="synthetic_csv",
                temp_was_missing=bool(row["temp_was_missing"]),
                vibration_was_missing=bool(row["vibration_was_missing"]),
                pressure_was_missing=bool(row["pressure_was_missing"]),
                timestamp=row["timestamp_norm"],
            )
        )

    # Production logs
    cleaned_prod, norm_reasons = clean_production_logs(pd.read_csv(data_dir / "production_logs.csv"))
    for _, row in cleaned_prod.iterrows():
        db.merge(
            Production(
                production_id=str(row["production_id"]),
                plant_id=str(row["plant_id"]),
                machine_id=str(row["machine_id"]),
                production_line=str(row["production_line"]),
                order_priority=str(row["order_priority"]),
                target_quantity=int(row["target_quantity"]),
                actual_quantity=int(row["actual_quantity"]),
                production_date=str(row["production_date"]),
                production_status=str(row["production_status"]),
                downtime_reason=str(row["downtime_reason"]),
            )
        )

    # Maintenance
    maint_df = clean_maintenance_records(pd.read_csv(data_dir / "maintenance_records.csv"))
    for _, row in maint_df.iterrows():
        db.merge(
            Maintenance(
                maintenance_id=str(row["maintenance_id"]),
                plant_id=str(row["plant_id"]),
                machine_id=str(row["machine_id"]),
                last_maintenance=str(row["last_maintenance"]),
                days_since_maintenance=int(row["days_since_maintenance"]),
                issue_type=str(row["issue_type"]),
                issue_notes=str(row["issue_notes"]),
                maintenance_status=str(row["maintenance_status"]),
            )
        )

    # Shifts
    shifts_df = clean_shift_schedules(pd.read_csv(data_dir / "shift_schedules.csv"))
    for _, row in shifts_df.iterrows():
        db.merge(
            ShiftSchedule(
                shift_id=str(row["shift_id"]),
                plant_id=str(row["plant_id"]),
                production_line=str(row["production_line"]),
                shift_time=str(row["shift_time"]),
                workers_required=int(row["workers_required"]),
                workers_available=int(row["workers_available"]),
                critical_skill_gap=str(row["critical_skill_gap"]),
            )
        )

    # Quality
    qual_df = clean_quality_inspections(pd.read_csv(data_dir / "quality_inspections.csv"))
    for _, row in qual_df.iterrows():
        db.merge(
            Quality(
                batch_id=str(row["batch_id"]),
                plant_id=str(row["plant_id"]),
                machine_id=str(row["machine_id"]),
                production_line=str(row["production_line"]),
                inspected_quantity=int(row["inspected_quantity"]),
                defective_quantity=int(row["defective_quantity"]),
                defect_type=str(row["defect_type"]),
                inspection_date=str(row["inspection_date"]),
            )
        )

    # Inventory
    inv_df = clean_material_inventory(pd.read_csv(data_dir / "material_inventory.csv"))
    for _, row in inv_df.iterrows():
        db.merge(
            Inventory(
                material_id=str(row["material_id"]),
                plant_id=str(row["plant_id"]),
                material_name=str(row["material_name"]),
                production_line=str(row["production_line"]),
                required_quantity=int(row["required_quantity"]),
                available_quantity=int(row["available_quantity"]),
                supplier_status=str(row["supplier_status"]),
                eta_hours=int(row["eta_hours"]),
            )
        )

    db.commit()

    lines = sorted(machines_df["production_line"].unique().tolist())
    report = PreprocessingReport(
        records_ingested=r_stats["initial_count"],
        duplicates_removed=r_stats["duplicates_removed"],
        missing_values_imputed=r_stats["missing_imputed"],
        missing_indicators_preserved=["temp_was_missing", "vibration_was_missing", "pressure_was_missing"],
        timestamps_standardized=r_stats["timestamps_standardized"],
        downtime_reasons_normalized=norm_reasons,
        production_lines_grouped=lines,
        processed_at=datetime.now(timezone.utc).isoformat(),
    )
    LATEST_PREPROCESSING_REPORT = report.to_dict()
    return LATEST_PREPROCESSING_REPORT


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    ensure_sample_csvs(force=False)
    get_engine()  # Load saved ML artifacts (or train once if missing)
    db = SessionLocal()
    try:
        seed_database_from_csvs(db, DATA_DIR, reset=False)
        if db.query(Prediction).count() == 0:
            run_intelligence_pipeline(db, actor_role="System Startup")
    finally:
        db.close()
    logger.info("Nivarana AI API initialized successfully.")
    yield


app = FastAPI(
    title="Nivarana AI API",
    description="Intelligent Manufacturing Early Warning & Production Disruption Intelligence Platform",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def rate_limit_and_log_middleware(request: Request, call_next):
    path = request.url.path
    if path != "/api/health":
        client_ip = request.client.host if request.client else "unknown"
        now_ts = time.monotonic()
        bucket = _RATE_BUCKETS[client_ip]
        while bucket and now_ts - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_PER_MINUTE:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "rate_limit_exceeded",
                    "detail": f"Exceeded {RATE_LIMIT_PER_MINUTE} requests per minute.",
                    "status_code": 429,
                },
            )
        bucket.append(now_ts)

    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    logger.info("%s %s -> %s (%.1fms)", request.method, path, response.status_code, elapsed_ms)
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "detail": exc.detail,
            "status_code": exc.status_code,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "validation_error",
            "detail": str(exc.errors()),
            "status_code": 422,
        },
    )


class LoginRequest(BaseModel):
    email: str
    password: str


class AlertActionRequest(BaseModel):
    action: str  # acknowledge | escalate | resolve | reopen
    escalated_to: Optional[str] = None
    notes: Optional[str] = None


class RecommendationDecisionRequest(BaseModel):
    decision: str  # Approved | Rejected | Completed


class SimulateAnomalyRequest(BaseModel):
    plant_id: str = "PLANT-NORTH"
    machine_id: str = "M-102"
    temperature: float = 94.5
    vibration: float = 8.9
    throughput_rate: float = 72.0


class AssistantRequest(BaseModel):
    question: str
    plant_id: str = "PLANT-NORTH"


class WhatIfRequest(BaseModel):
    plant_id: str = "PLANT-NORTH"
    reroute_to_m102_pct: int = 75
    cross_assign_workers: int = 3
    expedite_material: bool = True
    delay_maintenance_hours: int = 0


def _ensure_plant_exists(db: Session, plant_id: str) -> Plant:
    plant = db.query(Plant).filter(Plant.plant_id == plant_id).first()
    if not plant:
        raise HTTPException(status_code=404, detail=f"Plant '{plant_id}' not found.")
    return plant


def _generate_live_tick_for_plant(db: Session, plant_id: str) -> Dict[str, Any]:
    machines = db.query(Machine).filter(Machine.plant_id == plant_id).all()
    now = datetime.now(timezone.utc)
    threshold_alerts: List[Dict[str, Any]] = []
    readings_snapshot: List[Dict[str, Any]] = []

    for m in machines:
        latest = (
            db.query(MachineReading)
            .filter(MachineReading.machine_id == m.machine_id)
            .order_by(MachineReading.timestamp.desc())
            .first()
        )
        if not latest:
            continue
        if m.machine_id in ("M-101", "M-201"):
            new_temp = round(min(96.5, max(85.0, latest.temperature + random.uniform(-0.2, 0.5))), 1)
            new_vib = round(min(9.6, max(7.0, latest.vibration + random.uniform(-0.1, 0.25))), 2)
            new_speed = round(max(68.0, min(84.0, latest.throughput_rate + random.uniform(-0.8, 0.5))), 1)
        else:
            new_temp = round(max(55.0, min(m.normal_temp_max + 4.0, latest.temperature + random.uniform(-0.35, 0.45))), 1)
            new_vib = round(max(1.2, min(m.normal_vibration_max + 1.2, latest.vibration + random.uniform(-0.15, 0.18))), 2)
            new_speed = round(max(82.0, min(100.0, latest.throughput_rate + random.uniform(-0.6, 0.6))), 1)

        db.add(
            MachineReading(
                plant_id=plant_id,
                machine_id=m.machine_id,
                temperature=new_temp,
                vibration=new_vib,
                pressure=round(latest.pressure + random.uniform(-0.8, 0.8), 1),
                rpm=round(latest.rpm + random.uniform(-12.0, 12.0), 1),
                throughput_rate=new_speed,
                machine_status=latest.machine_status,
                data_source="simulated_stream",
                timestamp=now,
            )
        )
        readings_snapshot.append(
            {
                "machine_id": m.machine_id,
                "temperature": new_temp,
                "vibration": new_vib,
                "throughput_rate": new_speed,
                "timestamp": now.isoformat(),
                "data_source": "simulated_stream",
            }
        )
        if new_temp > m.normal_temp_max + 5.0 or new_vib > m.normal_vibration_max * 1.35:
            threshold_alerts.append(
                {
                    "machine_id": m.machine_id,
                    "message": (
                        f"Threshold crossed on {m.machine_id}: {new_temp}°C (max {m.normal_temp_max}°C), "
                        f"{new_vib} mm/s (limit {m.normal_vibration_max} mm/s)"
                    ),
                }
            )
    db.commit()
    pipeline_res = run_intelligence_pipeline(
        db, actor_role="Telemetry Stream", plant_id=plant_id, log_audit=False
    )
    return {
        "status": "ok",
        "plant_id": plant_id,
        "tick_ts": now.isoformat(),
        "data_source": "simulated_stream",
        "readings": readings_snapshot,
        "threshold_alerts": threshold_alerts,
        "pipeline_result": pipeline_res,
    }


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "Nivarana AI"}


# --- Authentication Endpoints ---
@app.post("/api/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    user = db.query(User).filter(User.email == req.email.strip().lower()).first()
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user)
    db.add(
        AuditLog(
            plant_id=user.plant_id or "PLANT-NORTH",
            actor_user_id=user.user_id,
            actor_role=user.role,
            action_type="USER_LOGIN",
            target_id=user.user_id,
            details=f"{user.name} ({user.role}) signed in.",
            created_at=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "user_id": user.user_id,
            "name": user.name,
            "role": user.role,
            "email": user.email,
        },
    }


@app.get("/api/auth/me")
def get_me(current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    return {
        "user_id": current_user.user_id,
        "name": current_user.name,
        "role": current_user.role,
        "email": current_user.email,
    }


@app.post("/api/auth/logout")
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Dict[str, str]:
    db.add(
        AuditLog(
            plant_id=current_user.plant_id or "PLANT-NORTH",
            actor_user_id=current_user.user_id,
            actor_role=current_user.role,
            action_type="USER_LOGOUT",
            target_id=current_user.user_id,
            details=f"{current_user.name} signed out.",
            created_at=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return {"status": "ok"}


@app.get("/api/plants")
def list_plants(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    plants = db.query(Plant).order_by(Plant.plant_id).all()
    return [
        {
            "plant_id": p.plant_id,
            "plant_name": p.plant_name,
            "location": p.location,
            "industry_focus": p.industry_focus,
        }
        for p in plants
    ]


@app.get("/api/overview")
def get_overview(
    plant_id: str = Query("PLANT-NORTH"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    plant = _ensure_plant_exists(db, plant_id)
    machines = db.query(Machine).filter(Machine.plant_id == plant_id).all()
    productions = db.query(Production).filter(Production.plant_id == plant_id).all()
    alerts = db.query(Alert).filter(Alert.plant_id == plant_id).order_by(Alert.risk_score.desc()).all()
    predictions = db.query(Prediction).filter(Prediction.plant_id == plant_id).all()

    total_target = sum(p.target_quantity for p in productions)
    total_actual = sum(p.actual_quantity for p in productions)
    completion_pct = round((total_actual / max(total_target, 1)) * 100.0, 1)

    running_or_avail = sum(1 for m in machines if m.status in ("Running", "Available"))
    availability_pct = round((running_or_avail / max(len(machines), 1)) * 100.0, 1)

    open_alerts = [a for a in alerts if a.status != "Resolved"]
    critical_disruptions = sum(1 for a in open_alerts if a.severity in ("Critical", "High"))
    top_risks = sorted([a.risk_score for a in open_alerts], reverse=True)
    overall_plant_risk = round(sum(top_risks[:3]) / max(len(top_risks[:3]), 1), 1) if top_risks else 12.0

    line_names = sorted({m.production_line for m in machines})
    line_summaries = []
    for line in line_names:
        line_prods = [p for p in productions if p.production_line == line]
        line_alerts = [a for a in open_alerts if a.production_line == line]
        l_target = sum(p.target_quantity for p in line_prods)
        l_actual = sum(p.actual_quantity for p in line_prods)
        peak_risk = max((a.risk_score for a in line_alerts), default=15.0)
        line_summaries.append(
            {
                "production_line": line,
                "target_quantity": l_target,
                "actual_quantity": l_actual,
                "completion_pct": round((l_actual / max(l_target, 1)) * 100.0, 1),
                "open_alerts": len(line_alerts),
                "peak_risk_score": round(peak_risk, 1),
                "status": "Critical" if peak_risk >= 75 else "At Risk" if peak_risk >= 50 else "Healthy",
            }
        )

    categories = ["Machine Downtime", "Material Shortage", "Quality Deviation", "Workforce Constraint"]
    category_summary = []
    for cat in categories:
        cat_preds = [p for p in predictions if p.category == cat]
        category_summary.append(
            {
                "category": cat,
                "max_risk": round(max((p.risk_score for p in cat_preds), default=0.0), 1),
                "count": len(cat_preds),
                "units_at_risk": sum(p.estimated_units_at_risk for p in cat_preds),
            }
        )

    qualities_all = db.query(Quality).filter(Quality.plant_id == plant_id).all()
    prods_map = {p.machine_id: p for p in productions}
    oee_rows = []
    for m in machines:
        m_reads = (
            db.query(MachineReading)
            .filter(MachineReading.machine_id == m.machine_id)
            .order_by(MachineReading.timestamp.asc())
            .all()
        )
        m_quals = [q for q in qualities_all if q.machine_id == m.machine_id]
        oee_rows.append(compute_machine_oee(m, m_reads, prods_map.get(m.machine_id), m_quals))

    oee_summary = {
        "availability": round(sum(r["availability"] for r in oee_rows) / max(len(oee_rows), 1), 1),
        "performance": round(sum(r["performance"] for r in oee_rows) / max(len(oee_rows), 1), 1),
        "quality": round(sum(r["quality"] for r in oee_rows) / max(len(oee_rows), 1), 1),
        "oee": round(sum(r["oee"] for r in oee_rows) / max(len(oee_rows), 1), 1),
    }

    return {
        "plant": {
            "plant_id": plant.plant_id,
            "plant_name": plant.plant_name,
            "location": plant.location,
            "industry_focus": plant.industry_focus,
        },
        "total_target": total_target,
        "total_actual": total_actual,
        "completion_pct": completion_pct,
        "machine_count": len(machines),
        "machine_availability_pct": availability_pct,
        "active_alerts": len(open_alerts),
        "critical_disruptions": critical_disruptions,
        "overall_plant_risk": overall_plant_risk,
        "oee_summary": oee_summary,
        "line_summaries": line_summaries,
        "category_summary": category_summary,
        "preprocessing_report": LATEST_PREPROCESSING_REPORT,
        "demo_disclaimer": "Synthetic/demo predictions & telemetry estimates — not validated live industrial forecasts.",
    }


@app.get("/api/machines")
def get_machines(
    plant_id: str = Query("PLANT-NORTH"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    _ensure_plant_exists(db, plant_id)
    machines = db.query(Machine).filter(Machine.plant_id == plant_id).order_by(Machine.machine_id).all()
    prods = {p.machine_id: p for p in db.query(Production).filter(Production.plant_id == plant_id).all()}
    maints = {m.machine_id: m for m in db.query(Maintenance).filter(Maintenance.plant_id == plant_id).all()}
    preds = {
        p.machine_id: p
        for p in db.query(Prediction)
        .filter(
            Prediction.plant_id == plant_id,
            Prediction.machine_id.isnot(None),
            Prediction.category == "Machine Downtime",
        )
        .all()
    }
    qualities_all = db.query(Quality).filter(Quality.plant_id == plant_id).all()
    ml_eng = get_engine()

    result = []
    for m in machines:
        readings = (
            db.query(MachineReading)
            .filter(MachineReading.machine_id == m.machine_id)
            .order_by(MachineReading.timestamp.asc())
            .all()
        )
        latest = readings[-1] if readings else None
        pred = preds.get(m.machine_id)
        prod = prods.get(m.machine_id)
        maint = maints.get(m.machine_id)
        m_quals = [q for q in qualities_all if q.machine_id == m.machine_id]
        oee = compute_machine_oee(m, readings, prod, m_quals)
        comp_pred = ml_eng.predict_component_failure(m, readings, maint)

        result.append(
            {
                "machine_id": m.machine_id,
                "plant_id": m.plant_id,
                "machine_name": m.machine_name,
                "production_line": m.production_line,
                "machine_type": m.machine_type,
                "status": m.status,
                "oee": oee,
                "component_prediction": comp_pred,
                "thresholds": {
                    "temp_min": m.normal_temp_min,
                    "temp_max": m.normal_temp_max,
                    "vibration_max": m.normal_vibration_max,
                    "pressure_min": m.normal_pressure_min,
                    "pressure_max": m.normal_pressure_max,
                },
                "latest_reading": {
                    "temperature": latest.temperature,
                    "vibration": latest.vibration,
                    "pressure": latest.pressure,
                    "rpm": latest.rpm,
                    "throughput_rate": latest.throughput_rate,
                    "data_source": latest.data_source,
                    "temp_was_missing": latest.temp_was_missing,
                    "timestamp": latest.timestamp.isoformat(),
                }
                if latest
                else None,
                "production": {
                    "production_id": prod.production_id,
                    "order_priority": prod.order_priority,
                    "target_quantity": prod.target_quantity,
                    "actual_quantity": prod.actual_quantity,
                    "production_status": prod.production_status,
                    "downtime_reason": prod.downtime_reason,
                }
                if prod
                else None,
                "maintenance": {
                    "last_maintenance": maint.last_maintenance,
                    "days_since_maintenance": maint.days_since_maintenance,
                    "issue_type": maint.issue_type,
                    "issue_notes": maint.issue_notes,
                    "maintenance_status": maint.maintenance_status,
                }
                if maint
                else None,
                "prediction": {
                    "risk_score": pred.risk_score,
                    "severity": pred.severity,
                    "is_anomaly": pred.is_anomaly,
                    "anomaly_score": pred.anomaly_score,
                    "disruption_probability": pred.disruption_probability,
                    "business_impact_score": pred.business_impact_score,
                    "estimated_units_at_risk": pred.estimated_units_at_risk,
                    "prediction_window": pred.prediction_window,
                    "model_version": pred.model_version,
                    "predicted_at": pred.created_at.isoformat() if pred.created_at else None,
                    "prediction_reason": pred.prediction_reason,
                    "feature_contributions": json.loads(pred.feature_contributions_json or "[]"),
                }
                if pred
                else None,
                "history": [
                    {
                        "time": r.timestamp.strftime("%H:%M:%S") if r.data_source == "simulated_stream" else r.timestamp.strftime("%H:%M"),
                        "temperature": r.temperature,
                        "vibration": r.vibration,
                        "pressure": r.pressure,
                        "throughput_rate": r.throughput_rate,
                    }
                    for r in readings[-16:]
                ],
            }
        )
    return result


@app.get("/api/alerts")
def get_alerts(
    plant_id: str = Query("PLANT-NORTH"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _ensure_plant_exists(db, plant_id)
    alerts = db.query(Alert).filter(Alert.plant_id == plant_id).order_by(Alert.risk_score.desc()).all()
    alert_ids = [a.alert_id for a in alerts]
    recs = db.query(Recommendation).filter(Recommendation.alert_id.in_(alert_ids)).all() if alert_ids else []
    recs_by_alert: Dict[str, List[Dict[str, Any]]] = {}
    for rc in recs:
        recs_by_alert.setdefault(rc.alert_id, []).append(
            {
                "recommendation_id": rc.recommendation_id,
                "action": rc.action,
                "owner_role": rc.owner_role,
                "expected_outcome": rc.expected_outcome,
                "approval_status": rc.approval_status,
                "approved_by": rc.approved_by,
            }
        )

    audit_logs = (
        db.query(AuditLog)
        .filter((AuditLog.plant_id == plant_id) | (AuditLog.plant_id == "ALL_PLANTS"))
        .order_by(AuditLog.created_at.desc())
        .limit(25)
        .all()
    )

    return {
        "alerts": [
            {
                "alert_id": a.alert_id,
                "plant_id": a.plant_id,
                "machine_id": a.machine_id,
                "production_line": a.production_line,
                "category": a.category,
                "title": a.title,
                "severity": a.severity,
                "risk_score": a.risk_score,
                "root_cause": a.root_cause,
                "business_impact": a.business_impact,
                "ai_explanation": a.ai_explanation,
                "status": a.status,
                "assigned_role": a.assigned_role,
                "escalated_to": a.escalated_to,
                "resolution_notes": a.resolution_notes,
                "created_at": a.created_at.isoformat(),
                "updated_at": a.updated_at.isoformat(),
                "recommendations": recs_by_alert.get(a.alert_id, []),
            }
            for a in alerts
        ],
        "audit_logs": [
            {
                "log_id": l.log_id,
                "plant_id": l.plant_id,
                "actor_user_id": l.actor_user_id,
                "actor_role": l.actor_role,
                "action_type": l.action_type,
                "target_id": l.target_id,
                "details": l.details,
                "created_at": l.created_at.isoformat(),
            }
            for l in audit_logs
        ],
    }


@app.post("/api/alerts/{alert_id}/action")
def update_alert_action(
    alert_id: str,
    req: AlertActionRequest,
    current_user: User = Depends(require_roles(*ALL_ROLES)),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    alert = db.query(Alert).filter(Alert.alert_id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    action = req.action.lower().strip()
    now = datetime.now(timezone.utc)
    if action == "acknowledge":
        alert.status = "Acknowledged"
        detail = f"Alert acknowledged by {current_user.name} ({current_user.role})."
    elif action == "escalate":
        alert.status = "Escalated"
        alert.escalated_to = req.escalated_to or "Plant Manager & Senior Maintenance Lead"
        detail = f"Alert escalated to {alert.escalated_to} by {current_user.name} ({current_user.role})."
    elif action == "resolve":
        alert.status = "Resolved"
        alert.resolution_notes = req.notes or "Preventive action completed and telemetry stabilized."
        detail = f"Alert resolved by {current_user.name} ({current_user.role}): {alert.resolution_notes}"
    elif action == "reopen":
        alert.status = "Open"
        detail = f"Alert reopened by {current_user.name} ({current_user.role})."
    else:
        raise HTTPException(status_code=400, detail="Unsupported alert action")

    alert.updated_at = now
    db.add(
        AuditLog(
            plant_id=alert.plant_id,
            actor_user_id=current_user.user_id,
            actor_role=current_user.role,
            action_type=f"ALERT_{action.upper()}",
            target_id=alert_id,
            details=detail,
            created_at=now,
        )
    )
    db.commit()
    return {"status": "ok", "alert_id": alert_id, "new_status": alert.status}


@app.post("/api/recommendations/{rec_id}/decision")
def decide_recommendation(
    rec_id: str,
    req: RecommendationDecisionRequest,
    current_user: User = Depends(require_roles(*ALL_ROLES)),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    rec = db.query(Recommendation).filter(Recommendation.recommendation_id == rec_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found")

    if req.decision not in ("Approved", "Rejected", "Completed"):
        raise HTTPException(status_code=400, detail="Decision must be Approved, Rejected, or Completed")

    # Strict RBAC: Only Plant Manager may Approve or Reject recommendations
    if req.decision in ("Approved", "Rejected") and current_user.role != "Plant Manager":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a Plant Manager is authorized to Approve or Reject recommendations.",
        )

    rec.approval_status = req.decision
    rec.approved_by = f"{current_user.name} ({current_user.role})"
    plant_id = rec.alert.plant_id if rec.alert else "PLANT-NORTH"
    db.add(
        AuditLog(
            plant_id=plant_id,
            actor_user_id=current_user.user_id,
            actor_role=current_user.role,
            action_type=f"RECOMMENDATION_{req.decision.upper()}",
            target_id=rec_id,
            details=f"{current_user.name} ({current_user.role}) marked recommendation '{rec.action[:60]}...' as {req.decision}.",
            created_at=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return {"status": "ok", "recommendation_id": rec_id, "approval_status": rec.approval_status}


@app.get("/api/operations")
def get_operations(
    plant_id: str = Query("PLANT-NORTH"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _ensure_plant_exists(db, plant_id)
    inventory = db.query(Inventory).filter(Inventory.plant_id == plant_id).all()
    quality = db.query(Quality).filter(Quality.plant_id == plant_id).all()
    shifts = db.query(ShiftSchedule).filter(ShiftSchedule.plant_id == plant_id).all()
    predictions = db.query(Prediction).filter(Prediction.plant_id == plant_id).order_by(Prediction.risk_score.desc()).all()

    return {
        "plant_id": plant_id,
        "inventory": [
            {
                "material_id": i.material_id,
                "material_name": i.material_name,
                "production_line": i.production_line,
                "required_quantity": i.required_quantity,
                "available_quantity": i.available_quantity,
                "supplier_status": i.supplier_status,
                "eta_hours": i.eta_hours,
            }
            for i in inventory
        ],
        "quality": [
            {
                "batch_id": q.batch_id,
                "machine_id": q.machine_id,
                "production_line": q.production_line,
                "inspected_quantity": q.inspected_quantity,
                "defective_quantity": q.defective_quantity,
                "defect_rate_pct": round((q.defective_quantity / max(q.inspected_quantity, 1)) * 100.0, 1),
                "defect_type": q.defect_type,
                "inspection_date": q.inspection_date,
            }
            for q in quality
        ],
        "shifts": [
            {
                "shift_id": s.shift_id,
                "production_line": s.production_line,
                "shift_time": s.shift_time,
                "workers_required": s.workers_required,
                "workers_available": s.workers_available,
                "critical_skill_gap": s.critical_skill_gap,
            }
            for s in shifts
        ],
        "predictions": [
            {
                "prediction_id": p.prediction_id,
                "entity_label": p.entity_label,
                "category": p.category,
                "risk_score": p.risk_score,
                "severity": p.severity,
                "disruption_probability": p.disruption_probability,
                "business_impact_score": p.business_impact_score,
                "estimated_units_at_risk": p.estimated_units_at_risk,
                "model_version": p.model_version,
                "prediction_reason": p.prediction_reason,
                "feature_contributions": json.loads(p.feature_contributions_json or "[]"),
            }
            for p in predictions
        ],
    }


@app.post("/api/ingest/upload")
async def upload_csv(
    dataset_type: str = Form("machine_status"),
    plant_id: str = Form("PLANT-NORTH"),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("Plant Manager", "Production Supervisor")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    global LATEST_PREPROCESSING_REPORT
    _ensure_plant_exists(db, plant_id)

    filename = file.filename or ""
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted.")

    content = await file.read()
    if len(content) > MAX_CSV_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"CSV file exceeds maximum size of {MAX_CSV_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )

    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV file: {exc}")

    if df.empty:
        raise HTTPException(status_code=400, detail="Uploaded CSV is empty")

    try:
        rows_applied = 0
        if dataset_type == "machines":
            cleaned = clean_machines(df, default_plant_id=plant_id)
            for _, row in cleaned.iterrows():
                db.merge(
                    Machine(
                        machine_id=str(row["machine_id"]),
                        plant_id=str(row["plant_id"]),
                        machine_name=str(row["machine_name"]),
                        production_line=str(row["production_line"]),
                        machine_type=str(row["machine_type"]),
                        normal_temp_min=float(row["normal_temp_min"]),
                        normal_temp_max=float(row["normal_temp_max"]),
                        normal_vibration_max=float(row["normal_vibration_max"]),
                        normal_pressure_min=float(row["normal_pressure_min"]),
                        normal_pressure_max=float(row["normal_pressure_max"]),
                        status=str(row["status"]),
                        criticality_weight=float(row["criticality_weight"]),
                    )
                )
                rows_applied += 1
            LATEST_PREPROCESSING_REPORT = {
                "records_ingested": len(df),
                "duplicates_removed": len(df) - len(cleaned),
                "missing_values_imputed": 0,
                "missing_indicators_preserved": [],
                "timestamps_standardized": 0,
                "downtime_reasons_normalized": 0,
                "production_lines_grouped": sorted(cleaned["production_line"].unique().tolist()),
                "processed_at": datetime.now(timezone.utc).isoformat(),
            }
        elif dataset_type == "machine_status":
            cleaned, stats = clean_machine_readings(df, default_plant_id=plant_id)
            machines_map = {m.machine_id: m.plant_id for m in db.query(Machine).all()}
            for _, row in cleaned.iterrows():
                mid = str(row["machine_id"])
                if mid not in machines_map:
                    raise ValueError(f"Unknown machine_id '{mid}' in machine_status CSV.")
                db.add(
                    MachineReading(
                        plant_id=machines_map[mid],
                        machine_id=mid,
                        temperature=float(row["temperature"]),
                        vibration=float(row["vibration"]),
                        pressure=float(row["pressure"]),
                        rpm=float(row["rpm"]),
                        throughput_rate=float(row["throughput_rate"]),
                        machine_status=str(row["machine_status"]),
                        data_source="uploaded_csv",
                        temp_was_missing=bool(row["temp_was_missing"]),
                        vibration_was_missing=bool(row["vibration_was_missing"]),
                        pressure_was_missing=bool(row["pressure_was_missing"]),
                        timestamp=row["timestamp_norm"],
                    )
                )
                rows_applied += 1
            LATEST_PREPROCESSING_REPORT = {
                "records_ingested": stats["initial_count"],
                "duplicates_removed": stats["duplicates_removed"],
                "missing_values_imputed": stats["missing_imputed"],
                "missing_indicators_preserved": ["temp_was_missing", "vibration_was_missing", "pressure_was_missing"],
                "timestamps_standardized": rows_applied,
                "downtime_reasons_normalized": LATEST_PREPROCESSING_REPORT.get("downtime_reasons_normalized", 0),
                "production_lines_grouped": LATEST_PREPROCESSING_REPORT.get("production_lines_grouped", []),
                "processed_at": datetime.now(timezone.utc).isoformat(),
            }
        elif dataset_type == "production_logs":
            cleaned, norm_count = clean_production_logs(df, default_plant_id=plant_id)
            machines_map = {m.machine_id: m.plant_id for m in db.query(Machine).all()}
            for _, row in cleaned.iterrows():
                mid = str(row["machine_id"])
                if mid not in machines_map:
                    raise ValueError(f"Unknown machine_id '{mid}' in production_logs CSV.")
                db.merge(
                    Production(
                        production_id=str(row["production_id"]),
                        plant_id=machines_map[mid],
                        machine_id=mid,
                        production_line=str(row["production_line"]),
                        order_priority=str(row["order_priority"]),
                        target_quantity=int(row["target_quantity"]),
                        actual_quantity=int(row["actual_quantity"]),
                        production_date=str(row["production_date"]),
                        production_status=str(row["production_status"]),
                        downtime_reason=str(row["downtime_reason"]),
                    )
                )
                rows_applied += 1
            LATEST_PREPROCESSING_REPORT["downtime_reasons_normalized"] = norm_count
            LATEST_PREPROCESSING_REPORT["records_ingested"] = len(df)
            LATEST_PREPROCESSING_REPORT["processed_at"] = datetime.now(timezone.utc).isoformat()
        elif dataset_type == "maintenance_records":
            cleaned = clean_maintenance_records(df, default_plant_id=plant_id)
            machines_map = {m.machine_id: m.plant_id for m in db.query(Machine).all()}
            for _, row in cleaned.iterrows():
                mid = str(row["machine_id"])
                if mid not in machines_map:
                    raise ValueError(f"Unknown machine_id '{mid}' in maintenance_records CSV.")
                db.merge(
                    Maintenance(
                        maintenance_id=str(row["maintenance_id"]),
                        plant_id=machines_map[mid],
                        machine_id=mid,
                        last_maintenance=str(row["last_maintenance"]),
                        days_since_maintenance=int(row["days_since_maintenance"]),
                        issue_type=str(row["issue_type"]),
                        issue_notes=str(row["issue_notes"]),
                        maintenance_status=str(row["maintenance_status"]),
                    )
                )
                rows_applied += 1
        elif dataset_type == "material_inventory":
            cleaned = clean_material_inventory(df, default_plant_id=plant_id)
            for _, row in cleaned.iterrows():
                db.merge(
                    Inventory(
                        material_id=str(row["material_id"]),
                        plant_id=str(row["plant_id"]),
                        material_name=str(row["material_name"]),
                        production_line=str(row["production_line"]),
                        required_quantity=int(row["required_quantity"]),
                        available_quantity=int(row["available_quantity"]),
                        supplier_status=str(row["supplier_status"]),
                        eta_hours=int(row["eta_hours"]),
                    )
                )
                rows_applied += 1
        elif dataset_type == "quality_inspections":
            cleaned = clean_quality_inspections(df, default_plant_id=plant_id)
            machines_map = {m.machine_id: m.plant_id for m in db.query(Machine).all()}
            for _, row in cleaned.iterrows():
                mid = str(row["machine_id"])
                if mid not in machines_map:
                    raise ValueError(f"Unknown machine_id '{mid}' in quality_inspections CSV.")
                db.merge(
                    Quality(
                        batch_id=str(row["batch_id"]),
                        plant_id=machines_map[mid],
                        machine_id=mid,
                        production_line=str(row["production_line"]),
                        inspected_quantity=int(row["inspected_quantity"]),
                        defective_quantity=int(row["defective_quantity"]),
                        defect_type=str(row["defect_type"]),
                        inspection_date=str(row["inspection_date"]),
                    )
                )
                rows_applied += 1
        elif dataset_type == "shift_schedules":
            cleaned = clean_shift_schedules(df, default_plant_id=plant_id)
            for _, row in cleaned.iterrows():
                db.merge(
                    ShiftSchedule(
                        shift_id=str(row["shift_id"]),
                        plant_id=str(row["plant_id"]),
                        production_line=str(row["production_line"]),
                        shift_time=str(row["shift_time"]),
                        workers_required=int(row["workers_required"]),
                        workers_available=int(row["workers_available"]),
                        critical_skill_gap=str(row["critical_skill_gap"]),
                    )
                )
                rows_applied += 1
        else:
            raise ValueError(f"Unsupported dataset_type '{dataset_type}'")

        db.flush()
        db.add(
            AuditLog(
                plant_id=plant_id,
                actor_user_id=current_user.user_id,
                actor_role=current_user.role,
                action_type="CSV_UPLOAD",
                target_id=filename,
                details=f"Ingested {dataset_type} CSV ({rows_applied} rows) by {current_user.name}.",
                created_at=datetime.now(timezone.utc),
            )
        )
        pipeline_result = run_intelligence_pipeline(
            db,
            actor_role=current_user.role,
            actor_user_id=current_user.user_id,
            plant_id=plant_id,
            log_audit=False,
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        db.rollback()
        logger.exception("CSV ingestion rolled back due to unexpected error")
        raise HTTPException(status_code=500, detail=f"Ingestion failed and transaction rolled back: {exc}")

    return {
        "status": "ok",
        "dataset_type": dataset_type,
        "rows_applied": rows_applied,
        "preprocessing_report": LATEST_PREPROCESSING_REPORT,
        "pipeline_result": pipeline_result,
    }


@app.post("/api/simulate/anomaly")
def simulate_anomaly(
    req: SimulateAnomalyRequest,
    current_user: User = Depends(require_roles(*ALL_ROLES)),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    machine = db.query(Machine).filter(Machine.machine_id == req.machine_id).first()
    if not machine:
        raise HTTPException(status_code=404, detail="Machine not found")

    now = datetime.now(timezone.utc)
    for idx, factor in enumerate([0.45, 0.75, 1.0], start=1):
        ts = now + timedelta(minutes=idx * 10)
        db.add(
            MachineReading(
                plant_id=machine.plant_id,
                machine_id=machine.machine_id,
                temperature=round(72.0 + (req.temperature - 72.0) * factor, 1),
                vibration=round(3.0 + (req.vibration - 3.0) * factor, 2),
                pressure=118.0,
                rpm=round(1440.0 - 160.0 * factor, 1),
                throughput_rate=round(98.0 - (98.0 - req.throughput_rate) * factor, 1),
                machine_status="Running",
                data_source="simulated_stream",
                timestamp=ts,
            )
        )
    db.add(
        AuditLog(
            plant_id=machine.plant_id,
            actor_user_id=current_user.user_id,
            actor_role=current_user.role,
            action_type="ANOMALY_INJECTED",
            target_id=machine.machine_id,
            details=f"Simulated thermal/vibration spike on {machine.machine_id}: {req.temperature}°C, {req.vibration} mm/s.",
            created_at=now,
        )
    )
    db.commit()
    pipeline_result = run_intelligence_pipeline(
        db, actor_role=current_user.role, actor_user_id=current_user.user_id, plant_id=machine.plant_id
    )
    return {"status": "ok", "machine_id": machine.machine_id, "plant_id": machine.plant_id, "pipeline_result": pipeline_result}


@app.post("/api/reset")
def reset_demo(
    current_user: User = Depends(require_roles("Plant Manager", "Production Supervisor")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    ensure_sample_csvs(force=True)
    db.query(AuditLog).delete()
    db.commit()
    report = seed_database_from_csvs(db, DATA_DIR, reset=True)
    pipeline_result = run_intelligence_pipeline(
        db, actor_role=current_user.role, actor_user_id=current_user.user_id
    )
    return {"status": "ok", "preprocessing_report": report, "pipeline_result": pipeline_result}


@app.post("/api/assistant")
def ask_assistant(
    req: AssistantRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    _ensure_plant_exists(db, req.plant_id)
    return answer_plant_question(req.question, current_user.role, db, plant_id=req.plant_id)


@app.post("/api/simulate/whatif")
def simulate_whatif(
    req: WhatIfRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _ensure_plant_exists(db, req.plant_id)
    return run_whatif_simulation(
        db,
        plant_id=req.plant_id,
        reroute_to_m102_pct=max(0, min(100, req.reroute_to_m102_pct)),
        cross_assign_workers=max(0, min(5, req.cross_assign_workers)),
        expedite_material=req.expedite_material,
        delay_maintenance_hours=max(0, min(12, req.delay_maintenance_hours)),
    )


@app.get("/api/insights/nlp")
def get_nlp_note_insights(
    plant_id: str = Query("PLANT-NORTH"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    _ensure_plant_exists(db, plant_id)
    return extract_textual_note_signals(db, plant_id=plant_id)


@app.get("/api/handover-brief")
def get_handover_brief(
    plant_id: str = Query("PLANT-NORTH"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _ensure_plant_exists(db, plant_id)
    return build_shift_handover_brief(db, current_user.role, plant_id=plant_id)


@app.get("/api/model/health")
def model_health(
    plant_id: Optional[str] = Query(None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return get_model_health_summary(db, plant_id=plant_id)


@app.post("/api/model/retrain")
def retrain_models(
    current_user: User = Depends(require_roles("Plant Manager")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    metadata = train_and_evaluate_models()
    get_engine(force_reload=True)
    pipeline_res = run_intelligence_pipeline(
        db, actor_role=current_user.role, actor_user_id=current_user.user_id
    )
    return {"status": "ok", "metadata": metadata, "pipeline_result": pipeline_res}


@app.post("/api/stream/tick")
def stream_telemetry_tick(
    plant_id: str = Query("PLANT-NORTH"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _ensure_plant_exists(db, plant_id)
    return _generate_live_tick_for_plant(db, plant_id)


@app.websocket("/ws/telemetry/{plant_id}")
async def websocket_telemetry(websocket: WebSocket, plant_id: str):
    token = websocket.query_params.get("token")
    claims = decode_token_optional(token)
    if not claims:
        await websocket.close(code=1008, reason="Authentication token required")
        return

    db = SessionLocal()
    try:
        plant = db.query(Plant).filter(Plant.plant_id == plant_id).first()
        if not plant:
            await websocket.close(code=1008, reason="Unknown plant_id")
            return
    finally:
        db.close()

    await websocket.accept()
    try:
        while True:
            db = SessionLocal()
            try:
                payload = _generate_live_tick_for_plant(db, plant_id)
            finally:
                db.close()
            await websocket.send_json(payload)
            await asyncio.sleep(3.5)
    except WebSocketDisconnect:
        logger.info("WebSocket telemetry client disconnected for %s", plant_id)
