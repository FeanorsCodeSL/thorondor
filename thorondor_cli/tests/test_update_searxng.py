from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "scripts/update-searxng.sh"
SHELL = shutil.which("sh")

pytestmark = pytest.mark.skipif(SHELL is None, reason="the update script needs a POSIX shell")

OLD = "sha256:" + "a" * 64
NEW = "sha256:" + "b" * 64
OLD_IMAGE = f"searxng/searxng@{OLD}"
NEW_IMAGE = f"searxng/searxng@{NEW}"
SECRET = "do-not-print-me"
ENV_TEXT = (
    "# keep this comment\n"
    f"SEARXNG_SECRET={SECRET}\n"
    f"THORONDOR_SEARXNG_IMAGE={OLD_IMAGE}\n"
    "\n"
    f"RERANKER_API_KEY='{SECRET} with \\ and & | $HOME'\n"
    "LAST_KEY_WITHOUT_A_NEWLINE=1"
)
SETTINGS_TEXT = "use_default_settings: true\n"
UPDATED, REFUSED, NOT_RUN = 0, 1, 2
CHECK_FAILED, CHECK_UNDECIDED = 3, 4

FAKE_DOCKER = r"""#!/bin/sh
state=$FAKE_STATE
newline='
'
printf '%s\n' "$*" >>"$state/calls"

hook() {
  [ -f "$state/$1" ] || return 0
  mv "$state/$1" "$state/hook"
  . "$state/hook"
}

next_line() {
  found=$2
  [ -s "$state/$1" ] || return 0
  rest=
  {
    IFS= read -r found
    while IFS= read -r line; do rest="$rest$line$newline"; done
  } <"$state/$1"
  [ -z "$rest" ] || printf '%s' "$rest" >"$state/$1"
}

configured_image() {
  image=
  override=
  while [ $# -gt 0 ]; do
    case $1 in
      --env-file)
        [ -r "$2" ] || exit 14
        while IFS= read -r line || [ -n "$line" ]; do
          printf '%s\n' "$line" >&2
          case $line in *THORONDOR_SEARXNG_IMAGE=*) image=${line#*=} ;; esac
        done <"$2"
        ;;
      -f) read_override "$2" ;;
    esac
    shift
  done
  image=${override:-${THORONDOR_SEARXNG_IMAGE:-$image}}
  image=${image%CARRIAGE_RETURN}
}

read_override() {
  [ -r "$1" ] || return 0
  mount=
  while IFS= read -r line; do
    case $line in
      "    image: "*) override=${line#*: } ;;
      "        "*) mount="$mount${line#        }$newline" ;;
    esac
  done <"$1"
}

record_candidate_configuration() {
  printf '%s' "$mount" >"$state/candidate-mount"
  source=${mount#source: \'}
  source=${source%%\'"$newline"*}
  cp "${source%%\'\'*}'${source#*\'\'}/settings.yml" "$state/candidate-settings"
}

check() {
  case $* in
    *--service)
      name=service-check
      next_line service-checks 0
      printf 'service_check result=done passages=%s\n' "$found"
      ;;
    *)
      name=candidate-check
      next_line candidate-checks 0
      printf 'source_check source=mwmbl result=done\ncandidate_check result=done\n'
      printf '%s\n' "${5#*//}" >"$state/checked-host"
      ;;
  esac
  hook "during-$name"
  return "$found"
}

start_service() {
  hook before-up
  next_line broken-image none
  if [ "$image" = "$found" ]; then
    rm -f "$state/service"
    return 1
  fi
  printf '%s\n' "$image" >"$state/service"
  hook after-up
}

compose() {
  configured_image "$@"
  [ -n "$image" ] || { echo "searxng has neither an image nor a build context" >&2; exit 15; }
  while :; do
    case $1 in
      --env-file | -f | -p | --profile | --project-directory) shift 2 ;;
      *) break ;;
    esac
  done
  command=$1
  shift
  next_line orchestrator orchestrator
  case "$command $*" in
    "ps -q searxng") [ ! -f "$state/service" ] || echo service-container ;;
    "ps -q $found") echo orchestrator-container ;;
    ps*) echo "no such service" >&2; return 1 ;;
    run*)
      record_candidate_configuration
      printf '%s\n' "$image" >"$state/candidate"
      hook during-run
      ;;
    exec*) shift 2; check "$@" ;;
    up*) start_service ;;
    *) echo "unexpected compose call" >&2; return 64 ;;
  esac
}

inspect() {
  case $3 in
    *State*) next_line candidate-states healthy ;;
    *Name*) found=/thorondor-searxng-run-1 ;;
    *Mounts*) next_line configuration-folder none ;;
    *Config.Image*) next_line service none ;;
    *) found=running-image-id ;;
  esac
  printf '%s\n' "$found"
}

case "$1 $2" in
  compose*) shift; compose "$@" ;;
  "pull searxng/searxng:latest")
    hook during-pull
    if [ -f "$state/pull-fails" ]; then
      echo "no space left on device" >&2
      exit 1
    fi
    next_line newest none
    printf 'latest: Pulling from searxng/searxng\nDigest: %s\n' "$found"
    ;;
  "ps -aq") [ ! -f "$state/candidate" ] || echo candidate-container ;;
  "rm -f") rm -f "$state/candidate" ;;
  "image inspect")
    next_line service none
    next_line running-digests "$found"
    printf '%s\n' "$found"
    ;;
  inspect*) inspect "$@" ;;
  *) echo "unexpected call" >&2; exit 64 ;;
esac
""".replace("CARRIAGE_RETURN", "\r")
FAKE_SLEEP = '#!/bin/sh\nprintf "sleep %s\\n" "$1" >>"$FAKE_STATE/calls"\n'
FAKE_SUDO = """#!/bin/sh
[ "$1" = -n ] || exit 1
shift
printf 'sudo\\n' >>"$FAKE_STATE/sudo"
exec env -i PATH="$PATH" FAKE_STATE="$FAKE_STATE" "$@"
"""
FAKE_CP = """#!/bin/sh
[ ! -e "$FAKE_STATE/disk-is-full" ] || exit 1
PATH=${PATH#*:}
exec cp "$@"
"""
FILL_THE_DISK = ': >"$state/disk-is-full"'
START = 'printf "%s" "$$" >"$FAKE_STATE/pid"; exec sh "$@"'
KILL = 'kill -s {} "$(cat "$state/pid")"\n'


