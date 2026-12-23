# Third-party notices

The third-party components that Thorondor uses, with the license and origin of each. This is an engineering inventory, not legal advice.

The repository contains no Python package, no layer of a third-party image and no model file. Whoever distributes a binary or an image attaches an SBOM generated from that exact artifact.

The tables name no versions; the text above each one says which files hold them.

## Images

The image references are in `docker-compose.yml`, `.env.example`, `.env.llamacpp.example`, `.env.production.example` and the three Dockerfiles. [Upstream components](docs/specification/deployment/upstream-components.md) lists each pinned image with its version, its platforms and the license of that version.

| Component | License | Origin |
|---|---|---|
| SearXNG | AGPL-3.0-or-later | https://github.com/searxng/searxng |
| Crawl4AI | Apache-2.0, with an attribution requirement | https://github.com/unclecode/crawl4ai |
| Hugging Face Text Embeddings Inference | Apache-2.0 | https://github.com/huggingface/text-embeddings-inference |
| llama.cpp server | MIT | https://github.com/ggml-org/llama.cpp |
| Python base image | Python Software Foundation License, and the licenses of the operating system packages in the image | https://hub.docker.com/_/python |

### SearXNG

SearXNG runs as an unmodified upstream image, configured through `searxng/settings.yml` and `searxng/limiter.toml`. This repository does not build, vendor, patch or distribute it.

The [AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html) requires that people who use a modified version over a network can get its complete source. Thorondor modifies nothing, so an operator has to keep the image unmodified. An operator who builds a modified SearXNG image has to follow the terms of the AGPL-3.0.

### Crawl4AI

> This product includes software developed by UncleCode (https://x.com/unclecode) as part of the Crawl4AI project (https://github.com/unclecode/crawl4ai).

The [license of the pinned version](https://github.com/unclecode/crawl4ai/blob/v0.9.6/LICENSE), the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) with an added requirement, asks for this sentence in every distribution, publication or public use. Crawl4AI runs as an unmodified upstream image that the orchestrator calls over HTTP. This repository contains none of its source.

### Copies in your own registry

`docker-compose.production.yml` reads the image references of SearXNG and Crawl4AI from variables, so an operator can use copies in another registry. A copy of an unmodified image stays the work of its authors: keep its license notices, the duty to offer its source and its SBOM with the exact copy.

## Python packages

These are the direct dependencies at run time. The versions are in `orchestrator/requirements.txt`, `semantic-chunking-service/requirements.txt` and `pyproject.toml`. The lock files beside the requirements hold every indirect dependency of the services, and `uv.lock` those of the `thorondor` package.

| Package | License | Used by |
|---|---|---|
| FastAPI | [MIT](https://github.com/fastapi/fastapi/blob/master/LICENSE) | Orchestrator, chunking service |
| Uvicorn | [BSD-3-Clause](https://github.com/Kludex/uvicorn/blob/main/LICENSE.md) | Orchestrator, chunking service |
| httpx | [BSD-3-Clause](https://github.com/encode/httpx/blob/master/LICENSE.md) | Orchestrator, chunking service, `thorondor` package |
| Pydantic | [MIT](https://github.com/pydantic/pydantic/blob/main/LICENSE) | Orchestrator, chunking service, `thorondor` package |
| MCP Python SDK | [MIT](https://github.com/modelcontextprotocol/python-sdk/blob/main/LICENSE) | Orchestrator, `thorondor` package |
| idna | [BSD-3-Clause](https://github.com/kjd/idna/blob/master/LICENSE.md) | Orchestrator |
| Trafilatura | [Apache-2.0](https://github.com/adbar/trafilatura/blob/master/LICENSE) | Orchestrator |
| lxml | [BSD-3-Clause, with the notices of bundled code](https://github.com/lxml/lxml/blob/master/LICENSES.txt) | Orchestrator |
| NumPy | [BSD-3-Clause, with the notices of bundled code](https://github.com/numpy/numpy/blob/main/LICENSE.txt) | Chunking service |
| Textual | [MIT](https://github.com/Textualize/textual/blob/main/LICENSE) | `thorondor` package |
| Rich | [MIT](https://github.com/Textualize/rich/blob/main/LICENSE) | `thorondor` package |

## Origin of the chunking code

- **`ClusterSemanticChunker`**, in `semantic-chunking-service/chunking/cluster_semantic.py`, is a first-party implementation of an algorithm that Chroma Research published in "Evaluating Chunking Strategies for Retrieval" (July 2024, https://research.trychroma.com/evaluating-chunking): a search for the best chunk boundaries with dynamic programming over a matrix of cosine similarities. The algorithm is credited to that publication. No source was copied from Chroma, whose published code has the Apache-2.0 license.
- **`RecursiveCharacterTextSplitter`**, in `semantic-chunking-service/chunking/recursive_splitter.py`, is a first-party splitter inspired by the one of LangChain and uses the same hierarchy of separators. It contains no source of LangChain, which has the [MIT license](https://github.com/langchain-ai/langchain/blob/master/LICENSE).

## Models

Model files are not part of this repository, and its license does not cover them. Whoever downloads a model is responsible for following its license. The revisions are in `.env.example` and `thorondor_cli/models.py`, which also holds the checksums of the two GGUF files, and [upstream components](docs/specification/deployment/upstream-components.md#models) lists them with their sizes.

| Model | License | Used by |
|---|---|---|
| [`BAAI/bge-m3`](https://huggingface.co/BAAI/bge-m3) | MIT | Text Embeddings Inference |
| [`BAAI/bge-reranker-v2-m3`](https://huggingface.co/BAAI/bge-reranker-v2-m3) | Apache-2.0 | Text Embeddings Inference |
| [`gpustack/bge-m3-GGUF`](https://huggingface.co/gpustack/bge-m3-GGUF), made from `BAAI/bge-m3` | MIT | llama.cpp server |
| [`gpustack/bge-reranker-v2-m3-GGUF`](https://huggingface.co/gpustack/bge-reranker-v2-m3-GGUF), made from `BAAI/bge-reranker-v2-m3` | Apache-2.0 | llama.cpp server |
