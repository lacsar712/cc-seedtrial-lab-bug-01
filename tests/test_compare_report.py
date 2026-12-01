def test_compare_and_coverage(client, auth):
    seasons = client.get("/api/trials/seasons", headers=auth).json()["items"]
    season = [s for s in seasons if s["code"] == "SQ-2025A"][0]
    vars_ = client.get("/api/trials/varieties", headers=auth).json()["items"]
    rice = [v for v in vars_ if v["code"] == "VN-RY-01"][0]
    cmp_ = client.get(
        f"/api/compare/season/{season['id']}/variety/{rice['id']}",
        headers=auth,
    )
    assert cmp_.status_code == 200
    body = cmp_.json()
    assert "items" in body and "dus_proxy" in body
    cov = client.get(f"/api/reports/season/{season['id']}/coverage", headers=auth)
    assert cov.status_code == 200
    assert "rows" in cov.json()
    board = client.get(f"/api/dashboard/season/{season['id']}", headers=auth)
    assert board.status_code == 200
    assert "health" in board.json()
