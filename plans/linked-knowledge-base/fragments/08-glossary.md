# Glossary terms of the configurator

Terms for the `### Configurator` group under `## Language` of `GLOSSARY.md`.

**Dashboard**:
The full-screen terminal interface that opens with the command `thorondor`.
_Avoid_: TUI, wizard (a fixed sequence of questions), web dashboard

**Project folder**:
The folder whose settings and Compose files the command reads and changes.
_Avoid_: working directory (the folder a shell is in), installation

**Managed project**:
A project folder that the command created, marked as its own and filled with the packaged files.
_Avoid_: managed installation, checkout (a copy of the repository)

**Model mode**:
Where the embedding model and the reranker run: in containers of the stack with Text Embeddings Inference, in containers of the stack with llama.cpp, or on servers a person already runs.
_Avoid_: profile (the Compose profile a mode activates), backend

**Own endpoint**:
The address of a model server that a person runs outside the stack. The dashboard calls the mode for it "BYO", bring your own.
_Avoid_: custom endpoint, external provider (a hosted service)

**Host overlay**:
The generated Compose file that lets the chunker reach an embedding server outside the stack.
_Avoid_: override file, production overlay (the environment file with released images)

**Host rewrite**:
The replacement of `localhost` in an own endpoint with the name by which a container reaches the computer it runs on.
_Avoid_: redirect, proxy

**Issue**:
A problem in the settings of a project, with a severity and the dashboard action that solves it.
_Avoid_: error (one of the severities), ticket (a tracked piece of work)

**Connection test**:
A minimal real request to a model server that a person starts from the dashboard.
_Avoid_: health check (reports only that a process runs), probe

**Model file**:
A file with the weights of one model, in the GGUF format that llama.cpp loads.
_Avoid_: GGUF, model (the model itself, whatever its file)

**Agent client**:
A program on a person's computer that runs an agent and can call MCP tools, such as Claude Code, Codex or OpenCode.
_Avoid_: harness, agent (what the client runs), caller (anything that sends a request)

**Wire**:
To write the MCP entry of Thorondor into the configuration of an agent client.
_Avoid_: install, register

**Delivery**:
How a wired agent client reaches the tools: by starting the command `thorondor-mcp` or by calling the HTTP address of the stack.
_Avoid_: transport (the protocol term), mode
