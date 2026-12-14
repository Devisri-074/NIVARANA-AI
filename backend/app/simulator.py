from datetime import datetime, timezone
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from .database import Alert, Inventory, Machine, Maintenance, Prediction, Production, Recommendation, ShiftSchedule


NLP_RISK_KEYWORDS = {
    "thermal": ("Thermal Stress", "High"),
    "spike": ("Transient Spike", "High"),
    "overdue": ("Overdue Service", "Critical"),
    "valve": ("Cooling Valve Issue", "High"),
    "bearing": ("Bearing Wear", "High"),
    "chatter": ("Mechanical Chatter", "Medium"),
    "drift": ("Calibration Drift", "Medium"),
    "deviation": ("Tolerance Deviation", "Medium"),
    "chiller": ("Chiller Degradation", "High"),
    "optic": ("Optic Seal Wear", "High"),
}


def extract_textual_note_signals(db: Session, plant_id: str = "PLANT-NORTH") -> List[Dict[str, Any]]:
    """Extract structured risk signals and causal chains from unstructured maintenance & QC notes."""
    maint_records = db.query(Maintenance).filter(Maintenance.plant_id == plant_id).all()
    machines = {m.machine_id: m for m in db.query(Machine).filter(Machine.plant_id == plant_id).all()}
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
    prods = {p.machine_id: p for p in db.query(Production).filter(Production.plant_id == plant_id).all()}

    signals: List[Dict[str, Any]] = []
    for rec in maint_records:
        text = f"{rec.issue_type} {rec.issue_notes}".lower()
        matched_tags = []
        for kw, (label, weight) in NLP_RISK_KEYWORDS.items():
            if kw in text:
                matched_tags.append({"keyword": kw, "tag": label, "severity": weight})

        if matched_tags or rec.maintenance_status in ("Overdue", "Pending"):
            m = machines.get(rec.machine_id)
            p = preds.get(rec.machine_id)
            pr = prods.get(rec.machine_id)
            signals.append(
                {
                    "machine_id": rec.machine_id,
                    "machine_name": m.machine_name if m else rec.machine_id,
                    "production_line": m.production_line if m else "Unknown",
                    "raw_note": rec.issue_notes,
                    "maintenance_status": rec.maintenance_status,
                    "days_since_maintenance": rec.days_since_maintenance,
                    "nlp_tags": matched_tags,
                    "causal_chain": [
                        f"Note Signal: {', '.join(t['tag'] for t in matched_tags) or rec.issue_type}",
                        f"Live Telemetry Risk: {p.risk_score:.0f}/100 ({p.severity})" if p else "Telemetry Nominal",
                        f"Production Impact: {pr.actual_quantity}/{pr.target_quantity} ({pr.order_priority} Order)" if pr else "Standby",
                    ],
                }
            )
    return signals


