from __future__ import annotations

import threading
from datetime import date, timedelta
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver import EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait
from werkzeug.serving import make_server


ROOT = Path(__file__).resolve().parents[2]
SCREENSHOT_DIR = ROOT / "screenshots"


@pytest.fixture
def live_server():
    from app import create_app

    app = create_app(testing=True)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join(timeout=5)


@pytest.fixture
def edge_driver():
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    options = EdgeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,1080")
    options.add_argument("--disable-gpu")
    options.add_argument("--hide-scrollbars")
    driver = webdriver.Edge(options=options)
    driver.set_window_size(1440, 1080)
    yield driver
    driver.quit()


def save_screenshot(driver, name: str) -> None:
    driver.execute_script("window.scrollTo(0, 0)")
    driver.save_screenshot(str(SCREENSHOT_DIR / name))


def test_full_booking_and_cancellation_flow(live_server: str, edge_driver) -> None:
    driver = edge_driver
    wait = WebDriverWait(driver, 15)

    driver.get(f"{live_server}/login")
    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "[data-testid='login-form']"))
    )
    save_screenshot(driver, "04_ui_login.png")

    driver.find_element(By.ID, "phone").clear()
    driver.find_element(By.ID, "phone").send_keys("13800001111")
    driver.find_element(By.ID, "password").clear()
    driver.find_element(By.ID, "password").send_keys("Golf123")
    driver.find_element(By.ID, "login-submit").click()

    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "[data-testid='venue-filter']"))
    )
    assert "林晓" in driver.page_source
    search = driver.find_element(By.ID, "venue-query")
    search.send_keys("果岭")
    Select(driver.find_element(By.ID, "venue-type")).select_by_visible_text("推杆果岭")
    driver.find_element(By.ID, "venue-search").click()
    wait.until(EC.url_contains("/venues?"))
    wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "[data-venue-id='V002']")))
    assert "湖畔普通打位" not in driver.page_source
    save_screenshot(driver, "05_ui_venue_filter.png")

    driver.find_element(By.CSS_SELECTOR, "[data-venue-id='V002'] .text-link").click()
    wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "[data-testid='booking-form']"))
    )
    booking_date = (date.today() + timedelta(days=2)).isoformat()
    date_input = driver.find_element(By.ID, "booking-date")
    driver.execute_script(
        "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('input', {bubbles:true}));",
        date_input,
        booking_date,
    )
    Select(driver.find_element(By.ID, "start-time")).select_by_value("10:00")
    Select(driver.find_element(By.ID, "end-time")).select_by_value("11:30")
    driver.find_element(By.ID, "party-size").clear()
    driver.find_element(By.ID, "party-size").send_keys("2")
    driver.find_element(By.ID, "booking-notes").send_keys("UI自动化测试预约")
    save_screenshot(driver, "06_ui_booking_form.png")

    driver.find_element(By.ID, "booking-submit").click()
    wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "[data-testid='flash-success']")))
    assert "预约成功" in driver.find_element(By.CSS_SELECTOR, "[data-testid='flash-success']").text
    assert "UI自动化测试预约" in driver.page_source
    save_screenshot(driver, "07_ui_booking_success.png")

    driver.refresh()
    wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "[data-reservation-id]")))
    reservation_card = driver.find_element(By.CSS_SELECTOR, "[data-reservation-id]")
    assert "已确认" in reservation_card.text
    assert "UI自动化测试预约" in reservation_card.text
    save_screenshot(driver, "08_ui_reservation_list.png")

    reservation_card.find_element(By.CSS_SELECTOR, ".cancel-booking").click()
    wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "[data-testid='flash-success']")))
    assert "取消成功" in driver.find_element(By.CSS_SELECTOR, "[data-testid='flash-success']").text
    assert "已取消" in driver.page_source
    assert "预计退款" in driver.page_source
    save_screenshot(driver, "09_ui_cancel_success.png")


def test_capture_evidence_pages(live_server: str, edge_driver) -> None:
    driver = edge_driver
    for page, filename in [
        ("step1", "01_step1_module_requirements.png"),
        ("step2", "02_step2_ai_test_review.png"),
        ("step6", "03_step6_ai_reliability.png"),
    ]:
        driver.get(f"{live_server}/evidence/{page}")
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".evidence-shell"))
        )
        page_height = driver.execute_script(
            "return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)"
        )
        driver.set_window_size(1440, min(max(960, page_height + 30), 1800))
        save_screenshot(driver, filename)

