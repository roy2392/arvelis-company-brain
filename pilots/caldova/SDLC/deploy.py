"""Scoped Checkout deployment for the existing Caldova pilot."""

import argparse
import base64
import json
import math
import os
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import UUID

from caldova import capacity, fabric
from caldova.cloud import check, TENANT
from caldova.identity import identities, ALIASES
from caldova.dreaming.budget import budget
from .live import access, hosted
from .runtime import demo, gateway, fragments, proxycheck, index


def both(fn):
    with ThreadPoolExecutor(2) as pool:
        return dict(zip(ALIASES, pool.map(fn, ALIASES)))


def principals():
    _, users = identities()
    expected = dict(tenant=TENANT, principals=dict(zip("AB", users)))
    path = fabric.STAGE.parent / "checkout-principals.json"
    if not (fabric.STAGE / "manifest.json").exists() and not path.exists():
        with os.fdopen(
            os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
        ) as f:
            json.dump(expected, f)
    actual = fabric.principal_manifest()
    check(all(actual[k] == v for k, v in expected.items()), "Principal drift")


def admit(b):
    posted = sum(b["postedMonthToDateUSD"].values())
    models = b["estimatedModelUsageSinceDec13USD"]
    check(
        b["asOfUtc"].startswith("2026-12-")
        and 0 < posted
        and 0 < models < 15
        and math.isfinite(posted + models)
        and posted + models + 17 <= 50,
        "Budget hold",
    )
    print(
        "USD posted %.3f, overlapping model estimate %.3f, reserved 17"
        % (posted, models)
    )


def preflight():
    principals()
    admit(budget())
    check(capacity.state(capacity.read()) == "Paused", "Expected paused pilot F2")
    clients = both(proxycheck.client)
    saved = gateway.call(gateway.ARM, gateway.RULE + gateway.VER)["properties"]["value"]
    check(
        fragments.normalized(saved) == fragments.normalized(gateway.policy(clients)),
        "Gateway policy drift",
    )
    fragments.ensure_fragments(False)
    both(access.verify)
    return both(lambda a: demo.deploy(a, plan=True))


def local(name):
    return json.loads((hosted.ROOT / "live" / (name + ".json")).read_text())


def plan():
    from .live import ontology as o

    ids = [str(UUID(int=i)) for i in range(1, 5)]
    with patch.object(gateway, "subjects", return_value=ids[:2]):
        fragments.normalized(gateway.policy(dict(zip(ALIASES, ids[2:]))))
    for part in index.parts().values():
        fragments.normalized("<fragment>" + part + "</fragment>")
    for alias in ALIASES:
        demo.verify(demo.config(alias), demo.config(alias))
    info = local("fabric")
    check(
        info["workspace"] == fabric.WS
        and info["snapshot"] == o.HASH
        and o.definition(info["lakehouse"]) == local("definition")
        and o.digest(local("ontology-saved")) == local("routes")["ontologyHash"]
        and sorted(map(o.digest, o.flatten(o.DATA)))
        == sorted(map(o.digest, local("routes")["rows"])),
        "Snapshot or binding drift",
    )
    print("Offline plan verified: two private agents, gateway, metadata and ontology")


def fabric_readback():
    from .live import ontology as o

    o.ensure()
    info, model = local("fabric"), local("ontology")
    check(
        o.find("Lakehouse", o.LAKE) == info["lakehouse"] == model["lakehouse"]
        and o.find("KQLDatabase", o.DB) == info["kqlDatabase"]
        and o.find("Ontology", o.MODEL) == model["ontology"],
        "Different Fabric items",
    )
    saved = o.fab(o.W + "/items/" + model["ontology"] + "/getDefinition", method="POST")
    parts = {
        x["path"]: base64.b64decode(x["payload"]).decode("utf-8-sig")
        for x in saved["definition"]["parts"]
        if x["path"].endswith(".tmdl")
    }
    check(parts == local("ontology-saved"), "Live ontology drift")
    host = o.cluster(info["kqlDatabase"])
    check(host == index.HOST, "Different KQL backend")
    rows = o.kql(
        host,
        'ReleaseMetadata | where ReleaseKey == "Checkout 4.2" and todatetime(ExpiresUtc)>now()',
    )
    check(
        sorted(map(o.digest, rows)) == sorted(map(o.digest, o.flatten(o.DATA))),
        "Live index mismatch",
    )
    print("Live Fabric workspace, bindings and", len(rows), "routes verified")


def live():
    from .live import guard
    from .runtime import checkout

    both(lambda a: checkout.run(a, False))
    try:
        guard.resume()
        fabric_readback()
        both(lambda a: checkout.run(a, True))
    finally:
        if guard.requested:
            capacity.token.cache_clear()
            capacity.pause()
            check(
                capacity.state(capacity.read()) == "Paused", "Confirm F2 pause in Azure"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["plan", "preflight", "apply", "e2e"])
    parser.add_argument("--approve-checkout-reads", action="store_true")
    args = parser.parse_args()
    if args.approve_checkout_reads != (args.command == "e2e"):
        parser.error("Use --approve-checkout-reads only and always with e2e")
    plan()
    if args.command == "plan":
        return
    present = preflight()
    if args.command == "apply":
        for a in ALIASES:
            if not present[a]:
                demo.deploy(a, apply=True)
        print("Deployment verified")
    if args.command == "e2e":
        check(all(present.values()), "Deploy the missing agent first")
        live()


if __name__ == "__main__":
    main()
