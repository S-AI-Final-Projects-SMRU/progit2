#!/usr/bin/env python3
"""Check script for R31-T009 (3-maintaining.asc prerequisites)."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile


def run_git(cwd: pathlib.Path, args: list[str]) -> str:
    env = os.environ.copy()
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    ).stdout


def main() -> int:
    work_dir = pathlib.Path(__file__).resolve().parent
    git_version = subprocess.run(["git", "--version"], text=True, capture_output=True, check=True).stdout.strip()
    python_version = sys.version.split()[0]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        repo = tmp_path / "maintainer"
        fork_work = tmp_path / "fork_work"
        fork_bare = tmp_path / "fork.git"

        # 1. Maintainer repo: branch main, commits A, B, C, branch topic at B
        run_git(tmp_path, ["init", "-b", "main", str(repo)])
        run_git(repo, ["config", "user.name", "Course Student"])
        run_git(repo, ["config", "user.email", "student@example.invalid"])
        run_git(repo, ["config", "pull.rebase", "false"])

        (repo / "notes.txt").write_text("alpha\n", encoding="utf-8")
        run_git(repo, ["add", "notes.txt"])
        run_git(repo, ["commit", "-m", "A: create notes.txt"])
        commit_a = run_git(repo, ["rev-parse", "HEAD"]).strip()

        (repo / "notes.txt").write_text("alpha\nbeta\n", encoding="utf-8")
        run_git(repo, ["add", "notes.txt"])
        run_git(repo, ["commit", "-m", "B: append beta to notes.txt"])
        commit_b = run_git(repo, ["rev-parse", "HEAD"]).strip()
        run_git(repo, ["branch", "topic"])

        (repo / "todo.txt").write_text("one\n", encoding="utf-8")
        run_git(repo, ["add", "todo.txt"])
        run_git(repo, ["commit", "-m", "C: add todo.txt"])
        commit_c = run_git(repo, ["rev-parse", "HEAD"]).strip()

        # 2. Contributor fork with commit D on topic, exposed via local bare file:// repo
        run_git(tmp_path, ["clone", str(repo), str(fork_work)])
        run_git(fork_work, ["config", "user.name", "Course Student"])
        run_git(fork_work, ["config", "user.email", "student@example.invalid"])
        run_git(fork_work, ["checkout", "topic"])
        (fork_work / "contrib.txt").write_text("pr change\n", encoding="utf-8")
        run_git(fork_work, ["add", "contrib.txt"])
        run_git(fork_work, ["commit", "-m", "D: contributor PR change"])
        commit_d = run_git(fork_work, ["rev-parse", "HEAD"]).strip()
        run_git(tmp_path, ["clone", "--bare", str(fork_work), str(fork_bare)])

        # 3. Verify every prerequisite on maintainer repo before pulling
        assert run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).strip() == "main"
        assert run_git(repo, ["status", "--short"]) == ""
        assert run_git(repo, ["config", "--local", "user.name"]).strip() == "Course Student"
        assert run_git(repo, ["config", "--local", "user.email"]).strip() == "student@example.invalid"

        # 4. Pull contributor's topic branch into main using file:// URL
        run_git(repo, ["pull", "--no-edit", fork_bare.as_uri(), "topic"])
        merged_head = run_git(repo, ["rev-parse", "HEAD"]).strip()

        assert merged_head != commit_c, "Expected merge commit on main"
        assert (repo / "contrib.txt").read_text(encoding="utf-8") == "pr change\n"
        assert run_git(repo, ["status", "--short"]) == ""
        # Verify both C and D are ancestors of merged HEAD
        ancestors = run_git(repo, ["rev-list", "HEAD"]).strip().splitlines()
        assert commit_c in ancestors and commit_d in ancestors

        report = {
            "task": "R31-T009",
            "tool_versions": {"git": git_version, "python": python_version},
            "inputs": {
                "commits": {"A": commit_a, "B": commit_b, "C": commit_c, "D": commit_d},
                "remote_url": "file://<temp>/fork.git",
            },
            "expected": {
                "prereq_head": "main",
                "prereq_clean": True,
                "prereq_local_config": True,
                "merged_contains_C_and_D": True,
            },
            "actual": {
                "merged_head": merged_head,
                "contrib_txt": (repo / "contrib.txt").read_text(encoding="utf-8"),
                "status_clean_after": True,
            },
            "passed": True,
        }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T009 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
