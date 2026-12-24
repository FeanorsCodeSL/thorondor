from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _find_bash() -> str | None:
    if os.name == "nt":
        for candidate in (
            Path(r"C:\Program Files\Git\bin\bash.exe"),
            Path(r"C:\Program Files\Git\usr\bin\bash.exe"),
        ):
            if candidate.is_file():
                return str(candidate)
    return shutil.which("bash")


def _find_pwsh() -> str | None:
    return shutil.which("pwsh")


BASH = _find_bash()
PWSH = _find_pwsh()


class _StubServer:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self.responses = list(responses)
        self.requests: list[dict[str, Any]] = []
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/health":
                    body = json.dumps({"status": "ok"}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length) if length else b"{}"
                parent.requests.append(json.loads(raw.decode("utf-8")))
                payload = (
                    parent.responses.pop(0)
                    if len(parent.responses) > 1
                    else parent.responses[0]
                )
                body = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def __enter__(self) -> _StubServer:
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


def _smoke_payload(
    *,
    chunks_produced: int,
    chunks_sent_to_reranker: int,
    text: str = "J. Robert Oppenheimer was born in New York.",
) -> dict[str, Any]:
    return {
        "passages": [{"text": text}],
        "citations": [{"title": "Oppenheimer", "url": "https://example.test/oppenheimer"}],
        "stats": {
            "reranked": True,
            "tokens_returned": 25,
            "chunks_produced": chunks_produced,
            "chunks_sent_to_reranker": chunks_sent_to_reranker,
            "url_diagnostics": [{"url": "https://example.test/oppenheimer", "selected": True}],
        },
    }


def _prepare_workspace(tmp_path: Path) -> tuple[Path, Path, Path]:
    workspace = tmp_path / "repo"
    scripts_dir = workspace / "scripts"
    scripts_dir.mkdir(parents=True)
    for name in (
        "smoke.sh",
        "smoke.ps1",
        "deploy.sh",
        "deploy.ps1",
        "deploy-llamacpp.sh",
        "deploy-llamacpp.ps1",
    ):
        target = scripts_dir / name
        shutil.copyfile(ROOT / "scripts" / name, target)
        if name.endswith(".sh"):
            target.chmod(0o755)
    for env_name in (".env.example", ".env.llamacpp.example"):
        shutil.copyfile(ROOT / env_name, workspace / env_name)

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    log_file = tmp_path / "commands.log"
    _write_fake_tool(
        fake_bin,
        "docker",
        log_file,
        fail_match_env="FAKE_DOCKER_FAIL_ON",
    )
    _write_fake_tool(
        fake_bin,
        "thorondor",
        log_file,
        create_models_env="FAKE_THORONDOR_CREATE_MODELS",
    )
    return workspace, fake_bin, log_file


