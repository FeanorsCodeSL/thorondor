from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import httpx
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version


Run = Callable[[Sequence[str], Path], str]

SERVICES = ("orchestrator", "semantic-chunking-service")
RUNTIME_REQUIREMENTS = "requirements.txt"
DEVELOPMENT_REQUIREMENTS = "requirements-dev.txt"
REQUIREMENT_FILES = tuple(
    f"{service}/{name}"
    for service in SERVICES
    for name in (RUNTIME_REQUIREMENTS, DEVELOPMENT_REQUIREMENTS)
)
SERVICE_LOCKS = {
    f"{service}/{lock}": tuple(f"{service}/{name}" for name in names)
    for service in SERVICES
    for lock, names in (
        ("requirements.lock", (RUNTIME_REQUIREMENTS,)),
        ("requirements-dev.lock", (RUNTIME_REQUIREMENTS, DEVELOPMENT_REQUIREMENTS)),
    )
}
PROJECT = "pyproject.toml"
PROJECT_LOCK = "uv.lock"
SHARED_REQUIREMENTS = "shared.in"
SHARED_LOCK = "shared.lock"
COMPILE_OPTIONS = (
    "--python-version",
    "3.13",
    "--python-platform",
    "linux",
    "--prerelease",
    "disallow",
    "--no-header",
    "--no-annotate",
    "--quiet",
)

UPSTREAM_COMPONENTS = "docs/specification/deployment/upstream-components.md"
THIRD_PARTY_NOTICES = "THIRD-PARTY-NOTICES.md"
WORKFLOWS = ".github/workflows/"
CONFORMANCE_MANIFEST = "tools/mcp-conformance/package.json"
CONFORMANCE_PACKAGE = "@modelcontextprotocol/conformance"
NODE_VERSION_FILE = "tools/mcp-conformance/.nvmrc"
UNCHANGED_FOLDERS = ("docs/", "plans/", WORKFLOWS)
UNCHANGED_SUFFIXES = (".md", ".lock")

MANIFEST_TYPES = ", ".join(
    (
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    )
)
DIGEST_PATTERN = re.compile(r"sha256:[0-9a-f]{64}")
VERSION_TEXT_PATTERN = re.compile(r"[\w.+-]{1,64}")
RELEASE_TAG_PATTERN = re.compile(r"v?\d+\.\d+\.\d+")
PINNED_REQUIREMENT_PATTERN = re.compile(
    r"(?P<name>[A-Za-z0-9][\w.-]*)(?P<extras>\[[^\]]*\])?(?P<operator>==|>=)(?P<version>\d[\w.]*)"
)
LOCKED_REQUIREMENT_PATTERN = re.compile(r"^(?P<name>[\w.-]+)==(?P<version>\S+)", re.MULTILINE)
ACTION_PATTERN = re.compile(
    r"^\s*(?:-\s+)?uses:\s*(?P<repository>[\w.-]+/[\w.-]+)(?:/[\w./-]+)?@(?P<reference>[\w./-]+)",
    re.MULTILINE,
)
TEST_RESULT_PATTERN = re.compile(r"^## Test result\n(?:(?!## ).*\n)*(?=## )", re.MULTILINE)
OUTCOMES = {"success": "Passed", "failure": "**Failed**"}

VERSION_PLACEHOLDER = "{version}"
IMAGE_VERSION_LABEL = "org.opencontainers.image.version"


class UpdateError(Exception):
    pass


@dataclass(frozen=True)
class Registry:
    api: str
    token_url: str
    service: str


REGISTRIES = {
    "docker.io": Registry(
        "https://registry-1.docker.io", "https://auth.docker.io/token", "registry.docker.io"
    ),
    "ghcr.io": Registry("https://ghcr.io", "https://ghcr.io/token", "ghcr.io"),
}


@dataclass(frozen=True)
class TrackedImage:
    component: str
    notice: str
    repository: str
    followed_tag: str
    version_key: str

    @property
    def reference_pattern(self) -> re.Pattern[str]:
        return re.compile(
            rf"(?<![\w./-]){re.escape(self.repository)}(?::(?P<tag>[\w.-]+))?"
            rf"@(?P<digest>{DIGEST_PATTERN.pattern})"
        )


