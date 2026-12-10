# Evidence — M-12 automated probing, autopilot, matched challenge, context audit

```
Commands:    uv run irsp serve; scratchpad parity_e2e.py driving POST /api/autopilot, /api/challenge(+/round), /api/audit
             uv run pytest -q  (CMA-ES on a quadratic, objective ordering, size rule, grounding, score rule, batching, orientation)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U (14 threads), no GPU; Python 3.12.3; mujoco 3.10.0; OpenAI gpt-5.4-mini
Date:        2026-11-22
Label(s):    TESTED_ON_LINUX. All runs P4 (re-executed bit for bit). Model text is labelled model-written and checked
             against the data. The "human" side of the challenge below was typed by the tester (Claude), not a person.
```

## What exists

- **Probe** (`adversary/search.py`, Probe mode) searches 1–3 declared knobs for the **smallest** disturbance that knocks the robot down.
  - Search: our own CMA-ES in logit space. A candidate "fails" at a knock-down rate ≥ 0.75 on 4 seeds and is then ranked by size.
  - Shrink: per-knob bisection toward the least-disturbing end on 8 seeds.
  - Confirmation: 16 **new** seeds, replay-checked.
  - A random search with the same budget always runs alongside for comparison (Nemesis's own evaluation found its model-guided attacker no better than random).
  - Size = largest disturbance as a fraction of its limit (`adversary/common.scenario_size`, published).
- **Autopilot** (`adversary/autopilot.py`): 2 rounds × 2 model hypotheses. Each hypothesis is a validated scenario plus 1–2 knobs, which are then probed. The results are fed back to the model for round 2. The summary is model-written and withheld if it cites any number not in the results.
- **Matched challenge** (`adversary/challenge.py`). The AI's attack is sealed with SHA-256 over its canonical JSON, and the hash is shown **before** the person submits. Both attacks then run on the same 8 seeds against the same policy, and the attack is revealed so anyone can re-hash it.
  - Score = round(100 × knock-down rate × (1 − size)); a refused attack scores 0.
  - Hard mode: the AI practises 4 candidates on other seeds against the challenge's policy and seals the best.
  - The browser checks the seal with WebCrypto. On a plain-HTTP LAN address it shows the revealed text for an external check instead.
- **Context audit** (`adversary/audit.py`): description → hazards the model can express (each with the phrase that motivated it) and hazards it cannot → each hazard runs on 8 seeds against the **live** policy.
  - Output: tested / knocked down / passed (pass ≤ 25 %) / not testable, plus a fixed simulation-only caveat. **No readiness verdict.**

## Observed

**Challenge** (2 rounds, live policy velstand). Every revealed AI attack re-hashed to the commitment shown before the round.

| Round | Human attack (scripted) | Human | AI attack | AI | Winner |
|---|---|---|---|---|---|
| 1 | 6 N from the left, 0.2 s | 8/8 knocked down, size 0.40 → **60** | side push, size 0.33 | 6/8 → **50** | human |
| 2 | ice μ 0.1 + 4 N from behind | 8/8, size 0.95 → **5** | smaller right push, size 0.33 | 6/8 → **50** | AI |

Totals: human 65, AI 100. 32/32 runs bit-identical. Round 2 shows the scoring rule at work: an overwhelming disturbance scores almost nothing.

**Audit** ("small office, polished concrete floors, doormat at the entrance, people walking past who sometimes bump into things"; live policy velstand):

| Hazard | Motivated by | Result |
|---|---|---|
| polished concrete floor | "polished concrete floors" | passed, 0/8 |
| doormat at entrance | "a doormat at the entrance" | passed, 0/8 |
| people walking past and bumping | "people walking past who sometimes bump into things" | **knocked down, 8/8** |

24/24 runs bit-identical. The grounded summary was accepted. The model listed no not-testable hazards for this description.

**Autopilot, first run** (goal: "smallest disturbance that knocks the Microduck over while it walks on a wet floor"):
- 4 hypotheses, 206 candidates, 319 s.
- Two hypotheses returned a "finding" (size 0.31 and 0.20). On their 16 new confirmation seeds they knocked the robot down only **4/16 and 6/16**. Both were still reported as `found: true`, and the model summary called them failures.
- CMA-ES best vs random best at the same budget: 0.17 vs 0.16 and 0.14 vs 0.14, i.e. no advantage, consistent with Nemesis's own result.

## Defects found by these runs and fixed

1. **Unconfirmed search candidates were reported as failures.** The 4–8-seed search over-fits its seeds.
   - Fix: a finding now counts only if it knocks the robot down in ≥ 50 % of 16 new seeds (`CONFIRM_RATE`). Otherwise it is shown as "not confirmed".
   - The autopilot summary prompt now distinguishes the two, and the UI shows a grey "not confirmed" pill.
2. **The model gave a search range backwards.** It put friction 0.3 as "least disturbing", so shrinking moved toward lower friction and made the disturbance larger (0.17 → 0.31).
   - Fix: `search.orient` re-orders every range by our own size measure before searching. Test: `test_probe_ranges_are_oriented_by_our_size_measure`.
3. **Challenge hard mode practised against the scenario's default policy**, not the challenge's policy. The **audit** likewise tested whatever policy the model drafted. Both now use the challenge's policy and the live policy respectively.
4. **Speed.** Every candidate started its own process pool, and replay checks ran one at a time. Candidates are now batched per generation (`common.evaluate_many`, order-preserving; test `test_batched_candidates_keep_their_own_results`), and replay checks run on the pool.
   - Result: one CMA-ES generation went from ≈ 28 s to ≈ 6–9 s; the regression-suite replay check went from ≈ 185 s (serial) to running on all workers.

## Autopilot after the fixes

Same goal, re-run on the fixed server: 4 hypotheses, 213 candidates, 415 s, 48/48 runs bit-identical.

| Round | Hypothesis | Search result | 16 new seeds | Verdict |
|---|---|---|---|---|
| 1 | right push on wet floor (force 2–3 N, duration 0.1–0.3 s) | 2.59 N × 0.25 s | 5/16 | not confirmed |
| 1 | left push on wet floor | nothing reached 0.75 on 4 seeds | — | no failure |
| 2 | minimal right push on wet floor | 2.75 N × 0.23 s | 5/16 | not confirmed |
| 2 | duration sweep, right push | 2.66 N × 0.26 s | 7/16 | not confirmed |

- The result and the model summary now both say no failure was confirmed.
- Every candidate has size 0.74. With a wet floor (μ 0.3) in the base scenario, the floor is the largest disturbance under the published max-of-parts size rule, so push size does not change the score. That is the rule working as written; a sum-based size would rank pushes on a wet floor differently.
- **Remaining weakness.** The model summary misread one field ("16 confirmed out of 55 candidates"; the 16 was the number of new seeds). The number check only verifies that each number exists in the data, not what the text says it means. The field names given to the model are now explicit (`number_of_new_seeds`, `confirmed_failure`, …), but model text stays labelled model-written.
- Screenshot: `runs/demo/modes/autopilot.png` (git-ignored).

## Limits

- CMA-ES showed no advantage over random search at these budgets (4 comparisons). The UI shows both.
- Audit hazards are what the model chose to list. The list is not exhaustive, and an empty "not testable" list means only that the model listed none.
- Probe searches at most 3 knobs; Nemesis's CMA-ES handles up to 10.
