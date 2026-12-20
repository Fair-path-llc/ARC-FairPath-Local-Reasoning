# Development & Verification

Operational guide for working on `ARC-FairPath-Local-Reasoning`.

## Requirements

- Python **3.11+** (`pyproject.toml` previously declared `>=3.14`, which no CI
  runner provides; the code is now compatible with 3.11 through 3.14).
- A C toolchain if you want real inference (`llama-cpp-python` compiles a
  native extension). The test-suite does **not** need it.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate

# Runtime + dev tooling
pip install -e ".[dev]"
```

`llama-cpp-python` is a compiled extension. If you only want the Python
layers (CLI, config, sandbox policy, roles), install everything except it:

```bash
pip install typer rich questionary python-dotenv psutil huggingface-hub \
            requests beautifulsoup4 RestrictedPython pytest ruff
```

## Tests

```bash
python -m pytest tests -q
```

`tests/conftest.py` injects a stub `llama_cpp` module into `sys.modules`
before any `src` import, so no model or compiler is required.

```bash
python -m pytest tests -q --cov=src --cov-report=term-missing
```

### Linting

```bash
ruff check src cli.py tests
ruff format --check src cli.py tests   # advisory
```

## CLI

```bash
python cli.py --help            # shim, kept for backwards compatibility
python -m src.cli.main --help   # module entry point
arc --help                      # console script, after `pip install -e .`
```

Available commands: `arc doctor`, `arc models {list,search,download,remove}`.

## CI

`.github/workflows/ci.yml` runs on push and pull request:

| Job | Purpose |
| --- | --- |
| `lint` | `ruff check` |
| `import-graph` | Every `src.*` module must import with only Python-only deps installed |
| `test` | Full suite on Python 3.11, 3.12, 3.13 |

The `import-graph` job is the important one: the repository previously could
not be imported at all, and a plain `pytest` run would not have caught every
broken module.

## What is and is not verified

**Verified by execution in this repository**

- All 42 `src.*` modules import cleanly.
- 117 tests pass; `ruff` is clean.
- CLI help, `models list`, `models remove`, `doctor`, `doctor --fix` (idempotent).
- CI green on GitHub runners: ruff, import graph, and tests on 3.11/3.12/3.13.
- Sandbox `run_bash` input validation and elapsed-time recording.
- Config parsing, `.env` loading precedence, workspace path-escape rejection.

**Not verified**

- **Model inference.** `llama-cpp-python` is unavailable in the audit
  environment. `Agent.run()` has never been executed end to end against a real
  GGUF model.
- **Sandbox escape resistance.** `src/agent/sandbox/runner.py` uses a
  subprocess + RestrictedPython profile; it has no adversarial test coverage.
- **Security alert posture.** GitHub's Dependabot / code-scanning /
  secret-scanning endpoints returned `403` during the audit.

## Rollback

`main` is at `e362642` and was not modified. All changes live on the working
branch.

```bash
# discard the whole branch of work
git checkout main

# revert one concern
git revert <commit>

# restore a quarantined file
git mv legacy/main_agent_legacy.py src/agent/main_agent.py
```

Files moved out of the import path (all preserved, nothing deleted):

| From | To | Why |
| --- | --- | --- |
| `src/agent/main_agent.py` | `legacy/main_agent_legacy.py` | Superseded by `agent_n.py`; imported a nonexistent `src.tools.sandbox.policy` and renamed symbols |
| `src/agent/test.py` | `examples/llama_stream_tools_demo.py` | Named `test.py` inside the package; loaded a hard-coded model path at import, so pytest would execute it |
| `main.py` | `legacy/scratch_main.py` | Called an undefined `extract_user_query` |
| `planner.py` | `legacy/scratch_planner.py` | Superseded by `src/agent/roles/planner.py`; broken imports and a leftover debug `print` |
| `code_review_report.html`, `ideas.txt` | `legacy/` | Committed artefacts, not source |

## Conventions

- Module paths are `src.agent.<module>`. The flat `src.<module>` layout is
  gone; `tests/test_imports.py` fails the build if it returns.
- `except` tuples must be parenthesised (`except (A, B):`).
- `ToolResult` must be constructed with keyword arguments — `time` sits second
  and a positional message would silently land in it.
- Entry points call `setup_logging()`; importing a module must never touch the
  filesystem.
