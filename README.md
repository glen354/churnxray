# churnxray

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![Dependencies: Zero](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#installation)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**X-ray your Git repository in seconds.**  
`gitxray` is a **zero-dependency** Python CLI that turns raw Git history into actionable engineering insights: **bug hotspots**, **bus-factor silos**, **hidden temporal coupling**, and **commit health**.

> **Note:** The repository is now named **churnxray**; the installed CLI command name remains `gitxray` for backwards compatibility.

---

## Why `gitxray`?

Static analyzers look at *one snapshot* of your code. `gitxray` analyzes *how your code actually evolves* to reveal risks linters miss:

- **Bug Hotspots (`churn × complexity`)** — Spots files that are both frequently modified and large, where defects cluster most often.
- **Bus Factor & Knowledge Silos** — Flags critical files where one contributor owns `>= 80%` of commits so teams can share reviews before burnout or turnover hits.
- **Temporal Coupling** — Detects pairs of files that repeatedly change together in the same commit — even across languages or layers where import graphs are blind.
- **Commit Health & Rhythm** — Tracks median commit size, giant commits (`500+` lines), weekend/after-hours commit ratios, and an overall repository health grade (`A`–`F`).
- **Offline Interactive HTML Dashboard** — Export a sleek, **zero-CDN** single-file HTML report with an interactive Hotspot Radar chart, search filter, and tabbed tables.
- **CI/CD Quality Gate** — Output JSON or fail builds automatically when hotspot risk exceeds your threshold (`--fail-over`).

---

## Installation

Requires **Python 3.9+** and `git`. Zero external packages required.
```bash
pip install git+https://github.com/glen354/churnxray.git
```

Or install from source:


```bash
git clone https://github.com/glen354/churnxray.git
cd churnxray
pip install -e .
```

Or run directly without installing:

```bash
PYTHONPATH=src python3 -m gitxray /path/to/repo
```

---

## Quick Start

```bash
# Scan the current repository
gitxray .

# Focus on the last 6 months and generate an interactive HTML dashboard
gitxray . --since "6 months ago" --html report.html

# Export JSON and enforce a CI risk gate (exit code 2 if max risk > 85)
gitxray . --json report.json --fail-over 85

# Generate a PR-ready Markdown report (stdout or file)
gitxray . --format markdown
gitxray . --markdown report.md
```

### Example Terminal Output

```text
gitxray  ·  my-service (since 6 months ago)
──────────────────────────────────────────────────────────────────────────────
Health: B (82/100)   Commits: 184   Authors: 6   Bus Factor: 2   Files: 93
Median commit: 48 lines  ·  Giant commits (500+): 7%  ·  Weekend: 11%  ·  After-hours: 14%

Hotspots (churn × complexity risk)
  CRITICAL █████████████░  92.4  src/billing/processor.py                28c   840L   1920Δ [SILO]
  HIGH     ██████████░░░░  71.2  src/api/routes.py                       21c   510L    980Δ
  MEDIUM   ██████░░░░░░░░  44.8  src/auth/tokens.py                       9c   210L    340Δ

Knowledge Silos (single author >= 80%)
   89%  src/billing/processor.py                   owner: Alex (28 commits)

Temporal Coupling (files changing together)
   78%  src/billing/processor.py  ↔  src/billing/schema.py  (14x)

Recommended Actions
  • Prioritize refactoring or adding tests to `src/billing/processor.py` (risk 92.4/100, 28 commits, 840 LOC).
  • Reduce knowledge silos: 1 file(s) have >=80% ownership by a single contributor. Pair-review upcoming PRs on those files.
  • Investigate tight temporal coupling between `src/billing/processor.py` and `src/billing/schema.py` (changed together in 78% of commits).
```

---

## Why use `gitxray` over plain `git log`?

| Capability | `gitxray` | Plain `git log` | Heavy SaaS Tools |
| :--- | :--- | :--- | :--- |
| **Hotspots** | Built-in (`churn × complexity` risk score) | Manual scripting | Yes (paid) |
| **Bus Factor / Silos** | Automatic single-owner detection (`>= 80%`) | Manual author counting | Yes (paid) |
| **Temporal Coupling** | Automatic co-change pair detection | Not available | Some (paid) |
| **Commit Health** | Size, giant commits, rhythm & `A`–`F` grade | Raw commit history only | Yes (paid) |
| **Offline HTML Dashboard** | Zero-CDN single-file interactive report | None | Cloud-only |
| **CI Quality Gate** | `--json` & `--fail-over <score>` exit code | Custom CI script needed | Complex setup |

---


## CLI Options

| Flag | Description | Default |
| :--- | :--- | :--- |
| `path` | Path to the target Git repository | `.` |
| `--since` | Git date filter (e.g. `"90 days ago"`, `"2026-01-01"`) | full history |
| `--top` | Max items displayed per section | `15` |
| `--min-commits` | Minimum commits for a file to be scored as a hotspot/silo | `2` |
| `--max-commits` | Limit analysis to the latest N commits | unlimited |
| `--exclude` | Additional glob pattern to exclude (repeatable) | none |
| `--no-default-excludes` | Include lockfiles, minified bundles, and binary assets | `false` |
| `--html <file>` | Write a standalone offline HTML dashboard | none |
| `--json <file>` | Write structured JSON output | none |
| `--format markdown` | Print a PR-ready Markdown report to stdout | `text` |
| `--markdown <file>` | Write a PR-ready Markdown report to a file | none |
| `--fail-over <score>` | Exit with code `2` if any hotspot risk score exceeds value | none |
| `--no-color` | Disable ANSI colors in terminal output | `false` |
| `--version` | Show version and exit | — |

---

## GitHub Actions Integration

Add a quality gate to any repository by creating `.github/workflows/gitxray.yml`:

```yaml
name: gitxray

on:
  push:
    branches: [ main ]
  pull_request:

jobs:
  xray:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Install gitxray
        run: pip install git+https://github.com/glen354/churnxray.git

      - name: Run hotspot quality gate
        run: gitxray . --fail-over 85
```

---


## Architecture

```text
src/gitxray/
├── git_parser.py    # Safe git log --numstat extraction, rename & exclude handling
├── analyzer.py      # Hotspot scoring, bus factor, temporal coupling, commit health
├── render_cli.py    # ANSI terminal renderer with Unicode bar charts
├── render_html.py   # Zero-CDN interactive HTML dashboard (SVG scatter + filters)
└── cli.py           # argparse CLI entrypoint & CI exit codes
```

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Roadmap

- [ ] Historical trend diff (`gitxray compare --baseline main`)
- [ ] Optional GitHub PR comment Markdown output (`--format markdown`)
- [ ] Per-directory aggregation for monorepos (`--group-by dir`)

---

## License

[MIT](LICENSE) — replace `glen354` and `glen354` before publishing.
