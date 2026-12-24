import hashlib
import os
import subprocess

import httpx
import respx
from thorondor_cli import app
from thorondor_cli.models import LLAMACPP_MODEL_SHA256, LLAMACPP_MODEL_SOURCES
from thorondor_cli.project import MANAGED_MARKER, ensure_managed_project
from thorondor_cli.state import HOST_ENDPOINTS_OVERLAY, ConfigAnswers, persist_env_changes


def _make_checkout_dir(root):
    root.mkdir(parents=True, exist_ok=True)
    (root / "searxng").mkdir()
    (root / "searxng" / "settings.yml").write_text("use_default_settings: true\n", encoding="utf-8")
    (root / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
    (root / "docker-compose.llamacpp.yml").write_text("services: {}\n", encoding="utf-8")
    (root / ".env").write_text("ORCHESTRATOR_PORT=8080\n", encoding="utf-8")
    return root


def test_help_prints_both_commands(capsys):
    assert app.main(["--help"]) == 0
    out = capsys.readouterr().out
    assert "thorondor" in out
    assert "thorondor-mcp" in out
    assert "uninstall" in out
    assert "download-models" in out
    assert "~/.thorondor" in out
    assert "Usage:" in out


def test_unknown_subcommand_returns_nonzero(capsys):
    assert app.main(["bogus"]) == 2
    err = capsys.readouterr().err
    assert "Unknown subcommand: bogus" in err


def test_install_scripts_pin_canonical_repo():
    shell = open("scripts/install.sh", encoding="utf-8").read()
    powershell = open("scripts/install.ps1", encoding="utf-8").read()
    expected = "uv tool install --force git+https://github.com/FeanorsCodeSL/thorondor"
    assert expected in shell
    assert expected in powershell
    assert "thorondor-mcp" in shell
    assert "thorondor-mcp" in powershell
    assert "Run `thorondor` next." in shell
    assert "Run `thorondor` next." in powershell
    assert "checkout" not in shell.lower()
    assert "checkout" not in powershell.lower()


def test_uninstall_removes_managed_project_without_removing_tool(monkeypatch, tmp_path, capsys):
    project = ensure_managed_project(tmp_path / "managed")
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        if command[-3:] == ["ps", "--all", "-q"]:
            return subprocess.CompletedProcess(command, 0, "cid-1\n", "")
        if command[:2] == ["docker", "inspect"]:
            return subprocess.CompletedProcess(command, 0, f"{project.root}\n", "")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.shutil, "which", lambda command: "/usr/bin/docker")

    assert app.uninstall(project.root, keep_tool=True, runner=runner) == 0

    assert not project.root.exists()
    assert len(calls) == 3
    assert calls[0][-3:] == ["ps", "--all", "-q"]
    assert calls[1] == [
        "docker",
        "inspect",
        "--format",
        '{{index .Config.Labels "com.docker.compose.project.working_dir"}}',
        "cid-1",
    ]
    assert calls[2][-3:] == ["down", "--volumes", "--remove-orphans"]
    out = capsys.readouterr().out
    assert "Removed Thorondor managed files" in out
    assert "Kept the thorondor command" in out


def test_uninstall_refuses_unmanaged_directory_and_checkout_without_calling_docker(
    monkeypatch, tmp_path, capsys
):
    unmanaged = tmp_path / "unmanaged"
    unmanaged.mkdir()
    user_file = unmanaged / "notes.txt"
    user_file.write_text("keep\n", encoding="utf-8")
    checkout = _make_checkout_dir(tmp_path / "checkout")
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.shutil, "which", lambda command: "/usr/bin/docker")

    assert app.uninstall(unmanaged, keep_tool=True, runner=runner) == 1
    assert app.uninstall(checkout, keep_tool=True, runner=runner) == 1
    assert not calls
    assert user_file.read_text(encoding="utf-8") == "keep\n"
    assert (checkout / "docker-compose.yml").exists()
    err = capsys.readouterr().err
    assert "not a Thorondor managed project" in err


