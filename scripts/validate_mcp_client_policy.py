"""Observe an operator-run client or audience deny/restore drill; default is offline.

This runner never changes Azure policy, credentials or permissions. It uses one
real native token, fresh HTTP sessions, and independently checked Azure state.
The operator must retain restoration inputs independently of this process.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import copy
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
from urllib.parse import urlsplit
import uuid

import validate_remote_mcp as common
import validate_remote_mcp_access as access
from deploy_remote_mcp import private_create


class PolicyFailure(Exception):
    pass


def fail(code):
    raise PolicyFailure(code)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_boundary(config, target, boundary):
    if boundary not in {"client", "audience"}:
        fail("invalid_target")
    try:
        identifiers = [config["backend_client_id"], config["validation_client_id"], target["claude"]]
        if (any(not isinstance(value, str) or str(uuid.UUID(value)) != value for value in identifiers)
                or len(set(identifiers)) != 3):
            fail("invalid_target")
    except (KeyError, ValueError, TypeError, AttributeError):
        fail("invalid_target")


def target_config(subscription, group, app, claude, baseline_revision):
    if any(not isinstance(value, str) or str(uuid.UUID(value)) != value.lower()
           for value in (subscription, claude)):
        fail("invalid_target")
    if (not re.fullmatch(r"[A-Za-z0-9_.()-]{1,90}", group)
            or not re.fullmatch(r"[a-z][a-z0-9-]{0,30}[a-z0-9]", app)):
        fail("invalid_target")
    target = {"subscription": subscription.lower(), "group": group, "app": app,
              "claude": claude.lower(), "baseline_revision": baseline_revision}
    revision_name(baseline_revision, target)
    return target


def revision_name(value, target):
    if not isinstance(value, str) or not re.fullmatch(re.escape(target["app"]) + r"--[a-z0-9-]{1,64}", value):
        fail("invalid_revision_signal")
    return value


def cli_json(arguments):
    try:
        result = subprocess.run(["az", *arguments, "--only-show-errors", "--output", "json"],
                                capture_output=True, text=True, check=False, timeout=30)
        if result.returncode or len(result.stdout) > 4 * 1024 * 1024:
            fail("cloud_read_failed")
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        fail("cloud_read_failed")


def read_cloud_state(target):
    """Only show/list operations; raw resource JSON stays in process memory."""
    scope = ["--subscription", target["subscription"], "--resource-group", target["group"], "--name", target["app"]]
    before = cli_json(["containerapp", "show", *scope])
    revisions = cli_json(["containerapp", "revision", "list", *scope])
    after = cli_json(["containerapp", "show", *scope])
    if before != after:
        fail("cloud_state_changed_during_read")
    return {"app": after, "revisions": revisions}


def normalized_template(template, *, boundary="client", expected_audience=None):
    value = copy.deepcopy(template)
    value.pop("revisionSuffix", None)
    containers = value.get("containers")
    if not isinstance(containers, list) or len(containers) != 1:
        fail("unexpected_template")
    environment = containers[0].get("env")
    if not isinstance(environment, list) or any(not isinstance(row, dict) or not isinstance(row.get("name"), str) for row in environment):
        fail("unexpected_template")
    names = [row["name"] for row in environment]
    if (len(names) != len(set(names)) or names.count("MCP_ALLOWED_CLIENT_IDS") != 1
            or names.count("ENTRA_CLIENT_ID") != 1):
        fail("unexpected_template")
    policy = next(row for row in environment if row["name"] == "MCP_ALLOWED_CLIENT_IDS")
    if set(policy) != {"name", "value"} or not isinstance(policy["value"], str):
        fail("unexpected_policy")
    try:
        observed_clients = policy["value"].split(",")
        clients = [str(uuid.UUID(item)) for item in observed_clients]
    except (ValueError, AttributeError):
        fail("unexpected_policy")
    # Runtime client membership is case-sensitive. Do not silently repair
    # uppercase, braces, compact UUIDs or whitespace in the observed policy.
    if observed_clients != clients or not clients or len(clients) != len(set(clients)):
        fail("unexpected_policy")
    audience = next(row for row in environment if row["name"] == "ENTRA_CLIENT_ID")
    if set(audience) != {"name", "value"} or audience["value"] != expected_audience:
        fail("unexpected_runtime_binding")
    # Mask exactly the chosen boundary. Audience mode keeps even the original
    # allowed-client serialization in the full cross-phase configuration hash.
    if boundary == "client":
        policy["value"] = "<client-policy-compared-separately>"
    elif boundary == "audience":
        audience["value"] = "<audience-policy-compared-separately>"
    else:
        fail("invalid_target")
    containers[0]["env"] = sorted(environment, key=lambda row: row["name"])
    image = containers[0].get("image")
    if not isinstance(image, str) or not re.fullmatch(r"[a-z0-9.-]+\.azurecr\.io/[a-z0-9/_.-]+@sha256:[a-f0-9]{64}", image):
        fail("unexpected_image")
    return value, frozenset(clients)


def revision_template_matches(application, revision):
    """Compare reliable revision fields, accounting for observed API omissions.

    Revision readback projects scale cooldown/polling as null and omits
    several exact empty/default fields. Only the observed projection shapes
    are tolerated; omissions do not establish effective scaler timing. The
    full application template remains in the cross-phase fingerprint. Any
    explicit revision difference or missing non-default value still fails.
    """
    observed = copy.deepcopy(revision)

    def omitted_default(expected, actual, key, default):
        if key in expected and expected[key] == default and key not in actual:
            actual[key] = copy.deepcopy(default)

    omitted_default(application, observed, "customMetricsSettings", None)
    for expected_container, observed_container in zip(application["containers"], observed["containers"]):
        omitted_default(expected_container, observed_container, "imageType", "ContainerImage")
        expected_resources, observed_resources = expected_container.get("resources"), observed_container.get("resources")
        if isinstance(expected_resources, dict) and isinstance(observed_resources, dict):
            omitted_default(expected_resources, observed_resources, "ephemeralStorage", "2Gi")
        expected_probes, observed_probes = expected_container.get("probes", []), observed_container.get("probes", [])
        if isinstance(expected_probes, list) and isinstance(observed_probes, list) and len(expected_probes) == len(observed_probes):
            for expected_probe, observed_probe in zip(expected_probes, observed_probes):
                if not isinstance(expected_probe, dict) or not isinstance(observed_probe, dict):
                    return False
                omitted_default(expected_probe, observed_probe, "initialDelaySeconds", 0)
                expected_http, observed_http = expected_probe.get("httpGet"), observed_probe.get("httpGet")
                if isinstance(expected_http, dict) and isinstance(observed_http, dict):
                    omitted_default(expected_http, observed_http, "host", "")
                    omitted_default(expected_http, observed_http, "httpHeaders", [])
    expected_scale, observed_scale = application.get("scale"), observed.get("scale")
    if isinstance(expected_scale, dict) and isinstance(observed_scale, dict):
        for key, expected_value in (("cooldownPeriod", 600), ("pollingInterval", 30)):
            if observed_scale.get(key) is None and expected_scale.get(key) == expected_value:
                observed_scale[key] = expected_value
        expected_rules = expected_scale.get("rules", [])
        observed_rules = observed_scale.get("rules", [])
        if isinstance(expected_rules, list) and isinstance(observed_rules, list) and len(expected_rules) == len(observed_rules):
            for expected_rule, observed_rule in zip(expected_rules, observed_rules):
                if not isinstance(expected_rule, dict) or not isinstance(observed_rule, dict):
                    return False
                expected_http, observed_http = expected_rule.get("http"), observed_rule.get("http")
                if (expected_rule.get("name") == observed_rule.get("name")
                        and isinstance(expected_http, dict) and isinstance(observed_http, dict)
                        and expected_http.get("auth") == [] and "auth" not in observed_http):
                    observed_http["auth"] = []
    return observed == application


def inspect_state(state, config, target, expected_revision, original=None, phase="baseline", *, boundary="client"):
    """Fail closed before probing a revision or policy that was not intended."""
    validate_boundary(config, target, boundary)
    try:
        app, revisions = state["app"], state["revisions"]
        properties = app["properties"]
        expected_id = f'/subscriptions/{target["subscription"]}/resourceGroups/{target["group"]}/providers/Microsoft.App/containerApps/{target["app"]}'
        if app["id"].lower() != expected_id.lower() or properties["provisioningState"] != "Succeeded":
            fail("unexpected_application")
        if properties["latestRevisionName"] != expected_revision or properties["latestReadyRevisionName"] != expected_revision:
            fail("revision_not_ready")
        configuration = copy.deepcopy(properties["configuration"])
        ingress = configuration["ingress"]
        if configuration["activeRevisionsMode"] != "Single" or ingress["fqdn"] != urlsplit(config["public_url"]).hostname:
            fail("unexpected_routing")
        traffic = ingress["traffic"]
        if (not isinstance(traffic, list) or len(traffic) != 1 or traffic[0].get("latestRevision") is not True
                or type(traffic[0].get("weight")) is not int or traffic[0]["weight"] != 100
                or traffic[0].get("revisionName", expected_revision) not in (None, "", expected_revision)):
            fail("unexpected_routing")
        traffic[0].pop("revisionName", None)
        if any(secret.get("value") is not None for secret in configuration.get("secrets", [])):
            fail("unexpected_secret_value")
        expected_audience = (config["validation_client_id"] if boundary == "audience" and phase == "deny"
                             else config["backend_client_id"])
        normalized, clients = normalized_template(properties["template"], boundary=boundary, expected_audience=expected_audience)
        environment = {row["name"]: row.get("value") for row in properties["template"]["containers"][0]["env"]}
        for key, expected in {"MCP_PUBLIC_URL": config["public_url"], "ENTRA_CLIENT_ID": expected_audience,
                              "FABRIC_TENANT_ID": config["tenant_id"], "MCP_REQUIRED_SCOPE": "tool.execute"}.items():
            if environment.get(key) != expected:
                fail("unexpected_runtime_binding")
        if not isinstance(revisions, list) or not revisions:
            fail("unexpected_revision_inventory")
        current = []
        for revision in revisions:
            data = revision["properties"]
            if revision["name"] == expected_revision:
                current.append(revision)
                if (data["active"] is not True or type(data["trafficWeight"]) is not int or data["trafficWeight"] != 100
                        or type(data["replicas"]) is not int or data["replicas"] < 1
                        or data["healthState"] != "Healthy" or data["provisioningState"] != "Provisioned"
                        or data["runningState"] != "Running"):
                    fail("revision_not_serving")
                revision_template, revision_clients = normalized_template(data["template"], boundary=boundary,
                                                                          expected_audience=expected_audience)
                if not revision_template_matches(normalized, revision_template) or revision_clients != clients:
                    fail("revision_template_mismatch")
            elif (data["active"] is not False or type(data["trafficWeight"]) is not int or data["trafficWeight"] != 0
                  or type(data["replicas"]) is not int or data["replicas"] != 0):
                fail("old_revision_still_serving")
        if len(current) != 1:
            fail("unexpected_revision_inventory")
        native = config["validation_client_id"].lower()
        if native == target["claude"] or target["claude"] not in clients:
            fail("claude_client_not_preserved")
        fingerprint = digest({"template": normalized, "configuration": configuration,
                              "identity": app.get("identity"), "location": app.get("location"),
                              "environment": properties.get("managedEnvironmentId"),
                              "workload_profile": properties.get("workloadProfileName")})
        if original is None:
            if phase != "baseline" or native not in clients:
                fail("unexpected_baseline_policy")
        else:
            expected_clients = original["clients"] - {native} if boundary == "client" and phase == "deny" else original["clients"]
            if phase not in {"deny", "restore"} or clients != expected_clients or original["boundary"] != boundary:
                fail("unexpected_policy_change")
            if fingerprint != original["normalized_sha256"]:
                fail("unexpected_configuration_drift")
        return {"clients": clients, "normalized_sha256": fingerprint, "boundary": boundary}
    except (KeyError, TypeError, ValueError, AttributeError):
        fail("invalid_cloud_readback")


def token_validity(token, config, clock=time.time, minimum_lifetime=120):
    try:
        segment = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
        expires = claims["exp"]
        if type(expires) not in (int, float) or not math.isfinite(expires):
            fail("invalid_token_lifetime")
        if expires - clock() < minimum_lifetime:
            fail("token_lifetime_insufficient")
        common.token_preflight(token, config)
        return expires - clock()
    except (ValueError, TypeError, KeyError, IndexError):
        fail("invalid_token_preconditions")


def private_path(path):
    path = Path(path).expanduser()
    # Resolve the parent only: never dereference an existing final symlink.
    path = path.parent.resolve() / path.name
    if path.is_relative_to(common.ROOT) and not path.is_relative_to(common.ROOT / ".local"):
        fail("unsafe_evidence_path")
    if os.path.lexists(path):
        fail("evidence_already_exists")
    return path


def create_phase_directory(path):
    path = private_path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.mkdir(mode=0o700)
    return path


def signal_revision(directory, phase, target):
    folder = directory.lstat()
    if (not stat.S_ISDIR(folder.st_mode) or stat.S_IMODE(folder.st_mode) != 0o700
            or folder.st_uid != os.getuid()):
        fail("unsafe_phase_directory")
    path = directory / (phase + "-ready.json")
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError:
        fail("unsafe_phase_signal")
    try:
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_uid != os.getuid() or info.st_size > 1024):
            fail("unsafe_phase_signal")
        with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
            descriptor = None
            value = json.loads(stream.read(1025))
        if not isinstance(value, dict) or set(value) != {"phase", "expected_revision"} or value["phase"] != phase:
            fail("invalid_revision_signal")
        return revision_name(value["expected_revision"], target)
    except (ValueError, UnicodeError):
        fail("invalid_revision_signal")
    finally:
        if descriptor is not None:
            os.close(descriptor)


async def await_signal(directory, phase, target, timeout, *, clock=time.monotonic, sleep=asyncio.sleep):
    start = clock()
    while clock() - start < timeout:
        value = signal_revision(directory, phase, target)
        if value is not None:
            return value
        await sleep(min(2, max(0, timeout - (clock() - start))))
    fail("phase_signal_timeout")


async def positive_probe(config, token):
    # Each invocation constructs a new HTTP client and MCP session; no cookies
    # or MCP session IDs survive between policy phases.
    async with asyncio.timeout(60):
        async with access.authenticated_session(config, token) as session:
            await access.discover(session)


SAFE_CODES = frozenset({
    "invalid_target", "invalid_revision_signal", "cloud_read_failed", "cloud_state_changed_during_read",
    "unexpected_template", "unexpected_policy", "unexpected_image", "unexpected_application", "revision_not_ready",
    "unexpected_routing", "unexpected_secret_value", "unexpected_runtime_binding", "unexpected_revision_inventory",
    "revision_not_serving", "revision_template_mismatch", "old_revision_still_serving", "claude_client_not_preserved",
    "unexpected_baseline_policy", "unexpected_policy_change", "unexpected_configuration_drift", "invalid_cloud_readback",
    "invalid_token_lifetime", "token_lifetime_insufficient", "invalid_token_preconditions", "unsafe_evidence_path",
    "evidence_already_exists", "unsafe_phase_directory", "unsafe_phase_signal", "phase_signal_timeout",
})


def error_code(error):
    if (isinstance(error, PolicyFailure) and error.args and isinstance(error.args[0], str)
            and error.args[0] in SAFE_CODES):
        return error.args[0]
    summary = common.failure_evidence(error)
    if summary.get("error_code") in common.SAFE_VALIDATION_CODES:
        return summary["error_code"]
    return "validation_operation_failed"


SAFE_STAGES = frozenset({
    "configuration_preflight", "native_login", "initial_token_preflight",
    "baseline_cloud_read", "baseline_policy_preflight", "baseline_token_preflight",
    "baseline_discovery", "baseline_post_probe_token_preflight", "baseline_signal_write",
    "deny_signal_wait", "deny_cloud_read", "deny_policy_preflight", "deny_token_preflight",
    "deny_probe", "deny_post_probe_token_preflight", "restore_signal_wait", "restore_cloud_read",
    "restore_policy_preflight", "restore_token_preflight", "restore_discovery",
    "restore_post_probe_token_preflight", "runner_setup",
})
SAFE_EXCEPTION_TYPES = (PolicyFailure, common.ValidationFailure, ValueError, TypeError,
    KeyError, RuntimeError, OSError, FileNotFoundError, PermissionError, TimeoutError,
    common.httpx.ConnectError, common.httpx.ConnectTimeout, common.httpx.ReadError,
    common.httpx.ReadTimeout, common.httpx.WriteError, common.httpx.WriteTimeout,
    common.httpx.PoolTimeout, common.httpx.RemoteProtocolError, common.httpx.HTTPStatusError)


def failure_diagnostics(error, stage):
    """Only fixed stages/types and the shared allowlisted failure codes escape."""
    details = {"failed_stage": stage if stage in SAFE_STAGES else "unknown",
               "error_code": error_code(error),
               "error_type": type(error).__name__ if type(error) in SAFE_EXCEPTION_TYPES else "OtherException"}
    if isinstance(error, BaseExceptionGroup):
        summary = common.failure_evidence(error)
        details["error_type"] = "ExceptionGroup"
        codes = summary.get("controlled_error_codes", [summary["error_code"]])
        details["controlled_error_codes"] = sorted({code for code in codes
            if isinstance(code, str) and code in common.SAFE_VALIDATION_CODES})
        count = summary.get("unclassified_error_count", 0)
        details["unclassified_error_count"] = count if type(count) is int and 0 <= count <= 100 else 100
    return details


def notify_progress(progress, message):
    # Closing a terminal must not turn a progress write into a skipped restore
    # wait. The private phase markers remain the coordination mechanism.
    try:
        progress(message)
    except Exception:
        pass


async def run_validation(config, target, directory, *, boundary="client", phase_wait=900, login=common.interactive_token,
                         state_reader=read_cloud_state, wait_signal=await_signal,
                         positive=positive_probe, negative=access.expired_status,
                         clock=time.time, monotonic=time.monotonic, progress=lambda _: None):
    receipt = {"test": "genuine_disallowed_native_client" if boundary == "client" else "genuine_wrong_audience_policy",
               "boundary": boundary if boundary in {"client", "audience"} else "invalid", "status": "incomplete",
               "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
               "runner_cloud_mutations": False, "raw_data_in_receipt": False,
               "restoration_cleanup_guaranteed": False, "phases": {}}
    token = original = None
    baseline_ready = False
    stage, start = "configuration_preflight", monotonic()
    try:
        validate_boundary(config, target, boundary)
        if not 1 <= phase_wait <= 900:
            fail("invalid_target")
        notify_progress(progress, "Sign in once with the existing native validation client.")
        stage = "native_login"
        token = await asyncio.to_thread(login, config)
        stage = "initial_token_preflight"
        token_validity(token, config, clock, max(2700, 2 * phase_wait + 600))
        stage = "baseline_cloud_read"
        cloud_state = await asyncio.to_thread(state_reader, target)
        stage = "baseline_policy_preflight"
        original = inspect_state(cloud_state, config, target, target["baseline_revision"], boundary=boundary)
        cloud_state = None
        stage = "baseline_token_preflight"
        token_validity(token, config, clock)
        stage = "baseline_discovery"
        await positive(config, token)
        stage = "baseline_post_probe_token_preflight"
        token_validity(token, config, clock)
        receipt["normalized_configuration_sha256"] = original["normalized_sha256"]
        receipt["phases"]["baseline"] = {"passed": True, "token_preconditions_valid": True,
            "sole_ready_revision": True, "read_only_discovery": True}
        stage = "baseline_signal_write"
        private_create(directory / "baseline-ready.json", {"ready": True, "normalized_configuration_sha256": original["normalized_sha256"]})
        baseline_ready = True
        notify_progress(progress, "Baseline ready; operator may apply the reviewed " +
                        ("native-client removal." if boundary == "client" else "audience change; all clients will be unavailable."))
    except Exception as error:
        receipt["phases"]["baseline"] = {"passed": False, **failure_diagnostics(error, stage)}
        receipt["status"] = "inconclusive"
    receipt["phases"]["baseline"]["elapsed_seconds"] = round(monotonic() - start, 3)
    if baseline_ready:
        start = monotonic()
        try:
            stage = "deny_signal_wait"
            revision = await wait_signal(directory, "deny", target, phase_wait)
            stage = "deny_cloud_read"
            cloud_state = await asyncio.to_thread(state_reader, target)
            stage = "deny_policy_preflight"
            inspect_state(cloud_state, config, target, revision, original, "deny", boundary=boundary)
            cloud_state = None
            stage = "deny_token_preflight"
            token_validity(token, config, clock)
            stage = "deny_probe"
            async with asyncio.timeout(60):
                status = await negative(config, token)
            stage = "deny_post_probe_token_preflight"
            token_validity(token, config, clock)
            receipt["phases"]["deny"] = {"passed": status == 401, "token_preconditions_valid": True,
                ("policy_removal_exact" if boundary == "client" else "audience_change_exact"): True,
                "configuration_unchanged": True, "http_401": status == 401,
                "assertion_failed": status != 401}
            if boundary == "audience":
                receipt["phases"]["deny"]["allowed_clients_unchanged"] = True
        except Exception as error:
            receipt["phases"]["deny"] = {"passed": False, "inconclusive": True, **failure_diagnostics(error, stage)}
        receipt["phases"]["deny"]["elapsed_seconds"] = round(monotonic() - start, 3)
        try:
            private_create(directory / "deny-checked.json", {"restore_required": True, "denial_passed": receipt["phases"]["deny"]["passed"]})
        except Exception:
            receipt["deny_completion_signal_written"] = False
        notify_progress(progress, "Denied phase finished; restore original policy now.")
        # Never skip this wait after a failed denial, expiry or readback error.
        start = monotonic()
        try:
            stage = "restore_signal_wait"
            revision = await wait_signal(directory, "restore", target, phase_wait)
            stage = "restore_cloud_read"
            cloud_state = await asyncio.to_thread(state_reader, target)
            stage = "restore_policy_preflight"
            inspect_state(cloud_state, config, target, revision, original, "restore", boundary=boundary)
            cloud_state = None
            receipt["phases"]["restore"] = {"policy_and_configuration_restored": True, "passed": False}
            stage = "restore_token_preflight"
            token_validity(token, config, clock)
            stage = "restore_discovery"
            await positive(config, token)
            stage = "restore_post_probe_token_preflight"
            token_validity(token, config, clock)
            receipt["phases"]["restore"].update(passed=True, same_token_discovery=True, token_preconditions_valid=True)
        except Exception as error:
            receipt["phases"].setdefault("restore", {"passed": False, "policy_and_configuration_restored": False})
            receipt["phases"]["restore"].update(failure_diagnostics(error, stage))
        receipt["phases"]["restore"]["elapsed_seconds"] = round(monotonic() - start, 3)
        denied, restored = receipt["phases"]["deny"], receipt["phases"]["restore"]
        if not restored["policy_and_configuration_restored"]:
            receipt["status"] = "incomplete"
        elif denied.get("assertion_failed"):
            receipt["status"] = "failed"
        elif not denied["passed"] or not restored["passed"]:
            receipt["status"] = "inconclusive"
        else:
            receipt["status"] = "passed"
    token = original = None
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("public-url", "tenant-id", "backend-client-id", "validation-client-id", "claude-client-id",
                 "subscription-id", "resource-group", "container-app-name", "baseline-revision"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--phase-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--phase-wait-seconds", type=int, default=900)
    parser.add_argument("--boundary", choices=("client", "audience"), default="client")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)
    try:
        if not 1 <= args.phase_wait_seconds <= 900:
            fail("invalid_target")
        config = common.configuration(args.public_url, args.tenant_id, args.backend_client_id, args.validation_client_id)
        target = target_config(args.subscription_id, args.resource_group, args.container_app_name,
                               args.claude_client_id, args.baseline_revision)
        validate_boundary(config, target, args.boundary)
        evidence = private_path(args.evidence)
        phase_directory = private_path(args.phase_dir)
        if evidence == phase_directory or (evidence.parent == phase_directory and evidence.name in {
                "baseline-ready.json", "deny-ready.json", "deny-checked.json", "restore-ready.json"}):
            fail("unsafe_evidence_path")
        if not args.execute:
            receipt = {"mode": "offline-plan", "network_calls": 0, "login_started": False,
                "boundary": args.boundary, "all_client_outage_required": args.boundary == "audience",
                "business_tools_or_obo_permitted": False,
                "runner_cloud_mutations": False, "phase_wait_seconds": args.phase_wait_seconds,
                "minimum_initial_token_lifetime_seconds": max(2700, 2 * args.phase_wait_seconds + 600),
                "operations": ["One existing native sign-in for the original backend audience and positive discovery",
                               ("Wait for operator native-client removal; verify exact Azure state and HTTP 401" if args.boundary == "client"
                                else "Wait for operator ENTRA_CLIENT_ID change to the existing validation client; keep all allowed clients, verify exact Azure state and HTTP 401"),
                               "Always wait for operator restoration; verify original Azure state and same-token discovery"],
                "cleanup_guaranteed": False, "independent_restore_inputs_required": True}
        else:
            if os.name != "posix":
                fail("unsafe_phase_directory")
            directory = create_phase_directory(args.phase_dir)
            with common.quiet_libraries():
                receipt = asyncio.run(run_validation(config, target, directory, boundary=args.boundary, phase_wait=args.phase_wait_seconds,
                    progress=lambda message: print(message, file=sys.stderr, flush=True)))
            try:
                private_create(evidence, receipt)
            except Exception:
                receipt["receipt_saved"] = False
                print(json.dumps(receipt, indent=2))
                return 2
        print(json.dumps(receipt, indent=2))
        return 0 if receipt.get("status") in (None, "passed") else 1 if receipt["status"] == "failed" else 2
    except Exception as error:
        print(json.dumps({"status": "incomplete", **failure_diagnostics(error, "runner_setup")}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
