# Upstream components
[Deployment](README.md) · [System specification](../README.md)

Facts about third-party images, models and tools that this repository cannot check by itself, with the source of each. Read this page before you replace a pinned image or model, or rely on how one behaves. Every fact is about the pinned version.

Last verified: 2026-12-22

An image fact comes from `docker buildx imagetools inspect <image>@<digest>`, which reads the registry without pulling the image. A source link points at the commit or tag the image names.

## SearXNG

`searxng/searxng@sha256:11a9b34cdc0b1ec2b991470a2762ecb5a1a531898289fb51dcd015260450729e`

| Fact | Source |
|---|---|
| Version `2026.8.22-9fea41204`, commit `9fea41204fdfa7a5cfa15b0ebd12904c520478ce`, license `AGPL-3.0-or-later` | Image labels |
| Platforms `linux/amd64`, `linux/arm64` and `linux/arm/v7` | Image index |
| `SEARXNG_SECRET` and `SEARXNG_BASE_URL` replace `server.secret_key` and `server.base_url` of `settings.yml` | [`searx/settings_defaults.py`](https://github.com/searxng/searxng/blob/9fea41204fdfa7a5cfa15b0ebd12904c520478ce/searx/settings_defaults.py) |
| The default `search.formats` is `html` only; a format that is not listed gets `403` | [`searx/settings.yml`](https://github.com/searxng/searxng/blob/9fea41204fdfa7a5cfa15b0ebd12904c520478ce/searx/settings.yml), [`searx/webapp.py`](https://github.com/searxng/searxng/blob/9fea41204fdfa7a5cfa15b0ebd12904c520478ce/searx/webapp.py) |
| `/healthz` returns the constant `OK` | `searx/webapp.py` |
| The rate limits of `limiter.toml` need `server.limiter` and a Valkey server. `server.limiter` is `false` by default, and no stack of this repository sets it or starts Valkey | [`searx/limiter.py`](https://github.com/searxng/searxng/blob/9fea41204fdfa7a5cfa15b0ebd12904c520478ce/searx/limiter.py), `searx/settings.yml` |
| The entry point runs as root and makes the user `searxng` the owner of the mounted configuration folder, unless `FORCE_OWNERSHIP` is changed | [`container/entrypoint.sh`](https://github.com/searxng/searxng/blob/9fea41204fdfa7a5cfa15b0ebd12904c520478ce/container/entrypoint.sh) |

## Crawl4AI

`unclecode/crawl4ai@sha256:4603d7c4d69769673dfa1214fa9abbcac2a874d4d9af07d784782af528b65c68`

| Fact | Source |
|---|---|
| Version `0.9.6`; the image user is `appuser` | Image label `c4ai.version` and image configuration |
| Platforms `linux/amd64` and `linux/arm64` | Image index |
| License Apache-2.0, with an added requirement: a distribution or public use shows a given attribution sentence | [`LICENSE`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/LICENSE) |
| The server listens on every interface only when `CRAWL4AI_API_TOKEN` is set, and on `127.0.0.1` without it | [`deploy/docker/entrypoint.sh`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/entrypoint.sh) |
| Every route needs the token as a bearer token, except the health check, `/`, `/monitor`, `/token` and the pages under `/dashboard`, `/playground` and `/static` | [`deploy/docker/server.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/server.py) |
| `/health` returns `status` `ok`, a timestamp and the version, and checks nothing else | `deploy/docker/server.py` |
| The server starts its own proxy on localhost for the browser. The proxy resolves a host once, refuses it when an address is not globally routable, and connects to the resolved address. `CRAWL4AI_ALLOW_INTERNAL_URLS=true` turns that check off | [`deploy/docker/egress_broker.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/egress_broker.py), [`deploy/docker/egress_proxy.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/egress_proxy.py) |
| A request that names a proxy or browser arguments is refused | [`crawl4ai/async_configs.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/crawl4ai/async_configs.py) |
| The upstream Compose file sets the same user, read-only filesystem, `tmpfs` mounts, dropped capabilities and process limit | [`docker-compose.yml`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/docker-compose.yml) |
| The server opens no new browser while the memory use is at 95 % or more of the memory limit of the container, or of the memory of the host when the container has no limit | [`deploy/docker/utils.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/utils.py), [`deploy/docker/crawler_pool.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/crawler_pool.py), [`deploy/docker/config.yml`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/config.yml) |
| A `page_timeout` above 60,000 milliseconds is lowered to that value | `crawl4ai/async_configs.py` |
| A page with a block pattern, almost no text or no content elements gets `success` `false` and an `error_message` that starts with `Blocked by anti-bot protection` | [`crawl4ai/antibot_detector.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/crawl4ai/antibot_detector.py) |

## Text Embeddings Inference

`ghcr.io/huggingface/text-embeddings-inference@sha256:af92a3852c965393cbdd111865c3a72445d2b430c7daf84269ffdb5cf178f4eb`

| Fact | Source |
|---|---|
| Commit `4150561d42c495fe95f2aebb57fbb602c13ff4e6`, license Apache-2.0 | Image labels, [`LICENSE`](https://github.com/huggingface/text-embeddings-inference/blob/4150561d42c495fe95f2aebb57fbb602c13ff4e6/LICENSE) |
| Platform `linux/amd64` only; `NVIDIA_REQUIRE_CUDA` asks for CUDA 12.9 or later | Image index and environment |
| Listens on port 80 and keeps models in `/data` | [`Dockerfile-cuda`](https://github.com/huggingface/text-embeddings-inference/blob/4150561d42c495fe95f2aebb57fbb602c13ff4e6/Dockerfile-cuda) |
| `/rerank` requires `query` and `texts`, and answers with a list of items with `index` and `score` | [`router/src/http/types.rs`](https://github.com/huggingface/text-embeddings-inference/blob/4150561d42c495fe95f2aebb57fbb602c13ff4e6/router/src/http/types.rs) |
| `/v1/embeddings` refuses more texts than `--max-client-batch-size`, 32 by default | [`router/src/http/server.rs`](https://github.com/huggingface/text-embeddings-inference/blob/4150561d42c495fe95f2aebb57fbb602c13ff4e6/router/src/http/server.rs), [`router/src/main.rs`](https://github.com/huggingface/text-embeddings-inference/blob/4150561d42c495fe95f2aebb57fbb602c13ff4e6/router/src/main.rs) |

## llama.cpp

`ghcr.io/ggml-org/llama.cpp:server@sha256:2244d2b223b49912c7e0c31b4a3654e5e62cf19899f1f36ad30e785eac171a31`

| Fact | Source |
|---|---|
| Build `b10454`, commit `4df29be4f4c3673f428170fda944a5b19f743bb8`, license MIT | Image labels, [`LICENSE`](https://github.com/ggml-org/llama.cpp/blob/4df29be4f4c3673f428170fda944a5b19f743bb8/LICENSE) |
| Platforms `linux/amd64`, `linux/arm64` and `linux/s390x` | Image index |
| `server` is the variant without GPU support; the GPU variants have their own tags, such as `server-cuda` | [`docs/docker.md`](https://github.com/ggml-org/llama.cpp/blob/4df29be4f4c3673f428170fda944a5b19f743bb8/docs/docker.md) |
| `/reranking` and `/rerank` take `query` and `documents`, and need `--embedding --pooling rank` | [`tools/server/README.md`](https://github.com/ggml-org/llama.cpp/blob/4df29be4f4c3673f428170fda944a5b19f743bb8/tools/server/README.md) |
| `-b` is the logical and `-ub` the physical batch size | `tools/server/README.md` |

## Python base image

`python@sha256:7e3a6aca9d74f93cca21a91d86a8dad8c34749afd5b4a98ee481c9c47b9f5ed4` contains Python 3.13.15 for `linux/amd64`, `linux/arm64` and six other platforms (image environment and index).

## Models

Each row is the pinned revision. The source is the model's page on Hugging Face and its API (`https://huggingface.co/api/models/<model>/revision/<revision>`).

| Model | Revision | License | Weights file |
|---|---|---|---|
| [`BAAI/bge-m3`](https://huggingface.co/BAAI/bge-m3) | `5617a9f61b028005a4858fdac845db406aefb181` | MIT | `pytorch_model.bin`, 2.27 GB |
| [`BAAI/bge-reranker-v2-m3`](https://huggingface.co/BAAI/bge-reranker-v2-m3) | `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e` | Apache-2.0 | `model.safetensors`, 2.27 GB |
| [`gpustack/bge-m3-GGUF`](https://huggingface.co/gpustack/bge-m3-GGUF) | `2d48f1737679ad900d5c26c5aad5410e9c70fdca` | MIT | `bge-m3-Q8_0.gguf`, 635 MB |
| [`gpustack/bge-reranker-v2-m3-GGUF`](https://huggingface.co/gpustack/bge-reranker-v2-m3-GGUF) | `3093af03b1a635e67b084b1d8c03c5f5e020fd05` | Apache-2.0 | `bge-reranker-v2-m3-Q8_0.gguf`, 636 MB |

The SHA-256 of both GGUF files on Hugging Face equals the value in `thorondor_cli/models.py`.

## Docker

| Fact | Source |
|---|---|
| `gw_priority` in a Compose file needs Compose 2.33.1 and Docker Engine 28 | [Compose v2.33.1 release notes](https://github.com/docker/compose/releases/tag/v2.33.1), [Engine 28 release notes](https://docs.docker.com/engine/release-notes/28/) |
| `docker compose restart` does not apply a changed environment | [`docker compose restart`](https://docs.docker.com/reference/cli/docker/compose/restart/) |
| `${NAME?}` stops Compose when the variable is unset, and `${NAME:?}` also when it is empty | [Compose interpolation](https://docs.docker.com/reference/compose-file/interpolation/) |

## GitHub

| Fact | Source |
|---|---|
| `docker/metadata-action` v6.2.0 adds the tag `latest` for a `type=semver` entry unless `flavor` turns it off | [README](https://github.com/docker/metadata-action/blob/v6.2.0/README.md#latest-tag) |
| The tags `0.1.0` and `git-1a86c95` of each first-party image have the same digest | `https://ghcr.io/v2/feanorscodesl/<image>/manifests/<tag>` |
