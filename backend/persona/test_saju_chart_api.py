"""POST /saju/chart API 테스트: Facade(Origin 검사) → Hub → persona Spoke 전체 경로, 가짜 Supabase 사용.

확인: 입력 처리(양력·음력·윤달·시간 미상·성별), 실제 계산값, 오류 응답, 개인정보 미저장·로그 미노출.
"""

import json
import logging
from datetime import date

import httpx
import pytest

from persona.model.saju_chart_model import SajuChartRequest
from persona.service.saju_chart_service import SajuChartService
from spokes.member.test_member import new_client, supabase  # noqa: F401  (supabase 는 pytest fixture)

BASE = {"calendar_type": "solar", "birth_year": 1990, "birth_month": 5, "birth_day": 15, "birth_time": "14:30", "gender": "female"}
PRIVATE_VALUES = ("1990", "14:30", "female", "1990-05-15")


ACTIVITY_CALLS: list[str] = []


@pytest.fixture
def store_calls(supabase, monkeypatch):  # noqa: F811
    """사주 요청 현황 기록(saju_requests)으로 나가는 요청을 가로채 본문을 모읍니다."""
    original, calls = supabase.handle, []

    def route(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/v1/saju_requests":
            calls.append((request.method, request.content.decode()))
            return httpx.Response(201 if request.method == "POST" else 200, json=[{"id": "request-1"}])
        if request.url.path == "/rest/v1/activity_logs" and request.method == "POST":
            ACTIVITY_CALLS.append(request.content.decode())
        return original(request)

    ACTIVITY_CALLS.clear()

    monkeypatch.setattr(supabase, "handle", route)
    return calls


def post(body, client=None):
    return (client or new_client()).post("/saju/chart", json=body)


# ---------- 성공 ----------

def test_solar_chart_returns_real_values(store_calls, caplog):
    caplog.set_level(logging.DEBUG)
    result = post(BASE)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    data = result.json()
    assert [p["pillar"]["name"] for p in data["pillars"]] == ["경오", "신사", "경진", "계미"]
    assert data["day_master"] == {"stem": "경", "stem_hanja": "庚", "element": "metal", "yin_yang": "yang"}
    assert data["lunar_date"] == {"year": 1990, "month": 4, "day": 21, "is_leap_month": False}
    assert round(sum(data["elements"]["weighted"]["percentages"].values()), 1) == 100.0
    assert data["elements"]["surface"]["percentages"]["metal"] == 37.5
    assert data["pillars"][0]["stem_ten_god"]["name"] == "비견"
    assert data["pillars"][2]["stem_ten_god"] is None  # 일간 자신
    assert data["strength"]["level"] == "strong"
    assert data["useful_god"]["eokbu"]["primary_element"] == "fire"
    assert data["useful_god"]["johu"]["status"] == "required"
    assert {s["code"] for s in data["nobles"]} == {"cheoneul", "cheondeok", "woldeok"}
    assert data["major_luck"]["direction"] == "backward" and data["major_luck"]["start_age"] == 3
    assert data["major_luck"]["cycles"][0]["luck"]["pillar"]["name"] == "경진"
    assert len(data["age_bands"]) == 9 and len(data["annual_luck"]) == 2
    assert all(len(group["months"]) == 12 for group in data["monthly_luck"])
    assert data["lucky_info"]["colors"][:2] == ["빨강", "주황"]

    # 요청 현황에는 상태·시간만 기록되고 출생 정보는 DB 로 나가지 않습니다.
    assert [method for method, _ in store_calls] == ["POST", "PATCH"]
    for _, body in store_calls:
        assert not any(value in body for value in PRIVATE_VALUES)
    # 서버 로그에도 출생 정보가 없습니다.
    assert not any(value in record.getMessage() for record in caplog.records for value in PRIVATE_VALUES)


def test_unknown_birth_time_has_no_hour_pillar(store_calls):
    data = post({**BASE, "birth_time": None}).json()
    assert data["hour_known"] is False and data["birth_time"] is None
    assert [p["key"] for p in data["pillars"]] == ["year", "month", "day"]
    assert data["elements"]["character_count"] == 6
    assert data["major_luck"]["start_age_approximate"] is True
    assert "birth_time_unknown" in {w["code"] for w in data["warnings"]}
    assert "hour_unknown" in {n["code"] for n in data["notes"]}
    assert all("hour" not in item["positions"] for item in data["interactions"] + data["sinsal"] + data["nobles"])


def test_omitted_birth_time_is_unknown(store_calls):
    body = {key: value for key, value in BASE.items() if key != "birth_time"}
    assert post(body).json()["hour_known"] is False


def test_lunar_and_leap_month_input(store_calls):
    lunar = post({**BASE, "calendar_type": "lunar", "birth_month": 4, "birth_day": 21}).json()
    assert lunar["solar_date"] == "1990-05-15"
    leap = post({**BASE, "calendar_type": "lunar", "birth_year": 2020, "birth_month": 4, "birth_day": 1, "is_leap_month": True}).json()
    assert leap["solar_date"] == "2020-05-23"
    assert leap["lunar_date"] == {"year": 2020, "month": 4, "day": 1, "is_leap_month": True}


def test_gender_changes_major_luck_direction(store_calls):
    female = post(BASE).json()["major_luck"]["direction"]
    male = post({**BASE, "gender": "male"}).json()["major_luck"]["direction"]
    assert (female, male) == ("backward", "forward")


def test_zi_hour_unified_boundary(store_calls):
    before = post({**BASE, "birth_time": "22:59"}).json()
    after = post({**BASE, "birth_time": "23:00"}).json()
    assert before["pillar_day_date"] == "1990-05-15" and after["pillar_day_date"] == "1990-05-16"
    assert after["pillars"][3]["pillar"]["branch"] == "자"


def test_service_uses_reference_date():
    chart = SajuChartService().calculate(SajuChartRequest(**BASE), today=date(2027, 1, 2))
    assert chart.reference_date == date(2027, 1, 2)
    assert [a.year for a in chart.annual_luck] == [2027, 2028]
    assert chart.current_major_luck_order == 4  # 만 36세: 33~42세 대운(정축)
    assert chart.major_luck.cycles[3].luck.pillar.name == "정축"
    assert chart.current_saju_year == 2026
    assert [b.timeline for b in chart.age_bands][:4] == ["past", "past", "current", "future"]


def test_works_without_supabase(monkeypatch):
    """요청 현황 저장소가 없어도(로컬) 계산은 정상 동작합니다."""
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    chart = SajuChartService().calculate(SajuChartRequest(**BASE))
    assert chart.pillars[0].pillar.name == "경오"


# ---------- 오류 ----------

@pytest.mark.parametrize(
    ("change", "fragment"),
    [
        ({"calendar_type": "lunar", "birth_year": 2021, "birth_month": 4, "birth_day": 1, "is_leap_month": True}, "윤4월이 없습니다"),
        ({"calendar_type": "lunar", "birth_month": 1, "birth_day": 30}, "29일까지"),
        ({"birth_month": 2, "birth_day": 30}, "존재하지 않는 양력 날짜"),
        ({"birth_year": 1899}, "지원 범위"),
        ({"birth_year": 2030}, "미래"),
        ({"is_leap_month": True}, "음력"),
        ({"birth_year": 1987, "birth_month": 5, "birth_day": 10, "birth_time": "02:30"}, "서머타임"),
    ],
)
def test_invalid_birth_information_returns_400(store_calls, change, fragment):
    result = post({**BASE, **change})
    assert result.status_code == 400, result.text
    assert fragment in result.json()["detail"]
    assert store_calls[-1][0] == "PATCH" and '"failed"' in store_calls[-1][1]


@pytest.mark.parametrize(
    "change",
    [{"gender": "other"}, {"calendar_type": "moon"}, {"birth_month": 13}, {"birth_time": "25:00"}, {"name": "홍길동"}],
)
def test_malformed_request_returns_422(store_calls, change):
    assert post({**BASE, **change}).status_code == 422


def test_requires_allowed_origin(store_calls):
    from fastapi.testclient import TestClient

    from main import app

    assert TestClient(app).post("/saju/chart", json=BASE).status_code == 403
    assert TestClient(app, headers={"Origin": "https://evil.example"}).post("/saju/chart", json=BASE).status_code == 403
    assert store_calls == []


def test_response_is_json_serializable_without_private_name(store_calls):
    text = post(BASE).text
    json.loads(text)
    assert "name\":\"홍" not in text


def test_usage_is_counted_without_private_data(store_calls):
    """활동 기록(activity_logs)에는 사주 이용 1건만 남고 출생 정보·결과는 남지 않습니다."""
    assert post(BASE).status_code == 200
    assert len(ACTIVITY_CALLS) == 1
    rows = json.loads(ACTIVITY_CALLS[0])
    rows = rows if isinstance(rows, list) else [rows]
    assert [(row["service"], row["activity_type"]) for row in rows] == [("saju", "service_use")]
    assert set(rows[0]) <= {"visitor_key", "actor_type", "actor_key", "service", "activity_type", "dedupe_key"}
    assert not any(value in ACTIVITY_CALLS[0] for value in PRIVATE_VALUES + ("경오", "metal", "pillars"))


def test_failed_calculation_is_not_counted(store_calls):
    assert post({**BASE, "birth_month": 2, "birth_day": 30}).status_code == 400
    assert ACTIVITY_CALLS == []
