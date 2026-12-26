"""Check that metrics, alert rules and logs really arrived in Prometheus and Loki."""
import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

PROMETHEUS = "http://127.0.0.1:9090/api/v1"


def fetch(url: str) -> dict:
    return json.load(urllib.request.urlopen(url, timeout=5))["data"]


def metric(query: str) -> list:
    return fetch(f"{PROMETHEUS}/query?" + urllib.parse.urlencode({"query": query}))["result"]


def rules() -> list:
    return fetch(f"{PROMETHEUS}/rules")["groups"]


def logs(query: str) -> list:
    # Loki has no published port, so the question is asked from inside the network.
    code = (
        "import sys, urllib.parse, urllib.request as r;"
        "q = urllib.parse.urlencode({'query': sys.argv[1]});"
        "print(r.urlopen('http://loki:3100/loki/api/v1/query_range?' + q, timeout=5).read().decode())"
    )
    command = ["docker", "compose", "exec", "-T", "app", "python", "-c", code, query]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    return json.loads(result.stdout)["data"]["result"]


CHECKS = {
    "Prometheus reaches the application": lambda: metric('up{job="linklite"} == 1'),
    "Prometheus has request metrics": lambda: metric("http_requests_total > 0"),
    "Prometheus loaded the alert rules": rules,
    "Loki has info logs": lambda: logs('{service="linklite", level="info"}'),
    "Loki has warning logs": lambda: logs('{service="linklite", level="warning"}'),
    "Loki has error logs": lambda: logs('{service="linklite", level="error"}'),
}


def run(check) -> bool:
    for _ in range(12):  # new data needs a few seconds to arrive
        try:
            if check():
                return True
        except (OSError, subprocess.CalledProcessError):
            pass  # the tool is still starting
        time.sleep(2)
    return False


with ThreadPoolExecutor() as pool:
    results = dict(zip(CHECKS, pool.map(run, CHECKS.values())))
for name, passed in results.items():
    print("OK  " if passed else "FAIL", name)
sys.exit(not all(results.values()))
