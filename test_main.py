import pytest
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


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_create_habit_blank_name_422(name):
    r = client.post("/habits", json={"name": name})
    assert r.status_code == 422
    assert "name must not be empty" in r.text


@pytest.mark.parametrize("name", ["x" * 100, "  " + "x" * 100 + "  "])
def test_create_habit_name_at_length_limit_accepted(name):
    r = client.post("/habits", json={"name": name})
    assert r.status_code == 200
    assert r.json()["name"] == "x" * 100


def test_create_habit_too_long_name_422():
    r = client.post("/habits", json={"name": "x" * 101})
    assert r.status_code == 422
    assert "at most 100 characters" in r.text


def test_create_habit_strips_name():
    r = client.post("/habits", json={"name": "  Meditate  "})
    assert r.status_code == 200
    assert r.json()["name"] == "Meditate"


CALENDAR_ERRORS = {"2026-13-01", "2026-02-30", "2025-02-29", "0000-01-01"}


@pytest.mark.parametrize(
    "day",
    [
        "",
        "tomorrow",
        "2026-13-01",
        "2026-02-30",
        "2025-02-29",
        "0000-01-01",
        " 2026-09-22 ",
        "22-09-2026",
        "20260922",
        "2026-9-22",
        "\u0662\u0660\u0662\u0666-09-22",  # non-ASCII digits (\d matched these)
    ],
)
def test_checkin_malformed_day_422(day):
    hid = client.post("/habits", json={"name": "Journal"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": day})
    assert r.status_code == 422
    msg = r.json()["detail"][0]["msg"]
    expected = "real calendar date" if day in CALENDAR_ERRORS else "YYYY-MM-DD format"
    assert expected in msg
    assert client.get(f"/habits/{hid}/checkins").json() == []


def test_checkin_valid_leap_day_accepted():
    hid = client.post("/habits", json={"name": "Leap"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2028-02-29"})
    assert r.status_code == 200
    assert r.json()["day"] == "2028-02-29"
    assert client.get(f"/habits/{hid}/checkins").json() == ["2028-02-29"]


@pytest.mark.parametrize("payload", [{}, {"day": None}, {"day": 20260922}])
def test_checkin_missing_or_wrong_type_day_422(payload):
    hid = client.post("/habits", json={"name": "Types"}).json()["id"]
    assert client.post(f"/habits/{hid}/checkin", json=payload).status_code == 422