class Deployment:
    def __init__(self, tmp_path: Path):
        self.folder = tmp_path / "owner's project"
        self.state = tmp_path / "state"
        self.commands = tmp_path / "commands"
        self.elsewhere = tmp_path / "elsewhere"
        self.env_file = self.folder / ".env"
        self.script = self.folder / "scripts/update-searxng.sh"
        for folder in (self.script.parent, self.state, self.commands, self.elsewhere):
            folder.mkdir(parents=True)
        shutil.copyfile(SCRIPT, self.script)
        configuration = self.folder / "searxng"
        configuration.mkdir()
        (configuration / "settings.yml").write_text(SETTINGS_TEXT, encoding="utf-8", newline="")
        self.write_env(ENV_TEXT)
        self.add_command("docker", FAKE_DOCKER)
        self.add_command("sleep", FAKE_SLEEP)
        self.add_command("cp", FAKE_CP)
        self.put("configuration-folder", configuration.as_posix())
        self.put("service", OLD_IMAGE)
        self.put("newest", NEW)

    def add_command(self, name: str, text: str) -> None:
        command = self.commands / name
        command.write_text(text, encoding="utf-8", newline="")
        command.chmod(0o755)

    def put(self, name: str, *lines: object) -> None:
        text = "".join(f"{line}\n" for line in lines)
        (self.state / name).write_text(text, encoding="utf-8", newline="")

    def get(self, name: str) -> str | None:
        path = self.state / name
        return path.read_text(encoding="utf-8").strip() if path.exists() else None

    def write_env(self, text: str, name: str = ".env") -> None:
        (self.folder / name).write_text(text, encoding="utf-8", newline="")

    def read_env(self, name: str = ".env") -> str:
        return (self.folder / name).read_text(encoding="utf-8", newline="")

    def run(self, *options: str, **environment: str) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [SHELL, "-c", START, "sh", self.script.as_posix(), *options],
            cwd=self.elsewhere,
            env={
                **os.environ,
                "PATH": os.pathsep.join((str(self.commands), os.environ["PATH"])),
                "FAKE_STATE": self.state.as_posix(),
                **environment,
            },
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        assert SECRET not in result.stdout + result.stderr + self.log()
        return result

    def log(self) -> str:
        path = self.folder / "searxng-update/update.log"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def calls(self, text: str = "") -> list[str]:
        return [call for call in (self.get("calls") or "").splitlines() if text in call]

    def changes(self) -> list[str]:
        return [*self.calls(" run "), *self.calls(" up ")]

    def leftovers(self) -> list[str]:
        kept = {"scripts", "searxng", "searxng-update", ".env", ".env.production"}
        state_folder = self.folder / "searxng-update"
        return [
            *(path.name for path in self.folder.iterdir() if path.name not in kept),
            *(path.name for path in state_folder.iterdir() if path.name != "update.log"),
            *(["candidate"] if self.get("candidate") else []),
        ]


