from __future__ import annotations

from datetime import date, timedelta


def booking_payload(notes: str = "路由集成测试") -> dict[str, str]:
    return {
        "booking_date": (date.today() + timedelta(days=2)).isoformat(),
        "start_time": "10:00",
        "end_time": "11:00",
        "party_size": "2",
        "notes": notes,
    }


def test_health_and_login_page_are_available(client) -> None:
    assert client.get("/health").get_json()["status"] == "ok"
    page = client.get("/login")
    assert page.status_code == 200
    assert "开始预约".encode() in page.data


def test_protected_routes_redirect_to_login(client) -> None:
    for path in ["/", "/venues", "/reservations"]:
        response = client.get(path)
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]


def test_invalid_login_flashes_error_and_valid_login_reaches_venues(client) -> None:
    failed = client.post(
        "/login",
        data={"phone": "13800001111", "password": "bad"},
        follow_redirects=True,
    )
    assert "手机号或密码错误".encode() in failed.data

    response = client.post(
        "/login",
        data={"phone": "13800001111", "password": "Golf123"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "选择今天的练习场地".encode() in response.data


def test_venue_filters_render_expected_cards(logged_in_client) -> None:
    response = logged_in_client.get("/venues?q=果岭&type=推杆果岭")
    assert "果岭训练区".encode() in response.data
    assert "湖畔普通打位".encode() not in response.data

    empty = logged_in_client.get("/venues?q=游泳")
    assert "没有找到匹配场地".encode() in empty.data


def test_booking_get_and_post_create_visible_reservation(logged_in_client) -> None:
    form = logged_in_client.get("/venues/V002/book")
    assert form.status_code == 200
    assert "确认预约信息".encode() in form.data

    response = logged_in_client.post(
        "/venues/V002/book",
        data=booking_payload(),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "预约成功".encode() in response.data
    assert "路由集成测试".encode() in response.data
    assert "¥162.00".encode() in response.data


def test_invalid_booking_post_flashes_business_error(logged_in_client) -> None:
    payload = booking_payload()
    payload["start_time"] = "11:00"
    payload["end_time"] = "10:00"
    response = logged_in_client.post(
        "/venues/V002/book",
        data=payload,
        follow_redirects=True,
    )
    assert "结束时间必须晚于开始时间".encode() in response.data


def test_unknown_booking_venue_returns_404(logged_in_client) -> None:
    assert logged_in_client.get("/venues/V404/book").status_code == 404


def test_cancel_route_updates_visible_status(logged_in_client) -> None:
    logged_in_client.post("/venues/V002/book", data=booking_payload("待取消预约"))
    page = logged_in_client.get("/reservations")
    assert "待取消预约".encode() in page.data
    reservation_id = page.data.decode().split('data-reservation-id="', 1)[1].split('"', 1)[0]
    response = logged_in_client.post(
        f"/reservations/{reservation_id}/cancel",
        follow_redirects=True,
    )
    assert "取消成功".encode() in response.data
    assert "已取消".encode() in response.data
    assert "预计退款".encode() in response.data


def test_cancel_route_reports_error_for_missing_record(logged_in_client) -> None:
    response = logged_in_client.post("/reservations/R404/cancel", follow_redirects=True)
    assert "预约记录不存在".encode() in response.data


def test_logout_clears_session(logged_in_client) -> None:
    response = logged_in_client.get("/logout", follow_redirects=True)
    assert "已安全退出".encode() in response.data
    assert "开始预约".encode() in response.data


def test_evidence_pages_and_404(client) -> None:
    for page in ["step1", "step2", "step6"]:
        response = client.get(f"/evidence/{page}")
        assert response.status_code == 200
        assert "AI 辅助测试实验证据".encode() in response.data
    assert client.get("/evidence/unknown").status_code == 404

