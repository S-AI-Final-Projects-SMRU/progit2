#!/usr/bin/env python3
"""Check script for R31-T008 (go-git.asc executable guide test)."""

import json
import pathlib
import subprocess
import sys


def main() -> int:
    work_dir = pathlib.Path(__file__).resolve().parent
    repo_root = work_dir.parents[1]
    guide_test = repo_root / "tests" / "guides" / "test_go_git.py"

    git_version = subprocess.run(["git", "--version"], text=True, capture_output=True, check=True).stdout.strip()
    python_version = sys.version.split()[0]

    # 1. Positive run: full guide check must pass and propagate any child failure
    ok_res = subprocess.run(
        [sys.executable, str(guide_test)],
        cwd=repo_root,
        text=True,
        capture_output=True,
        check=True,
    )
    assert "go-git guide check passed." in ok_res.stdout

    # 2. Negative run: omitting the decisive clone command must fail non-zero
    fail_res = subprocess.run(
        [sys.executable, str(guide_test), "--omit-clone"],
        cwd=repo_root,
        text=True,
        capture_output=True,
        check=False,
    )
    assert fail_res.returncode != 0, "Expected --omit-clone to fail with non-zero exit code"

    # Also import and capture structured state summary from run_guide_check
    sys.path.insert(0, str(guide_test.parent))
    import test_go_git

    state = test_go_git.run_guide_check(omit_clone=False)

    report = {
        "task": "R31-T008",
        "tool_versions": {"git": git_version, "python": python_version},
        "inputs": {
            "guide_test": "tests/guides/test_go_git.py",
            "remote": "local bare repository via file:// URL",
        },
        "expected": {
            "positive_exit_code": 0,
            "omit_clone_exit_nonzero": True,
            "history_count": 3,
            "head_ref": "refs/heads/main",
        },
        "actual": {
            "positive_exit_code": ok_res.returncode,
            "positive_stdout": ok_res.stdout.strip(),
            "omit_clone_returncode": fail_res.returncode,
            "state": state,
        },
        "passed": True,
    }

    out_file = work_dir / "results.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"R31-T008 check passed. Report written to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
