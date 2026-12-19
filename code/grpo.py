"""grpo.py -- group-relative policy optimisation, and rewards you can check.

Part II of *Closing the Loop: A Primer of Iterative Self-Improvement*.

GRPO drops the learned critic: the samples drawn for one prompt form a
group, the group's mean reward is the baseline, and each sample is scored
against its siblings.  This module writes that objective in transparent
form: the advantage, the clipped surrogate, the k3 KL term with its
default off switch, and a toy trainer that takes the exact gradient of
the clipped objective with respect to the logits.

  - group_advantages: centre a reward group on its own mean and std;
  - clipped_surrogate and kl_k3: the two terms of the GRPO loss;
  - grpo_loss: the mean objective, returning loss, surrogate and KL;
  - toy_train: a four-action softmax policy trained by group-relative
    advantages with plain SGD; the gradient is taken at ratio 1 and the
    logged loss, KL and ratio drift are measured after the update.

Standard library only.  The reward is a plain checkable table (1.0 for the
gold action and 0.0 otherwise), so the selftest runs offline with no model
and no critic.

Run:
    python3 code/grpo.py selftest
    python3 code/grpo.py demo
"""

from __future__ import annotations

import argparse
import math
import random
from typing import Sequence


# ---------------------------------------------------------------------
# the objective: advantage, clipped surrogate and the k3 KL term
# ---------------------------------------------------------------------

# ---------------------------------------------------------------------
# group_advantages  --  centre each reward group on its own mean
# ---------------------------------------------------------------------
def group_advantages(rewards: Sequence[float], eps: float = 1e-6) -> list[float]:
    """The group mean is the baseline; divide by the group std plus eps.

    The std is the population std (divide by n), and a zero-variance
    group returns zeros rather than dividing a zero by eps.
    """
    if not rewards:
        raise ValueError("an empty group has no advantages")
    n = len(rewards)
    mean = sum(rewards) / n
    std = math.sqrt(sum((r - mean) ** 2 for r in rewards) / n)
    if std == 0.0:
        return [0.0] * n
    return [(r - mean) / (std + eps) for r in rewards]


def clipped_surrogate(ratio: float, advantage: float, clip: float = 0.2) -> float:
    """min(ratio * adv, clip(ratio, 1-clip, 1+clip) * adv)."""
    clamped = min(max(ratio, 1.0 - clip), 1.0 + clip)
    return min(ratio * advantage, clamped * advantage)


def kl_k3(new_logp: float, ref_logp: float) -> float:
    """The k3 estimator: exp(delta) - delta - 1 with delta = ref - new.

    TRL's documented default beta is 0.0, so the KL term in grpo_loss is
    off unless you ask for it; pass beta > 0 to switch it on.  delta is
    clamped so a large mismatch cannot overflow the exponential.
    """
    delta = max(-20.0, min(20.0, ref_logp - new_logp))
    return math.exp(delta) - delta - 1.0


# ---------------------------------------------------------------------
# grpo_loss  --  the mean clipped objective plus the optional k3 penalty
# ---------------------------------------------------------------------
def grpo_loss(old_logp: Sequence[float], new_logp: Sequence[float],
              ref_logp: Sequence[float], advantages: Sequence[float],
              clip: float = 0.2, beta: float = 0.0) -> dict:
    """Mean of the negative clipped surrogate over tokens plus beta KL."""
    if not old_logp:
        raise ValueError("no tokens")
    if not len(old_logp) == len(new_logp) == len(ref_logp) == len(advantages):
        raise ValueError("all four sequences must be the same length")
    scores = [clipped_surrogate(math.exp(n - o), a, clip)
              for o, n, a in zip(old_logp, new_logp, advantages)]
    kl = [kl_k3(n, r) for n, r in zip(new_logp, ref_logp)]
    surrogate = sum(scores) / len(scores)
    mean_kl = sum(kl) / len(kl)
    return {"loss": -surrogate + beta * mean_kl,
            "surrogate": surrogate, "kl": mean_kl}


# ---------------------------------------------------------------------
# the toy trainer
# ---------------------------------------------------------------------

def softmax(values: Sequence[float]) -> list[float]:
    """A numerically stable softmax."""
    top = max(values)
    exps = [math.exp(v - top) for v in values]
    total = sum(exps)
    return [e / total for e in exps]


def _ratio_dev(new_logp: Sequence[float], old_logp: Sequence[float]) -> float:
    """Mean |ratio - 1| over the batch after the update."""
    drift = sum(abs(math.exp(n - o) - 1.0) for n, o in zip(new_logp, old_logp))
    return drift / len(old_logp)


def _record(step: int, batch, result: dict, dev: float) -> dict:
    """The four numbers recorded for one step."""
    return {"step": step,
            "reward": sum(row[4] for row in batch) / len(batch),
            "loss": result["loss"], "kl": result["kl"],
            "ratio_dev": dev}


