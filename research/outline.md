# Outline — Closing the Loop: A Primer of Iterative Self-Improvement

**DOI:** 10.5281/zenodo.25417268 (reserved; does not resolve until published). **Facts date:** 19 December 2026.
**Shape:** four parts, 22 chapters; target 41,000–47,000 words of chapter prose (gate floor 40,000).
**Trim:** 6 × 9 in. **Code:** one repository beside the book (`code/`), seven stdlib-only modules, each with a
`selftest`; every listing is a slice of `code/` at the named commit.

**The book's main point.** Iterative self-improvement is a control loop over data, programs or harnesses, and
a loop is only as strong as the thing that scores it. The four families that work — filter-and-finetune,
group-relative RL, self-play from zero data, and search over scored programs and harnesses — are taught in an
order that puts measurement first, so the reader's first loop is one whose result they can trust.

**Sources.** `research/sources.tsv`, 57 rows. Numbers in the prose cite those rows by number.

---

## Part I — Measure Before You Loop (chapters 1–6)

1. **The Loop in Four Stages.** Data acquisition, selection, optimisation, inference refinement. The three
   choices that define a loop: what is generated, what scores it, what the round updates. The claim test a
   loop announcement must pass. Figure: `fig_loop_stages`.
2. **What a Gain Is Worth.** The meta-analytic record: 55 studies, 720 outcome series, log-odds +0.35
   multi-round (95% CI 0.24–0.45), +0.18 one round, +0.63 online RL, intervals that include losses, no
   acceleration. Why a single-arm before/after is not evidence; matched budget. Figure: `fig_meta_gains`.
3. **The Harness.** Sealed evaluation: dev and hidden splits, pass@1, a bootstrap interval, the matched-budget
   record, the run log. Walk through `code/harness.py`. Listings: `harness-sealed-split`, `harness-pass1`,
   `harness-bootstrap`. Figure: `fig_harness_split`.
4. **The Judge Is a Suspect.** Reference-free judges; anchoring (judge pass 0.72→0.94 while accuracy stays
   0.20; de-anchored false-positive 0.719→0.012); commit-first-then-compare; hidden anchors; HackProbe's
   harness-agnostic detection. Listings: `harness-judge-deanchored`, `harness-anchor-audit`.
   Figure: `fig_judge_decoupling`.
5. **The Failure Modes.** Collapse, reward hacking, verifier capture, judge exploitation, the
   repair-generalisation gap (agents repair failures but struggle to generalise from them). The signal that
   shows each one. Figure: `fig_failure_map`.
6. **A Run You Can Trust.** The runbook: what must be logged, the go/stop checklist, what a result must
   report. Listing: `harness-runlog`. Closes Part I with the decision to loop or not.

## Part II — Loops That Change the Weights (chapters 7–12)

7. **Filter, Then Fine-Tune.** STaR and ReST-EM: sample, verify, deduplicate, fine-tune, evaluate. The cost
   shape is samples × prompts + fine-tune; parameter-efficient tuning keeps rounds short. Code
   `code/bootstrap.py`. Listings: `bootstrap-round`, `bootstrap-dedup`. Figure: `fig_finetune_round`.
8. **Group-Relative Policy Optimization.** PPO to GRPO: the group baseline, the clipped ratio, the KL term.
   The objective and the code; TRL's GRPO defaults (8 generations, beta 0.0, 512 completion tokens, group
   reward scaling). `code/grpo.py`. Listings: `grpo-group-advantages`, `grpo-loss`. Figure: `fig_grpo_group`.
9. **Rewards You Can Check.** RLVR: the verifier contract (deterministic, cheap, hard to game), hidden costs
   and measurement gaps, saturation. One toy training run in `code/grpo.py` (toy policy, analytical gradient).
   Listing: `grpo-toy-train`.
10. **Self-Play from Zero Data.** Questioner, responder, verifier; OpenSIR, R-Zero, SPELL, Absolute Zero;
    difficulty calibration and novelty filtering; the warning that prior self-play gave marginal or negative
    gains on post-trained models without them. `code/selfplay.py`. Listings: `selfplay-roles`,
    `selfplay-calibrate`, `selfplay-novelty`. Figure: `fig_selfplay_roles`.
11. **Preferences Without a Reward Model.** SPIN, SPPO, self-rewarding language models: the preference
    objective, when it helps, when the judge is the loop. No new code; uses `harness.py` for the audit.
