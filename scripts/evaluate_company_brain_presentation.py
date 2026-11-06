"""Independent checks for Company Brain attachment references and provenance.

These checks do not repair an answer or prove its business facts. A separate
comparison/review must still verify the combined answer against live source rows.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import PurePosixPath
import re
from urllib.parse import unquote, urlsplit

from evaluate_company_brain_e2e import narrative_text


DOMAIN_PATTERNS = {
    "contracts_arr_renewal": (r"\bcontracts?\b", r"\bARR\b|\bannual recurring revenue\b", r"\brenewal\b"),
    "customer_health": (r"\bhealth\b",),
    "retention_signals": (r"\bretention signals?\b",),
    "product_feature_catalog": (r"\b(?:product )?feature catalog\b|\bproduct features?\b",),
    "issue_feature_links": (r"\bissue(?:-to-|[- ])feature links?\b",),
    "feature_demand": (r"\bfeature[- ]demand(?: records?)?\b",),
}
FILE_PATTERN = re.compile(
    r"(?<![\w.-])(?:[A-Za-z0-9_][A-Za-z0-9_.-]*\.)"
    r"(?:csv|json|tsv|xlsx?|parquet|txt|md|pdf|png|jpe?g|svg)(?![\w.-])", re.I,
)
EXTENSION_PATTERN = re.compile(r"\.(?:csv|json|tsv|xlsx?|parquet|txt|md|pdf|png|jpe?g|svg)$", re.I)


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def basename(value):
    return PurePosixPath(unquote(urlsplit(value).path)).name


def resources(response):
    result = []
    for item in response.get("content", []):
        if item.get("type") == "resource":
            value = item.get("resource", {})
        elif item.get("type") == "resource_link":
            value = item
        else:
            continue
        uri = value.get("uri", "")
        result.append({"uri": uri, "name": basename(uri), "mimeType": value.get("mimeType", "")})
    return result


def attachment_references(text):
    """Find filename mentions, including code spans and Markdown URL targets.

    Full URI/path targets are kept so equal basenames in separate locations do
    not become a false pass. No URL is fetched and no filename is synthesized.
    """
    found, covered = [], []
    for pattern in (r"\[[^\]\n]*\]\(([^)\n]+)\)", r"`([^`\n]+)`"):
        for match in re.finditer(pattern, text):
            value = match.group(1).strip().strip("<>")
            if EXTENSION_PATTERN.search(basename(value)):
                found.append({"reference": value, "name": basename(value)})
                covered.append(match.span(1))
    for match in FILE_PATTERN.finditer(text):
        if not any(start <= match.start() < end for start, end in covered):
            found.append({"reference": match.group(0), "name": match.group(0)})
    # Duplicate mentions do not change validity; retain their spelling once.
    return list({(value["reference"], value["name"]): value for value in found}.values())


def filename_check(response):
    inventory = resources(response)
    references = attachment_references(narrative_text(response))
    unknown, ambiguous, malformed = [], [], []
    for resource in inventory:
        if not resource["uri"] or not resource["name"]:
            malformed.append(resource)
    for reference in references:
        raw, name = reference["reference"], reference["name"]
        if "://" in raw:
            matches = [r for r in inventory if unquote(r["uri"]) == unquote(raw)]
        elif "/" in raw:
            matches = [r for r in inventory if unquote(urlsplit(r["uri"]).path).lstrip("/") == unquote(raw).lstrip("/")]
        else:
            matches = [r for r in inventory if r["name"] == name]
        if not matches:
            unknown.append(reference)
        elif len({r["uri"] for r in matches}) != 1:
            ambiguous.append(reference)
    return {
        "status": "passed" if not (unknown or ambiguous or malformed) else "failed",
        "returnedResources": inventory, "references": references,
        "unknownReferences": unknown, "ambiguousReferences": ambiguous,
        "malformedResources": malformed,
    }


def disclosure_check(response):
    text = narrative_text(response)
    # Domains must appear together in an affirmative Snowflake disclosure, not
    # merely somewhere in an answer that happens to contain the word synthetic.
    paragraphs = re.split(r"\n\s*\n", text)
    scopes = []
    negation = re.compile(r"\b(?:not|never|isn't|aren't|non[- ])\s*(?:all\s+|actually\s+|necessarily\s+)?synthetic\b", re.I)
    for paragraph in paragraphs:
        # Require a universal assertion explicitly scoped to Snowflake. Merely
        # listing domains near "health is synthetic" does not label the list.
        universal = re.search(r"\ball\s+Snowflake\s+(?:data|records|facts)\b[^.!?\n]{0,180}\b(?:is|are)\s+synthetic\b", paragraph, re.I)
        if universal and not negation.search(paragraph):
            assertion = re.split(r"[.!?](?:\s|$)", paragraph[universal.start():], maxsplit=1)[0]
            if re.search(r"\b(?:except|excluding|unless)\b", assertion, re.I):
                continue
            covered = [name for name, patterns in DOMAIN_PATTERNS.items()
                       if all(re.search(pattern, assertion, re.I) for pattern in patterns)]
            scopes.append({"text": assertion, "coveredDomains": covered})
    complete = [scope for scope in scopes if set(scope["coveredDomains"]) == set(DOMAIN_PATTERNS)]
    # The snapshot qualification must explicitly cover both engineering sources.
    snapshot = bool(re.search(r"\bJira\b[^.\n]{0,160}\bsupport[- ]cases?\b[^.\n]{0,120}\bsnapshots?\b", text, re.I))
    engineering_subject = r"(?:Jira(?:\s+(?:issues?|records?|data|facts?))?|support[- ]cases?(?:\s+records?)?)"
    false_engineering_label = bool(re.search(
        r"\b" + engineering_subject + r"(?:\s+(?:and|&)\s+" + engineering_subject + r")?\s+(?:are|is)\s+(?:also\s+|all\s+)?synthetic\b"
        r"|\ball\s+(?:source\s+)?(?:data|records|facts|tables)\s+(?:in this (?:answer|brain)\s+)?(?:are|is)\s+synthetic\b",
        text, re.I,
    ))
    contradictory = bool(negation.search(text) or re.search(r"\b(?:IS_SYNTHETIC|synthetic)\s*[:=]\s*false\b", text, re.I))
    return {
        "status": "passed" if complete and snapshot and not false_engineering_label and not contradictory else "failed",
        "requiredDomains": list(DOMAIN_PATTERNS), "completeSnowflakeDisclosure": bool(complete),
        "disclosureEvidence": complete, "engineeringSnapshotDistinction": snapshot,
        "falseEngineeringSyntheticLabel": false_engineering_label,
        "contradictorySyntheticClaim": contradictory,
    }


def evaluate_presentation(response):
    filenames, disclosure = filename_check(response), disclosure_check(response)
    passed = not response.get("isError") and filenames["status"] == "passed" and disclosure["status"] == "passed"
    return {"status": "passed" if passed else "failed", "scope": "attachment references and source-specific synthetic disclosure only",
            "filenames": filenames, "disclosure": disclosure, "isToolError": bool(response.get("isError"))}


def evaluate_delivery(upstream, delivered):
    """Check presentation separately from source preservation and business facts."""
    non_text = lambda value: [item for item in value.get("content", []) if item.get("type") != "text"]
    payload = lambda value: {key: child for key, child in value.items() if key != "content"}
    resources_preserved = non_text(upstream) == non_text(delivered)
    payload_preserved = payload(upstream) == payload(delivered)
    presented = evaluate_presentation(delivered)
    return {
        "status": "passed" if resources_preserved and payload_preserved and presented["status"] == "passed" else "failed",
        "upstreamSha256": canonical_hash(upstream), "deliveredSha256": canonical_hash(delivered),
        "hashEncoding": "UTF-8 JSON, sorted keys, compact separators, ensure_ascii=False",
        "resourcePayloadsPreserved": resources_preserved,
        "payloadOutsideNarrativePreserved": payload_preserved,
        "upstreamPresentation": evaluate_presentation(upstream), "deliveredPresentation": presented,
        "businessFactsVerified": False,
    }