# ---------------------------------------------------------------------
# toy_train  --  one group per prompt, exact gradient, plain SGD
# ---------------------------------------------------------------------
def toy_train(steps: int = 200, n_prompts: int = 8, group_size: int = 8,
              lr: float = 0.5, clip: float = 0.2, beta: float = 0.0,
              seed: int = 7) -> list[dict]:
    """Train a toy four-action policy with group-relative advantages."""
    rng = random.Random(seed)
    logits = [[0.0] * 4 for _ in range(n_prompts)]
    ref = -math.log(4.0)             # the uniform reference policy
    n_tokens = n_prompts * group_size
    history: list[dict] = []
    for step in range(steps):
        batch, grad = [], [[0.0] * 4 for _ in range(n_prompts)]
        for p, z in enumerate(logits):
            probs = softmax(z)
            picks = rng.choices(range(4), weights=probs, k=group_size)
            rews = [1.0 if a == p % 4 else 0.0 for a in picks]
            for a, r, adv in zip(picks, rews, group_advantages(rews)):
                old = math.log(probs[a])
                coef = (-adv + beta * (1.0 - math.exp(ref - old))) / n_tokens
                grad[p] = [g + coef * ((j == a) - probs[j]) for j, g in enumerate(grad[p])]
                batch.append((p, a, old, adv, r))
        logits = [[v - lr * g for v, g in zip(z, grad[p])]
                  for p, z in enumerate(logits)]
        old_logp = [row[2] for row in batch]
        new_logp = [math.log(softmax(logits[row[0]])[row[1]]) for row in batch]
        result = grpo_loss(old_logp, new_logp, [ref] * n_tokens,
                           [row[3] for row in batch], clip=clip, beta=beta)
        history.append(_record(step, batch, result, _ratio_dev(new_logp, old_logp)))
    return history


# ---------------------------------------------------------------------
# selftest and demo
# ---------------------------------------------------------------------

def selftest() -> int:
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(("[ok]  " if cond else "[FAIL]") + " " + name +
              (("  " + str(detail)) if detail else ""))
        ok = ok and bool(cond)

    adv = group_advantages([1.0, 0.0, 0.0, 0.0])
    check("advantages of [1, 0, 0, 0] match the hand-computed value",
          abs(adv[0] - 1.73205) < 1e-4 and abs(adv[1] + 0.57735) < 1e-4,
          f"adv[0]={adv[0]:.5f} adv[1]={adv[1]:.5f}")
    check("the group advantages sum to about zero", abs(sum(adv)) < 1e-9,
          f"sum={sum(adv):.2e}")
    check("a zero-variance group returns zeros",
          group_advantages([0.5, 0.5, 0.5, 0.5]) == [0.0] * 4)
    check("an empty group is refused", _raises(ValueError, group_advantages, []))

    check("clipped_surrogate stops growing above the clip range",
          clipped_surrogate(1.2, 1.0) == clipped_surrogate(5.0, 1.0) == 1.2)
    check("clipped_surrogate stops shrinking for a negative advantage",
          clipped_surrogate(0.8, -1.0) == clipped_surrogate(0.1, -1.0) == -0.8)
    check("clipped_surrogate keeps ratio * advantage inside the range",
          abs(clipped_surrogate(1.1, 2.0) - 2.2) < 1e-12)

    check("kl_k3 is 0 at delta = 0", kl_k3(-1.0, -1.0) == 0.0)
    check("kl_k3 is positive away from delta = 0",
          kl_k3(-2.0, -1.0) > 0.0 and kl_k3(-0.5, -1.0) > 0.0,
          f"{kl_k3(-2.0, -1.0):.4f}, {kl_k3(-0.5, -1.0):.4f}")
    check("kl_k3 is clamped so it stays finite",
          math.isfinite(kl_k3(-1e6, 1e6)))

    losses = grpo_loss([-1.0] * 3, [-1.0] * 3, [-1.0] * 3, [2.0, -1.0, 0.5])
    check("grpo_loss at ratio 1 with beta = 0 is minus the mean advantage",
          abs(losses["loss"] + 0.5) < 1e-12 and losses["kl"] == 0.0,
          f"loss={losses['loss']:.4f}")

    base = toy_train()
    tail_reward = sum(r["reward"] for r in base[-25:]) / 25
    check("toy_train raises the mean reward above 0.9",
          tail_reward > 0.9, f"{base[0]['reward']:.3f} -> {tail_reward:.3f}")
    check("every recorded loss is finite",
          all(math.isfinite(r["loss"]) for r in base))
    check("the ratio drift is recorded and never zero everywhere",
          all(0.0 <= r["ratio_dev"] < 1.0 for r in base) and
          any(r["ratio_dev"] > 0.0 for r in base),
          f"last={base[-1]['ratio_dev']:.4f}")

    penalised = toy_train(beta=1.0)
    kl_base = sum(r["kl"] for r in base[-25:]) / 25
    kl_beta = sum(r["kl"] for r in penalised[-25:]) / 25
    check("beta > 0 keeps kl far below the beta = 0 run",
          kl_beta < 0.5 * kl_base, f"kl {kl_beta:.4f} vs {kl_base:.4f}")
    check("the same seed gives the same history",
          toy_train(steps=10) == toy_train(steps=10))

    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def _raises(exc, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc:
        return True
    return False


def demo() -> int:
    """Reward, loss and kl at steps 0, 50, 100, 150 and 200."""
    history = toy_train(steps=201)
    marks = [0, 50, 100, 150, 200]
    print(f"{'step':>5} {'reward':>9} {'loss':>10} {'kl':>9} {'ratio dev':>10}")
    for step in marks:
        rec = history[step]
        print(f"{rec['step']:5d} {rec['reward']:9.3f} {rec['loss']:10.4f} "
              f"{rec['kl']:9.4f} {rec['ratio_dev']:10.4f}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["selftest", "demo"], nargs="?", default="selftest")
    args = ap.parse_args(argv)
    return selftest() if args.mode == "selftest" else demo()


if __name__ == "__main__":
    raise SystemExit(main())
