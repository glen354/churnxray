"""Core forensic metrics engine for gitxray."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .git_parser import CommitRecord


DEFAULT_EXCLUDES: Tuple[str, ...] = (
    "*.lock",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "Cargo.lock",
    "*.min.js",
    "*.min.css",
    "*.map",
    "*.png",
    "*.jpg",
    "*.jpeg",
    "*.gif",
    "*.svg",
    "*.ico",
    "*.woff",
    "*.woff2",
    "*.pdf",
    "*.zip",
)


@dataclass
class FileHotspot:
    path: str
    commits: int
    churn: int
    loc: int
    risk_score: float
    severity: str
    top_author: str
    top_author_share: float
    authors: int
    is_silo: bool


@dataclass
class CouplingPair:
    file_a: str
    file_b: str
    shared_commits: int
    coupling_ratio: float
    jaccard: float


@dataclass
class AuthorStat:
    name: str
    commits: int
    share: float
    lines_changed: int


@dataclass
class CommitHealth:
    total_commits: int
    unique_authors: int
    bus_factor: int
    median_commit_size: int
    giant_commit_ratio: float
    weekend_ratio: float
    after_hours_ratio: float
    health_score: int
    grade: str


@dataclass
class XrayReport:
    repo_name: str
    repo_root: str
    since: Optional[str]
    analyzed_files: int
    hotspots: List[FileHotspot] = field(default_factory=list)
    silos: List[FileHotspot] = field(default_factory=list)
    couplings: List[CouplingPair] = field(default_factory=list)
    authors: List[AuthorStat] = field(default_factory=list)
    health: CommitHealth = field(
        default_factory=lambda: CommitHealth(0, 0, 0, 0, 0.0, 0.0, 0.0, 0, "N/A")
    )
    recommendations: List[str] = field(default_factory=list)

    def max_risk(self) -> float:
        return max((h.risk_score for h in self.hotspots), default=0.0)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _severity(score: float) -> str:
    if score >= 75:
        return "CRITICAL"
    if score >= 50:
        return "HIGH"
    if score >= 25:
        return "MEDIUM"
    return "LOW"


def _grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 65:
        return "C"
    if score >= 50:
        return "D"
    return "F"


def _median(values: Sequence[int]) -> int:
    if not values:
        return 0
    s = sorted(values)
    mid = len(s) // 2
    if len(s) % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) // 2


def _compute_bus_factor(author_commits: Counter[str], total_commits: int) -> int:
    """Minimum number of top authors accounting for >50% of all commits."""
    if total_commits == 0 or not author_commits:
        return 0
    cumulative = 0
    count = 0
    for _, c in author_commits.most_common():
        cumulative += c
        count += 1
        if cumulative > total_commits * 0.5:
            return count
    return count


def analyze_repository(
    repo_name: str,
    repo_root: str,
    commits: Sequence[CommitRecord],
    loc_map: Dict[str, int],
    *,
    since: Optional[str] = None,
    top: int = 15,
    min_commits: int = 2,
    min_coupling_commits: int = 2,
    max_files_per_commit_for_coupling: int = 20,
) -> XrayReport:
    """Compute hotspots, bus-factor silos, temporal coupling, and commit health."""
    if not commits:
        return XrayReport(
            repo_name=repo_name,
            repo_root=repo_root,
            since=since,
            analyzed_files=len(loc_map),
            recommendations=["No matching commits found in the selected time window."],
        )

    file_commits: Counter[str] = Counter()
    file_churn: Counter[str] = Counter()
    file_authors: Dict[str, Counter[str]] = defaultdict(Counter)
    author_commits: Counter[str] = Counter()
    author_lines: Counter[str] = Counter()
    pair_counts: Counter[Tuple[str, str]] = Counter()
    commit_sizes: List[int] = []
    weekend_commits = 0
    after_hours_commits = 0
    giant_commits = 0

    for commit in commits:
        author_commits[commit.author] += 1
        if commit.timestamp.weekday() >= 5:
            weekend_commits += 1
        if commit.timestamp.hour < 8 or commit.timestamp.hour >= 20:
            after_hours_commits += 1

        total_lines = sum(a + d for a, d in commit.files.values())
        commit_sizes.append(total_lines)
        author_lines[commit.author] += total_lines
        if total_lines >= 500:
            giant_commits += 1

        touched = sorted(commit.files.keys())
        for path, (added, deleted) in commit.files.items():
            file_commits[path] += 1
            file_churn[path] += added + deleted
            file_authors[path][commit.author] += 1

        # Ignore mega-commits (e.g., repo-wide formatting) when computing coupling.
        if 2 <= len(touched) <= max_files_per_commit_for_coupling:
            for i in range(len(touched)):
                fa = touched[i]
                for j in range(i + 1, len(touched)):
                    pair_counts[(fa, touched[j])] += 1

    # Hotspot scoring: combine log-scaled commits, churn, and current file size (LOC).
    active_files = [p for p in file_commits if p in loc_map or file_commits[p] >= min_commits]
    max_commits = max((file_commits[p] for p in active_files), default=1)
    max_churn = max((file_churn[p] for p in active_files), default=1)
    max_loc = max((loc_map.get(p, 1) for p in active_files), default=1)

    all_hotspots: List[FileHotspot] = []
    for path in active_files:
        c_count = file_commits[path]
        churn = file_churn[path]
        loc = loc_map.get(path, 0)
        authors_ctr = file_authors[path]
        top_author, top_author_commits = authors_ctr.most_common(1)[0]
        top_share = top_author_commits / c_count if c_count else 0.0
        is_silo = c_count >= max(2, min_commits) and top_share >= 0.80 and len(author_commits) > 1

        norm_commits = math.log1p(c_count) / math.log1p(max_commits) if max_commits else 0.0
        norm_churn = math.log1p(churn) / math.log1p(max_churn) if max_churn else 0.0
        norm_loc = math.log1p(max(loc, 1)) / math.log1p(max(max_loc, 1))

        # Emphasize frequently changed + large files (classic bug hotspot signal).
        raw_score = (0.45 * norm_commits + 0.30 * norm_churn + 0.25 * norm_loc) * 100.0
        if loc == 0:
            # File was likely deleted or moved; dampen risk score slightly.
            raw_score *= 0.65
        score = round(min(100.0, max(0.0, raw_score)), 1)

        all_hotspots.append(
            FileHotspot(
                path=path,
                commits=c_count,
                churn=churn,
                loc=loc,
                risk_score=score,
                severity=_severity(score),
                top_author=top_author,
                top_author_share=round(top_share, 3),
                authors=len(authors_ctr),
                is_silo=is_silo,
            )
        )

    all_hotspots.sort(key=lambda h: (-h.risk_score, -h.commits, h.path))
    silos = [h for h in all_hotspots if h.is_silo]

    # Temporal coupling pairs.
    couplings: List[CouplingPair] = []
    for (fa, fb), shared in pair_counts.items():
        if shared < min_coupling_commits:
            continue
        ca = file_commits[fa]
        cb = file_commits[fb]
        denom_min = min(ca, cb)
        ratio = shared / denom_min if denom_min else 0.0
        union = ca + cb - shared
        jaccard = shared / union if union else 0.0
        if ratio >= 0.40:
            couplings.append(
                CouplingPair(
                    file_a=fa,
                    file_b=fb,
                    shared_commits=shared,
                    coupling_ratio=round(ratio, 3),
                    jaccard=round(jaccard, 3),
                )
            )
    couplings.sort(key=lambda p: (-p.coupling_ratio, -p.shared_commits, p.file_a))

    total_commits = len(commits)
    authors = [
        AuthorStat(
            name=name,
            commits=count,
            share=round(count / total_commits, 3),
            lines_changed=author_lines[name],
        )
        for name, count in author_commits.most_common()
    ]

    bus_factor = _compute_bus_factor(author_commits, total_commits)
    median_size = _median(commit_sizes)
    giant_ratio = giant_commits / total_commits if total_commits else 0.0
    weekend_ratio = weekend_commits / total_commits if total_commits else 0.0
    after_hours_ratio = after_hours_commits / total_commits if total_commits else 0.0

    # Overall health score (100 minus weighted risk penalties).
    penalty = 0.0
    if bus_factor <= 1 and len(authors) > 1:
        penalty += 18
    elif len(authors) == 1:
        penalty += 10
    penalty += min(25.0, len(silos) * 3.5)
    penalty += min(20.0, giant_ratio * 60.0)
    penalty += min(15.0, weekend_ratio * 40.0)
    critical_count = sum(1 for h in all_hotspots if h.severity == "CRITICAL")
    penalty += min(20.0, critical_count * 4.0)
    health_score = int(round(max(5.0, min(100.0, 100.0 - penalty))))

    recommendations: List[str] = []
    if critical_count > 0:
        top_file = all_hotspots[0]
        recommendations.append(
            f"Prioritize refactoring or adding tests to `{top_file.path}` "
            f"(risk {top_file.risk_score:.1f}/100, {top_file.commits} commits, {top_file.loc} LOC)."
        )
    if silos:
        recommendations.append(
            f"Reduce knowledge silos: {len(silos)} file(s) have >=80% ownership by a single contributor. "
            "Pair-review upcoming PRs on those files."
        )
    if couplings:
        c0 = couplings[0]
        recommendations.append(
            f"Investigate tight temporal coupling between `{c0.file_a}` and `{c0.file_b}` "
            f"(changed together in {int(c0.coupling_ratio * 100)}% of commits)."
        )
    if giant_ratio >= 0.15:
        recommendations.append(
            f"{int(giant_ratio * 100)}% of commits touch 500+ lines. Encourage smaller, atomic PRs."
        )
    if weekend_ratio >= 0.25:
        recommendations.append(
            f"{int(weekend_ratio * 100)}% of commits happen on weekends — watch for unsustainable pacing."
        )
    if not recommendations:
        recommendations.append("Repository hygiene looks strong. Keep PRs small and reviews shared.")

    return XrayReport(
        repo_name=repo_name,
        repo_root=repo_root,
        since=since,
        analyzed_files=len(loc_map),
        hotspots=all_hotspots[:top],
        silos=silos[:top],
        couplings=couplings[:top],
        authors=authors[:top],
        health=CommitHealth(
            total_commits=total_commits,
            unique_authors=len(author_commits),
            bus_factor=bus_factor,
            median_commit_size=median_size,
            giant_commit_ratio=round(giant_ratio, 3),
            weekend_ratio=round(weekend_ratio, 3),
            after_hours_ratio=round(after_hours_ratio, 3),
            health_score=health_score,
            grade=_grade(health_score),
        ),
        recommendations=recommendations,
    )
