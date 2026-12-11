from datetime import date, timedelta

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


AS_OF = date(2026, 3, 1)  # fixed reference day: deterministic, crosses a month boundary


def _habit_with_days(offsets, ref=AS_OF):
    """Create a habit with check-ins `offsets` days before `ref` (negative = after)."""
    hid = client.post("/habits", json={"name": "Streak"}).json()["id"]
    for off in offsets:
        day = (ref - timedelta(days=off)).isoformat()
        assert client.post(f"/habits/{hid}/checkin", json={"day": day}).status_code == 200
    return hid


def _streak(hid, ref=AS_OF):
    r = client.get(f"/habits/{hid}/streak", params={"as_of": ref.isoformat()})
    assert r.status_code == 200
    return r.json()["streak"]


def test_streak_consecutive_days_across_month_boundary():
    hid = _habit_with_days([0, 1, 2])  # Mar 1, Feb 28, Feb 27
    assert _streak(hid) == 3


def test_streak_stops_at_gap_and_ignores_duplicates():
    hid = _habit_with_days([0, 0, 1, 3, 4])
    assert _streak(hid) == 2


def test_streak_zero_without_checkin_on_reference_day():
    hid = _habit_with_days([1, 2])
    assert _streak(hid) == 0


def test_streak_ignores_future_checkins():
    hid = _habit_with_days([-1, 0])
    assert _streak(hid) == 1


def test_streak_no_checkins_is_zero():
    hid = _habit_with_days([])
    assert _streak(hid) == 0


def test_streak_defaults_to_today():
    hid = _habit_with_days([0, 1], ref=date.today())
    r = client.get(f"/habits/{hid}/streak")
    assert r.status_code == 200
    assert r.json() == {"habit_id": hid, "streak": 2, "as_of": date.today().isoformat()}


def test_streak_rejects_malformed_as_of():
    hid = _habit_with_days([])
    assert client.get(f"/habits/{hid}/streak", params={"as_of": "yesterday"}).status_code == 422


def test_streak_unknown_habit_404():
    assert client.get("/habits/99999/streak").status_code == 404


def test_streak_across_leap_day_and_year_boundary():
    hid = _habit_with_days([0, 1, 2], ref=date(2024, 3, 1))  # Mar 1, Feb 29, Feb 28
    assert _streak(hid, ref=date(2024, 3, 1)) == 3
    hid2 = _habit_with_days([0, 1], ref=date(2027, 1, 1))  # Jan 1, Dec 31
    assert _streak(hid2, ref=date(2027, 1, 1)) == 2


def test_streak_is_per_habit():
    a = _habit_with_days([0, 1, 2])
    b = _habit_with_days([0])
    assert _streak(a) == 3
    assert _streak(b) == 1
