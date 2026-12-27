# SDN Load Balancer

English · [Русский](README.ru.md)

Four controllers start with twelve switches each. One of them still has nearly four times the workload of its neighbors. Which switches would you move first?

This FastAPI service plans migrations for **48 virtual switches**. Open the dashboard, change the busiest controller or limit the number of moves, and compare the two assignments. The service simulates a network. It never sends commands to hardware.

![Controller loads, seven proposed moves and the resulting assignments](docs/dashboard.png)

## Run locally

Use Python 3.11 or 3.12. From the repository root, create a virtual environment and activate it.

```sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS or Linux
source .venv/bin/activate
```

```sh
python -m pip install -r requirements.txt
python -m uvicorn app:app
```

Open the [dashboard](http://127.0.0.1:8000/) or try the [interactive API](http://127.0.0.1:8000/docs). Set the move limit to zero for a baseline, then try two and twelve. Each comparison starts from the same sample until you change it.

## What changes in sample 42?

| Controller | Initial score | After 7 moves |
| --- | ---: | ---: |
| C1 | 46,184 | 21,272 |
| C2 | 11,760 | 20,477 |
| C3 | 12,553 | 20,758 |
| C4 | 12,807 | 20,797 |

The peak falls by **53.9%** in this synthetic example. This measures a load score, not throughput or latency.

Each switch contributes `7 × packet_in + 3 × flows`. The inputs are packet-in events per second and active flow count. The weights are illustrative. Calibrate them against controller telemetry before using the score for capacity planning.

The planner picks the switch whose move to the least loaded controller reduces the sum of squared controller loads the most. Each switch can move once. It stops when the budget runs out or no single move improves the score. Ties go to the lowest ID. This greedy search can miss better assignments that require swaps.

## Try your own data

```sh
curl -s "http://127.0.0.1:8000/sample?seed=42&hot=1" -o sample.json
curl -s -H "Content-Type: application/json" --data-binary @sample.json http://127.0.0.1:8000/plan
```

Use `curl.exe` in Windows PowerShell. Edit the sample to change the move budget (0 to 48) or any switch. IDs must cover 1 to 48 exactly once. Controller IDs run from 1 to 4. The response includes both load vectors, the move list and all final assignments.

## Save a run

The dashboard and planner work without a database. For saved runs, create a local `.env` file with `POSTGRES_PASSWORD=` followed by a fresh alphanumeric password. Stop the local server and run `docker compose up --build`.

Send the same JSON to `POST /runs` and use the returned ID with `GET /runs/{id}`. PostgreSQL stores the input and result. Redis caches reads for five minutes. If Redis is offline, reads fall back to PostgreSQL. Keep this unauthenticated demo on localhost.

## Tests

Run `python -m unittest -v`. The suite checks the example, invalid input and planner invariants across 100 samples. The storage test runs when `TEST_HISTORY=1` points the suite at a test environment with `DATABASE_URL` and optionally `REDIS_URL`. It writes a new record. GitHub Actions provisions both services.
