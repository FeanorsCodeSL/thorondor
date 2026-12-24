from __future__ import annotations

import argparse
import copy
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHECKOUT_COMPOSE = ROOT / "docker-compose.yml"
DEFAULT_PACKAGED_COMPOSE = ROOT / "thorondor_cli" / "assets" / "docker-compose.yml"

EXPECTED_ORCHESTRATOR_BUILD = {
    "context": ".",
    "dockerfile": "orchestrator/Dockerfile",
}
EXPECTED_ORCHESTRATOR_IMAGE = "${THORONDOR_ORCHESTRATOR_IMAGE}"
CRAWL4AI_DIGEST_PATTERN = re.compile(r"^unclecode/crawl4ai@sha256:[0-9a-f]{64}$")
EXPECTED_CRAWL4AI_PACKAGED_IMAGE = "${THORONDOR_CRAWL4AI_IMAGE}"
EXPECTED_SEARXNG_CHECKOUT_VOLUMES = [
    {
        "type": "bind",
        "source": "./searxng",
        "target": "/etc/searxng",
        "read_only": False,
    }
]
EXPECTED_SEARXNG_PACKAGED_VOLUMES = [
    {
        "type": "volume",
        "source": "${THORONDOR_SEARXNG_CONFIG_DIR}",
        "target": "/etc/searxng",
        "read_only": True,
    }
]


