"""GitHub Pull Request / Step Summary Markdown renderer for gitxray."""

from __future__ import annotations

from .analyzer import XrayReport


def render_markdown(report: XrayReport) -> str:
    """Format an XrayReport as clean GitHub-Flavored Markdown."""
    h = report.health
    window = f"since `{report.since}`" if report.since else "full history"

    lines: list[str] = [
        f"## gitxray Report — `{report.repo_name}` ({window})",
        "",
        "| Health Grade | Score | Commits | Authors | Bus Factor | Files | Median Commit | Weekend |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        (
            f"| **{h.grade}** | {h.health_score}/100 | {h.total_commits} | "
            f"{h.unique_authors} | {h.bus_factor} | {report.analyzed_files} | "
            f"{h.median_commit_size} lines | {h.weekend_ratio * 100:.0f}% |"
        ),
        "",
    ]

    lines.append("### Hotspots (`churn × complexity`)")
    if not report.hotspots:
        lines.append("_No hotspots detected in the selected window._")
    else:
        lines.extend([
            "| Severity | Risk | File | Commits | LOC | Churn | Silo |",
            "| :--- | :---: | :--- | :---: | :---: | :---: | :---: |",
        ])
        for item in report.hotspots:
            silo = "YES" if item.is_silo else "—"
            lines.append(
                f"| `{item.severity}` | {item.risk_score:.1f} | `{item.path}` | "
                f"{item.commits} | {item.loc} | {item.churn}Δ | {silo} |"
            )
    lines.append("")

    if report.silos:
        lines.extend([
            "### Knowledge Silos (Single Author >= 80%)",
            "| Ownership | File | Top Author | Commits |",
            "| :---: | :--- | :--- | :---: |",
        ])
        for item in report.silos[:8]:
            pct = int(round(item.top_author_share * 100))
            lines.append(f"| {pct}% | `{item.path}` | {item.top_author} | {item.commits} |")
        lines.append("")

    if report.couplings:
        lines.extend([
            "### Temporal Coupling",
            "| Ratio | File A | File B | Shared |",
            "| :---: | :--- | :--- | :---: |",
        ])
        for pair in report.couplings[:8]:
            pct = int(round(pair.coupling_ratio * 100))
            lines.append(f"| {pct}% | `{pair.file_a}` | `{pair.file_b}` | {pair.shared_commits}x |")
        lines.append("")

    lines.append("### Recommended Actions")
    for rec in report.recommendations:
        lines.append(f"- {rec}")

    return "\n".join(lines)
