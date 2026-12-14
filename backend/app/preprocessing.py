from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Set, Tuple
import pandas as pd


DOWNTIME_NORMALIZATION_MAP = {
    "": "None",
    "none": "None",
    "n/a": "None",
    "na": "None",
    "thermal slowdown": "Thermal / Overheating",
    "overheating": "Thermal / Overheating",
    "tool wear": "Mechanical / Tool Wear",
    "bearing wear": "Mechanical / Bearing Wear",
    "operator shortage": "Workforce Shortage",
    "staff shortage": "Workforce Shortage",
    "material delay": "Material Shortage",
}

REQUIRED_COLUMNS_BY_DATASET: Dict[str, Set[str]] = {
    "machines": {"machine_id", "machine_name", "production_line", "machine_type"},
    "machine_status": {"machine_id", "temperature", "vibration"},
    "production_logs": {"production_id", "machine_id", "target_quantity", "actual_quantity"},
    "maintenance_records": {"maintenance_id", "machine_id", "issue_type", "maintenance_status"},
    "material_inventory": {"material_id", "material_name", "production_line", "required_quantity", "available_quantity"},
    "quality_inspections": {"batch_id", "machine_id", "production_line", "inspected_quantity", "defective_quantity"},
    "shift_schedules": {"shift_id", "production_line", "shift_time", "workers_required", "workers_available"},
}


@dataclass
class PreprocessingReport:
    records_ingested: int
    duplicates_removed: int
    missing_values_imputed: int
    missing_indicators_preserved: List[str]
    timestamps_standardized: int
    downtime_reasons_normalized: int
    production_lines_grouped: List[str]
    processed_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def validate_required_columns(df: pd.DataFrame, dataset_type: str) -> pd.DataFrame:
    if dataset_type not in REQUIRED_COLUMNS_BY_DATASET:
        raise ValueError(
            f"Unsupported dataset_type '{dataset_type}'. Supported: {sorted(REQUIRED_COLUMNS_BY_DATASET.keys())}"
        )
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = REQUIRED_COLUMNS_BY_DATASET[dataset_type] - set(df.columns)
    if missing:
        raise ValueError(f"{dataset_type} CSV missing required columns: {sorted(missing)}")
    return df


def _require_numeric(series: pd.Series, col_name: str, allow_missing: bool = False) -> pd.Series:
    converted = pd.to_numeric(series, errors="coerce")
    invalid_mask = converted.isna() & series.notna() & (series.astype(str).str.strip() != "")
    if invalid_mask.any():
        raise ValueError(f"Column '{col_name}' contains non-numeric values.")
    if not allow_missing and converted.isna().any():
        raise ValueError(f"Column '{col_name}' cannot contain missing values.")
    return converted


def normalize_timestamp(val: Any) -> datetime:
    if pd.isna(val) or str(val).strip() == "":
        return datetime.now(timezone.utc)
    ts = pd.to_datetime(val, utc=True, errors="coerce")
    if pd.isna(ts):
        return datetime.now(timezone.utc)
    return ts.to_pydatetime()


def normalize_downtime_reason(val: Any) -> str:
    if pd.isna(val):
        return "None"
    cleaned = str(val).strip().lower()
    if cleaned in DOWNTIME_NORMALIZATION_MAP:
        return DOWNTIME_NORMALIZATION_MAP[cleaned]
    return str(val).strip().title()


def clean_machines(df: pd.DataFrame, default_plant_id: str = "PLANT-NORTH") -> pd.DataFrame:
    df = validate_required_columns(df, "machines")
    df = df.drop_duplicates(subset=["machine_id"], keep="last")
    df["machine_id"] = df["machine_id"].astype(str).str.strip()
    if "plant_id" not in df.columns:
        df["plant_id"] = default_plant_id
    df["plant_id"] = df["plant_id"].fillna(default_plant_id).astype(str).str.strip()
    for col, default in [
        ("normal_temp_min", 65.0),
        ("normal_temp_max", 75.0),
        ("normal_vibration_max", 4.5),
        ("normal_pressure_min", 95.0),
        ("normal_pressure_max", 120.0),
        ("criticality_weight", 0.8),
    ]:
        df[col] = _require_numeric(df[col], col, allow_missing=True).fillna(default) if col in df.columns else default
    df["status"] = df["status"].fillna("Running").astype(str).str.strip() if "status" in df.columns else "Running"
    return df


