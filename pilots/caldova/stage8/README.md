# Stage 8 · Release decision and replay

Open [Release-Review.html](../Release-Review.html) or read the [operating plan](review/README.md). [Draft PR #46](https://github.com/roy2392/arvelis-company-brain/pull/46) contains the three files in review/ only. The PR does not ship the local evaluator, records or agent settings.

## Scope

This is a local, closed evaluation of an isolated synthetic pilot. The gate always withholds deployment. It neither authenticates human approvals nor provides a path to production. The two observed coverage omissions are generated test signals, not user messages. The batch cannot activate a proposal. The recurring schedule, real deployment rollback and approval system are intentionally inactive.

The [reference manifest](reference.json) freezes source files, the generated dataset and the local configuration. The [live checks](live.json) compare the engineering graph to 36 exact synthetic paths derived from the matching engineering Delta tree. The pilot ontology has eight bindings but its own graph was not queryable. The [rehearsal](report.json) records the local baseline, candidate, negative control and restore results. These checks use the fixed 4 November 2026 simulation clock for access and business data.

## Local checks

Use Python 3.12 on macOS or Linux with [the pilot dependencies](../stage6/requirements.txt). From the project root run the following commands.

```sh
python3 -m unittest -q
python3 -m stage8.replay
node stage8/check_ui.cjs
```

Playwright with Chromium is needed for the browser check. The optional CHROME environment variable selects a browser binary.

Run `python3 -m stage8.rehearse` only in a scratch copy to renew the local report. It runs three passes through the local gateway against fixtures, then writes stage8/report.json. It does not make cloud calls. The temporary version store lives only for that exercise. The evaluator tests the proposed wording on the frozen renewal answers and checks the actual replay values and references independently. The candidate cannot alter the registered skill. The negative control corrupts a copy of an answer. A separate rejected catalog change cannot be selected. Timings will vary. The saved PR describes the original run.

For the one-shot offline feedback batch, run `python3 -m stage8.feedback --ledger .venv/feedback.sqlite` with an existing local .venv directory. It uses the saved synthetic omissions by default. Repeating the same input produces no second proposal. The optional --input accepts a JSON array of at most 10,000 allowlisted events. Empty batches create no ledger. Only accepted event digests and categorical summaries are persisted. The demonstration ledger is disposable. No scheduler, notification or PR automation was enabled.

## Read-only cloud checks

The optional `python3 -m stage8.check_live` requires the operator's Azure CLI session and refreshes stage8/live.json. It checks the original graph, the separate pilot graph, pilot KQL scopes, current Fabric definition and existing Foundry agent definition. This can consume Fabric capacity. It does not run model inference or refresh either graph. The local engineering join fixture is included. Rebuilding that fixture with stage8.engineering requires the sibling Arvelis repository snapshot and is unnecessary for the packaged replay.

The MCP dependency emitted a Pydantic lifespan annotation warning on this machine. The HTTP harness started, served and shut down successfully.
