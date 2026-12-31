<a id="readme-top"></a>

<div align="center">

<h1>🔀 StackMigrate</h1>

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=700&size=24&pause=1400&color=8B5CF6&center=true&vCenter=true&width=780&height=50&lines=Migrate+a+module+between+tech+stacks;Comprehend+%E2%86%92+Synthesize+%E2%86%92+Test+%E2%86%92+Approve+%E2%86%92+Ship;An+agentic+pipeline+built+on+LangGraph" alt="StackMigrate: migrate a module between tech stacks" />

<p>
An agentic system that reads a scoped module of a codebase, understands what it does,<br/>
and rewrites it in another stack — tested in a sandbox, budget-capped, and <b>never published without a human saying yes</b>.
</p>

<p>
  <img src="https://img.shields.io/badge/python-3.12%20%7C%203.13-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12 | 3.13" />
  <img src="https://img.shields.io/badge/LangGraph-state%20machine-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white" alt="LangGraph" />
  <img src="https://img.shields.io/badge/FastAPI-async%20API-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Celery-workers-37814A?style=for-the-badge&logo=celery&logoColor=white" alt="Celery" />
</p>
<p>
  <img src="https://img.shields.io/badge/PostgreSQL-checkpoints-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/Redis-queue-DC382D?style=for-the-badge&logo=redis&logoColor=white" alt="Redis" />
  <img src="https://img.shields.io/badge/Docker-sandboxed-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
  <a href="https://github.com/AdityaDabgotra/StackMigrate/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/AdityaDabgotra/StackMigrate/ci.yml?style=for-the-badge&logo=githubactions&logoColor=white&label=CI" alt="CI status" /></a>
</p>
<p>
  <img src="https://img.shields.io/badge/roadmap-10%20of%2010%20steps-8B5CF6?style=for-the-badge" alt="10 of 10 roadmap steps" />
</p>

<img src="https://skillicons.dev/icons?i=python,spring,fastapi,postgres,redis,docker,githubactions&theme=dark" alt="Tech stack icons" />

<br/><br/>

<b>
<a href="#-highlights">✨ Highlights</a> &nbsp;•&nbsp;
<a href="#-how-it-works">🧠 How it works</a> &nbsp;•&nbsp;
<a href="#-safety-model">🔒 Safety</a> &nbsp;•&nbsp;
<a href="#-quick-start">🚀 Quick start</a> &nbsp;•&nbsp;
<a href="#-api">🔌 API</a> &nbsp;•&nbsp;
<a href="#-configuration">🔧 Config</a> &nbsp;•&nbsp;
<a href="#-roadmap">🧭 Roadmap</a> &nbsp;•&nbsp;
<a href="#-status-and-known-gaps">🚧 Status</a>
</b>

</div>

<br/>

> [!NOTE]
> **Example.** Point it at a Spring Boot `@RestController` module. It reads the code, writes a framework-agnostic description of what the module does, generates FastAPI code for it in parallel, runs the tests in a locked-down Docker container, fixes what fails, and — only after a reviewer approves — opens a pull request.

---

## ✨ Highlights

<table>
<tr>
<td width="50%" valign="top">

### 🧬 Stack-agnostic by design
Comprehension reads source code and produces a plain-language **intermediate representation**. Synthesis reads *only* that IR, never the original code. Adding a stack means writing one adapter, not a pipeline per stack pair.

</td>
<td width="50%" valign="top">

### ⚡ Parallel, dependency-aware generation
Tasks fan out with LangGraph's `Send()`. A task runs once the tasks it depends on have succeeded, so a repository → service → router chain completes in waves, in a single run.

</td>
</tr>
<tr>
<td valign="top">

### 🔁 Self-correcting
A failed test run goes to an LLM error analyzer that names the guilty tasks and decides retry vs. escalate. Retries are bounded twice over: per task and per global round.

</td>
<td valign="top">

