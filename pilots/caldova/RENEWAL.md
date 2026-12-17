# Nuvei Brain · Arvelis pilot

## Stage 8 release review

[Inspect the release decision](Release-Review.html) and [operating plan](stage8/review/README.md). The three flows are limited to supervised synthetic demonstrations. Production remains on hold. [Draft PR #46](https://github.com/roy2392/arvelis-company-brain/pull/46) contains the review documents.

## Stage 7 acceptance

Open [the three-flow replay](Stage-7-Acceptance.html) to inspect renewal risk, revoke a sales explanation and recheck case access after a partner account is removed. See [acceptance results and remaining criteria](stage7/README.md).

## Stage 6 Foundry orchestration

Open [Foundry-Pilot.html](Foundry-Pilot.html) for the verified GPT-5.2 renewal answers and gateway controls. See [deployment, verification and pending checks](stage6/README.md).

## Stage 5 sales review

Open [Sales-Review.html](Sales-Review.html) to inspect regional bookings, three slipped deals and the denied control. The local MCP gateway reads the isolated Fabric pilot. Work IQ evidence and user roles are simulated. See [source contracts, tests and live dependencies](stage5/README.md).

## Fabric pilot

Open [Portfolio-Comparison.html](Portfolio-Comparison.html) to compare two simulated account managers using saved answers from Fabric. The live MCP path validates the deployed Fabric IQ ontology, applies the KQL metadata scope and reads OneLake. The pilot includes 83 generated days per account. See [deployment evidence and verification](pilot/README.md).

## Original seven-day replay

Open [Renewal-Risk.html](Renewal-Risk.html) directly in a browser. It contains the synthetic replay and needs no server, account, cloud capacity or network. The HTML includes all 25 synthetic accounts. Keep real customer data out of this offline build.

## Demo walkthrough

1. Start with Q1 2027. Two accounts have fewer active users on 4 November than on 29 October 2026. Together they represent $156,000 of $726,000 renewing ARR.
2. Compare Pravora Financial and Beacon Systems. Pravora has the larger contract. Beacon has the larger percentage decline. Select **Inspect source records** to see the contract ID, account key and seven dated observations. Each reference points to a file in [data](data/) with the header on line 1.
3. Choose **All renewals** to inspect the eight other accounts. Switch quarter to compare a different cohort using the same observation dates.
4. Open the EMEA question at the bottom. The replay explains the missing fields and history. The personal total is withheld.

The page presents precomputed results, with no LLM or live connection. The optional local MCP tool runs the same calculation on each request. See the [evidence and gaps](Stage-1.md) and [delivery plan](Nuvei-Brain-Plan.md).

## Rebuild and test

The calculation and page use standard Python 3.10+ libraries. Run from this directory.

```sh
python3 -m unittest -v
python3 renewal.py --build
python3 renewal.py --quarter "Q1 2027"
python3 renewal.py --scope my-emea --days 90
```

Edit page.html for the interface and renewal.py for the calculation. The build replaces the data placeholder and regenerates Renewal-Risk.html. Input checksums guard against accidentally mixing snapshots.

The optional browser check uses Node with Playwright and Chromium. Set CHROME to an existing Chromium executable to override the Playwright browser. Set PREVIEW to an existing folder to save screenshots.

```sh
npm install --no-save --package-lock=false playwright@1.58.2
npx playwright install chromium
node check_ui.cjs
```

## Optional local MCP

Use an environment with the SDK in requirements-mcp.txt. No client registration is needed for the smoke test. The test starts and stops its own subprocess.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python check_mcp.py
```

For a local MCP client, set the stdio command to the absolute Python executable with the SDK installed and pass the absolute path to renewal_mcp.py as its single argument. No credentials are required. Use the tool named `renewal_risk` with quarter `Q1 2027`, scope `all`, and days `7`. Compare with scope `my-emea` and days `90`. Scope and period are required. This tool has no identity enforcement and deliberately accepts only the synthetic replay for results.

The local verification used the already-installed MCP 1.29.0 SDK. The project does not bundle the Python environment.
