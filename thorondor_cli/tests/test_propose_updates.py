import hashlib
import json
import os
import re
import shutil
import subprocess
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

import httpx
import pytest
import yaml
from packaging.requirements import Requirement
from packaging.version import Version
from scripts.check_requirement_locks import validate
from scripts.propose_updates import main, run_command

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ".github/workflows/propose-updates.yml"
OLD, NEW, PRERELEASE = "1.0.0", "1.1.0", "1.2.0rc1"
LOCKS = tuple(
    f"{service}/{name}"
    for service in ("orchestrator",)
    for name in ("requirements.lock", "requirements-dev.lock")
)
COPIED = (
    "*Dockerfile",
    "*.example",
    "docker-compose*.yml",
    "thorondor_cli/assets/*",
    "*requirements*",
    "pyproject.toml",
    "uv.lock",
    ":(glob)*.md",
    "docs/specification/deployment/*.md",
    ".github/workflows/*",
    "tools/mcp-conformance/*",
    ":!plans",
)


@dataclass(frozen=True)
class FakeImage:
    host: str
    path: str
    version_key: str
    old: str
    new: str
    tags: dict[str, str]


IMAGES = {
    "python": FakeImage(
        "registry-1.docker.io",
        "library/python",
        "PYTHON_VERSION",
        "3.13.8",
        "3.13.9",
        {"3.13-slim": "3.13.9", "3.14-slim": "3.14.1"},
    ),
    "unclecode/crawl4ai": FakeImage(
        "registry-1.docker.io",
        "unclecode/crawl4ai",
        "c4ai.version",
        "1.9.0",
        "1.10.0",
        {"1.9.0": "1.9.0", "1.10.0": "1.10.0", "1.11.0rc1": "1.11.0rc1", "latest": "1.10.0"},
    ),
    "ghcr.io/huggingface/text-embeddings-inference": FakeImage(
        "ghcr.io",
        "huggingface/text-embeddings-inference",
        "org.opencontainers.image.version",
        "2.0.0",
        "2.1.0",
        {"2.0.0": "2.0.0", "2.1.0": "2.1.0", "2.2.0-rc.1": "2.2.0", "cpu-2.3.0": "2.3.0"},
    ),
    "ghcr.io/ggml-org/llama.cpp": FakeImage(
        "ghcr.io",
        "ggml-org/llama.cpp",
        "org.opencontainers.image.version",
        "v3.0.0",
        "v3.1.0",
        {
            "server-v3.0.0": "v3.0.0",
            "server-v3.1.0": "v3.1.0",
            "server-cuda-v3.2.0": "v3.2.0",
            "server-b99999": "b99999",
            "server": "b99999",
        },
    ),
    "searxng/searxng": FakeImage(
        "registry-1.docker.io",
        "searxng/searxng",
        "org.opencontainers.image.version",
        "2026.1.5-aaaaaaa",
        "2026.10.4-bbbbbbb",
        {"latest": "2026.10.4-bbbbbbb"},
    ),
}


def digest(path: str, version: str) -> str:
    return "sha256:" + hashlib.sha256(f"{path}:{version}".encode()).hexdigest()


def references(root: Path, repository: str) -> list[tuple[str, str]]:
    pattern = re.compile(
        rf"(?<![\w./-]){re.escape(repository)}(?P<tag>:[\w.-]+)?@(?P<digest>sha256:[0-9a-f]{{64}})"
    )
    return [
        (match["tag"] or "", match["digest"])
        for path in tracked(root)
        if path.suffix != ".md"
        for match in pattern.finditer(path.read_text(encoding="utf-8"))
    ]


def tracked(root: Path) -> list[Path]:
    listed = run_command(["git", "ls-files", "-z"], root)
    return [root / name for name in listed.split("\0") if name]


def contents(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in tracked(root)}


def pins(text: str) -> dict[str, str]:
    return dict(re.findall(r"^([\w.-]+)(?:\[[^\]]+\])?==(\S+)", text, re.MULTILINE))


