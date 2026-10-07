#!/usr/bin/env python3
"""Development helper CLI for SHADOWPROOF.

Cross-platform task runner supporting setup, demo-data, warm, run, test, verify-offline, and ai-smoke.
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent


def run_cmd(cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> int:
    resolved_env = os.environ.copy()
    if env:
        resolved_env.update(env)
    print(f"==> Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd or ROOT_DIR, env=resolved_env)
    return result.returncode


def cmd_setup(args: argparse.Namespace) -> int:
    """Setup environment and directories."""
    print("Setting up SHADOWPROOF environment...")
    dirs = [
        ROOT_DIR / "data",
        ROOT_DIR / "demo_data" / "cache",
        ROOT_DIR / "demo_data" / "caseA",
        ROOT_DIR / "demo_data" / "caseB",
        ROOT_DIR / "demo_data" / "caseC",
        ROOT_DIR / "demo_inputs" / "photos",
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
    
    # Check pip requirements
    req_file = ROOT_DIR / "requirements.txt"
    if req_file.exists():
        code = run_cmd([sys.executable, "-m", "pip", "install", "-r", str(req_file)])
        if code != 0:
            return code
    print("Setup completed successfully.")
    return 0


def cmd_demo_data(args: argparse.Namespace) -> int:
    """Generate demo cases, pool seed, and assert invariants."""
    script = ROOT_DIR / "scripts" / "make_demo_data.py"
    if not script.exists():
        print(f"Error: {script} does not exist yet.")
        return 1
    return run_cmd([sys.executable, str(script)])


def cmd_warm(args: argparse.Namespace) -> int:
    """Warm AI cache for demo files."""
    script = ROOT_DIR / "scripts" / "warm_cache.py"
    if not script.exists():
        print(f"Error: {script} does not exist yet.")
        return 1
    return run_cmd([sys.executable, str(script)])


def cmd_run(args: argparse.Namespace) -> int:
    """Run FastAPI server."""
    port = str(args.port or 8000)
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--app-dir",
        "backend",
        "--host",
        "0.0.0.0",
        "--port",
        port,
    ]
    if args.reload:
        cmd.append("--reload")
    return run_cmd(cmd)


def cmd_test(args: argparse.Namespace) -> int:
    """Run pytest test suite."""
    pytest_args = [sys.executable, "-m", "pytest", "backend/tests", "-q"]
    if args.extra:
        pytest_args.extend(args.extra)
    return run_cmd(pytest_args)


def cmd_verify_offline(args: argparse.Namespace) -> int:
    """Run offline verification tests."""
    test_path = "backend/tests/test_offline.py"
    env = {"OFFLINE_MODE": "true"}
    return run_cmd([sys.executable, "-m", "pytest", test_path, "-q"], env=env)


def cmd_ai_smoke(args: argparse.Namespace) -> int:
    """Run AI smoke test."""
    script = ROOT_DIR / "scripts" / "ai_smoke.py"
    if not script.exists():
        print(f"Error: {script} does not exist yet.")
        return 1
    cmd = [sys.executable, str(script)]
    if args.image:
        cmd.append(args.image)
    return run_cmd(cmd)


def main() -> None:
    parser = argparse.ArgumentParser(description="SHADOWPROOF Dev Helper")
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    # setup
    p_setup = subparsers.add_parser("setup", help="Initialize folders and install dependencies")
    p_setup.set_defaults(func=cmd_setup)

    # demo-data
    p_demo = subparsers.add_parser("demo-data", help="Generate synthetic demo data and assertions")
    p_demo.set_defaults(func=cmd_demo_data)

    # warm
    p_warm = subparsers.add_parser("warm", help="Warm AI cache for demo files")
    p_warm.set_defaults(func=cmd_warm)

    # run
    p_run = subparsers.add_parser("run", help="Run the backend FastAPI server")
    p_run.add_argument("--port", type=int, default=8000, help="Port to bind (default: 8000)")
    p_run.add_argument("--reload", action="store_true", help="Enable reload on file changes")
    p_run.set_defaults(func=cmd_run)

    # test
    p_test = subparsers.add_parser("test", help="Run tests")
    p_test.add_argument("extra", nargs="*", help="Extra arguments passed to pytest")
    p_test.set_defaults(func=cmd_test)

    # verify-offline
    p_offline = subparsers.add_parser("verify-offline", help="Run offline suite")
    p_offline.set_defaults(func=cmd_verify_offline)

    # ai-smoke
    p_smoke = subparsers.add_parser("ai-smoke", help="Run AI smoke test")
    p_smoke.add_argument("image", nargs="?", default=None, help="Optional image path to test")
    p_smoke.set_defaults(func=cmd_ai_smoke)

    parsed = parser.parse_args()
    code = parsed.func(parsed)
    sys.exit(code)


if __name__ == "__main__":
    main()
