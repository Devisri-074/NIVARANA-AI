from conftest import auth_headers


def test_all_seven_csv_datasets_and_validation(api_client):
    mgr_headers = auth_headers(api_client, "ananya.rao@nivarana.ai", "Plant@123")
    assert api_client.post("/api/reset", headers=mgr_headers).status_code == 200

    # 1. Invalid file extension rejected
    bad_ext = api_client.post(
        "/api/ingest/upload",
        data={"dataset_type": "machine_status", "plant_id": "PLANT-NORTH"},
        files={"file": ("data.txt", b"a,b\n1,2\n", "text/plain")},
        headers=mgr_headers,
    )
    assert bad_ext.status_code == 400

    # 2. Missing required columns rejected & rolled back
    missing_cols = api_client.post(
        "/api/ingest/upload",
        data={"dataset_type": "machine_status", "plant_id": "PLANT-NORTH"},
        files={"file": ("bad.csv", b"machine_id,temperature\nM-101,70\n", "text/csv")},
        headers=mgr_headers,
    )
    assert missing_cols.status_code == 400

    # 3. Non-numeric data rejected & rolled back
    bad_dtype = api_client.post(
        "/api/ingest/upload",
        data={"dataset_type": "material_inventory", "plant_id": "PLANT-NORTH"},
        files={
            "file": (
                "inv.csv",
                b"material_id,material_name,production_line,required_quantity,available_quantity\nRM-X,Steel,Line A,not_a_number,100\n",
                "text/csv",
            )
        },
        headers=mgr_headers,
    )
    assert bad_dtype.status_code == 400

    # 4. Valid uploads for ALL 7 dataset types
    samples = {
        "machines": b"machine_id,machine_name,production_line,machine_type\nM-106,Laser Marker,Line C - Paint & Final QC,Laser\n",
        "machine_status": b"machine_id,temperature,vibration,pressure,throughput_rate,timestamp\nM-104,,3.1,108,97,2026-12-14T13:00:00Z\n",
        "production_logs": b"production_id,machine_id,target_quantity,actual_quantity,production_status\nP-109,M-104,200,195,On Track\n",
        "maintenance_records": b"maintenance_id,machine_id,issue_type,maintenance_status,issue_notes\nMT-209,M-104,Filter clean,Completed,Nominal flow\n",
        "material_inventory": b"material_id,material_name,production_line,required_quantity,available_quantity,supplier_status\nRM-109,Primer Coat,Line C - Paint & Final QC,300,295,On Time\n",
        "quality_inspections": b"batch_id,machine_id,production_line,inspected_quantity,defective_quantity,defect_type\nB-109,M-104,Line C - Paint & Final QC,100,1,Minor speck\n",
        "shift_schedules": b"shift_id,production_line,shift_time,workers_required,workers_available,critical_skill_gap\nS-09,Line C - Paint & Final QC,22:00 - 06:00,10,10,None\n",
    }
    for ds_type, payload in samples.items():
        res = api_client.post(
            "/api/ingest/upload",
            data={"dataset_type": ds_type, "plant_id": "PLANT-NORTH"},
            files={"file": (f"{ds_type}.csv", payload, "text/csv")},
            headers=mgr_headers,
        )
        assert res.status_code == 200, f"{ds_type} failed: {res.text}"

    assert api_client.post("/api/reset", headers=mgr_headers).status_code == 200