@pytest.fixture
def deployment(tmp_path: Path) -> Deployment:
    return Deployment(tmp_path)


def test_newest_version_that_already_runs_is_left_alone(deployment: Deployment):
    deployment.put("newest", OLD)

    result = deployment.run()

    assert result.returncode == UPDATED, result.stderr
    assert deployment.changes() == []
    assert deployment.read_env() == ENV_TEXT
    assert "result=current" in deployment.log()
    assert deployment.leftovers() == []


def test_newest_version_is_recognized_when_a_tag_runs(deployment: Deployment):
    deployment.put("service", "searxng/searxng:latest")
    deployment.put("running-digests", NEW_IMAGE)

    assert deployment.run().returncode == UPDATED
    assert deployment.changes() == []


@pytest.fixture(scope="module")
def updated(tmp_path_factory: pytest.TempPathFactory) -> Deployment:
    deployment = Deployment(tmp_path_factory.mktemp("updated"))
    result = deployment.run()
    assert result.returncode == UPDATED, result.stderr
    return deployment


def test_newer_version_takes_over_after_both_checks(updated: Deployment):
    assert updated.get("service") == NEW_IMAGE
    assert updated.read_env() == ENV_TEXT.replace(OLD, NEW)
    assert updated.get("checked-host") == "thorondor-searxng-run-1:8080"
    steps = [
        next(index for index, call in enumerate(updated.calls()) if text in call)
        for text in (" run ", "--searxng-url", " up ", "--service")
    ]
    assert steps == sorted(steps)
    assert updated.leftovers() == []
    assert not updated.calls("rmi") and not updated.calls("image rm")


def test_only_the_service_itself_is_recreated(updated: Deployment):
    [change] = updated.calls(" up ")

    assert "--no-deps" in change
    assert change.endswith(" searxng")