IMAGES = (
    TrackedImage(
        "Python base image", "Python base image", "python", "3.13-slim", "PYTHON_VERSION"
    ),
    TrackedImage(
        "Crawl4AI", "Crawl4AI", "unclecode/crawl4ai", VERSION_PLACEHOLDER, "c4ai.version"
    ),
    TrackedImage(
        "Text Embeddings Inference",
        "Hugging Face Text Embeddings Inference",
        "ghcr.io/huggingface/text-embeddings-inference",
        VERSION_PLACEHOLDER,
        IMAGE_VERSION_LABEL,
    ),
    TrackedImage(
        "llama.cpp",
        "llama.cpp server",
        "ghcr.io/ggml-org/llama.cpp",
        f"server-{VERSION_PLACEHOLDER}",
        IMAGE_VERSION_LABEL,
    ),
    TrackedImage(
        "SearXNG",
        "SearXNG",
        "searxng/searxng",
        "latest",
        IMAGE_VERSION_LABEL,
    ),
)


@dataclass(frozen=True)
class ImageChange:
    image: TrackedImage
    pinned: Mapping[str, str]
    version: str
    tag: str
    digest: str
    paths: tuple[str, ...]


@dataclass(frozen=True)
class PackageChange:
    name: str
    old: tuple[str, ...]
    new: tuple[str, ...]
    direct: bool


@dataclass(frozen=True)
class RemainingVersion:
    name: str
    pinned: str
    newest: str
    place: str


@dataclass(frozen=True)
class PythonResolution:
    texts: Mapping[str, str]
    changes: tuple[PackageChange, ...]
    direct: Mapping[str, str]