def clean_machine_readings(
    df: pd.DataFrame, default_plant_id: str = "PLANT-NORTH"
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Clean sensor readings: validate types, deduplicate, standardize timestamps, impute missing values with indicators."""
    df = validate_required_columns(df, "machine_status")
    initial_count = len(df)
    df["machine_id"] = df["machine_id"].astype(str).str.strip()
    if "plant_id" not in df.columns:
        df["plant_id"] = default_plant_id
    df["plant_id"] = df["plant_id"].fillna(default_plant_id).astype(str).str.strip()
    if "timestamp" not in df.columns:
        df["timestamp"] = datetime.now(timezone.utc).isoformat()
    df["timestamp_norm"] = df["timestamp"].apply(normalize_timestamp)
    df = df.drop_duplicates(subset=["machine_id", "timestamp_norm"], keep="last")
    duplicates_removed = initial_count - len(df)

    missing_count = 0
    for col, flag_col, fallback in [
        ("temperature", "temp_was_missing", 69.0),
        ("vibration", "vibration_was_missing", 2.5),
        ("pressure", "pressure_was_missing", 110.0),
    ]:
        if col not in df.columns:
            df[col] = fallback
        df[col] = _require_numeric(df[col], col, allow_missing=True)
        df[flag_col] = df[col].isna()
        col_missing = int(df[flag_col].sum())
        missing_count += col_missing
        if col_missing > 0:
            df[col] = df.groupby("machine_id")[col].transform(lambda s: s.fillna(s.median()))
            df[col] = df[col].fillna(df[col].median() if not df[col].dropna().empty else fallback)

    for opt_col, fallback in [("rpm", 1450.0), ("throughput_rate", 95.0)]:
        if opt_col not in df.columns:
            df[opt_col] = fallback
        df[opt_col] = _require_numeric(df[opt_col], opt_col, allow_missing=True)
        df[opt_col] = df.groupby("machine_id")[opt_col].transform(lambda s: s.fillna(s.median()))
        df[opt_col] = df[opt_col].fillna(fallback)

    df["machine_status"] = (
        df["machine_status"].fillna("Running").astype(str).str.strip().str.title()
        if "machine_status" in df.columns
        else "Running"
    )
    df = df.sort_values(["machine_id", "timestamp_norm"]).reset_index(drop=True)
    return df, {
        "initial_count": initial_count,
        "duplicates_removed": duplicates_removed,
        "missing_imputed": missing_count,
        "timestamps_standardized": len(df),
    }


def clean_production_logs(
    df: pd.DataFrame, default_plant_id: str = "PLANT-NORTH"
) -> Tuple[pd.DataFrame, int]:
    df = validate_required_columns(df, "production_logs")
    df = df.drop_duplicates(subset=["production_id"], keep="last")
    if "plant_id" not in df.columns:
        df["plant_id"] = default_plant_id
    df["plant_id"] = df["plant_id"].fillna(default_plant_id).astype(str).str.strip()
    if "downtime_reason" not in df.columns:
        df["downtime_reason"] = "None"
    raw_reasons = df["downtime_reason"].astype(str).tolist()
    df["downtime_reason"] = df["downtime_reason"].apply(normalize_downtime_reason)
    normalized_count = sum(1 for r, n in zip(raw_reasons, df["downtime_reason"]) if r.strip() != n)
    df["target_quantity"] = _require_numeric(df["target_quantity"], "target_quantity").astype(int)
    df["actual_quantity"] = _require_numeric(df["actual_quantity"], "actual_quantity").astype(int)
    df["production_status"] = (
        df["production_status"].fillna("On Track").astype(str).str.strip().str.title()
        if "production_status" in df.columns
        else "On Track"
    )
    df["order_priority"] = (
        df["order_priority"].fillna("Standard").astype(str).str.strip().str.title()
        if "order_priority" in df.columns
        else "Standard"
    )
    if "production_line" not in df.columns:
        df["production_line"] = "Line A - Body & Stamping"
    if "production_date" not in df.columns:
        df["production_date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return df, normalized_count


def clean_maintenance_records(df: pd.DataFrame, default_plant_id: str = "PLANT-NORTH") -> pd.DataFrame:
    df = validate_required_columns(df, "maintenance_records")
    df = df.drop_duplicates(subset=["maintenance_id"], keep="last")
    if "plant_id" not in df.columns:
        df["plant_id"] = default_plant_id
    df["plant_id"] = df["plant_id"].fillna(default_plant_id).astype(str).str.strip()
    if "days_since_maintenance" not in df.columns:
        df["days_since_maintenance"] = 14
    df["days_since_maintenance"] = _require_numeric(df["days_since_maintenance"], "days_since_maintenance", allow_missing=True).fillna(14).astype(int)
    if "last_maintenance" not in df.columns:
        df["last_maintenance"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if "issue_notes" not in df.columns:
        df["issue_notes"] = ""
    df["issue_notes"] = df["issue_notes"].fillna("").astype(str)
    df["maintenance_status"] = df["maintenance_status"].astype(str).str.strip().str.title()
    return df


def clean_material_inventory(df: pd.DataFrame, default_plant_id: str = "PLANT-NORTH") -> pd.DataFrame:
    df = validate_required_columns(df, "material_inventory")
    df = df.drop_duplicates(subset=["material_id"], keep="last")
    if "plant_id" not in df.columns:
        df["plant_id"] = default_plant_id
    df["plant_id"] = df["plant_id"].fillna(default_plant_id).astype(str).str.strip()
    df["required_quantity"] = _require_numeric(df["required_quantity"], "required_quantity").astype(int)
    df["available_quantity"] = _require_numeric(df["available_quantity"], "available_quantity").astype(int)
    df["supplier_status"] = (
        df["supplier_status"].fillna("On Time").astype(str).str.strip().str.title()
        if "supplier_status" in df.columns
        else "On Time"
    )
    if "eta_hours" not in df.columns:
        df["eta_hours"] = 4
    df["eta_hours"] = _require_numeric(df["eta_hours"], "eta_hours", allow_missing=True).fillna(4).astype(int)
    return df


def clean_quality_inspections(df: pd.DataFrame, default_plant_id: str = "PLANT-NORTH") -> pd.DataFrame:
    df = validate_required_columns(df, "quality_inspections")
    df = df.drop_duplicates(subset=["batch_id"], keep="last")
    if "plant_id" not in df.columns:
        df["plant_id"] = default_plant_id
    df["plant_id"] = df["plant_id"].fillna(default_plant_id).astype(str).str.strip()
    df["inspected_quantity"] = _require_numeric(df["inspected_quantity"], "inspected_quantity").astype(int)
    df["defective_quantity"] = _require_numeric(df["defective_quantity"], "defective_quantity").astype(int)
    if (df["inspected_quantity"] <= 0).any():
        raise ValueError("inspected_quantity must be positive.")
    df["defect_type"] = df["defect_type"].fillna("Minor defect").astype(str) if "defect_type" in df.columns else "Minor defect"
    if "inspection_date" not in df.columns:
        df["inspection_date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return df


def clean_shift_schedules(df: pd.DataFrame, default_plant_id: str = "PLANT-NORTH") -> pd.DataFrame:
    df = validate_required_columns(df, "shift_schedules")
    df = df.drop_duplicates(subset=["shift_id"], keep="last")
    if "plant_id" not in df.columns:
        df["plant_id"] = default_plant_id
    df["plant_id"] = df["plant_id"].fillna(default_plant_id).astype(str).str.strip()
    df["workers_required"] = _require_numeric(df["workers_required"], "workers_required").astype(int)
    df["workers_available"] = _require_numeric(df["workers_available"], "workers_available").astype(int)
    df["critical_skill_gap"] = (
        df["critical_skill_gap"].fillna("None").astype(str)
        if "critical_skill_gap" in df.columns
        else "None"
    )
    return df
