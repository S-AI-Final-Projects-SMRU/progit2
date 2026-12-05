#!/usr/bin/env python3
"""Check script for R31-T004 (powershell.asc branch and remote behavior)."""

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
        remote = tmp_path / "remote.git"
        repo = tmp_path / "repo"

        run_git(tmp_path, ["init", "--bare", str(remote)])
        run_git(tmp_path, ["init", "-b", "main", str(repo)])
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

        remote_url = remote.as_uri()
        run_git(repo, ["remote", "add", "origin", remote_url])
        run_git(repo, ["push", "-u", "origin", "main"])
        run_git(repo, ["push", "-u", "origin", "topic"])

        # Switch to topic, commit D, push topic to origin
        run_git(repo, ["checkout", "topic"])
        (repo / "notes.txt").write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
        run_git(repo, ["add", "notes.txt"])
        run_git(repo, ["commit", "-m", "D: update notes on topic"])
        commit_d = run_git(repo, ["rev-parse", "HEAD"]).strip()
        run_git(repo, ["push", "-u", "origin", "topic"])

        head_ref = run_git(repo, ["symbolic-ref", "HEAD"]).strip()
        local_topic = run_git(repo, ["rev-parse", "refs/heads/topic"]).strip()
        remote_topic = run_git(repo, ["rev-parse", "refs/remotes/origin/topic"]).strip()
        local_main = run_git(repo, ["rev-parse", "refs/heads/main"]).strip()
        remote_main = run_git(repo, ["rev-parse", "refs/remotes/origin/main"]).strip()
        status_sb = run_git(repo, ["status", "-sb"]).strip()

        assert head_ref == "refs/heads/topic", f"Expected HEAD on topic, got {head_ref}"
        assert local_topic == commit_d, f"Expected refs/heads/topic at {commit_d}, got {local_topic}"
        assert remote_topic == commit_d, f"Expected refs/remotes/origin/topic at {commit_d}, got {remote_topic}"
        assert local_main == commit_c, f"Expected refs/heads/main fixed at {commit_c}, got {local_main}"
        assert remote_main == commit_c, f"Expected refs/remotes/origin/main fixed at {commit_c}, got {remote_main}"
        assert run_git(repo, ["rev-parse", "topic^"]).strip() == commit_b
        assert status_sb.startswith("## topic...origin/topic"), f"Unexpected status -sb: {status_sb}"

        report = {
            "task": "R31-T004",
            "tool_versions": {"git": git_version, "python": python_version},
            "inputs": {
                "remote": "local bare repository via file:// URL",
                "commits": {"A": commit_a, "B": commit_b, "C": commit_c, "D": commit_d},
            },
            "expected": {
                "head_ref": "refs/heads/topic",
                "topic_at": "D",
                "origin_topic_at": "D",
                "main_fixed_at": "C",
                "origin_main_fixed_at": "C",
            },
            "actual": {
                "head_ref": head_ref,
                "refs/heads/topic": local_topic,
                "refs/remotes/origin/topic": remote_topic,
                "refs/heads/main": local_main,
                "refs/remotes/origin/main": remote_main,
                "status_sb": status_sb,
            },
            "passed": True,
        }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T004 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
