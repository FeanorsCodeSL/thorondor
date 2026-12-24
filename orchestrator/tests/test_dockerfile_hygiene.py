from __future__ import annotations

import ast
import importlib
import importlib.util
import re
import shlex
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE_PATH = ROOT / "orchestrator" / "Dockerfile"
DOCKERIGNORE_PATH = ROOT / ".dockerignore"

FORBIDDEN_IMAGE_PATHS = (
    "orchestrator/fakes.py",
    "orchestrator/tests",
    "orchestrator/tests/__init__.py",
    "orchestrator/tests/test_app_rest.py",
    "orchestrator/tests/fixtures/web_intelligence/static-page.html",
    "orchestrator/tests/golden/search-response-schema.json",
    "scripts/mcp_conformance_profile.py",
    "scripts/run_mcp_conformance.py",
    "orchestrator/__pycache__/app.cpython-313.pyc",
    "orchestrator/clients/__pycache__/searxng_client.cpython-313.pyc",
    ".env",
    "thorondor_cli/app.py",
    "thorondor_cli/tests/test_app_cli.py",
)

FORBIDDEN_IMPORT_ROOTS = (
    "orchestrator.fakes",
    "orchestrator.tests",
    "orchestrator.mcp_conformance_profile",
    "scripts",
)


@dataclass(frozen=True)
class DockerignoreRule:
    pattern: str
    negated: bool
    regex: re.Pattern[str]


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    normalized = pattern.strip().strip("/")
    parts: list[str] = []
    index = 0
    while index < len(normalized):
        if normalized.startswith("**/", index):
            parts.append("(?:.*/)?")
            index += 3
        elif normalized.startswith("/**", index) and index + 3 == len(normalized):
            parts.append("(?:/.*)?")
            index += 3
        elif normalized.startswith("**", index):
            parts.append(".*")
            index += 2
        elif normalized[index] == "*":
            parts.append("[^/]*")
            index += 1
        elif normalized[index] == "?":
            parts.append("[^/]")
            index += 1
        elif normalized[index] == "[" and (closing := normalized.find("]", index + 2)) != -1:
            body = normalized[index + 1 : closing].replace("\\", "\\\\")
            if body.startswith("!"):
                parts.append("[^" + body[1:] + "]")
            else:
                parts.append("[" + body + "]")
            index = closing + 1
        else:
            parts.append(re.escape(normalized[index]))
            index += 1
    return re.compile("".join(parts))


def _parse_dockerignore(text: str) -> tuple[DockerignoreRule, ...]:
    rules: list[DockerignoreRule] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        negated = line.startswith("!")
        pattern = line[1:].strip() if negated else line
        if not pattern:
            continue
        rules.append(
            DockerignoreRule(
                pattern=pattern,
                negated=negated,
                regex=_glob_to_regex(pattern),
            )
        )
    return tuple(rules)


def _is_ignored(rules: tuple[DockerignoreRule, ...], relative_posix_path: str) -> bool:
    parts = PurePosixPath(relative_posix_path).parts
    candidates = ["/".join(parts[:length]) for length in range(1, len(parts) + 1)]
    ignored = False
    for rule in rules:
        if any(rule.regex.fullmatch(candidate) for candidate in candidates):
            ignored = not rule.negated
    return ignored


def _dockerfile_copy_sources(dockerfile_text: str, root: Path) -> tuple[set[str], list[str]]:
    copied: set[str] = set()
    unmatched_patterns: list[str] = []
    for instruction in dockerfile_text.replace("\\\n", " ").splitlines():
        stripped = instruction.strip()
        if not stripped.startswith("COPY "):
            continue
        positional = [part for part in shlex.split(stripped)[1:] if not part.startswith("--")]
        sources = positional[:-1]
        for pattern in sources:
            matches = sorted(root.glob(pattern))
            if not matches:
                unmatched_patterns.append(pattern)
                continue
            for source in matches:
                if source.is_file():
                    copied.add(source.relative_to(root).as_posix())
                    continue
                for child in source.rglob("*"):
                    if child.is_file() and "__pycache__" not in child.parts:
                        copied.add(child.relative_to(root).as_posix())
    return copied, unmatched_patterns


def _expected_runtime_files(root: Path) -> set[str]:
    expected = {
        "orchestrator/requirements.lock",
        "thorondor_contracts.py",
        "thorondor_mcp.py",
        "thorondor_cli/__init__.py",
        "thorondor_cli/mcp_proxy.py",
    }
    orchestrator_root = root / "orchestrator"
    for path in orchestrator_root.rglob("*.py"):
        rel = path.relative_to(root).as_posix()
        if "__pycache__" in path.parts:
            continue
        if rel == "orchestrator/fakes.py" or rel.startswith("orchestrator/tests/"):
            continue
        expected.add(rel)
    return expected