def run_command(command: Sequence[str], folder: Path) -> str:
    return subprocess.run(
        command, cwd=folder, check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout


def _read(path: Path) -> str:
    with path.open(encoding="utf-8", newline="") as file:
        return file.read()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


def _version(text: str) -> Version | None:
    try:
        return Version(text)
    except InvalidVersion:
        return None


def _stable(text: str) -> Version | None:
    version = _version(text)
    return None if version is None or version.is_prerelease else version


def _image_release(text: str) -> Version | None:
    return _version(text.partition("-")[0])


def _joined(items: Iterable[str]) -> str:
    return ", ".join(f"`{item}`" for item in items)


class Upstream:
    def __init__(self, client: httpx.Client, run: Run) -> None:
        self._client = client
        self._run = run
        self._tokens: dict[str, str] = {}

    def _request(
        self,
        url: str,
        *,
        method: str = "GET",
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        try:
            response = self._client.request(method, url, params=params, headers=headers)
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise UpdateError(f"{url}: {error}") from error
        return response

    def _registry_request(
        self, repository: str, path: str, method: str = "GET"
    ) -> httpx.Response:
        host, separator, name = repository.partition("/")
        if not separator or "." not in host:
            host, name = "docker.io", repository if separator else f"library/{repository}"
        registry = REGISTRIES[host]
        if repository not in self._tokens:
            self._tokens[repository] = self._request(
                registry.token_url,
                params={"service": registry.service, "scope": f"repository:{name}:pull"},
            ).json()["token"]
        address = path if path.startswith("/v2/") else f"/v2/{name}/{path}"
        return self._request(
            f"{registry.api}{address}",
            method=method,
            headers={
                "Authorization": f"Bearer {self._tokens[repository]}",
                "Accept": MANIFEST_TYPES,
            },
        )

    def image_tags(self, repository: str) -> list[str]:
        tags: list[str] = []
        path: str | None = "tags/list?n=1000"
        while path:
            response = self._registry_request(repository, path)
            tags += response.json()["tags"] or []
            following = response.links.get("next")
            path = response.url.join(following["url"]).raw_path.decode() if following else None
        return tags

    def image_digest(self, repository: str, tag: str) -> str:
        response = self._registry_request(repository, f"manifests/{tag}", "HEAD")
        digest = response.headers.get("docker-content-digest", "")
        if not DIGEST_PATTERN.fullmatch(digest):
            raise UpdateError(f"{repository}:{tag}: the registry names no digest")
        return digest

    def image_version(self, image: TrackedImage, digest: str) -> str:
        manifest = self._registry_request(image.repository, f"manifests/{digest}").json()
        if "manifests" in manifest:
            platforms = {
                (item["platform"]["os"], item["platform"]["architecture"]): item["digest"]
                for item in manifest["manifests"]
            }
            platform = platforms.get(("linux", "amd64"))
            if platform is None:
                raise UpdateError(f"{image.repository}@{digest}: no image for linux/amd64")
            manifest = self._registry_request(image.repository, f"manifests/{platform}").json()
        blob = self._registry_request(image.repository, f"blobs/{manifest['config']['digest']}")
        settings = blob.json()["config"]
        variables = (item.partition("=") for item in settings.get("Env") or [])
        facts = {name: value for name, _, value in variables}
        facts |= settings.get("Labels") or {}
        version = facts.get(image.version_key, "")
        if not VERSION_TEXT_PATTERN.fullmatch(version):
            raise UpdateError(f"{image.repository}@{digest}: no version in {image.version_key}")
        return version

    def package_version(self, name: str) -> Version | None:
        package = self._request(f"https://pypi.org/pypi/{name}/json").json()
        return _stable(package["info"]["version"])

    def npm_version(self, name: str) -> Version | None:
        address = f"https://registry.npmjs.org/{name.replace('/', '%2F')}/latest"
        return _stable(self._request(address).json()["version"])

    def node_version(self) -> Version | None:
        releases = self._request("https://nodejs.org/dist/index.json").json()
        supported = [_stable(release["version"]) for release in releases if release["lts"]]
        return max(filter(None, supported), default=None)

    def release_tags(self, repository: str, folder: Path) -> dict[str, str]:
        listing = self._run(
            ["git", "ls-remote", "--tags", f"https://github.com/{repository}"], folder
        )
        commits: dict[str, str] = {}
        for line in listing.splitlines():
            commit, _, reference = line.partition("\t")
            tag = reference.removeprefix("refs/tags/")
            if RELEASE_TAG_PATTERN.fullmatch(tag.removesuffix("^{}")):
                commits[tag] = commit
        return {
            tag: commits.get(f"{tag}^{{}}", commit)
            for tag, commit in commits.items()
            if not tag.endswith("^{}")
        }


def _tracked_texts(root: Path, run: Run) -> dict[str, str]:
    texts: dict[str, str] = {}
    for name in filter(None, run(["git", "ls-files", "-z"], root).split("\0")):
        try:
            texts[name] = _read(root / name)
        except (UnicodeDecodeError, FileNotFoundError):
            continue
    return texts


def _followed_tag(image: TrackedImage, upstream: Upstream) -> tuple[str, str | None]:
    prefix, placeholder, suffix = image.followed_tag.partition(VERSION_PLACEHOLDER)
    if not placeholder:
        return image.followed_tag, None
    pattern = re.compile(
        rf"{re.escape(prefix)}({RELEASE_TAG_PATTERN.pattern}){re.escape(suffix)}"
    )
    versions = {
        match[1]: tag
        for tag in upstream.image_tags(image.repository)
        if (match := pattern.fullmatch(tag))
    }
    if not versions:
        raise UpdateError(f"{image.repository}: no tag of the form {image.followed_tag}")
    newest = max(versions, key=Version)
    return versions[newest], newest


def _image_change(
    image: TrackedImage, texts: Mapping[str, str], upstream: Upstream
) -> ImageChange | None:
    pinned = {
        path: {match["digest"] for match in image.reference_pattern.finditer(text)}
        for path, text in texts.items()
    }
    digests = sorted(set().union(*pinned.values()))
    if not digests:
        raise UpdateError(f"{image.repository}: no file pins it by digest")
    tag, version = _followed_tag(image, upstream)
    digest = upstream.image_digest(image.repository, tag)
    if digests == [digest]:
        return None
    version = version or upstream.image_version(image, digest)
    versions = {item: upstream.image_version(image, item) for item in digests}
    release = _image_release(version)
    known = [found for item in versions.values() if (found := _image_release(item))]
    if release is None:
        raise UpdateError(f"{image.repository}:{tag}: {version} is not a version")
    if release.is_prerelease or any(release < item for item in known):
        return None
    paths = tuple(path for path, found in pinned.items() if found)
    return ImageChange(image, versions, version, tag, digest, paths)


def _with_image(text: str, change: ImageChange) -> str:
    return change.image.reference_pattern.sub(
        lambda match: (
            f"{change.image.repository}{f':{change.tag}' if match['tag'] else ''}@{change.digest}"
        ),
        text,
    )


def _declared_requirements(texts: Mapping[str, str]) -> list[str]:
    project = tomllib.loads(texts[PROJECT])["project"]
    lines = (
        line.split("#", 1)[0].strip()
        for name in REQUIREMENT_FILES
        for line in texts[name].splitlines()
    )
    return [
        *filter(None, lines),
        *project["dependencies"],
        *(item for group in project["optional-dependencies"].values() for item in group),
    ]


def _raised(text: str, versions: Mapping[str, str]) -> str:
    def raise_pin(match: re.Match[str]) -> str:
        version = versions.get(canonicalize_name(match["name"]))
        if version is None or Version(version) <= Version(match["version"]):
            return match[0]
        return f"{match['name']}{match['extras'] or ''}{match['operator']}{version}"

    return PINNED_REQUIREMENT_PATTERN.sub(raise_pin, text)


def _locked_versions(name: str, text: str) -> set[tuple[str, str]]:
    if name == PROJECT_LOCK:
        return {
            (canonicalize_name(package["name"]), package["version"])
            for package in tomllib.loads(text)["package"]
            if "editable" not in package.get("source", {})
        }
    return {
        (canonicalize_name(match["name"]), match["version"])
        for match in LOCKED_REQUIREMENT_PATTERN.finditer(text)
    }


def _resolve_python(texts: Mapping[str, str], run: Run) -> PythonResolution:
    declared = _declared_requirements(texts)
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)

        def run_uv(*arguments: str) -> None:
            run([sys.executable, "-m", "uv", *arguments], folder)

        def compile_lock(output: str, inputs: Sequence[str], *options: str) -> None:
            run_uv(
                "pip", "compile", *inputs, *options, *COMPILE_OPTIONS, "--output-file", output
            )

        floors = [
            PINNED_REQUIREMENT_PATTERN.sub(r"\g<name>\g<extras>>=\g<version>", item)
            for item in declared
        ]
        _write(folder / SHARED_REQUIREMENTS, "\n".join(floors) + "\n")
        compile_lock(SHARED_LOCK, (SHARED_REQUIREMENTS,))
        resolved = dict(_locked_versions(SHARED_LOCK, _read(folder / SHARED_LOCK)))

        updated = {
            name: _raised(texts[name], resolved) for name in (*REQUIREMENT_FILES, PROJECT)
        }
        for name, text in {**updated, PROJECT_LOCK: texts[PROJECT_LOCK]}.items():
            _write(folder / name, text)
        for lock, inputs in SERVICE_LOCKS.items():
            compile_lock(lock, inputs, "--constraints", SHARED_LOCK)
        run_uv("lock", "--upgrade", "--python", sys.executable, "--quiet")

        locks = {name: _read(folder / name) for name in (*SERVICE_LOCKS, PROJECT_LOCK)}

    before: dict[str, set[str]] = {}
    after: dict[str, set[str]] = {}
    for name, text in locks.items():
        old, new = _locked_versions(name, texts[name]), _locked_versions(name, text)
        for collected, versions in ((before, old), (after, new)):
            for package, version in versions:
                collected.setdefault(package, set()).add(version)
        if old == new and (name != PROJECT_LOCK or updated[PROJECT] == texts[PROJECT]):
            updated[name] = texts[name]
        else:
            updated[name] = text

    names = {canonicalize_name(Requirement(item).name) for item in declared}
    changes = tuple(
        PackageChange(
            name,
            tuple(sorted(before.get(name, ()), key=Version)),
            tuple(sorted(after.get(name, ()), key=Version)),
            name in names,
        )
        for name in sorted(before.keys() | after.keys())
        if before.get(name) != after.get(name)
    )
    return PythonResolution(updated, changes, {name: resolved[name] for name in sorted(names)})


def _remaining_packages(
    resolution: PythonResolution, upstream: Upstream
) -> Iterable[RemainingVersion]:
    for name, version in resolution.direct.items():
        newest = upstream.package_version(name)
        if newest and newest > Version(version):
            place = "Held back by its range or by another package"
            yield RemainingVersion(name, version, str(newest), place)


def _action_places(texts: Mapping[str, str]) -> dict[tuple[str, str], list[str]]:
    places: dict[tuple[str, str], list[str]] = {}
    for path, text in texts.items():
        if path.startswith(WORKFLOWS):
            for match in ACTION_PATTERN.finditer(text):
                paths = places.setdefault((match["repository"], match["reference"]), [])
                if path not in paths:
                    paths.append(path)
    return places


def _remaining_actions(
    root: Path, texts: Mapping[str, str], upstream: Upstream
) -> Iterable[RemainingVersion]:
    places = _action_places(texts)
    tags = {name: upstream.release_tags(name, root) for name in sorted({key[0] for key in places})}
    for (repository, reference), paths in sorted(places.items()):
        releases = tags[repository]
        if not releases:
            continue
        pinned = max(
            (tag for tag, commit in releases.items() if reference in (tag, commit)),
            key=Version,
            default=reference,
        )
        newest = max(releases, key=Version)
        known = _stable(pinned)
        if known is None or known < Version(newest):
            yield RemainingVersion(repository, pinned, newest, _joined(paths))


def _remaining_conformance_tools(
    texts: Mapping[str, str], upstream: Upstream
) -> Iterable[RemainingVersion]:
    runner = json.loads(texts[CONFORMANCE_MANIFEST])["dependencies"][CONFORMANCE_PACKAGE]
    newest_runner = upstream.npm_version(CONFORMANCE_PACKAGE)
    node = texts[NODE_VERSION_FILE].strip()
    for name, pinned, newest, path in (
        (CONFORMANCE_PACKAGE, runner, newest_runner, CONFORMANCE_MANIFEST),
        ("Node.js", node, upstream.node_version(), NODE_VERSION_FILE),
    ):
        if newest and newest > Version(pinned):
            yield RemainingVersion(name, pinned, str(newest), f"`{path}`")


def _facts(component: str, texts: Mapping[str, str]) -> list[str]:
    section = re.search(
        rf"^## {re.escape(component)}\n(.*?)(?=^## |\Z)",
        texts[UPSTREAM_COMPONENTS],
        re.MULTILINE | re.DOTALL,
    )
    if section is None:
        raise UpdateError(f"{UPSTREAM_COMPONENTS}: no section {component}")
    facts: list[str] = []
    for line in filter(None, map(str.strip, section[1].splitlines())):
        if set(line) <= set("|-: "):
            facts.pop()
        elif line.startswith("|"):
            fact, source = (cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:3])
            facts.append(f"{fact} ({source})")
        elif not re.fullmatch(r"`[^`]+`", line):
            facts.append(line)
    return facts


