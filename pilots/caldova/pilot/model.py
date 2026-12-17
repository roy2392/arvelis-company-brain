"""Deterministic pilot sources. No dependency on the original Fabric items."""
import json
from datetime import timedelta
from pathlib import Path
from renewal import AS_OF, read_snapshot

HERE = Path(__file__).resolve().parent
TABLES = {
    "owners": "SalesOwner", "accounts": "CustomerAccount",
    "contracts": "CustomerContract", "usage_daily": "CustomerHealthObservation",
    "opportunities": "Opportunity", "bookings": "Booking",
    "targets": "SalesTarget", "routes": "SourceRoute",
}
EDGES = [
    ("OwnedBy","accounts","owners"), ("ContractForCustomer","contracts","accounts"),
    ("HealthForCustomer","usage_daily","accounts"), ("OpportunityForCustomer","opportunities","accounts"),
    ("BookingForOpportunity","bookings","opportunities"),
]
ROUTES = [
    ("my accounts","Salesforce","accounts","AccountId","Sales-EMEA"),
    ("renewal","Salesforce","contracts","RenewalDate","Sales-EMEA"),
    ("ARR","SAP","contracts","ArrUsd","Sales-EMEA"),
    ("usage","Snowflake","usage_daily","ActiveUsers","Sales-EMEA"),
    ("slipped","Salesforce","opportunities","CurrentClose","SalesOps"),
    ("bookings","SAP","bookings","BookedUsd","Finance-Read"),
    ("target","Snowflake","targets","TargetUsd","SalesOps"),
]
DATES = [(AS_OF - timedelta(days=i)).isoformat() for i in reversed(range(90))]


def generate():
    source = read_snapshot()
    tables = {t: [] for t in TABLES}
    for k, name in [('A','Maya'),('B','Noam')]:
        tables['owners'].append(dict(OwnerId=k, OwnerName=name, Origin='Simulated'))
    history = {(h['ACCOUNT_ID'],h['OBSERVATION_DATE']):int(h['ACTIVE_USERS'])
               for h in source['CUSTOMER_HEALTH_DAILY']}
    contracts = sorted(source['CUSTOMER_CONTRACTS'], key=lambda c:int(c['ACCOUNT_ID'].split('-')[1]))
    keys = {r['AccountId'] for r in source['customer_accounts']}
    for i, c in enumerate(contracts):
        key = c['ACCOUNT_ID']
        if key not in keys:
            raise ValueError('Orphan contract')
        owner = {'acct-31':'A','acct-26':'B'}.get(key, 'AB'[i%2])
        region = 'AMER' if i%5==0 and key not in ('acct-31','acct-26') else 'EMEA'
        tables['accounts'].append(dict(AccountId=key, AccountName=c['ACCOUNT_NAME'],
                                       OwnerId=owner, Region=region, AssignmentOrigin='Simulated'))
        tables['contracts'].append(dict(ContractId=c['CONTRACT_ID'], AccountId=key,
                                        ArrUsd=int(c['ARR_USD']), RenewalDate=c['RENEWAL_DATE'],
                                        Origin='ArvelisSynthetic'))
        first=history[key,DATES[83]]
        for j, day in enumerate(DATES):
            # Join the original series continuously. Do not infer history from a risk label.
            if j<83:
                count=first+round((83-j)*(i%9-4)/28)+((i*7+j*3)%5-2)
                origin='SimulatedBackfill'
            else:
                count=history[key,day]
                origin='ArvelisSynthetic'
            tables['usage_daily'].append(dict(ObservationId=f'{key}-{day}', AccountId=key,
                                              DayIso=day, ActiveUsers=count, Origin=origin))
        oid=f'opp-{key}'
        slipped = i%4 == 1
        booked = i%4 in (0,2)
        amount = 540000 + i*47000
        tables['opportunities'].append(dict(OpportunityId=oid, AccountId=key, AmountUsd=amount,
            OriginalClose='2026-09-20', CurrentClose='2026-11-20' if slipped else '2026-09-20',
            DealState='Won' if booked else ('Open' if slipped else 'Lost'), Origin='Simulated'))
        if booked:
            tables['bookings'].append(dict(BookingId=f'book-{key}',OpportunityId=oid,
                                            BookedUsd=amount, BookingDate='2026-09-20',Origin='Simulated'))
    for region, amount in [('EMEA',11000000),('AMER',3500000)]:
        tables['targets'].append(dict(TargetId=f'{region}-2026Q3',Region=region,
                                      QuarterName='2026Q3',TargetUsd=amount,Origin='Simulated'))
    for term,system,table,field,group in ROUTES:
        tables['routes'].append(dict(Term=term,TargetSystem=system,EntityName=TABLES[table],
                                    TableName=table,FieldName=field,RequiredGroup=group))
    validate(tables)
    return tables


def validate(tables):
    for table, rows in tables.items():
        pk=next(iter(rows[0]))
        if len({r[pk] for r in rows}) != len(rows):
            raise ValueError('Key conflict in '+table)
    for _,child,parent in EDGES:
        pk=next(iter(tables[parent][0]))
        if {r[pk] for r in tables[child]} - {r[pk] for r in tables[parent]}:
            raise ValueError('Missing parent for '+child)
    for r in tables['routes']:
        if r['FieldName'] not in tables[r['TableName']][0]:
            raise ValueError('Unknown route')


if __name__ == '__main__':
    import pyarrow as pa
    from deltalake import write_deltalake
    from tempfile import TemporaryDirectory
    from shutil import move
    tables=generate()
    out=HERE/'delta'
    if out.exists():
        raise FileExistsError('Preserve the existing immutable pilot build.')
    with TemporaryDirectory(dir=HERE) as tmp:
        for table,rows in tables.items():
            write_deltalake(str(Path(tmp)/table),pa.Table.from_pylist(rows),mode='error')
        move(tmp,out)
    print({t:len(rows) for t,rows in tables.items()})
