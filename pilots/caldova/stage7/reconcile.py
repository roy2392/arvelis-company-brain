"""Independent calculations from the pilot extract, separate from MCP aggregation."""
from collections import defaultdict
from renewal import read_snapshot,report
from stage6.cloud import guard


def index(rows,key):
    out={r[key]:r for r in rows}
    guard(len(out)==len(rows))
    return out


def reconcile_renewal(persona,result,t):
    snapshot=read_snapshot()
    baseline=report(snapshot)
    coverage=report(snapshot,days=90)
    guard(coverage['status']=='unavailable' and 'exposed' not in coverage)
    eligible={r['AccountId'] for r in t['accounts'] if r['OwnerId']==persona and r['Region']=='EMEA'}
    raw=index(snapshot['CUSTOMER_CONTRACTS'],'CONTRACT_ID')
    usage=defaultdict(dict)
    for h in t['usage_daily']:
        day=h['DayIso']
        series=usage[h['AccountId']]
        guard(day not in series)
        series[day]=h['ActiveUsers']
    contracts=defaultdict(list)
    for c in t['contracts']:
        key=c['AccountId']
        source=raw[c['ContractId']]
        guard((source['ACCOUNT_ID'],source['RENEWAL_DATE'],int(source['ARR_USD']),source['CURRENCY'])==
              (key,c['RenewalDate'],c['ArrUsd'],'USD'))
        if key in eligible and c['RenewalDate'].startswith(('2027-01-','2027-02-','2027-03-')):
            contracts[key].append(c)
    guard(len(index(t['contracts'],'ContractId'))==len(raw))
    expected=[]
    for key,items in contracts.items():
        s=usage[key]
        guard(len(s)==90 and min(s)=='2026-08-07' and max(s)=='2026-11-04')
        expected.append((key,sum(c['ArrUsd'] for c in items),s[min(s)],s[max(s)]))
    expected.sort(key=lambda r:(r[3]>=r[2],-r[1],r[0]))
    guard(expected==[(r['id'],r['arr'],r['firstUsers'],r['lastUsers']) for r in result['rows']])
    guard(result['total']==sum(r[1] for r in expected))
    guard(result['exposed']==sum(r[1] for r in expected if r[3]<r[2]))
    flags=[]
    for r in result['rows']:
        if not r['declining']:
            continue
        cs=contracts[r['id']]
        guard(r['contracts']==cs and r['usageKeys']==[r['id']+'-'+d for d in ('2026-08-07','2026-11-04')])
        flags.append(dict(name=r['name'],arr=r['arr'],first=r['firstUsers'],last=r['lastUsers'],
                          usage=r['usageKeys'],renewals=[c['ContractId']+' · '+c['RenewalDate'] for c in cs],
                          amounts=[c['ContractId']+' · ArrUsd' for c in cs]))
    return dict(profile=persona,renewing=len(expected),exposed=result['exposed'],total=result['total'],
                flags=flags,warning=coverage['reasons'][0],baseline=baseline['exposed'])


def reconcile_sales(result,t,reopened=frozenset()):
    accounts=index(t['accounts'],'AccountId')
    opps=index(t['opportunities'],'OpportunityId')
    bookings=index(t['bookings'],'BookingId')
    targets=index([r for r in t['targets'] if r['QuarterName']=='2026Q3'],'Region')
    guard(set(targets)=={'EMEA','AMER'})
    rows=index(result['regions'],'region')
    guard(set(rows)==set(targets))
    for region,target in targets.items():
        refs={b['BookingId']:b['BookedUsd'] for b in bookings.values()
              if accounts[opps[b['OpportunityId']]['AccountId']]['Region']==region
              and b['BookingDate'][:7] in ('2026-07','2026-08','2026-09')}
        row=rows[region]
        guard(refs=={k:r['amount'] for k,r in index(row['records'],'id').items()})
        guard((row['booked'],row['target'],row['targetId'],row['variance'])==
              (sum(refs.values()),target['TargetUsd'],target['TargetId'],sum(refs.values())-target['TargetUsd']))
    moved={oid:r['AmountUsd'] for oid,r in opps.items() if oid not in reopened and r['DealState']=='Open'
           and r['AmountUsd']>1000000 and r['OriginalClose'][:7] in ('2026-07','2026-08','2026-09')
           and r['CurrentClose'][:7] in ('2026-10','2026-11','2026-12')}
    guard(moved=={k:r['amount'] for k,r in index(result['deals'],'id').items()})
    return dict(deals=len(moved),amount=sum(moved.values()),variance=sum(x['variance'] for x in rows.values()))
