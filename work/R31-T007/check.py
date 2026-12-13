#!/usr/bin/env python3
"""Check script for R31-T007 (advanced-merging.asc failure diagnosis)."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile


def run_git(repo: pathlib.Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        check=check,
    )


def main() -> int:
    work_dir = pathlib.Path(__file__).resolve().parent
    git_version = subprocess.run(["git", "--version"], text=True, capture_output=True, check=True).stdout.strip()
    python_version = sys.version.split()[0]

    with tempfile.TemporaryDirectory() as tmp:
        repo = pathlib.Path(tmp)

        run_git(repo, ["init", "-b", "main"])
        run_git(repo, ["config", "user.name", "Course Student"])
        run_git(repo, ["config", "user.email", "student@example.invalid"])

        (repo / "notes.txt").write_text("alpha\n", encoding="utf-8")
        run_git(repo, ["add", "notes.txt"])
        run_git(repo, ["commit", "-m", "A: create notes.txt"])
        commit_a = run_git(repo, ["rev-parse", "HEAD"]).stdout.strip()

        (repo / "notes.txt").write_text("alpha\nbeta\n", encoding="utf-8")
        run_git(repo, ["add", "notes.txt"])
        run_git(repo, ["commit", "-m", "B: append beta to notes.txt"])
        commit_b = run_git(repo, ["rev-parse", "HEAD"]).stdout.strip()
        run_git(repo, ["branch", "topic"])

        (repo / "todo.txt").write_text("one\n", encoding="utf-8")
        run_git(repo, ["add", "todo.txt"])
        run_git(repo, ["commit", "-m", "C: add todo.txt"])
        commit_c = run_git(repo, ["rev-parse", "HEAD"]).stdout.strip()

        # Violated precondition: checkout -b on an existing branch name ('topic')
        bad_res = run_git(repo, ["checkout", "-b", "topic"], check=False)
        assert bad_res.returncode != 0, "Expected git checkout -b topic to fail"
        assert "already exists" in bad_res.stderr.lower(), f"Unexpected stderr: {bad_res.stderr!r}"
        assert run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip() == "main"
        assert run_git(repo, ["rev-parse", "HEAD"]).stdout.strip() == commit_c

        # Alternative 1: switch to the existing 'topic' branch, then return to 'main'
        run_git(repo, ["checkout", "topic"])
        assert run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip() == "topic"
        assert run_git(repo, ["rev-parse", "HEAD"]).stdout.strip() == commit_b
        run_git(repo, ["checkout", "main"])

        # Alternative 2: use an unused branch name ('whitespace'), edit tracked file, commit -am, diff -b
        run_git(repo, ["checkout", "-b", "whitespace"])
        (repo / "notes.txt").write_bytes(b"alpha\r\nbeta\r\n")
        run_git(repo, ["commit", "-am", "Convert notes.txt to DOS"])
        commit_ws = run_git(repo, ["rev-parse", "HEAD"]).stdout.strip()

        raw_diff = run_git(repo, ["diff", "HEAD^", "HEAD"]).stdout
        ignored_ws_diff = run_git(repo, ["diff", "-b", "HEAD^", "HEAD"]).stdout

        assert raw_diff != "", "Expected raw diff to show CRLF line-ending change"
        assert ignored_ws_diff == "", f"Expected git diff -b to ignore whitespace change, got:\n{ignored_ws_diff}"
        assert run_git(repo, ["rev-parse", "main"]).stdout.strip() == commit_c
        assert run_git(repo, ["rev-parse", "topic"]).stdout.strip() == commit_b
        assert run_git(repo, ["rev-parse", "whitespace"]).stdout.strip() == commit_ws

        report = {
            "task": "R31-T007",
            "tool_versions": {"git": git_version, "python": python_version},
            "inputs": {
                "commits": {"A": commit_a, "B": commit_b, "C": commit_c},
                "bad_command": "git checkout -b topic",
                "repaired_commands": [
                    "git checkout -b whitespace",
                    "write CRLF to notes.txt",
                    "git commit -am 'Convert notes.txt to DOS'",
                    "git diff -b HEAD^ HEAD",
                ],
            },
            "expected": {
                "bad_exit_nonzero": True,
                "head_unchanged_after_bad": "main",
                "repaired_diff_b_empty": True,
                "main_and_topic_fixed": True,
            },
            "actual": {
                "bad_returncode": bad_res.returncode,
                "bad_stderr": bad_res.stderr.strip(),
                "whitespace_commit": commit_ws,
                "raw_diff_nonempty": raw_diff != "",
                "diff_b_output": ignored_ws_diff,
                "main_after": run_git(repo, ["rev-parse", "main"]).stdout.strip(),
                "topic_after": run_git(repo, ["rev-parse", "topic"]).stdout.strip(),
            },
            "passed": True,
        }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T007 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
