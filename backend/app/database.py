from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from .config import DATABASE_URL

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Plant(Base):
    __tablename__ = "plants"

    plant_id = Column(String, primary_key=True, index=True)
    plant_name = Column(String, nullable=False)
    location = Column(String, nullable=False)
    industry_focus = Column(String, nullable=False)


class User(Base):
    __tablename__ = "users"

    user_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    role = Column(String, nullable=False)  # Plant Manager | Production Supervisor | Maintenance Engineer
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=True)


class Machine(Base):
    __tablename__ = "machines"

    machine_id = Column(String, primary_key=True, index=True)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=False, index=True)
    machine_name = Column(String, nullable=False)
    production_line = Column(String, nullable=False, index=True)
    machine_type = Column(String, nullable=False)
    normal_temp_min = Column(Float, default=65.0)
    normal_temp_max = Column(Float, default=75.0)
    normal_vibration_max = Column(Float, default=4.5)
    normal_pressure_min = Column(Float, default=95.0)
    normal_pressure_max = Column(Float, default=120.0)
    status = Column(String, default="Running")
    criticality_weight = Column(Float, default=0.8)

    readings = relationship("MachineReading", back_populates="machine", cascade="all, delete-orphan")
    productions = relationship("Production", back_populates="machine", cascade="all, delete-orphan")
    maintenance_records = relationship("Maintenance", back_populates="machine", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="machine", cascade="all, delete-orphan")


class Production(Base):
    __tablename__ = "production"

    production_id = Column(String, primary_key=True, index=True)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=False, index=True)
    machine_id = Column(String, ForeignKey("machines.machine_id"), nullable=False, index=True)
    production_line = Column(String, nullable=False)
    order_priority = Column(String, default="Standard")  # Urgent | High | Standard
    target_quantity = Column(Integer, nullable=False)
    actual_quantity = Column(Integer, nullable=False)
    production_date = Column(String, nullable=False)
    production_status = Column(String, nullable=False)
    downtime_reason = Column(String, default="None")

    machine = relationship("Machine", back_populates="productions")


class MachineReading(Base):
    __tablename__ = "machine_readings"
    __table_args__ = (
        Index("idx_readings_plant_machine_ts", "plant_id", "machine_id", "timestamp"),
    )

    reading_id = Column(Integer, primary_key=True, autoincrement=True)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=False, index=True)
    machine_id = Column(String, ForeignKey("machines.machine_id"), nullable=False, index=True)
    temperature = Column(Float, nullable=False)
    vibration = Column(Float, nullable=False)
    pressure = Column(Float, nullable=False)
    rpm = Column(Float, default=1450.0)
    throughput_rate = Column(Float, default=100.0)
    machine_status = Column(String, default="Running")
    data_source = Column(String, default="synthetic_csv")  # synthetic_csv | simulated_stream | uploaded_csv
    temp_was_missing = Column(Boolean, default=False)
    vibration_was_missing = Column(Boolean, default=False)
    pressure_was_missing = Column(Boolean, default=False)
    timestamp = Column(DateTime, default=utcnow, index=True)

    machine = relationship("Machine", back_populates="readings")


class Maintenance(Base):
    __tablename__ = "maintenance"

    maintenance_id = Column(String, primary_key=True, index=True)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=False, index=True)
    machine_id = Column(String, ForeignKey("machines.machine_id"), nullable=False, index=True)
    last_maintenance = Column(String, nullable=False)
    days_since_maintenance = Column(Integer, default=15)
    issue_type = Column(String, nullable=False)
    issue_notes = Column(Text, default="")
    maintenance_status = Column(String, nullable=False)  # Completed | Pending | Overdue

    machine = relationship("Machine", back_populates="maintenance_records")


class ShiftSchedule(Base):
    __tablename__ = "shift_schedules"

    shift_id = Column(String, primary_key=True, index=True)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=False, index=True)
    production_line = Column(String, nullable=False)
    shift_time = Column(String, nullable=False)
    workers_required = Column(Integer, nullable=False)
    workers_available = Column(Integer, nullable=False)
    critical_skill_gap = Column(String, default="None")


