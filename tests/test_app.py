"""Automated tests. They run locally and in the GitHub Actions pipeline."""
import json
import logging

import pytest
from fastapi.testclient import TestClient

from app import main
from app.logging_setup import JsonFormatter


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    with TestClient(main.app, follow_redirects=False) as test_client:
        yield test_client


def create(client, url="https://example.com/page"):
    response = client.post("/links", json={"url": url})
    assert response.status_code == 201
    return response.json()["code"]


def test_health_is_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_reports_broken_database(client, tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "missing-folder" / "x.db"))
    assert client.get("/health").status_code == 503


def test_short_link_redirects_and_counts_the_click(client):
    code = create(client)
    response = client.get(f"/r/{code}")
    assert response.status_code == 307
    assert response.headers["location"] == "https://example.com/page"
    assert main.storage.latest()[0]["clicks"] == 1


def test_unknown_code_returns_404(client):
    assert client.get("/r/nothere").status_code == 404


@pytest.mark.parametrize("bad_url", ["not-a-url", "ftp://example.com", "javascript:alert(1)"])
def test_invalid_url_is_rejected(client, bad_url):
    assert client.post("/links", json={"url": bad_url}).status_code == 422


def test_unreachable_target_returns_502(client, monkeypatch):
    def broken_dns(host):
        raise OSError("name not known")

    monkeypatch.setattr(main, "is_public_host", broken_dns)
    assert client.get(f"/links/{create(client)}/check").status_code == 502


def test_check_refuses_private_addresses(client):
    code = create(client, "http://127.0.0.1:9090/")
    assert client.get(f"/links/{code}/check").status_code == 400


def test_home_page_escapes_html(client):
    create(client, "https://example.com/?q='<script>")
    assert "'<script>" not in client.get("/").text


def test_metrics_use_the_route_template(client):
    code = create(client)
    client.get(f"/r/{code}")
    text = client.get("/metrics").text
    assert 'path="/r/{code}",status="307"' in text
    assert code not in text


def test_logs_are_json_with_level_and_student():
    record = logging.LogRecord("linklite", logging.WARNING, "", 0, "hello", None, None)
    record.ctx = {"code": "abc"}
    event = json.loads(JsonFormatter().format(record))
    assert event["level"] == "warning"
    assert event["code"] == "abc"
    assert "student_id" in event
