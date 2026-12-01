def test_lock_contention(client, auth):
    r1 = client.post("/api/locks/acquire", headers=auth, json={"lock_key": "cert:demo", "ttl_seconds": 60})
    assert r1.status_code == 200
    # same user re-acquire ok
    r2 = client.post("/api/locks/acquire", headers=auth, json={"lock_key": "cert:demo", "ttl_seconds": 60})
    assert r2.status_code == 200
