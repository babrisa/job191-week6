from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_create_and_list_habit():
    r = client.post("/habits", json={"name": "Read 20 minutes"})
    assert r.status_code == 200
    hid = r.json()["id"]
    r2 = client.get("/habits")
    assert r2.status_code == 200
    assert any(h["id"] == hid for h in r2.json())


def test_checkin_flow():
    hid = client.post("/habits", json={"name": "Stretch"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 200
    r2 = client.get(f"/habits/{hid}/checkins")
    assert r2.json() == ["2026-09-22"]


def test_checkin_unknown_habit_404():
    r = client.post("/habits/99999/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 404


def test_create_habit_empty_name_422():
    for name in ["", "   "]:
        r = client.post("/habits", json={"name": name})
        assert r.status_code == 422
        assert "name must not be empty" in r.text


def test_create_habit_strips_name():
    r = client.post("/habits", json={"name": "  Meditate  "})
    assert r.status_code == 200
    assert r.json()["name"] == "Meditate"


def test_checkin_malformed_day_422():
    hid = client.post("/habits", json={"name": "Journal"}).json()["id"]
    for day in ["", "tomorrow", "2026-13-01", "2026-02-30", "22-09-2026", "20260922"]:
        r = client.post(f"/habits/{hid}/checkin", json={"day": day})
        assert r.status_code == 422, day
        assert "day must be" in r.text
    assert client.get(f"/habits/{hid}/checkins").json() == []
