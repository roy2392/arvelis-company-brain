"""Shared Fabric authentication and non-secret deployment configuration.

Azure CLI owns the login cache. Tokens are acquired in memory and never logged.
Run scripts from any directory; generated files are kept in ignored work/outputs.
"""

import json
import os
import re
from pathlib import Path
import subprocess
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = Path(os.environ.get("ARVELIS_CONFIG", ROOT / "config/demo.json"))
CONFIG = json.loads(CONFIG_PATH.read_text())
TENANT = os.environ.get("FABRIC_TENANT_ID", CONFIG["tenant_id"])
WS = os.environ.get("FABRIC_WORKSPACE_ID", CONFIG["workspace_id"])
BASE = "https://api.fabric.microsoft.com/v1"
os.chdir(ROOT)
(ROOT / "work").mkdir(exist_ok=True)
(ROOT / "outputs").mkdir(exist_ok=True)


def token(resource="https://api.fabric.microsoft.com"):
    result = subprocess.run(
        ["az", "account", "get-access-token", "--tenant", TENANT,
         "--resource", resource, "--output", "json", "--only-show-errors"],
        capture_output=True, text=True, timeout=60,
    )
    if result.returncode:
        raise RuntimeError(
            "Azure CLI authentication failed. Renew the authorized tenant sign-in "
            "with az login; no credentials were written by this script."
        )
    return json.loads(result.stdout)["accessToken"]


def _approved_host(url):
    parsed = urllib.parse.urlsplit(url)
    host = parsed.hostname or ""
    configured = urllib.parse.urlsplit(
        CONFIG.get("eventhouse_database", {}).get("properties", {}).get("queryServiceUri", "")
    ).hostname
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("An HTTPS endpoint without embedded credentials is required")
    if host not in {"api.fabric.microsoft.com", configured}:
        raise ValueError("Endpoint is outside the configured Fabric resources")


def request(method, url, body=None, resource="https://api.fabric.microsoft.com", extra_headers=None):
    _approved_host(url)
    headers = {"Authorization": "Bearer " + token(resource),
               "Content-Type": "application/json"}
    if extra_headers:
        if set(extra_headers) - {"x-ms-fabric-skill"}:
            raise ValueError("Only the Fabric skill telemetry header may be added")
        headers.update(extra_headers)
    req = urllib.request.Request(
        url, data=json.dumps(body).encode() if body is not None else None,
        headers=headers, method=method,
    )
    # Reject redirects so a bearer credential cannot leave the approved origin.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=60) as response:
            raw = response.read()
            return response.status, dict(response.headers), json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        # Response bodies can reflect request parameters; never print them here.
        code = None
        try:
            candidate = json.loads(exc.read(1024 * 1024)).get("errorCode")
            if isinstance(candidate, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,79}", candidate):
                code = candidate
        except (ValueError, AttributeError):
            pass
        suffix = f" ({code})" if code else ""
        raise RuntimeError(f"Fabric request failed with HTTP {exc.code}{suffix}") from None
