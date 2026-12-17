"""Offline replay built from operator receipts. Exclude raw conversation identifiers."""
import json
from pathlib import Path
from stage6.cloud import guard

HERE=Path(__file__).resolve().parent


def read(path):
    return json.loads((HERE/path).read_text())


def build():
    r=read('results.json')
    agent=read('foundry.json')
    previous=read('../stage6/verification.json')
    guard(agent['readBack'] and agent['conversations']==2 and agent['version']=='1')
    guard(len(agent['calls'])==8 and all(c['status']=='completed' for c in agent['calls']))
    guard(r['liveFabric'] and r['simulation'] and len(r['audit'])==10)
    guard(agent['channelAudit']==r['partner']['channelAudit']==['Opportunity','Service Cloud'])
    guard(previous['A']['answersMatched']==2 and previous['B']['answersMatched']==1)
    guard(previous['agent']==agent['agent'])
    prior=read('../stage6/results.json')['turns']
    for x in r['renewals']:
        name=x['flags'][0]['name']
        guard(any(t['profile']==x['profile'] and name in t['answer'] and
                  f"${x['exposed']:,}" in t['answer'] for t in prior))
    r['tokens']=sum(x['inputTokens']+x['outputTokens'] for x in agent['calls'])
    r['answers']=agent['answers']
    r['previous']=[t['answer'] for t in prior if t['decision']=='synthetic']
    base=(HERE.parent/'stage6'/'template.html').read_text().split('</style>')[0]
    page=base.replace('Agent verification','Flow acceptance')+(HERE/'template.html').read_text()
    (HERE.parent/'Stage-7-Acceptance.html').write_text(page.replace('/*REPLAY*/',json.dumps(r).replace('<',r'\u003c')))


if __name__=='__main__':
    build()
