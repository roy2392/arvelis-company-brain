"""Operator workflow for explicitly authorized, user-specific Azure DevOps MCP clients."""

import re
from datetime import datetime, timezone, timedelta
from caldova.identity import lookup, graph, identities
from caldova.connection import AUTH
from caldova.cloud import ARM, call, check, Failure
from SDLC.live.hosted import MICRO, ALIASES
from .agents import GATEWAY, GATEWAY_CONN, link, VERSION, ready
from .gateway import subjects, deploy, DENY


def scopes(alias):
    check(alias in ALIASES, "Unknown principal")
    return ["wit.read"] + (["repos.read"] if alias == ALIASES[0] else [])


def settings(alias):
    return dict(
        category="RemoteTool",
        target=GATEWAY,
        authType="OAuth2",
        isSharedToAll=False,
        authorizationUrl=AUTH + "authorize",
        tokenUrl=AUTH + "token",
        refreshUrl=AUTH + "token",
        scopes=[MICRO + "/" + s for s in scopes(alias)] + ["offline_access"],
    )


def verify_connection(alias):
    props = call(ARM, link(alias, GATEWAY_CONN) + VERSION)["properties"]
    check(
        not props.get("error")
        and all(props.get(k) == v for k, v in settings(alias).items()),
        "Unexpected connection configuration",
    )
    redirect = props["redirectUrl"]
    check(
        re.fullmatch(
            r"https://global\.consent\.azure-apim\.net/redirect/[a-f0-9]{32}", redirect
        ),
        "Unexpected redirect host",
    )
    return redirect


def prepare(alias, user, resource):
    ready(alias)
    name = "Caldova Checkout MCP - " + alias
    label = "Checkout-Release private MCP"
    wanted = scopes(alias)
    permissions = [
        {"id": s["id"], "type": "Scope"}
        for s in resource["oauth2PermissionScopes"]
        if s["isEnabled"] and s["value"] in wanted
    ]
    check(len(permissions) == len(wanted), "Missing read scopes")
    spec = dict(
        displayName=name,
        signInAudience="AzureADMyOrg",
        notes=label,
        requiredResourceAccess=[
            dict(resourceAppId=resource["appId"], resourceAccess=permissions)
        ],
    )
    app = lookup("applications", "displayName", name)
    if not app:
        app = graph("applications", spec)
    check(
        all(app[k] == v for k, v in spec.items())
        and not app.get("keyCredentials")
        and not app["spa"]["redirectUris"]
        and not app["publicClient"]["redirectUris"],
        "App drift",
    )
    target = "applications/" + app["id"]
    client = lookup("servicePrincipals", "appId", app["appId"])
    if not client:
        client = graph(
            "servicePrincipals",
            dict(appId=app["appId"], appRoleAssignmentRequired=True),
        )
    check(
        client["accountEnabled"] and client["appRoleAssignmentRequired"],
        "Unrestricted client",
    )
    path = "servicePrincipals/" + client["id"]

    def current():
        assignments = graph(path + "/appRoleAssignedTo")
        grants = graph(path + "/oauth2PermissionGrants")
        roles = graph(path + "/appRoleAssignments")
        check(
            all("@odata.nextLink" not in r for r in (assignments, grants, roles))
            and not roles["value"],
            "Unverified app roles",
        )
        check(
            all(
                x["principalId"] == user and x["appRoleId"] == DENY
                for x in assignments["value"]
            ),
            "Assignment drift",
        )
        check(
            all(
                g["consentType"] == "Principal"
                and g["principalId"] == user
                and g["resourceId"] == resource["id"]
                and set(g["scope"].split()) == set(wanted)
                for g in grants["value"]
            ),
            "Unexpected grant",
        )
        return len(assignments["value"]), len(grants["value"])

    uri = link(alias, GATEWAY_CONN) + VERSION
    prior = call(ARM, uri, optional=True)
    if not prior:
        check(
            not app["web"]["redirectUris"]
            and not app["passwordCredentials"]
            and current() == (0, 0),
            "Unexpected credentials or access",
        )
        expiry = min(
            datetime.now(timezone.utc) + timedelta(days=5),
            datetime(2026, 12, 23, 9, 47, tzinfo=timezone.utc),
        )
        check(
            expiry > datetime.now(timezone.utc) + timedelta(minutes=30),
            "Refresh release metadata first",
        )
        secret = graph(
            target + "/addPassword",
            dict(
                passwordCredential=dict(
                    displayName=label, endDateTime=expiry.strftime("%Y-%m-%dT%H:%M:%SZ")
                )
            ),
        )
        try:
            call(
                ARM,
                uri,
                {
                    "properties": dict(
                        settings(alias),
                        credentials={
                            "clientId": app["appId"],
                            "clientSecret": secret["secretText"],
                        },
                    )
                },
                "PUT",
                headers={"If-None-Match": "*"},
            )
        except Failure as e:
            if 400 <= e.status < 500 and e.status not in (408, 409, 429):
                graph(target + "/removePassword", dict(keyId=secret["keyId"]))
            raise
        finally:
            del secret
    redirect = verify_connection(alias)
    before = graph(target + "?$select=web,passwordCredentials")
    check(
        len(before["passwordCredentials"]) == 1
        and before["passwordCredentials"][0]["displayName"] == label,
        "Credential mismatch",
    )
    if not before["web"]["redirectUris"]:
        graph(target, {"web": {"redirectUris": [redirect]}}, "PATCH")
    check(
        graph(target + "?$select=web")["web"]["redirectUris"] == [redirect],
        "Redirect drift",
    )
    count, granted = current()
    if not count:
        graph(
            path + "/appRoleAssignedTo",
            dict(principalId=user, resourceId=client["id"], appRoleId=DENY),
        )
    if not granted:
        graph(
            "oauth2PermissionGrants",
            dict(
                clientId=client["id"],
                consentType="Principal",
                principalId=user,
                resourceId=resource["id"],
                scope=" ".join(wanted),
            ),
        )
    check(current() == (1, 1), "Await grant propagation")
    return app["appId"]


def authorize():
    _, users = identities()
    check(users == subjects(), "Identity drift")
    resource = lookup("servicePrincipals", "appId", MICRO.removeprefix("api://"))
    check(
        resource["appOwnerOrganizationId"] == "f8cdef31-a31e-4b4a-93e4-5f571e91255a"
        and resource["displayName"] == "Azure DevOps MCP",
        "Unexpected resource",
    )
    clients = {
        alias: prepare(alias, user, resource)
        for alias, user in zip(ALIASES, users, strict=True)
    }
    check(len(set(clients.values())) == 2, "Shared client")
    deploy(clients)

if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["apply"]:
        try:
            authorize()
        except Failure as exc:
            print(exc.status,exc.code)
            raise SystemExit(1)
