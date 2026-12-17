"""Read the operational routing index and verify persisted ontology paths. No user data or bodies."""

from .fabric import *


def export():
    workspace()
    info = json.loads((HERE / "fabric.json").read_text())
    ontology = json.loads((HERE / "ontology.json").read_text())
    db = find("KQLDatabase", DB)
    oid = find("Ontology", MODEL)
    check(
        oid == ontology["ontology"]
        and db == info["kqlDatabase"]
        and info["snapshot"] == HASH,
        "Wrong objects",
    )
    saved = json.loads((HERE / "ontology-saved.json").read_text())
    for label, src, dst in EDGES:
        check(
            "entityRelationship " + label in saved["entityRelationships.tmdl"]
            and "fromColumn: " + src + "." + TYPES[dst][1]
            in saved["relationships.tmdl"],
            "Missing ontology binding",
        )
    rows = kql(
        cluster(db),
        'ReleaseMetadata | where ReleaseKey == "Checkout 4.2" and todatetime(ExpiresUtc) > now() | order by EntityType asc, RecordKey asc',
    )
    check(
        sorted(map(digest, rows)) == sorted(map(digest, flatten(DATA))),
        "Index stale or unexpected",
    )
    doc = {
        "workspace": WS,
        "database": db,
        "ontology": oid,
        "ontologyHash": digest(saved),
        "rows": rows,
    }
    (HERE / "routes.json").write_text(json.dumps(doc, indent=2) + "\n")
    print("Verified", len(rows), "active routes", digest(doc))


if __name__ == "__main__":
    export()