class Inventory(Base):
    __tablename__ = "inventory"

    material_id = Column(String, primary_key=True, index=True)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=False, index=True)
    material_name = Column(String, nullable=False)
    production_line = Column(String, nullable=False)
    required_quantity = Column(Integer, nullable=False)
    available_quantity = Column(Integer, nullable=False)
    supplier_status = Column(String, nullable=False)  # On Time | Delayed | At Risk
    eta_hours = Column(Integer, default=0)


class Quality(Base):
    __tablename__ = "quality"

    batch_id = Column(String, primary_key=True, index=True)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=False, index=True)
    machine_id = Column(String, ForeignKey("machines.machine_id"), nullable=False)
    production_line = Column(String, nullable=False)
    inspected_quantity = Column(Integer, nullable=False)
    defective_quantity = Column(Integer, nullable=False)
    defect_type = Column(String, nullable=False)
    inspection_date = Column(String, nullable=False)


class Prediction(Base):
    __tablename__ = "predictions"

    prediction_id = Column(String, primary_key=True, index=True)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=False, index=True)
    machine_id = Column(String, ForeignKey("machines.machine_id"), nullable=True, index=True)
    entity_label = Column(String, nullable=False)
    category = Column(String, nullable=False)
    anomaly_score = Column(Float, nullable=False)
    is_anomaly = Column(Boolean, default=False)
    disruption_probability = Column(Float, nullable=False)
    business_impact_score = Column(Float, nullable=False)
    risk_score = Column(Float, nullable=False)
    severity = Column(String, nullable=False)
    estimated_units_at_risk = Column(Integer, default=0)
    prediction_window = Column(String, default="Next 4–8 hours (Demo Estimate)")
    model_version = Column(String, default="v2.0")
    prediction_reason = Column(Text, nullable=False)
    feature_contributions_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=utcnow)

    machine = relationship("Machine", back_populates="predictions")
    alerts = relationship("Alert", back_populates="prediction", cascade="all, delete-orphan")


class Alert(Base):
    __tablename__ = "alerts"

    alert_id = Column(String, primary_key=True, index=True)
    plant_id = Column(String, ForeignKey("plants.plant_id"), nullable=False, index=True)
    prediction_id = Column(String, ForeignKey("predictions.prediction_id"), nullable=False)
    machine_id = Column(String, nullable=True, index=True)
    production_line = Column(String, nullable=False)
    category = Column(String, nullable=False)
    title = Column(String, nullable=False)
    severity = Column(String, nullable=False)
    risk_score = Column(Float, nullable=False)
    root_cause = Column(Text, nullable=False)
    business_impact = Column(Text, nullable=False)
    ai_explanation = Column(Text, nullable=False)
    status = Column(String, default="Open")  # Open | Acknowledged | Escalated | Resolved
    assigned_role = Column(String, default="Maintenance Engineer")
    escalated_to = Column(String, nullable=True)
    resolution_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow)

    prediction = relationship("Prediction", back_populates="alerts")
    recommendations = relationship("Recommendation", back_populates="alert", cascade="all, delete-orphan")


class Recommendation(Base):
    __tablename__ = "recommendations"

    recommendation_id = Column(String, primary_key=True, index=True)
    alert_id = Column(String, ForeignKey("alerts.alert_id"), nullable=False)
    action = Column(Text, nullable=False)
    owner_role = Column(String, nullable=False)
    expected_outcome = Column(String, nullable=False)
    approval_status = Column(String, default="Pending")  # Pending | Approved | Rejected | Completed
    approved_by = Column(String, nullable=True)

    alert = relationship("Alert", back_populates="recommendations")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id = Column(Integer, primary_key=True, autoincrement=True)
    plant_id = Column(String, nullable=False, default="PLANT-NORTH", index=True)
    actor_user_id = Column(String, nullable=True)
    actor_role = Column(String, nullable=False)
    action_type = Column(String, nullable=False)
    target_id = Column(String, nullable=False)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow, index=True)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
