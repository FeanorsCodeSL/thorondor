#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1]
RUNNER = ROOT / "tools" / "mcp-conformance" / "node_modules" / ".bin" / "conformance"
SERVER = ROOT / "scripts" / "mcp_conformance_server.py"

sys.path.insert(0, str(ROOT))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the pinned Thorondor MCP conformance profile")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--readiness-timeout", type=float, default=20)
    parser.add_argument("--runner-timeout", type=float, default=60)
    parser.add_argument("--scenario", action="append")
    return parser.parse_args()


def _free_port() -> int:
    import socket

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_ready(process: subprocess.Popen[bytes], url: str, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"conformance server exited with status {process.returncode}")
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=0.5) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.1)
    raise TimeoutError(f"conformance server did not become ready within {timeout}s")


def _terminate(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def _scenario_result_directories(output_dir: Path, scenario: str) -> list[Path]:
    return sorted(
        path.parent
        for path in output_dir.glob(f"server-{scenario}-*/checks.json")
    )


def _selected_scenarios(profile: Mapping[str, Any], requested: list[str] | None) -> list[str]:
    scenarios = requested or [entry["id"] for entry in profile["required_scenarios"]]
    if len(scenarios) != len(set(scenarios)):
        raise SystemExit("scenario ids must be unique")
    valid_scenarios = {entry["id"] for entry in profile["required_scenarios"]}
    unknown_scenarios = set(scenarios) - valid_scenarios
    if unknown_scenarios:
        raise SystemExit(
            "unknown required scenario ids: " + ", ".join(sorted(unknown_scenarios))
        )
    return scenarios


@contextmanager
def _running_server(
    command: Sequence[str],
    environment: Mapping[str, str],
    log_path: Path,
    url: str,
    readiness_timeout: float,
) -> Iterator[None]:
    with log_path.open("w", encoding="utf-8") as server_log:
        server = subprocess.Popen(
            command,
            cwd=ROOT,
            env=environment,
            stdout=server_log,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_for_ready(server, url, readiness_timeout)
            yield
        finally:
            _terminate(server)


def _run_scenario(
    scenario: str, url: str, protocol_version: str, output_dir: Path, timeout: float
) -> dict[str, object]:
    log_path = output_dir / f"runner-{scenario}.log"
    command = [
        str(RUNNER),
        "server",
        "--url",
        url,
        "--scenario",
        scenario,
        "--spec-version",
        protocol_version,
        "--output-dir",
        str(output_dir),
    ]
    outcome: dict[str, object]
    try:
        with log_path.open("w", encoding="utf-8") as runner_log:
            completed = subprocess.run(
                command,
                cwd=ROOT,
                stdout=runner_log,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                check=False,
            )
        outcome = {"returncode": completed.returncode}
    except subprocess.TimeoutExpired:
        outcome = {"returncode": None, "timed_out": True}
    return {
        "scenario": scenario,
        "command": command,
        **outcome,
        "log": str(log_path),
        "result_directories": [
            str(path.relative_to(output_dir))
            for path in _scenario_result_directories(output_dir, scenario)
        ],
    }


def _evaluate(output_dir: Path, manifest_path: Path, environment: Mapping[str, str]) -> int:
    evaluation_command = [
        sys.executable,
        str(ROOT / "scripts" / "evaluate_mcp_conformance.py"),
        str(output_dir),
        "--manifest",
        str(manifest_path),
    ]
    evaluation_path = output_dir / "evaluation.json"
    with evaluation_path.open("w", encoding="utf-8") as evaluation_log:
        evaluation = subprocess.run(
            evaluation_command,
            cwd=ROOT,
            env=environment,
            stdout=evaluation_log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    return evaluation.returncode


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if any(args.output_dir.iterdir()):
        raise SystemExit(f"output directory must be empty: {args.output_dir}")
    output_dir = args.output_dir.resolve()
    from orchestrator.mcp_conformance_profile import load_profile

    profile = load_profile()
    scenarios = _selected_scenarios(profile, args.scenario)
    if not RUNNER.is_file():
        raise FileNotFoundError(f"pinned conformance runner is missing: {RUNNER}")

    port = _free_port()
    url = f"http://127.0.0.1:{port}/mcp"
    server_command = [
        sys.executable,
        str(SERVER),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join((str(ROOT), environment.get("PYTHONPATH", "")))
    with _running_server(
        server_command,
        environment,
        output_dir / "server.log",
        url.removesuffix("/mcp"),
        args.readiness_timeout,
    ):
        results = [
            _run_scenario(
                scenario, url, profile["protocol_version"], output_dir, args.runner_timeout
            )
            for scenario in scenarios
        ]

    manifest = {
        "claim": profile["claim"],
        "protocol_version": profile["protocol_version"],
        "server_url": url,
        "server_command": server_command,
        "output_dir": str(output_dir),
        "scenarios": results,
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return _evaluate(output_dir, manifest_path, environment)


if __name__ == "__main__":
    raise SystemExit(main())
