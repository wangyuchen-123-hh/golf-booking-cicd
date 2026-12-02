from __future__ import annotations

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from selenium import webdriver
from selenium.webdriver import EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


ROOT = Path(__file__).resolve().parents[2]
SCREENSHOT_DIR = ROOT / "screenshots"
RESULTS_DIR = ROOT / "test-results"


def capture(driver, url: str, output_name: str, selector: str, zoom: str = "85%") -> None:
    driver.get(url)
    WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
    driver.execute_script(f"document.body.style.zoom='{zoom}'")
    driver.save_screenshot(str(SCREENSHOT_DIR / output_name))


def main() -> None:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(RESULTS_DIR))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    options = EdgeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,1080")
    options.add_argument("--disable-gpu")
    options.add_argument("--hide-scrollbars")
    driver = webdriver.Edge(options=options)
    driver.set_window_size(1440, 1080)
    try:
        capture(
            driver,
            f"{base_url}/unit-test-report.html",
            "10_unit_test_report.png",
            "#results-table, body",
            "100%",
        )
        show_all = driver.find_elements(By.ID, "show_all_details")
        if show_all:
            show_all[0].click()
            WebDriverWait(driver, 5).until(
                EC.visibility_of_element_located((By.CSS_SELECTOR, "tbody tr"))
            )
            driver.execute_script("document.body.style.zoom='65%'")
            driver.save_screenshot(str(SCREENSHOT_DIR / "10b_unit_test_details.png"))
        capture(
            driver,
            f"{base_url}/coverage/index.html",
            "11_coverage_overview.png",
            "#total, body",
            "150%",
        )
    finally:
        driver.quit()
        server.shutdown()
        server_thread.join(timeout=5)


if __name__ == "__main__":
    main()

