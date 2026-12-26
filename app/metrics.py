"""Prometheus metrics exposed on /metrics."""
from prometheus_client import Counter, Histogram, Info

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Number of HTTP requests",
    ["method", "path", "status"],
)
HTTP_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP response time in seconds",
    ["path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)
LINKS_CREATED = Counter("links_created_total", "Number of short links created")
REDIRECTS = Counter("link_redirects_total", "Number of successful redirects")
APP_INFO = Info("linklite", "Who owns this deployment")
