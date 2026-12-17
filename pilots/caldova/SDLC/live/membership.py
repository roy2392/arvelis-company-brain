"""One-time private project reader grants. Execute only after explicit access approval."""

from .ado import *
from caldova.identity import identities
import sys

PID = "be613ca4-e8f8-444c-805c-3899fdb2661e"


def run(apply=False):
    _, principals = identities()
    for n, (alias, license) in enumerate(zip(ALIASES, ("express", "stakeholder"))):
        p, m = overview()
        check(
            p["id"] == PID
            and 1 <= len(m) <= 3
            and all(
                u["user"]["principalName"].lower()
                in [a.lower() + "@" + DOMAIN for a in (*ALIASES, "CharlotteW")]
                for u in m
            ),
            "Check members",
        )
        upn = alias.lower() + "@" + DOMAIN

        def find(rows):
            return next(
                (u for u in rows if u["user"]["principalName"].lower() == upn), None
            )

        entry = find(m)
        if entry is None and apply:
            result = request(
                "/_apis/userentitlements",
                host="vsaex.dev.azure.com",
                create={
                    "user": {"principalName": upn, "subjectKind": "user"},
                    "accessLevel": {
                        "licensingSource": "account",
                        "accountLicenseType": license,
                    },
                    "projectEntitlements": [
                        {
                            "projectRef": {"id": PID},
                            "group": {"groupType": "projectReader"},
                        }
                    ],
                },
            )
            print(
                alias,
                result.get("isSuccess"),
                str(result.get("operationResult", {}).get("errors", []))[:180],
                flush=True,
            )
            entry = find(overview()[1])
        check(
            entry
            and entry["user"]["originId"].lower() == principals[n].lower()
            and entry["accessLevel"]["accountLicenseType"] == license,
            "Check entitlement",
        )
        full = request(
            "/_apis/userentitlements/" + entry["id"], host="vsaex.dev.azure.com"
        )
        projects = [
            (x["projectRef"]["id"], x["group"]["groupType"])
            for x in full["projectEntitlements"]
        ]
        print(alias, license, projects, flush=True)
        check(
            projects == [(PID, "projectReader")],
            "Unexpected access level, inspect membership",
        )


if __name__ == "__main__":
    run(sys.argv[1:] == ["grant"])
