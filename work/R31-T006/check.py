#!/usr/bin/env python3
"""Check script for R31-T006 (attributes.asc comparison)."""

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
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    ).stdout


def init_fixture(repo: pathlib.Path) -> dict[str, str]:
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

    tree_c = run_git(repo, ["rev-parse", "HEAD^{tree}"]).strip()
    return {"A": commit_a, "B": commit_b, "C": commit_c, "tree_C": tree_c}


def main() -> int:
    work_dir = pathlib.Path(__file__).resolve().parent
    git_version = subprocess.run(["git", "--version"], text=True, capture_output=True, check=True).stdout.strip()
    python_version = sys.version.split()[0]

    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        repo_attr = pathlib.Path(d1)
        repo_stat = pathlib.Path(d2)

        fix_attr = init_fixture(repo_attr)
        fix_stat = init_fixture(repo_stat)

        # Equivalent starting fixtures
        assert fix_attr["tree_C"] == fix_stat["tree_C"], "Fixtures should have identical initial tree"

        # Approach 1: .gitattributes (notes.txt binary) + git diff
        (repo_attr / ".gitattributes").write_text("notes.txt binary\n", encoding="utf-8")
        run_git(repo_attr, ["add", ".gitattributes"])
        run_git(repo_attr, ["commit", "-m", "D: mark notes.txt binary"])
        commit_d = run_git(repo_attr, ["rev-parse", "HEAD"]).strip()
        tree_d = run_git(repo_attr, ["rev-parse", "HEAD^{tree}"]).strip()
        attr_files = run_git(repo_attr, ["ls-files"]).strip().splitlines()
        attr_diff = run_git(repo_attr, ["diff", "topic~1", "topic", "--", "notes.txt"])

        assert commit_d != fix_attr["C"], "Commit D should advance main"
        assert tree_d != fix_attr["tree_C"], "Adding .gitattributes changes the tree hash"
        assert ".gitattributes" in attr_files
        assert "Binary files a/notes.txt and b/notes.txt differ" in attr_diff

        # Approach 2: git diff --stat (no .gitattributes)
        stat_diff = run_git(repo_stat, ["diff", "--stat", "topic~1", "topic", "--", "notes.txt"])
        stat_files = run_git(repo_stat, ["ls-files"]).strip().splitlines()
        assert run_git(repo_stat, ["rev-parse", "HEAD"]).strip() == fix_stat["C"]
        assert run_git(repo_stat, ["rev-parse", "HEAD^{tree}"]).strip() == fix_stat["tree_C"]
        assert ".gitattributes" not in stat_files
        assert "notes.txt | 1 +" in stat_diff
        assert run_git(repo_stat, ["status", "--short"]) == ""

        report = {
            "task": "R31-T006",
            "tool_versions": {"git": git_version, "python": python_version},
            "inputs": {
                "initial_tree": fix_attr["tree_C"],
                "approach_1": ".gitattributes (notes.txt binary) + git diff",
                "approach_2": "git diff --stat",
            },
            "expected": {
                "attr_adds_file_to_index": True,
                "attr_changes_tree": True,
                "attr_diff_binary_msg": True,
                "stat_leaves_tree_unchanged": True,
                "stat_shows_summary": True,
            },
            "actual": {
                "attr_tree_after": tree_d,
                "attr_ls_files": attr_files,
                "attr_diff": attr_diff.strip(),
                "stat_tree_after": fix_stat["tree_C"],
                "stat_ls_files": stat_files,
                "stat_diff": stat_diff.strip(),
            },
            "passed": True,
        }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T006 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
