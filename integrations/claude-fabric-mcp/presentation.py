"""Present resource-backed filenames and explicit provenance without changing facts.

This is the local Company Brain presentation boundary, not a modification of
Microsoft's raw response. Callers must enable the notice only for the verified
demo profile. The filename repair is independently justified by returned files.
"""
from __future__ import annotations

import json
import csv
import io
import re
from urllib.parse import unquote, urlsplit

from mcp import types

SYNTHETIC_DATA_NOTICE = (
    "Demo-data notice: All Snowflake data in this Company Brain is synthetic: "
    "contract values (including ARR and renewal dates), customer health observations, "
    "retention signals, the product feature catalog, issue-to-feature links, and "
    "customer feature-demand records. Jira issues and support cases are dated "
    "ingested snapshots, not a live status feed. Synthetic records do not establish "
    "actual customer requests, churn predictions, roadmap commitments, production "
    "fixes, or deployments."
)

_GENERATED_NAME = re.compile(r"(result_[0-9]+)\.([A-Za-z0-9]+)\Z")
_BARE_ALIAS = re.compile(
    r"(?<![A-Za-z0-9_./\\%:+-])(?:\./)?result_[0-9]+\.json"
    r"(?=$|[\s,;:!)\]}>\"']|[.?](?=$|\s))"
)
_URI = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s<>\[\]()`\"']+")
_FENCE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")


def _aliases(result):
    """Require an unambiguous, canonical CSV resource; never guess an artifact."""
    groups = {}
    for item in result.content:
        resource = item.resource if item.type == "resource" else item if item.type == "resource_link" else None
        if resource is None:
            continue
        uri = str(resource.uri)
        try:
            path = urlsplit(uri).path
        except ValueError:
            continue
        # Decoding is only for detecting collisions; eligible URIs remain exact.
        name = unquote(path).rsplit("/", 1)[-1]
        match = _GENERATED_NAME.fullmatch(name)
        if not match:
            continue
        mime = (resource.mimeType or "").split(";", 1)[0].strip().lower()
        payload = (getattr(resource, "text", None), getattr(resource, "blob", None))
        groups.setdefault(match[1], []).append((uri, name, mime, payload))
    aliases = {}
    for stem, entries in groups.items():
        expected_name = stem + ".csv"
        expected_uri = "file:///" + expected_name
        if any(uri != expected_uri or name != expected_name or mime != "text/csv"
               for uri, name, mime, _ in entries):
            continue
        # Duplicate declarations of one file are fine only if payloads agree.
        payloads = {payload for _, _, _, payload in entries if payload != (None, None)}
        if len(payloads) > 1:
            continue
        aliases[stem + ".json"] = expected_name
        aliases["./" + stem + ".json"] = "./" + expected_name
        aliases["file:///" + stem + ".json"] = expected_uri
    return aliases


def _plain(text, aliases):
    """Protect whole URLs, correcting only an exact eligible file URI."""
    output, cursor = [], 0
    for match in _URI.finditer(text):
        output.append(_BARE_ALIAS.sub(lambda m: aliases.get(m[0], m[0]), text[cursor:match.start()]))
        uri = match[0]
        trimmed = uri.rstrip(",;.!?")
        output.append(aliases.get(trimmed, trimmed) + uri[len(trimmed):])
        cursor = match.end()
    output.append(_BARE_ALIAS.sub(lambda m: aliases.get(m[0], m[0]), text[cursor:]))
    return "".join(output)


def _inline(text, aliases):
    """Only filename-only inline code is a reference; executable code is opaque."""
    output, cursor = [], 0
    while opening := re.search(r"`+", text[cursor:]):
        start = cursor + opening.start()
        end = cursor + opening.end()
        ticks = opening[0]
        output.append(_plain(text[cursor:start], aliases))
        closing = next((m for m in re.finditer(r"`+", text[end:]) if m[0] == ticks), None)
        if closing is None:
            output.append(text[start:])
            return "".join(output)
        close_start, close_end = end + closing.start(), end + closing.end()
        body = text[end:close_start]
        stripped = body.strip(" ")
        if stripped in aliases:
            leading = body[:len(body) - len(body.lstrip(" "))]
            trailing = body[len(body.rstrip(" ")):]
            body = leading + aliases[stripped] + trailing
        output.append(ticks + body + ticks)
        cursor = close_end
    output.append(_plain(text[cursor:], aliases))
    return "".join(output)


