"""Generate normal requests and a few errors. Usage: python scripts/traffic.py [seconds]"""
import http.client
import json
import random
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

USERS = 4  # simulated users working at the same time
GOOD = ["https://example.com/", "https://www.python.org/", "https://docs.docker.com/"]
BROKEN = "https://this-site-does-not-exist.invalid/"


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    # http.client does not follow redirects, so every request is counted once.
    # 127.0.0.1 instead of localhost: Windows tries IPv6 first and loses 2 seconds.
    conn = http.client.HTTPConnection("127.0.0.1", 8000, timeout=30)
    conn.request(method, path, json.dumps(body) if body else None, {"Content-Type": "application/json"})
    answer = conn.getresponse()
    data = answer.read()
    conn.close()
    is_json = "json" in (answer.getheader("Content-Type") or "")
    return answer.status, json.loads(data) if is_json else {}


def new_link(url: str) -> str:
    return call("POST", "/links", {"url": url})[1]["code"]


def user(end: float, codes: list[str], broken: str) -> Counter:
    seen = Counter()
    while time.time() < end:
        code = random.choice(codes)
        request = random.choices(
            [
                ("GET", f"/r/{code}"),                        # normal redirect
                ("GET", "/"),                                 # home page
                ("POST", "/links", {"url": GOOD[0]}),         # new link
                ("GET", f"/links/{code}/check"),              # slow request
                ("GET", "/r/unknown"),                        # 404 -> warning
                ("POST", "/links", {"url": "not-a-url"}),     # 422 -> warning
                ("GET", f"/links/{broken}/check"),            # 502 -> error
            ],
            weights=[50, 15, 8, 7, 7, 5, 8],
        )[0]
        seen[call(*request)[0]] += 1
        time.sleep(random.uniform(0.1, 0.5))
    return seen


def main() -> None:
    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    codes, broken = [new_link(url) for url in GOOD], new_link(BROKEN)
    end = time.time() + seconds
    with ThreadPoolExecutor(USERS) as pool:
        users = [pool.submit(user, end, codes, broken) for _ in range(USERS)]
    total = sum((u.result() for u in users), Counter())
    print("Requests by status code:", dict(sorted(total.items())))


if __name__ == "__main__":
    main()
