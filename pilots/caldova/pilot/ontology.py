"""Build a Generation 2 TMDL definition from the verified pilot Delta schemas."""
import base64
import json
import uuid
from .model import EDGES, TABLES, HERE
from .fabric import WS, LH

NAME='NuveiBrainPilotOntology'
RULES={
    'RenewalEvidence': ('For Q1 2027 compare 2026-08-07 and 2026-11-04 daily active users with 90 distinct complete dates. Sum USD ARR once per renewing contract for declining accounts. Always label 83 days of each series as simulated backfill. This is not a churn forecast.', ['CustomerContract','CustomerHealthObservation']),
    'SourceRouting': ('Use SourceRoute to identify proposed systems of record. All values come from a synthetic pilot. Never claim live external access or use a route as an authorization grant.', ['SourceRoute']),
    'SimulatedAccess': ('Require matching simulated owner and EMEA region before aggregation. Unverified or withdrawn permission is denied. Do not infer Entra membership. This instruction is not a data security policy.', ['CustomerAccount','SalesOwner']),
}


def tag(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,NAME+'/'+key))


def definition():
    parts={'database.tmdl':'database\n\tcompatibilityLevel: 1000000\n',
           'namespaces/default.tmdl':'namespace default\n\tlineageTag: default\n',
           'expressions.tmdl':f'expression DirectLakeSource = let Source = AzureStorage.DataLake("https://onelake.dfs.fabric.microsoft.com/{WS}/{LH}", [HierarchicalNavigation=true]) in Source\n\tlineageTag: {tag("source")}\n'}
    keys={}
    for table,entity in TABLES.items():
        log=(HERE/'verify'/table/'_delta_log'/'00000000000000000000.json').read_text().splitlines()
        schema=next(j['metaData']['schemaString'] for j in map(json.loads,log) if 'metaData' in j)
        fields=json.loads(schema)['fields']
        keys[table]=fields[0]['name']
        t=f'table {table}\n\tlineageTag: {tag(table)}\n'
        e=f'/// Synthetic sales pilot. Bound to NuveiBrainPilotData only.\nentity {entity}\n\tlineageTag: {tag(entity)}\n\tbackingTable: {table}\n\tkeyProperty: {keys[table]}\n'
        for field in fields:
            col=field['name']
            typ={'string':'string','long':'int64'}[field['type']]
            t+=f'\n\tcolumn {col}\n\t\tdataType: {typ}\n\t\tlineageTag: {tag(table+"."+col)}\n\t\tsourceColumn: {col}\n'
            e+=f'\n\tproperty {col}\n\t\tdataType: {typ}\n\t\tlineageTag: {tag(entity+"."+col)}\n\n\t\tbackingConfiguration\n\t\t\tvalueColumn: {table}.{col}\n'
        t+=f'\n\tpartition {table} = entity\n\t\tmode: directLake\n\t\tsource\n\t\t\tentityName: {table}\n\t\t\tschemaName: dbo\n\t\t\texpressionSource: DirectLakeSource\n'
        parts[f'tables/{table}.tmdl']=t
        parts[f'entities/{entity}.tmdl']=e
    links,edges=[],[]
    for label,child,parent in EDGES:
        fk=keys[parent]
        links.append(f'relationship {label}\n\tfromColumn: {child}.{fk}\n\ttoColumn: {parent}.{fk}\n')
        edges.append(f'entityRelationship {label}\n\tlabel: {label}\n\tlineageTag: {tag(label)}\n\tfromEntity: {TABLES[child]}\n\ttoEntity: {TABLES[parent]}\n\n\tbackingConfiguration\n\t\trelationship: {label}\n')
    parts['relationships.tmdl']='\n'.join(links)
    parts['entityRelationships.tmdl']='\n'.join(edges)
    for name,(statement,entities) in RULES.items():
        parts[f'rules/{name}.tmdl']=f'rule {name}\n\tlineageTag: {tag(name)}\n\tstatement: {statement}\n'+''.join(f'\n\truleReferencedEntity {x}\n' for x in entities)
    parts['model.tmdl']='model Model\n\n'+''.join(f'ref table {x}\n' for x in TABLES)+'\n'+''.join(f'ref entity {e}\n' for e in TABLES.values())+'\nref namespace default\n\n'+''.join(f'ref rule {r}\n' for r in RULES)
    return parts


if __name__=='__main__':
    parts=definition()
    document={'displayName':NAME,'description':'Synthetic renewal and sales pilot. Simulated scopes. No real customer access.',
              'definition':{'parts':[dict(path=p,payloadType='InlineBase64',payload=base64.b64encode(t.encode()).decode()) for p,t in parts.items()]}}
    (HERE/'create.json').write_text(json.dumps(document,indent=2))
    print('\n'.join('+ '+p for p in parts))
