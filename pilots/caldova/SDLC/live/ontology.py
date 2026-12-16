"""Generation 2 Fabric IQ binding for CheckoutSDLCData, with read-back verification."""

from .fabric import *
import base64
from caldova.author import setting

TABLES = {t: x[0] for t, x in TYPES.items()}
NAME = MODEL


def tag(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, NAME + "/" + key))


def definition(LH):
    parts = {
        "database.tmdl": "database\n\tcompatibilityLevel: 1000000\n",
        "namespaces/default.tmdl": "namespace default\n\tlineageTag: default\n",
        "expressions.tmdl": f'expression DirectLakeSource = let Source = AzureStorage.DataLake("https://onelake.dfs.fabric.microsoft.com/{WS}/{LH}", [HierarchicalNavigation=true]) in Source\n\tlineageTag: {tag("source")}\n',
    }
    keys = {}
    for table, entity in TABLES.items():
        fields = [dict(name=n, type="string") for n in DATA[table][0]]
        keys[table] = fields[0]["name"]
        t = f"table {table}\n\tlineageTag: {tag(table)}\n"
        e = f"/// Checkout 4.2 metadata only. Role tags do not grant access. Confluence pages are synthetic.\nentity {entity}\n\tlineageTag: {tag(entity)}\n\tbackingTable: {table}\n\tkeyProperty: {keys[table]}\n"
        for field in fields:
            col = field["name"]
            typ = {"string": "string", "long": "int64"}[field["type"]]
            t += f"\n\tcolumn {col}\n\t\tdataType: {typ}\n\t\tlineageTag: {tag(table + '.' + col)}\n\t\tsourceColumn: {col}\n"
            e += f"\n\tproperty {col}\n\t\tdataType: {typ}\n\t\tlineageTag: {tag(entity + '.' + col)}\n\n\t\tbackingConfiguration\n\t\t\tvalueColumn: {table}.{col}\n"
        t += f"\n\tpartition {table} = entity\n\t\tmode: directLake\n\t\tsource\n\t\t\tentityName: {table}\n\t\t\tschemaName: dbo\n\t\t\texpressionSource: DirectLakeSource\n"
        parts[f"tables/{table}.tmdl"] = t
        parts[f"entities/{entity}.tmdl"] = e
    links, edges = [], []
    for label, child, parent in EDGES:
        fk = keys[parent]
        links.append(
            f"relationship {label}\n\tfromColumn: {child}.{fk}\n\ttoColumn: {parent}.{fk}\n"
        )
        edges.append(
            f"entityRelationship {label}\n\tlabel: {label}\n\tlineageTag: {tag(label)}\n\tfromEntity: {TABLES[child]}\n\ttoEntity: {TABLES[parent]}\n\n\tbackingConfiguration\n\t\trelationship: {label}\n"
        )
    parts["relationships.tmdl"] = "\n".join(links)
    parts["entityRelationships.tmdl"] = "\n".join(edges)
    for name, (statement, entities) in RULES.items():
        parts[f"rules/{name}.tmdl"] = (
            f"rule {name}\n\tlineageTag: {tag(name)}\n\tstatement: {statement}\n"
            + "".join(f"\n\truleReferencedEntity {x}\n" for x in entities)
        )
    parts["model.tmdl"] = (
        "model Model\n\n"
        + "".join(f"ref table {x}\n" for x in TABLES)
        + "\n"
        + "".join(f"ref entity {e}\n" for e in TABLES.values())
        + "\nref namespace default\n\n"
        + "".join(f"ref rule {r}\n" for r in RULES)
    )
    return parts


def deploy(write=False):
    ensure()
    info = json.loads((HERE / "fabric.json").read_text())
    lake = find("Lakehouse", LAKE)
    check(
        info["lakehouse"] == lake
        and info["workspace"] == WS
        and info["snapshot"] == HASH
        and info["metadata"] == 11,
        "Wrong read-back",
    )
    check(
        info["counts"] == {k: len(v) for k, v in DATA.items()}, "Missing delta tables"
    )
    s = setting()
    check(
        s["enabled"]
        and [g["graphId"] for g in s["enabledSecurityGroups"]]
        == ["cea4d8e3-7f1f-435b-a5f5-cc2158fe97ed"],
        "Authors changed",
    )
    parts = definition(lake)
    check(len(parts) == 20, "Check TMDL")
    (HERE / "definition.json").write_text(json.dumps(parts, indent=2))
    oid = find("Ontology", MODEL, False)
    if not oid and write:
        body = {
            "parts": [
                dict(
                    path=k,
                    payloadType="InlineBase64",
                    payload=base64.b64encode(v.encode()).decode(),
                )
                for k, v in parts.items()
            ]
        }
        oid = provision(
            "Ontology", MODEL, "items", "fabriciq-ontology-cli", definition=body
        )
    check(oid, "No ontology")
    saved = fab(W + "/items/" + oid + "/getDefinition", method="POST")
    files = {
        x["path"]: base64.b64decode(x["payload"]).decode("utf-8-sig")
        for x in saved["definition"]["parts"]
        if x["path"].endswith(".tmdl")
    }
    (HERE / "ontology-saved.json").write_text(json.dumps(files, indent=2))
    check(WS + "/" + lake in files["expressions.tmdl"], "Wrong lake")
    check(set(files) == set(parts), "Wrong persisted file set")
    for key, text in parts.items():
        for line in text.splitlines():
            if line.strip().startswith(
                (
                    "fromColumn:",
                    "toColumn:",
                    "fromEntity:",
                    "toEntity:",
                    "keyProperty:",
                    "valueColumn:",
                    "backingTable:",
                    "relationship:",
                    "statement:",
                    "entityRelationship ",
                    "entityName:",
                )
            ):
                check(
                    line.strip() in files[key], key + " binding drift " + line.strip()
                )
    result = dict(
        workspace=WS,
        lakehouse=lake,
        ontology=oid,
        parts=len(files),
        entityTypes=len(TYPES),
        relationships=files["entityRelationships.tmdl"].count("entityRelationship "),
        rules=len(RULES),
    )
    check(result["relationships"] == 6, "Missing relationships")
    print(result)
    (HERE / "ontology.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    deploy(sys.argv[1:] == ["create"])
