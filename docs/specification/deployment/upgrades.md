# Upgrades
[Deployment](README.md) · [System specification](../README.md)

How to bring a running stack to another version, how SearXNG updates itself, how to accept an update proposal, and how to change a third-party image. Read this page before you replace an image, schedule the SearXNG update or update a checkout that has a running stack.

## Upgrade a stack built from source

1. Update the checkout.
2. Compare `.env` with `.env.example`, and `.env.llamacpp` with its template. Add every key that is new. The orchestrator does not start while one of its keys is missing, and `docker compose config` does not report most of them ([configuration](configuration.md#rules)).
3. Compare the value of `THORONDOR_SEARXNG_IMAGE` too. The stack runs the digest that `.env` names, and an older one stays until you replace it or [SearXNG updates itself](#let-searxng-update-itself).
4. Run the deploy script. It builds the images and recreates the containers that changed.

## Upgrade a stack that runs images

1. Add the new keys to the env files, as above.
2. Set the `THORONDOR_*_IMAGE` variables to the new references.
3. Run `docker compose pull` and `docker compose up -d` with the env files and Compose file of the stack.

`docker compose pull` fetches nothing newer for a digest: a new version needs a new reference. The [configurator](../configurator/README.md) describes the upgrade of a managed project.

## Upgrade an incompatible legacy managed project

`thorondor` never overwrites existing files inside a project folder ([ADR 0701](../../adr/0701-write-only-absent-project-files.md)). When `thorondor doctor` or the dashboard flags a `Manual repair` error because project Compose files or `.env` reference retired services or keys (`chunker`, `egress-proxy`, `bundled-models` or `THORONDOR_TEI_IMAGE`), upgrade the folder explicitly:

1. Stop the existing stack from inside the legacy project folder (passing any overlays you used) without deleting `models/` or `thorondor-state` unless you intend to reset discovery rest history:

   ```sh
   docker compose --env-file .env -f docker-compose.yml down --remove-orphans
   ```

2. Back up any customized values from `.env` and `.env.llamacpp` (such as `SEARXNG_SECRET`, `CRAWL4AI_API_KEY`, BYO model endpoints, API keys, `ORCHESTRATOR_PORT` or domain lists) and keep `models/` if you already downloaded the verified GGUF files.
3. Remove the obsolete packaged files (`docker-compose.yml`, `docker-compose.llamacpp.yml`, `docker-compose.host-endpoints.yml`, `searxng/settings.yml`, `searxng/limiter.toml`, `.env`, `.env.llamacpp`, `.env.production` and any legacy `.thorondor-managed` marker) or point `THORONDOR_HOME` at a fresh folder and move `models/` into it.
4. Run `thorondor doctor` to initialize the current managed files and version-2 `.thorondor-managed` ownership manifest.
5. Reapply your backed-up custom settings through `thorondor` (selecting `llamacpp` or `byo` on `Mode` / `Endpoints`), confirm `thorondor doctor` reports `status: ready`, and redeploy the stack.

## Change a setting

Edit the env file and run `docker compose up -d`. `docker compose restart` keeps the old environment.

## Let SearXNG update itself

`scripts/update-searxng.sh` replaces the running SearXNG with the newest version when that version finds results. Start it once a week with the scheduler of the Docker host.

### Schedule it

A crontab line, with the path of your checkout:

```
17 4 * * 1 DOCKER="sudo -n docker" sh /opt/thorondor/scripts/update-searxng.sh
```

- `DOCKER` is the command that reaches Docker. Leave it out when the user of the job may run `docker`. `sudo -n` fails instead of asking for a password, so the user needs a rule that allows `docker` without one.
- Add the [options that every `docker compose` command on your stack needs](compose-stacks.md#commands-without-a-script) at the end of the line: `--env-file`, `-f`, `-p`, `--profile` and `--project-directory`. The production slice needs `--env-file .env --env-file .env.production -f docker-compose.production.yml`. Without options the script uses `.env`, `docker-compose.yml` and, when it exists, `docker-compose.override.yml`. It does not read `COMPOSE_FILE`: name other files with `-f`.
- Relative paths start at the folder above `scripts/`, so the job can start in any folder.
- The user of the job can write the env file and its folder, and read the folder with the configuration of SearXNG.
- The orchestrator image contains `orchestrator/discovery_check.py`.
- Run the same line once by hand before you schedule it, and read the exit code and the log.

The script runs on the host and never in a container. No container gets the Docker socket.

### What a run does

1. It stops when another run is active. After a run that was killed, it first removes the candidate that was left behind and puts back a version that was not checked to the end.
2. It pulls `searxng/searxng:latest` and stops when that digest is the running one.
3. It starts the new version as a second container, the candidate: with `docker compose run` it gets the networks, limits and environment of the service `searxng`, but neither its name in the network nor a published port. It has its own cache, and a copy of the configuration that a generated Compose file mounts read-only.
4. The candidate check asks each source of `DISCOVERY_OPEN_SOURCES` and `DISCOVERY_ENGINES` one fixed question. It uses the [state](../search/discovery-and-engines.md#state) of the running service, so it keeps the pauses, leaves out a source that rests, and a refusal starts a rest. A source passes with at least five results of which at least two match the question. The version is accepted when at least two sources and at least half of those asked pass.
5. It replaces the value of `THORONDOR_SEARXNG_IMAGE` in the env file and recreates the service `searxng`. With several env files it changes the last one that has the key. Every other byte, the owner and the mode of the file stay.
6. The service check sends one search to the running orchestrator. It passes with at least one passage and at least one result from SearXNG.
7. When the service does not start or the check fails, the previous digest returns to the env file, the service is recreated and checked again. A stop signal during the change does the same.
8. The candidate is removed in every case. The image of the previous version stays.

### Exit codes

| Code | Meaning | What to do |
|---|---|---|
| `0` | Updated, or the newest version already runs | Nothing |
| `1` | The new version was refused, or it failed in the service and the previous one is back and works | Nothing. The next run tries the newest version of that day |
| `2` | The run could not finish, or the restored version fails its check | Read the last lines of the log |

### The log

`searxng-update/update.log` beside the env file has one line for each step, with the time in UTC. The same lines go to standard output. They contain no question and no value of a secret.

| Line | Says |
|---|---|
| `start running=<digest>` | The version before the run. `result=busy`, `no_running_searxng` or `no_running_orchestrator` says why the run stopped |
| `pull result=ok newest=<digest>` | The newest version. A failure has the last line of Docker as `reason` |
| `candidate_start result=ready` | `failed` with the state of the container when it did not become healthy, `not_created` when Docker could not create it, and `configuration_not_copied` when the user of the job cannot read the configuration |
| `source_check source=<name> result=passed` | One line for each source, with the number of results and of matching ones. `failed` has a reason when the source brought no answer: `not_listed` means that the SearXNG does not have it. `not_asked` is a source that rests or stayed `busy` |
| `candidate_check result=accepted` | `refused`, or `undecided` with fewer than two sources to ask |
| `change from=<digest> to=<digest>` | The env file is about to change |
| `service_start result=ready` | The service runs with the digest of the env file |
| `service_check result=passed` | With the number of passages and of results from SearXNG |
| `put_back digest=<digest>` | The previous version returns |
| `end result=<result> exit=<code>` | `current`, `updated`, `refused`, `undecided`, `restored`, `restore_failed`, `not_run` or `interrupted` |

Docker Compose can print values of the env file in an error, so the script drops its messages. Run the step by hand to see them, for example `docker compose config -q` with the options of your stack.

### Go back by hand

1. Turn the weekly job off. It would install the newest version again.
2. Take the digest you want from a line `change from=` of the log and write it into the env file: `THORONDOR_SEARXNG_IMAGE=searxng/searxng@sha256:<digest>`.
3. Recreate the service, with the options of your stack after `docker compose`:

   ```
   docker compose up -d --no-deps --wait searxng
   ```

4. Check it. The orchestrator is called `thorondor` in the production slice:

   ```
   docker compose exec -T orchestrator python -m orchestrator.discovery_check --service
   ```

   It prints the line `service_check` and exits with `0` when it passes and `3` when it fails.

### Limits

- With fewer than two configured sources, or while all but one rest, the check decides nothing: the version stays, the exit code is `2`, and the next run tries again.
- A run takes a few minutes and sends one question to each source and one or two searches through the service. While the service is recreated, SearXNG does not answer for some seconds.
- The script removes no image, so each update leaves one behind. `docker image prune` deletes those that no container uses, the previous version included; the way back then downloads it again.
- The new version always comes from Docker Hub. A stack that takes SearXNG from another registry updates it [by hand](#change-a-third-party-image).

## Accept an update proposal

Once a week a workflow opens or refreshes the Draft pull request `Update dependencies and images` against `main`. It contains newer images and Python packages with their locks ([update proposals](../engineering/quality-checks.md#update-proposals)).

1. Read the test result in the text. A failed check stays with the proposal: repair the code on the branch, or close the pull request.
2. For each changed image, read the license and the release notes, and check each listed fact against the new version. Correct [upstream components](upstream-components.md) with its `Last verified:` line, [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md) and every listed line that names the old version, on the same branch.
3. Select "Approve workflows to run" on the pull request to start `release-guard`, and run the [full stack check](../../agents/verify.md#full-stack).
4. Merge it, or close it. The next run proposes the versions again that are not merged.

After your first commit on the branch, the weekly run leaves the proposal alone and fails until you merge or close it.

The versions under "Newer versions that need work by hand" are not in the pull request.

## Change a third-party image

The weekly proposal does step 2 for a newer image. For another version, or a new image:

1. Read the license and the release notes of the new version.
2. Replace the digest in every file that holds it ([images and releases](images-and-releases.md#image-references)) and in `thorondor_cli/templates/`. The Python base image is in `orchestrator/Dockerfile`.
3. Check each fact of [upstream components](upstream-components.md) again, and update its `Last verified:` line and [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md).
4. Run the release guard and the [full stack check](../../agents/verify.md#full-stack).

A new llama.cpp model file follows the same steps by updating the URL and SHA-256 in `thorondor_cli/models.py`.

## Go back to an older version

The [discovery state](../search/discovery-and-engines.md#state) has no version: an orchestrator that cannot read it starts with an empty one.

## Decision

- [Third-party images and models are pinned](../../adr/0800-pinned-images-and-models.md)
- [A deployment updates SearXNG itself](../../adr/0815-a-deployment-updates-searxng-itself.md)
