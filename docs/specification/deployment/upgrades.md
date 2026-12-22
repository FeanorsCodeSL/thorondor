# Upgrades
[Deployment](README.md) · [System specification](../README.md)

How to bring a running stack to another version, how to accept an update proposal, and how to change a third-party image. Read this page before you replace an image or update a checkout that has a running stack.

## Upgrade a stack built from source

1. Update the checkout.
2. Compare `.env` with `.env.example`, and `.env.llamacpp` with its template. Add every key that is new. The orchestrator does not start while one of its keys is missing, and `docker compose config` does not report most of them ([configuration](configuration.md#rules)).
3. Run the deploy script. It builds the images and recreates the containers that changed.

## Upgrade a stack that runs images

1. Add the new keys to the env files, as above.
2. Set the `THORONDOR_*_IMAGE` variables to the new references. The orchestrator and the chunking service come from the same release, because the orchestrator accepts only chunks that are exact slices of its text ([chunking](../chunking/README.md)).
3. Run `docker compose pull` and `docker compose up -d` with the env files and Compose file of the stack.

`docker compose pull` fetches nothing newer for a digest: a new version needs a new reference. The [configurator](../configurator/README.md) describes the upgrade of a managed project.

## Change a setting

Edit the env file and run `docker compose up -d`. `docker compose restart` keeps the old environment.

## Accept an update proposal

Once a week a workflow opens or refreshes the Draft pull request `Update dependencies and images` against `dev`. It contains newer images and Python packages with their locks ([update proposals](../engineering/quality-checks.md#update-proposals)).

1. Read the test result in the text. A failed check stays with the proposal: repair the code on the branch, or close the pull request.
2. For each changed image, read the license and the release notes, and check each listed fact against the new version. Correct [upstream components](upstream-components.md) with its `Last verified:` line, [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md) and every listed line that names the old version, on the same branch.
3. Close and reopen the pull request to run `release-guard` on it, and run the [full stack check](../../agents/verify.md#full-stack).
4. Merge it, or close it. The next run proposes the versions again that are not merged.

After your first commit on the branch, the weekly run leaves the proposal alone and fails until you merge or close it.

The versions under "Newer versions that need work by hand" are not in the pull request.

## Change a third-party image

The weekly proposal does step 2 for a newer image. For another version, or a new image:


1. Read the license and the release notes of the new version.
2. Replace the digest in every file that holds it ([images and releases](images-and-releases.md#image-references)) and in `thorondor_cli/templates/`. The Python base image is in three Dockerfiles.
3. Check each fact of [upstream components](upstream-components.md) again, and update its `Last verified:` line and [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md).
4. Run the release guard and the [full stack check](../../agents/verify.md#full-stack).

A new model file or revision follows the same steps: `EMBEDDING_MODEL_REVISION` and `RERANKER_MODEL_REVISION` in `.env.example` for the bundled servers, and the URL and SHA-256 in `thorondor_cli/models.py` for llama.cpp.

## Go back to an older version

The page cache and the crawl-job database store a schema version, and an orchestrator refuses a database with a newer version than it knows: it stops with `newer than supported`. When that happens with `PAGE_CACHE_ENABLED` or `CRAWL_JOBS_ENABLED` on, move or delete the file that `PAGE_CACHE_PATH` or `CRAWL_JOB_PATH` names. The older version then starts with an empty database. The [discovery state](../search/discovery-and-engines.md#state) has no version: an orchestrator that cannot read it starts with an empty one.

## Decision

- [Third-party images and models are pinned](../../adr/0800-pinned-images-and-models.md)
