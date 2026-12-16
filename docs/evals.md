# Evals

## What is measured

| Set | Cases | Graded by | Needs |
| --- | --- | --- | --- |
| Coding tasks (`evals/tasks.py`) | 10 | Hidden pytest inside the sandbox | Model, Docker |
| Guardrail cases (`evals/guardrail_cases.py`) | 18 | Exact expectation | Nothing |

The tasks cover writing a module, fixing a bug in existing code, reading a data file, a command line tool and a small Flask API.

## Adding a task

Add a `Task` with a `prompt`, a hidden `test`, a `reference` solution and any `setup` files. `uv run pytest -m docker` then proves the test fails on an empty workspace and passes on the reference.

## Reading results

Small suites are noisy: one task is ten percentage points, and models vary between runs. Compare two configurations over several runs, and look at tokens and revisions as well as pass rate. The tasks are short and self-contained, so a high score does not show that large changes to a real codebase will work.

The hidden test runs in the same workspace the agents used, so a model that wrote hostile `conftest.py` files could influence its own grade. The reference check does not protect against that.
