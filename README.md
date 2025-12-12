# Event-Driven Workflow Orchestration Engine

## 1. Overview

This system implements a production-grade, event-driven workflow engine that executes Directed Acyclic Graph (DAG) workflows. Workflows are defined through a JSON payload and executed asynchronously across distributed workers using a message broker.

The engine supports:
- DAG validation (structure + cycles)
- Parallel execution of independent branches
- Data passing between nodes using template syntax `{{ node_id.output_key }}`
- Mocked external/LLM workers
- Safe idempotency for orchestrator and workers
- Correct handling of fan-out / fan-in and race conditions

API endpoints respond synchronously, while execution runs asynchronously in the background.

---

## 2. Run locally (no env setup)

Prerequisites
- Docker Desktop / Docker Engine with Compose v2
- GNU Make

Make commands
- Start all services (API, orchestrator, worker, Postgres, Redis):
  ```bash
  make docker-up
  ```
- Starting with multiple workers:
  ```bash
  make docker-up --scale worker=5
  ```
- Tail logs (press Ctrl+C to stop tailing):
  ```bash
  make docker-logs
  ```
- Stop and remove the stack:
  ```bash
  make docker-down
  ```

Quick E2E test using `sample.json`
```bash
# Create a workflow (returns execution_id)
EXEC=$(curl -sS -H 'Content-Type: application/json' \
  -d @sample.json http://localhost:8000/workflow | jq -r .execution_id)

# Trigger the execution
curl -sS -X POST http://localhost:8000/workflow/trigger/$EXEC | jq .

# Poll status until Completed
watch -n 0.5 curl -sS http://localhost:8000/workflows/$EXEC | jq .

# Fetch results
curl -sS http://localhost:8000/workflows/$EXEC/results | jq .
```

Notes
- API is available at http://localhost:8000 (Swagger UI at `/docs`).
- If `make docker-up` fails, ensure Docker is running and ports 5432/6379/8000 are free.

---

## 3. Architecture Overview

The system consists of four main services:

### API Service (FastAPI)
- Accepts workflow definitions.
- Validates the DAG.
- Creates executions.
- Exposes workflow status and results.
- Returns responses synchronously while execution continues in background.

### Orchestrator Service
- Subscribes to workflow events.
- Drives node scheduling and dependency resolution.
- Ensures correct parallelism and race-safe fan-in.
- Emits node tasks to workers.
- Handles `NodeCompleted` / `NodeFailed` events idempotently.

### Message Broker (Redis)
- `workflow.events`: orchestration events
- `worker.tasks`: tasks sent to workers
- Provides at-least-once delivery semantics.

### Worker Services
- Mock external API calls by sleeping 1-2 seconds and returning dummy output.
- Mock LLM operations by generating synthetic text.
- Emit `NodeCompleted` / `NodeFailed`.
- Completely stateless and idempotent.

### Project Structure

Follow this project structure:

```
workflow-tasker/
    alembic.ini
    alembic/
        env.py
        versions/
    app/
        api/                  # Controllers / HTTP layer
            routes_workflows.py
            deps.py
        schemas/              # Pydantic DTOs
            workflows.py
            common.py
        domain/               # Core domain model and rules
            workflows.py
            executions.py
        services/             # Application services / orchestration logic
            workflow_service.py
            orchestrator_service.py
            template_resolver.py
        infrastructure/       # Adapters for DB and broker
            db/
                config.py
                session.py
                models.py
                repositories.py
            broker/
                base.py
                redis_broker.py
        worker/               # Worker entrypoint and handlers
            main.py
            handlers.py
    tests/
```

---

## 4. Key Design Decisions and Trade-offs

### DAG validation and cycle detection
- What we do: Pydantic schema validation + Kahn’s Algorithm for cycle detection; reject duplicate node IDs, unknown handlers, missing dependencies, and graphs without roots.
- Why: Kahn’s provides O(V+E) complexity and a clear proof of acyclicity before persisting.
- Alternatives: DFS-based cycle detection (equivalent complexity), or defer validation to runtime (worse UX, harder debugging).

### Fan-in correctness (A → {B,C} → D)
- What we do: Precompute `remaining_dependencies` for each node and persist per execution. On each `NodeCompleted`, decrement each child’s counter in the DB; when it reaches 0 and the child is still `Pending`, schedule it once.
- Why: A single integer counter per node keeps state compact and race-safe under transactional updates.
- Alternatives: In-memory counters with locks (not suitable for distributed orchestrators), or complex join queries on every event (heavier load, harder to reason about).

### Idempotency and delivery semantics
- What we do: Treat the broker as at-least-once. Workers perform an atomic SQL update to claim a node (PENDING → RUNNING); if 0 rows are affected, the task is a duplicate/late and is ignored. Orchestrator’s `mark_node_completed` is idempotent; repeated events are safe. 
- Why: Strong correctness under duplicates and races, with simple primitives.
- Alternatives: Exactly-once semantics are costly; a common pragmatic approach is idempotency at the application layer.

### Broker choice: Redis Pub/Sub (now) vs Streams (recommended next)
- What we do: Pub/Sub for simplicity in this scope. With multiple workers, tasks are broadcast to all; only the first to claim runs, others log duplicate/late.
- Trade-off: Extra “duplicate” attempts (safe but noisy). Simpler to set up and explain.
- Alternative (recommended): Redis Streams + Consumer Groups for one-task-to-one-worker delivery, explicit acking, retries, and pending/claim. This reduces duplicate attempts and improves backpressure handling.

### Template resolution location
- What we do: Orchestrator resolves templates just-in-time before scheduling a node. Workers receive fully resolved configs and stay stateless.
- Why: Centralizes data-dependency logic and eliminates template support in workers.
- Alternatives: Worker-side resolution (leaks orchestration concerns into workers), or pre-resolve at creation (impossible when templates depend on runtime outputs).

## 5. Operational Notes
- Parallelism: Independent nodes are emitted at the same time and can be processed concurrently by scaling workers.
- Duplicate task logs with many workers are expected under Pub/Sub (broadcast). If you want queue semantics, use Streams.
