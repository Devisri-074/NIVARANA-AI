from conftest import auth_headers


def test_multi_plant_and_end_to_end_workflow(api_client):
    mgr_headers = auth_headers(api_client, "ananya.rao@nivarana.ai", "Plant@123")
    assert api_client.post("/api/reset", headers=mgr_headers).status_code == 200

    # Plants endpoint
    plants = api_client.get("/api/plants", headers=mgr_headers).json()
    assert {p["plant_id"] for p in plants} == {"PLANT-NORTH", "PLANT-SOUTH"}

    # Multi-plant isolation: North vs South
    ov_north = api_client.get("/api/overview?plant_id=PLANT-NORTH", headers=mgr_headers).json()
    ov_south = api_client.get("/api/overview?plant_id=PLANT-SOUTH", headers=mgr_headers).json()
    assert ov_north["machine_count"] == 5
    assert ov_south["machine_count"] == 3
    assert "oee" in ov_north["oee_summary"]

    m_north = api_client.get("/api/machines?plant_id=PLANT-NORTH", headers=mgr_headers).json()
    m_south = api_client.get("/api/machines?plant_id=PLANT-SOUTH", headers=mgr_headers).json()
    assert any(m["machine_id"] == "M-101" for m in m_north)
    assert all(m["plant_id"] == "PLANT-SOUTH" for m in m_south)
    m101 = next(m for m in m_north if m["machine_id"] == "M-101")
    assert m101["prediction"]["is_anomaly"] is True
    assert "predicted_component" in m101["component_prediction"]

    # Alert workflow + Audit user_id verification
    alerts_data = api_client.get("/api/alerts?plant_id=PLANT-NORTH", headers=mgr_headers).json()
    m101_alert = next(a for a in alerts_data["alerts"] if a["machine_id"] == "M-101")
    assert (
        api_client.post(
            f"/api/alerts/{m101_alert['alert_id']}/action",
            json={"action": "resolve", "notes": "Valve flushed"},
            headers=mgr_headers,
        ).status_code
        == 200
    )
    updated_logs = api_client.get("/api/alerts?plant_id=PLANT-NORTH", headers=mgr_headers).json()["audit_logs"]
    assert any(l["actor_user_id"] == "U-1" and l["action_type"] == "ALERT_RESOLVE" for l in updated_logs)

    # What-If, NLP, Handover Brief, Assistant scoped by plant
    wf_south = api_client.post(
        "/api/simulate/whatif",
        json={"plant_id": "PLANT-SOUTH", "reroute_to_m102_pct": 70, "cross_assign_workers": 2, "expedite_material": True, "delay_maintenance_hours": 0},
        headers=mgr_headers,
    )
    assert wf_south.status_code == 200
    assert wf_south.json()["plant_id"] == "PLANT-SOUTH"

    nlp = api_client.get("/api/insights/nlp?plant_id=PLANT-SOUTH", headers=mgr_headers)
    assert nlp.status_code == 200
    assert any(item["machine_id"] == "M-201" for item in nlp.json())

    brief = api_client.get("/api/handover-brief?plant_id=PLANT-NORTH", headers=mgr_headers)
    assert brief.status_code == 200
    assert "NIVARANA AI" in brief.json()["summary_text"]

    qa = api_client.post(
        "/api/assistant",
        json={"question": "Which machine has the highest disruption risk?", "plant_id": "PLANT-SOUTH"},
        headers=mgr_headers,
    )
    assert qa.status_code == 200
    assert "M-201" in qa.json()["answer"]

    # Model health & evaluation metrics
    mh = api_client.get("/api/model/health?plant_id=PLANT-NORTH", headers=mgr_headers).json()
    assert "rf_evaluation" in mh and "roc_auc" in mh["rf_evaluation"]

    # WebSocket live telemetry test
    token = mgr_headers["Authorization"].split(" ")[1]
    with api_client.websocket_connect(f"/ws/telemetry/PLANT-NORTH?token={token}") as ws:
        msg = ws.receive_json()
        assert msg["plant_id"] == "PLANT-NORTH"
        assert msg["data_source"] == "simulated_stream"
        assert len(msg["readings"]) == 5

    assert api_client.post("/api/reset", headers=mgr_headers).status_code == 200
