import os
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.orm import Session

from .database import Alert, Inventory, Machine, MachineReading, Production, Quality, Recommendation, ShiftSchedule


def _build_plant_context(db: Session, plant_id: Optional[str] = None) -> Dict[str, Any]:
    a_q = db.query(Alert)
    m_q = db.query(Machine)
    p_q = db.query(Production)
    i_q = db.query(Inventory)
    s_q = db.query(ShiftSchedule)
    q_q = db.query(Quality)

    if plant_id:
        a_q = a_q.filter(Alert.plant_id == plant_id)
        m_q = m_q.filter(Machine.plant_id == plant_id)
        p_q = p_q.filter(Production.plant_id == plant_id)
        i_q = i_q.filter(Inventory.plant_id == plant_id)
        s_q = s_q.filter(ShiftSchedule.plant_id == plant_id)
        q_q = q_q.filter(Quality.plant_id == plant_id)

    alerts = a_q.order_by(Alert.risk_score.desc()).all()
    machines = m_q.all()
    productions = p_q.all()
    inventories = i_q.all()
    shifts = s_q.all()
    qualities = q_q.all()
    alert_ids = [a.alert_id for a in alerts]
    recs = db.query(Recommendation).filter(Recommendation.alert_id.in_(alert_ids)).all() if alert_ids else []

    latest_readings = {}
    for m in machines:
        r = (
            db.query(MachineReading)
            .filter(MachineReading.machine_id == m.machine_id)
            .order_by(MachineReading.timestamp.desc())
            .first()
        )
        if r:
            latest_readings[m.machine_id] = r

    return {
        "alerts": alerts,
        "machines": machines,
        "productions": productions,
        "inventories": inventories,
        "shifts": shifts,
        "qualities": qualities,
        "recs": recs,
        "latest_readings": latest_readings,
    }


