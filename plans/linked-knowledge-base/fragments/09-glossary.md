# Glossary terms of ticket 09

## Language

### Deployment

**Base stack**:
The Compose services that `docker-compose.yml` starts without a profile: the orchestrator, the chunking service, the egress proxy, SearXNG and Crawl4AI.
_Avoid_: core stack, default stack (for the services without model servers)

**Model server**:
The program that answers embedding, rerank or chat requests over HTTP. Thorondor calls it and never contains its model.
_Avoid_: provider, inference container (for a server of any origin)

**Bundled model servers**:
The embedding server and the reranker that a Compose profile starts beside the base stack.
_Avoid_: bundled models (for the servers), default models

**llama.cpp overlay**:
The Compose file that replaces both bundled model servers with llama.cpp servers that read local GGUF files.
_Avoid_: llama.cpp stack, local mode (for the Compose file)

**Production slice**:
The Compose file that runs published images only and joins a Docker network of another stack, which holds the model servers and the callers.
_Avoid_: production overlay, production stack (it is complete without a second Compose file and starts no model server)

**Shared network**:
The existing Docker network that the production slice joins and that `THORONDOR_APP_NETWORK` names.
_Avoid_: app network (outside the Compose file), internal network (for a network that Compose creates)

**First-party image**:
The image of the orchestrator, the chunking service or the egress proxy, built from this repository.
_Avoid_: Thorondor image (without saying which of the three)

**Digest reference**:
An image name followed by `@sha256:` and a hash. It names one build for good, while a tag can move to another build.
_Avoid_: pinned tag, version (for a digest)

**Environment template**:
A tracked `.env*.example` file that holds every key with its default. An operator copies it and edits the copy.
_Avoid_: example env, sample configuration

**Smoke check**:
A live search that a script sends to a running stack, with conditions on the answer.
_Avoid_: smoke test (for a pytest test), health check (for a request to `/health`)

**Investigation mode**:
The variant of the smoke check that sends two broader searches and requires URL diagnostics.
_Avoid_: research mode, `research` (for the search profile)
