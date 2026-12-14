from conftest import auth_headers


def test_authentication_and_rbac_permissions(api_client):
    # Unauthenticated access rejected
    assert api_client.get("/api/overview").status_code == 401

    # Invalid password rejected
    bad = api_client.post("/api/auth/login", json={"email": "ananya.rao@nivarana.ai", "password": "wrong"})
    assert bad.status_code == 401

    mgr_headers = auth_headers(api_client, "ananya.rao@nivarana.ai", "Plant@123")
    sup_headers = auth_headers(api_client, "vikram.mehta@nivarana.ai", "Super@123")
    eng_headers = auth_headers(api_client, "karthik.nair@nivarana.ai", "Maint@123")

    # Reset cleanly as manager
    assert api_client.post("/api/reset", headers=mgr_headers).status_code == 200

    # Verify /api/auth/me
    me = api_client.get("/api/auth/me", headers=eng_headers)
    assert me.status_code == 200
    assert me.json()["role"] == "Maintenance Engineer"

    alerts = api_client.get("/api/alerts?plant_id=PLANT-NORTH", headers=mgr_headers).json()["alerts"]
    m101_alert = next(a for a in alerts if a["machine_id"] == "M-101")
    rec_id = m101_alert["recommendations"][0]["recommendation_id"]

    # Supervisor and Engineer CANNOT Approve recommendations (403 Forbidden)
    for h in (sup_headers, eng_headers):
        res_forbidden = api_client.post(
            f"/api/recommendations/{rec_id}/decision",
            json={"decision": "Approved"},
            headers=h,
        )
        assert res_forbidden.status_code == 403

    # Engineer CAN acknowledge/escalate alerts and mark recommendation Completed
    assert (
        api_client.post(
            f"/api/alerts/{m101_alert['alert_id']}/action",
            json={"action": "escalate"},
            headers=eng_headers,
        ).status_code
        == 200
    )

    # Plant Manager CAN approve recommendations and retrain models
    assert (
        api_client.post(
            f"/api/recommendations/{rec_id}/decision",
            json={"decision": "Approved"},
            headers=mgr_headers,
        ).status_code
        == 200
    )
    assert api_client.post("/api/model/retrain", headers=mgr_headers).status_code == 200
    assert api_client.post("/api/model/retrain", headers=eng_headers).status_code == 403
    assert api_client.post("/api/reset", headers=eng_headers).status_code == 403

    assert api_client.post("/api/reset", headers=mgr_headers).status_code == 200
