import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sqlalchemy.orm import Session
from xgboost import XGBClassifier

from .config import ARTIFACTS_DIR, DATA_DIR
from .data_generator import ensure_sample_csvs
from .database import (
    Alert,
    AuditLog,
    Inventory,
    Machine,
    MachineReading,
    Maintenance,
    Prediction,
    Production,
    Quality,
    Recommendation,
    ShiftSchedule,
)

COMPONENT_CLASSES = ["none", "bearing", "cooling_valve", "heater", "spindle"]
COST_AWARE_THRESHOLDS = {
    "bearing": 0.26,
    "cooling_valve": 0.25,
    "heater": 0.28,
    "spindle": 0.28,
}
FEATURE_COLUMNS = [
    "temp_excess",
    "vib_ratio",
    "pressure_dev",
    "throughput_drop",
    "maint_norm",
    "temp_slope",
    "vib_slope",
    "vib_std",
]
RF_FEATURES = FEATURE_COLUMNS[:5]
PIPELINE_VERSION = "v2." + hashlib.sha256("|".join(FEATURE_COLUMNS).encode("utf-8")).hexdigest()[:10]


def _severity_from_score(score: float) -> str:
    if score >= 75.0:
        return "Critical"
    if score >= 55.0:
        return "High"
    if score >= 30.0:
        return "Medium"
    return "Low"