### 📦 Sandboxed execution
Generated code never runs on the host. Install and test run in separate containers: non-root, capabilities dropped, read-only root filesystem, resource-limited, and **network disabled** during tests.

</td>
</tr>
<tr>
<td valign="top">

### 💸 Budget guard
Three independent ceilings — **cost**, **LLM call count** and **wall clock** — enforced at one central gate. A run that can't afford its remaining work aborts cleanly instead of publishing a partial migration.

</td>
<td valign="top">

### 🙋 Human-in-the-loop approval
The graph truly *pauses* (a checkpointed LangGraph `interrupt()`) and resumes on a decision. The gate **fails closed**: only an explicit `approved: true` opens a PR.

</td>
</tr>
<tr>
<td valign="top">

### 🔭 Observable
One structured JSON log line per node (run id, duration, phase, cost, budget left). Optional LangSmith tracing, searchable by run.

</td>
<td valign="top">

### 🚢 Deployable
Docker image, `docker-compose` (Postgres + Redis + API + Celery worker), API-key auth, CI. Runs are durable: state lives in Postgres checkpoints.

</td>
</tr>
</table>

<p align="right"><a href="#readme-top">⬆ back to top</a></p>

---

## 🧠 How it works

Two phases that never share a code path:

| Phase | Reads | Produces |
|---|---|---|
| 🔍 **Comprehension** | Source code (any supported stack) | An `IntermediateRepresentation`: endpoints, services, data models, auth, business logic |
| 🛠️ **Synthesis** | **Only the IR** | Target-stack code, one task per target file |

### Supported backend modules

Read the current registry with `GET /stacks` using the same API key as a migration. Unknown source or target keys return 422 before queueing.

| Direction | Registry keys |
|---|---|
| Source | `springboot`, `express`, `nestjs`, `fastapi`, `flask`, `django`, `rails`, `laravel`, `aspnetcore`, `gin`, `axum` |
| Target | `fastapi`, `flask`, `express` |

Spring Boot uses its Java package selector. For the other readers prefer `"scope_description": "path:src/orders"` for a directory or `"path:src/orders.ts"` for one file. A name such as `orders` matches path words. An explicit `*` selects the full eligible tree. Readers skip hidden paths, common build, dependency and test directories and symlinks. Limits are 200 files, 256 KiB per file and 4 MiB total. Select only files suitable for sending to your configured model provider.

These readers use framework-specific prompts on UTF-8 source files. Review unresolved cross-file routes and dependencies. Registry coverage alone does not establish equivalence on a real application.

### Target runtime requirements

| Key | Fresh app | Generated route contract | Sandbox |
|---|---|---|---|
| `fastapi` | `app/main.py` | Export `router` from `app/routers/*.py` | Python 3.12, pytest |
| `flask` | `app/main.py` | Export `bp` from `app/routes/*.py` | Python 3.12, pytest |
| `express` | `src/app.js` | Export a CommonJS router from `src/routes/*.js` | Node 22, node:test |

Example request body for a dry run (replace the repository and scope with your own).

```json
{
  "source_repo_url": "https://github.com/org/orders.git",
  "source_stack": "django",
  "target_stack": "express",
  "scope_description": "path:orders"
}
```

Fresh scaffolds auto-register route modules. With `target_repo_url`, supply compatible wiring and tests in the checkout. Python targets require simple registry requirements in `requirements.txt` with binary wheels. Express uses registry version ranges from `package.json` with lifecycle scripts disabled. Custom indexes, lockfile resolution, private packages and local dependencies are unsupported. Installation sees only a sanitized manifest. Tests mount the workspace and staged packages read-only with networking disabled. Include behavior tests for your application. The scaffold health check alone cannot verify equivalence.

### What the tests cover

The CI matrix exercises all 11 built-in readers against all 3 writers, including same-stack requests. The 33 cases use fixed model responses and a simulated sandbox. They check scope, routing, cross-stack isolation, output paths, file contents and budgeting. Separate Docker tests serve a fixture endpoint on each target and run a custom library example. Neither suite measures live model accuracy.

