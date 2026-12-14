from pathlib import Path
import sys
import pandas as pd

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import ARTIFACTS_DIR
from app.ml_engine import (
    COMPONENT_CLASSES,
    DisruptionIntelligenceEngine,
    compute_machine_oee,
    train_and_evaluate_models,
)
from app.database import Machine, MachineReading, Production, Quality
from app.preprocessing import clean_machine_readings, clean_production_logs


def test_ml_training_evaluation_and_persistence(tmp_path: Path):
    meta = train_and_evaluate_models(artifacts_dir=tmp_path)
    assert (tmp_path / "isolation_forest.joblib").exists()
    assert (tmp_path / "disruption_rf.joblib").exists()
    assert (tmp_path / "component_xgb.json").exists()
    assert (tmp_path / "model_metadata.json").exists()

    rf = meta["rf_evaluation"]
    assert 0.8 <= rf["precision"] <= 1.0
    assert 0.8 <= rf["recall"] <= 1.0
    assert 0.8 <= rf["f1_score"] <= 1.0
    assert 0.85 <= rf["roc_auc"] <= 1.0
    assert len(rf["confusion_matrix"]) == 2

    xgb = meta["xgb_evaluation"]
    assert xgb["labels"] == COMPONENT_CLASSES
    assert 0.75 <= xgb["f1_macro"] <= 1.0
    assert len(xgb["confusion_matrix"]) == 5

    # Reload persisted artifacts cleanly
    engine = DisruptionIntelligenceEngine(artifacts_dir=tmp_path)
    assert engine.metadata["model_version"] == meta["model_version"]


def test_oee_and_preprocessing_unit():
    df_raw = pd.DataFrame(
        [
            {"machine_id": "M-101", "temperature": None, "vibration": 3.0, "timestamp": "2026-12-14 10:00:00"},
            {"machine_id": "M-101", "temperature": 70.0, "vibration": 3.0, "timestamp": "2026-12-14T10:00:00Z"},
            {"machine_id": "M-101", "temperature": 72.0, "vibration": 3.2, "timestamp": "2026-12-14T11:00:00Z"},
        ]
    )
    cleaned, stats = clean_machine_readings(df_raw)
    assert stats["duplicates_removed"] == 1
    assert len(cleaned) == 2

    prod_df, norm_count = clean_production_logs(
        pd.DataFrame(
            [
                {
                    "production_id": "P-9",
                    "machine_id": "M-101",
                    "target_quantity": 100,
                    "actual_quantity": 80,
                    "downtime_reason": "thermal slowdown ",
                }
            ]
        )
    )
    assert norm_count == 1
    assert prod_df.iloc[0]["downtime_reason"] == "Thermal / Overheating"

    m = Machine(machine_id="M-101", plant_id="PLANT-NORTH", machine_name="Press", production_line="Line A", machine_type="Press", status="Running")
    reads = [MachineReading(machine_id="M-101", plant_id="PLANT-NORTH", temperature=70.0, vibration=2.5, pressure=110.0, throughput_rate=90.0, machine_status="Running")]
    prod = Production(production_id="P-1", plant_id="PLANT-NORTH", machine_id="M-101", production_line="Line A", target_quantity=100, actual_quantity=90, production_date="2026-12-14", production_status="On Track")
    qual = [Quality(batch_id="B-1", plant_id="PLANT-NORTH", machine_id="M-101", production_line="Line A", inspected_quantity=100, defective_quantity=5, defect_type="Burr", inspection_date="2026-12-14")]
    oee = compute_machine_oee(m, reads, prod, qual)
    assert oee["availability"] == 100.0
    assert oee["performance"] == 90.0
    assert oee["quality"] == 95.0
    assert oee["oee"] == 85.5
