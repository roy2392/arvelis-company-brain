"""Test the actual stdio Company Brain bridge with ordinary business questions.

Each fresh child server records its upstream result and normalized delivery via
the bridge's optional observer. The parent compares that delivery with the result
received over MCP stdio. No prompt instructions or expected values are added.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
import sys

from mcp import ClientSession, types
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.server.stdio import stdio_server

from evaluate_company_brain_e2e import ROOT, evaluate_response, independent_live_data, ordinary_cases, utc_now
from evaluate_company_brain_presentation import canonical_hash, evaluate_delivery
from snowflake_fabric import reject_secrets, safe_write


def load_bridge():
    spec = importlib.util.spec_from_file_location("delivery_stdio_bridge", ROOT / "integrations/claude-fabric-mcp/server.py")
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    if (bridge.WORKSPACE, bridge.AGENT, bridge.TENANT) != (
        bridge.CONFIG["workspace_id"], bridge.CONFIG["agent_id"], bridge.CONFIG["tenant_id"]
    ) or bridge.ALLOWED_TOOLS["agent"] != {bridge.CONFIG["agent_tool_name"]}:
        raise ValueError("Environment overrides would query an unexpected configured agent")
    return bridge


def result_dict(result):
    value = result.model_dump(mode="json") if hasattr(result, "model_dump") else result
    return types.CallToolResult.model_validate(value).model_dump(mode="json")


def capture_observer(path):
    """Capture result objects only; no client headers, tokens or environment."""
    path = Path(path)

    def observe(upstream, delivered):
        raw, normalized = result_dict(upstream), result_dict(delivered)
        document = {"capturedAt": utc_now(), "upstreamResponse": raw, "observerDeliveredResponse": normalized,
                    "upstreamSha256": canonical_hash(raw), "observerDeliveredSha256": canonical_hash(normalized)}
        reject_secrets(document)
        # One observer result per fresh question; never overwrite prior evidence.
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            stream.write(json.dumps(document, indent=2) + "\n")
    return observe


async def serve_capture(path):
    bridge = load_bridge()
    server = bridge.make_server("agent", response_observer=capture_observer(path))
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


async def ask_stdio(question, tool_name, capture_path, config_path):
    child_env = dict(os.environ)
    child_env["ARVELIS_CONFIG"] = str(config_path)
    parameters = StdioServerParameters(
        command=sys.executable, args=[str(Path(__file__).resolve()), "--serve-capture", str(capture_path)],
        cwd=str(ROOT), env=child_env,
    )
    async with stdio_client(parameters) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=dt.timedelta(seconds=660)) as session:
            await session.initialize()
            discovered = await session.list_tools()
            if {tool.name for tool in discovered.tools} != {tool_name}:
                raise ValueError("Unexpected tool exposure from the actual Company Brain stdio bridge")
            response = await session.call_tool(tool_name, {"userQuestion": question}, read_timeout_seconds=dt.timedelta(seconds=660))
            delivered = result_dict(response)
    observed = json.loads(Path(capture_path).read_text())
    if canonical_hash(delivered) != observed["observerDeliveredSha256"]:
        raise ValueError("MCP stdio client result differs from the bridge observer delivery")
    return delivered, observed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "config/demo.json")
    parser.add_argument("--verification", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--serve-capture", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.serve_capture:
        if args.verification or args.output:
            parser.error("Capture server mode cannot also run the parent evaluator")
        asyncio.run(serve_capture(args.serve_capture.resolve()))
        return
    if not args.verification or not args.output:
        parser.error("The parent evaluator requires --verification and --output")
    config_path, verification_path, output = (p.expanduser().resolve() for p in (args.config, args.verification, args.output))
    captures = output.with_name(output.stem + "-captures")
    if output.exists() or captures.exists():
        raise ValueError("Use a new output and capture path; previous evidence must remain unchanged")
    os.environ["ARVELIS_CONFIG"] = str(config_path)
    config = json.loads(config_path.read_text())
    bridge = load_bridge()
    from extend_snowflake_ontology import validate_gate
    import fabric_api as api
    import hashlib
    validate_gate(json.loads(verification_path.read_text()), config)
    target, engineering, snapshots = independent_live_data(api, config)
    cases = ordinary_cases(target, engineering)
    captures.mkdir(parents=True)
    tool_name = next(iter(bridge.ALLOWED_TOOLS["agent"]))
    result = {
        "status": "running", "startedAt": utc_now(), "independentFactsReadAt": utc_now(),
        "independentMethod": "Authenticated active OneLake Delta reads; exact identifier joins; no fixture fallback",
        "sourceVerificationSha256": hashlib.sha256(verification_path.read_bytes()).hexdigest(),
        "transport": "Fresh real MCP stdio child server for each question; optional observer captures the actual upstream and normalized result",
        "promptsContainJoinGuidance": False, "promptsContainExpectedValues": False,
        "snapshots": snapshots, "cases": cases,
    }
    safe_write(output, result)
    for case in cases:
        case["startedAt"] = utc_now()
        capture_path = captures / (case["caseId"] + ".json")
        print(json.dumps({"caseId": case["caseId"], "status": "running"}), flush=True)
        try:
            delivered, observed = asyncio.run(ask_stdio(case["question"], tool_name, capture_path, config_path))
            case.update(
                agentResponse=delivered, upstreamResponse=observed["upstreamResponse"], tool=tool_name,
                captureFile=str(capture_path.relative_to(output.parent)), captureTimestamp=observed["capturedAt"],
                transportEvaluation={"status": "passed", "clientDeliveryMatchesObserver": True,
                                     "observerDeliveredSha256": observed["observerDeliveredSha256"],
                                     "clientDeliveredSha256": canonical_hash(delivered)},
                presentationEvaluation=evaluate_delivery(observed["upstreamResponse"], delivered),
                evaluation=evaluate_response(case["expected"], delivered),
            )
        except Exception as error:
            # Exception messages may contain service internals: retain only type.
            case["evaluation"] = {"status": "failed", "reason": "MCP stdio delivery request failed", "errorType": type(error).__name__}
        case["completedAt"] = utc_now()
        safe_write(output, result)
        print(json.dumps({"caseId": case["caseId"], "businessEvaluation": case["evaluation"]["status"],
                          "presentationEvaluation": case.get("presentationEvaluation", {}).get("status", "failed")}), flush=True)
    result["completedAt"] = utc_now()
    presentation_passed = all(case.get("presentationEvaluation", {}).get("status") == "passed" and
                              case.get("transportEvaluation", {}).get("status") == "passed" for case in cases)
    business_passed = all(case["evaluation"]["status"] == "passed" for case in cases)
    result["presentationStatus"] = "passed" if presentation_passed else "failed"
    result["status"] = "passed" if presentation_passed and business_passed else (
        "presentation-passed-business-review-required" if presentation_passed else "failed")
    safe_write(output, result)
    print(json.dumps({"status": result["status"], "cases": len(cases), "output": str(output)}))
    if result["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception as error:
        print("Company Brain delivery test stopped (" + type(error).__name__ + "); no service details logged.", file=sys.stderr)
        raise SystemExit(1)