### Register another stack

The API and worker read `STACKMIGRATE_PROFILES_JSON` at startup. Supply the same trusted JSON on both. Start with [examples/profiles.json](examples/profiles.json), which adds a TypeScript library reader and a Node CommonJS target. Restart both services after changing the profiles.

```powershell
$env:STACKMIGRATE_PROFILES_JSON = Get-Content -Raw examples/profiles.json
docker compose up --build
```

```bash
export STACKMIGRATE_PROFILES_JSON="$(cat examples/profiles.json)"
docker compose up --build
```

1. Add a source key with filename extensions and extraction guidance. The `behavior` unit can describe a public interface, state transitions, side effects and dependencies outside HTTP applications.
2. Add a target key with a relative directory, extension and conventions. Each unit maps to a normalized snake_case filename. Units mapping to the same file share an editor.
3. Provide a trusted prebuilt test image, an argument list and an exact output line indicating success. Custom targets skip installation and run offline with a read-only checkout. The suite must exit zero and print the configured line. Prefer immutable image digests and a test command that rejects empty suites.
4. Check `GET /stacks`. Targets in `requires_target_repo` need a checkout with the target project and tests. Requests select registered keys. They cannot set a Docker image or command.

For example, with the sample profiles, put a TypeScript function named `double` in `double.ts`. The target repo should contain one Node test importing `./src/double.js` and checking expected behavior. The example marker `# pass 1` assumes exactly one passing test. Adjust it for your runner.

```json
{
  "source_repo_url": "https://github.com/org/source-library.git",
  "source_stack": "ts-library",
  "scope_description": "path:double.ts",
  "target_stack": "node-library",
  "target_repo_url": "https://github.com/org/node-test-project.git"
}
```

Profiles support scoped text modules. They cannot guarantee a correct rewrite of an arbitrary application, migrate live data or infer build and deployment infrastructure. Validate each new pair with representative acceptance tests.

### The pipeline

```mermaid
flowchart TD
    REQ([POST /migrations]) --> CMP["comprehension<br/>source code to IR"]
    CMP -->|budget gone| ABT["budget_abort"]
    CMP --> SYN["synthesis<br/>IR to tasks, deterministic"]
    SYN --> GATE{"route_to_editors<br/>budget gate"}
    GATE -->|ready tasks| EDT["editor x N<br/>parallel Send fanout"]
    EDT --> REC["budget_reconcile"]
    REC --> GATE
    GATE -->|nothing left ready| SBX["sandbox_test<br/>full suite in Docker"]
    GATE -->|budget exhausted| ABT
    SBX -->|passed| AGG["aggregate<br/>builds the PR draft"]
    SBX -->|failed or errored| ERR["error_analysis<br/>blame, retry or escalate"]
    ERR -->|retryable| GATE
    ERR -->|nothing retryable or round cap| HUM(["END: needs human"])
    ABT --> ABTEND(["END: aborted, nothing published"])
    AGG --> NEED{"approval<br/>required?"}
    NEED -->|no| PUB["pr_publish"]
    NEED -->|yes| REQAP["request_approval"]
    REQAP --> GATEAP["approval_gate<br/>PAUSES the graph"]
    GATEAP -->|approved| PUB
    GATEAP -->|rejected| REJ(["END: rejected"])
    PUB --> PR(["Pull request opened"])
```

One router, `route_to_editors`, serves three edges (after synthesis, after each wave, after error analysis). That is why dependency waves and the retry loop are *the same mechanism*, not two.

### Life of an approval

