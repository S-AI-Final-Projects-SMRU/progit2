#!/usr/bin/env python3
"""Check script for R31-T003 (credentials.asc recovery exercise)."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile


def run_git(repo: pathlib.Path, args: list[str], stdin_text: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        input=stdin_text,
        text=True,
        capture_output=True,
        check=check,
    )


def main() -> int:
    work_dir = pathlib.Path(__file__).resolve().parent
    git_version = subprocess.run(["git", "--version"], text=True, capture_output=True, check=True).stdout.strip()
    python_version = sys.version.split()[0]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        repo = tmp_path / "repo"
        repo.mkdir()
        creds_file = tmp_path / ".my-credentials"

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

        tree_before = run_git(repo, ["rev-parse", "HEAD^{tree}"]).stdout.strip()

        # Reversible mistake: store wrong credential using local store helper
        helper_val = f"store --file {creds_file}"
        run_git(repo, ["config", "credential.helper", helper_val])
        approve_input = "protocol=https\nhost=example.invalid\nusername=student\npassword=wrong-pass\n\n"
        run_git(repo, ["credential", "approve"], stdin_text=approve_input)

        query_input = "protocol=https\nhost=example.invalid\nusername=student\n\n"
        stored_get = run_git(repo, ["credential-store", "--file", str(creds_file), "get"], stdin_text=query_input).stdout
        assert "password=wrong-pass" in stored_get, f"Expected stored password, got: {stored_get!r}"

        # Recovery: erase stored credential and unset helper config
        run_git(repo, ["credential", "reject"], stdin_text=query_input)
        after_reject = run_git(repo, ["credential-store", "--file", str(creds_file), "get"], stdin_text=query_input).stdout
        assert after_reject.strip() == "", f"Expected empty store lookup after reject, got: {after_reject!r}"

        run_git(repo, ["config", "--unset", "credential.helper"])
        cfg_check = run_git(repo, ["config", "--get", "credential.helper"], check=False)
        assert cfg_check.returncode != 0, f"Expected credential.helper to be unset, got: {cfg_check.stdout!r}"

        # Verify repository tree and refs match recovery point
        tree_after = run_git(repo, ["rev-parse", "HEAD^{tree}"]).stdout.strip()
        assert tree_after == tree_before, f"Tree hash mismatch: {tree_after} != {tree_before}"
        assert run_git(repo, ["rev-parse", "main"]).stdout.strip() == commit_c
        assert run_git(repo, ["rev-parse", "topic"]).stdout.strip() == commit_b
        assert (repo / "notes.txt").read_text(encoding="utf-8") == "alpha\nbeta\n"
        assert (repo / "todo.txt").read_text(encoding="utf-8") == "one\n"
        assert run_git(repo, ["status", "--short"]).stdout == ""

        report = {
            "task": "R31-T003",
            "tool_versions": {"git": git_version, "python": python_version},
            "inputs": {
                "commits": {"A": commit_a, "B": commit_b, "C": commit_c},
                "helper": "store --file <temp>/.my-credentials",
                "recovery": ["git credential reject", "git config --unset credential.helper"],
            },
            "expected": {
                "tree_matches": True,
                "stored_before_reject": True,
                "empty_after_reject": True,
                "helper_unset": True,
            },
            "actual": {
                "tree_before": tree_before,
                "tree_after": tree_after,
                "after_reject_output": after_reject.strip(),
                "helper_get_returncode": cfg_check.returncode,
            },
            "passed": True,
        }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T003 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
