# The College Basketball Scout (2026–27)

Version-controlled scouting and prop-grading framework for NCAA Division I men's basketball across two 20-minute halves and the 5-foul limit.

## Core Architecture (v4.0)
- **Step 0 Eligibility Gate:** Filters active players onto the Props Board via starting lineup status (`Rule 0A`), high-usage/FGA engines (`Rule 0B`), injury/absence spot-starters or vacuum beneficiaries (`Rule 0C`), or high-minute 6th-man/closing connectors (`Rule 0D`).
- **33-Input Analytical Workflow (`#1–#33`):** Evaluates multi-window trends (`L5`, `L10`, `L20`/Season), home/away/rest splits, pace and `ORtg`/`Def Rtg`, minutes and 5-foul risk (`2` fouls in the first 10 minutes or `3+` by halftime), shot zones, teammate splits, rebound chances and pass-to-shot volume, opponent positional/archetype leaks, turnover/steal dynamics, officiating crew whistle, and line shopping.
- **Eight Core Prop Markets:** `PTS`, `REB`, `AST`, `3PM`, `PR`, `PA`, `PRA`, and `RA` graded two-way (`OVER` and `UNDER` on a `0–100` composite scale: `80–100 = LOCK`, `65–79 = LEAN`, `0–64 = PASS`) with a `±0.5` hook/push warning.
- **Halftime / Live 2H Adjustments:** Computes `Needed in 2H = Live Full-Game Line - 1H Actual Stat`, flags `18+` point halftime blowout minute caps and `3+` halftime foul overrides under the 5-foul limit, and rescales per-minute projections for the second 20-minute half.
- **Slip Correlation & Dual Color Palettes:** Audits pairwise slip legs for redundant same-player overlap, opposing game-script clashes, usage/glass cannibalization, and synergy stacks, supporting **Primary** (`Blue / Orange / Red`) and **Classic** (`Green / Yellow / Red`) color modes.

## Repository Layout
- `README.md` — Repository overview and workflow summary.
- `.gitignore` — Ignored dependencies, build outputs, local secrets, and OS/editor files.
- `docs/scouting-checklist-v4.md` — Canonical v4.0 scouting and prop evaluation reference.
- `docs/grading-sheet-template-v4.md` — Blank two-way `OVER`/`UNDER` and Halftime 2H grading sheet template.
- `conferences/` — 2026–27 NCAA Division I conference overviews (including the WAC rebrand to the United Athletic Conference / UAC) and team scouting reports.
- `src/` — TypeScript grading engine (`propGradingEngine.ts`) and sample test runner (`runSampleAudit.ts`).
