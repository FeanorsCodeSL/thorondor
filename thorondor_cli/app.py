"""The ``thorondor`` console script."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from .deploy import ComposePlan, run_compose
from .models import (
    LLAMACPP_MODEL_LICENSES,
    LLAMACPP_MODEL_SOURCES,
    ensure_llamacpp_models,
    llamacpp_models_status,
)
from .project import (
    ProjectError,
    default_project_dir,
    read_managed_manifest,
    remove_managed_project,
    resolve_project_dir,
    verify_managed_paths,
)
from .state import (
    HOST_ENDPOINTS_OVERLAY,
    build_llamacpp_env_values,
    compute_issues,
    load_draft,
)

HELP = """thorondor - configure and deploy the Thorondor search stack.

Usage:
  thorondor                               Launch the Textual configurator dashboard.
  thorondor doctor                        Show project/env status without launching the TUI.
  thorondor download-models               Fetch missing GGUF model files for the llamacpp profile.
  thorondor uninstall [--keep-tool]       Stop and remove the managed deployment.
  thorondor --project-dir PATH            Use an explicit Thorondor project directory.
  thorondor --help                        Show this help.

Installed commands:
  thorondor       Textual stack configurator and deployer.
  thorondor-mcp   Native stdio MCP proxy for a running Thorondor stack.

