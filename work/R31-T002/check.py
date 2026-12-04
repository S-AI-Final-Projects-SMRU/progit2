#!/usr/bin/env python3
"""Verification script for R31-T002 (command-line.asc state transition diagram)."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile


def run_git(repo: pathlib.Path, args: list[str]) -> str:
    env = os.environ.copy()
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    res = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    return res.stdout


def main() -> int:
    work_dir = pathlib.Path(__file__).resolve().parent
    git_version = subprocess.run(["git", "--version"], text=True, capture_output=True, check=True).stdout.strip()
    python_version = sys.version.split()[0]

    with tempfile.TemporaryDirectory() as tmp:
        repo = pathlib.Path(tmp)

        # Setup: branch main, author Course Student <student@example.invalid>, commits A, B, C, branch topic at B
        run_git(repo, ["init", "-b", "main"])
        run_git(repo, ["config", "user.name", "Course Student"])
        run_git(repo, ["config", "user.email", "student@example.invalid"])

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

        # 1. Verify BEFORE state
        assert run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).strip() == "main"
        assert run_git(repo, ["rev-parse", "HEAD"]).strip() == commit_c
        assert run_git(repo, ["rev-parse", "topic"]).strip() == commit_b
        assert run_git(repo, ["rev-parse", "main^"]).strip() == commit_b
        assert run_git(repo, ["rev-parse", "topic^"]).strip() == commit_a
        assert set(run_git(repo, ["ls-files"]).strip().splitlines()) == {"notes.txt", "todo.txt"}
        assert run_git(repo, ["status", "--short"]) == ""

        # 2. Transition 1: git checkout topic
        run_git(repo, ["checkout", "topic"])
        assert run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).strip() == "topic"
        assert run_git(repo, ["rev-parse", "HEAD"]).strip() == commit_b
        assert run_git(repo, ["rev-parse", "main"]).strip() == commit_c
        assert not (repo / "todo.txt").exists(), "todo.txt should be removed from working tree on topic"
        assert run_git(repo, ["ls-files"]).strip().splitlines() == ["notes.txt"]
        assert run_git(repo, ["status", "--short"]) == ""

        # 3. Transition 2a: modify working tree only
        (repo / "notes.txt").write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
        wt_status = run_git(repo, ["status", "--short"])
        assert wt_status == " M notes.txt\n", f"Expected unstaged modification, got {wt_status!r}"

        # 4. Transition 2b: stage with git add notes.txt (index changes, HEAD/topic stay at B)
        run_git(repo, ["add", "notes.txt"])
        staged_status = run_git(repo, ["status", "--short"])
        assert staged_status == "M  notes.txt\n", f"Expected staged modification, got {staged_status!r}"
        assert run_git(repo, ["rev-parse", "HEAD"]).strip() == commit_b

        # 5. Transition 3: commit D (HEAD & topic advance to D, parent is B, main remains at C)
        run_git(repo, ["commit", "-m", "D: append gamma to notes.txt"])
        commit_d = run_git(repo, ["rev-parse", "HEAD"]).strip()
        assert commit_d != commit_b and commit_d != commit_c
        assert run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).strip() == "topic"
        assert run_git(repo, ["rev-parse", "topic"]).strip() == commit_d
        assert run_git(repo, ["rev-parse", "HEAD^"]).strip() == commit_b
        assert run_git(repo, ["rev-parse", "main"]).strip() == commit_c
        assert run_git(repo, ["rev-parse", "main^"]).strip() == commit_b
        assert run_git(repo, ["status", "--short"]) == ""
        assert (repo / "notes.txt").read_text(encoding="utf-8") == "alpha\nbeta\ngamma\n"

        report = {
            "task": "R31-T002",
            "tool_versions": {"git": git_version, "python": python_version},
            "inputs": {
                "initial_commits": ["A: notes.txt=alpha", "B: notes.txt=alpha+beta (topic)", "C: todo.txt=one (main)"],
                "operations": [
                    "git checkout topic",
                    "append 'gamma\\n' to notes.txt",
                    "git add notes.txt",
                    "git commit -m 'D: append gamma to notes.txt'",
                ],
            },
            "expected": {
                "after_checkout": {"HEAD": "topic", "commit": "B", "todo_exists": False},
                "after_modify": {"status": " M notes.txt"},
                "after_add": {"status": "M  notes.txt", "HEAD_commit": "B"},
                "after_commit": {"HEAD": "topic", "commit": "D", "D_parent": "B", "main_commit": "C", "clean": True},
            },
            "actual": {
                "commits": {"A": commit_a, "B": commit_b, "C": commit_c, "D": commit_d},
                "after_modify_status": wt_status.strip(),
                "after_add_status": staged_status.strip(),
                "final_HEAD": run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).strip(),
                "final_HEAD_parent": run_git(repo, ["rev-parse", "HEAD^"]).strip(),
                "final_main": run_git(repo, ["rev-parse", "main"]).strip(),
                "final_status_clean": True,
            },
            "passed": True,
        }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T002 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