def test_uninstall_refuses_legacy_unmanifested_marker_without_calling_docker(
    monkeypatch, tmp_path, capsys
):
    legacy = _make_checkout_dir(tmp_path / "legacy")
    (legacy / MANAGED_MARKER).write_text("Managed by the Thorondor CLI.\n", encoding="utf-8")
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.shutil, "which", lambda command: "/usr/bin/docker")

    assert app.uninstall(legacy, keep_tool=True, runner=runner) == 1
    assert not calls
    assert (legacy / MANAGED_MARKER).exists()
    assert (legacy / "docker-compose.yml").exists()
    err = capsys.readouterr().err
    assert "legacy or unreadable" in err


def test_uninstall_refuses_symlink_escape_without_calling_docker(monkeypatch, tmp_path, capsys):
    outside = tmp_path / "outside.txt"
    outside.write_text("outside secret\n", encoding="utf-8")
    project = ensure_managed_project(tmp_path / "managed")
    (project.root / ".env").unlink()
    os.symlink(outside, project.root / ".env")
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.shutil, "which", lambda command: "/usr/bin/docker")

    assert app.uninstall(project.root, keep_tool=True, runner=runner) == 1
    assert not calls
    assert outside.read_text(encoding="utf-8") == "outside secret\n"
    assert (project.root / "docker-compose.yml").exists()
    assert (project.root / MANAGED_MARKER).exists()
    assert "symlink" in capsys.readouterr().err.lower()


def test_uninstall_aborts_when_docker_is_unavailable_preserving_files(
    monkeypatch, tmp_path, capsys
):
    project = ensure_managed_project(tmp_path / "managed")
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.shutil, "which", lambda command: None)

    assert app.uninstall(project.root, keep_tool=True, runner=runner) == 1
    assert not calls
    assert (project.root / MANAGED_MARKER).exists()
    assert (project.root / "docker-compose.yml").exists()
    assert "Docker is not available" in capsys.readouterr().err


def test_uninstall_aborts_when_compose_ps_or_inspect_fails_preserving_files(
    monkeypatch, tmp_path, capsys
):
    project = ensure_managed_project(tmp_path / "managed")
    monkeypatch.setattr(app.shutil, "which", lambda command: "/usr/bin/docker")

    ps_calls = []

    def ps_fails(command, **kwargs):
        ps_calls.append(command)
        return subprocess.CompletedProcess(command, 1, "", "cannot connect to docker daemon")

    assert app.uninstall(project.root, keep_tool=True, runner=ps_fails) == 1
    assert len(ps_calls) == 1
    assert ps_calls[0][-3:] == ["ps", "--all", "-q"]
    assert (project.root / "docker-compose.yml").exists()
    assert "cannot connect to docker daemon" in capsys.readouterr().err

    inspect_calls = []

    def inspect_fails(command, **kwargs):
        inspect_calls.append(command)
        if command[-3:] == ["ps", "--all", "-q"]:
            return subprocess.CompletedProcess(command, 0, "cid-1\n", "")
        return subprocess.CompletedProcess(command, 1, "", "inspect failed")

    assert app.uninstall(project.root, keep_tool=True, runner=inspect_fails) == 1
    assert len(inspect_calls) == 2
    assert (project.root / "docker-compose.yml").exists()
    assert "inspect failed" in capsys.readouterr().err

    blank_label_calls = []

    def inspect_missing_label(command, **kwargs):
        blank_label_calls.append(command)
        if command[-3:] == ["ps", "--all", "-q"]:
            return subprocess.CompletedProcess(command, 0, "cid-1\n", "")
        return subprocess.CompletedProcess(command, 0, "\n", "")

    assert app.uninstall(project.root, keep_tool=True, runner=inspect_missing_label) == 1
    assert len(blank_label_calls) == 2
    assert (project.root / "docker-compose.yml").exists()
    assert "(unknown)" in capsys.readouterr().err


