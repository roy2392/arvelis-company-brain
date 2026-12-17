"""Build a sanitized side-by-side result from the frozen paired transcripts."""
from .experiment import STATE,LAB,SKILL,CASES,fixture,passed,check,HERE,json
from .candidate import candidate
from ..cloud import TENANT
from .watch import cost
from datetime import datetime,timezone

def allow_reference_label(answer,expected):
    # Secondary diagnostic only. Always retain the original score.
    if expected:
        ref,url=expected['reference'],expected['url']
        answer=answer.replace(f'[{ref}]({url})', f'[Note]({url})')
    return passed(answer,expected)

def outcome(r,case):
    check(r['skillLoads']>0,'Missing skill invocation')
    check(r['case']==case and r['heldOut'] and r['prompt']==fixture(case,True)[0],'Unexpected test input')
    check(r['passed']==passed(r['answer'],fixture(case,True)[1]),'Result drift')
    return {k:r[k] for k in ('answer','passed','skillLoads','usage')} | {
        'seconds':r['end']-r['start'],
        'allowReferenceLabel':allow_reference_label(r['answer'],fixture(case,True)[1])}

def comparison():
    j,c=candidate()
    check(j['status']=='succeeded','Job not successful')
    original=LAB
    updated=LAB+'-after'
    results=[]
    cutoff=j['optimization_configuration']['context'][0]['trace_window']['end_time']
    if isinstance(cutoff,str):
        cutoff=datetime.fromisoformat(cutoff).timestamp()
    sessions=set()
    for case in CASES:
        pair=[json.loads((STATE/(name+'-held-'+case+'.json')).read_text()) for name in (original,updated)]
        for row,agent in zip(pair,(original,updated)):
            check(row['agent']==agent and row['conversation'] not in sessions and row['start']>=cutoff,'Contaminated test')
            sessions.add(row['conversation'])
        results.append(dict(case=case,prompt=pair[0]['prompt'],before=outcome(pair[0],case),after=outcome(pair[1],case)))
    base='https://ai.azure.com/nextgen/r/ObuLA8Q9TnuO8Ci5V2GMfg,NetworkWatcherRG,,zalta-project-caldova42-resource,nuvei-caldova-pilot/build/agents/'
    tid='?tid='+TENANT
    record=dict(checkedUtc=datetime.now(timezone.utc).isoformat(),project='nuvei-caldova-pilot',jobId=j['id'],
        status=j['status'],type=c['output']['type'],candidate=c['candidate_id'],skillResults=c['output']['skill_results'],
        learningSteps=[{'step':s['name'],'status':s['status'],'details':s.get('step_details')} for s in c['execution_summary']['steps']],
        optimizerTokens=j['result']['token_usage'],estimatedAccountModelUsageUSD=cost(),
        urls=dict(before=base+LAB+'/build'+tid,after=base+updated+'/build'+tid,job=base+LAB+'/optimization/'+j['id']+tid),
        comparisonMethod='Independent exact evidence and abstention checks on real Copilot Harness outputs with simulated Work IQ records. One pair per case. No seller access.',
        score={k:sum(int(r[k]['passed']) for r in results) for k in ('before','after')},
        secondaryCheck='Added after inspection. Allow the correct reference to repeat as its own citation label. Keep denial checks identical.',
        secondaryScore={k:sum(int(r[k]['allowReferenceLabel']) for r in results) for k in ('before','after')},
        cases=results)
    print(record['score'],record['secondaryScore'])
    return record

if __name__=='__main__':
    record=comparison()
    with (HERE/'dreaming'/'comparison.json').open('x') as f:json.dump(record,f,indent=2,ensure_ascii=False)
