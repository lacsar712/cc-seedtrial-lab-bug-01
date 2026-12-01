def test_molab_501(client, auth):
    r = client.post(
        "/api/stubs/molecular_lab/run_panel",
        headers=auth,
        json={"variety_code": "VN-RY-01"},
    )
    assert r.status_code == 501


def test_weather_501(client, auth):
    r = client.get("/api/stubs/weather_station/daily", headers=auth)
    assert r.status_code == 501
