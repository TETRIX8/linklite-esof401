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
        "range": {"from": "now-5m", "to": "now"},
    }
    return f"{GRAFANA}/explore?" + urllib.parse.urlencode(
        {"schemaVersion": 1, "orgId": 1, "theme": "light", "panes": json.dumps({"a": pane})}
    )


# name: (address, height of the picture in pixels)
PAGES = {
    "app-home": ("http://127.0.0.1:8000/", 760),
    "prometheus-targets": ("http://127.0.0.1:9090/targets", 300),
    "prometheus-alerts": ("http://127.0.0.1:9090/alerts", 640),
    "grafana-dashboard": (f"{GRAFANA}/d/linklite?theme=light&from=now-3m&to=now", 960),
    "loki-filter-error": (explore('{service="linklite", level="error"}'), 1000),
    "loki-search-text": (explore('{service="linklite"} |= "unknown short code"'), 1000),
}

OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    context = browser.new_context(device_scale_factor=2, color_scheme="light")
    login = context.request.post(
        f"{GRAFANA}/login", data={"user": "admin", "password": os.environ["GRAFANA_PASSWORD"]}
    )
    assert login.ok, f"Grafana login failed: {login.status}"
    # Close the side menu of Grafana, so the content gets the full width.
    context.add_init_script("localStorage.setItem('grafana.navigation.docked', 'false')")
    tabs = {}
    for name, (url, height) in PAGES.items():  # open all pages first, they load in parallel
        tabs[name] = context.new_page()
        tabs[name].set_viewport_size({"width": 1440, "height": height})
        tabs[name].goto(url, wait_until="commit")
    tabs["app-home"].wait_for_timeout(15_000)
    tabs["prometheus-alerts"].get_by_text("HighServerErrorRate").first.click()  # show the rule
    for name, tab in tabs.items():
        tab.bring_to_front()
        tab.wait_for_timeout(1_000)
        tab.screenshot(path=OUT / f"{name}.png")
        print("saved", name)
    browser.close()
