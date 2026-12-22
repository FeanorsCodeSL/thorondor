# Upgrades
[Deployment](README.md) · [System specification](../README.md)

How to bring a running stack to another version, and how to change a third-party image. Read this page before you replace an image or update a checkout that has a running stack.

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

## Change a third-party image

1. Read the license and the release notes of the new version.
2. Replace the digest in every file that holds it ([images and releases](images-and-releases.md#image-references)) and in `thorondor_cli/templates/`. The Python base image is in three Dockerfiles.
3. Check each fact of [upstream components](upstream-components.md) again, and update its `Last verified:` line and [THIRD-PARTY-NOTICES.md](../../../THIRD-PARTY-NOTICES.md).
4. Run the release guard and the [full stack check](../../agents/verify.md#full-stack).

A new model file or revision follows the same steps: `EMBEDDING_MODEL_REVISION` and `RERANKER_MODEL_REVISION` in `.env.example` for the bundled servers, and the URL and SHA-256 in `thorondor_cli/models.py` for llama.cpp.

## Go back to an older version

The page cache and the crawl-job database store a schema version, and an orchestrator refuses a database with a newer version than it knows: it stops with `newer than supported`. When that happens with `PAGE_CACHE_ENABLED` or `CRAWL_JOBS_ENABLED` on, move or delete the file that `PAGE_CACHE_PATH` or `CRAWL_JOB_PATH` names. The older version then starts with an empty database.

## Decision

- [Third-party images and models are pinned](../../adr/0800-pinned-images-and-models.md)