def train_and_evaluate_models(
    training_csv: Optional[Path] = None,
    artifacts_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Train IsolationForest, RandomForest, and XGBoost on historical dataset with train/test split,
    compute precision/recall/F1/ROC-AUC & confusion matrices, and persist artifacts to disk."""
    ensure_sample_csvs(force=False)
    csv_path = training_csv or (DATA_DIR / "historical_training.csv")
    out_dir = artifacts_dir or ARTIFACTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(csv_path)
    X_all = df[FEATURE_COLUMNS].values.astype(float)
    X_rf = df[RF_FEATURES].values.astype(float)
    y_bin = df["disrupted"].values.astype(int)
    class_to_idx = {c: i for i, c in enumerate(COMPONENT_CLASSES)}
    y_multi = df["component_class"].map(class_to_idx).values.astype(int)

    # Stratified train/test split (80% train, 20% held-out test)
    (
        X_train,
        X_test,
        X_rf_train,
        X_rf_test,
        y_bin_train,
        y_bin_test,
        y_multi_train,
        y_multi_test,
    ) = train_test_split(
        X_all,
        X_rf,
        y_bin,
        y_multi,
        test_size=0.20,
        stratify=y_multi,
        random_state=42,
    )

    # 1. Anomaly Detection (fit on healthy training rows only)
    healthy_train = X_rf_train[y_bin_train == 0]
    anomaly_model = IsolationForest(contamination=0.06, random_state=42)
    anomaly_model.fit(healthy_train)

    # 2. Binary Disruption Prediction (RandomForest)
    rf_model = RandomForestClassifier(n_estimators=120, max_depth=6, random_state=42)
    rf_model.fit(X_rf_train, y_bin_train)
    rf_pred = rf_model.predict(X_rf_test)
    rf_prob = rf_model.predict_proba(X_rf_test)[:, 1]
    rf_metrics = {
        "precision": round(float(precision_score(y_bin_test, rf_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_bin_test, rf_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_bin_test, rf_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_bin_test, rf_prob)), 4),
        "confusion_matrix": confusion_matrix(y_bin_test, rf_pred).tolist(),
        "labels": ["Healthy (0)", "Disrupted (1)"],
    }

    # 3. 5-Class Component Failure Classifier (XGBoost)
    xgb_model = XGBClassifier(
        n_estimators=90,
        max_depth=4,
        learning_rate=0.08,
        subsample=0.8,
        colsample_bytree=0.8,
        eval_metric="mlogloss",
        random_state=42,
    )
    xgb_model.fit(X_train, y_multi_train)
    xgb_pred = xgb_model.predict(X_test)
    xgb_prob = xgb_model.predict_proba(X_test)
    xgb_metrics = {
        "precision_macro": round(float(precision_score(y_multi_test, xgb_pred, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_multi_test, xgb_pred, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_multi_test, xgb_pred, average="macro", zero_division=0)), 4),
        "roc_auc_ovr": round(float(roc_auc_score(y_multi_test, xgb_prob, multi_class="ovr")), 4),
        "confusion_matrix": confusion_matrix(y_multi_test, xgb_pred).tolist(),
        "labels": COMPONENT_CLASSES,
    }

    # Persist trained models to disk (avoid retraining on every startup)
    joblib.dump(anomaly_model, out_dir / "isolation_forest.joblib")
    joblib.dump(rf_model, out_dir / "disruption_rf.joblib")
    xgb_model.save_model(str(out_dir / "component_xgb.json"))

    metadata = {
        "model_name": "nivarana-disruption-ensemble",
        "model_version": PIPELINE_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_source": str(csv_path.name),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "feature_count": len(FEATURE_COLUMNS),
        "classes": COMPONENT_CLASSES,
        "decision_thresholds": COST_AWARE_THRESHOLDS,
        "rf_evaluation": rf_metrics,
        "xgb_evaluation": xgb_metrics,
        "evaluation_disclaimer": (
            "Held-out 20% test split metrics computed on synthetic demonstration historical data; "
            "not validated against live plant failure logs."
        ),
    }
    (out_dir / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


class DisruptionIntelligenceEngine:
    """Loads persisted IsolationForest, RandomForest, and XGBoost artifacts from disk
    (training once if artifacts do not exist yet)."""

    def __init__(self, artifacts_dir: Optional[Path] = None) -> None:
        self.artifacts_dir = artifacts_dir or ARTIFACTS_DIR
        self._load_or_train()

    def _load_or_train(self) -> None:
        if_path = self.artifacts_dir / "isolation_forest.joblib"
        rf_path = self.artifacts_dir / "disruption_rf.joblib"
        xgb_path = self.artifacts_dir / "component_xgb.json"
        meta_path = self.artifacts_dir / "model_metadata.json"

        if not (if_path.exists() and rf_path.exists() and xgb_path.exists() and meta_path.exists()):
            self.metadata = train_and_evaluate_models(artifacts_dir=self.artifacts_dir)
        else:
            self.metadata = json.loads(meta_path.read_text(encoding="utf-8"))

        self.anomaly_model: IsolationForest = joblib.load(if_path)
        self.disruption_model: RandomForestClassifier = joblib.load(rf_path)
        self.xgb_component_model = XGBClassifier()
        self.xgb_component_model.load_model(str(xgb_path))

    def _compute_machine_signals(
        self,
        machine: Machine,
        readings: List[MachineReading],
        prod: Production | None,
        maint: Maintenance | None,
    ) -> Dict[str, Any]:
        latest = readings[-1]
        prev = readings[-4] if len(readings) >= 4 else readings[0]

        temp_excess = latest.temperature - machine.normal_temp_max
        temp_trend = latest.temperature - prev.temperature
        vib_ratio = latest.vibration / max(machine.normal_vibration_max, 0.1)
        pressure_mid = (machine.normal_pressure_min + machine.normal_pressure_max) / 2.0
        pressure_dev = abs(latest.pressure - pressure_mid)
        throughput_drop = max(0.0, 100.0 - latest.throughput_rate)
        days_since = maint.days_since_maintenance if maint else 10
        maint_norm = min(1.5, days_since / 30.0)

        features = np.array([[temp_excess, vib_ratio, pressure_dev, throughput_drop, maint_norm]])

        raw_if = float(self.anomaly_model.decision_function(features)[0])
        if_anomaly = bool(self.anomaly_model.predict(features)[0] == -1)

        temps = np.array([r.temperature for r in readings], dtype=float)
        vibs = np.array([r.vibration for r in readings], dtype=float)
        temp_z = float((latest.temperature - np.mean(temps[:-1])) / max(np.std(temps[:-1]), 0.5)) if len(temps) > 3 else 0.0
        vib_z = float((latest.vibration - np.mean(vibs[:-1])) / max(np.std(vibs[:-1]), 0.2)) if len(vibs) > 3 else 0.0

        is_anomaly = if_anomaly or temp_excess > 3.0 or vib_ratio > 1.15
        anomaly_score = float(
            np.clip(
                (0.25 - raw_if) * 1.8 + max(0, temp_excess) * 0.03 + max(0, vib_ratio - 1.0) * 0.4,
                0.02,
                0.99,
            )
        )

        rf_prob = float(self.disruption_model.predict_proba(features)[0][1])
        physical_signal = float(
            np.clip(
                0.35 * max(0.0, temp_excess / 18.0)
                + 0.35 * max(0.0, (vib_ratio - 0.85) / 1.1)
                + 0.15 * max(0.0, throughput_drop / 25.0)
                + 0.15 * max(0.0, (maint_norm - 0.5) / 0.8),
                0.03,
                0.98,
            )
        )
        probability = float(np.clip(0.65 * rf_prob + 0.35 * physical_signal, 0.04, 0.96))

        priority_mult = {"Urgent": 1.0, "High": 0.85, "Standard": 0.65}.get(
            prod.order_priority if prod else "Standard", 0.7
        )
        target_gap = max(0, prod.target_quantity - prod.actual_quantity) if prod else 0
        impact = float(
            np.clip(
                0.50 * machine.criticality_weight + 0.30 * priority_mult + 0.20 * min(1.0, target_gap / 100.0),
                0.35,
                0.98,
            )
        )
        risk_score = round(probability * impact * 100.0, 1)

        raw_drivers = [
            ("Temperature vs Threshold", max(0.05, temp_excess * 2.2 + max(0, temp_trend) * 0.8), f"{latest.temperature:.1f}°C (normal {machine.normal_temp_min:.0f}–{machine.normal_temp_max:.0f}°C)"),
            ("Vibration Anomaly", max(0.05, (vib_ratio - 0.5) * 32.0), f"{latest.vibration:.1f} mm/s (limit {machine.normal_vibration_max:.1f} mm/s)"),
            ("Production Speed Drop", max(0.05, throughput_drop * 1.1), f"{latest.throughput_rate:.0f}% throughput ({target_gap} units behind target)" if prod else f"{latest.throughput_rate:.0f}% throughput"),
            ("Maintenance Age / Status", max(0.05, (maint_norm - 0.2) * 18.0), f"{days_since} days since service ({maint.maintenance_status if maint else 'Scheduled'})"),
        ]
        total_w = sum(w for _, w, _ in raw_drivers) or 1.0
        contributions = [
            {"factor": name, "contribution_pct": round((w / total_w) * 100.0, 1), "observed": obs}
            for name, w, obs in sorted(raw_drivers, key=lambda x: x[1], reverse=True)
        ]

        reasons: List[str] = []
        if temp_excess > 2.0:
            reasons.append(f"temperature climbed to {latest.temperature:.1f}°C (above {machine.normal_temp_max:.0f}°C normal max)")
        if vib_ratio > 1.0:
            reasons.append(f"vibration is elevated at {latest.vibration:.1f} mm/s (threshold {machine.normal_vibration_max:.1f} mm/s)")
        if throughput_drop >= 10.0:
            reasons.append(f"production speed dropped to {latest.throughput_rate:.0f}%")
        if maint and maint.maintenance_status in ("Overdue", "Pending"):
            reasons.append(f"{maint.issue_type.lower()} maintenance is {maint.maintenance_status.lower()} ({maint.days_since_maintenance} days)")
        if not reasons:
            reasons.append("all telemetry parameters remain within nominal operating limits")

        explanation = (
            f"{machine.machine_id} ({machine.machine_name}) disruption risk is {risk_score:.0f}/100 "
            f"(demo estimate: {probability * 100:.0f}% probability × {impact * 100:.0f}% business impact) because "
            + ", ".join(reasons)
            + "."
        )
        units_at_risk = int(round(target_gap + (prod.target_quantity * 0.22 * probability if prod else 40 * probability)))

        return {
            "machine_id": machine.machine_id,
            "anomaly_score": round(anomaly_score, 3),
            "is_anomaly": is_anomaly,
            "temp_z": round(temp_z, 2),
            "vib_z": round(vib_z, 2),
            "probability": round(probability, 3),
            "impact": round(impact, 3),
            "risk_score": risk_score,
            "severity": _severity_from_score(risk_score),
            "units_at_risk": units_at_risk,
            "explanation": explanation,
            "contributions": contributions,
            "latest": latest,
            "prod": prod,
            "maint": maint,
        }

    def predict_component_failure(
        self,
        machine: Machine,
        readings: List[MachineReading],
        maint: Maintenance | None,
    ) -> Dict[str, Any]:
        if not readings:
            return {"predicted_component": "none", "component_probabilities": {"none": 1.0}}

        latest = readings[-1]
        window = readings[-6:] if len(readings) >= 6 else readings
        temps = np.array([r.temperature for r in window], dtype=float)
        vibs = np.array([r.vibration for r in window], dtype=float)

        temp_excess = latest.temperature - machine.normal_temp_max
        vib_ratio = latest.vibration / max(machine.normal_vibration_max, 0.1)
        pressure_mid = (machine.normal_pressure_min + machine.normal_pressure_max) / 2.0
        pressure_dev = abs(latest.pressure - pressure_mid)
        throughput_drop = max(0.0, 100.0 - latest.throughput_rate)
        days_since = maint.days_since_maintenance if maint else 10
        maint_norm = min(1.5, days_since / 30.0)
        temp_slope = float((temps[-1] - temps[0]) / max(len(temps) - 1, 1))
        vib_slope = float((vibs[-1] - vibs[0]) / max(len(vibs) - 1, 1))
        vib_std = float(np.std(vibs))

        x_vec = np.array([[temp_excess, vib_ratio, pressure_dev, throughput_drop, maint_norm, temp_slope, vib_slope, vib_std]])
        probs_arr = self.xgb_component_model.predict_proba(x_vec)[0]
        probs = {cls: round(float(p), 3) for cls, p in zip(COMPONENT_CLASSES, probs_arr)}

        best_cls = "none"
        best_margin = 0.0
        for cls, thresh in COST_AWARE_THRESHOLDS.items():
            margin = probs.get(cls, 0.0) - thresh
            if margin > best_margin:
                best_margin = margin
                best_cls = cls

        return {
            "predicted_component": best_cls,
            "component_probabilities": probs,
            "model_version": self.metadata.get("model_version", PIPELINE_VERSION),
            "predicted_at": datetime.now(timezone.utc).isoformat(),
            "rolling_features": {
                "temp_slope_per_hr": round(temp_slope, 2),
                "vib_slope_per_hr": round(vib_slope, 2),
                "vib_volatility_std": round(vib_std, 2),
            },
        }


_ENGINE_SINGLETON: DisruptionIntelligenceEngine | None = None


def get_engine(force_reload: bool = False) -> DisruptionIntelligenceEngine:
    global _ENGINE_SINGLETON
    if _ENGINE_SINGLETON is None or force_reload:
        _ENGINE_SINGLETON = DisruptionIntelligenceEngine()
    return _ENGINE_SINGLETON


def compute_machine_oee(
    machine: Machine,
    readings: List[MachineReading],
    prod: Production | None,
    quality_rows: List[Quality],
) -> Dict[str, float]:
    if not readings:
        return {"availability": 100.0, "performance": 100.0, "quality": 100.0, "oee": 100.0}

    running_ticks = sum(1 for r in readings if r.machine_status in ("Running", "Available"))
    availability = (running_ticks / max(len(readings), 1)) * 100.0
    if machine.status == "Maintenance":
        availability = min(availability, 65.0)

    avg_speed = float(np.mean([r.throughput_rate for r in readings[-8:]]))
    prod_ratio = (prod.actual_quantity / max(prod.target_quantity, 1)) * 100.0 if prod else avg_speed
    performance = float(np.clip(0.5 * avg_speed + 0.5 * prod_ratio, 40.0, 100.0))

    total_inspected = sum(q.inspected_quantity for q in quality_rows)
    total_defective = sum(q.defective_quantity for q in quality_rows)
    quality = ((total_inspected - total_defective) / max(total_inspected, 1)) * 100.0 if total_inspected > 0 else 98.5

    oee = (availability / 100.0) * (performance / 100.0) * (quality / 100.0) * 100.0
    return {
        "availability": round(availability, 1),
        "performance": round(performance, 1),
        "quality": round(quality, 1),
        "oee": round(oee, 1),
    }


def get_model_health_summary(db: Session, plant_id: Optional[str] = None) -> Dict[str, Any]:
    eng = get_engine()
    query = db.query(MachineReading)
    if plant_id:
        query = query.filter(MachineReading.plant_id == plant_id)
    readings = query.all()
    temps = [r.temperature for r in readings] if readings else [69.0]
    vibs = [r.vibration for r in readings] if readings else [2.5]
    elevated_temp_pct = round(sum(1 for t in temps if t > 75.0) / max(len(temps), 1) * 100.0, 1)
    elevated_vib_pct = round(sum(1 for v in vibs if v > 4.5) / max(len(vibs), 1) * 100.0, 1)
    drift_features = 2 if (elevated_temp_pct > 15 or elevated_vib_pct > 15) else 0

    meta = eng.metadata
    return {
        "model_name": meta.get("model_name", "nivarana-disruption-ensemble"),
        "model_version": meta.get("model_version", PIPELINE_VERSION),
        "trained_at": meta.get("trained_at"),
        "dataset_source": meta.get("dataset_source"),
        "train_samples": meta.get("train_samples"),
        "test_samples": meta.get("test_samples"),
        "architecture": "XGBoost 5-Class Component Classifier + IsolationForest + RandomForest",
        "classes": COMPONENT_CLASSES,
        "decision_thresholds": COST_AWARE_THRESHOLDS,
        "feature_count": len(FEATURE_COLUMNS),
        "drift_status": "Monitor (Thermal/Vibration Shift)" if drift_features > 0 else "Nominal",
        "drifted_feature_count": drift_features,
        "elevated_temp_share_pct": elevated_temp_pct,
        "elevated_vib_share_pct": elevated_vib_pct,
        "rf_evaluation": meta.get("rf_evaluation", {}),
        "xgb_evaluation": meta.get("xgb_evaluation", {}),
        "evaluation_disclaimer": meta.get("evaluation_disclaimer"),
    }


def run_intelligence_pipeline(
    db: Session,
    actor_role: str = "System AI",
    actor_user_id: Optional[str] = None,
    plant_id: Optional[str] = None,
    log_audit: bool = True,
) -> Dict[str, Any]:
    """Run anomaly detection, disruption prediction, risk scoring, and recommendation generation per plant."""
    engine = get_engine()
    model_version = engine.metadata.get("model_version", PIPELINE_VERSION)

    alert_q = db.query(Alert)
    pred_q = db.query(Prediction)
    if plant_id:
        alert_q = alert_q.filter(Alert.plant_id == plant_id)
        pred_q = pred_q.filter(Prediction.plant_id == plant_id)

    existing_alerts = {
        (a.plant_id, a.category, a.machine_id or a.title): {
            "status": a.status,
            "assigned_role": a.assigned_role,
            "escalated_to": a.escalated_to,
            "resolution_notes": a.resolution_notes,
        }
        for a in alert_q.all()
    }
    existing_recs = {
        (r.alert.plant_id if r.alert else "", r.action): {
            "approval_status": r.approval_status,
            "approved_by": r.approved_by,
        }
        for r in db.query(Recommendation).all()
    }

    target_alert_ids = [a.alert_id for a in alert_q.all()]
    if target_alert_ids:
        db.query(Recommendation).filter(Recommendation.alert_id.in_(target_alert_ids)).delete(synchronize_session=False)
    alert_q.delete(synchronize_session=False)
    pred_q.delete(synchronize_session=False)
    db.flush()

    m_q = db.query(Machine)
    p_q = db.query(Production)
    mt_q = db.query(Maintenance)
    inv_q = db.query(Inventory)
    qual_q = db.query(Quality)
    shift_q = db.query(ShiftSchedule)
    if plant_id:
        m_q = m_q.filter(Machine.plant_id == plant_id)
        p_q = p_q.filter(Production.plant_id == plant_id)
        mt_q = mt_q.filter(Maintenance.plant_id == plant_id)
        inv_q = inv_q.filter(Inventory.plant_id == plant_id)
        qual_q = qual_q.filter(Quality.plant_id == plant_id)
        shift_q = shift_q.filter(ShiftSchedule.plant_id == plant_id)

    machines = m_q.all()
    productions = {p.machine_id: p for p in p_q.all()}
    maintenances = {m.machine_id: m for m in mt_q.all()}
    available_by_plant: Dict[str, List[Machine]] = {}
    for m in machines:
        if m.status == "Available":
            available_by_plant.setdefault(m.plant_id, []).append(m)

    predictions_created = 0
    alerts_created = 0

    for machine in machines:
        readings = (
            db.query(MachineReading)
            .filter(MachineReading.machine_id == machine.machine_id)
            .order_by(MachineReading.timestamp.asc())
            .all()
        )
        if not readings:
            continue

        sig = engine._compute_machine_signals(
            machine, readings, productions.get(machine.machine_id), maintenances.get(machine.machine_id)
        )
        pred_id = f"PRED-{machine.machine_id}"
        db.add(
            Prediction(
                prediction_id=pred_id,
                plant_id=machine.plant_id,
                machine_id=machine.machine_id,
                entity_label=f"{machine.machine_id} · {machine.machine_name}",
                category="Machine Downtime",
                anomaly_score=sig["anomaly_score"],
                is_anomaly=sig["is_anomaly"],
                disruption_probability=sig["probability"],
                business_impact_score=sig["impact"],
                risk_score=sig["risk_score"],
                severity=sig["severity"],
                estimated_units_at_risk=sig["units_at_risk"],
                prediction_window="Next 4–8 hours (Demo Estimate)",
                model_version=model_version,
                prediction_reason=sig["explanation"],
                feature_contributions_json=json.dumps(sig["contributions"]),
            )
        )
        predictions_created += 1

        if sig["risk_score"] >= 30.0:
            alert_id = f"ALT-{machine.machine_id}"
            prev_state = existing_alerts.get((machine.plant_id, "Machine Downtime", machine.machine_id), {})
            prod = sig["prod"]
            backup = next(
                (
                    b
                    for b in available_by_plant.get(machine.plant_id, [])
                    if b.machine_id != machine.machine_id and b.production_line == machine.production_line
                ),
                None,
            )
            latest = sig["latest"]
            root_cause = (
                f"Elevated temperature ({latest.temperature:.1f}°C vs {machine.normal_temp_max:.0f}°C limit) and "
                f"vibration ({latest.vibration:.1f} mm/s vs {machine.normal_vibration_max:.1f} mm/s limit)"
                + (f"; {sig['maint'].issue_type} ({sig['maint'].maintenance_status})" if sig["maint"] else "")
            )
            impact_text = (
                f"Potential unplanned stoppage on {machine.production_line}; ~{sig['units_at_risk']} units at risk"
                + (f" on {prod.order_priority} order {prod.production_id} ({prod.actual_quantity}/{prod.target_quantity} completed)." if prod else ".")
            )
            db.add(
                Alert(
                    alert_id=alert_id,
                    plant_id=machine.plant_id,
                    prediction_id=pred_id,
                    machine_id=machine.machine_id,
                    production_line=machine.production_line,
                    category="Machine Downtime",
                    title=f"{machine.machine_id} Overheating & Vibration Anomaly"
                    if sig["severity"] in ("Critical", "High")
                    else f"{machine.machine_id} Progressive Wear Drift",
                    severity=sig["severity"],
                    risk_score=sig["risk_score"],
                    root_cause=root_cause,
                    business_impact=impact_text,
                    ai_explanation=sig["explanation"],
                    status=prev_state.get("status", "Open"),
                    assigned_role=prev_state.get("assigned_role", "Maintenance Engineer"),
                    escalated_to=prev_state.get("escalated_to"),
                    resolution_notes=prev_state.get("resolution_notes"),
                )
            )
            alerts_created += 1

            recs: List[Tuple[str, str, str]] = [
                (
                    f"Inspect {machine.machine_id} cooling circuit, lubricant flow, and bearing assembly immediately.",
                    "Maintenance Engineer",
                    "Prevent thermal seizure and avoid 4–6h unplanned line stoppage",
                ),
            ]
            if backup:
                recs.append(
                    (
                        f"Shift pending workload from {machine.machine_id} to available standby machine {backup.machine_id} ({backup.machine_name}).",
                        "Production Supervisor",
                        "Preserve ~85% of daily target throughput during inspection",
                    )
                )
            recs.append(
                (
                    f"Recalculate {machine.production_line} shift schedule and notify downstream QC.",
                    "Plant Manager",
                    "Protect delivery deadline and minimize overtime costs",
                )
            )
            for idx, (action_text, owner, outcome) in enumerate(recs, start=1):
                r_prev = existing_recs.get((machine.plant_id, action_text), {})
                db.add(
                    Recommendation(
                        recommendation_id=f"REC-{machine.machine_id}-{idx}",
                        alert_id=alert_id,
                        action=action_text,
                        owner_role=owner,
                        expected_outcome=outcome,
                        approval_status=r_prev.get("approval_status", "Pending"),
                        approved_by=r_prev.get("approved_by"),
                    )
                )

    for inv in inv_q.all():
        deficit = max(0, inv.required_quantity - inv.available_quantity)
        deficit_ratio = deficit / max(inv.required_quantity, 1)
        if deficit_ratio > 0.1 or inv.supplier_status in ("Delayed", "At Risk"):
            prob = float(np.clip(0.35 + deficit_ratio * 0.9 + (0.2 if inv.supplier_status == "Delayed" else 0.05), 0.15, 0.92))
            impact = float(np.clip(0.55 + deficit_ratio * 0.5, 0.4, 0.92))
            risk_score = round(prob * impact * 100.0, 1)
            sev = _severity_from_score(risk_score)
            pred_id = f"PRED-{inv.material_id}"
            contribs = [
                {"factor": "Inventory Deficit", "contribution_pct": 54.0, "observed": f"{inv.available_quantity}/{inv.required_quantity} units ({deficit} short)"},
                {"factor": "Supplier Delay", "contribution_pct": 31.0, "observed": f"{inv.supplier_status} (ETA {inv.eta_hours}h)"},
                {"factor": "Line Dependency", "contribution_pct": 15.0, "observed": inv.production_line},
            ]
            reason = (
                f"Material {inv.material_id} ({inv.material_name}) has a {deficit}-unit shortfall "
                f"({inv.available_quantity}/{inv.required_quantity} available) with supplier status '{inv.supplier_status}' (ETA {inv.eta_hours}h)."
            )
            db.add(
                Prediction(
                    prediction_id=pred_id,
                    plant_id=inv.plant_id,
                    machine_id=None,
                    entity_label=f"{inv.material_id} · {inv.material_name}",
                    category="Material Shortage",
                    anomaly_score=round(prob, 3),
                    is_anomaly=True,
                    disruption_probability=round(prob, 3),
                    business_impact_score=round(impact, 3),
                    risk_score=risk_score,
                    severity=sev,
                    estimated_units_at_risk=int(deficit * 0.4),
                    model_version=model_version,
                    prediction_reason=reason,
                    feature_contributions_json=json.dumps(contribs),
                )
            )
            predictions_created += 1

            if risk_score >= 30.0:
                alert_id = f"ALT-{inv.material_id}"
                prev_state = existing_alerts.get((inv.plant_id, "Material Shortage", f"{inv.material_id} Supply Shortage Risk"), {})
                db.add(
                    Alert(
                        alert_id=alert_id,
                        plant_id=inv.plant_id,
                        prediction_id=pred_id,
                        machine_id=None,
                        production_line=inv.production_line,
                        category="Material Shortage",
                        title=f"{inv.material_id} Supply Shortage Risk",
                        severity=sev,
                        risk_score=risk_score,
                        root_cause=f"Available stock {inv.available_quantity} vs {inv.required_quantity} required; supplier {inv.supplier_status} (ETA {inv.eta_hours}h).",
                        business_impact=f"{inv.production_line} faces stockout risk before replenishment arrives.",
                        ai_explanation=reason,
                        status=prev_state.get("status", "Open"),
                        assigned_role=prev_state.get("assigned_role", "Production Supervisor"),
                        escalated_to=prev_state.get("escalated_to"),
                        resolution_notes=prev_state.get("resolution_notes"),
                    )
                )
                alerts_created += 1
                action_text = f"Reprioritize {inv.production_line} batch sequence to non-{inv.material_id} SKUs and expedite backup supplier."
                r_prev = existing_recs.get((inv.plant_id, action_text), {})
                db.add(
                    Recommendation(
                        recommendation_id=f"REC-{inv.material_id}-1",
                        alert_id=alert_id,
                        action=action_text,
                        owner_role="Plant Manager",
                        expected_outcome="Avoid line starvation during the supplier delay window",
                        approval_status=r_prev.get("approval_status", "Pending"),
                        approved_by=r_prev.get("approved_by"),
                    )
                )

    for q in qual_q.all():
        defect_rate = q.defective_quantity / max(q.inspected_quantity, 1)
        if defect_rate >= 0.05:
            prob = float(np.clip(0.45 + defect_rate * 2.8, 0.2, 0.90))
            impact = 0.72
            risk_score = round(prob * impact * 100.0, 1)
            sev = _severity_from_score(risk_score)
            pred_id = f"PRED-{q.batch_id}"
            contribs = [
                {"factor": "Defect Rate Spike", "contribution_pct": 68.0, "observed": f"{defect_rate * 100:.1f}% ({q.defective_quantity}/{q.inspected_quantity})"},
                {"factor": "Defect Pattern", "contribution_pct": 32.0, "observed": q.defect_type},
            ]
            reason = (
                f"Batch {q.batch_id} on {q.machine_id} recorded {defect_rate * 100:.1f}% defects "
                f"({q.defective_quantity}/{q.inspected_quantity}, {q.defect_type}), exceeding the 2.0% quality threshold."
            )
            db.add(
                Prediction(
                    prediction_id=pred_id,
                    plant_id=q.plant_id,
                    machine_id=q.machine_id,
                    entity_label=f"{q.batch_id} · Quality Inspection",
                    category="Quality Deviation",
                    anomaly_score=round(prob, 3),
                    is_anomaly=True,
                    disruption_probability=round(prob, 3),
                    business_impact_score=impact,
                    risk_score=risk_score,
                    severity=sev,
                    estimated_units_at_risk=q.defective_quantity * 4,
                    model_version=model_version,
                    prediction_reason=reason,
                    feature_contributions_json=json.dumps(contribs),
                )
            )
            predictions_created += 1
            alert_id = f"ALT-{q.batch_id}"
            prev_state = existing_alerts.get((q.plant_id, "Quality Deviation", q.machine_id), {})
            db.add(
                Alert(
                    alert_id=alert_id,
                    plant_id=q.plant_id,
                    prediction_id=pred_id,
                    machine_id=q.machine_id,
                    production_line=q.production_line,
                    category="Quality Deviation",
                    title=f"Batch {q.batch_id} Scrap & Defect Spike ({defect_rate * 100:.1f}%)",
                    severity=sev,
                    risk_score=risk_score,
                    root_cause=f"{q.defect_type} linked to {q.machine_id} parameter drift.",
                    business_impact="Elevated scrap cost and risk of customer batch rejection.",
                    ai_explanation=reason,
                    status=prev_state.get("status", "Open"),
                    assigned_role=prev_state.get("assigned_role", "Production Supervisor"),
                    escalated_to=prev_state.get("escalated_to"),
                    resolution_notes=prev_state.get("resolution_notes"),
                )
            )
            alerts_created += 1
            action_text = f"Quarantine Batch {q.batch_id} for 100% check and recalibrate {q.machine_id} operating offsets."
            r_prev = existing_recs.get((q.plant_id, action_text), {})
            db.add(
                Recommendation(
                    recommendation_id=f"REC-{q.batch_id}-1",
                    alert_id=alert_id,
                    action=action_text,
                    owner_role="Maintenance Engineer",
                    expected_outcome="Contain scrap below 2% and prevent downstream rework",
                    approval_status=r_prev.get("approval_status", "Pending"),
                    approved_by=r_prev.get("approved_by"),
                )
            )

    for s in shift_q.all():
        gap = max(0, s.workers_required - s.workers_available)
        gap_ratio = gap / max(s.workers_required, 1)
        if gap >= 2:
            prob = float(np.clip(0.4 + gap_ratio * 1.6, 0.2, 0.88))
            impact = 0.74
            risk_score = round(prob * impact * 100.0, 1)
            sev = _severity_from_score(risk_score)
            pred_id = f"PRED-{s.shift_id}"
            contribs = [
                {"factor": "Headcount Deficit", "contribution_pct": 62.0, "observed": f"{s.workers_available}/{s.workers_required} operators ({gap} short)"},
                {"factor": "Critical Skill Gap", "contribution_pct": 38.0, "observed": s.critical_skill_gap},
            ]
            reason = (
                f"Shift {s.shift_id} ({s.shift_time}) on {s.production_line} is short {gap} operators "
                f"({s.workers_available}/{s.workers_required} available): {s.critical_skill_gap}."
            )
            db.add(
                Prediction(
                    prediction_id=pred_id,
                    plant_id=s.plant_id,
                    machine_id=None,
                    entity_label=f"{s.shift_id} · Workforce Shift",
                    category="Workforce Constraint",
                    anomaly_score=round(prob, 3),
                    is_anomaly=True,
                    disruption_probability=round(prob, 3),
                    business_impact_score=impact,
                    risk_score=risk_score,
                    severity=sev,
                    estimated_units_at_risk=gap * 12,
                    model_version=model_version,
                    prediction_reason=reason,
                    feature_contributions_json=json.dumps(contribs),
                )
            )
            predictions_created += 1
            alert_id = f"ALT-{s.shift_id}"
            prev_state = existing_alerts.get((s.plant_id, "Workforce Constraint", f"Shift {s.shift_id} Operator Shortage"), {})
            db.add(
                Alert(
                    alert_id=alert_id,
                    plant_id=s.plant_id,
                    prediction_id=pred_id,
                    machine_id=None,
                    production_line=s.production_line,
                    category="Workforce Constraint",
                    title=f"Shift {s.shift_id} Operator Shortage",
                    severity=sev,
                    risk_score=risk_score,
                    root_cause=f"{gap} missing operators ({s.critical_skill_gap}).",
                    business_impact=f"Reduced cycle pace on {s.production_line}; ~{gap * 12} units delayed.",
                    ai_explanation=reason,
                    status=prev_state.get("status", "Open"),
                    assigned_role=prev_state.get("assigned_role", "Production Supervisor"),
                    escalated_to=prev_state.get("escalated_to"),
                    resolution_notes=prev_state.get("resolution_notes"),
                )
            )
            alerts_created += 1
            action_text = f"Cross-assign certified float operators to {s.production_line} for Shift {s.shift_id}."
            r_prev = existing_recs.get((s.plant_id, action_text), {})
            db.add(
                Recommendation(
                    recommendation_id=f"REC-{s.shift_id}-1",
                    alert_id=alert_id,
                    action=action_text,
                    owner_role="Production Supervisor",
                    expected_outcome="Restore shift throughput to >=95% of target",
                    approval_status=r_prev.get("approval_status", "Pending"),
                    approved_by=r_prev.get("approved_by"),
                )
            )

    if log_audit:
        db.add(
            AuditLog(
                plant_id=plant_id or "ALL_PLANTS",
                actor_user_id=actor_user_id,
                actor_role=actor_role,
                action_type="ML_PIPELINE_RUN",
                target_id=plant_id or "PLANT_FLEET",
                details=f"Generated {predictions_created} predictions and {alerts_created} prioritized alerts (model {model_version}).",
                created_at=datetime.now(timezone.utc),
            )
        )
    db.commit()

    return {
        "predictions_created": predictions_created,
        "alerts_created": alerts_created,
        "model_version": model_version,
    }