def test_log_has_the_time_the_digests_and_every_check(updated: Deployment):
    lines = updated.log().splitlines()

    assert all(re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ \w+ \w+=\S", line) for line in lines)
    text = "\n".join(lines)
    assert OLD in text and NEW in text
    for step in ("source_check", "candidate_check", "service_check", "end result=updated"):
        assert step in text


def test_candidate_gets_its_own_read_only_copy_of_the_configuration(updated: Deployment):
    [start] = updated.calls(" run ")
    source, target, access = updated.get("candidate-mount").splitlines()

    assert (target, access) == ("target: /etc/searxng", "read_only: true")
    assert not source.endswith("project/searxng'")
    assert updated.get("candidate-settings") == SETTINGS_TEXT.strip()
    assert "--no-deps" in start
    for shared in ("--service-ports", "--publish", "--use-aliases", "docker.sock"):
        assert shared not in start


@pytest.mark.parametrize(
    ("check", "exit_code", "reported"),
    [
        (CHECK_FAILED, REFUSED, "result=refused"),
        (CHECK_UNDECIDED, NOT_RUN, "result=undecided"),
        (1, NOT_RUN, "result=not_run"),
    ],
)
def test_candidate_that_does_not_pass_changes_nothing(
    deployment: Deployment, check: int, exit_code: int, reported: str
):
    deployment.put("candidate-checks", check)

    result = deployment.run()

    assert result.returncode == exit_code, result.stderr
    assert deployment.calls(" up ") == []
    assert deployment.get("service") == OLD_IMAGE
    assert deployment.read_env() == ENV_TEXT
    assert reported in deployment.log()
    assert deployment.leftovers() == []


def test_candidate_that_cannot_be_created_changes_nothing(deployment: Deployment):
    deployment.put("during-run", 'rm "$state/candidate"', "exit 1")

    result = deployment.run()

    assert result.returncode == NOT_RUN
    assert deployment.calls(" up ") == []
    assert deployment.leftovers() == []


@pytest.mark.parametrize("states", [["exited"], ["starting", "unhealthy"], ["starting"]])
def test_candidate_that_does_not_start_is_refused(deployment: Deployment, states: list[str]):
    deployment.put("candidate-states", *states)

    result = deployment.run(SEARXNG_START_TIMEOUT_S="9", SEARXNG_START_POLL_S="3")

    assert result.returncode == REFUSED, result.stderr
    assert deployment.calls("discovery_check") == []
    assert deployment.calls(" up ") == []
    assert len(deployment.calls("sleep")) <= 3
    assert deployment.leftovers() == []


def test_candidate_is_checked_when_it_is_ready(deployment: Deployment):
    deployment.put("candidate-states", "starting", "starting", "healthy")

    assert deployment.run(SEARXNG_START_POLL_S="5").returncode == UPDATED
    assert deployment.calls("sleep") == ["sleep 5", "sleep 5"]


def test_new_version_that_fails_in_the_service_gives_way_to_the_old_one(deployment: Deployment):
    deployment.put("service-checks", CHECK_FAILED, 0)

    result = deployment.run()

    assert result.returncode == REFUSED, result.stderr
    assert deployment.get("service") == OLD_IMAGE
    assert deployment.read_env() == ENV_TEXT
    assert len(deployment.calls("--service")) == 2
    assert "result=restored" in deployment.log()
    assert deployment.leftovers() == []


def test_new_version_that_does_not_start_gives_way_to_the_old_one(deployment: Deployment):
    deployment.put("broken-image", NEW_IMAGE)

    result = deployment.run()

    assert result.returncode == REFUSED, result.stderr
    assert deployment.get("service") == OLD_IMAGE
    assert deployment.read_env() == ENV_TEXT
    assert len(deployment.calls("--service")) == 1


def test_old_version_that_fails_its_check_is_reported(deployment: Deployment):
    deployment.put("service-checks", CHECK_FAILED, CHECK_FAILED)

    result = deployment.run()

    assert result.returncode == NOT_RUN
    assert deployment.get("service") == OLD_IMAGE
    assert deployment.read_env() == ENV_TEXT
    assert deployment.leftovers() == []


def test_failed_download_changes_nothing_and_names_the_reason(deployment: Deployment):
    deployment.put("pull-fails")

    result = deployment.run()

    assert result.returncode == NOT_RUN
    assert deployment.changes() == []
    assert "no space left on device" in deployment.log()


def test_stopped_service_is_not_updated(deployment: Deployment):
    (deployment.state / "service").unlink()

    assert deployment.run().returncode == NOT_RUN
    assert deployment.changes() == []


def test_second_run_at_the_same_time_stops_and_disturbs_nothing(deployment: Deployment):
    second = f'sh "{deployment.script.as_posix()}" >"$state/second-output"\n'
    deployment.put("during-candidate-check", second + 'echo $? >"$state/second-exit"')

    result = deployment.run()

    assert result.returncode == UPDATED, result.stderr
    assert deployment.get("second-exit") == str(NOT_RUN)
    assert "result=busy" in deployment.get("second-output")
    assert len(deployment.calls("pull")) == 1
    assert deployment.get("service") == NEW_IMAGE


def test_run_after_a_killed_check_removes_its_candidate_and_updates(deployment: Deployment):
    deployment.put("during-candidate-check", KILL.format("KILL"))
    killed = deployment.run()
    assert killed.returncode != UPDATED
    assert "candidate" in deployment.leftovers()
    assert deployment.read_env() == ENV_TEXT

    result = deployment.run()

    assert result.returncode == UPDATED, result.stderr
    assert deployment.get("service") == NEW_IMAGE
    assert deployment.leftovers() == []


@pytest.mark.parametrize("moment", ["before-up", "after-up"])
def test_run_after_a_killed_change_first_puts_the_old_version_back(
    deployment: Deployment, moment: str
):
    deployment.put(moment, KILL.format("KILL"))
    deployment.run()
    assert deployment.read_env() == ENV_TEXT.replace(OLD, NEW)
    deployment.put("candidate-checks", CHECK_FAILED)

    result = deployment.run()

    assert result.returncode == REFUSED, result.stderr
    assert deployment.get("service") == OLD_IMAGE
    assert deployment.read_env() == ENV_TEXT
    assert "recover" in deployment.log()
    assert deployment.leftovers() == []


def test_service_that_a_killed_change_left_stopped_runs_again(deployment: Deployment):
    deployment.put("before-up", 'rm "$state/service"', KILL.format("KILL"), "exit 1")
    deployment.run()
    assert deployment.get("service") is None
    deployment.put("newest", OLD)

    assert deployment.run().returncode == UPDATED
    assert deployment.get("service") == OLD_IMAGE
    assert deployment.read_env() == ENV_TEXT


def test_stopped_check_leaves_nothing_behind(deployment: Deployment):
    deployment.put("during-candidate-check", KILL.format("TERM"))

    result = deployment.run()

    assert result.returncode == NOT_RUN
    assert deployment.calls(" up ") == []
    assert deployment.read_env() == ENV_TEXT
    assert deployment.leftovers() == []


@pytest.mark.parametrize("signal", ["TERM", "INT"])
def test_stopped_change_puts_the_old_version_back(deployment: Deployment, signal: str):
    deployment.put("after-up", KILL.format(signal))

    result = deployment.run()

    assert result.returncode == REFUSED, result.stderr
    assert deployment.get("service") == OLD_IMAGE
    assert deployment.read_env() == ENV_TEXT
    assert deployment.leftovers() == []


def test_lock_of_a_process_that_is_no_update_is_taken_over(deployment: Deployment):
    (deployment.folder / "searxng-update").mkdir()
    (deployment.folder / "searxng-update/lock").write_text("1\n", encoding="utf-8")

    assert deployment.run().returncode == UPDATED
    assert deployment.leftovers() == []


def test_full_disk_before_the_change_keeps_the_old_version(deployment: Deployment):
    deployment.put("during-candidate-check", FILL_THE_DISK)

    result = deployment.run()

    assert result.returncode == NOT_RUN
    assert deployment.calls(" up ") == []
    assert deployment.read_env() == ENV_TEXT
    assert deployment.leftovers() == []


def test_full_disk_during_the_way_back_still_starts_the_old_version(deployment: Deployment):
    deployment.put("service-checks", CHECK_FAILED, 0)
    deployment.put("after-up", FILL_THE_DISK)

    result = deployment.run()

    assert result.returncode == NOT_RUN
    assert deployment.get("service") == OLD_IMAGE

    (deployment.state / "disk-is-full").unlink()
    deployment.put("candidate-checks", CHECK_FAILED)
    assert deployment.run().returncode == REFUSED
    assert deployment.read_env() == ENV_TEXT


def test_env_file_without_the_image_gets_it(deployment: Deployment):
    text = "".join(line for line in ENV_TEXT.splitlines(True) if "IMAGE" not in line)
    deployment.write_env(text)

    assert deployment.run().returncode == UPDATED
    assert deployment.read_env() == f"{text}\nTHORONDOR_SEARXNG_IMAGE={NEW_IMAGE}\n"
    assert deployment.get("service") == NEW_IMAGE


@pytest.mark.parametrize("prefix", ["", "export "])
def test_env_file_of_windows_keeps_its_line_endings(deployment: Deployment, prefix: str):
    text = ENV_TEXT.replace("\n", "\r\n").replace("THORONDOR", f"{prefix}THORONDOR")
    deployment.write_env(text)

    deployment.run()

    assert deployment.read_env() == text.replace(OLD, NEW)


@pytest.mark.skipif(os.name != "posix", reason="Windows has no file modes")
def test_env_file_keeps_its_mode_and_owner(deployment: Deployment):
    deployment.env_file.chmod(0o640)
    before = deployment.env_file.stat()

    deployment.run()

    after = deployment.env_file.stat()
    assert after.st_ino != before.st_ino
    assert stat.S_IMODE(after.st_mode) == 0o640
    assert (after.st_uid, after.st_gid) == (before.st_uid, before.st_gid)


@pytest.mark.skipif(os.name != "posix", reason="links need rights on Windows")
def test_env_file_behind_a_link_is_changed_and_the_link_stays(deployment: Deployment):
    target = deployment.elsewhere / "settings.env"
    deployment.env_file.rename(target)
    deployment.env_file.symlink_to(target)

    assert deployment.run().returncode == UPDATED
    assert deployment.env_file.is_symlink()
    assert target.read_text(encoding="utf-8") == ENV_TEXT.replace(OLD, NEW)


def test_last_env_file_with_the_image_is_changed(deployment: Deployment):
    options = (
        *("-p", "thorondor-verify", "--env-file", ".env", "--env-file", ".env.production"),
        *("-f", "docker compose.yml", "--profile", "models"),
    )
    deployment.write_env(f"THORONDOR_SEARXNG_IMAGE={OLD_IMAGE}\n", ".env.production")
    deployment.put("orchestrator", "thorondor")

    assert deployment.run(*options).returncode == UPDATED
    assert deployment.read_env() == ENV_TEXT
    assert deployment.read_env(".env.production") == f"THORONDOR_SEARXNG_IMAGE={NEW_IMAGE}\n"
    assert deployment.get("service") == NEW_IMAGE
    assert deployment.calls("compose -") == deployment.calls(f"compose {' '.join(options)} ")
    assert all(" exec -T thorondor python " in call for call in deployment.calls(" exec "))


def test_compose_files_without_options_are_those_of_compose(deployment: Deployment):
    (deployment.folder / "docker-compose.override.yml").touch()

    assert deployment.run().returncode == UPDATED
    options = "--env-file .env -f docker-compose.yml -f docker-compose.override.yml"
    assert deployment.calls("compose -") == deployment.calls(f"compose {options} ")


def test_image_in_the_shell_does_not_hide_the_env_file(deployment: Deployment):
    assert deployment.run(THORONDOR_SEARXNG_IMAGE=OLD_IMAGE).returncode == UPDATED
    assert deployment.get("service") == NEW_IMAGE


def test_docker_command_can_have_a_prefix(deployment: Deployment):
    deployment.add_command("sudo", FAKE_SUDO)

    assert deployment.run(DOCKER="sudo -n docker").returncode == UPDATED
    assert deployment.get("service") == NEW_IMAGE
    assert len(deployment.get("sudo").splitlines()) == len(deployment.calls())


@pytest.mark.parametrize("options", [("--unknown",), ("--env-file",), ("--env-file", "none.env")])
def test_wrong_options_stop_before_docker_is_asked(
    deployment: Deployment, options: tuple[str, ...]
):
    result = deployment.run(*options)

    assert result.returncode == NOT_RUN
    assert result.stderr
    assert deployment.calls() == []