def _hygiene_violations(
    dockerfile_text: str, dockerignore_text: str, root: Path
) -> list[str]:
    violations: list[str] = []
    rules = _parse_dockerignore(dockerignore_text)
    raw_copied, unmatched = _dockerfile_copy_sources(dockerfile_text, root)
    expected = _expected_runtime_files(root)

    for pattern in unmatched:
        violations.append(f"unmatched COPY source pattern: {pattern}")

    for path in sorted(raw_copied):
        if (
            path == "orchestrator/fakes.py"
            or path == "orchestrator/mcp_conformance_profile.py"
            or path.startswith("orchestrator/tests/")
            or path.startswith("scripts/")
            or path == "orchestrator/Dockerfile"
            or path == "orchestrator/requirements-dev.lock"
        ):
            violations.append(f"Dockerfile COPY includes forbidden path: {path}")

    for path in FORBIDDEN_IMAGE_PATHS:
        if not _is_ignored(rules, path):
            violations.append(f".dockerignore does not exclude forbidden path: {path}")

    for path in sorted(expected):
        if _is_ignored(rules, path):
            violations.append(f".dockerignore excludes required runtime file: {path}")

    effective_copied = {path for path in raw_copied if not _is_ignored(rules, path)}
    for missing in sorted(expected - effective_copied):
        violations.append(f"image is missing required runtime file: {missing}")
    for unexpected in sorted(effective_copied - expected):
        violations.append(f"image includes unexpected file: {unexpected}")

    return violations


def test_mcp_conformance_profile_lives_under_scripts_and_imports_cleanly():
    assert not (ROOT / "orchestrator" / "mcp_conformance_profile.py").exists()
    assert (ROOT / "scripts" / "mcp_conformance_profile.py").is_file()
    assert importlib.util.find_spec("orchestrator.mcp_conformance_profile") is None

    module = importlib.import_module("scripts.mcp_conformance_profile")

    assert module.PROFILE_PATH.resolve() == (
        ROOT / "tools" / "mcp-conformance" / "profile.json"
    ).resolve()
    assert module.load_profile()["protocol_version"] == "2026-07-28"


def test_dockerignore_excludes_non_runtime_paths_and_allows_runtime_files():
    rules = _parse_dockerignore(DOCKERIGNORE_PATH.read_text(encoding="utf-8"))

    for forbidden in FORBIDDEN_IMAGE_PATHS:
        assert _is_ignored(rules, forbidden), f"expected .dockerignore to exclude {forbidden}"

    for required in sorted(_expected_runtime_files(ROOT)):
        assert not _is_ignored(rules, required), f"expected .dockerignore to allow {required}"


def test_orchestrator_dockerfile_and_dockerignore_ship_only_runtime_files():
    dockerfile_text = DOCKERFILE_PATH.read_text(encoding="utf-8")
    dockerignore_text = DOCKERIGNORE_PATH.read_text(encoding="utf-8")

    assert _hygiene_violations(dockerfile_text, dockerignore_text, ROOT) == []

    copied, _ = _dockerfile_copy_sources(dockerfile_text, ROOT)
    assert {
        "orchestrator/app.py",
        "orchestrator/chunking/__init__.py",
        "orchestrator/chunking/service.py",
        "orchestrator/clients/__init__.py",
        "orchestrator/clients/crawl4ai_client.py",
        "orchestrator/requirements.lock",
        "thorondor_contracts.py",
        "thorondor_mcp.py",
        "thorondor_cli/__init__.py",
        "thorondor_cli/mcp_proxy.py",
    } <= copied


def test_orchestrator_dockerfile_directory_copies_grant_search_bit():
    collapsed = DOCKERFILE_PATH.read_text(encoding="utf-8").replace("\\\n", " ")
    modes = {
        directory: int(mode, 8)
        for mode, directory in re.findall(
            r"^COPY .*--chmod=(\d+) .* (\S+/)$", collapsed, re.MULTILINE
        )
    }

    assert {
        "./orchestrator/",
        "./orchestrator/chunking/",
        "./orchestrator/clients/",
        "./thorondor_cli/",
    } <= set(modes)
    assert [directory for directory, mode in modes.items() if not mode & 0o001] == []


