"""Flow 2. Separate, server-defined simulation roles for the quarterly review."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pilot.answer import read_table
from pilot.fabric import query, token
from pilot.model import generate, ROUTES, TABLES, DATES
from pilot.semantic import check_model
from .evidence import explain, retrieve_example, END

ROLES={'A':frozenset({'SalesOps','Finance-Read'}),'B':frozenset({'Sales-EMEA'})}
REQUIRED={'SalesOps','Finance-Read'}
REGIONS=('EMEA','AMER')
TERMS={t:(s,table,field,g) for t,s,table,field,g in ROUTES if g in REQUIRED}
NAMES=('SourceRoute','CustomerAccount','Opportunity','Booking','SalesTarget')
# Fixed simulation date and role set. Never substitute user-supplied KQL.
SCOPE="""PilotMetadata
| summarize Versions=make_set(tostring(pack_array(Disposition,OwnerKey,Area,SourceSystem,TargetField,ExpiresOn)),2), take_any(*) by RecordKey, Kind, Version
| summarize arg_max(Version, *) by RecordKey, Kind
| where array_length(Versions)==1 and Disposition=='active' and ExpiresOn>datetime(2026-11-04)
| where (Kind=='account' and Area in ('EMEA','AMER')) or (Kind=='route' and OwnerKey in ('SalesOps','Finance-Read'))
| project RecordKey,Kind,OwnerKey,Area,SourceSystem,TargetField
| order by Kind asc, RecordKey asc"""


def require(condition):
    if not condition:
        raise ValueError('Incomplete or inconsistent review inputs')


def scope(live):
    if live:
        return query(SCOPE)
    return [dict(RecordKey=a['AccountId'], Kind='account', OwnerKey=a['OwnerId'], Area=a['Region'],
                 SourceSystem='Salesforce',TargetField='AccountId') for a in generate()['accounts']] + [
        dict(RecordKey=k, Kind='route', OwnerKey=g, Area='NA',SourceSystem=s,TargetField=t+'.'+f)
        for k,(s,t,f,g) in TERMS.items()]


def load(model,live):
    if not live:
        return generate()
    names=[model['bindings'][k] for k in NAMES]
    token('https://storage.azure.com')
    with ThreadPoolExecutor(len(names)) as pool:
        return dict(zip(names,pool.map(read_table,names)))


def unique(rows,key):
    by_key={r[key]:r for r in rows}
    require(len(rows)==len(by_key) and all(by_key))
    return by_key


def day(iso):
    require(date.fromisoformat(iso).isoformat()==iso)
    return iso


def usd(value):
    require(type(value) is int and value>0)
    return value


def calculate(t,model):
    opp_table,account_table,account_key=model['joins']['OpportunityForCustomer']
    booking_table,parent,opp_key=model['joins']['BookingForOpportunity']
    require(parent==opp_table and END==DATES[-1])
    routes=unique(t['routes'],'Term')
    for term,(source,table,field,group) in TERMS.items():
        require(routes[term]==dict(Term=term,TargetSystem=source,TableName=table,EntityName=TABLES[table],
                                   FieldName=field,RequiredGroup=group))
    accounts=unique(t[account_table],account_key)
    opportunities=unique(t[opp_table],opp_key)
    bookings=unique(t[booking_table],'BookingId')
    targets=unique(t['targets'],'TargetId')
    require(all(r['Origin']=='Simulated' for rows in (opportunities,bookings,targets) for r in rows.values()))
    target=unique([r for r in targets.values() if r['QuarterName']=='2026Q3'],'Region')
    require(set(target)==set(REGIONS))
    totals={r:dict(region=r,target=usd(target[r]['TargetUsd']),targetId=target[r]['TargetId'],
                   booked=0,records=[]) for r in REGIONS}
    qualified=[]
    for oid,o in opportunities.items():
        a=accounts[o[account_key]]
        require(a['Region'] in totals and o['DealState'] in ('Open','Won','Lost'))
        original,current=day(o['OriginalClose']),day(o['CurrentClose'])
        if ('2026-07-01'<=original<'2026-10-01'<=current<'2027-01-01'
                and usd(o['AmountUsd'])>1000000 and o['DealState']=='Open'):
            qualified.append(dict(id=oid,account=a['AccountName'],region=a['Region'],
                                  amount=o['AmountUsd'],original=original,current=current))
    # The v0 contract has one USD booking for each won opportunity.
    require(set(unique(list(bookings.values()),opp_key))==
            {oid for oid,o in opportunities.items() if o['DealState']=='Won'})
    for bid,b in bookings.items():
        o=opportunities[b[opp_key]]
        require(usd(b['BookedUsd'])==o['AmountUsd'] and day(b['BookingDate'])<=END)
        if '2026-07-01'<=b['BookingDate']<'2026-10-01':
            row=totals[accounts[o[account_key]]['Region']]
            row['booked']+=b['BookedUsd']
            row['records'].append(dict(id=bid,opportunity=b[opp_key],amount=b['BookedUsd'],date=b['BookingDate']))
    for row in totals.values():
        row['variance']=row['booked']-row['target']
    return list(totals.values()),sorted(qualified,key=lambda r:-r['amount'])


def review(persona,live=False,records=None):
    if not REQUIRED<=ROLES.get(persona,frozenset()):
        return dict(status='denied',simulation=True)
    before=scope(live)
    # Complete regional targets require the full reviewed cohort. Never compare partial coverage.
    require(sorted(before,key=str_key)==sorted(scope(False),key=str_key))
    model=check_model(live)
    t=load(model,live)
    require(unique(t['accounts'],'AccountId')==unique(generate()['accounts'],'AccountId'))
    totals,deals=calculate(t,model)
    authorized={d['id'] for d in deals}
    for d in deals:
        d['evidence']=explain(persona,d['id'],authorized,records or retrieve_example)
    require(scope(live)==before)
    return dict(status='synthetic',simulation=True,asOf=END,regions=totals,deals=deals,
                ontology=model['id'],definitionHash=model['sha256'],evidenceMode='synthetic fixtures only',
                readMode='Fabric operator read' if live else 'offline fixture')


def str_key(row):
    return row['Kind'],row['RecordKey']
