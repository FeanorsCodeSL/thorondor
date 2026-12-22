# Images and releases
[Deployment](README.md) · [System specification](../README.md)

Where each image reference is kept, what `publish-images` publishes and what uses the result. Read this page before you change an image reference or publish a release. What was checked about each third-party image is in [upstream components](upstream-components.md).

## Image references

| Image | Reference in | Form |
|---|---|---|
| SearXNG | `THORONDOR_SEARXNG_IMAGE` in `.env.example` and `.env.production.example`, which every stack reads | Digest |
| Crawl4AI and Text Embeddings Inference | `docker-compose.yml`, `.env.example`, `.env.production.example` | Digest |
| llama.cpp | `.env.llamacpp.example` | Tag `server-v<version>` with a digest |
| Python base image | `orchestrator/Dockerfile`, `semantic-chunking-service/Dockerfile`, `ssrf-proxy/Dockerfile` | Digest |
| `thorondor-orchestrator`, `thorondor-chunker` and `thorondor-egress-proxy` | `.env.example`, `.env.production.example` | Tag `0.1.0` at `ghcr.io/feanorscodesl` |

`thorondor_cli/templates/` holds a copy of each `.env*.example` file. The release guard rejects `:latest` in the Compose files and templates, a copy that differs, a Crawl4AI image without a digest in `docker-compose.yml`, a SearXNG image without a digest in `.env.example`, and a SearXNG or Crawl4AI image without a digest in `.env.production.example`. It does not check the digest of the other references.

The SearXNG digest of the templates is the start of a new deployment. The env file of a deployment that [updates SearXNG itself](upgrades.md#let-searxng-update-itself) names a newer one.

## What the workflow does

`.github/workflows/publish-images.yml` runs on a pushed tag `v*.*.*`, or by hand with the inputs `image_tag` and `create_release`.

1. The job `validate` runs the Bash release guard, compiles the Python sources, runs the three test suites and renders `docker-compose.production.yml`.
2. The job `images` builds the three first-party images for `linux/amd64` and `linux/arm64`, pushes them to `ghcr.io/feanorscodesl` and stores one artifact `image-digest-<image>` per image, with its digest reference and tags.
3. The job `release` runs for a tag, or by hand with `create_release`. It joins the three files into `THORONDOR_IMAGE_DIGESTS.md` and attaches it to the GitHub release of the tag, which it creates when it is missing.

| Tag of an image | Written when |
|---|---|
| The version without `v` | A tag `v*.*.*` is pushed |
| `latest` | A tag `v*.*.*` is pushed |
| `image_tag` | The workflow is run by hand |
| `git-<short commit>` | Always |

A run by hand with an existing `image_tag` moves that tag to the new image. Only a digest names one image for good.

## What uses the images

- The [production slice](production-slice.md) and the project the [configurator](../configurator/README.md) manages read the `THORONDOR_*_IMAGE` variables.
- The base stack builds its own first-party images. Of those variables it reads only `THORONDOR_SEARXNG_IMAGE`.
- `create_release` and the digest file serve people: no file of the repository reads them.

## Limits

- The job `release` has no checkout and names no repository, so `gh` cannot tell which repository to use and the job fails. The images are pushed by then. Take the digests from the `image-digest-*` artifacts, and create the release by hand.
- The images tagged `0.1.0` are built from commit `1a86c95`, whose orchestrator serves `/healthz` and not `/health`. Everything that polls `/health` times out with them.
- A release does not set a version in the code: `version` in `pyproject.toml` and `THORONDOR_VERSION` in `thorondor_contracts.py` are `0.0.0`.
- Publishing needs the repository owner's authorization for that run ([verification playbook](../../agents/verify.md#human-gated-full-sweeps)).

## Decision

- [Third-party images and models are pinned](../../adr/0800-pinned-images-and-models.md)
- [Production runs first-party images published by one workflow](../../adr/0801-published-first-party-images.md)
- [A deployment updates SearXNG itself](../../adr/0815-a-deployment-updates-searxng-itself.md)