def _rule_grounded_answer(question: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
    q = question.lower().strip()
    alerts: List[Alert] = ctx["alerts"]
    productions: List[Production] = ctx["productions"]
    latest_readings = ctx["latest_readings"]
    recs: List[Recommendation] = ctx["recs"]

    top_alert = alerts[0] if alerts else None

    total_target = sum(p.target_quantity for p in productions)
    total_actual = sum(p.actual_quantity for p in productions)
    gap = total_target - total_actual

    line_scores: Dict[str, float] = {}
    for a in alerts:
        if a.status != "Resolved":
            line_scores[a.production_line] = max(line_scores.get(a.production_line, 0.0), a.risk_score)
    top_line = max(line_scores.items(), key=lambda x: x[1]) if line_scores else ("All Lines Nominal", 0.0)

    if any(k in q for k in ["highest", "most risk", "critical machine", "which machine", "riskiest"]):
        if not top_alert:
            return {
                "answer": "All machines are currently operating within nominal thresholds with no open critical alerts.",
                "highlights": [],
                "source": "Nivarana Grounded Telemetry",
            }
        m_alerts = [a for a in alerts if a.machine_id]
        lead = m_alerts[0] if m_alerts else top_alert
        r = latest_readings.get(lead.machine_id) if lead.machine_id else None
        telemetry = (
            f"Latest telemetry: {r.temperature:.1f}°C temp, {r.vibration:.1f} mm/s vibration, {r.throughput_rate:.0f}% throughput."
            if r
            else ""
        )
        lead_recs = [rc.action for rc in recs if rc.alert_id == lead.alert_id]
        return {
            "answer": (
                f"**{lead.machine_id or lead.title}** currently carries the highest disruption risk at **{lead.risk_score:.0f}/100 ({lead.severity})** "
                f"on **{lead.production_line}**.\n\n"
                f"**Why:** {lead.ai_explanation} {telemetry}\n\n"
                f"**Business Impact:** {lead.business_impact}"
            ),
            "highlights": lead_recs[:3],
            "source": "Nivarana Grounded Telemetry",
        }

    if any(k in q for k in ["why", "decreasing", "slowdown", "delay", "target", "behind"]):
        delayed = [p for p in productions if p.actual_quantity < p.target_quantity]
        lines = [
            f"- **{p.machine_id} ({p.production_line})**: {p.actual_quantity}/{p.target_quantity} units ({p.production_status}, reason: {p.downtime_reason})"
            for p in delayed
        ]
        return {
            "answer": (
                f"Plant output is currently **{total_actual:,} / {total_target:,} units** (**{gap:,} units behind target**). "
                f"The primary drivers are:\n" + "\n".join(lines)
                + (f"\n\nTop AI alert: **{top_alert.title}** ({top_alert.risk_score:.0f}/100) — {top_alert.root_cause}" if top_alert else "")
            ),
            "highlights": [a.title for a in alerts[:3]],
            "source": "Nivarana Grounded Telemetry",
        }

    if any(k in q for k in ["line", "immediate attention", "priority", "which area"]):
        ranked = sorted(line_scores.items(), key=lambda x: x[1], reverse=True)
        summary = "\n".join(f"- **{line}**: Peak Risk **{score:.0f}/100**" for line, score in ranked)
        return {
            "answer": (
                f"**{top_line[0]}** requires the most immediate attention (peak risk **{top_line[1]:.0f}/100**).\n\n"
                f"**Line Risk Ranking:**\n{summary}"
            ),
            "highlights": [a.title for a in alerts if a.production_line == top_line[0]][:3],
            "source": "Nivarana Grounded Telemetry",
        }

    if any(k in q for k in ["action", "maintenance", "what should", "recommend", "do next", "fix"]):
        open_recs = [rc for rc in recs if rc.approval_status != "Completed"]
        formatted = "\n".join(
            f"- **[{rc.owner_role}]** {rc.action} *(Expected: {rc.expected_outcome})*"
            for rc in open_recs[:5]
        )
        return {
            "answer": (
                "Here are the highest-priority preventive and corrective actions ranked by business impact:\n\n"
                + (formatted or "No pending actions at this time.")
            ),
            "highlights": [rc.action for rc in open_recs[:3]],
            "source": "Nivarana Grounded Telemetry",
        }

    if any(k in q for k in ["material", "inventory", "supply", "quality", "defect", "worker", "shift", "staff"]):
        non_machine = [a for a in alerts if a.category != "Machine Downtime"]
        details = "\n".join(f"- **[{a.category} · {a.risk_score:.0f}/100]** {a.title}: {a.root_cause}" for a in non_machine)
        return {
            "answer": (
                "Beyond machine telemetry, Nivarana AI is tracking these operational constraints:\n\n"
                + (details or "Material inventory, quality inspection, and shift staffing are all nominal.")
            ),
            "highlights": [a.title for a in non_machine[:3]],
            "source": "Nivarana Grounded Telemetry",
        }

    open_count = sum(1 for a in alerts if a.status != "Resolved")
    return {
        "answer": (
            f"**Nivarana AI Summary:** Production is at **{total_actual:,}/{total_target:,} units** with **{open_count} active alerts**. "
            + (
                f"The top risk is **{top_alert.title}** ({top_alert.risk_score:.0f}/100, {top_alert.severity}) on **{top_alert.production_line}**. "
                f"{top_alert.ai_explanation}"
                if top_alert
                else "All systems nominal."
            )
        ),
        "highlights": [a.title for a in alerts[:3]],
        "source": "Nivarana Grounded Telemetry",
    }


def answer_plant_question(
    question: str,
    role: str,
    db: Session,
    plant_id: Optional[str] = None,
) -> Dict[str, Any]:
    ctx = _build_plant_context(db, plant_id=plant_id)
    grounded = _rule_grounded_answer(question, ctx)

    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        try:
            alerts_text = "\n".join(
                f"- {a.title} ({a.severity}, {a.risk_score}/100, {a.status}): {a.ai_explanation}"
                for a in ctx["alerts"][:6]
            )
            prompt = (
                f"You are Nivarana AI assistant speaking to a {role}. "
                f"Answer concisely using ONLY these live plant facts:\n{alerts_text}\n\n"
                f"User question: {question}"
            )
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {openai_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                },
                timeout=8.0,
            )
            if resp.status_code == 200:
                text = resp.json()["choices"][0]["message"]["content"]
                grounded["answer"] = text
                grounded["source"] = "Nivarana Telemetry + LLM"
        except Exception:
            pass

    return grounded
