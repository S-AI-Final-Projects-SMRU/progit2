#!/usr/bin/env python3
"""Isolated integration check for book/B-embedding-git/sections/go-git.asc."""

import argparse
import os
import pathlib
import subprocess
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


def run_guide_check(omit_clone: bool = False) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        seed = tmp_path / "seed"
        bare = tmp_path / "origin.git"
        clone_dir = tmp_path / "clone"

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

        if omit_clone:
            # Deliberately omit the decisive clone step into clone_dir
            clone_dir.mkdir()
        else:
            run_git(tmp_path, ["clone", bare.as_uri(), str(clone_dir)])

        # Inspect HEAD, commit object, and history in the cloned repository
        head_ref = run_git(clone_dir, ["symbolic-ref", "HEAD"]).strip()
        head_commit = run_git(clone_dir, ["rev-parse", "HEAD"]).strip()
        topic_commit = run_git(clone_dir, ["rev-parse", "origin/topic"]).strip()
        history = run_git(clone_dir, ["rev-list", "HEAD"]).strip().splitlines()

        assert head_ref == "refs/heads/main", f"Expected HEAD -> refs/heads/main, got {head_ref}"
        assert head_commit == commit_c, f"Expected HEAD at {commit_c}, got {head_commit}"
        assert topic_commit == commit_b, f"Expected origin/topic at {commit_b}, got {topic_commit}"
        assert history == [commit_c, commit_b, commit_a], f"Unexpected history: {history}"
        assert (clone_dir / "notes.txt").read_text(encoding="utf-8") == "alpha\nbeta\n"
        assert (clone_dir / "todo.txt").read_text(encoding="utf-8") == "one\n"

        return {
            "commits": {"A": commit_a, "B": commit_b, "C": commit_c},
            "head_ref": head_ref,
            "head_commit": head_commit,
            "topic_commit": topic_commit,
            "history_count": len(history),
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify go-git clone/HEAD/history guide workflow.")
    parser.add_argument("--omit-clone", action="store_true", help="Omit clone step to verify failure.")
    args = parser.parse_args()
    run_guide_check(omit_clone=args.omit_clone)
    print("go-git guide check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
