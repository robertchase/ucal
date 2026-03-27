# Design: Multi-day range for `ucal day`

## Context

`ucal day +3` currently shows the single day 3 days from now. The more common need is "what's coming up in the next few days." This change repurposes `+N` to mean "show the next N days" and adds support for a two-argument range like `_3 +3` (3 days back through 3 days forward).

## Syntax

| Command | Meaning |
|---|---|
| `ucal day` | Today (unchanged) |
| `ucal day 15` | March 15 (unchanged) |
| `ucal day tomorrow` | Tomorrow (unchanged) |
| `ucal day +3` | Today, tomorrow, day after (next 3 days) |
| `ucal day _3` | Past 3 days ending today |
| `ucal day _3 +3` | 3 days ago through 3 days from now (7 days) |
| `ucal day 15 +3` | March 15 through March 17 (3 days starting from the 15th) |

Note: `_` prefix for backward offsets (not `-`) because click interprets `-N` as a flag.

## Approach

### 1. New date-range parser — `ucal/cli/dates.py`

Add `parse_date_range(arg1, arg2) -> tuple[date, date]`:

- **One arg, no prefix** (`15`, `tomorrow`, `2026-3-15`): single day — return `(d, d)`.
- **One arg, `+N`**: return `(today, today + N - 1)`.
- **One arg, `_N`**: return `(today - N + 1, today)`.
- **Two args, first is a date, second is `+N`**: return `(date, date + N - 1)`. Allows `ucal day 15 +3`.
- **Two args, `_M` and `+N`**: return `(today - M, today + N)`. Allows `ucal day _3 +3`.

`parse_date_arg` stays unchanged (used by `week` command).

### 2. Day command — `ucal/cli/day.py`

- Change `DATE` from a single optional argument to `nargs=-1` (tuple of 0-2 strings).
- Call `parse_date_range` to get `(start, end)`.
- Compute which weeks are needed (range may span 2 weeks). For each week, fetch/cache events using the existing week-based caching.
- Combine all events, then loop `format_today()` for each day in the range, joining output with newlines.
- Update help text.

### 3. Tests — `tests/test_cli.py`

- New `TestParseDateRange` class: single date, `+N`, `_N`, two-arg combos.
- Update `TestDay` with multi-day cases (mock cache to return events, verify output includes multiple day headers).
- Update existing `+N` / `_N` tests in `TestParseDateArg` — these remain unchanged since that function is still used by `week`.

## Files to modify

- `ucal/cli/dates.py` — add `parse_date_range()`
- `ucal/cli/day.py` — accept range args, loop over days, handle multi-week fetching
- `tests/test_cli.py` — new range tests, update day command tests

## Verification

```bash
uv run -m ucal.cli day +3      # should print 3 days
uv run -m ucal.cli day _2 +2   # should print 5 days
uv run -m ucal.cli day          # still prints today only
uv run pytest tests/test_cli.py
```
