"""Operator-run simulation. The KQL persona is not proof of an Entra identity."""
import argparse, json, hashlib
from concurrent.futures import ThreadPoolExecutor
from .semantic import check_model
from .fabric import blob, query, token
from .model import DATES, HERE, ROUTES, TABLES, generate
from renewal import QUARTERS

PERSONAS={'A':'Maya','B':'Noam'}
PROMPT='Which of my EMEA accounts renewing next quarter show declining product usage, and how much ARR is at risk?'


def get_scope(persona,live):
    if persona not in PERSONAS:
        return []
    if live:
        return query(f"PilotLookupSimulated('{persona}') | order by Kind asc, RecordKey asc")
    return json.loads((HERE/'evidence'/f'scope-{persona}.json').read_text())


def read_table(name):
    """Read pinned, immutable v0 only. Require a matching transaction log and data part."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    manifest={k:v for entry in json.loads((HERE/'evidence'/'checksums.json').read_text()) for k,v in entry.items()}
    def checked(path):
        if path not in manifest:
            raise ValueError('Unknown pilot file')
        raw=blob(path)
        if hashlib.sha256(raw).hexdigest()!=manifest[path]:
            raise ValueError('Snapshot mismatch')
        return raw
    log=checked(name+'/_delta_log/00000000000000000000.json')
    parts=[a['add']['path'] for a in map(json.loads,log.splitlines()) if 'add' in a]
    if len(parts)!=1:
        raise ValueError('Unexpected pilot commit')
    return pq.ParquetFile(pa.BufferReader(checked(name+'/'+parts[0]))).read().to_pylist()


def resolve(persona,scope,inputs,quarter='Q1 2027',*,live=False):
    result={'persona':PERSONAS.get(persona,'Unknown'), 'quarter':quarter, 'simulation':True,
            'question':PROMPT, 'asOf':DATES[-1], 'days':90, 'backfilledDays':83}
    def stop(reason):
        return dict(result,status='withheld',reason=reason)
    if persona not in PERSONAS or not scope:
        return stop('Unknown or unavailable simulation scope')
    routes={r['RecordKey']:(r['SourceSystem'],r['TargetField']) for r in scope if r['Kind']=='route'}
    expected={k:(s,t+'.'+f) for k,s,t,f,g in ROUTES if g=='Sales-EMEA'}
    if routes!=expected:
        return stop('Missing or unexpected source route')
    keys={r['RecordKey'] for r in scope if r['Kind']=='account'}
    if not keys:
        return stop('No verified account scope')
    try:
        model=check_model(live=live)
    except ValueError:
        return stop('Pilot ontology unavailable or changed')
    joins=model['joins']
    required=['OwnedBy','ContractForCustomer','HealthForCustomer']
    if [joins[k][2] for k in required]!=['OwnerId','AccountId','AccountId']:
        return stop('Unsupported relationship keys')
    names={name:model['bindings'][name] for name in (
        'SalesOwner','CustomerAccount','CustomerContract','CustomerHealthObservation','SourceRoute')}
    tables=inputs(list(names.values()))
    owner_key=joins['OwnedBy'][2]
    owners=[row for row in tables[names['SalesOwner']] if row[owner_key]==persona]
    if len(owners)!=1 or owners[0]['OwnerName']!=PERSONAS[persona]:
        return stop('Unknown or ambiguous owner')
    for term,(source,column) in routes.items():
        table,field=column.split('.')
        if not any(row['Term']==term and row['EntityName']==TABLES[table] and row['TableName']==table
                   and row['FieldName']==field and row['TargetSystem']==source
                   and row['RequiredGroup']=='Sales-EMEA' for row in tables[names['SourceRoute']]):
            return stop('Ontology routing catalog mismatch')
    contract_table,account_table,account_key=joins['ContractForCustomer']
    usage_table,_,usage_key=joins['HealthForCustomer']
    accounts={a[account_key]:a for a in tables[account_table] if a[account_key] in keys
              and a['Region']=='EMEA' and a[owner_key]==persona}
    if set(accounts)!=keys:
        return stop('Owner and metadata disagree')
    lo,hi=QUARTERS[quarter]
    selected={}
    contracts=set()
    for c in tables[contract_table]:
        key=c[account_key]
        if key not in keys or not lo<=c['RenewalDate']<hi:
            continue
        if c['ContractId'] in contracts:
            return stop('Ambiguous contract')
        contracts.add(c['ContractId'])
        selected.setdefault(key,[]).append(c)
    series={key:{} for key in selected}
    for h in tables[usage_table]:
        key,day=h[usage_key],h['DayIso']
        if key not in selected or day not in DATES:
            continue
        if day in series[key] or h['ActiveUsers']<0:
            return stop('Ambiguous observation')
        series[key][day]=h
    rows=[]
    for key,items in selected.items():
        if set(series[key])!=set(DATES):
            return stop('Incomplete history')
        active=[series[key][day]['ActiveUsers'] for day in DATES]
        if any(series[key][day]['Origin']!=('SimulatedBackfill' if i<83 else 'ArvelisSynthetic') for i,day in enumerate(DATES)):
            return stop('Unexpected usage provenance')
        rows.append(dict(id=key,name=accounts[key]['AccountName'],active=active,declining=active[-1]<active[0],
                         arr=sum(c['ArrUsd'] for c in items),contracts=items,
                         usageKeys=[series[key][d]['ObservationId'] for d in (DATES[0],DATES[-1])]))
    rows.sort(key=lambda x:(not x['declining'],-x['arr'],x['id']))
    flags=[r for r in rows if r['declining']]
    return dict(result,status='synthetic',rows=rows,dates=DATES,count=len(rows),declining=len(flags),
                exposed=sum(r['arr'] for r in flags),total=sum(r['arr'] for r in rows),routes=routes,
                model=model['name'],ontologyId=model['id'],definitionHash=model['sha256'],
                joinPaths=required,bindings=names,
                trace=['simulated scope','metadata lookup','ontology definition validation','route validation','owner and region check',
                       'contract selection','90-day comparison','contract-level ARR sum'])


def answer(persona,live=False):
    def load(names):
        if not live:
            return generate()
        token('https://storage.azure.com')
        with ThreadPoolExecutor(len(names)) as pool:
            return dict(zip(names,pool.map(read_table,names)))
    scope=get_scope(persona,live)
    result=resolve(persona,scope,load,live=live)
    if live and result['status']=='synthetic' and get_scope(persona,True)!=scope:
        return {'status':'withheld','reason':'Scope changed during retrieval','simulation':True}
    result['readMode']='live KQL + Fabric IQ definition + OneLake version 0' if live else 'offline fixture + saved KQL scope and ontology'
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--persona',choices=['A','B','X'],required=True)
    p.add_argument('--live',action='store_true')
    args=p.parse_args()
    print(json.dumps(answer(args.persona,args.live),indent=2))
