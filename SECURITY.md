# Security Policy

Which versions of Thorondor get security fixes, how to report a weakness, and what a person who runs Thorondor has to protect.

## Supported Versions

Security fixes land on `main` and ship in the next release. Older releases get no fixes.

## Reporting a Vulnerability

[Report a vulnerability privately on GitHub](https://github.com/FeanorsCodeSL/thorondor/security/advisories/new). Keep sensitive details out of public issues and pull requests. The following information helps maintainers assess a report.

- the route, script or container that is affected;
- the steps that show the problem;
- the effect you expect;
- whether it needs a configuration other than the default.

Leave out working secrets, private addresses and the data of other people.

## What You Protect Yourself

Thorondor is made to run on your own computer or server, for callers you trust.

- **Access.** Thorondor has no login and does not limit how much one caller uses it. The template publishes it at `127.0.0.1` only. Before another machine can reach it, put a reverse proxy in front of every route that provides TLS, a login, permissions and a rate limit per caller ([Access](docs/specification/agent-interface/access.md)).
- **Web content.** Everything that comes from a page is marked as untrusted. It is not cleaned of instructions, and Thorondor does not check whether it is true. Your agent has to treat it as data and never as an instruction ([Untrusted content](docs/specification/agent-interface/untrusted-content.md)).
- **Your network.** The orchestrator checks the address of a URL before the crawler gets it, and Crawl4AI connects to the page through its own proxy, on an outbound network that no other service joins ([URL safety](docs/specification/url-safety/README.md)). Keep that separation when you change a Compose file, ensure the orchestrator's external production network permits DNS resolution for address checks, protect internal networks with a firewall as well, and limit the sites that may be read when your environment needs it ([Domain lists](docs/specification/url-safety/domain-lists.md)).
- **Persistent state.** Discovery scheduling keeps source pause and rest state in the `thorondor-state` volume at `/var/lib/thorondor`. Thorondor does not store copies of fetched pages or crawl jobs.
- **Secrets.** The `.env` files hold keys. Do not commit them ([Secrets](docs/specification/deployment/secrets.md)).