def _links(text, aliases):
    """Respect Markdown link destinations; external/path links stay wholly intact."""
    output, cursor, search = [], 0, 0
    while True:
        opening = text.find("[", search)
        if opening < 0:
            break
        close_label = text.find("](", opening + 1)
        if close_label < 0:
            break
        position, depth = close_label + 2, 1
        while position < len(text) and depth:
            if text[position] == "\\":
                position += 2
                continue
            depth += (text[position] == "(") - (text[position] == ")")
            position += 1
        if depth:
            break
        output.append(_inline(text[cursor:opening], aliases))
        target = text[close_label + 2:position - 1]
        match = re.fullmatch(r'(\s*)(?:<([^<>]+)>|([^\s]+))(\s+(?:"[^"\r\n]*"|\x27[^\x27\r\n]*\x27))?\s*', target)
        destination = (match[2] or match[3]) if match else None
        if destination in aliases:
            label = _inline(text[opening + 1:close_label], aliases)
            start, end = match.span(2 if match[2] else 3)
            target = target[:start] + aliases[destination] + target[end:]
            output.append("[" + label + "](" + target + ")")
        else:
            output.append(text[opening:position])
        cursor = search = position
    output.append(_inline(text[cursor:], aliases))
    return "".join(output)


def _narrative(text, aliases):
    # A serialized data object is not narrative; do not alter its fields.
    try:
        json.loads(text)
        return text
    except (ValueError, TypeError):
        pass
    if _delimited_data(text):
        return text
    output, fence = [], None
    for line in text.splitlines(keepends=True):
        match = _FENCE.match(line)
        if fence:
            output.append(line)
            if re.fullmatch(r"[ \t]{0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*(?:\r?\n)?", line):
                fence = None
        elif match:
            fence = match[1]
            output.append(line)
        elif line.startswith(("    ", "\t")):
            output.append(line)
        else:
            output.append(_links(line, aliases))
    return "".join(output)


def _delimited_data(text):
    """Recognize a whole CSV/TSV table, not prose containing a comma.

    Require a header of simple field identifiers and at least one data row,
    with two or more consistently sized columns. The source schemas use these
    identifier headers. A narrative preface, uneven rows or prose header is not
    treated as a table merely because it contains delimiters.
    """
    for delimiter in (",", "\t"):
        try:
            rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"), newline=""), delimiter=delimiter, strict=True))
        except csv.Error:
            continue
        rows = [row for row in rows if row]
        if len(rows) < 2 or len(rows[0]) < 2:
            continue
        if not all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", field) for field in rows[0]):
            continue
        if all(len(row) == len(rows[0]) for row in rows[1:]):
            return True
    return False


def present_agent_result(raw: types.CallToolResult, *, policy_enabled: bool) -> types.CallToolResult:
    """Deep-copy a successful answer; repair proven filenames and add provenance.

    ``policy_enabled`` gates the demo notice, not resource-backed filename repair.
    Resource payloads, URIs, metadata, structured output and error results are
    never rewritten. The caller retains the raw result for independent evidence.
    """
    presented = raw.model_copy(deep=True)
    if presented.isError:
        return presented
    aliases = _aliases(presented)
    for item in presented.content:
        if item.type == "text":
            item.text = _narrative(item.text, aliases)
    nonempty = bool(presented.structuredContent) or any(
        item.type != "text" or bool(item.text.strip()) for item in presented.content
    )
    already_present = any(item.type == "text" and item.text == SYNTHETIC_DATA_NOTICE for item in presented.content)
    if policy_enabled and nonempty and not already_present:
        presented.content.insert(0, types.TextContent(type="text", text=SYNTHETIC_DATA_NOTICE))
    return presented
