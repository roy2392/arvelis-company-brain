"""Provision only the pilot gateway identity. Fabric read permission is separate."""

from caldova.gateway import ARM, SERVICE, VER, PUBLIC, TAG, call, check
from caldova.cloud import TENANT, Failure
from .oauth import lookup
import sys, time


def gateway():
    s = call(ARM, SERVICE + VER)
    check(
        s["properties"]["gatewayUrl"] == PUBLIC
        and s["tags"] == TAG
        and s["sku"]["name"] == "Consumption",
        "Unexpected service",
    )
    return s


def identity(apply=False):
    s = gateway()
    if (
        not s.get("identity")
        and apply
        and s["properties"]["provisioningState"] == "Succeeded"
    ):
        call(
            ARM,
            SERVICE + VER,
            {"identity": {"type": "SystemAssigned"}, "properties": {}},
            "PATCH",
        )
        for _ in range(35):
            s = gateway()
            if (s.get("identity") or {}).get("principalId"):
                break
            time.sleep(5)
    print(s["properties"]["provisioningState"], s.get("identity"))
    ident = s["identity"]
    check(
        ident["tenantId"] == TENANT and ident["type"] == "SystemAssigned",
        "Unexpected identity",
    )
    sp = lookup("servicePrincipals", "displayName", s["name"])
    check(
        sp["id"] == ident["principalId"]
        and sp["servicePrincipalType"] == "ManagedIdentity",
        "Identity mismatch",
    )
    print(sp["displayName"], sp["appId"])
    return sp


if __name__ == "__main__":
    try:
        identity(sys.argv[1:] == ["apply"])
    except Failure as e:
        print(e.status, e.code, e.message[:200])
        sys.exit(1)