def _load_via_docker_compose(path: Path) -> dict[str, Any]:
    completed = subprocess.run(
        [
            "docker",
            "compose",
            "-f",
            str(path),
            "config",
            "--no-interpolate",
            "--no-path-resolution",
            "--format",
            "json",
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    loaded = json.loads(completed.stdout)
    project_name = loaded.get("name")
    for section_name in ("networks", "volumes"):
        section = loaded.get(section_name)
        if isinstance(section, dict) and isinstance(project_name, str):
            for key, value in section.items():
                if isinstance(value, dict) and value.get("name") == f"{project_name}_{key}":
                    value.pop("name", None)
    return loaded


def load_compose_file(path: Path) -> dict[str, Any]:
    try:
        import yaml
    except ImportError:
        return _load_via_docker_compose(path)
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} did not parse to a Compose mapping")
    return loaded


def _normalize_networks_field(value: Any) -> Any:
    if isinstance(value, list):
        return {str(name): {} for name in value}
    if isinstance(value, dict):
        return {
            str(name): ({} if options is None else copy.deepcopy(options))
            for name, options in value.items()
        }
    return copy.deepcopy(value)


def _normalize_environment_field(value: Any) -> Any:
    if isinstance(value, list):
        result: dict[str, Any] = {}
        for item in value:
            if isinstance(item, str) and "=" in item:
                key, raw_value = item.split("=", 1)
                result[key] = raw_value
            else:
                result[str(item)] = None
        return result
    if isinstance(value, dict):
        return {str(key): copy.deepcopy(val) for key, val in value.items()}
    return copy.deepcopy(value)


def _short_volume_type(source: str) -> str:
    if source.startswith((".", "/", "~", "\\")) or "/" in source or "\\" in source:
        return "bind"
    return "volume"


def _normalize_volume_entry(entry: Any) -> Any:
    if isinstance(entry, str):
        parts = entry.split(":")
        if len(parts) in (2, 3):
            source, target = parts[0], parts[1]
            mode = parts[2] if len(parts) == 3 else ""
            result: dict[str, Any] = {
                "type": _short_volume_type(source),
                "source": source,
                "target": target,
                "read_only": mode == "ro",
            }
            if mode and mode not in {"ro", "rw"}:
                result["mode"] = mode
            return result
        return entry
    if isinstance(entry, dict):
        normalized = copy.deepcopy(entry)
        if "read_only" not in normalized:
            normalized["read_only"] = False
        if normalized.get("volume") == {}:
            normalized.pop("volume", None)
        if normalized.get("bind") == {"create_host_path": True}:
            normalized.pop("bind", None)
        return normalized
    return copy.deepcopy(entry)


def _normalize_depends_on_field(value: Any) -> Any:
    if isinstance(value, list):
        return {str(name): {"condition": "service_started"} for name in value}
    if isinstance(value, dict):
        return {
            str(name): ({} if options is None else copy.deepcopy(options))
            for name, options in value.items()
        }
    return copy.deepcopy(value)


def _normalize_service(service: Any) -> Any:
    if not isinstance(service, dict):
        return copy.deepcopy(service)
    normalized = copy.deepcopy(service)
    if "networks" in normalized:
        normalized["networks"] = _normalize_networks_field(normalized["networks"])
    if "environment" in normalized:
        normalized["environment"] = _normalize_environment_field(normalized["environment"])
    if "volumes" in normalized and isinstance(normalized["volumes"], list):
        normalized["volumes"] = [_normalize_volume_entry(item) for item in normalized["volumes"]]
    if "depends_on" in normalized:
        normalized["depends_on"] = _normalize_depends_on_field(normalized["depends_on"])
    return normalized


def _normalize_top_level_mapping(value: Any) -> Any:
    if not isinstance(value, dict):
        return copy.deepcopy(value)
    return {
        str(key): ({} if definition is None else copy.deepcopy(definition))
        for key, definition in value.items()
    }


def _normalize_compose(document: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for key, value in document.items():
        if isinstance(key, str) and key.startswith("x-"):
            continue
        if key == "services" and isinstance(value, dict):
            normalized[key] = {
                str(name): _normalize_service(definition)
                for name, definition in value.items()
            }
        elif key in {"networks", "volumes"}:
            normalized[key] = _normalize_top_level_mapping(value)
        else:
            normalized[key] = copy.deepcopy(value)
    return normalized


def _check_allowlist(
    checkout_services: dict[str, Any],
    packaged_services: dict[str, Any],
) -> list[str]:
    errors: list[str] = []

    if "orchestrator" in checkout_services and "orchestrator" in packaged_services:
        checkout_orch = checkout_services["orchestrator"]
        packaged_orch = packaged_services["orchestrator"]
        if isinstance(checkout_orch, dict) and isinstance(packaged_orch, dict):
            if checkout_orch.get("build") != EXPECTED_ORCHESTRATOR_BUILD:
                errors.append(
                    "services.orchestrator.build in checkout Compose must equal "
                    f"{EXPECTED_ORCHESTRATOR_BUILD!r}"
                )
            if "image" in checkout_orch:
                errors.append("services.orchestrator in checkout Compose must not declare image")
            if packaged_orch.get("image") != EXPECTED_ORCHESTRATOR_IMAGE:
                errors.append(
                    "services.orchestrator.image in packaged Compose must equal "
                    f"{EXPECTED_ORCHESTRATOR_IMAGE!r}"
                )
            if "build" in packaged_orch:
                errors.append("services.orchestrator in packaged Compose must not declare build")
            checkout_orch.pop("build", None)
            checkout_orch.pop("image", None)
            packaged_orch.pop("build", None)
            packaged_orch.pop("image", None)

    if "crawl4ai" in checkout_services and "crawl4ai" in packaged_services:
        checkout_crawl = checkout_services["crawl4ai"]
        packaged_crawl = packaged_services["crawl4ai"]
        if isinstance(checkout_crawl, dict) and isinstance(packaged_crawl, dict):
            checkout_image = checkout_crawl.get("image")
            if not isinstance(checkout_image, str) or not CRAWL4AI_DIGEST_PATTERN.fullmatch(
                checkout_image
            ):
                errors.append(
                    "services.crawl4ai.image in checkout Compose must be a digest-pinned "
                    "unclecode/crawl4ai@sha256:... reference"
                )
            if packaged_crawl.get("image") != EXPECTED_CRAWL4AI_PACKAGED_IMAGE:
                errors.append(
                    "services.crawl4ai.image in packaged Compose must equal "
                    f"{EXPECTED_CRAWL4AI_PACKAGED_IMAGE!r}"
                )
            checkout_crawl.pop("image", None)
            packaged_crawl.pop("image", None)

    if "searxng" in checkout_services and "searxng" in packaged_services:
        checkout_searxng = checkout_services["searxng"]
        packaged_searxng = packaged_services["searxng"]
        if isinstance(checkout_searxng, dict) and isinstance(packaged_searxng, dict):
            if checkout_searxng.get("volumes") != EXPECTED_SEARXNG_CHECKOUT_VOLUMES:
                errors.append(
                    "services.searxng.volumes in checkout Compose must equal "
                    f"{EXPECTED_SEARXNG_CHECKOUT_VOLUMES!r}"
                )
            if packaged_searxng.get("volumes") != EXPECTED_SEARXNG_PACKAGED_VOLUMES:
                errors.append(
                    "services.searxng.volumes in packaged Compose must equal "
                    f"{EXPECTED_SEARXNG_PACKAGED_VOLUMES!r}"
                )
            checkout_searxng.pop("volumes", None)
            packaged_searxng.pop("volumes", None)

    return errors


def _diff_values(left: Any, right: Any, path: str) -> list[str]:
    if type(left) is not type(right):
        return [f"{path}: checkout={left!r} != packaged={right!r}"]
    if isinstance(left, dict):
        errors: list[str] = []
        for key in sorted(set(left) | set(right)):
            child_path = f"{path}.{key}" if path else str(key)
            if key not in left:
                errors.append(f"{child_path}: only present in packaged Compose ({right[key]!r})")
            elif key not in right:
                errors.append(f"{child_path}: only present in checkout Compose ({left[key]!r})")
            else:
                errors.extend(_diff_values(left[key], right[key], child_path))
        return errors
    if isinstance(left, list):
        if left != right:
            return [f"{path}: checkout={left!r} != packaged={right!r}"]
        return []
    if left != right:
        return [f"{path}: checkout={left!r} != packaged={right!r}"]
    return []


def validate_parity(checkout: dict[str, Any], packaged: dict[str, Any]) -> list[str]:
    left = _normalize_compose(checkout)
    right = _normalize_compose(packaged)
    errors: list[str] = []

    left_services = left.get("services")
    right_services = right.get("services")
    if not isinstance(left_services, dict) or not isinstance(right_services, dict):
        return ["both Compose files must define a services mapping"]

    errors.extend(_check_allowlist(left_services, right_services))
    errors.extend(_diff_values(left, right, ""))
    return errors


def validate_files(
    checkout_path: Path = DEFAULT_CHECKOUT_COMPOSE,
    packaged_path: Path = DEFAULT_PACKAGED_COMPOSE,
) -> list[str]:
    return validate_parity(load_compose_file(checkout_path), load_compose_file(packaged_path))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, default=DEFAULT_CHECKOUT_COMPOSE)
    parser.add_argument("--packaged", type=Path, default=DEFAULT_PACKAGED_COMPOSE)
    args = parser.parse_args(argv)
    errors = validate_files(args.checkout, args.packaged)
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