@dataclass
class Upstreams:
    images: dict[str, FakeImage] = field(default_factory=lambda: dict(IMAGES))
    packages: dict[str, list[str]] = field(default_factory=dict)
    default_versions: list[str] = field(default_factory=lambda: [OLD, NEW, PRERELEASE])
    action_tags: list[str] = field(default_factory=lambda: ["v98.0.0", "v99.0.0", "v99.1.0-beta.1"])
    conformance: str = "98.0.0"
    unavailable: str | None = None

    def versions(self, package: str) -> list[str]:
        return self.packages.get(package, self.default_versions)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        host, path = request.url.host, request.url.path
        if self.unavailable == host:
            return httpx.Response(503, request=request)
        if path == "/token":
            return httpx.Response(200, json={"token": request.url.params["scope"]})
        if host == "pypi.org":
            stable = [Version(item) for item in self.versions(path.split("/")[2])]
            newest = max(item for item in stable if not item.is_prerelease)
            return httpx.Response(200, json={"info": {"version": str(newest)}})
        if host == "registry.npmjs.org":
            return httpx.Response(200, json={"version": self.conformance})
        if host == "nodejs.org":
            return httpx.Response(
                200,
                json=[
                    {"version": "v101.0.0-alpha.1", "lts": False},
                    {"version": "v100.0.0", "lts": False},
                    {"version": "v98.1.0", "lts": "Fake"},
                ],
            )
        return self._registry(request, host, path)

    def _registry(self, request: httpx.Request, host: str, path: str) -> httpx.Response:
        image = next(
            item
            for item in self.images.values()
            if item.host == host and path.startswith(f"/v2/{item.path}/")
        )
        if request.headers.get("authorization") != f"Bearer repository:{image.path}:pull":
            return httpx.Response(401)
        kind, _, name = path.removeprefix(f"/v2/{image.path}/").partition("/")
        if kind == "tags":
            names = list(image.tags)
            start = int(request.url.params.get("last", "0"))
            following = f'</v2/{image.path}/tags/list?last={start + 2}>; rel="next"'
            return httpx.Response(
                200,
                json={"tags": names[start : start + 2]},
                headers={"link": following} if start + 2 < len(names) else {},
            )
        known = {digest(image.path, item): item for item in (image.old, *image.tags.values())}
        if kind == "blobs":
            version = known[name.removeprefix("config-")]
            return httpx.Response(
                200,
                json={
                    "config": {
                        "Env": ["PATH=/bin", f"PYTHON_VERSION={version}"],
                        "Labels": {image.version_key: version},
                    }
                },
            )
        if name.startswith("manifest-"):
            blob = name.replace("manifest-", "config-")
            return httpx.Response(200, json={"config": {"digest": blob}})
        found = digest(image.path, image.tags[name]) if name in image.tags else name
        platforms = [("unknown", "unknown"), ("linux", "arm64"), ("linux", "amd64")]
        return httpx.Response(
            200,
            headers={"docker-content-digest": found},
            json={
                "manifests": [
                    {
                        "digest": f"manifest-{found}" if architecture == "amd64" else "other",
                        "platform": {"os": system, "architecture": architecture},
                    }
                    for system, architecture in platforms
                ]
            },
        )

    def run(self, command: Sequence[str], folder: Path) -> str:
        if "ls-files" in command:
            return run_command(command, folder)
        tool = "github.com" if "ls-remote" in command else "uv"
        if self.unavailable == tool:
            raise subprocess.CalledProcessError(1, list(command), stderr=f"{tool} has failed")
        if tool == "github.com":
            return "".join(
                f"{hashlib.sha1(tag.encode()).hexdigest()}\trefs/tags/{tag}\n"
                for tag in self.action_tags
            )
        arguments = list(command[command.index("uv") + 1 :])
        if arguments[0] == "lock":
            self._lock_project(folder)
        else:
            self._compile(arguments[2:], folder)
        return ""

    def _newest(self, requirements: list[Requirement], prereleases: bool) -> str:
        fitting = [
            Version(item)
            for item in self.versions(requirements[0].name)
            if all(each.specifier.contains(item, prereleases=prereleases) for each in requirements)
        ]
        return str(max(fitting))

    def _compile(self, arguments: list[str], folder: Path) -> None:
        options: dict[str, str] = {}
        inputs: list[str] = []
        remaining = iter(arguments)
        for argument in remaining:
            if not argument.startswith("--"):
                inputs.append(argument)
            elif argument.startswith(("--no-", "--quiet")):
                continue
            else:
                options[argument] = next(remaining)
        assert options["--python-version"] == "3.13"
        assert options["--python-platform"] == "linux"
        requested: dict[str, list[Requirement]] = {"indirect": [Requirement("indirect")]}
        for name in inputs:
            for line in (folder / name).read_text(encoding="utf-8").splitlines():
                requirement = Requirement(line)
                requested.setdefault(requirement.name, []).append(requirement)
        if "--constraints" in options:
            constraints = folder / options["--constraints"]
            for line in constraints.read_text(encoding="utf-8").splitlines():
                requirement = Requirement(line)
                if requirement.name in requested:
                    requested[requirement.name].append(requirement)
        allowed = options.get("--prerelease") != "disallow"
        (folder / options["--output-file"]).write_text(
            "".join(
                f"{name}=={self._newest(items, allowed)}\n"
                for name, items in sorted(requested.items())
            ),
            encoding="utf-8",
            newline="",
        )

    def _lock_project(self, folder: Path) -> None:
        project = tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        declared = [*project["dependencies"], *project["optional-dependencies"]["dev"]]
        write_project_lock(
            folder,
            {
                requirement.name: self._newest([requirement], False)
                for requirement in map(Requirement, declared)
            },
        )


