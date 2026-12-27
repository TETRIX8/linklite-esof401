# LinkLite

Сокращатель ссылок для учебного задания ESOF401. На примере небольшого сервиса показаны упаковка, развёртывание и мониторинг.

`#fastapi` `#sqlite` `#мониторинг`

[![CI/CD](https://github.com/TETRIX8/linklite-esof401/actions/workflows/ci.yml/badge.svg)](https://github.com/TETRIX8/linklite-esof401/actions/workflows/ci.yml)

LinkLite is a small URL shortener written in Python (FastAPI + SQLite). The application is simple on purpose: the project shows how to **package, deploy and observe** it.

**Student:** Salim Fatih · **Student ID:** 20222022737 · **Course:** ESOF401 Software Deployment and Maintenance, İstanbul Nişantaşı University

| Phase | Tool | Configuration |
|---|---|---|
| Packaging | Docker (Engine and Compose) | [`Dockerfile`](Dockerfile), [`docker-compose.yml`](docker-compose.yml) |
| Deployment (CI/CD) | GitHub Actions | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| Monitoring | Prometheus + Grafana | [`monitoring/`](monitoring) |
| Logging (bonus) | Grafana Loki (with Grafana Alloy) | [`logging/`](logging) |

## Start the system

You need Docker with Compose (for example Docker Desktop), about 4 GB of free memory, and Python 3 for the traffic script.

```bash
git clone https://github.com/TETRIX8/linklite-esof401.git linklite
cd linklite
cp .env.example .env          # then open .env and choose a Grafana password
docker compose up -d --build
docker compose ps             # "app" must be "healthy"
```

| What | Address |
|---|---|
| Application | http://localhost:8000 |
| Prometheus | http://localhost:9090/targets and http://localhost:9090/alerts |
| Grafana | http://localhost:3000 – user `admin`, password from `.env` – dashboard "LinkLite" |

Without a local Docker, open the repository in **GitHub Codespaces** and run the same commands there.

## Generate traffic and see the results

```bash
python scripts/traffic.py 60  # 60 seconds of normal requests and errors
python scripts/verify.py      # checks that metrics and logs arrived
```

1. **Grafana → Dashboards → LinkLite**: requests, response time, error rate, warnings and errors.
2. **Prometheus → Alerts**: `HighServerErrorRate` starts to fire after about 15 seconds of errors.
3. **Grafana → Explore → Loki**: search the logs.

```logql
{service="linklite", level="error"}              # filter by log level
{service="linklite"} |= "unknown short code"     # search for a text
{service="linklite"} | json | duration_ms > 200  # slow requests
```

## Endpoints

| Method and path | What it does |
|---|---|
| `GET /` | Web page with the latest links |
| `POST /links` | Creates a short link from `{"url": "https://..."}` |
| `GET /r/{code}` | Redirects to the target and counts the click |
| `GET /links/{code}/check` | Opens the target and reports whether it still works |
| `GET /health` | `200` when the application and database work, otherwise `503` |
| `GET /metrics` | Metrics for Prometheus |

## Architecture

```mermaid
flowchart LR
    dev[Developer] -- git push --> gh[GitHub repository]
    gh --> ci[GitHub Actions<br>build - test - package - demo]
    ci -- image --> ghcr[(GitHub Container<br>Registry)]
    subgraph compose [Docker Compose]
        app[LinkLite app :8000]
        prom[Prometheus :9090]
        alloy[Grafana Alloy]
        loki[(Loki :3100)]
        graf[Grafana :3000]
        prom -- "scrapes /metrics every 5 s" --> app
        app -- "JSON logs (stdout)" --> alloy
        alloy --> loki
        graf -- PromQL --> prom
        graf -- LogQL --> loki
    end
    user[User] --> app
    user --> graf
```

## Pipeline

Every push to `main` runs four jobs, one after the other:

1. **build** – installs the packages and compiles the code.
2. **test** – runs the automated tests.
3. **package** – builds the Docker image and pushes it to GitHub Container Registry.
4. **demo** – starts the whole system with Docker Compose, generates traffic, checks that metrics and logs arrived, and saves screenshots in the `evidence` artifact.

## Run the tests

```bash
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest -v
```

## Stop

```bash
docker compose down           # add -v to delete the stored data as well
```
