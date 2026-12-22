# System specification

What Thorondor does, one capability per folder. A capability's `README.md` says what it owns, how it behaves, where to change it, how it is verified, its entry points and its decisions; each topic in the folder holds one rule or behavior. Terms are in the [glossary](../../GLOSSARY.md) and decisions in the [decision records](../adr/README.md).

## Journeys

### An agent searches the live web

1. The agent sends a query to `POST /v1/search` or to the MCP tool `web_search` ([Agent interface](agent-interface/README.md)).
2. The orchestrator plans sub-queries and discovers URLs through SearXNG ([Search](search/README.md)).
3. It drops every URL whose address is blocked ([URL safety](url-safety/README.md)).
4. It selects the URLs to read ([Search](search/README.md)) and has Crawl4AI fetch the pages ([Page fetch](page-fetch/README.md)).
5. The chunking service splits the cleaned Markdown into chunks ([Chunking](chunking/README.md)).
6. The orchestrator reranks the chunks against the query and returns passages with their citations ([Search](search/README.md)).

### An agent reads pages it knows

1. The agent sends one to four URLs to `POST /v1/fetch` or to the MCP tool `web_fetch` ([Agent interface](agent-interface/README.md)).
2. The orchestrator checks the address of each URL ([URL safety](url-safety/README.md)).
3. It returns one typed outcome per URL, from the page cache when the cache is enabled and holds a usable copy, and from a live fetch otherwise ([Page fetch](page-fetch/README.md)).

### An agent maps or crawls one site

1. The agent sends a seed URL and limits to `POST /v1/map`, `POST /v1/crawl` or the matching MCP tool, or creates a job with `POST /v1/crawl/jobs` ([Agent interface](agent-interface/README.md)).
2. The orchestrator applies the robots rules of the site, reads its sitemaps and follows page links inside the scope and the limits ([Site crawl](site-crawl/README.md)).
3. It checks the address of each URL before it requests the page ([URL safety](url-safety/README.md)).
4. A crawl returns the same typed result per page as a fetch ([Page fetch](page-fetch/README.md)).

### A person starts the stack and connects an agent

1. The person writes the environment files and downloads the model files ([Configurator](configurator/README.md)).
2. A deploy script starts the Compose stack, waits until `/health` is `ok` and runs a test search ([Deployment](deployment/README.md)).
3. The dashboard screen `Wire MCP` writes the MCP entry of an agent client ([Configurator](configurator/README.md)).
4. The agent calls the MCP tools ([Agent interface](agent-interface/README.md)).

## Capabilities

| Capability | Owns |
|---|---|
| [Search](search/README.md) | Turning a query into ranked, cited passages from the live web |
| [Page fetch](page-fetch/README.md) | Reading known URLs: typed outcomes, structured extraction, the optional page cache, change detection and target watches |
| [Site crawl](site-crawl/README.md) | Mapping and crawling one site within limits, robots policy included, and durable crawl jobs |
| [Chunking](chunking/README.md) | The standalone service that splits text into semantic chunks |
| [URL safety](url-safety/README.md) | Which addresses may be contacted, how a URL is identified, and the isolated egress of the crawler |
| [Agent interface](agent-interface/README.md) | The REST and MCP contracts, error shapes, request limits, health, logging and MCP conformance |
| [Configurator](configurator/README.md) | The `thorondor` command and dashboard a person uses to configure, deploy and connect the stack |
| [Deployment](deployment/README.md) | The Compose stacks, images, environment variables, deploy and smoke scripts, and releases |
| [Engineering](engineering/README.md) | Conventions, tests, quality checks and continuous integration |

## Maps

- [Implementation map](implementation.md): source path → capability.
- [References](references.md): question → material.
- [User stories](stories.md): the product contracts, one per feature.