def write_project_lock(folder: Path, versions: dict[str, str]) -> None:
    (folder / "uv.lock").write_text(
        'version = 1\n\n[[package]]\nname = "thorondor"\nversion = "0.0.0"\n'
        'source = { editable = "." }\n'
        + "".join(
            f'\n[[package]]\nname = "{name}"\nversion = "{version}"\n'
            for name, version in sorted(versions.items())
        ),
        encoding="utf-8",
        newline="",
    )


def rewrite(path: Path, change) -> None:
    path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8", newline="")


def age_images(text: str) -> str:
    for repository, image in IMAGES.items():
        text = re.sub(
            rf"(?<![\w./-]){re.escape(repository)}(:[\w.-]+)?@sha256:[0-9a-f]{{64}}",
            lambda match, repository=repository, image=image: (
                f"{repository}{aged_tag(match[1], image)}@{digest(image.path, image.old)}"
            ),
            text,
        )
    return text


def aged_tag(tag: str | None, image: FakeImage) -> str:
    return f":server-{image.old}" if tag and tag.startswith(":server-v") else tag or ""


@pytest.fixture(scope="module")
def aged_repository(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("aged")
    listed = run_command(["git", "ls-files", "-z", "--", *COPIED], ROOT)
    for name in filter(None, listed.split("\0")):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
        if target.suffix in {".md", ".example", ".yml"} or target.name == "Dockerfile":
            rewrite(target, age_images)
        elif re.fullmatch(r"requirements.*|pyproject\.toml", target.name):
            rewrite(target, lambda text: re.sub(r"(==|>=)\d[\w.]*", rf"\g<1>{OLD}", text))
    for name in LOCKS:
        folder = (root / name).parent
        sources = ["requirements.txt", "requirements-dev.txt"][: 2 if "-dev" in name else 1]
        lines = "".join((folder / source).read_text(encoding="utf-8") for source in sources)
        names = sorted({"indirect", *(Requirement(line).name for line in lines.splitlines())})
        rewrite(root / name, lambda _, names=names: "".join(f"{each}=={OLD}\n" for each in names))
    rewrite(
        root / "pyproject.toml",
        lambda text: text.replace(f'requires-python = ">={OLD}"', 'requires-python = ">=3.13"'),
    )
    declared = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    write_project_lock(
        root,
        {
            Requirement(item).name: OLD
            for item in [*declared["dependencies"], *declared["optional-dependencies"]["dev"]]
        },
    )
    run_command(["git", "init", "--quiet"], root)
    run_command(["git", "add", "--all"], root)
    return root


@pytest.fixture
def repository(aged_repository: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(aged_repository, tmp_path / "repository"))


def propose(root: Path, upstreams: Upstreams) -> tuple[int, Path]:
    proposal = root.parent / "proposal.md"
    code = main(
        ["update", "--root", str(root), "--proposal", str(proposal)],
        transport=httpx.MockTransport(upstreams.handle_request),
        run=upstreams.run,
    )
    return code, proposal


def nothing_new() -> Upstreams:
    return Upstreams(
        images={
            name: FakeImage(
                image.host,
                image.path,
                image.version_key,
                image.old,
                image.old,
                {
                    tag.replace(image.new.removeprefix("v"), image.old.removeprefix("v")): image.old
                    for tag, version in image.tags.items()
                    if version == image.new
                },
            )
            for name, image in IMAGES.items()
        },
        default_versions=[OLD],
        action_tags=["v0.0.1"],
        conformance="0.0.1",
    )


def test_every_copy_of_a_digest_changes_together(repository: Path):
    before = {name: references(repository, name) for name in IMAGES}
    (repository / ".env").write_text(
        f"IMAGE=searxng/searxng@{digest('searxng/searxng', 'mine')}\n", encoding="utf-8"
    )
    private = (repository / ".env").read_bytes()

    code, _ = propose(repository, Upstreams())

    assert code == 0
    for name, image in IMAGES.items():
        after = references(repository, name)
        assert len(after) == len(before[name]) >= 2
        assert {found for _, found in after} == {digest(image.path, image.new)}
    assert {tag for tag, _ in references(repository, "ghcr.io/ggml-org/llama.cpp")} == {
        ":server-v3.1.0"
    }
    assert {tag for tag, _ in references(repository, "python")} == {""}
    assert (repository / ".env").read_bytes() == private


def test_copies_that_disagree_get_the_same_digest(repository: Path):
    stale = digest("unclecode/crawl4ai", "1.10.0")
    rewrite(
        repository / "docker-compose.yml",
        lambda text: text.replace(digest("unclecode/crawl4ai", "1.9.0"), stale),
    )

    code, _ = propose(repository, Upstreams())

    assert code == 0
    assert {found for _, found in references(repository, "unclecode/crawl4ai")} == {stale}


def test_documents_and_workflows_keep_their_text(repository: Path):
    before = contents(repository)

    propose(repository, Upstreams())

    after = contents(repository)
    changed = {name for name in before if before[name] != after[name]}
    assert not [name for name in changed if name.endswith(".md") or name.startswith(".github/")]
    assert "docker-compose.yml" in changed


def test_direct_pins_and_locks_rise_together(repository: Path):
    code, _ = propose(repository, Upstreams())

    assert code == 0
    assert validate(repository) == []
    for service in ("orchestrator",):
        direct = pins((repository / service / "requirements.txt").read_text(encoding="utf-8"))
        assert direct and set(direct.values()) == {NEW}
    for name in LOCKS:
        locked = pins((repository / name).read_text(encoding="utf-8"))
        assert locked["indirect"] == NEW
        assert set(locked.values()) == {NEW}
    project = tomllib.loads((repository / "pyproject.toml").read_text(encoding="utf-8"))
    assert f"mcp=={NEW}" in project["project"]["dependencies"]
    assert any(
        re.fullmatch(rf"textual>={NEW},<[\d.]+", item)
        for item in project["project"]["dependencies"]
    )
    assert f"ruff>={NEW}" in project["project"]["optional-dependencies"]["dev"]
    assert project["build-system"]["requires"] == [f"setuptools>={OLD}"]
    locked_project = tomllib.loads((repository / "uv.lock").read_text(encoding="utf-8"))
    assert {
        item["version"] for item in locked_project["package"] if item["name"] != "thorondor"
    } == {NEW}


def test_packages_of_service_and_project_stay_at_one_version(repository: Path):
    upstreams = Upstreams()
    rewrite(
        repository / "orchestrator/requirements.txt",
        lambda text: text.replace(f"httpx=={OLD}", "httpx==1.0.5"),
    )
    upstreams.packages["httpx"] = [OLD, "1.0.5", "1.0.9"]

    code, _ = propose(repository, upstreams)

    assert code == 0
    assert {pins((repository / name).read_text(encoding="utf-8"))["httpx"] for name in LOCKS} == {
        "1.0.9"
    }
    project = tomllib.loads((repository / "pyproject.toml").read_text(encoding="utf-8"))
    assert "httpx==1.0.9" in project["project"]["dependencies"]


def test_the_proposal_lists_the_changes_and_what_to_confirm(repository: Path):
    upstreams = Upstreams()
    upstreams.packages["indirect"] = ["0.9.0"]
    upstreams.images["unclecode/crawl4ai"] = nothing_new().images["unclecode/crawl4ai"]

    _, proposal = propose(repository, upstreams)

    text = proposal.read_text(encoding="utf-8")
    assert "The checks have not run." in text
    assert re.search(r"\| SearXNG \| `2026\.1\.5-aaaaaaa`.*\| `2026\.10\.4-bbbbbbb`", text)
    assert f"| `fastapi` | `{OLD}` | `{NEW}` |" in text
    assert f"| `indirect` | `{OLD}` | `0.9.0`, older |" in text
    assert "### SearXNG" in text
    assert "- [ ] `/healthz` returns the constant `OK`" in text
    assert "AGPL-3.0-or-later" in text
    assert "### Python base image" in text
    assert "- [ ] `python@sha256:" in text
    assert "### Crawl4AI" not in text
    assert "| Crawl4AI |" not in text
    assert re.search(r"`docs/specification/deployment/upstream-components\.md`, lines? \d", text)


def test_the_proposal_lists_newer_versions_that_it_leaves(repository: Path):
    upstreams = Upstreams()
    upstreams.packages["textual"] = [OLD, NEW, "900.0.0"]
    pinned = json.loads(
        (repository / "tools/mcp-conformance/package.json").read_text(encoding="utf-8")
    )["dependencies"]["@modelcontextprotocol/conformance"]

    _, proposal = propose(repository, upstreams)

    left = proposal.read_text(encoding="utf-8").split("## Newer versions", 1)[1]
    assert re.search(r"\| `actions/checkout` \| `v[\d.]+` \| `v99\.0\.0` \|", left)
    assert f"| `@modelcontextprotocol/conformance` | `{pinned}` | `98.0.0` |" in left
    assert re.search(r"\| Node\.js \| `[\d.]+` \| `98\.1\.0` \|", left)
    assert f"| `textual` | `{NEW}` | `900.0.0` |" in left
    assert "beta" not in left


def test_an_action_pinned_by_commit_is_compared_by_its_version(repository: Path):
    commit = hashlib.sha1(b"v98.0.0").hexdigest()
    rewrite(
        repository / ".github/workflows/sonar.yml",
        lambda text: re.sub(r"actions/checkout@\S+", f"actions/checkout@{commit}", text),
    )

    _, proposal = propose(repository, Upstreams())

    assert "| `actions/checkout` | `v98.0.0` | `v99.0.0` | `.github/workflows/sonar.yml` |" in (
        proposal.read_text(encoding="utf-8")
    )


def test_a_second_run_changes_nothing(repository: Path, capsys: pytest.CaptureFixture[str]):
    propose(repository, Upstreams())
    (repository.parent / "proposal.md").unlink()
    before = contents(repository)
    capsys.readouterr()

    code, proposal = propose(repository, Upstreams())

    assert code == 0
    assert contents(repository) == before
    assert not proposal.exists()
    output = capsys.readouterr().out
    assert "Nothing to propose." in output
    assert "`actions/checkout`" in output


def test_a_lock_that_only_differs_in_form_is_not_a_change(repository: Path):
    rewrite(
        repository / "orchestrator/requirements.lock",
        lambda text: text.replace("\n", "\n    # via something\n"),
    )
    before = contents(repository)

    code, proposal = propose(repository, nothing_new())

    assert code == 0
    assert contents(repository) == before
    assert not proposal.exists()


def test_prereleases_are_never_proposed(repository: Path):
    upstreams = nothing_new()
    upstreams.default_versions = [OLD, PRERELEASE]
    for name, tag in (
        ("unclecode/crawl4ai", "1.10.0rc1"),
        ("ghcr.io/huggingface/text-embeddings-inference", "2.1.0-rc.1"),
        ("ghcr.io/ggml-org/llama.cpp", "server-v3.1.0-rc1"),
    ):
        upstreams.images[name].tags[tag] = "9.9.9"
    upstreams.images["python"].tags["3.13-slim"] = "3.13.9rc1"
    before = contents(repository)

    code, proposal = propose(repository, upstreams)

    assert code == 0
    assert contents(repository) == before
    assert not proposal.exists()


def test_older_versions_are_never_proposed(repository: Path):
    upstreams = nothing_new()
    upstreams.default_versions = ["0.9.0", OLD]
    older = {
        "python": {"3.13-slim": "3.13.7"},
        "unclecode/crawl4ai": {"1.8.0": "1.8.0"},
        "ghcr.io/huggingface/text-embeddings-inference": {"1.9.9": "1.9.9"},
        "ghcr.io/ggml-org/llama.cpp": {"server-v2.9.0": "v2.9.0"},
        "searxng/searxng": {"latest": "2025.12.31-ccccccc"},
    }
    for name, tags in older.items():
        upstreams.images[name].tags.clear()
        upstreams.images[name].tags.update(tags)
    before = contents(repository)

    code, proposal = propose(repository, upstreams)

    assert code == 0
    assert contents(repository) == before
    assert not proposal.exists()


@pytest.mark.parametrize(
    "unavailable",
    ["registry-1.docker.io", "ghcr.io", "pypi.org", "nodejs.org", "github.com", "uv"],
)
def test_a_failure_upstream_leaves_every_file(
    repository: Path, unavailable: str, capsys: pytest.CaptureFixture[str]
):
    before = contents(repository)

    code, proposal = propose(repository, Upstreams(unavailable=unavailable))

    assert code == 1
    assert contents(repository) == before
    assert not proposal.exists()
    assert unavailable in capsys.readouterr().err


def test_an_image_without_a_readable_version_is_an_error(
    repository: Path, capsys: pytest.CaptureFixture[str]
):
    upstreams = Upstreams()
    upstreams.images["searxng/searxng"] = replace(
        upstreams.images["searxng/searxng"], tags={"latest": "nightly"}
    )
    before = contents(repository)

    code, _ = propose(repository, upstreams)

    assert code == 1
    assert contents(repository) == before
    assert "searxng/searxng" in capsys.readouterr().err


def test_check_results_say_which_check_failed(repository: Path):
    _, proposal = propose(repository, Upstreams())

    code = main(
        [
            "results",
            "--proposal",
            str(proposal),
            "--run-url",
            "https://example.com/run/1",
            "Service suites=failure",
            "Release guard=success",
            "Ruff=skipped",
        ]
    )

    text = proposal.read_text(encoding="utf-8")
    assert code == 0
    assert "The checks have not run." not in text
    assert "1 of 3 checks passed" in text
    assert "https://example.com/run/1" in text
    assert "| Service suites | **Failed** |" in text
    assert "| Release guard | Passed |" in text
    assert "| Ruff | **Did not run** |" in text
    assert f"| `fastapi` | `{OLD}` | `{NEW}` |" in text


FAKE_GH = """#!/bin/sh
echo "$@" >> "$FAKE_GH_STATE/calls"
case "$1 $2" in
  "pr list") cat "$FAKE_GH_STATE/number" 2>/dev/null || true ;;
  "pr create")
    if [ -e "$FAKE_GH_STATE/refuses" ]; then
      echo "GitHub Actions is not permitted to create or approve pull requests" >&2
      exit 1
    fi
    echo 7 > "$FAKE_GH_STATE/number" ;;
esac
"""


@dataclass
class PublishStep:
    folder: Path

    @property
    def remote(self) -> Path:
        return self.folder / "remote.git"

    @property
    def state(self) -> Path:
        return self.folder / "state"

    def run(self, content: str) -> subprocess.CompletedProcess[str]:
        clone = self.folder / f"clone-{content}"
        run_command(
            ["git", "clone", "--quiet", "--branch", "dev", str(self.remote), str(clone)],
            self.folder,
        )
        (clone / "pins.txt").write_text(f"{content}\n", encoding="utf-8", newline="")
        patch = run_command(["git", "diff", "--binary"], clone)
        run_command(["git", "checkout", "--quiet", "--", "."], clone)
        proposal = self.folder / "update-proposal"
        proposal.mkdir(exist_ok=True)
        (proposal / "changes.patch").write_text(patch, encoding="utf-8", newline="")
        (proposal / "proposal.md").write_text("$(touch injected)\n", encoding="utf-8")
        jobs = yaml.safe_load((ROOT / WORKFLOW).read_text(encoding="utf-8"))["jobs"]
        script = next(step["run"] for step in jobs["publish"]["steps"] if "run" in step)
        environment = os.environ | {
            "PATH": f"{self.folder / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "FAKE_GH_STATE": self.state.as_posix(),
            "RUNNER_TEMP": self.folder.as_posix(),
            "GITHUB_REPOSITORY": "example/project",
            "BASE_BRANCH": "dev",
            "HEAD_BRANCH": "updates/dev",
        }
        return subprocess.run(
            ["sh", "-e", "-c", script],
            cwd=clone,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def proposed(self) -> str:
        return run_command(["git", "show", "updates/dev:pins.txt"], self.remote).strip()

    def calls(self) -> list[str]:
        return (self.state / "calls").read_text(encoding="utf-8").splitlines()


@pytest.fixture
def publish_step(tmp_path: Path) -> PublishStep:
    if shutil.which("sh") is None:
        pytest.skip("the publish step needs a POSIX shell")
    step = PublishStep(tmp_path)
    step.state.mkdir()
    (tmp_path / "bin").mkdir()
    gh = tmp_path / "bin/gh"
    gh.write_text(FAKE_GH, encoding="utf-8", newline="")
    gh.chmod(0o755)
    seed = tmp_path / "seed"
    seed.mkdir()
    (seed / "pins.txt").write_text("old\n", encoding="utf-8", newline="")
    identity = ["-c", "user.name=Owner", "-c", "user.email=owner@example.com"]
    run_command(["git", "init", "--quiet", "--initial-branch", "dev"], seed)
    run_command(["git", "add", "--all"], seed)
    run_command(["git", *identity, "commit", "--quiet", "-m", "Start"], seed)
    run_command(["git", "clone", "--quiet", "--bare", str(seed), str(step.remote)], tmp_path)
    return step


def test_a_second_proposal_refreshes_the_same_draft_pull_request(publish_step: PublishStep):
    first = publish_step.run("new")
    second = publish_step.run("newer")

    assert (first.returncode, second.returncode) == (0, 0), first.stderr + second.stderr
    assert publish_step.proposed() == "newer"
    created = [call for call in publish_step.calls() if call.startswith("pr create")]
    assert len(created) == 1
    assert "--draft --base dev --head updates/dev" in created[0]
    assert any("repos/example/project/pulls/7" in call for call in publish_step.calls())
    assert not any("merge" in call for call in publish_step.calls())
    assert not list(publish_step.folder.rglob("injected"))


def test_the_branch_of_every_proposal_is_one_level_below_updates():
    workflow = yaml.safe_load((ROOT / WORKFLOW).read_text(encoding="utf-8"))

    folder, _, name = workflow["env"]["HEAD_BRANCH"].partition("/")

    assert folder == "updates"
    assert "ref_name" not in name
    assert re.findall(r"(?:&&|\|\|) '([^'/]+)'", name) == ["test", "dev"]


def test_a_refused_branch_names_the_branch_rule(publish_step: PublishStep):
    hook = publish_step.remote / "hooks/pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8", newline="")
    hook.chmod(0o755)

    result = publish_step.run("new")

    assert result.returncode != 0
    assert "refs/heads/updates/**" in result.stdout
    assert not any(call.startswith("pr create") for call in publish_step.calls())


def test_a_refused_pull_request_names_both_settings(publish_step: PublishStep):
    (publish_step.state / "refuses").touch()

    result = publish_step.run("new")

    assert result.returncode != 0
    assert "Allow GitHub Actions to create and approve pull requests" in result.stdout
    assert "organization" in result.stdout
    assert publish_step.proposed() == "new"


def test_a_proposal_that_somebody_works_on_is_kept(publish_step: PublishStep):
    publish_step.run("new")
    work = publish_step.folder / "work"
    run_command(
        ["git", "clone", "--quiet", "--branch", "updates/dev", str(publish_step.remote), str(work)],
        publish_step.folder,
    )
    (work / "pins.txt").write_text("repaired\n", encoding="utf-8", newline="")
    identity = ["-c", "user.name=Owner", "-c", "user.email=owner@example.com"]
    run_command(["git", *identity, "commit", "--quiet", "-am", "Repair"], work)
    run_command(["git", "push", "--quiet"], work)

    result = publish_step.run("newer")

    assert result.returncode != 0
    assert "updates/dev" in result.stdout
    assert publish_step.proposed() == "repaired"
