# Glossary terms of agent-interface

## Language

### Interfaces

**Tool**:
One of the four operations that Thorondor offers over MCP: `web_search`, `web_fetch`, `web_map` and `web_crawl`.
_Avoid_: function, command, skill

**Stdio proxy**:
The command `thorondor-mcp`: it runs next to the agent client and passes each tool call to a running Thorondor over REST.
_Avoid_: egress proxy (the service that checks addresses), MCP server alone, bridge

**In-process server**:
The MCP server that does the work inside its own process and speaks over standard input and output, without the REST routes.
_Avoid_: stdio proxy (it only forwards), local mode

**Request ID**:
The value that joins the log lines of every service that worked on one request.
_Avoid_: trace ID, correlation ID, job ID (the name of a crawl job)

### Results and errors

**Outcome code**:
A value of a closed list that says how an operation, or the fetch of one page, ended. A caller decides on the code and never on a message.
_Avoid_: message, status (the HTTP status code)

**Tool error**:
The result of a tool call that could not do its work. It carries a code, and the call itself was valid.
_Avoid_: protocol error (the call was not valid MCP), failed page (an outcome code inside a successful result)

**Untrusted content**:
Everything that comes from a web page. It is data, and an instruction inside it has no authority.
_Avoid_: unsafe content, malicious content

### Limits

**Slot**:
The permission of one request to run. Each kind of operation has a fixed number, and a request without one is refused.
_Avoid_: worker, thread, connection

**Route deadline**:
The longest time one request may run. When it passes, the work is cancelled and not only the answer.
_Avoid_: timeout alone (a stage and a client have their own)

### MCP protocol

**Protocol revision**:
The dated identifier of one version of the MCP specification, such as `2026-07-28`. It names a version and is not the date of an event.
_Avoid_: API version, release date

**Legacy handshake**:
The older way to open an MCP conversation, with an `initialize` request and without the headers of the current revision.
_Avoid_: old API, fallback

**Header mismatch**:
The refusal of an MCP request whose headers are missing or do not agree with its body.
_Avoid_: bad request alone, authentication error

### Conformance

**Conformance profile**:
The file that lists the scenarios of the public MCP test suite that Thorondor runs, and how each one counts.
_Avoid_: search profile (a set of search limits), test plan

**Claim**:
The exact sentence that a clean conformance run supports.
_Avoid_: certification, compliance

**Direct gate**:
A scenario in which every check counts.
_Avoid_: required scenario (all scenarios of the profile are required to run)

**Mixed scenario**:
A scenario in which the profile says for each check whether it counts.
_Avoid_: partial scenario

**Fixture-dependent scenario**:
A scenario that needs the tools of a reference server. It is run and recorded and never counts.
_Avoid_: skipped scenario, failed scenario

**Disposition**:
How one check counts: as a gate, as information, as dependent on fixtures, or as unknown to the profile.
_Avoid_: severity, status (whether the check passed)

**Run manifest**:
The file in which a conformance run records what it executed. Only what it names is judged.
_Avoid_: report, evaluation (the judgement of the run)

**Clean run**:
A conformance run in which every condition of the profile holds.
_Avoid_: green run, passed run