def _license_and_origin(notice: str, texts: Mapping[str, str]) -> str:
    row = re.search(
        rf"^\| {re.escape(notice)} \| (.+?) \| (.+?) \|$", texts[THIRD_PARTY_NOTICES], re.MULTILINE
    )
    if row is None:
        raise UpdateError(f"{THIRD_PARTY_NOTICES}: no row {notice}")
    return f"License: {row[1]}. Origin: {row[2]}"


def _mentions(
    texts: Mapping[str, str], names_old_version: Callable[[str], bool]
) -> list[str]:
    mentions: list[str] = []
    for path, text in texts.items():
        if not path.endswith(".md") or path.startswith("plans/"):
            continue
        lines = [
            str(number)
            for number, line in enumerate(text.splitlines(), start=1)
            if names_old_version(line)
        ]
        if lines:
            mentions.append(f"`{path}`, line{'s' if len(lines) > 1 else ''} {', '.join(lines)}")
    return mentions


def _version_pattern(versions: Iterable[str]) -> re.Pattern[str]:
    alternatives = "|".join(re.escape(version.removeprefix("v")) for version in versions)
    return re.compile(rf"(?<![\w.])v?(?:{alternatives})(?!\w|\.\d)")


def _image_mentions(change: ImageChange, texts: Mapping[str, str]) -> list[str]:
    versions = _version_pattern(change.pinned.values())
    return _mentions(
        texts,
        lambda line: (
            any(digest in line for digest in change.pinned) or versions.search(line) is not None
        ),
    )


