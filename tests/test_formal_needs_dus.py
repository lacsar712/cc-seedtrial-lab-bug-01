def test_formal_cert_rejected_without_sealed_dus(client, auth):
    seasons = client.get("/api/trials/seasons", headers=auth).json()["items"]
    vars_ = client.get("/api/trials/varieties", headers=auth).json()["items"]
    rice = [v for v in vars_ if v["crop"] == "水稻" and "CK" not in v["code"]][0]
    season = seasons[0]
    r = client.post(
        "/api/certificates/post_formal",
        headers=auth,
        json={"season_id": season["id"], "variety_id": rice["id"], "conclusion": "通过"},
    )
    assert r.status_code == 409
