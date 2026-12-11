# Week 6 Writeup — AI Code Review & Testing: The Habit Tracker

**Name:** Barış Yıldız
**Implementation agent:** Claude Code. Each feature was a one-shot prompt to a separate
Claude Code subagent (claude-sonnet) working in its own git worktree.
**AI reviewer:** **Claude Code reviewer agent** (claude-sonnet). This is a separate Claude Code
subagent with a fresh context that saw only the PR (`gh pr view` / `gh pr diff`) and the
branch checkout, not my notes. I used it instead of CodeRabbit, which needs a GitHub App
installed on the repo. Its reviews are posted verbatim as PR review comments, and copies are
in [`ai-reviews/`](ai-reviews/).

| PR | Task | Commits | Final tests |
|---|---|---|---|
| [#1 Add `GET /habits/{id}/streak`](https://github.com/babrisa/job191-week6/pull/1) | 1 — Streak | [`9be5879`](https://github.com/babrisa/job191-week6/commit/9be5879) agent one-shot → [`27e1ba8`](https://github.com/babrisa/job191-week6/commit/27e1ba8) my review fixes → [`77ee12a`](https://github.com/babrisa/job191-week6/commit/77ee12a) AI-review fixes | 13 passed, CI ✅ |
| [#2 Validate habit names and check-in days](https://github.com/babrisa/job191-week6/pull/2) | 2 — Validation | [`4a65fd5`](https://github.com/babrisa/job191-week6/commit/4a65fd5) agent one-shot → [`f8e9d7b`](https://github.com/babrisa/job191-week6/commit/f8e9d7b) my review fixes → [`b7f1514`](https://github.com/babrisa/job191-week6/commit/b7f1514) AI-review fixes | 25 passed, CI ✅ |

Each PR keeps the same three-commit story, so the agent's own work, my review, and the AI
review can be compared directly.

---

## Part I — Guardrails

| Tool | Command | Config |
|---|---|---|
| **ruff** (lint) | `ruff check .` (auto-fix: `ruff check --fix .`) | `pyproject.toml`: rules `E,F,I,B,UP`, line length 100 |
| **black** (format) | `black --check .` (apply: `black .`) | `pyproject.toml`: line length 100, py312 |
| **pytest** | `pytest -q` | — |
| all three | `make check` | `Makefile` |
| **CI** | runs on every push to `main` and every PR | [`.github/workflows/ci.yml`](.github/workflows/ci.yml): ruff → black --check → pytest; any failure fails the job |

Install: `pip install -r requirements.txt -r requirements-dev.txt`.

**What they catch.** I ran them on a throwaway sample file:
```text
demo.py:1:1: I001 Import block is un-sorted or un-formatted
demo.py:1:8: F401 `os` imported but unused
demo.py:3:16: B006 Do not use mutable data structures for parameter defaults
demo.py:5:16: E711 Comparison to `None` should be `cond is None`
demo.py:5:20: E701 Multiple statements on one line (colon)
black: would reformat demo.py
```
Ruff catches real bug classes (B006, the shared-mutable-default bug) as well as style
issues. Black removes formatting from review discussions entirely. On the starter itself, ruff
was already clean, but black reformatted `main.py` once (committed with the guardrails).

**A failing test fails the build.** On the throwaway branch `demo/failing-test` I added
`test_guardrail_demo_deliberately_fails`:
- locally: `make check` → `1 failed, 3 passed` → `make: *** [check] Error 1`, exit code 2
- CI: draft [PR #3](https://github.com/babrisa/job191-week6/pull/3) →
  [run 48860480708](https://github.com/babrisa/job191-week6/actions/runs/48860480708) **failed**.
  The PR was then closed unmerged.

---

## Part II — Human review vs AI review

### PR #1 — Streak

**My review of the agent's diff** (fixed in `27e1ba8`):
1. **Flaky, untestable tests.** The tests computed `date.today()`, and so did the server. A run
   crossing midnight would fail, and month boundaries couldn't be tested. I added
   `?as_of=YYYY-MM-DD` (default today) and fixed-date tests.
2. **Test helper ignored failures.** `_habit_with_days` never checked that a check-in
   succeeded, so a broken check-in endpoint would surface as a confusing streak assertion.
3. **Missing cases:** month boundary, future check-ins, malformed `as_of`.
4. **API semantics:** "no check-in today ⇒ 0" is a literal reading of the task. I kept it and
   documented it as a tradeoff in the PR body.

**AI review (verdict COMMENT, 9 comments)**, and what I did with them:

| AI comment | My assessment |
|---|---|
| #2 `as_of or date.today()` evaluated twice; can disagree at midnight | **Correct, and I missed it.** It was introduced by *my* fix. Fixed in `77ee12a`. |
| #8 no leap-day / year-boundary / two-habit isolation tests | Good. I added all three. |
| #1 `day` isn't validated on write; streak silently skips bad rows | Valid, but it's PR #2's job. Good cross-PR awareness. |
| #9 offset sign convention unclear | Fair nit. Added a docstring. |
| #3 extract `compute_streak()` | Reasonable, but more structure than a 15-line endpoint needs. Skipped. |
| #5 add `checked_in_today` / grace period | A product decision, not a code bug. Left as tradeoff. |
| #4 index / `UNIQUE(habit_id, day)` | Correct but out of scope (schema change). Follow-up. |
| #8 tests write to the real `habits.db` | Pre-existing. Follow-up. |
| #7 says "confirm `date \| None` works on the pinned FastAPI" | Noise. CI had already run it green. The reviewer explicitly didn't run tests. |

### PR #2 — Validation

**My review of the agent's diff** (fixed in `f8e9d7b`):
1. `\d` in the regex matches non-ASCII digits. `date.fromisoformat` still rejected them, so this
   was **low impact**: the input was refused with the wrong message, not accepted. I switched
   to `[0-9]`.
2. **Unbounded name length.** A 1 MB name was accepted. I added a 100-character cap.
3. **Tests looped inside one function,** so the first failing value hid the rest. I parametrized
   them.
4. Missing cases: non-zero-padded dates, a valid leap day.

**AI review (verdict COMMENT, 14 comments):**

| AI comment | My assessment |
|---|---|
| #2 the day validator silently `.strip()`s, so `" 2026-09-22 "` is accepted | **Correct, and I missed it.** An API should be strict. Now 422 (`b7f1514`). |
| #9 no test at the boundary (100 chars, and 100 after stripping) | **Good catch.** My cap had no off-by-one test. Added. |
| #11 assertions only check `"day must be"`, so format vs calendar errors are indistinguishable | Good. Tests now assert the exact message branch via `detail[0].msg`. |
| #1 comment why the regex is needed (`fromisoformat` accepts `20260922`, `2026-W39-2`) | Good, and it prevents a future "simplification". Added. |
| #3/#4/#5 message wording, validator name, constant placement | Nits. Took #3 and #4. |
| #10 missing field / wrong JSON type / `2025-02-29` / `0000-01-01` | Cheap to add. Added. |
| #6 zero-width-only names pass as non-empty | True, but niche. Noted as a limitation. |
| #8 pre-existing bad rows in the DB aren't cleaned up | Valid follow-up, not this PR. |
| #12 tests pollute the dev DB | Pre-existing. Follow-up (raised on both PRs). |

### Where the AI was better, and where it was worse

- **Better: breadth and boundaries.** It listed many more edge cases than I did (leap year,
  year boundary, boundary-length names, wrong JSON types). It also found two real issues I
  missed: the double `date.today()`, which my own fix introduced, and the silent `.strip()`
  on days. It was also strong on "your test can't tell which branch failed".
- **Better: context across PRs.** On PR #1 it noticed that streak correctness depends on PR #2's
  validation.
- **Worse: no prioritization or execution.** About half the comments were follow-ups, nits, or
  out of scope (schema changes, refactors, product features), all at similar volume. Both
  reviews ended in COMMENT with no blocker. It didn't run the tests, and one comment asked me to
  "confirm" something CI had already proven.
- **Worse: the hardest judgment calls.** It didn't flag the flaky `date.today()` tests in the
  agent's original version, because it reviewed the PR after my fix. It also can't decide
  product semantics (strict streak vs grace period). It can only ask.
- **What I caught that it couldn't:** the flakiness and testability problem, and the
  "helper ignores failures" test smell. Both are design-level issues from reading the
  original agent output, before the PR existed.

## What I learned
Deterministic guardrails and LLM review do different jobs. ruff, black, and pytest are cheap,
binary, and run on every push, so the human and AI reviewers never had to discuss formatting
or whether tests pass. The LLM reviewer was an excellent edge-case generator and found two real
bugs I missed, including one my own fix introduced. But it treats a nit and a correctness issue
with similar weight, and it made claims ("confirm this works") that the guardrails had already
settled. I'm comfortable trusting AI review as a *second reviewer*: I read every comment and
act on the ones I can verify with a test. I'm not comfortable with it as the approver, because
deciding what matters, and what the product should do, stayed with me.