def test_runtime_image_python_files_do_not_import_excluded_modules():
    dockerfile_text = DOCKERFILE_PATH.read_text(encoding="utf-8")
    dockerignore_text = DOCKERIGNORE_PATH.read_text(encoding="utf-8")
    rules = _parse_dockerignore(dockerignore_text)
    copied, _ = _dockerfile_copy_sources(dockerfile_text, ROOT)
    runtime_py = [
        path for path in sorted(copied) if path.endswith(".py") and not _is_ignored(rules, path)
    ]

    forbidden_imports: list[tuple[str, str]] = []
    for rel_path in runtime_py:
        tree = ast.parse((ROOT / rel_path).read_text(encoding="utf-8"), filename=rel_path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                names = [module] + [
                    f"{module}.{alias.name}" if module else alias.name for alias in node.names
                ]
            else:
                continue
            for name in names:
                if any(
                    name == root or name.startswith(f"{root}.") for root in FORBIDDEN_IMPORT_ROOTS
                ):
                    forbidden_imports.append((rel_path, name))

    assert forbidden_imports == []


def test_hygiene_check_rejects_wholesale_orchestrator_copy_and_unignored_exclusions():
    dockerfile_text = DOCKERFILE_PATH.read_text(encoding="utf-8")
    dockerignore_text = DOCKERIGNORE_PATH.read_text(encoding="utf-8")

    wholesale_dockerfile = (
        dockerfile_text
        + "\nCOPY --chown=appuser:appuser --chmod=0555 orchestrator/ ./orchestrator/\n"
    )
    wholesale_violations = _hygiene_violations(wholesale_dockerfile, dockerignore_text, ROOT)
    assert any("orchestrator/fakes.py" in item for item in wholesale_violations)
    assert any("orchestrator/tests/" in item for item in wholesale_violations)

    fakes_dockerfile = (
        dockerfile_text
        + "\nCOPY --chown=appuser:appuser --chmod=0555 orchestrator/fakes.py ./orchestrator/\n"
    )
    fakes_violations = _hygiene_violations(fakes_dockerfile, dockerignore_text, ROOT)
    assert any("orchestrator/fakes.py" in item for item in fakes_violations)

    missing_fakes_ignore = "\n".join(
        line for line in dockerignore_text.splitlines() if line.strip() != "orchestrator/fakes.py"
    )
    assert any(
        "orchestrator/fakes.py" in item
        for item in _hygiene_violations(dockerfile_text, missing_fakes_ignore, ROOT)
    )

    missing_tests_ignore = "\n".join(
        line
        for line in dockerignore_text.splitlines()
        if not line.strip().startswith("orchestrator/tests")
    )
    assert any(
        "orchestrator/tests/" in item
        for item in _hygiene_violations(dockerfile_text, missing_tests_ignore, ROOT)
    )

    scripts_dockerfile = (
        dockerfile_text
        + "\nCOPY --chown=appuser:appuser --chmod=0444 scripts/mcp_conformance_profile.py ./orchestrator/\n"
    )
    assert any(
        "scripts/mcp_conformance_profile.py" in item
        for item in _hygiene_violations(scripts_dockerfile, dockerignore_text, ROOT)
    )


def _runtime_packaging_cleanup_violations(dockerfile_text: str) -> list[str]:
    collapsed = dockerfile_text.replace("\\\n", " ")
    install_runs = [
        line.strip()
        for line in collapsed.splitlines()
        if line.strip().startswith("RUN ") and "requirements.lock" in line
    ]
    if not install_runs:
        return ["Dockerfile has no RUN instruction installing requirements.lock"]

    install_run = install_runs[0]
    required_fragments = (
        ("pip uninstall", "Dockerfile must uninstall pip in the install layer"),
        ("/usr/local/bin/pip*", "Dockerfile must remove /usr/local/bin/pip* binaries"),
        (
            "/usr/local/lib/python*/site-packages/pip*",
            "Dockerfile must remove pip from site-packages",
        ),
        (
            "/usr/local/lib/python*/ensurepip",
            "Dockerfile must remove bundled ensurepip wheels",
        ),
    )
    return [message for fragment, message in required_fragments if fragment not in install_run]


def test_orchestrator_dockerfile_strips_pip_and_ensurepip_from_runtime_image():
    dockerfile_text = DOCKERFILE_PATH.read_text(encoding="utf-8")

    assert _runtime_packaging_cleanup_violations(dockerfile_text) == []


def test_packaging_cleanup_check_rejects_unstripped_dockerfile():
    unstripped = (
        "FROM python:3.13-slim\n"
        "COPY orchestrator/requirements.lock ./requirements.lock\n"
        "RUN pip install --no-cache-dir -r requirements.lock\n"
    )

    violations = _runtime_packaging_cleanup_violations(unstripped)

    assert len(violations) == 4
