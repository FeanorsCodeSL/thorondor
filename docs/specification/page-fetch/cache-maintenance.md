# Cache maintenance command
[Page fetch](README.md) · [System specification](../README.md)

How an operator inspects the page cache and deletes pages from it. Read this page before you run or change the command, which is `_run_cli` in `orchestrator/page_cache.py`.

The command works on the database file, inside the orchestrator container, and needs no running cache. There is no HTTP route for it: whoever can run a command in the container, or open the file, can use it.

```bash
docker exec <orchestrator container> python -m orchestrator.page_cache --path <PAGE_CACHE_PATH> stats
docker exec <orchestrator container> python -m orchestrator.page_cache --path <PAGE_CACHE_PATH> clear-url <URL>
docker exec <orchestrator container> python -m orchestrator.page_cache --path <PAGE_CACHE_PATH> cleanup
```

`<PAGE_CACHE_PATH>` is the value of that variable in the environment file.

| Command | Effect | Output |
|---|---|---|
| `stats` | Counts pages and watch states | `{"bytes": <file size>, "entries": <pages>, "target_snapshots": <watch states>}` |
| `clear-url <URL>` | Deletes every stored page of that URL, for all capability lists and cleaner versions, with its watch history | `{"deleted": <pages>}` |
| `cleanup` | Deletes the pages whose retention has ended | `{"deleted": <pages>}` |

A command that succeeds exits with `0`. A missing `--path` or command exits with `2`.

## Limits

- Every command opens the database the way the service does: it creates a missing file and its folders, deletes expired pages, and sets an unreadable file aside. `stats` on a wrong path therefore creates an empty database and reports zero pages, and `cleanup` usually reports `0`, because opening the file already deleted the expired pages.
- `clear-url` matches the requested URL, normalized as in the [cache key](page-cache.md#cache-key), with its query. A page reached through a redirect is found under the URL that was requested, not under its final URL. A URL that is not stored gives `{"deleted": 0}`.
- Deleting a page does not shrink the file. The bytes of a deleted page can stay in it until SQLite reuses the space. To remove them, stop the orchestrator and delete the database file.

## Decision

[Cache maintenance is a local command](../../adr/0229-cache-maintenance-is-a-local-command.md)
