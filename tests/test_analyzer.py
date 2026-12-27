"""Unit and integration tests for gitxray."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gitxray.analyzer import analyze_repository
from gitxray.cli import main
from gitxray.git_parser import CommitRecord, _normalize_rename


class AnalyzerUnitTests(unittest.TestCase):
    def test_rename_normalization(self) -> None:
        self.assertEqual(_normalize_rename("src/{old => new}/app.py"), "src/new/app.py")
        self.assertEqual(_normalize_rename("old.py => new.py"), "new.py")
        self.assertEqual(_normalize_rename("unchanged.py"), "unchanged.py")

    def test_hotspot_silo_and_coupling_detection(self) -> None:
        commits = [
            CommitRecord(
                sha="c1",
                author="Alice",
                timestamp=datetime(2026, 3, 2, 10, 0, tzinfo=timezone.utc),
                subject="feat core",
                files={"core.py": (120, 20), "schema.py": (40, 5)},
            ),
            CommitRecord(
                sha="c2",
                author="Alice",
                timestamp=datetime(2026, 3, 3, 11, 0, tzinfo=timezone.utc),
                subject="fix core",
                files={"core.py": (30, 10), "schema.py": (15, 5)},
            ),
            CommitRecord(
                sha="c3",
                author="Alice",
                timestamp=datetime(2026, 3, 4, 14, 0, tzinfo=timezone.utc),
                subject="refactor core",
                files={"core.py": (80, 40)},
            ),
            CommitRecord(
                sha="c4",
                author="Bob",
                timestamp=datetime(2026, 3, 5, 16, 0, tzinfo=timezone.utc),
                subject="docs update",
                files={"README.md": (25, 2)},
            ),
        ]
        loc_map = {"core.py": 420, "schema.py": 110, "README.md": 60}
        report = analyze_repository("demo", "/tmp/demo", commits, loc_map, top=10, min_commits=2)

        self.assertEqual(report.hotspots[0].path, "core.py")
        self.assertTrue(report.hotspots[0].is_silo)
        self.assertEqual(report.health.bus_factor, 1)
        self.assertTrue(any(c.file_a == "core.py" and c.file_b == "schema.py" for c in report.couplings))


class CliIntegrationTests(unittest.TestCase):
    def _git(self, repo: Path, *args: str, author: str = "Alice", date: str = "2026-06-10T10:00:00+00:00") -> None:
        env = os.environ.copy()
        env["GIT_AUTHOR_NAME"] = author
        env["GIT_AUTHOR_EMAIL"] = f"{author.lower()}@example.com"
        env["GIT_COMMITTER_NAME"] = author
        env["GIT_COMMITTER_EMAIL"] = f"{author.lower()}@example.com"
        env["GIT_AUTHOR_DATE"] = date
        env["GIT_COMMITTER_DATE"] = date
        subprocess.run(["git", "-C", str(repo), *args], check=True, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_end_to_end_cli_json_html_and_ci_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "sample-repo"
            repo.mkdir()
            self._git(repo, "init")

            (repo / "engine.py").write_text("\n".join(f"line_{i} = {i}" for i in range(120)) + "\n")
            (repo / "config.py").write_text("DEBUG = False\n")
            self._git(repo, "add", ".")
            self._git(repo, "commit", "-m", "initial commit", author="Alice", date="2026-06-01T09:00:00+00:00")

            (repo / "engine.py").write_text("\n".join(f"line_{i} = {i + 1}" for i in range(140)) + "\n")
            (repo / "config.py").write_text("DEBUG = True\n")
            self._git(repo, "add", ".")
            self._git(repo, "commit", "-m", "update engine & config", author="Alice", date="2026-06-02T10:30:00+00:00")

            (repo / "README.md").write_text("# Sample\n")
            self._git(repo, "add", ".")
            self._git(repo, "commit", "-m", "add readme", author="Bob", date="2026-06-06T22:15:00+00:00")

            json_out = Path(tmp) / "out.json"
            html_out = Path(tmp) / "out.html"

            code = main([
                str(repo),
                "--no-color",
                "--json", str(json_out),
                "--html", str(html_out),
            ])
            self.assertEqual(code, 0)
            self.assertTrue(json_out.is_file())
            self.assertTrue(html_out.is_file())

            data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(data["health"]["total_commits"], 3)
            self.assertEqual(data["hotspots"][0]["path"], "engine.py")
            self.assertIn("gitxray", html_out.read_text(encoding="utf-8"))

            fail_code = main([str(repo), "--no-color", "--fail-over", "10"])
            self.assertEqual(fail_code, 2)


    def test_empty_repo_and_unicode_filenames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty"
            empty.mkdir()
            self._git(empty, "init")
            self.assertEqual(main([str(empty), "--no-color"]), 0)

            tr = Path(tmp) / "turkish"
            tr.mkdir()
            self._git(tr, "init")
            (tr / "ödeme.py").write_text("x = 1\n")
            self._git(tr, "add", ".")
            self._git(tr, "commit", "-m", "initial unicode file")
            (tr / "ödeme.py").write_text("x = 2\ny = 3\n")
            self._git(tr, "add", ".")
            self._git(tr, "commit", "-m", "update unicode file")

            import json as _json
            out_json = Path(tmp) / "tr.json"
            self.assertEqual(main([str(tr), "--no-color", "--json", str(out_json)]), 0)
            data = _json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(data["hotspots"][0]["path"], "ödeme.py")
            self.assertEqual(data["hotspots"][0]["loc"], 2)


if __name__ == "__main__":
    unittest.main()
