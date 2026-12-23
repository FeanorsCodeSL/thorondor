"""Project directory resolution for the Thorondor configurator."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from dataclasses import dataclass
from importlib import resources
from pathlib import Path, PurePosixPath, PureWindowsPath

from .envfile import ENV_TEMPLATE, LLAMACPP_TEMPLATE, PRODUCTION_TEMPLATE, template_text

REQUIRED_PROJECT_PATHS = (
    "docker-compose.yml",
    "docker-compose.llamacpp.yml",
    "searxng/settings.yml",
)
MANAGED_MARKER = ".thorondor-managed"
MANIFEST_VERSION = 2
MANAGED_ASSETS = {
    "docker-compose.yml": ("assets", "docker-compose.yml"),
    "docker-compose.llamacpp.yml": ("assets", "docker-compose.llamacpp.yml"),
    "searxng/settings.yml": ("assets", "searxng", "settings.yml"),
    "searxng/limiter.toml": ("assets", "searxng", "limiter.toml"),
}
MANAGED_TEMPLATES = {
    ".env": ENV_TEMPLATE,
    ".env.llamacpp": LLAMACPP_TEMPLATE,
    ".env.production": PRODUCTION_TEMPLATE,
}


class ProjectError(ValueError):
    """Raised when a directory is not a usable Thorondor project."""


@dataclass(frozen=True)
class Project:
    root: Path

    @property
    def env_path(self) -> Path:
        return self.root / ".env"

    @property
    def llamacpp_env_path(self) -> Path:
        return self.root / ".env.llamacpp"


@dataclass(frozen=True)
class RemovalResult:
    root: Path
    removed_files: tuple[str, ...]
    preserved_entries: tuple[str, ...]
    root_removed: bool


def missing_project_paths(path: Path) -> list[str]:
    root = Path(path).expanduser().resolve()
    return [relative for relative in REQUIRED_PROJECT_PATHS if not (root / relative).exists()]


def default_project_dir() -> Path:
    return Path(os.environ.get("THORONDOR_HOME", "~/.thorondor")).expanduser().resolve()


def is_managed_project(path: str | Path) -> bool:
    return (Path(path).expanduser().resolve() / MANAGED_MARKER).exists()


def _copy_package_asset(relative_parts: tuple[str, ...], target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    source = resources.files("thorondor_cli").joinpath(*relative_parts)
    target.write_bytes(source.read_bytes())


def _is_empty_directory(path: Path) -> bool:
    return path.exists() and path.is_dir() and not any(path.iterdir())


def _is_reparse_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def _normalize_relative_path(
    relative_path: str | Path,
    *,
    allow_backslashes: bool = False,
) -> str:
    if isinstance(relative_path, Path):
        if relative_path.is_absolute() or relative_path.drive or relative_path.root:
            raise ProjectError(f"Managed path must be relative: {relative_path}")
        raw = relative_path.as_posix()
    elif isinstance(relative_path, str):
        raw = relative_path
        if not raw or "\x00" in raw:
            raise ProjectError("Managed path must be a non-empty relative path")
        if not allow_backslashes and "\\" in raw:
            raise ProjectError(f"Managed path must use POSIX separators: {raw}")
        if (
            PurePosixPath(raw).is_absolute()
            or PureWindowsPath(raw).is_absolute()
            or PureWindowsPath(raw).drive
        ):
            raise ProjectError(f"Managed path must be relative: {raw}")
        if allow_backslashes:
            raw = raw.replace("\\", "/")
    else:
        raise ProjectError("Managed path must be a string")

    parts = raw.split("/")
    if not parts or any(part in {"", ".", ".."} for part in parts):
        raise ProjectError(f"Managed path escapes or is not normalized: {relative_path}")
    normalized = "/".join(parts)
    if normalized == MANAGED_MARKER:
        raise ProjectError(f"Managed manifest may not list {MANAGED_MARKER}")
    return normalized


def _checked_managed_path(root: Path, relative_path: str) -> Path:
    resolved_root = root.resolve()
    current = resolved_root
    for part in relative_path.split("/"):
        current = current / part
        if _is_reparse_link(current):
            raise ProjectError(f"Refusing symlink path in managed project: {relative_path}")
    resolved_target = current.resolve()
    if resolved_target == resolved_root or not resolved_target.is_relative_to(resolved_root):
        raise ProjectError(f"Managed path escapes project root: {relative_path}")
    return current


def _write_managed_manifest(root: Path, managed_files: Iterable[str]) -> None:
    marker = root / MANAGED_MARKER
    if _is_reparse_link(marker):
        raise ProjectError(f"Refusing symlink manifest path: {marker}")
    if marker.exists() and marker.is_dir():
        raise ProjectError(f"{marker} exists and is a directory")
    payload = {
        "version": MANIFEST_VERSION,
        "managed_files": sorted(set(managed_files)),
    }
    marker.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def read_managed_manifest(project_dir: str | Path) -> list[str]:
    root = Path(project_dir).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise ProjectError(f"{root} is not a Thorondor managed project")
    marker = root / MANAGED_MARKER
    if _is_reparse_link(marker):
        raise ProjectError(f"{root} has a symlinked {MANAGED_MARKER} manifest")
    if not marker.exists() or not marker.is_file():
        raise ProjectError(f"{root} is not a Thorondor managed project")
    try:
        raw_text = marker.read_text(encoding="utf-8")
    except OSError as exc:
        raise ProjectError(f"Could not read {marker}: {exc}") from exc
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ProjectError(
            f"{root} has a legacy or unreadable {MANAGED_MARKER} marker without an ownership "
            "manifest; remove it manually"
        ) from exc
    if not isinstance(payload, dict):
        raise ProjectError(f"{marker} must contain a JSON object")
    version = payload.get("version")
    if type(version) is not int or version != MANIFEST_VERSION:
        raise ProjectError(
            f"{marker} has unsupported manifest version {version!r}; expected {MANIFEST_VERSION}"
        )
    entries = payload.get("managed_files")
    if not isinstance(entries, list):
        raise ProjectError(f"{marker} is missing a valid managed_files list")
    verified = [_normalize_relative_path(entry, allow_backslashes=False) for entry in entries]
    return sorted(set(verified))


def verify_managed_paths(
    project_dir: str | Path,
    managed_files: Iterable[str],
) -> list[tuple[str, Path]]:
    root = Path(project_dir).expanduser().resolve()
    targets: list[tuple[str, Path]] = []
    for entry in managed_files:
        normalized = _normalize_relative_path(entry, allow_backslashes=False)
        target = _checked_managed_path(root, normalized)
        if target.exists() and target.is_dir():
            raise ProjectError(f"Refusing directory listed as managed file: {normalized}")
        targets.append((normalized, target))
    return targets


def record_managed_file(project_dir: str | Path, relative_path: str | Path) -> bool:
    root = Path(project_dir).expanduser().resolve()
    normalized = _normalize_relative_path(relative_path, allow_backslashes=True)
    target = _checked_managed_path(root, normalized)
    if target.exists() and target.is_dir():
        raise ProjectError(f"Refusing directory as managed file: {normalized}")
    marker = root / MANAGED_MARKER
    if _is_reparse_link(marker):
        raise ProjectError(f"Refusing symlink manifest path: {marker}")
    if not marker.exists():
        return False
    try:
        existing = read_managed_manifest(root)
    except ProjectError:
        return False
    if normalized in existing:
        return True
    _write_managed_manifest(root, [*existing, normalized])
    return True


def ensure_managed_project(project_dir: str | Path | None = None) -> Project:
    root = Path(project_dir).expanduser().resolve() if project_dir else default_project_dir()
    if root.exists() and not root.is_dir():
        raise ProjectError(f"{root} exists and is not a directory")
    root.mkdir(parents=True, exist_ok=True)

    created_files: list[str] = []
    for relative, asset_parts in MANAGED_ASSETS.items():
        target = _checked_managed_path(root, relative)
        if not target.exists():
            _copy_package_asset(asset_parts, target)
            created_files.append(relative)
    for relative, template_name in MANAGED_TEMPLATES.items():
        target = _checked_managed_path(root, relative)
        if not target.exists():
            target.write_text(template_text(template_name), encoding="utf-8")
            created_files.append(relative)

    marker = root / MANAGED_MARKER
    if _is_reparse_link(marker):
        raise ProjectError(f"Refusing symlink manifest path: {marker}")
    if not marker.exists():
        _write_managed_manifest(root, created_files)
    elif created_files:
        try:
            existing = read_managed_manifest(root)
        except ProjectError:
            existing = None
        if existing is not None:
            _write_managed_manifest(root, [*existing, *created_files])

    missing = missing_project_paths(root)
    if missing:
        raise ProjectError(f"{root} is missing packaged assets: {', '.join(missing)}")
    return Project(root=root)


def resolve_project_dir(project_dir: str | Path | None = None) -> Project:
    """Resolve and validate a Thorondor project directory."""
    if project_dir is None:
        return ensure_managed_project()
    root = Path(project_dir).expanduser().resolve()
    if not root.exists() or _is_empty_directory(root) or is_managed_project(root):
        return ensure_managed_project(root)
    missing = missing_project_paths(root)
    if missing:
        raise ProjectError(
            f"{root} is not a Thorondor project; missing: {', '.join(missing)}"
        )
    return Project(root=root)


def remove_managed_project(project_dir: str | Path | None = None) -> RemovalResult:
    root = Path(project_dir).expanduser().resolve() if project_dir else default_project_dir()
    managed_files = read_managed_manifest(root)
    targets = verify_managed_paths(root, managed_files)
    marker = root / MANAGED_MARKER
    if _is_reparse_link(marker) or not marker.is_file():
        raise ProjectError(f"{root} does not have a valid {MANAGED_MARKER} manifest")

    removed_files: list[str] = []
    for relative, target in targets:
        if target.exists():
            target.unlink()
            removed_files.append(relative)

    marker.unlink()

    prune_dirs: set[Path] = {root / "searxng", root / "models"}
    for _, target in targets:
        parent = target.parent
        while parent != root and parent.is_relative_to(root):
            prune_dirs.add(parent)
            parent = parent.parent
    for directory in sorted(prune_dirs, key=lambda path: len(path.parts), reverse=True):
        if (
            directory.exists()
            and not _is_reparse_link(directory)
            and directory.is_dir()
            and not any(directory.iterdir())
        ):
            directory.rmdir()

    remaining = sorted(entry.name for entry in root.iterdir())
    root_removed = False
    if not remaining:
        root.rmdir()
        root_removed = True
    return RemovalResult(
        root=root,
        removed_files=tuple(removed_files),
        preserved_entries=tuple(remaining),
        root_removed=root_removed,
    )
