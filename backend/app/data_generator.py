from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pandas as pd

from .config import DATA_DIR


def ensure_sample_csvs(force: bool = False) -> Path:
    """Create realistic multi-plant manufacturing CSV datasets and historical ML training data."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    expected_files = [
        "plants.csv",
        "machines.csv",
        "machine_status.csv",
        "production_logs.csv",
        "maintenance_records.csv",
        "shift_schedules.csv",
        "quality_inspections.csv",
        "material_inventory.csv",
        "historical_training.csv",
    ]
    if not force and all((DATA_DIR / f).exists() for f in expected_files):
        return DATA_DIR

    rng = np.random.default_rng(42)
    now = datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc)

    # 0. Plants
    plants_df = pd.DataFrame(
        [
            {
                "plant_id": "PLANT-NORTH",
                "plant_name": "North Plant · Automotive Mfg",
                "location": "Pune, IN",
                "industry_focus": "Automotive Body & Powertrain",
            },
            {
                "plant_id": "PLANT-SOUTH",
                "plant_name": "South Plant · EV Battery & Electronics",
                "location": "Chennai, IN",
                "industry_focus": "EV Cell Assembly & Thermal QC",
            },
        ]
    )
    plants_df.to_csv(DATA_DIR / "plants.csv", index=False)

    # 1. Machines (across PLANT-NORTH and PLANT-SOUTH)
    machines_df = pd.DataFrame(
        [
            {
                "machine_id": "M-101",
                "plant_id": "PLANT-NORTH",
                "machine_name": "Hydraulic Press #1",
                "production_line": "Line A - Body & Stamping",
                "machine_type": "Stamping Press",
                "normal_temp_min": 65.0,
                "normal_temp_max": 75.0,
                "normal_vibration_max": 4.5,
                "normal_pressure_min": 100.0,
                "normal_pressure_max": 120.0,
                "status": "Running",
                "criticality_weight": 0.95,
            },
            {
                "machine_id": "M-102",
                "plant_id": "PLANT-NORTH",
                "machine_name": "Robotic Welder #2",
                "production_line": "Line A - Body & Stamping",
                "machine_type": "Spot Welder",
                "normal_temp_min": 60.0,
                "normal_temp_max": 74.0,
                "normal_vibration_max": 4.0,
                "normal_pressure_min": 95.0,
                "normal_pressure_max": 115.0,
                "status": "Available",
                "criticality_weight": 0.80,
            },
            {
                "machine_id": "M-103",
                "plant_id": "PLANT-NORTH",
                "machine_name": "CNC Machining Center #1",
                "production_line": "Line B - Powertrain",
                "machine_type": "5-Axis CNC",
                "normal_temp_min": 62.0,
                "normal_temp_max": 75.0,
                "normal_vibration_max": 4.2,
                "normal_pressure_min": 98.0,
                "normal_pressure_max": 118.0,
                "status": "Running",
                "criticality_weight": 0.90,
            },
            {
                "machine_id": "M-104",
                "plant_id": "PLANT-NORTH",
                "machine_name": "Automated Paint Booth #1",
                "production_line": "Line C - Paint & Final QC",
                "machine_type": "Coating Unit",
                "normal_temp_min": 58.0,
                "normal_temp_max": 72.0,
                "normal_vibration_max": 3.5,
                "normal_pressure_min": 90.0,
                "normal_pressure_max": 112.0,
                "status": "Running",
                "criticality_weight": 0.72,
            },
            {
                "machine_id": "M-105",
                "plant_id": "PLANT-NORTH",
                "machine_name": "Torque & Assembly Rig #3",
                "production_line": "Line B - Powertrain",
                "machine_type": "Assembly Station",
                "normal_temp_min": 55.0,
                "normal_temp_max": 70.0,
                "normal_vibration_max": 3.8,
                "normal_pressure_min": 95.0,
                "normal_pressure_max": 115.0,
                "status": "Running",
                "criticality_weight": 0.78,
            },
            # South Plant Machines
            {
                "machine_id": "M-201",
                "plant_id": "PLANT-SOUTH",
                "machine_name": "Laser Cell Welder #1",
                "production_line": "Line D - Cell Stacking",
                "machine_type": "Laser Welder",
                "normal_temp_min": 60.0,
                "normal_temp_max": 74.0,
                "normal_vibration_max": 4.0,
                "normal_pressure_min": 95.0,
                "normal_pressure_max": 115.0,
                "status": "Running",
                "criticality_weight": 0.92,
            },
            {
                "machine_id": "M-202",
                "plant_id": "PLANT-SOUTH",
                "machine_name": "Electrode Coater #2",
                "production_line": "Line D - Cell Stacking",
                "machine_type": "Precision Coater",
                "normal_temp_min": 58.0,
                "normal_temp_max": 72.0,
                "normal_vibration_max": 3.6,
                "normal_pressure_min": 92.0,
                "normal_pressure_max": 112.0,
                "status": "Available",
                "criticality_weight": 0.78,
            },
            {
                "machine_id": "M-203",
                "plant_id": "PLANT-SOUTH",
                "machine_name": "Pack Thermal QC Rig #1",
                "production_line": "Line E - Thermal Pack QC",
                "machine_type": "Environmental Chamber",
                "normal_temp_min": 55.0,
                "normal_temp_max": 70.0,
                "normal_vibration_max": 3.5,
                "normal_pressure_min": 95.0,
                "normal_pressure_max": 115.0,
                "status": "Running",
                "criticality_weight": 0.85,
            },
        ]
    )
    machines_df.to_csv(DATA_DIR / "machines.csv", index=False)

    # 2. Time-series machine sensor readings (24 hourly points per machine)
    rows = []
    for _, m in machines_df.iterrows():
        mid = m["machine_id"]
        pid = m["plant_id"]
        for h in range(24):
            ts = now - timedelta(hours=23 - h)
            temp = float(rng.normal(68.5, 1.4))
            vib = float(rng.normal(2.4, 0.25))
            pres = float(rng.normal(108.0, 2.0))
            rpm = float(rng.normal(1450.0, 15.0))
            speed = float(rng.normal(99.0, 1.5))

            if mid == "M-101":
                if h >= 16:
                    progress = (h - 15) / 8.0
                    temp = 72.0 + progress * 20.0 + float(rng.normal(0, 0.4))
                    vib = 3.1 + progress * 5.4 + float(rng.normal(0, 0.12))
                    pres = 110.0 + progress * 9.0 + float(rng.normal(0, 0.8))
                    speed = 98.0 - progress * 22.0 + float(rng.normal(0, 0.7))
                    rpm = 1450.0 - progress * 165.0
                if h == 23:
                    temp, vib, pres, speed, rpm = 92.4, 8.5, 119.5, 76.0, 1280.0
            elif mid == "M-103":
                if h >= 18:
                    progress = (h - 17) / 6.0
                    temp = 71.0 + progress * 6.8 + float(rng.normal(0, 0.4))
                    vib = 3.0 + progress * 2.1 + float(rng.normal(0, 0.1))
                    speed = 97.0 - progress * 8.0
                if h == 23:
                    temp, vib, speed = 78.2, 5.1, 89.0
            elif mid == "M-201":
                if h >= 17:
                    progress = (h - 16) / 7.0
                    temp = 70.0 + progress * 18.0 + float(rng.normal(0, 0.4))
                    vib = 2.8 + progress * 4.6 + float(rng.normal(0, 0.12))
                    speed = 98.0 - progress * 19.0
                if h == 23:
                    temp, vib, speed = 88.6, 7.4, 79.0

            ts_str = ts.strftime("%Y-%m-%d %H:%M:%S") if h % 5 == 0 else ts.isoformat()
            rows.append(
                {
                    "plant_id": pid,
                    "machine_id": mid,
                    "temperature": round(temp, 2),
                    "vibration": round(max(0.5, vib), 2),
                    "pressure": round(pres, 2),
                    "rpm": round(rpm, 1),
                    "throughput_rate": round(min(105.0, max(40.0, speed)), 1),
                    "machine_status": m["status"],
                    "timestamp": ts_str,
                }
            )

    # Inject dirty data samples for FR2 preprocessing verification
    rows[10]["temperature"] = None
    rows[35]["vibration"] = None
    rows[62]["pressure"] = None
    rows.append(dict(rows[5]))
    rows.append(dict(rows[30]))

    pd.DataFrame(rows).to_csv(DATA_DIR / "machine_status.csv", index=False)

    # 3. Production logs
    production_df = pd.DataFrame(
        [
            {"production_id": "P-101", "plant_id": "PLANT-NORTH", "machine_id": "M-101", "production_line": "Line A - Body & Stamping", "order_priority": "Urgent", "target_quantity": 500, "actual_quantity": 420, "production_date": "2026-12-14", "production_status": "Delayed", "downtime_reason": "thermal slowdown "},
            {"production_id": "P-102", "plant_id": "PLANT-NORTH", "machine_id": "M-102", "production_line": "Line A - Body & Stamping", "order_priority": "Standard", "target_quantity": 300, "actual_quantity": 295, "production_date": "2026-12-14", "production_status": "On Track", "downtime_reason": "none"},
            {"production_id": "P-103", "plant_id": "PLANT-NORTH", "machine_id": "M-103", "production_line": "Line B - Powertrain", "order_priority": "High", "target_quantity": 400, "actual_quantity": 362, "production_date": "2026-12-14", "production_status": "At Risk", "downtime_reason": "tool wear"},
            {"production_id": "P-104", "plant_id": "PLANT-NORTH", "machine_id": "M-104", "production_line": "Line C - Paint & Final QC", "order_priority": "Standard", "target_quantity": 350, "actual_quantity": 348, "production_date": "2026-12-14", "production_status": "On Track", "downtime_reason": "NONE"},
            {"production_id": "P-105", "plant_id": "PLANT-NORTH", "machine_id": "M-105", "production_line": "Line B - Powertrain", "order_priority": "Urgent", "target_quantity": 450, "actual_quantity": 388, "production_date": "2026-12-14", "production_status": "Delayed", "downtime_reason": "OPERATOR SHORTAGE"},
            {"production_id": "P-201", "plant_id": "PLANT-SOUTH", "machine_id": "M-201", "production_line": "Line D - Cell Stacking", "order_priority": "Urgent", "target_quantity": 600, "actual_quantity": 495, "production_date": "2026-12-14", "production_status": "Delayed", "downtime_reason": "overheating"},
            {"production_id": "P-202", "plant_id": "PLANT-SOUTH", "machine_id": "M-202", "production_line": "Line D - Cell Stacking", "order_priority": "Standard", "target_quantity": 400, "actual_quantity": 396, "production_date": "2026-12-14", "production_status": "On Track", "downtime_reason": "none"},
            {"production_id": "P-203", "plant_id": "PLANT-SOUTH", "machine_id": "M-203", "production_line": "Line E - Thermal Pack QC", "order_priority": "High", "target_quantity": 500, "actual_quantity": 472, "production_date": "2026-12-14", "production_status": "At Risk", "downtime_reason": "material delay"},
        ]
    )
    production_df.to_csv(DATA_DIR / "production_logs.csv", index=False)

    # 4. Maintenance records
    maintenance_df = pd.DataFrame(
        [
            {"maintenance_id": "MT-201", "plant_id": "PLANT-NORTH", "machine_id": "M-101", "last_maintenance": "2026-11-06", "days_since_maintenance": 38, "issue_type": "Bearing wear & cooling circuit", "issue_notes": "Minor thermal spike noted in previous cycle; cooling valve flush overdue.", "maintenance_status": "Overdue"},
            {"maintenance_id": "MT-202", "plant_id": "PLANT-NORTH", "machine_id": "M-102", "last_maintenance": "2026-12-08", "days_since_maintenance": 6, "issue_type": "Routine calibration", "issue_notes": "All welds nominal; standby ready for line overflow.", "maintenance_status": "Completed"},
            {"maintenance_id": "MT-203", "plant_id": "PLANT-NORTH", "machine_id": "M-103", "last_maintenance": "2026-11-20", "days_since_maintenance": 24, "issue_type": "Spindle alignment", "issue_notes": "Slight chatter detected at high RPM; scheduled for inspection.", "maintenance_status": "Pending"},
            {"maintenance_id": "MT-204", "plant_id": "PLANT-NORTH", "machine_id": "M-104", "last_maintenance": "2026-12-10", "days_since_maintenance": 4, "issue_type": "Nozzle cleaning", "issue_notes": "Airflow and pressure stable.", "maintenance_status": "Completed"},
            {"maintenance_id": "MT-205", "plant_id": "PLANT-NORTH", "machine_id": "M-105", "last_maintenance": "2026-12-05", "days_since_maintenance": 9, "issue_type": "Torque sensor check", "issue_notes": "Sensor verified within +/- 0.5% tolerance.", "maintenance_status": "Completed"},
            {"maintenance_id": "MT-301", "plant_id": "PLANT-SOUTH", "machine_id": "M-201", "last_maintenance": "2026-11-10", "days_since_maintenance": 34, "issue_type": "Optics cooling & bearing check", "issue_notes": "Thermal spike on laser chiller; optic seal inspection overdue.", "maintenance_status": "Overdue"},
            {"maintenance_id": "MT-302", "plant_id": "PLANT-SOUTH", "machine_id": "M-202", "last_maintenance": "2026-12-09", "days_since_maintenance": 5, "issue_type": "Roll calibration", "issue_notes": "Coating thickness stable; standby available.", "maintenance_status": "Completed"},
            {"maintenance_id": "MT-303", "plant_id": "PLANT-SOUTH", "machine_id": "M-203", "last_maintenance": "2026-12-02", "days_since_maintenance": 12, "issue_type": "Thermal probe check", "issue_notes": "Chamber uniformity verified.", "maintenance_status": "Completed"},
        ]
    )
    maintenance_df.to_csv(DATA_DIR / "maintenance_records.csv", index=False)

    # 5. Shift schedules
    shifts_df = pd.DataFrame(
        [
            {"shift_id": "S-01", "plant_id": "PLANT-NORTH", "production_line": "Line A - Body & Stamping", "shift_time": "06:00 - 14:00", "workers_required": 18, "workers_available": 18, "critical_skill_gap": "None"},
            {"shift_id": "S-02", "plant_id": "PLANT-NORTH", "production_line": "Line B - Powertrain", "shift_time": "14:00 - 22:00", "workers_required": 20, "workers_available": 15, "critical_skill_gap": "CNC & Torque Specialists (-5 operators)"},
            {"shift_id": "S-03", "plant_id": "PLANT-NORTH", "production_line": "Line C - Paint & Final QC", "shift_time": "06:00 - 14:00", "workers_required": 14, "workers_available": 13, "critical_skill_gap": "1 QC Inspector on leave"},
            {"shift_id": "S-04", "plant_id": "PLANT-SOUTH", "production_line": "Line D - Cell Stacking", "shift_time": "14:00 - 22:00", "workers_required": 16, "workers_available": 13, "critical_skill_gap": "Laser Welding Techs (-3 operators)"},
            {"shift_id": "S-05", "plant_id": "PLANT-SOUTH", "production_line": "Line E - Thermal Pack QC", "shift_time": "06:00 - 14:00", "workers_required": 12, "workers_available": 12, "critical_skill_gap": "None"},
        ]
    )
    shifts_df.to_csv(DATA_DIR / "shift_schedules.csv", index=False)

    # 6. Quality inspections
    quality_df = pd.DataFrame(
        [
            {"batch_id": "B-101", "plant_id": "PLANT-NORTH", "machine_id": "M-101", "production_line": "Line A - Body & Stamping", "inspected_quantity": 120, "defective_quantity": 4, "defect_type": "Minor edge burr", "inspection_date": "2026-12-14"},
            {"batch_id": "B-104", "plant_id": "PLANT-NORTH", "machine_id": "M-103", "production_line": "Line B - Powertrain", "inspected_quantity": 100, "defective_quantity": 12, "defect_type": "Surface & tolerance deviation", "inspection_date": "2026-12-14"},
            {"batch_id": "B-105", "plant_id": "PLANT-NORTH", "machine_id": "M-104", "production_line": "Line C - Paint & Final QC", "inspected_quantity": 150, "defective_quantity": 2, "defect_type": "Minor coat speck", "inspection_date": "2026-12-14"},
            {"batch_id": "B-202", "plant_id": "PLANT-SOUTH", "machine_id": "M-201", "production_line": "Line D - Cell Stacking", "inspected_quantity": 110, "defective_quantity": 10, "defect_type": "Weld seam porosity deviation", "inspection_date": "2026-12-14"},
            {"batch_id": "B-203", "plant_id": "PLANT-SOUTH", "machine_id": "M-203", "production_line": "Line E - Thermal Pack QC", "inspected_quantity": 140, "defective_quantity": 2, "defect_type": "Seal label alignment", "inspection_date": "2026-12-14"},
        ]
    )
    quality_df.to_csv(DATA_DIR / "quality_inspections.csv", index=False)

    # 7. Material inventory
    inventory_df = pd.DataFrame(
        [
            {"material_id": "RM-101", "plant_id": "PLANT-NORTH", "material_name": "High-Tensile Steel Coil", "production_line": "Line A - Body & Stamping", "required_quantity": 1000, "available_quantity": 620, "supplier_status": "Delayed", "eta_hours": 14},
            {"material_id": "RM-102", "plant_id": "PLANT-NORTH", "material_name": "Aluminum Alloy Billets", "production_line": "Line B - Powertrain", "required_quantity": 800, "available_quantity": 790, "supplier_status": "On Time", "eta_hours": 2},
            {"material_id": "RM-103", "plant_id": "PLANT-NORTH", "material_name": "Automotive Clear Coat Polymer", "production_line": "Line C - Paint & Final QC", "required_quantity": 500, "available_quantity": 460, "supplier_status": "At Risk", "eta_hours": 6},
            {"material_id": "RM-201", "plant_id": "PLANT-SOUTH", "material_name": "Lithium Cathode Foil", "production_line": "Line D - Cell Stacking", "required_quantity": 900, "available_quantity": 540, "supplier_status": "Delayed", "eta_hours": 10},
            {"material_id": "RM-202", "plant_id": "PLANT-SOUTH", "material_name": "Thermal Interface Gel", "production_line": "Line E - Thermal Pack QC", "required_quantity": 600, "available_quantity": 585, "supplier_status": "On Time", "eta_hours": 2},
        ]
    )
    inventory_df.to_csv(DATA_DIR / "material_inventory.csv", index=False)

    # 8. Historical Labeled Training Dataset (saved to disk for reproducible train/test split & evaluation)
    hist_records = []
    # Class 0: Healthy (500)
    for _ in range(500):
        hist_records.append({
            "temp_excess": round(float(rng.normal(-4.5, 2.3)), 3),
            "vib_ratio": round(float(max(0.2, rng.normal(0.56, 0.11))), 3),
            "pressure_dev": round(float(max(0.1, rng.normal(2.2, 1.4))), 3),
            "throughput_drop": round(float(max(0.0, rng.normal(2.2, 2.1))), 3),
            "maint_norm": round(float(rng.uniform(0.05, 0.58)), 3),
            "temp_slope": round(float(rng.normal(0.0, 0.22)), 3),
            "vib_slope": round(float(rng.normal(0.0, 0.09)), 3),
            "vib_std": round(float(rng.uniform(0.1, 0.36)), 3),
            "disrupted": 0,
            "component_class": "none",
        })
    # Class 1: bearing (200)
    for _ in range(200):
        hist_records.append({
            "temp_excess": round(float(rng.uniform(3.5, 16.5)), 3),
            "vib_ratio": round(float(rng.uniform(1.30, 2.25)), 3),
            "pressure_dev": round(float(rng.uniform(2.0, 9.5)), 3),
            "throughput_drop": round(float(rng.uniform(9.0, 28.0)), 3),
            "maint_norm": round(float(rng.uniform(0.68, 1.45)), 3),
            "temp_slope": round(float(rng.uniform(0.45, 2.2)), 3),
            "vib_slope": round(float(rng.uniform(0.32, 1.15)), 3),
            "vib_std": round(float(rng.uniform(0.55, 2.1)), 3),
            "disrupted": 1,
            "component_class": "bearing",
        })
    # Class 2: cooling_valve (180)
    for _ in range(180):
        hist_records.append({
            "temp_excess": round(float(rng.uniform(8.5, 22.0)), 3),
            "vib_ratio": round(float(rng.uniform(0.82, 1.65)), 3),
            "pressure_dev": round(float(rng.uniform(6.5, 18.5)), 3),
            "throughput_drop": round(float(rng.uniform(11.0, 30.0)), 3),
            "maint_norm": round(float(rng.uniform(0.68, 1.45)), 3),
            "temp_slope": round(float(rng.uniform(1.15, 3.2)), 3),
            "vib_slope": round(float(rng.uniform(0.08, 0.6)), 3),
            "vib_std": round(float(rng.uniform(0.28, 1.1)), 3),
            "disrupted": 1,
            "component_class": "cooling_valve",
        })
    # Class 3: heater (160)
    for _ in range(160):
        hist_records.append({
            "temp_excess": round(float(rng.uniform(7.5, 20.0)), 3),
            "vib_ratio": round(float(rng.uniform(0.42, 0.92)), 3),
            "pressure_dev": round(float(rng.uniform(2.0, 7.5)), 3),
            "throughput_drop": round(float(rng.uniform(4.0, 17.0)), 3),
            "maint_norm": round(float(rng.uniform(0.40, 1.15)), 3),
            "temp_slope": round(float(rng.uniform(0.75, 2.5)), 3),
            "vib_slope": round(float(rng.normal(0.0, 0.12)), 3),
            "vib_std": round(float(rng.uniform(0.15, 0.45)), 3),
            "disrupted": 1,
            "component_class": "heater",
        })
    # Class 4: spindle (160)
    for _ in range(160):
        hist_records.append({
            "temp_excess": round(float(rng.uniform(1.0, 8.5)), 3),
            "vib_ratio": round(float(rng.uniform(1.02, 1.58)), 3),
            "pressure_dev": round(float(rng.uniform(3.0, 8.5)), 3),
            "throughput_drop": round(float(rng.uniform(10.0, 27.0)), 3),
            "maint_norm": round(float(rng.uniform(0.50, 1.25)), 3),
            "temp_slope": round(float(rng.uniform(0.2, 1.0)), 3),
            "vib_slope": round(float(rng.uniform(0.15, 0.58)), 3),
            "vib_std": round(float(rng.uniform(0.38, 1.2)), 3),
            "disrupted": 1,
            "component_class": "spindle",
        })

    pd.DataFrame(hist_records).to_csv(DATA_DIR / "historical_training.csv", index=False)

    return DATA_DIR
