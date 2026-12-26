"""Open every tool in a headless browser and save screenshots to evidence/."""
import json
import os
import pathlib
import urllib.parse

from playwright.sync_api import sync_playwright

OUT = pathlib.Path("evidence")
GRAFANA = "http://127.0.0.1:3000"


def explore(query: str) -> str:
    pane = {
        "datasource": "loki",
        "queries": [{"refId": "A", "expr": query, "datasource": {"type": "loki", "uid": "loki"}}],
        "range": {"from": "now-15m", "to": "now"},
    }
    return f"{GRAFANA}/explore?" + urllib.parse.urlencode(
        {"schemaVersion": 1, "orgId": 1, "panes": json.dumps({"a": pane})}
    )


PAGES = {
    "app-home": "http://127.0.0.1:8000/",
    "prometheus-targets": "http://127.0.0.1:9090/targets",
    "prometheus-alerts": "http://127.0.0.1:9090/alerts",
    "grafana-dashboard": f"{GRAFANA}/d/linklite?kiosk&from=now-5m&to=now",
    "loki-filter-error": explore('{service="linklite", level="error"}'),
    "loki-search-text": explore('{service="linklite"} |= "unknown short code"'),
}

OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    context = browser.new_context(
        viewport={"width": 1440, "height": 1000}, device_scale_factor=2, color_scheme="light"
    )
    login = context.request.post(
        f"{GRAFANA}/login", data={"user": "admin", "password": os.environ["GRAFANA_PASSWORD"]}
    )
    assert login.ok, f"Grafana login failed: {login.status}"
    tabs = {}
    for name, url in PAGES.items():  # open all the pages first, so they load in parallel
        tabs[name] = context.new_page()
        tabs[name].goto(url, wait_until="commit")
    tabs["app-home"].wait_for_timeout(15_000)
    for name, tab in tabs.items():
        tab.bring_to_front()
        tab.wait_for_timeout(1_000)
        tab.screenshot(path=OUT / f"{name}.png")
        print("saved", name)
    browser.close()