```mermaid
sequenceDiagram
    autonumber
    actor Rev as Reviewer
    participant API as FastAPI
    participant W as Celery worker
    participant G as LangGraph + Postgres
    participant GH as GitHub

    Rev->>API: POST /migrations
    API->>W: enqueue run
    W->>G: run the graph
    G-->>G: migrated, tested, PR draft built
    G-->>W: interrupt at approval_gate (state checkpointed)
    Note over W,G: worker is free, run waits in Postgres
    Rev->>API: GET /migrations/id (pending_approval)
    Rev->>API: POST /migrations/id/approve
    API->>G: resume with approved=true
    G->>GH: branch, commit, pull request
    GH-->>Rev: pull request URL
```

<details>
<summary><b>📋 Run lifecycle: every phase a run can be in</b></summary>

<br/>

| Phase | Meaning |
|---|---|
| `comprehension` → `synthesis_planning` → `editing` → `testing` | The happy path through the pipeline |
| `error_analysis` | Sandbox failed; deciding what to retry |
| `aggregating` | Building the PR draft from the effective files |
| `awaiting_approval` | **Paused** — nothing published, waiting for a reviewer |
| `pr_generation` → `done` | Approved and published (or a dry run with no target repo) |
| `rejected` | A reviewer declined; terminal, nothing published |
| `aborted_budget` | A budget ceiling was hit; unfinished tasks marked `skipped` |
| `needs_human` / `failed` | Retries exhausted, or an unrecoverable error |

</details>

<p align="right"><a href="#readme-top">⬆ back to top</a></p>

---

## 🔒 Safety model

Generated code is untrusted input, and this system can open pull requests. Each risk has a specific control:

| Risk | Control |
|---|---|
| 💥 Running LLM-generated code | Docker sandbox: test container has **no network**, runs non-root, drops all capabilities, read-only rootfs, CPU/memory limits |
| 📂 Path traversal in generated files | Every diff path is untrusted: absolute paths, `..`, backslashes and odd characters are refused, and a batch with one bad path writes **nothing** |
| Unexpected model output | Each editor must return every assigned path once and stay within that set. Incomplete task graphs stop before testing. |
| 🚫 Poisoned PRs | `.github/`, `.git/`, `.gitattributes` and `.gitmodules` are never publishable (a generated workflow could run with repository secrets) |
| 🐚 Shell injection | Install and test commands are argv lists, never shell strings |
| 💸 Runaway spend | Cost, call-count and wall-clock ceilings; parallel waves are sized by the largest call seen so far, so a wave can't overshoot by much |
| ✋ Unapproved PRs | The approval gate fails closed, **and** `pr_publish` independently refuses to publish if approval was required but not recorded |
| 🔑 Unauthenticated approvals | Every `/migrations` route needs an `X-API-Key`; the API refuses to boot without one unless explicitly opted out |
| 🔁 Double-click approvals | Per-run lock plus a re-check inside it: a concurrent double approve publishes once |