def test_uninstall_aborts_when_container_working_dir_differs_preserving_files(
    monkeypatch, tmp_path, capsys
):
    project = ensure_managed_project(tmp_path / "managed")
    other_checkout = tmp_path / "other-checkout"
    other_checkout.mkdir()
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        if command[-3:] == ["ps", "--all", "-q"]:
            return subprocess.CompletedProcess(command, 0, "cid-1\ncid-2\n", "")
        if command[:2] == ["docker", "inspect"]:
            return subprocess.CompletedProcess(
                command,
                0,
                f"{project.root}\n{other_checkout}\n",
                "",
            )
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.shutil, "which", lambda command: "/usr/bin/docker")

    assert app.uninstall(project.root, keep_tool=True, runner=runner) == 1
    assert len(calls) == 2
    assert all("down" not in call for call in calls)
    assert (project.root / "docker-compose.yml").exists()
    assert (project.root / MANAGED_MARKER).exists()
    err = capsys.readouterr().err
    assert "owned by another directory" in err
    assert str(other_checkout) in err


def test_uninstall_aborts_when_compose_down_fails_preserving_files(monkeypatch, tmp_path, capsys):
    project = ensure_managed_project(tmp_path / "managed")
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        if command[-3:] == ["ps", "--all", "-q"]:
            return subprocess.CompletedProcess(command, 0, "cid-1\n", "")
        if command[:2] == ["docker", "inspect"]:
            return subprocess.CompletedProcess(command, 0, f"{project.root}\n", "")
        return subprocess.CompletedProcess(command, 1, "", "volume in use")

    monkeypatch.setattr(app.shutil, "which", lambda command: "/usr/bin/docker")

    assert app.uninstall(project.root, keep_tool=True, runner=runner) == 1
    assert len(calls) == 3
    assert calls[2][-3:] == ["down", "--volumes", "--remove-orphans"]
    assert (project.root / "docker-compose.yml").exists()
    assert (project.root / MANAGED_MARKER).exists()
    err = capsys.readouterr().err
    assert "Stack shutdown failed" in err
    assert "volume in use" in err


def test_uninstall_includes_llamacpp_and_host_overlays_and_preserves_unrelated_files(
    monkeypatch, tmp_path, capsys
):
    managed = tmp_path / "managed"
    managed.mkdir()
    preexisting_env = managed / ".env"
    preexisting_env.write_text("ORCHESTRATOR_PORT=8080\n", encoding="utf-8")
    unrelated = managed / "notes.txt"
    unrelated.write_text("keep me\n", encoding="utf-8")
    project = ensure_managed_project(managed)
    persist_env_changes(
        project.root,
        ConfigAnswers(
            mode="byo",
            embedding_endpoint="http://localhost:8082",
            embedding_model="bge-m3",
            reranker_endpoint="http://localhost:8081",
            reranker_model="bge-reranker-v2-m3",
        ),
    )
    calls = []
    alternate_root = str(project.root).replace("\\", "/") + "/"
    if os.name == "nt":
        alternate_root = alternate_root.lower()

    def runner(command, **kwargs):
        calls.append(command)
        if command[-3:] == ["ps", "--all", "-q"]:
            return subprocess.CompletedProcess(command, 0, "cid-1\n", "")
        if command[:2] == ["docker", "inspect"]:
            return subprocess.CompletedProcess(command, 0, f"{alternate_root}\n", "")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.shutil, "which", lambda command: "/usr/bin/docker")

    assert app.uninstall(project.root, keep_tool=True, runner=runner) == 0

    assert len(calls) == 3
    for compose_call in (calls[0], calls[2]):
        assert "--env-file" in compose_call
        assert ".env" in compose_call
        assert ".env.llamacpp" in compose_call
        assert "docker-compose.yml" in compose_call
        assert "docker-compose.llamacpp.yml" in compose_call
        assert HOST_ENDPOINTS_OVERLAY in compose_call
        assert "--profile" in compose_call
        assert "llamacpp-models" in compose_call
    assert preexisting_env.exists()
    assert unrelated.read_text(encoding="utf-8") == "keep me\n"
    assert not (project.root / "docker-compose.yml").exists()
    assert not (project.root / HOST_ENDPOINTS_OVERLAY).exists()
    assert not (project.root / MANAGED_MARKER).exists()
    out = capsys.readouterr().out
    assert "Removed Thorondor managed files" in out
    assert "Preserved unrelated files" in out
    assert "notes.txt" in out
    assert "Kept the thorondor command." in out


