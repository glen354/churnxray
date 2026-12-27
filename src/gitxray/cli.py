"""Command-line interface for gitxray."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from . import __version__
from .analyzer import DEFAULT_EXCLUDES, analyze_repository
from .git_parser import GitError, get_repo_name, get_tracked_files_loc, parse_commits, verify_repo
from .render_cli import render_cli
from .render_html import render_html
from .render_markdown import render_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gitxray",
        description="X-ray your Git repository for bug hotspots, bus-factor silos, and temporal coupling.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Path to the Git repository (default: current directory).",
    )
    parser.add_argument(
        "--since",
        default=None,
        help="Analyze commits since a git date expression (e.g. '6 months ago', '2025-01-01').",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=15,
        help="Maximum number of items to display per section (default: 15).",
    )
    parser.add_argument(
        "--min-commits",
        type=int,
        default=2,
        help="Minimum commits required for a file to appear in hotspots/silos (default: 2).",
    )
    parser.add_argument(
        "--max-commits",
        type=int,
        default=None,
        help="Limit analysis to the most recent N commits.",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Additional glob pattern(s) to exclude (repeatable).",
    )
    parser.add_argument(
        "--no-default-excludes",
        action="store_true",
        help="Do not skip default lockfiles, minified bundles, and binary assets.",
    )
    parser.add_argument(
        "--format",
        choices=("cli", "markdown"),
        default="cli",
        help="Terminal output format (default: cli).",
    )
    parser.add_argument(
        "--markdown",
        default=None,
        help="Write a GitHub-Flavored Markdown report to the given path.",
    )
    parser.add_argument(
        "--html",
        default=None,
        help="Write a self-contained interactive HTML dashboard to the given path.",
    )
    parser.add_argument(
        "--json",
        default=None,
        help="Write structured JSON analysis output to the given path.",
    )
    parser.add_argument(
        "--fail-over",
        type=float,
        default=None,
        help="Exit with code 2 if any hotspot risk score exceeds this threshold (for CI).",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI colors in terminal output.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    excludes: List[str] = []
    if not args.no_default_excludes:
        excludes.extend(DEFAULT_EXCLUDES)
    excludes.extend(args.exclude)

    try:
        repo_root = verify_repo(args.path)
        commits = parse_commits(
            repo_root,
            since=args.since,
            exclude_patterns=excludes,
            max_commits=args.max_commits,
        )
        loc_map = get_tracked_files_loc(repo_root, exclude_patterns=excludes)
    except GitError as exc:
        print(f"gitxray error: {exc}", file=sys.stderr)
        return 1

    report = analyze_repository(
        repo_name=get_repo_name(repo_root),
        repo_root=repo_root,
        commits=commits,
        loc_map=loc_map,
        since=args.since,
        top=max(1, args.top),
        min_commits=max(1, args.min_commits),
    )

    if args.format == "markdown":
        print(render_markdown(report))
    else:
        use_color = False if args.no_color else None
        print(render_cli(report, use_color=use_color))

    if args.json:
        out_json = Path(args.json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
        print(f"\nSaved JSON report to {out_json}")

    if args.html:
        out_html = Path(args.html)
        out_html.parent.mkdir(parents=True, exist_ok=True)
        out_html.write_text(render_html(report), encoding="utf-8")
        print(f"Saved HTML dashboard to {out_html}")

    if args.markdown:
        out_md = Path(args.markdown)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_markdown(report), encoding="utf-8")
        print(f"Saved Markdown report to {out_md}")

    if args.fail_over is not None and report.max_risk() > args.fail_over:
        print(
            f"\nCI gate failed: max hotspot risk {report.max_risk():.1f} > threshold {args.fail_over:.1f}",
            file=sys.stderr,
        )
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