def run_whatif_simulation(
    db: Session,
    plant_id: str = "PLANT-NORTH",
    reroute_to_m102_pct: int = 0,
    cross_assign_workers: int = 0,
    expedite_material: bool = False,
    delay_maintenance_hours: int = 0,
) -> Dict[str, Any]:
    """Simulate cascading cross-line blast radius and financial Cost-of-Inaction vs AI Mitigation for a plant."""
    preds = db.query(Prediction).filter(Prediction.plant_id == plant_id).all()
    prods = db.query(Production).filter(Production.plant_id == plant_id).all()
    inventories = db.query(Inventory).filter(Inventory.plant_id == plant_id).all()
    shifts = db.query(ShiftSchedule).filter(ShiftSchedule.plant_id == plant_id).all()
    lines = sorted({p.production_line for p in prods})

    machine_preds = sorted(
        [p for p in preds if p.category == "Machine Downtime"],
        key=lambda x: x.risk_score,
        reverse=True,
    )
    lead_pred = machine_preds[0] if machine_preds else None
    secondary_pred = machine_preds[1] if len(machine_preds) > 1 else None
    delayed_inv = next((i for i in inventories if i.supplier_status in ("Delayed", "At Risk")), None)
    short_shift = max(shifts, key=lambda s: max(0, s.workers_required - s.workers_available), default=None)

    base_lead_risk = lead_pred.risk_score if lead_pred else 75.0
    base_sec_risk = secondary_pred.risk_score if secondary_pred else 35.0

    unit_margin_usd = 420
    sla_penalty_usd = 18500

    baseline_units_lost = max(30, sum(p.estimated_units_at_risk for p in preds))
    baseline_downtime_hours = round(4.5 + (base_lead_risk / 25.0), 1)
    baseline_cost_usd = int(baseline_units_lost * unit_margin_usd + sla_penalty_usd)
    baseline_sla_prob = max(18, int(round(100 - base_lead_risk * 0.85)))

    delay_penalty_risk = delay_maintenance_hours * 2.8
    reroute_recovery_factor = (reroute_to_m102_pct / 100.0) * 0.62
    sim_lead_risk = round(
        max(12.0, min(99.0, base_lead_risk * (1.0 - reroute_recovery_factor) + delay_penalty_risk)),
        1,
    )

    mat_deficit = max(0, (delayed_inv.required_quantity - delayed_inv.available_quantity) if delayed_inv else 200)
    mat_units_lost = 0 if expedite_material else int(mat_deficit * 0.4)

    shift_gap = max(0, (short_shift.workers_required - short_shift.workers_available) if short_shift else 3)
    remaining_gap = max(0, shift_gap - cross_assign_workers)
    workforce_units_lost = remaining_gap * 12

    line_1 = lines[0] if len(lines) > 0 else "Primary Line"
    line_2 = lines[1] if len(lines) > 1 else "Downstream Line"
    line_3 = lines[2] if len(lines) > 2 else "Final QC & Dispatch"

    line_a_health = round(max(10.0, 100.0 - sim_lead_risk - (0 if expedite_material else 12.0)), 1)
    line_a_starvation_ripple = round(max(0.0, (100.0 - line_a_health) * 0.35), 1)
    line_b_health = round(
        max(15.0, 100.0 - (base_sec_risk * 0.55) - (remaining_gap * 5.0) - line_a_starvation_ripple * 0.45),
        1,
    )
    line_c_health = round(max(25.0, 100.0 - ((100.0 - line_b_health) * 0.40)), 1)

    sim_machine_units_lost = int(
        round((sim_lead_risk / max(base_lead_risk, 1.0)) * (lead_pred.estimated_units_at_risk if lead_pred else 120))
    )
    sim_other_units_lost = (secondary_pred.estimated_units_at_risk if secondary_pred else 30) + mat_units_lost + workforce_units_lost
    sim_units_lost = max(12, sim_machine_units_lost + sim_other_units_lost)

    sim_sla_prob = int(max(10, min(97, round((line_a_health * 0.45 + line_b_health * 0.35 + line_c_health * 0.20)))))
    sim_sla_penalty = 0 if sim_sla_prob >= 80 else int(sla_penalty_usd * ((85 - sim_sla_prob) / 65.0))
    sim_cost_usd = int(sim_units_lost * unit_margin_usd + max(0, sim_sla_penalty))
    net_savings_usd = baseline_cost_usd - sim_cost_usd
    total_target = sum(p.target_quantity for p in prods) or 1500

    return {
        "plant_id": plant_id,
        "inputs": {
            "reroute_to_m102_pct": reroute_to_m102_pct,
            "cross_assign_workers": cross_assign_workers,
            "expedite_material": expedite_material,
            "delay_maintenance_hours": delay_maintenance_hours,
        },
        "baseline_do_nothing": {
            "units_at_risk": baseline_units_lost,
            "downtime_hours": baseline_downtime_hours,
            "financial_exposure_usd": baseline_cost_usd,
            "on_time_delivery_pct": baseline_sla_prob,
        },
        "simulated_outcome": {
            "units_at_risk": sim_units_lost,
            "recovered_units": max(0, baseline_units_lost - sim_units_lost),
            "financial_exposure_usd": sim_cost_usd,
            "net_savings_usd": net_savings_usd,
            "on_time_delivery_pct": sim_sla_prob,
            "m101_projected_risk": sim_lead_risk,
            "projected_completion_pct": round(((total_target - sim_units_lost) / total_target) * 100.0, 1),
        },
        "cascade_graph": [
            {
                "stage": "Stage 1 · Upstream Supply & Primary Processing",
                "line": line_1,
                "assets": f"{lead_pred.machine_id if lead_pred else 'Lead Unit'}, Standby Unit, {delayed_inv.material_id if delayed_inv else 'Primary Stock'}",
                "health_pct": line_a_health,
                "ripple_to_next_pct": line_a_starvation_ripple,
                "status": "Critical" if line_a_health < 50 else "At Risk" if line_a_health < 78 else "Protected",
            },
            {
                "stage": "Stage 2 · Secondary Assembly & Workforce",
                "line": line_2,
                "assets": f"{secondary_pred.machine_id if secondary_pred else 'Secondary Unit'}, {short_shift.shift_id if short_shift else 'Active Shift'}",
                "health_pct": line_b_health,
                "ripple_to_next_pct": round((100.0 - line_b_health) * 0.4, 1),
                "status": "Critical" if line_b_health < 50 else "At Risk" if line_b_health < 78 else "Protected",
            },
            {
                "stage": "Stage 3 · Final QC & Customer SLA Delivery",
                "line": line_3,
                "assets": "Final QC & SLA Dispatch",
                "health_pct": line_c_health,
                "ripple_to_next_pct": 0.0,
                "status": "Critical" if line_c_health < 55 else "At Risk" if line_c_health < 80 else "On-Time SLA",
            },
        ],
    }


