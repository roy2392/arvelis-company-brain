"""Read posted Azure charges and the overlapping Foundry account estimate."""
from .watch import cost
from ..cloud import call,ARM,ROOT,check,json
from datetime import datetime,timezone

def budget():
    groups=['rg-nuvei-caldova-pilot','networkwatcherrg']
    body=dict(type='ActualCost',timeframe='MonthToDate',dataset=dict(granularity='None',
        aggregation={'totalCost':dict(name='Cost',function='Sum')},grouping=[dict(type='Dimension',name='ResourceGroupName')]))
    r=call(ARM,ROOT+'/providers/Microsoft.CostManagement/query?api-version=2025-03-01',body,headers={'ClientType':'NuveiCaldovaPilot'})
    p=r['properties']
    check(not p.get('nextLink') and [x['name'] for x in p['columns']]==['Cost','ResourceGroupName','Currency'],'Incomplete Azure charges')
    totals={g.lower():v for v,g,c in p['rows'] if g and g.lower() in groups and c=='USD'}
    check(set(totals)==set(groups),'Missing posted charges')
    return dict(asOfUtc=datetime.now(timezone.utc).isoformat(),postedMonthToDateUSD=totals,
        estimatedModelUsageSinceDec13USD=cost(),pilotLimitUSD=50,
        note='Account-wide model estimate overlaps posted Azure charges. Reporting can lag. Neither figure is a final invoice or a per-job cost.')

if __name__=='__main__':print(json.dumps(budget(),indent=2))
