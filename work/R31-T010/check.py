#!/usr/bin/env python3
"""Check script for R31-T010 (client-p4.asc clone and branch -a exercise)."""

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
        seed = tmp_path / "seed"
        bare = tmp_path / "origin.git"
        clone_dir = tmp_path / "work"

        # Seed repository: branch main, commits A, B, C, branch topic at B
        run_git(tmp_path, ["init", "-b", "main", str(seed)])
        run_git(seed, ["config", "user.name", "Course Student"])
        run_git(seed, ["config", "user.email", "student@example.invalid"])

        (seed / "notes.txt").write_text("alpha\n", encoding="utf-8")
        run_git(seed, ["add", "notes.txt"])
        run_git(seed, ["commit", "-m", "A: create notes.txt"])
        commit_a = run_git(seed, ["rev-parse", "HEAD"]).strip()

        (seed / "notes.txt").write_text("alpha\nbeta\n", encoding="utf-8")
        run_git(seed, ["add", "notes.txt"])
        run_git(seed, ["commit", "-m", "B: append beta to notes.txt"])
        commit_b = run_git(seed, ["rev-parse", "HEAD"]).strip()
        run_git(seed, ["branch", "topic"])

        (seed / "todo.txt").write_text("one\n", encoding="utf-8")
        run_git(seed, ["add", "todo.txt"])
        run_git(seed, ["commit", "-m", "C: add todo.txt"])
        commit_c = run_git(seed, ["rev-parse", "HEAD"]).strip()

        # Bare local remote accessed via file:// URL
        run_git(tmp_path, ["clone", "--bare", str(seed), str(bare)])

        # Execute predicted commands: git clone + git branch -a
        run_git(tmp_path, ["clone", bare.as_uri(), str(clone_dir)])
        branch_a_out = run_git(clone_dir, ["branch", "-a"])

        # Verify ref, index, and worktree predictions
        head_ref = run_git(clone_dir, ["symbolic-ref", "HEAD"]).strip()
        local_main = run_git(clone_dir, ["rev-parse", "refs/heads/main"]).strip()
        remote_main = run_git(clone_dir, ["rev-parse", "refs/remotes/origin/main"]).strip()
        remote_topic = run_git(clone_dir, ["rev-parse", "refs/remotes/origin/topic"]).strip()
        local_branches = run_git(clone_dir, ["for-each-ref", "--format=%(refname)", "refs/heads/"]).strip().splitlines()
        index_files = run_git(clone_dir, ["ls-files"]).strip().splitlines()
        status_out = run_git(clone_dir, ["status", "--short"])

        assert head_ref == "refs/heads/main"
        assert local_main == commit_c
        assert remote_main == commit_c
        assert remote_topic == commit_b
        assert local_branches == ["refs/heads/main"], f"Expected only refs/heads/main locally, got {local_branches}"
        assert set(index_files) == {"notes.txt", "todo.txt"}
        assert (clone_dir / "notes.txt").read_text(encoding="utf-8") == "alpha\nbeta\n"
        assert (clone_dir / "todo.txt").read_text(encoding="utf-8") == "one\n"
        assert status_out == ""
        assert "* main" in branch_a_out
        assert "remotes/origin/main" in branch_a_out
        assert "remotes/origin/topic" in branch_a_out

        report = {
            "task": "R31-T010",
            "tool_versions": {"git": git_version, "python": python_version},
            "inputs": {
                "commits": {"A": commit_a, "B": commit_b, "C": commit_c},
                "remote_url": "file://<temp>/origin.git",
                "commands": ["git clone <url> work", "git branch -a"],
            },
            "expected": {
                "head_ref": "refs/heads/main",
                "local_branches": ["refs/heads/main"],
                "origin_main_at": "C",
                "origin_topic_at": "B",
                "index_files": ["notes.txt", "todo.txt"],
                "status_clean": True,
            },
            "actual": {
                "head_ref": head_ref,
                "local_branches": local_branches,
                "refs/heads/main": local_main,
                "refs/remotes/origin/main": remote_main,
                "refs/remotes/origin/topic": remote_topic,
                "branch_a_output": branch_a_out.strip().splitlines(),
                "index_files": index_files,
                "status_clean": status_out == "",
            },
            "passed": True,
        }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T010 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
