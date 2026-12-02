from __future__ import annotations

from datetime import datetime

import pytest

from app import create_app
from booking.service import BookingService


FIXED_NOW = datetime(2026, 11, 25, 9, 0)


@pytest.fixture
def service() -> BookingService:
    return BookingService(now_provider=lambda: FIXED_NOW)


@pytest.fixture
def app():
    app = create_app(testing=True)
    app.config.update(SECRET_KEY="test-secret")
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def logged_in_client(client):
    response = client.post(
        "/login",
        data={"phone": "13800001111", "password": "Golf123"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    return client

