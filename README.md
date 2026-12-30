# Thorondor

<a href="https://feanorscode.com/en#thorondor"><img src="docs/images/card.png" alt="Thorondor. Web search for agents, on your machine." width="100%"></a>

**Give AI agents web search with sources, ranked on your own machine.**

[![Checks](https://github.com/FeanorsCodeSL/thorondor/actions/workflows/release-guard.yml/badge.svg?branch=main)](https://github.com/FeanorsCodeSL/thorondor/actions/workflows/release-guard.yml)
[![Latest release](https://img.shields.io/github/v/release/FeanorsCodeSL/thorondor?label=release)](https://github.com/FeanorsCodeSL/thorondor/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Thorondor gives an AI agent a web search that you run on your own machine. The agent asks a question; Thorondor looks it up on public search engines, reads the pages it finds, and hands back the few passages that answer the question best, each with a link to its source.

The models that sort and rank the passages run on your machine too, so you need no account with a paid search service.

## What it does

- **Searches the live web.** A question goes in; ranked passages with their sources come out. Your agent can say that a question is about code or science, and Thorondor then also asks places made for that, such as Stack Overflow or arXiv.
- **Goes easy on search engines.** It asks a few at a time, pauses between questions, and leaves an engine alone for a while when it refuses. All your agents share these pauses.
- **Reads pages you name.** Give it one to four addresses. For each one it reads the live page and returns the content, or says why it could not get it: the site refused, the page took too long, the address is not allowed.
- **Explores one site.** It lists the pages of a site, or reads a limited number of them, and follows the rules the site sets for crawlers in its `robots.txt`.

## Start it

These steps build Thorondor from its source code and run everything in Docker, the models included. The models run on the processor, so you need no graphics card.

You need:

- Git
- Docker Engine 28 or later with Compose 2.33.1 or later, running Linux containers
- Python 3.13 or later
- PowerShell 7 on Windows, or Bash with `curl` on Linux
- Room for the Docker images and about 1.3 GB of model files

**1. Get the code.**

```
git clone https://github.com/FeanorsCodeSL/thorondor.git
cd thorondor
```

**2. Install the `thorondor` command.** It goes into a private folder, `.venv`, and you use it in step 3 to download the models.

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
```

Bash:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

**3. Create the settings files and download the models.** Keep the `--project-dir .` part: it puts the models in the `models` folder here, where the next step looks for them.

PowerShell:

```powershell
Copy-Item .env.example .env
Copy-Item .env.llamacpp.example .env.llamacpp
thorondor --project-dir . download-models
```

Bash:

```bash
cp .env.example .env
cp .env.llamacpp.example .env.llamacpp
thorondor --project-dir . download-models
```

**4. Start it.** The first time takes a while, because Docker downloads and builds the images.

PowerShell:

```powershell
.\scripts\deploy-llamacpp.ps1
```

Bash:

```bash
bash scripts/deploy-llamacpp.sh
```

The script downloads any missing model files into `models/`, starts the stack, waits until Thorondor answers, and runs a test search printing the result.

If another program already uses port `8080`, set a different `ORCHESTRATOR_PORT` in `.env` before this step and use that port in every address below.

## Try a search

PowerShell:

```powershell
Invoke-RestMethod http://localhost:8080/health

$question = @{ query = "What changed in the latest Python release?"; token_budget = 3000 } | ConvertTo-Json
$answer = Invoke-RestMethod http://localhost:8080/v1/search -Method Post -ContentType "application/json" -Body $question
$answer.passages | Format-List citation_id, text
$answer.citations | Format-List id, title, url
$answer.stats.reranked
```

Bash:

```bash
curl -s http://localhost:8080/health

curl -s http://localhost:8080/v1/search \
  -H "Content-Type: application/json" \
  -d '{"query": "What changed in the latest Python release?", "token_budget": 3000}' \
  | python3 -m json.tool
```

The first command answers with the status `ok`. The search returns `passages`, the text that answers your question, and `citations`, the pages the text comes from; the number in `citation_id` tells you which page belongs to which passage. When `reranked` under `stats` is `true`, the ranking model has put the best passages first.

## Connect an agent

Thorondor speaks MCP, the protocol AI agents use to call tools. In the settings of your agent, add an MCP server that uses streamable HTTP, with this address:

```
http://localhost:8080/mcp
```

If your agent starts MCP servers as a command instead, give it the full path of `thorondor-mcp`, which step 2 put in `.venv\Scripts` on Windows and in `.venv/bin` on Linux. If you changed the port, also set `THORONDOR_BASE_URL` to `http://localhost:<your port>` for it.

Your agent then has four tools: `web_search` to search, `web_fetch` to read pages it knows, `web_map` to list the pages of a site and `web_crawl` to read several pages of a site.

## Stop it

This command works in both shells and keeps your settings, the models and anything Thorondor stored:

```
docker compose --env-file .env --env-file .env.llamacpp -f docker-compose.yml -f docker-compose.llamacpp.yml --profile llamacpp-models down
```

To start it again, repeat step 4.

## What it does not do

- **It does not write answers.** It returns evidence, and your agent writes the answer.
- **It does not keep a copy of the web.** Every search reads the web again.
- **It does not hide your searches.** Search terms go to public search engines, and the sites it reads see a visit from your network.
- **It does not ask permission to open a single page.** A page you name, or one that a search found, opens as in a normal browser, without a look at the rules the site sets for robots. Only when it explores a whole site does it say its name and follow those rules.
- **It does not solve tests made for people.** When a site or a search engine asks for proof that a person is there, it stops.
- **It has no login.** It listens only on your own machine unless you change that. Before you open it to a network, put something in front of it that asks for a login and limits use; the [security policy](SECURITY.md) says more.
- **It does not vouch for what a page says.** Text from the web is marked as untrusted, because a page can be wrong or can try to trick an agent.
- **It does not act on pages or keep a schedule.** It does not click, sign in or fill in forms, and it sends no alerts.

## Map

- [What Thorondor does, part by part](docs/specification/README.md)
- [What you can do with the `thorondor` command and its dashboard](docs/specification/configurator/README.md)
- [Settings, other ways to run it, updates and releases](docs/specification/deployment/README.md)
- [Every address and tool an agent can call](docs/specification/agent-interface/README.md)
- [Find a document for what you need](docs/README.md)
- [The words Thorondor uses](GLOSSARY.md)
- [Why it works the way it does](docs/adr/README.md)

## Contribute

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to set up a development copy. Before you share a change, run `.\scripts\check-release-guard.ps1`, or `bash scripts/check-release-guard.sh`. It must pass, and it also fails when the documentation is incomplete or a link is broken.

## License

MIT, see [LICENSE](LICENSE). The software Thorondor uses has its own licenses, listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
