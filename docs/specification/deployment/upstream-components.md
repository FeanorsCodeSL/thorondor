# Upstream components
[Deployment](README.md) · [System specification](../README.md)

Facts about third-party images, models, tools and site interfaces that this repository cannot check by itself, with the source of each. Read this page before you replace a pinned image or model, or rely on how one behaves. Every fact is about the pinned version.

Last verified: 2026-12-22

An image fact comes from `docker buildx imagetools inspect <image>@<digest>`, which reads the registry without pulling the image. A source link points at the commit or tag the image names.

## SearXNG

`searxng/searxng@sha256:56b2e6d3c3d1ba7dc91d85404a84fadf9138e7ccb88bdd55571f2840390354e6`

| Fact | Source |
|---|---|
| Version `2026.12.22-3d7dbb6a3`, commit `3d7dbb6a3d56a70ee3126750a152168a9baca078`, license `AGPL-3.0-or-later` | Image labels |
| Platforms `linux/amd64`, `linux/arm64` and `linux/arm/v7` | Image index |
| `SEARXNG_SECRET` and `SEARXNG_BASE_URL` replace `server.secret_key` and `server.base_url` of `settings.yml` | [`searx/settings_defaults.py`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/settings_defaults.py) |
| The default `search.formats` is `html` only; a format that is not listed gets `403` | [`searx/settings.yml`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/settings.yml), [`searx/webapp.py`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/webapp.py) |
| `/healthz` returns the constant `OK` | `searx/webapp.py` |
| The rate limits of `limiter.toml` need `server.limiter` and a Valkey server. `server.limiter` is `false` by default, and no stack of this repository sets it or starts Valkey | [`searx/limiter.py`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/limiter.py), `searx/settings.yml` |
| `/search` asks the engines that `engines` names, also those that are `disabled`. It leaves out a name it does not know, and asks all engines of the default category when it knows none | [`searx/webadapter.py`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/webadapter.py) |
| `/config` lists every configured engine with `name`, `enabled` and `time_range_support` | `searx/webapp.py` |
| With `time_range`, an engine without `time_range_support` is skipped and not listed in `unresponsive_engines` | [`searx/search/processors/abstract.py`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/search/processors/abstract.py) |
| A word of the query that starts with `!`, `:` or `<` can change the engines, the language or the time limit, or answer with a redirect | [`searx/query.py`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/query.py) |
| After a failure SearXNG suspends an engine for `suspended_times` or `ban_time_on_fail`, in memory; by default up to 15 days after a CAPTCHA of Cloudflare. `0` turns it off | `searx/settings.yml`, `searx/search/processors/abstract.py` |
| The start fails when an engine has the name of one with known languages and `language_support` is not `true` | [`searx/engines/__init__.py`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/engines/__init__.py) |
| The engine `mediawiki` asks for five results per page, and `search_type: text` makes it a full-text search | [`searx/engines/mediawiki.py`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/engines/mediawiki.py) |
| The entry point runs as root and makes the user `searxng` the owner of the mounted configuration folder, unless `FORCE_OWNERSHIP` is changed | [`container/entrypoint.sh`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/container/entrypoint.sh) |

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
| The full Chromium of the image does not start while `~/.config` is not writable. Crawl4AI then logs `Full Chromium failed to start` and uses `chrome-headless-shell`. [This is intended](../../adr/0241-pages-are-opened-with-the-reduced-browser.md). A request cannot choose the browser: `chrome_channel` and `channel` are refused | [`crawl4ai/browser_manager.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/crawl4ai/browser_manager.py), `crawl4ai/async_configs.py` |
| The upstream Compose file sets the same user, read-only filesystem, `tmpfs` mounts and dropped capabilities, and a process limit of 512 | [`docker-compose.yml`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/docker-compose.yml) |
| The server opens no new browser while the memory use is at 95 % or more of the memory limit of the container, or of the memory of the host when the container has no limit | [`deploy/docker/utils.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/utils.py), [`deploy/docker/crawler_pool.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/crawler_pool.py), [`deploy/docker/config.yml`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/config.yml) |
| `max_pages_before_recycle` in the browser configuration of a request replaces the browser session after that number of pages. The server's own value is 200 | [`deploy/docker/crawler_pool.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/deploy/docker/crawler_pool.py), `crawl4ai/async_configs.py` |
| A `page_timeout` above 60,000 milliseconds is lowered to that value | `crawl4ai/async_configs.py` |
| A request whose browser configuration names no `user_agent` gets `DEFAULT_USER_AGENT`, which names Chrome 158 on Linux. The browser of the image is Chromium 159.0.8154.6 | [`crawl4ai/user_agent_generator.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/crawl4ai/user_agent_generator.py), `crawl4ai/async_configs.py` |
| A page with a block pattern, almost no text or no content elements gets `success` `false` and an `error_message` that starts with `Blocked by anti-bot protection` | [`crawl4ai/antibot_detector.py`](https://github.com/unclecode/crawl4ai/blob/v0.9.6/crawl4ai/antibot_detector.py) |

## Text Embeddings Inference

`ghcr.io/huggingface/text-embeddings-inference@sha256:67706e8d2162821a8afa0daf33f4118bb0279e61e3650d3d296e5fe71775264c`

| Fact | Source |
|---|---|
| Version `1.10.1`, commit `e5bae877d23aa17f2f5d44717efb0a7c72e7de44`, license Apache-2.0 | Image labels, [`LICENSE`](https://github.com/huggingface/text-embeddings-inference/blob/e5bae877d23aa17f2f5d44717efb0a7c72e7de44/LICENSE) |
| Platform `linux/amd64` only; `NVIDIA_REQUIRE_CUDA` asks for CUDA 12.9 or later | Image index and environment |
| Listens on port 80 and keeps models in `/data` | [`Dockerfile-cuda`](https://github.com/huggingface/text-embeddings-inference/blob/e5bae877d23aa17f2f5d44717efb0a7c72e7de44/Dockerfile-cuda) |
| `/rerank` requires `query` and `texts`, and answers with a list of items with `index` and `score` | [`router/src/http/types.rs`](https://github.com/huggingface/text-embeddings-inference/blob/e5bae877d23aa17f2f5d44717efb0a7c72e7de44/router/src/http/types.rs) |
| `/v1/embeddings` refuses more texts than `--max-client-batch-size`, 32 by default | [`router/src/http/server.rs`](https://github.com/huggingface/text-embeddings-inference/blob/e5bae877d23aa17f2f5d44717efb0a7c72e7de44/router/src/http/server.rs), [`router/src/main.rs`](https://github.com/huggingface/text-embeddings-inference/blob/e5bae877d23aa17f2f5d44717efb0a7c72e7de44/router/src/main.rs) |

## llama.cpp

`ghcr.io/ggml-org/llama.cpp:server-v1.2.0@sha256:e3f7294ef852457f7eaebcd34bf021e26a5d3433d5f8f01183787debd3e109ca`

| Fact | Source |
|---|---|
| Version `v1.2.0`, commit `7b923e60af99239b876f33c192b736623ab573cf`, license MIT | Image labels, [`LICENSE`](https://github.com/ggml-org/llama.cpp/blob/7b923e60af99239b876f33c192b736623ab573cf/LICENSE) |
| Platforms `linux/amd64`, `linux/arm64` and `linux/s390x` | Image index |
| The stable versions are the releases `v*`, with the image tag `server-v*`. The builds `b*` are pre-releases, and the tag `server` follows them | [Releases](https://github.com/ggml-org/llama.cpp/releases), image labels |
| `server` is the variant without GPU support; the GPU variants have their own tags, such as `server-cuda` | [`docs/docker.md`](https://github.com/ggml-org/llama.cpp/blob/7b923e60af99239b876f33c192b736623ab573cf/docs/docker.md) |
| `/reranking` and `/rerank` take `query` and `documents`, and need `--embedding --pooling rank` or `--reranking` | [`tools/server/README.md`](https://github.com/ggml-org/llama.cpp/blob/7b923e60af99239b876f33c192b736623ab573cf/tools/server/README.md) |
| `-b` is the logical and `-ub` the physical batch size | `tools/server/README.md` |

## Python base image

`python@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534` contains Python 3.13.18 for `linux/amd64`, `linux/arm64` and six other platforms (image environment and index).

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
| `docker compose run` starts a container with the configuration of the service, and publishes no port and takes no network name of the service unless an option asks for it | [`docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/) |
| `docker compose run -v <folder>:<target>:ro` mounts the folder writable when the service already mounts something at that target. A Compose file with `read_only: true` keeps it read-only | Observed with Compose 2.38.1 in `HostConfig.Binds` of `docker inspect` |
| `docker compose restart` does not apply a changed environment | [`docker compose restart`](https://docs.docker.com/reference/cli/docker/compose/restart/) |
| `${NAME?}` stops Compose when the variable is unset, and `${NAME:?}` also when it is empty | [Compose interpolation](https://docs.docker.com/reference/compose-file/interpolation/) |

## Site interfaces

The APIs that the [machine-readable addresses](../page-fetch/crawl4ai-client.md#machine-readable-addresses) use. Thorondor sends no key to them.

| Fact | Source |
|---|---|
| The Stack Exchange API `2.3` answers 300 requests a day for one IP address without a key. `quota_max` and `quota_remaining` of an answer show it | `https://api.stackexchange.com/2.3/info?site=stackoverflow`, [Throttles](https://api.stackexchange.com/docs/throttle) |
| It drops the requests of an IP address that sends more than 30 a second, and an answer with `backoff` asks for a pause of that many seconds | [Throttles](https://api.stackexchange.com/docs/throttle) |
| A filter names the fields of an answer, and never expires or changes | [Custom filters](https://api.stackexchange.com/docs/filters) |
| The filter `STACK_EXCHANGE_FILTER` of `orchestrator/site_addresses.py` holds `items`, `quota_remaining`, `backoff`, `error_id` and `error_message`; of a question `title`, `link`, `question_id`, `score`, `accepted_answer_id`, `body_markdown` and `answers`; of an answer `answer_id`, `question_id`, `score`, `is_accepted` and `body_markdown`. One request returns a question with all its answers | `https://api.stackexchange.com/2.3/filters/<filter, percent-encoded>` |
| `https://api.stackexchange.com/2.3/filters/create?base=none&unsafe=false&include=<fields>` makes such a filter again. `include` lists the fields above, separated by `;`, with a type before the dot: `.items`, `question.title`, `answer.score` | [Create a filter](https://api.stackexchange.com/docs/create-filter) |
| The texts of a safe filter (`unsafe=false`) are HTML-escaped once | [Custom filters](https://api.stackexchange.com/docs/filters) |
| The GitHub API answers 60 requests an hour for one IP address without a token, and then `403` or `429` | [Rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) |
| `/repos/<owner>/<repository>/readme` returns the README in Base64. Above 1 MB, the answer holds no text | [Repository contents](https://docs.github.com/en/rest/repos/contents) |
| Crawl4AI returns the JSON of such an address as an HTML page with the text in `<pre>` | An answer of the pinned image |

## DuckDuckGo result page

What the [browser backup](../search/browser-backup.md) relies on. DuckDuckGo documents neither the structure of the page nor the parameters of its address.

| Fact | Source |
|---|---|
| `https://duckduckgo.com/?ia=web&q=<query>` shows its results in the element with `data-testid="mainline"`. A result of the web is an `li` with `data-layout="organic"`. It holds the title in the link `data-testid="result-title-a"` and the snippet in `data-result="snippet"`, where a date is a `span` of its own. An advertisement has the `data-layout` `ad`; `related_searches` and `wikinlp` were seen too | Pages opened by the pinned Crawl4AI |
| Such a page had ten results of the web, and a request for it took 2.6 to 3.7 s, with the two seconds in which it settles | As above, eight requests |
| `df` with `d`, `w`, `m` or `y` limits the age of the results | `time_range_dict` in [`searx/engines/duckduckgo.py`](https://github.com/searxng/searxng/blob/3d7dbb6a3d56a70ee3126750a152168a9baca078/searx/engines/duckduckgo.py) |
| `!` before a word sends the query to the search of another site, and `\` before the query opens the first result | [Search syntax](https://duckduckgo.com/duckduckgo-help-pages/results/syntax/) |
| A challenge is a form with `id="challenge-form"`. Its parts have classes and `data-testid` values that start with `anomaly-modal`. This project has not met one: the marks come from the pages without scripts that others stored, and nobody checked them on the page with scripts | `is_ddg_captcha` in `searx/engines/duckduckgo.py`, stored pages of [DonSeTch](https://github.com/dondai44423/donsetch/blob/1f3b342caed5241187a3c06c901c6973f618e035/tests/fixtures/ddg-anomaly.html) and [svipall](https://github.com/illien-dev/svipall/blob/6f66e2ec5bd2e8ef43bd897a650c58129efba6ab/crates/svipall/tests/fixtures/search/ddg-html.anomaly.html) |

## GitHub

| Fact | Source |
|---|---|
| `docker/metadata-action` v6.2.0 adds the tag `latest` for a `type=semver` entry unless `flavor` turns it off | [README](https://github.com/docker/metadata-action/blob/v6.2.0/README.md#latest-tag) |
| A pull request that a workflow opens or updates with `GITHUB_TOKEN` creates workflow runs that wait until a person with write access selects "Approve workflows to run". A plain push with that token starts no workflow | [`GITHUB_TOKEN`](https://docs.github.com/en/actions/concepts/security/github_token) |
| The tags `0.1.0` and `git-1a86c95` of each first-party image have the same digest | `https://ghcr.io/v2/feanorscodesl/<image>/manifests/<tag>` |
