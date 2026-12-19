# code/ — the runnable examples

Every listing in the book is a slice of a file in this directory, extracted by the build and checked
against the file it names. Nothing here is typed into the book by hand.

| Module | Part | Run |
|---|---|---|
| `harness.py` | I | `python3 code/harness.py selftest` — sealed split, pass@1, bootstrap CI, matched comparison, de-anchored judge audit |
| `bootstrap.py` | II | `python3 code/bootstrap.py selftest` — filter-and-finetune on a toy verifier |
| `grpo.py` | II | `python3 code/grpo.py selftest` — group advantages, clipped loss, a toy training run |
| `selfplay.py` | II | `python3 code/selfplay.py selftest` — challenger/solver with calibration and novelty |
| `evolve.py` | III | `python3 code/evolve.py selftest` — archive, mutation, evaluator |
| `revise.py` | III | `python3 code/revise.py selftest` — pairwise harness revision, keep-best |
| `telemetry.py` | IV | `python3 code/telemetry.py selftest` — diversity, duplication, budget accounting |

Each module is standard-library only and runs offline. Where a loop needs a GPU or an API key, the
callable is injected by the reader and the module's `selftest` exercises the bookkeeping without spending
anything. Tests: `python3 -m unittest discover -s code/tests -p "test_*.py"`.
