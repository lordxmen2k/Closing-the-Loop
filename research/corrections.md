# Corrections and open questions — Closing the Loop

## Verified during the ledger pass (19 December 2026)

| Item | Status |
|---|---|
| 29 arXiv identifiers in the report's references | resolved through the arXiv API; titles match |
| GitHub repositories in the report's addendum | resolved through the GitHub API; licence and last-push recorded in report |
| verl repository address | moved to `verl-project/verl`; the earlier `volcengine/verl` path redirects (noted in report [51]) |
| Self-Rewarding Language Models [19] | no authors' repository located; `lucidrains/self-rewarding-lm-pytorch` is third-party |
| DOI 10.5281/zenodo.25417268 | reserved, does not resolve (404) until the owner publishes the Zenodo records |

## Carried from the research pass, not re-checked in the ledger pass

Records retrieved as web pages, software packages or proceedings pages (the pypi verifiers record, the Unsloth RL
guide, the Anthropic Institute working paper, the ICLR proceedings pages, the rsi-exam blog) were verified during the
research pass and are marked as carried in `research/source_ledger.md`. A change in any of those pages after
19 December 2026 is not a change in this book.

## Open questions for the writing pass

- Any number printed in the book must be traceable to a ledger row; the meta-analysis figures (+0.35 log-odds
  multi-round, 95% CI 0.24 to 0.45; +0.18 single round; +0.63 online RL; 55 studies, 720 series) come from row 2.
- The hardware table quotes vendor figures (row 34, row 33, row 14); keep the attribution and do not average them.
- Judge-hacking figures (pass 0.72 to 0.94 against accuracy 0.20; de-anchored FP 0.719 to 0.012) come from row 9.