def test_uninstall_full_removes_command_and_prints_confirmation(monkeypatch, tmp_path, capsys):
    project = ensure_managed_project(tmp_path / "managed")
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(app.shutil, "which", lambda command: f"/usr/bin/{command}")

    assert app.uninstall(project.root, keep_tool=False, runner=runner) == 0

    assert not project.root.exists()
    assert calls[0][-3:] == ["ps", "--all", "-q"]
    assert calls[1][-3:] == ["down", "--volumes", "--remove-orphans"]
    assert calls[2] == ["uv", "tool", "uninstall", "thorondor"]
    out = capsys.readouterr().out
    assert "Removed Thorondor managed files" in out
    assert "Removed the installed thorondor command." in out


def test_download_models_subcommand_fetches_missing_gguf(tmp_path, capsys, monkeypatch):
    project = ensure_managed_project(tmp_path / "thorondor")
    persist_env_changes(project.root, ConfigAnswers(mode="byo"))
    (project.root / "models").mkdir()
    (project.root / "models" / "bge-m3.gguf").write_bytes(b"already here")
    monkeypatch.setitem(
        LLAMACPP_MODEL_SHA256,
        "bge-m3.gguf",
        hashlib.sha256(b"already here").hexdigest(),
    )
    monkeypatch.setitem(
        LLAMACPP_MODEL_SHA256,
        "bge-reranker-v2-m3.gguf",
        hashlib.sha256(b"reranker-bytes").hexdigest(),
    )

    with respx.mock(assert_all_called=True) as router:
        router.get(LLAMACPP_MODEL_SOURCES["bge-reranker-v2-m3.gguf"]).mock(
            return_value=httpx.Response(200, content=b"reranker-bytes")
        )
        assert app.main(["download-models", "--project-dir", str(project.root)]) == 0

    assert (
        project.root / "models" / "bge-m3.gguf"
    ).read_bytes() == b"already here"
    assert (
        project.root / "models" / "bge-reranker-v2-m3.gguf"
    ).read_bytes() == b"reranker-bytes"
    out = capsys.readouterr().out
    assert "Downloading bge-reranker-v2-m3.gguf" in out
    assert "MIT" in out or "Apache" in out


def test_download_models_subcommand_rejects_unknown_args(capsys):
    project = ensure_managed_project()
    assert (
        app.main(["download-models", "--project-dir", str(project.root), "extra"])
        == 2
    )
    err = capsys.readouterr().err
    assert "Unknown arguments for download-models" in err


def test_doctor_exits_one_for_legacy_project_without_modifying_files(tmp_path, capsys):
    legacy = _make_checkout_dir(tmp_path / "legacy-project")
    compose_content = (
        "services:\n"
        "  egress-proxy:\n"
        "    image: ghcr.io/feanorscodesl/thorondor-egress-proxy:0.1.0\n"
        "  chunker:\n"
        "    image: ghcr.io/feanorscodesl/thorondor-chunker:0.1.0\n"
        "  embedding:\n"
        "    profiles: [\"bundled-models\"]\n"
    )
    (legacy / "docker-compose.yml").write_text(compose_content, encoding="utf-8")
    before = {
        path.relative_to(legacy).as_posix(): path.read_bytes()
        for path in legacy.rglob("*")
        if path.is_file()
    }

    code = app.main(["--project-dir", str(legacy), "doctor"])

    after = {
        path.relative_to(legacy).as_posix(): path.read_bytes()
        for path in legacy.rglob("*")
        if path.is_file()
    }
    assert code == 1
    assert after == before
    out = capsys.readouterr().out
    assert "[Manual repair]" in out
    assert "docs/specification/deployment/upgrades.md" in out
    assert "bundled-models" in out
    assert "chunker" in out
    assert "egress-proxy" in out