def _write_fake_tool(
    fake_bin: Path,
    name: str,
    log_file: Path,
    *,
    fail_match_env: str = "",
    create_models_env: str = "",
) -> None:
    helper = fake_bin / f"_{name}_shim.py"
    helper.write_text(
        "\n".join(
            [
                "import os",
                "import sys",
                "from pathlib import Path",
                f"log_path = Path({str(log_file)!r})",
                f"line = {name!r} + ' ' + ' '.join(sys.argv[1:])",
                "with log_path.open('a', encoding='utf-8') as handle:",
                "    handle.write(line + '\\n')",
                f"fail_token = os.environ.get({fail_match_env!r}, '') if {bool(fail_match_env)!r} else ''",
                "if fail_token and fail_token in line:",
                "    print(f'simulated failure for {fail_token}', file=sys.stderr)",
                "    raise SystemExit(17)",
                f"if {bool(create_models_env)!r} and os.environ.get({create_models_env!r}) == '1':",
                "    models_dir = Path.cwd() / 'models'",
                "    models_dir.mkdir(parents=True, exist_ok=True)",
                "    (models_dir / 'bge-m3.gguf').write_bytes(b'gguf')",
                "    (models_dir / 'bge-reranker-v2-m3.gguf').write_bytes(b'gguf')",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    posix_shim = fake_bin / name
    posix_shim.write_text(
        f'#!/usr/bin/env bash\nexec "{Path(sys.executable).as_posix()}" "{helper.as_posix()}" "$@"\n',
        encoding="utf-8",
        newline="\n",
    )
    posix_shim.chmod(0o755)
    if os.name == "nt":
        cmd_shim = fake_bin / f"{name}.cmd"
        cmd_shim.write_text(
            f'@echo off\r\n"{sys.executable}" "{helper}" %*\r\nexit /b %ERRORLEVEL%\r\n',
            encoding="utf-8",
        )


def _command_env(fake_bin: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = f"{fake_bin}{os.pathsep}{Path(sys.executable).parent}{os.pathsep}{env.get('PATH', '')}"
    env["PYTHON"] = sys.executable
    for key in ("PROFILE", "HEALTH_URL", "SEARCH_URL", "INVESTIGATION", "SKIP_SMOKE", "COMPOSE_FILE", "ENV_FILE"):
        env.pop(key, None)
    if extra:
        env.update(extra)
    return env


def _run_smoke(
    shell_kind: str,
    workspace: Path,
    fake_bin: Path,
    *,
    health_url: str,
    search_url: str,
    investigation: bool = True,
    extra_env: dict[str, str] | None = None,
    extra_args: list[str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = _command_env(fake_bin, extra_env)
    if shell_kind == "bash":
        if BASH is None:
            pytest.skip("bash is not available")
        cmd = [
            BASH,
            str(workspace / "scripts" / "smoke.sh"),
            "--health-url",
            health_url,
            "--search-url",
            search_url,
        ]
        if investigation:
            cmd.append("--investigation")
        if extra_args:
            cmd.extend(extra_args)
    else:
        if PWSH is None:
            pytest.skip("pwsh is not available")
        cmd = [
            PWSH,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(workspace / "scripts" / "smoke.ps1"),
            "-HealthUrl",
            health_url,
            "-SearchUrl",
            search_url,
        ]
        if investigation:
            cmd.append("-Investigation")
        if extra_args:
            cmd.extend(extra_args)
    return subprocess.run(
        cmd,
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.mark.parametrize("shell_kind", ["bash", "pwsh"])
@pytest.mark.parametrize(
    ("chunks_produced", "chunks_sent", "expect_ok"),
    [
        (49, 49, True),
        (50, 50, True),
        (51, 51, False),
        (51, 50, True),
    ],
)
def test_smoke_scripts_enforce_strict_greater_than_50_prefilter_boundary(
    tmp_path: Path,
    shell_kind: str,
    chunks_produced: int,
    chunks_sent: int,
    expect_ok: bool,
) -> None:
    workspace, fake_bin, _ = _prepare_workspace(tmp_path)
    responses = [
        _smoke_payload(chunks_produced=10, chunks_sent_to_reranker=10),
        _smoke_payload(chunks_produced=chunks_produced, chunks_sent_to_reranker=chunks_sent),
    ]

    with _StubServer(responses) as server:
        result = _run_smoke(
            shell_kind,
            workspace,
            fake_bin,
            health_url=f"{server.base_url}/health",
            search_url=f"{server.base_url}/v1/search",
            investigation=True,
        )

    if expect_ok:
        assert result.returncode == 0, result.stdout + result.stderr
    else:
        assert result.returncode != 0, result.stdout + result.stderr
        assert "prefilter" in (result.stdout + result.stderr).lower()


@pytest.mark.parametrize("shell_kind", ["bash", "pwsh"])
def test_smoke_scripts_default_to_llamacpp_and_allow_explicit_byo_and_propagate_docker_failure(
    tmp_path: Path,
    shell_kind: str,
) -> None:
    workspace, fake_bin, log_file = _prepare_workspace(tmp_path)
    payload = _smoke_payload(
        chunks_produced=20,
        chunks_sent_to_reranker=20,
        text="EU AI Act timeline milestones in 2025.",
    )

    with _StubServer([payload]) as server:
        default_res = _run_smoke(
            shell_kind,
            workspace,
            fake_bin,
            health_url=f"{server.base_url}/health",
            search_url=f"{server.base_url}/v1/search",
            investigation=False,
        )
        assert default_res.returncode == 0, default_res.stdout + default_res.stderr

        byo_args = ["--profile", ""] if shell_kind == "bash" else ["-Profile", ""]
        byo_res = _run_smoke(
            shell_kind,
            workspace,
            fake_bin,
            health_url=f"{server.base_url}/health",
            search_url=f"{server.base_url}/v1/search",
            investigation=False,
            extra_args=byo_args,
        )
        assert byo_res.returncode == 0, byo_res.stdout + byo_res.stderr

        fail_res = _run_smoke(
            shell_kind,
            workspace,
            fake_bin,
            health_url=f"{server.base_url}/health",
            search_url=f"{server.base_url}/v1/search",
            investigation=False,
            extra_env={"FAKE_DOCKER_FAIL_ON": "up -d"},
        )
        assert fail_res.returncode != 0

    calls = log_file.read_text(encoding="utf-8").splitlines()
    assert (
        "docker compose --env-file .env --env-file .env.llamacpp "
        "-f docker-compose.yml -f docker-compose.llamacpp.yml --profile llamacpp-models up -d"
    ) == calls[0]
    assert "docker compose --env-file .env -f docker-compose.yml up -d" == calls[1]


@pytest.mark.parametrize("shell_kind", ["bash", "pwsh"])
def test_deploy_llamacpp_downloads_into_active_checkout_and_forwards_to_smoke(
    tmp_path: Path,
    shell_kind: str,
) -> None:
    workspace, fake_bin, log_file = _prepare_workspace(tmp_path)
    payload = _smoke_payload(
        chunks_produced=12,
        chunks_sent_to_reranker=12,
        text="EU AI Act timeline milestones in 2025.",
    )
    env = _command_env(fake_bin, {"FAKE_THORONDOR_CREATE_MODELS": "1"})

    with _StubServer([payload]) as server:
        if shell_kind == "bash":
            if BASH is None:
                pytest.skip("bash is not available")
            cmd = [
                BASH,
                str(workspace / "scripts" / "deploy-llamacpp.sh"),
                "--health-url",
                f"{server.base_url}/health",
                "--search-url",
                f"{server.base_url}/v1/search",
            ]
        else:
            if PWSH is None:
                pytest.skip("pwsh is not available")
            cmd = [
                PWSH,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(workspace / "scripts" / "deploy-llamacpp.ps1"),
                "-HealthUrl",
                f"{server.base_url}/health",
                "-SearchUrl",
                f"{server.base_url}/v1/search",
            ]
        result = subprocess.run(
            cmd,
            cwd=workspace,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    assert result.returncode == 0, result.stdout + result.stderr
    calls = log_file.read_text(encoding="utf-8").splitlines()
    assert calls[0] == "thorondor --project-dir . download-models"
    expected_prefix = (
        "docker compose --env-file .env --env-file .env.llamacpp "
        "-f docker-compose.yml -f docker-compose.llamacpp.yml --profile llamacpp-models"
    )
    assert calls[1] == f"{expected_prefix} config"
    assert calls[2] == f"{expected_prefix} build"
    assert calls[3] == f"{expected_prefix} up -d"
    assert calls[4] == f"{expected_prefix} up -d"


@pytest.mark.parametrize("shell_kind", ["bash", "pwsh"])
def test_deploy_supports_explicit_byo_and_propagates_compose_failure(
    tmp_path: Path,
    shell_kind: str,
) -> None:
    workspace, fake_bin, log_file = _prepare_workspace(tmp_path)
    payload = _smoke_payload(
        chunks_produced=12,
        chunks_sent_to_reranker=12,
        text="EU AI Act timeline milestones in 2025.",
    )

    with _StubServer([payload]) as server:
        if shell_kind == "bash":
            if BASH is None:
                pytest.skip("bash is not available")
            byo_cmd = [
                BASH,
                str(workspace / "scripts" / "deploy.sh"),
                "--profile",
                "",
                "--health-url",
                f"{server.base_url}/health",
                "--search-url",
                f"{server.base_url}/v1/search",
            ]
            fail_cmd = list(byo_cmd)
        else:
            if PWSH is None:
                pytest.skip("pwsh is not available")
            byo_cmd = [
                PWSH,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(workspace / "scripts" / "deploy.ps1"),
                "-Profile",
                "",
                "-HealthUrl",
                f"{server.base_url}/health",
                "-SearchUrl",
                f"{server.base_url}/v1/search",
            ]
            fail_cmd = list(byo_cmd)

        byo_result = subprocess.run(
            byo_cmd,
            cwd=workspace,
            env=_command_env(fake_bin),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert byo_result.returncode == 0, byo_result.stdout + byo_result.stderr

        fail_result = subprocess.run(
            fail_cmd,
            cwd=workspace,
            env=_command_env(fake_bin, {"FAKE_DOCKER_FAIL_ON": "build"}),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert fail_result.returncode != 0

    calls = log_file.read_text(encoding="utf-8").splitlines()
    assert not any(call.startswith("thorondor ") for call in calls)
    assert calls[:4] == [
        "docker compose --env-file .env -f docker-compose.yml config",
        "docker compose --env-file .env -f docker-compose.yml build",
        "docker compose --env-file .env -f docker-compose.yml up -d",
        "docker compose --env-file .env -f docker-compose.yml up -d",
    ]


@pytest.mark.parametrize("shell_kind", ["bash", "pwsh"])
@pytest.mark.parametrize("with_base_dotenv", [True, False], ids=("override-dotenv", "custom-env-only"))
def test_deploy_and_smoke_read_health_and_search_urls_from_active_env_files(
    tmp_path: Path,
    shell_kind: str,
    with_base_dotenv: bool,
) -> None:
    workspace, fake_bin, _log_file = _prepare_workspace(tmp_path)
    payload = _smoke_payload(
        chunks_produced=12,
        chunks_sent_to_reranker=12,
        text="EU AI Act timeline milestones in 2025.",
    )

    with _StubServer([payload, payload]) as server:
        port = server.base_url.rsplit(":", 1)[1]
        if with_base_dotenv:
            (workspace / ".env").write_text(
                "ORCHESTRATOR_HOST=127.0.0.1\nORCHESTRATOR_PORT=9\nSEARXNG_SECRET=s\nCRAWL4AI_API_KEY=k\n",
                encoding="utf-8",
            )
            (workspace / "stack.env").write_text(
                f"ORCHESTRATOR_PORT={port}\n",
                encoding="utf-8",
            )
            env_file_list = [".env", "stack.env"]
        else:
            (workspace / ".env").unlink(missing_ok=True)
            (workspace / "stack.env").write_text(
                f"ORCHESTRATOR_HOST=127.0.0.1\nORCHESTRATOR_PORT={port}\nSEARXNG_SECRET=s\nCRAWL4AI_API_KEY=k\n",
                encoding="utf-8",
            )
            env_file_list = ["stack.env"]

        if shell_kind == "bash":
            if BASH is None:
                pytest.skip("bash is not available")
            env_args = [item for name in env_file_list for item in ("--env-file", name)]
            deploy_cmd = [
                BASH,
                str(workspace / "scripts" / "deploy.sh"),
                "--profile",
                "",
                "-f",
                "docker-compose.yml",
                *env_args,
            ]
            smoke_cmd = [
                BASH,
                str(workspace / "scripts" / "smoke.sh"),
                "--profile",
                "",
                "-f",
                "docker-compose.yml",
                *env_args,
            ]
        else:
            if PWSH is None:
                pytest.skip("pwsh is not available")
            ps_env_array = "@(" + ",".join(f"'{name}'" for name in env_file_list) + ")"
            deploy_script = str(workspace / "scripts" / "deploy.ps1")
            smoke_script = str(workspace / "scripts" / "smoke.ps1")
            deploy_cmd = [
                PWSH,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                f"& '{deploy_script}' -Profile '' -ComposeFiles @('docker-compose.yml') -EnvFiles {ps_env_array}",
            ]
            smoke_cmd = [
                PWSH,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                f"& '{smoke_script}' -Profile '' -ComposeFiles @('docker-compose.yml') -EnvFiles {ps_env_array}",
            ]

        deploy_result = subprocess.run(
            deploy_cmd,
            cwd=workspace,
            env=_command_env(fake_bin),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert deploy_result.returncode == 0, deploy_result.stdout + deploy_result.stderr

        smoke_result = subprocess.run(
            smoke_cmd,
            cwd=workspace,
            env=_command_env(fake_bin),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert smoke_result.returncode == 0, smoke_result.stdout + smoke_result.stderr
        assert len(server.requests) == 2