def build_shift_handover_brief(db: Session, role: str, plant_id: str = "PLANT-NORTH") -> Dict[str, Any]:
    alerts = db.query(Alert).filter(Alert.plant_id == plant_id).order_by(Alert.risk_score.desc()).all()
    open_alerts = [a for a in alerts if a.status != "Resolved"]
    alert_ids = [a.alert_id for a in alerts]
    recs = db.query(Recommendation).filter(Recommendation.alert_id.in_(alert_ids)).all() if alert_ids else []
    sim = run_whatif_simulation(
        db,
        plant_id=plant_id,
        reroute_to_m102_pct=75,
        cross_assign_workers=3,
        expedite_material=True,
        delay_maintenance_hours=0,
    )

    pending_actions = [r for r in recs if r.approval_status == "Pending"]
    approved_actions = [r for r in recs if r.approval_status in ("Approved", "Completed")]

    lines = [
        f"NIVARANA AI — SHIFT HANDOVER BRIEF ({datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')})",
        f"Plant: {plant_id} | Prepared for: {role}",
        "",
        f"1. EXECUTIVE RISK SUMMARY: {len(open_alerts)} active alerts | "
        f"Unmitigated Exposure: ${sim['baseline_do_nothing']['financial_exposure_usd']:,} | "
        f"AI Plan Potential Savings: ${sim['simulated_outcome']['net_savings_usd']:,}",
        "",
        "2. TOP PRIORITY DISRUPTIONS:",
    ]
    for a in open_alerts[:4]:
        lines.append(f"   - [{a.severity} {a.risk_score:.0f}/100 | {a.status}] {a.title} ({a.production_line})")
        lines.append(f"     Cause: {a.root_cause}")

    lines.append("")
    lines.append(f"3. ACTION HANDOFF ({len(approved_actions)} approved, {len(pending_actions)} pending approval):")
    for r in recs[:5]:
        lines.append(f"   - [{r.approval_status}] ({r.owner_role}) {r.action}")

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "plant_id": plant_id,
        "role": role,
        "summary_text": "\n".join(lines),
        "open_alerts_count": len(open_alerts),
        "potential_savings_usd": sim["simulated_outcome"]["net_savings_usd"],
        "pending_approvals_count": len(pending_actions),
    }
