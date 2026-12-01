#!/usr/bin/env python3
"""Verification script for R31-T001 (environment.asc reproducible example)."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile


def run_git(repo: pathlib.Path, args: list[str], extra_env: dict[str, str] | None = None) -> str:
    env = os.environ.copy()
    # Isolate from user/system gitconfig for full reproducibility
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    if extra_env:
        env.update(extra_env)
    res = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    return res.stdout


def setup_and_verify(repo: pathlib.Path) -> dict:
    run_git(repo, ["init", "-b", "main"])
    run_git(repo, ["config", "user.name", "Course Student"])
    run_git(repo, ["config", "user.email", "student@example.invalid"])

    # Commit A: create notes.txt with "alpha\n"
    (repo / "notes.txt").write_text("alpha\n", encoding="utf-8")
    run_git(repo, ["add", "notes.txt"])
    run_git(repo, ["commit", "-m", "A: create notes.txt"])
    commit_a = run_git(repo, ["rev-parse", "HEAD"]).strip()

    # Commit B: append "beta\n" and create branch topic at B
    (repo / "notes.txt").write_text("alpha\nbeta\n", encoding="utf-8")
    run_git(repo, ["add", "notes.txt"])
    run_git(repo, ["commit", "-m", "B: append beta to notes.txt"])
    commit_b = run_git(repo, ["rev-parse", "HEAD"]).strip()
    run_git(repo, ["branch", "topic"])

    # Commit C: add todo.txt with "one\n"
    (repo / "todo.txt").write_text("one\n", encoding="utf-8")
    run_git(repo, ["add", "todo.txt"])
    run_git(repo, ["commit", "-m", "C: add todo.txt"])
    commit_c = run_git(repo, ["rev-parse", "HEAD"]).strip()

    # Verify refs
    main_ref = run_git(repo, ["rev-parse", "refs/heads/main"]).strip()
    topic_ref = run_git(repo, ["rev-parse", "refs/heads/topic"]).strip()
    assert main_ref == commit_c, f"Expected main at {commit_c}, got {main_ref}"
    assert topic_ref == commit_b, f"Expected topic at {commit_b}, got {topic_ref}"
    assert run_git(repo, ["rev-parse", "topic~1"]).strip() == commit_a

    # Verify file contents & index state
    notes_content = (repo / "notes.txt").read_text(encoding="utf-8")
    todo_content = (repo / "todo.txt").read_text(encoding="utf-8")
    assert notes_content == "alpha\nbeta\n", f"Unexpected notes.txt: {notes_content!r}"
    assert todo_content == "one\n", f"Unexpected todo.txt: {todo_content!r}"

    status_out = run_git(repo, ["status", "--short"])
    assert status_out == "", f"Expected clean working tree/index, got: {status_out!r}"

    ls_files_out = run_git(repo, ["ls-files", "-s"]).strip().splitlines()
    assert len(ls_files_out) == 2, f"Expected 2 tracked files in index, got {ls_files_out}"

    # Verify default diff vs GIT_DIFF_OPTS=-u0 diff
    default_diff = run_git(repo, ["diff", "topic~1", "topic"])
    u0_diff = run_git(repo, ["diff", "topic~1", "topic"], extra_env={"GIT_DIFF_OPTS": "-u0"})

    assert "@@ -1 +1,2 @@\n alpha\n+beta\n" in default_diff, f"Unexpected default diff:\n{default_diff}"
    assert "@@ -1,0 +2 @@ alpha\n+beta\n" in u0_diff, f"Unexpected GIT_DIFF_OPTS=-u0 diff:\n{u0_diff}"
    assert "\n alpha\n" not in u0_diff, "GIT_DIFF_OPTS=-u0 should omit context line ' alpha'"

    log_out = run_git(repo, ["log", "--format=%s (%D)", "--all"])

    return {
        "commits": {"A": commit_a, "B": commit_b, "C": commit_c},
        "refs": {"main": main_ref, "topic": topic_ref},
        "files": {"notes.txt": notes_content, "todo.txt": todo_content},
        "index": ls_files_out,
        "status_clean": status_out == "",
        "log": log_out.strip().splitlines(),
        "default_diff": default_diff,
        "u0_diff": u0_diff,
    }


def main() -> int:
    work_dir = pathlib.Path(__file__).resolve().parent
    git_version = subprocess.run(["git", "--version"], text=True, capture_output=True, check=True).stdout.strip()
    python_version = sys.version.split()[0]

    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        run1 = setup_and_verify(pathlib.Path(d1))
        run2 = setup_and_verify(pathlib.Path(d2))

    # Reproducibility check across two independent temporary directories
    assert run1["files"] == run2["files"], "File contents differ between runs"
    assert run1["index"] == run2["index"], "Index state differs between runs"
    assert run1["default_diff"] == run2["default_diff"], "Default diff differs between runs"
    assert run1["u0_diff"] == run2["u0_diff"], "GIT_DIFF_OPTS=-u0 diff differs between runs"
    assert run1["log"] == run2["log"], "Commit graph/decorations differ between runs"

    report = {
        "task": "R31-T001",
        "tool_versions": {
            "git": git_version,
            "python": python_version,
        },
        "inputs": {
            "branch": "main",
            "author": "Course Student <student@example.invalid>",
            "commits": [
                "A: create notes.txt with 'alpha\\n'",
                "B: append 'beta\\n' to notes.txt; create branch topic at B",
                "C: add todo.txt with 'one\\n'",
            ],
            "command": "GIT_DIFF_OPTS=-u0 git diff topic~1 topic",
        },
        "expected": {
            "main_at": "C",
            "topic_at": "B",
            "status_clean": True,
            "default_diff_hunk": "@@ -1 +1,2 @@\n alpha\n+beta\n",
            "u0_diff_hunk": "@@ -1,0 +2 @@ alpha\n+beta\n",
        },
        "actual_run1": run1,
        "actual_run2_matches_run1": True,
        "passed": True,
    }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T001 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
