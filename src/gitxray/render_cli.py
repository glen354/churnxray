"""ANSI terminal renderer for gitxray reports."""

from __future__ import annotations

import sys
from typing import Optional
from .analyzer import XrayReport


class _Palette:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def bold(self, text: str) -> str:
        return self._wrap("1", text)

    def dim(self, text: str) -> str:
        return self._wrap("2", text)

    def cyan(self, text: str) -> str:
        return self._wrap("36", text)

    def green(self, text: str) -> str:
        return self._wrap("32", text)

    def yellow(self, text: str) -> str:
        return self._wrap("33", text)

    def red(self, text: str) -> str:
        return self._wrap("31", text)

    def magenta(self, text: str) -> str:
        return self._wrap("35", text)

    def severity(self, level: str) -> str:
        if level == "CRITICAL":
            return self.red(f"{level:<8}")
        if level == "HIGH":
            return self.yellow(f"{level:<8}")
        if level == "MEDIUM":
            return self.cyan(f"{level:<8}")
        return self.green(f"{level:<8}")


def _bar(value: float, max_value: float, width: int = 16) -> str:
    if max_value <= 0:
        return "░" * width
    filled = int(round((value / max_value) * width))
    filled = max(0, min(width, filled))
    return "█" * filled + "░" * (width - filled)


def _short_path(path: str, max_len: int = 38) -> str:
    if len(path) <= max_len:
        return path
    return "…" + path[-(max_len - 1) :]


def render_cli(report: XrayReport, use_color: Optional[bool] = None) -> str:
    """Format an XrayReport as a clean terminal string."""
    if use_color is None:
        use_color = sys.stdout.isatty()
    c = _Palette(use_color)
    h = report.health

    lines: list[str] = []
    window = f" (since {report.since})" if report.since else " (full history)"
    lines.append(c.bold(f"gitxray  ·  {report.repo_name}") + c.dim(window))
    lines.append(c.dim("─" * 78))

    grade_color = c.dim if h.total_commits == 0 else (c.green if h.health_score >= 80 else (c.yellow if h.health_score >= 60 else c.red))
    lines.append(
        f"Health: {grade_color(c.bold(f'{h.grade} ({h.health_score}/100)'))}   "
        f"Commits: {c.bold(str(h.total_commits))}   "
        f"Authors: {c.bold(str(h.unique_authors))}   "
        f"Bus Factor: {c.bold(str(h.bus_factor))}   "
        f"Files: {c.bold(str(report.analyzed_files))}"
    )
    lines.append(
        c.dim(
            f"Median commit: {h.median_commit_size} lines  ·  "
            f"Giant commits (500+): {h.giant_commit_ratio * 100:.0f}%  ·  "
            f"Weekend: {h.weekend_ratio * 100:.0f}%  ·  "
            f"After-hours: {h.after_hours_ratio * 100:.0f}%"
        )
    )
    lines.append("")

    # Hotspots
    lines.append(c.bold("Hotspots (churn × complexity risk)"))
    if not report.hotspots:
        lines.append(c.dim("  No hotspots detected."))
    else:
        for item in report.hotspots:
            bar = _bar(item.risk_score, 100.0, 14)
            silo_tag = c.magenta(" [SILO]") if item.is_silo else ""
            lines.append(
                f"  {c.severity(item.severity)} {bar} {item.risk_score:5.1f}  "
                f"{_short_path(item.path):<38} "
                f"{c.dim(f'{item.commits:>3}c  {item.loc:>5}L  {item.churn:>5}Δ')}{silo_tag}"
            )
    lines.append("")

    # Bus-factor silos
    if report.silos:
        lines.append(c.bold("Knowledge Silos (single author >= 80%)"))
        for item in report.silos[:8]:
            pct = int(round(item.top_author_share * 100))
            lines.append(
                f"  {c.magenta(f'{pct:>3}%')}  {_short_path(item.path, 42):<42} "
                f"{c.dim(f'owner: {item.top_author} ({item.commits} commits)')}"
            )
        lines.append("")

    # Temporal coupling
    if report.couplings:
        lines.append(c.bold("Temporal Coupling (files changing together)"))
        for pair in report.couplings[:8]:
            pct = int(round(pair.coupling_ratio * 100))
            lines.append(
                f"  {c.cyan(f'{pct:>3}%')}  {_short_path(pair.file_a, 30)}  "
                f"{c.dim('↔')}  {_short_path(pair.file_b, 30)}  "
                f"{c.dim(f'({pair.shared_commits}x)')}"
            )
        lines.append("")

    # Actionable recommendations
    lines.append(c.bold("Recommended Actions"))
    for rec in report.recommendations:
        lines.append(f"  • {rec}")

    return "\n".join(lines)