By default, Thorondor stores its managed deployment under ~/.thorondor.
"""


def _extract_project_dir(args: list[str]) -> tuple[Path | None, list[str]]:
    remaining: list[str] = []
    project_dir: Path | None = None
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--project-dir":
            if index + 1 >= len(args):
                raise ValueError("--project-dir requires a path")
            project_dir = Path(args[index + 1])
            index += 2
            continue
        if arg.startswith("--project-dir="):
            project_dir = Path(arg.partition("=")[2])
            index += 1
            continue
        remaining.append(arg)
        index += 1
    return project_dir, remaining


def doctor(project_dir: str | Path | None = None) -> int:
    try:
        project = resolve_project_dir(project_dir)
    except ProjectError as exc:
        print(f"Thorondor project check failed: {exc}")
        return 1
    draft = load_draft(project.root)
    issues = compute_issues(draft, {})
    print("Thorondor configuration")
    print("======================")
    print(f"project: {draft.project_dir}")
    print(f"env: {draft.env_path} ({'present' if draft.env_exists else 'missing'})")
    print(f"mode: {draft.mode}")
    print(f"profile: {draft.profile or '(none)'}")
    print(
        "embedding: "
        f"{draft.env.get('EMBEDDING_ENDPOINT', '')} · {draft.env.get('EMBEDDING_MODEL', '')}"
    )
    print(
        "reranker: "
        f"{draft.env.get('RERANKER_ENDPOINT', '')} · {draft.env.get('RERANKER_MODEL', '')}"
    )
    print(f"host overlay: {'yes' if draft.overlay_needed else 'no'}")
    print("")
    if not issues:
        print("status: ready")
        return 0
    print("issues:")
    for issue in issues:
        print(f"  - [{issue.action}] {issue.label}")
    return 1 if any(issue.severity == "error" for issue in issues) else 0


def run_tui(project_dir: str | Path | None = None) -> int:  # pragma: no cover - terminal UI
    project = resolve_project_dir(project_dir)
    try:
        from .tui.app import ThorondorApp
    except ImportError as exc:
        print(f"Textual is not installed: {exc}")
        print("Install the package with `uv tool install .` or `pipx install .` first.")
        return 1
    ThorondorApp(project.root).run()
    return 0


def _human_bytes(n: int) -> str:
    units = ("B", "KB", "MB", "GB", "TB")
    size = float(n)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"


def download_models_command(project_dir: str | Path | None = None) -> int:
    """Download any missing llamacpp GGUF model files with a console progress bar."""
    try:
        project = resolve_project_dir(project_dir)
    except ProjectError as exc:
        print(f"Thorondor project check failed: {exc}", file=sys.stderr)
        return 1
    draft = load_draft(project.root)
    values = (
        build_llamacpp_env_values_from_draft(draft)
        if draft.mode == "llamacpp"
        else draft.llamacpp_env
    )
    _present, missing = llamacpp_models_status(project.root, values)
    for model in missing:
        url = LLAMACPP_MODEL_SOURCES.get(model.filename, "<no default URL>")
        license = LLAMACPP_MODEL_LICENSES.get(model.filename, "see HuggingFace")
        print(f"Downloading {model.filename} — {license}")
        print(f"  {url}")
        print(f"  -> {model.target}")

    def _progress(filename: str, downloaded: int, total: int | None) -> None:
        if total:
            pct = min(100, int(downloaded * 100 / total))
            print(
                f"  {filename}: {pct:3d}%  ({_human_bytes(downloaded)} / {_human_bytes(total)})",
                end="\r",
                flush=True,
            )
        else:
            print(
                f"  {filename}: {_human_bytes(downloaded)} downloaded",
                end="\r",
                flush=True,
            )

    try:
        downloaded = ensure_llamacpp_models(project.root, values, progress=_progress)
    except FileNotFoundError as exc:
        print(f"\nDownload failed: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"\nDownload failed: {exc}", file=sys.stderr)
        return 1
    print("")
    if downloaded:
        print(f"Downloaded: {', '.join(downloaded)}")
    else:
        print("All llamacpp model files were already present.")
    return 0


def build_llamacpp_env_values_from_draft(draft) -> dict[str, str]:
    from .state import ConfigAnswers

    answers = ConfigAnswers(
        mode="llamacpp",
        embedding_endpoint=draft.env.get("EMBEDDING_ENDPOINT", ""),
        embedding_model=draft.env.get("EMBEDDING_MODEL", ""),
        embedding_api_key=draft.env.get("EMBEDDING_API_KEY", ""),
        reranker_endpoint=draft.env.get("RERANKER_ENDPOINT", ""),
        reranker_model=draft.env.get("RERANKER_MODEL", ""),
        reranker_path=draft.env.get("RERANKER_PATH", "/rerank"),
        reranker_api_key=draft.env.get("RERANKER_API_KEY", ""),
        llm_endpoint=draft.env.get("LLM_ENDPOINT", ""),
        llm_model=draft.env.get("LLM_MODEL", ""),
        llm_api_key=draft.env.get("LLM_API_KEY", ""),
        orchestrator_host=draft.env.get("ORCHESTRATOR_HOST", "127.0.0.1"),
        orchestrator_port=draft.env.get("ORCHESTRATOR_PORT", "8080"),
        llamacpp_overrides=draft.llamacpp_env,
    )
    return build_llamacpp_env_values(answers)


_COMPOSE_WORKING_DIR_FORMAT = '{{index .Config.Labels "com.docker.compose.project.working_dir"}}'


def _uninstall_compose_plan(project_dir: Path) -> ComposePlan:
    compose_files = ["docker-compose.yml"]
    env_files = [".env"]
    if (project_dir / ".env.production").exists():
        env_files.append(".env.production")
    if (project_dir / HOST_ENDPOINTS_OVERLAY).exists():
        compose_files.append(HOST_ENDPOINTS_OVERLAY)
    profile = ""
    if (
        (project_dir / "docker-compose.llamacpp.yml").exists()
        and (project_dir / ".env.llamacpp").exists()
    ):
        compose_files.append("docker-compose.llamacpp.yml")
        env_files.append(".env.llamacpp")
        profile = "llamacpp-models"
    return ComposePlan(
        project_dir=project_dir,
        compose_files=compose_files,
        env_files=env_files,
        profile=profile,
    )


def _normalized_dir_key(path: str | Path) -> str:
    resolved = Path(path).expanduser().resolve()
    return os.path.normcase(os.path.normpath(str(resolved)))


def _matches_project_dir(working_dir: str, project_dir: Path) -> bool:
    candidate = working_dir.strip()
    if not candidate or candidate == "<no value>":
        return False
    candidate_path = Path(candidate).expanduser()
    if not candidate_path.is_absolute():
        return False
    try:
        candidate_key = _normalized_dir_key(candidate_path)
    except OSError:
        return False
    return candidate_key == _normalized_dir_key(project_dir)


def _verify_compose_ownership(
    plan: ComposePlan,
    *,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> tuple[bool, str]:
    listed = run_compose(plan, ["ps", "--all", "-q"], runner=runner)
    if listed.returncode != 0:
        detail = listed.stderr.strip() or listed.stdout.strip()
        return False, f"Failed to inspect Compose containers before uninstall: {detail}".strip()
    container_ids = [line.strip() for line in listed.stdout.splitlines() if line.strip()]
    if not container_ids:
        return True, ""
    inspected = runner(
        ["docker", "inspect", "--format", _COMPOSE_WORKING_DIR_FORMAT, *container_ids],
        cwd=plan.project_dir,
        text=True,
        capture_output=True,
        check=False,
    )
    if inspected.returncode != 0:
        detail = inspected.stderr.strip() or inspected.stdout.strip()
        return False, f"Failed to inspect container ownership before uninstall: {detail}".strip()
    working_dirs = inspected.stdout.splitlines()
    if len(working_dirs) != len(container_ids):
        return (
            False,
            "Failed to verify container ownership before uninstall: "
            "unexpected docker inspect output.",
        )
    for container_id, raw_dir in zip(container_ids, working_dirs, strict=True):
        working_dir = raw_dir.strip()
        if not _matches_project_dir(working_dir, plan.project_dir):
            owner = working_dir or "(unknown)"
            return (
                False,
                "Refusing to stop Compose stack owned by another directory "
                f"({owner}) for container {container_id}.",
            )
    return True, ""


def _stop_managed_stack(
    project_dir: Path,
    *,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> tuple[bool, str]:
    if not shutil.which("docker"):
        return False, "Docker is not available on PATH; aborting uninstall with all files kept."
    if not (project_dir / "docker-compose.yml").exists():
        return (
            False,
            "docker-compose.yml is missing from the managed project; "
            "aborting uninstall with all files kept.",
        )
    plan = _uninstall_compose_plan(project_dir)
    owned, error = _verify_compose_ownership(plan, runner=runner)
    if not owned:
        return False, error
    completed = run_compose(
        plan,
        ["down", "--volumes", "--remove-orphans"],
        runner=runner,
    )
    if completed.returncode == 0:
        return True, "Stopped Thorondor containers and removed compose volumes."
    detail = completed.stderr.strip() or completed.stdout.strip()
    return (
        False,
        f"Stack shutdown failed; aborting uninstall with all files kept. {detail}".strip(),
    )


def uninstall(
    project_dir: str | Path | None = None,
    *,
    keep_tool: bool = False,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> int:
    root = Path(project_dir).expanduser().resolve() if project_dir else default_project_dir()
    try:
        managed_files = read_managed_manifest(root)
        verify_managed_paths(root, managed_files)
    except ProjectError as exc:
        print(f"Thorondor uninstall failed: {exc}", file=sys.stderr)
        return 1
    stopped, message = _stop_managed_stack(root, runner=runner)
    if not stopped:
        print(f"Thorondor uninstall failed: {message}", file=sys.stderr)
        return 1
    print(message)
    try:
        result = remove_managed_project(root)
    except ProjectError as exc:
        print(f"Thorondor uninstall failed: {exc}", file=sys.stderr)
        return 1
    print(f"Removed Thorondor managed files: {result.root}")
    if result.preserved_entries:
        preserved = ", ".join(result.preserved_entries)
        print(f"Preserved unrelated files in {result.root}: {preserved}")
    if keep_tool:
        print("Kept the thorondor command.")
        return 0
    if not shutil.which("uv"):
        print("uv not found; remove the thorondor tool manually if needed.")
        return 0
    completed = runner(
        ["uv", "tool", "uninstall", "thorondor"],
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip()
        print(f"uv tool uninstall failed: {detail}", file=sys.stderr)
        return 1
    print("Removed the installed thorondor command.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ("-h", "--help"):
        print(HELP)
        return 0
    try:
        project_dir, remaining = _extract_project_dir(args)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if remaining and remaining[0] in ("-h", "--help"):
        print(HELP)
        return 0
    if remaining and remaining[0] == "doctor":
        if len(remaining) > 1:
            print(f"Unknown arguments for doctor: {' '.join(remaining[1:])}", file=sys.stderr)
            return 2
        return doctor(project_dir)
    if remaining and remaining[0] == "download-models":
        if len(remaining) > 1:
            print(
                f"Unknown arguments for download-models: {' '.join(remaining[1:])}",
                file=sys.stderr,
            )
            return 2
        return download_models_command(project_dir)
    if remaining and remaining[0] == "uninstall":
        keep_tool = "--keep-tool" in remaining[1:]
        unknown = [arg for arg in remaining[1:] if arg != "--keep-tool"]
        if unknown:
            print(f"Unknown arguments for uninstall: {' '.join(unknown)}", file=sys.stderr)
            return 2
        return uninstall(project_dir, keep_tool=keep_tool)
    if remaining:
        print(f"Unknown subcommand: {remaining[0]}", file=sys.stderr)
        print("Run `thorondor --help` for usage.", file=sys.stderr)
        return 2
    try:
        return run_tui(project_dir)
    except ProjectError as exc:
        print(f"Thorondor project check failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