def _package_mentions(change: PackageChange, texts: Mapping[str, str]) -> list[str]:
    versions = _version_pattern(change.old)
    return _mentions(
        texts, lambda line: change.name in line.lower() and versions.search(line) is not None
    )


def _table(header: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    return [
        f"| {' | '.join(header)} |",
        f"|{'---|' * len(header)}",
        *(f"| {' | '.join(row)} |" for row in rows),
        "",
    ]


def _package_row(change: PackageChange) -> tuple[str, str, str]:
    is_older = (
        change.old and change.new and Version(change.new[-1]) < Version(change.old[-1])
    )
    return (
        f"`{change.name}`",
        _joined(change.old) or "Not installed",
        (_joined(change.new) or "Removed") + (", older" if is_older else ""),
    )


def _render_remaining(remaining: Sequence[RemainingVersion]) -> list[str]:
    if not remaining:
        return []
    return [
        "## Newer versions that need work by hand",
        "",
        "This proposal does not contain them. A workflow may not edit workflow files, and the "
        "conformance tools change together, as "
        "`docs/specification/agent-interface/mcp-conformance.md` describes.",
        "",
        *_table(
            ("Name", "Pinned", "Newest", "Where"),
            (
                (
                    item.name if item.name == "Node.js" else f"`{item.name}`",
                    f"`{item.pinned}`",
                    f"`{item.newest}`",
                    item.place,
                )
                for item in remaining
            ),
        ),
    ]


def _render_confirmations(
    images: Sequence[ImageChange], packages: Sequence[PackageChange], texts: Mapping[str, str]
) -> list[str]:
    lines = ["## Confirm before you accept", ""]
    if images:
        lines += [
            "These facts were checked for the old image. Check each one for the new image, read "
            f"its release notes, and correct `{UPSTREAM_COMPONENTS}` with its `Last verified:` "
            f"line, and `{THIRD_PARTY_NOTICES}`, in this pull request.",
            "",
        ]
    for change in images:
        items = [
            *_facts(change.image.component, texts),
            _license_and_origin(change.image.notice, texts),
            *(f"Names the old version: {item}" for item in _image_mentions(change, texts)),
        ]
        lines += [
            f"### {change.image.component}",
            "",
            *(f"- [ ] {item}" for item in items),
            "",
        ]
    named = {change.name: _package_mentions(change, texts) for change in packages if change.direct}
    documents = [f"- [ ] `{name}`: {item}" for name, items in named.items() for item in items]
    if packages:
        lines += [
            "### Python packages",
            "",
            "- [ ] The release notes of each direct package name no change that affects Thorondor",
            *documents,
            "",
        ]
    return lines


def _render_proposal(
    images: Sequence[ImageChange],
    packages: Sequence[PackageChange],
    remaining: Sequence[RemainingVersion],
    texts: Mapping[str, str],
) -> str:
    lines = [
        "Newer versions of what Thorondor depends on, prepared by the workflow "
        "`propose-updates`. It never merges them: read the test result, confirm the facts "
        "below, then merge or close this pull request. "
        "`docs/specification/deployment/upgrades.md` has the steps.",
        "",
        "## Test result",
        "",
        "The checks have not run.",
        "",
        "## Changes",
        "",
    ]
    if images:
        lines += ["### Images", ""] + _table(
            ("Image", "From", "To", "Files"),
            (
                (
                    change.image.component,
                    ", ".join(
                        f"`{version}` (`{digest[:19]}`)"
                        for digest, version in change.pinned.items()
                    ),
                    f"`{change.version}` (`{change.digest[:19]}`)",
                    _joined(change.paths),
                )
                for change in images
            ),
        )
    for title, direct in (("Direct", True), ("Indirect", False)):
        rows = [_package_row(change) for change in packages if change.direct is direct]
        if rows:
            lines += [f"### {title} Python packages", ""] + _table(("Package", "From", "To"), rows)
    lines += _render_confirmations(images, packages, texts)
    lines += _render_remaining(remaining)
    return "\n".join(lines).rstrip() + "\n"


def update(root: Path, proposal: Path, upstream: Upstream, run: Run) -> None:
    texts = _tracked_texts(root, run)
    configuration = {
        path: text
        for path, text in texts.items()
        if not path.startswith(UNCHANGED_FOLDERS) and not path.endswith(UNCHANGED_SUFFIXES)
    }
    images = [
        change
        for image in IMAGES
        if (change := _image_change(image, configuration, upstream)) is not None
    ]
    resolution = _resolve_python(texts, run)
    remaining = [
        *_remaining_actions(root, texts, upstream),
        *_remaining_conformance_tools(texts, upstream),
        *_remaining_packages(resolution, upstream),
    ]
    updated = {**configuration, **resolution.texts}
    for change in images:
        for path in change.paths:
            updated[path] = _with_image(updated[path], change)
    changed = {path: text for path, text in updated.items() if text != texts[path]}
    if not changed:
        print("\n".join(["Nothing to propose.", "", *_render_remaining(remaining)]).rstrip())
        return
    text = _render_proposal(images, resolution.changes, remaining, texts)
    for path, content in changed.items():
        _write(root / path, content)
    _write(proposal, text)
    print(f"Changed {len(changed)} files and wrote the proposal to {proposal}.")


def add_results(proposal: Path, run_url: str, results: Sequence[str]) -> None:
    outcomes = {
        check: outcome for check, _, outcome in (item.rpartition("=") for item in results)
    }
    passed = sum(outcome == "success" for outcome in outcomes.values())
    section = [
        "## Test result",
        "",
        f"{passed} of {len(outcomes)} checks passed with the new versions "
        f"([log of the run]({run_url})).",
        "",
        *_table(
            ("Check", "Result"),
            (
                (name, OUTCOMES.get(outcome, "**Did not run**"))
                for name, outcome in outcomes.items()
            ),
        ),
        "`release-guard`, which also runs the MCP conformance profile, waits for an approval, "
        'because a workflow opened this pull request. Select "Approve workflows to run" to start it.',
        "",
        "",
    ]
    text, count = TEST_RESULT_PATTERN.subn(lambda _: "\n".join(section), _read(proposal))
    if count != 1:
        raise UpdateError(f"{proposal}: no section for the test result")
    _write(proposal, text)


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Propose newer versions of the dependencies.")
    commands = parser.add_subparsers(dest="command", required=True)
    update_command = commands.add_parser(
        "update", help="change the pins and the locks and write the text of the proposal"
    )
    update_command.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    results_command = commands.add_parser(
        "results", help="write the results of the checks into the text of the proposal"
    )
    results_command.add_argument("--run-url", required=True)
    results_command.add_argument("results", nargs="+", metavar="CHECK=OUTCOME")
    for command in (update_command, results_command):
        command.add_argument("--proposal", type=Path, required=True)
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    *,
    transport: httpx.BaseTransport | None = None,
    run: Run = run_command,
) -> int:
    arguments = _arguments(argv)
    try:
        if arguments.command == "results":
            add_results(arguments.proposal, arguments.run_url, arguments.results)
        else:
            with httpx.Client(
                transport=transport or httpx.HTTPTransport(retries=3),
                follow_redirects=True,
                timeout=60,
            ) as client:
                update(arguments.root.resolve(), arguments.proposal, Upstream(client, run), run)
    except UpdateError as error:
        print(f"No file was changed. {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        command = " ".join(error.cmd)
        print(f"No file was changed. {command} failed: {error.stderr}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