> [!WARNING]
> The worker needs the host's Docker socket to start sandbox containers, which is equivalent to root on that host. Don't run it on a shared machine. See [known gaps](#-status-and-known-gaps).

<p align="right"><a href="#readme-top">⬆ back to top</a></p>

---

## 🚀 Quick start

> [!IMPORTANT]
> CI builds the Docker image and validates the Compose configuration. A full deployment still needs a smoke test. See [status](#-status-and-known-gaps).

### 🐳 With Docker Compose

```bash
git clone https://github.com/AdityaDabgotra/StackMigrate.git
cd StackMigrate

cp .env.example .env     # then fill in the secrets (table below)
sudo mkdir -p /var/lib/stackmigrate/work   # or point STACKMIGRATE_WORK_DIR somewhere else

docker compose up --build
```

Compose refuses to start unless `ANTHROPIC_API_KEY`, `POSTGRES_PASSWORD` and `STACKMIGRATE_API_KEY` are set. Postgres and Redis publish no ports, and the API listens on `127.0.0.1:8000` only.

Generate an API key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 🎬 Run a migration

```bash
export KEY=<your STACKMIGRATE_API_KEY>

# 1. submit
curl -X POST http://127.0.0.1:8000/migrations \
  -H "X-API-Key: $KEY" -H "content-type: application/json" \
  -d '{
        "source_repo_url": "https://github.com/org/spring-app.git",
        "source_stack": "springboot",
        "target_stack": "fastapi",
        "scope_description": "migrate the OrderController module only",
        "github_target_repo": "org/orders-api"
      }'
# -> 202 {"run_id": "..."}

# 2. watch it
curl -H "X-API-Key: $KEY" http://127.0.0.1:8000/migrations/<run_id>

# 3. inspect files after testing
curl -H "X-API-Key: $KEY" http://127.0.0.1:8000/migrations/<run_id>/files

# 4. when phase is "awaiting_approval", review `pending_approval`, then:
curl -X POST -H "X-API-Key: $KEY" http://127.0.0.1:8000/migrations/<run_id>/approve
#   or reject with a note:
curl -X POST -H "X-API-Key: $KEY" -H "content-type: application/json" \
  -d '{"feedback": "wrong module"}' http://127.0.0.1:8000/migrations/<run_id>/reject
```

### 🧑‍💻 Local development

<details>
<summary><b>Linux / macOS</b></summary>

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
PYTHONPATH=. pytest tests/ -v
```

</details>

<details>
<summary><b>Windows (PowerShell)</b></summary>

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
$env:PYTHONPATH = "."
pytest tests/ -v
```

</details>

Default local tests run without API keys, Docker or Postgres. Set `STACKMIGRATE_DOCKER_TESTS=1` to run the real route tests with Docker. GitHub Actions runs these on Python 3.12. Lint with `ruff check app tests`.

<p align="right"><a href="#readme-top">⬆ back to top</a></p>

---

## 🔌 API

| Method | Path | Auth | What it does |
|---|---|:---:|---|
| `GET` | `/healthz` | – | Liveness probe |
| `GET` | `/stacks` | 🔑 | List available sources and targets |
| `POST` | `/migrations` | 🔑 | Submit a run → `202` with a `run_id` |
| `GET` | `/migrations/{run_id}/files` | 🔑 | Download tested file contents keyed by path for review or a dry run. Returns 409 before aggregation. |
| `GET` | `/migrations/{run_id}` | 🔑 | Phase, tasks, budget, PR draft, `pending_approval`; `404` if the run never started |
| `POST` | `/migrations/{run_id}/approve` | 🔑 | Resume a paused run and publish. `409` if it isn't awaiting approval |
| `POST` | `/migrations/{run_id}/reject` | 🔑 | Resume a paused run as rejected (optional `{"feedback": "..."}`) |

Authentication is the `X-API-Key` header. Per-run limits can be set in the request body (`max_usd`, `max_llm_calls`, `max_wall_clock_seconds`); otherwise they come from the environment.

<details>
<summary><b>📄 What a paused run looks like (abridged)</b></summary>

```json
{
  "run_id": "…",
  "phase": "awaiting_approval",
  "approval_status": null,
  "budget_spent_usd": 0.09,
  "budget_max_usd": 5.0,
  "budget_llm_calls_made": 4,
  "pending_approval": {
    "title": "Migrate orders",
    "body": "…",
    "branch_name": "stackmigrate/…",
    "files": [
      "app/repositories/order_repository.py",
      "app/services/order_service.py",
      "app/routers/order.py"
    ]
  },
  "pr_url": null
}
```

Review the file snapshot before approving. For a fresh project this includes the complete scaffold, which may replace same-named files in a destination. Supply `target_repo_url` for existing projects to publish generated modules only. A dry run omits `github_target_repo` and keeps the same output available for download.

After a decision, `pending_approval` is `null` and `approval_status` / `human_feedback` are filled in.

</details>

<p align="right"><a href="#readme-top">⬆ back to top</a></p>

---

## 🔧 Configuration

Copy `.env.example` to `.env`.

| Variable | Required | Default | Purpose |
|---|:---:|---|---|
| `ANTHROPIC_API_KEY` | ✅ | – | LLM access |
| `STACKMIGRATE_API_KEY` | ✅ | – | Shared secret for the `X-API-Key` header |
| `POSTGRES_PASSWORD` | ✅ (compose) | – | Creates the database and builds the container DB URL |
| `GITHUB_TOKEN` | to publish PRs | – | Used by the GitHub publisher |
| `MIGRATION_DB_URL` | local dev | `postgresql://…@localhost:5432/stackmigrate` | LangGraph checkpoint store |
| `REDIS_URL` | local dev | `redis://localhost:6379/0` | Celery broker and backend |
| `STACKMIGRATE_PROFILES_JSON` | – | `{}` | Trusted source and target profiles shared by API and worker |
| `STACKMIGRATE_WORK_DIR` | – | Private temporary directory | Where run checkouts live. With compose it must be the **same absolute path on the host and in the worker** |
| `DEFAULT_MAX_USD_PER_RUN` | – | `5.00` | Cost ceiling |
| `DEFAULT_MAX_LLM_CALLS_PER_RUN` | – | `500` | Call-count ceiling |
| `DEFAULT_MAX_WALL_CLOCK_SECONDS` | – | `3600` | Wall-clock ceiling |
| `COMPREHENSION_MODEL` / `EDITOR_MODEL` / `ERROR_ANALYSIS_MODEL` | – | `claude-sonnet-4-6` | Model per stage |
| `ANTHROPIC_INPUT_COST_PER_MTOK` / `ANTHROPIC_OUTPUT_COST_PER_MTOK` | – | `3.00` / `15.00` | Prices behind the budget guard — **keep them current**, or the ceiling is wrong |
| `LANGSMITH_TRACING` / `LANGSMITH_API_KEY` / `LANGSMITH_PROJECT` | – | `false` / – / `stackmigrate` | Optional tracing |
| `STACKMIGRATE_ALLOW_NO_AUTH` | – | – | `1` disables auth. **Local development only** |

<p align="right"><a href="#readme-top">⬆ back to top</a></p>

---

## 📁 Project structure

<details>
<summary><b>Click to expand the tree</b></summary>

```text
stackmigrate/
├── app/
│   ├── adapters/                 # plug points that keep the pipeline stack-agnostic
│   │   ├── base.py               #   SourceAdapter: discover and prompt-ify files for ONE stack
│   │   ├── springboot/           #   Spring Boot source adapter
│   │   ├── fastapi_target/       #   FastAPI target: test adapter + synthesis adapter
│   │   ├── target_test_base.py   #   how to install deps and run tests for a target stack
│   │   ├── target_synthesis_base.py  # where migrated code lives, per kind of unit
│   │   └── registry.py, target_registry.py
│   ├── api/                      # FastAPI app, API-key auth, schemas, task submitter
│   ├── core/                     # LLM clients, observability (logs + trace config)
│   ├── db/                       # Postgres checkpointer + state serializer allow-list
│   ├── graph/
│   │   ├── build.py              #   assembles the StateGraph
│   │   ├── routing.py            #   every conditional edge + budget and approval policy
│   │   ├── diffs.py              #   "effective" files: latest attempt per succeeded task
│   │   ├── nodes/                #   comprehension, synthesis, editor, budget_reconcile,
│   │   │                         #   sandbox_test, error_analysis, aggregate, approval,
│   │   │                         #   pr_publish, budget_abort
│   │   └── state/                #   Pydantic models + the GraphState TypedDict
│   ├── sandbox/                  # Docker runner, safe diff application
│   ├── services/                 # repo prep: git clone, or scaffold a target skeleton
│   ├── vcs/                      # GitHub publisher + publishable-path rules
│   ├── worker/                   # Celery app and the run task
│   └── main.py                   # production entrypoint (lifespan owns the DB pool)
├── tests/                        # tests
├── Dockerfile, docker-compose.yml, .github/workflows/ci.yml
└── requirements.txt, requirements-dev.txt, ruff.toml, .env.example
```

</details>

---

## 🧪 Testing

The suite uses fakes for the model, GitHub publisher and Postgres. Repo preparation exercises a real shallow clone. The Docker integration suite installs dependencies and serves a fixture route for each target.

| What | Where |
|---|---|
| Security checks | CI runs Bandit across all severity levels and pip-audit for the resolved production requirements. |
| All 33 built-in adapter combinations | `test_migration_matrix.py` |
| Custom TypeScript → Node example with fixture model and offline Node tests | `test_profiles.py` |
| Target layouts, manifest filtering and container HTTP checks | `test_web_targets.py` |
| Every node in isolation | `test_*_node.py` |
| The **real compiled graph** end-to-end (real `Send()`, reducers, conditional edges) | `test_graph_integration.py` |
| Retry loop recovers; round cap terminates a run that never stops failing | `test_graph_integration.py` |
| Budget ceilings, wave capping, abort paths | `test_budget_guard.py` |
| Real `interrupt()` pause and resume, fail-closed gate, concurrent double-approve | `test_approval_flow.py` |
| Auth on every route; refuses to boot without a key | `test_api_auth.py` |
| Strict checkpoint round-trip; Celery registers the task | `test_deployment_wiring.py` |
| Path traversal, publishable paths, container security config | `test_sandbox_workspace.py`, `test_vcs_paths.py`, `test_docker_runner_kwargs.py` |

> [!TIP]
> Node-level tests can't catch wiring bugs. LangGraph silently drops any state key a node returns that isn't declared in `GraphState`, which is exactly how an undeclared `pr_draft` once vanished with no error. **Every key a node returns must be declared in the state.** Only the full-graph tests catch this class of bug.

Beyond the suite, the following were checked by hand against a real Postgres and Redis (without Docker): a run paused in one process and approved from another, with strict checkpoint deserialization; a real API and Celery worker as separate processes receiving a submitted job.

<p align="right"><a href="#readme-top">⬆ back to top</a></p>

---

## 🧭 Roadmap

| | Step | What it delivered |
|:-:|---|---|
| ✅ | **1 · Scaffolding** | Project layout, Pydantic state schema, reducers for parallel fanout, Postgres checkpointer |
| ✅ | **2 · Comprehension** | Adapter interface, Spring Boot adapter, scoped discovery, IR extraction with cost tracking |
| ✅ | **3 · Sandbox** | Docker runner, FastAPI test adapter, path-safe workspace application |
| ✅ | **4 · Synthesis + editors** | Deterministic task planning, parallel `Send()` fanout, budget deltas |
| ✅ | **5 · Retry loop** | LLM error analysis, multi-wave scheduling, two independent loop bounds |
| ✅ | **6 · PR generation** | Deterministic PR draft, path re-validation, GitHub publisher |
| ✅ | **7 · API layer** | FastAPI + Celery, repo prep, status read from checkpoints |
| ✅ | **8 · Budget guard + observability** | Three ceilings, central gate, abort node, JSON logs, LangSmith metadata |
| ✅ | **9 · Human approval** | Real `interrupt()` pause/resume, `approve` / `reject`, fail-closed gate |
| ✅ | **10 · Deployment** | Dockerfile, compose, CI, API-key auth, Celery and checkpoint-serializer fixes |

<p align="right"><a href="#readme-top">⬆ back to top</a></p>

---

## Beyond the original roadmap

| Capability | Status |
|---|---|
| Stack selection | Authenticated registry and validation before enqueueing |
| Module migration | 11 built-in source frameworks and 3 targets, plus operator-defined profiles |
| Verification | Network-isolated Docker tests, per-file model accounting, assigned-file checks |
| Review | Downloadable snapshots for dry runs and approvals, including fresh scaffold files |
| Still needed | Live equivalence benchmarks, full deployment tests and broader support for large multi-module applications |

## 🚧 Status and known gaps

> [!CAUTION]
> **This is a working prototype, not a hardened production service.** Everything below is stated plainly so nobody is surprised.

<table>
<tr>
<td width="50%" valign="top">

**✅ Verified**
- CI runs the test suite on Python 3.12 and 3.13 and builds the Docker image
- Real Postgres checkpoints, including a pause in one process and approval from another
- Real API + Celery worker as separate processes
- Auth, budget aborts, and the fail-closed approval gate under test

</td>
<td width="50%" valign="top">

**⚠️ Not yet verified**
- `docker compose up`
- The Docker-socket sandbox path *inside* the worker container
- A full run with live LLM calls and a real GitHub PR

</td>
</tr>
</table>

<details>
<summary><b>📋 Known gaps — click to expand</b></summary>

<br/>

1. **A run that fails before the graph starts is invisible.** If repo prep fails (bad URL, no access) no checkpoint is written, so `GET /migrations/{id}` returns `404` forever instead of "failed".
2. **Wall clock keeps running while a run waits for approval.** Dormant today, since a rejection terminates the run.
3. **API security is minimal.** One shared key: no per-user identity, rotation or rate limiting; no TLS (put a reverse proxy in front); no record of *who* approved a PR.
4. **The approval lock is in-process.** With several API replicas, two could both resume a run; serialize on the run in the database.
5. **Reject is terminal.** No "request changes" loop that feeds `human_feedback` back to the editors; runs left waiting never expire.
6. **The worker holds the Docker socket** (root-equivalent on the host). Options: rootless Docker, a remote sandbox host, or a dedicated sandbox service.
7. **Dependencies are unpinned** (`>=` ranges). Generate a lock file (for example with `pip-compile`) before relying on reproducible builds.

</details>

<details>
<summary><b>🧱 Design decisions worth knowing</b></summary>

<br/>

**Why an intermediate representation?** Without it, N source stacks and M targets means N×M pipelines. With it, it is N readers and M writers, and synthesis can never accidentally copy source-framework idioms because it never sees the source.

**Why budget deltas instead of mutating the budget?** Under `Send()` fanout, state may be copied per branch, so an in-place update on one branch can be silently lost when another branch's result merges. Each editor branch appends its cost to an append-only list, and a single-writer `budget_reconcile` node folds in only the not-yet-consumed entries.

**Why does the retry loop reuse the dispatch router?** A task marked `RETRYING` is eligible for exactly the same dispatch path as a fresh, dependency-unblocked task. One mechanism, one set of bugs, and a full retry correctly re-establishes dependency order from scratch.

**Why is approval two nodes?** `interrupt()` doesn't commit the interrupting node's own state update, and on resume the node re-runs from its first line. So `request_approval` only records the phase, and `approval_gate` does nothing before `interrupt()` that must not happen twice.

**Why no separate "runs" database?** LangGraph's checkpoint store already *is* the durable, queryable record of every run. A second store would just be a second source of truth that could drift from the first.

**Why a `TypedDict` for `GraphState`?** LangGraph's merge machinery is built around `Annotated[T, reducer]` fields on a `TypedDict`. Each field still holds a Pydantic model, so validation happens where it matters.

**Why allow-list state types for checkpoints?** LangGraph is moving to block deserializing unregistered types. `state_serde()` registers every model and enum in `app.graph.state` (derived from `__all__`, so new ones are covered automatically), so a routine upgrade can't strand in-flight or paused runs.

</details>

<p align="right"><a href="#readme-top">⬆ back to top</a></p>

---

<div align="center">

**Built by [@AdityaDabgotra](https://github.com/AdityaDabgotra)**

If this project is useful or interesting to you, a ⭐ is appreciated.

</div>
