"""Validate the live or captured Fabric definition against the reviewed pilot TMDL."""
import base64
import hashlib
import json
import re
import subprocess
from .model import HERE, TABLES, EDGES
from .fabric import WS, LH, ontology_readback
from .ontology import NAME

ITEM_ID = '7c4fd7f4-3787-431d-8e55-025953970842'
SNAPSHOT = HERE/'evidence'/'ontology.json'


def decode(document):
    parts = {}
    for row in document["definition"]["parts"]:
        path = row["path"]
        if path in parts or row["payloadType"] != "InlineBase64":
            raise ValueError("Unexpected definition part")
        text = base64.b64decode(row["payload"], validate=True).decode("utf-8-sig")
        lines = [line.rstrip() for line in text.splitlines() if line.strip()]
        # Fabric puts the statement before its lineage tag when serializing a rule.
        if path.startswith("rules/"):
            tags = [line for line in lines if line.startswith("\tlineageTag: ")]
            lines = [line for line in lines if line not in tags] + tags
        parts[path] = "\n".join(lines)
    return parts


def verify(document):
    parts = decode(document)
    platform = json.loads(parts.pop(".platform"))["metadata"]
    if platform["type"] != "Ontology" or platform["displayName"] != NAME:
        raise ValueError("Unexpected ontology identity")
    reviewed = decode(json.loads((HERE/'create.json').read_text()))
    if parts != reviewed or f'/{WS}/{LH}"' not in parts['expressions.tmdl']:
        raise ValueError("Fabric definition differs from the reviewed model")
    digest = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
    bindings = {}
    for table, entity in TABLES.items():
        config = parts[f'entities/{entity}.tmdl']
        source = parts[f'tables/{table}.tmdl']
        binding = re.search(r'\n\tbackingTable: (\w+)', config)[1]
        if binding != table or f'entityName: {binding}\n' not in source or 'schemaName: dbo\n' not in source:
            raise ValueError("Unexpected Lakehouse table")
        bindings[entity] = binding
    joins = {}
    for name,child,parent in EDGES:
        columns = re.search(rf'(?m)^relationship {name}\n\tfromColumn: (\w+)\.(\w+)\n\ttoColumn: (\w+)\.(\w+)$',
                            parts['relationships.tmdl'])
        key = re.search(r'keyProperty: (\w+)', parts[f'entities/{TABLES[parent]}.tmdl'])[1]
        if not columns or columns.groups() != (child,key,parent,key):
            raise ValueError("Relationship key mismatch")
        joins[name] = (child,parent,key)
    return dict(id=ITEM_ID, name=NAME, sha256=digest, bindings=bindings,
                joins=joins, rules=sorted(p.split('/')[1].split('.')[0] for p in parts if p.startswith("rules/")))


def check_model(live=False):
    try:
        doc = ontology_readback(ITEM_ID) if live else json.loads(SNAPSHOT.read_text())
        return verify(doc)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError,
            RuntimeError, subprocess.SubprocessError) as err:
        raise ValueError("Cannot verify pilot ontology") from err


if __name__ == '__main__':
    actual = check_model(live=True)
    if actual != check_model():
        raise ValueError("Recorded definition differs from Fabric")
    (HERE/'evidence'/'bindings.json').write_text(json.dumps(actual,indent=2))
    print(json.dumps(actual,indent=2))