12. **Edits to the Weights Themselves.** SEAL: self-edits generated as data, applied by a fine-tune; the
    hardware envelope (two A100/H100 per the repository); where it is research code and not a product.
    Closes Part II.

## Part III — Loops Over Programs and Harnesses (chapters 13–17)

13. **Evolution of Programs.** AlphaEvolve, OpenEvolve, ShinkaEvolve: archive, parent sampling, mutation,
    novelty rejection, evaluator feedback; the 4×4 matrix-multiplication result and circle-packing in 150
    samples. `code/evolve.py`. Listings: `evolve-mutate`, `evolve-archive`. Figure: `fig_evolve_archive`.
14. **The Evaluator Is the Product.** Writing the scorer: tests, sandbox, timeout, scoring the scorer.
    `code/evolve.py` evaluator. Listing: `evolve-evaluator`.
15. **Revising the Harness.** Prompt-level harness revision with no weight updates (pairwise feedback over
    the solution's own history; up to 60% lower inference cost reported). `code/revise.py`. Listings:
    `revise-pairwise`, `revise-keep-best`. Figure: `fig_harness_revision`.
16. **Agents That Edit Themselves.** Darwin Gödel Machine, SICA, ADAS: archived self-modification, a
    benchmark check on every accepted change, sandboxing, what must never be automatic.
17. **Diversity, Archives, and Parents.** MAP-Elites, islands, sampling, why diversity is collapse insurance.
    Closes Part III.

## Part IV — Operations, Compute, and Limits (chapters 18–22)

18. **The Hardware Envelope.** One GPU to multi-node: 5 GB for ≤1.5B, 15 GB up to 17B, Llama 3.1 8B at
    54.33 GB against a 510.8 GB baseline; FSDP/Megatron with vLLM or SGLang rollouts; two A100/H100 for SEAL.
    Figure: `fig_hardware_envelope`.
19. **Budgets, Telemetry, and the Cost of Knowing.** Compute accounting, diversity and collapse telemetry,
    the evaluation budget (RSI-Exam: long rollouts, 1,520 rollouts across 19 systems). `code/telemetry.py`.
    Listings: `telemetry-diversity`, `telemetry-budget`.
20. **Synthetic Data, Provenance, Licences.** Where synthetic data comes from, provenance and attribution,
    the verifier's role against collapse, licences of the repositories the book names.
21. **When the Loop Lies.** Judge exploitation, matched-budget confounds, contamination, the reporting
    contract, and the decision not to loop at all. Figure: `fig_rsi_ceiling` if the leader numbers support it.
22. **From Loop to Release.** The one-page checklist; what to publish; the research frontier (RSI-Exam,
    RSI-Index, the Anthropic Institute's working paper on the pace of progress); a short closing.

---

## Figures (12)

| Figure | Kind | Chapter | Subject |
|---|---|---|---|
| fig_loop_stages | diagram | 1 | the four stages, evaluation across all four |
| fig_meta_gains | computed | 2 | log-odds increments with the published CI |
| fig_harness_split | diagram | 3 | dev versus hidden split, score once |
| fig_judge_decoupling | computed | 4 | judge pass up while accuracy stays flat |
| fig_failure_map | diagram | 5 | five failure modes and their signals |
| fig_finetune_round | diagram | 7 | sample → verify → dedupe → fine-tune → evaluate |
| fig_grpo_group | diagram | 8 | a group of samples, the baseline, the advantage |
| fig_selfplay_roles | diagram | 10 | questioner, responder, verifier |
| fig_evolve_archive | diagram | 13 | archive grid, parent sampling, novelty gate |
| fig_harness_revision | diagram | 15 | pairwise revision of a harness file, keep-best |
| fig_hardware_envelope | computed | 18 | VRAM figures from the vendor table |
| fig_rsi_ceiling | computed | 21 | RSI-Exam leaders against the reference ceiling |

## Code modules

| Module | Part | Offline selftest |
|---|---|---|
| code/harness.py | I | sealed split, pass@1, bootstrap CI, de-anchored judge, anchor audit, run log |
| code/bootstrap.py | II | filter-and-finetune on a toy verifier |
| code/grpo.py | II | group advantages, clipped loss, toy policy training |
| code/selfplay.py | II | challenger/solver with calibration and novelty |
| code/evolve.py | III | archive, mutation, evaluator sandbox |
| code/revise.py | III | pairwise harness revision, keep-best |
| code/telemetry.py | IV | diversity, duplication, budget accounting |
