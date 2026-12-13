#!/usr/bin/env python3
"""Check script for R31-T005 (stashing-cleaning.asc quoting and path handling)."""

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

        # Add file and directory with spaces, plus a file named 'topic' (matching branch 'topic')
        (repo / "release notes.txt").write_text("v1\n", encoding="utf-8")
        (repo / "sample data").mkdir()
        (repo / "sample data" / "draft.txt").write_text("raw\n", encoding="utf-8")
        (repo / "topic").write_text("file-v1\n", encoding="utf-8")
        run_git(repo, ["add", "release notes.txt", "sample data/draft.txt", "topic"])
        run_git(repo, ["commit", "-m", "D: track spaced paths and topic file"])

        # Modify notes.txt, spaced paths, and topic file
        (repo / "notes.txt").write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
        (repo / "release notes.txt").write_text("v1\nv2\n", encoding="utf-8")
        (repo / "sample data" / "draft.txt").write_text("raw\nclean\n", encoding="utf-8")

        # Stash only the spaced paths using -- separator
        run_git(repo, ["stash", "push", "-m", "save release notes and sample data", "--", "release notes.txt", "sample data"])

        status_after_stash = run_git(repo, ["status", "--short"]).stdout.strip()
        assert status_after_stash == "M notes.txt", f"Expected only notes.txt modified, got {status_after_stash!r}"
        assert (repo / "release notes.txt").read_text(encoding="utf-8") == "v1\n"
        assert (repo / "sample data" / "draft.txt").read_text(encoding="utf-8") == "raw\n"

        stash_list = run_git(repo, ["stash", "list"]).stdout.strip()
        assert "save release notes and sample data" in stash_list

        # 1. Unquoted split pathspec fails with exact pathspec error in stderr
        bad_res = run_git(repo, ["stash", "push", "--", "release", "notes.txt"], check=False)
        assert bad_res.returncode != 0, "Expected unquoted split pathspec to fail"
        assert "error: pathspec ':(prefix:0)release' did not match any file(s) known to git" in bad_res.stderr, (
            f"Unexpected stderr: {bad_res.stderr!r}"
        )

        # Pop stash and confirm spaced paths are restored
        run_git(repo, ["stash", "pop"])
        assert (repo / "release notes.txt").read_text(encoding="utf-8") == "v1\nv2\n"
        assert (repo / "sample data" / "draft.txt").read_text(encoding="utf-8") == "raw\nclean\n"

        # 2. Filename-vs-revision ambiguity: 'topic' is both a branch and a modified file
        (repo / "topic").write_text("file-v2\n", encoding="utf-8")
        diff_no_sep = run_git(repo, ["diff", "topic"], check=False)
        assert diff_no_sep.returncode != 0, "Expected git diff topic without -- to fail as ambiguous"
        assert "fatal: ambiguous argument 'topic': both revision and filename" in diff_no_sep.stderr, (
            f"Unexpected diff stderr: {diff_no_sep.stderr!r}"
        )

        diff_with_sep = run_git(repo, ["diff", "--", "topic"])
        assert "diff --git a/topic b/topic" in diff_with_sep.stdout

        run_git(repo, ["stash", "push", "--", "topic"])
        assert (repo / "topic").read_text(encoding="utf-8") == "file-v1\n"
        run_git(repo, ["stash", "pop"])
        assert (repo / "topic").read_text(encoding="utf-8") == "file-v2\n"

        # Also verify git stash push topic works without --
        run_git(repo, ["stash", "push", "topic"])
        assert (repo / "topic").read_text(encoding="utf-8") == "file-v1\n"
        run_git(repo, ["stash", "pop"])
        assert (repo / "topic").read_text(encoding="utf-8") == "file-v2\n"

        report = {
            "task": "R31-T005",
            "tool_versions": {"git": git_version, "python": python_version},
            "inputs": {
                "commits": {"A": commit_a, "B": commit_b, "C": commit_c},
                "spaced_paths": ["release notes.txt", "sample data/draft.txt"],
                "ambiguous_name": "topic",
            },
            "expected": {
                "status_after_stash": "M notes.txt",
                "unquoted_split_error": "error: pathspec ':(prefix:0)release' did not match any file(s) known to git",
                "ambiguous_diff_error": "fatal: ambiguous argument 'topic': both revision and filename",
                "restored_after_pop": True,
            },
            "actual": {
                "status_after_stash": status_after_stash,
                "stash_list": stash_list,
                "unquoted_split_stderr": bad_res.stderr.strip(),
                "diff_without_separator_stderr": diff_no_sep.stderr.strip(),
                "diff_with_separator_ok": diff_with_sep.returncode == 0,
                "release_notes_after_pop": (repo / "release notes.txt").read_text(encoding="utf-8"),
                "draft_after_pop": (repo / "sample data" / "draft.txt").read_text(encoding="utf-8"),
                "topic_after_pop": (repo / "topic").read_text(encoding="utf-8"),
            },
            "passed": True,
        }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T005 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
