"""Render the checked receipts. No transcript, identifiers or credentials are embedded."""
import json
from .cloud import HERE,QUESTIONS,guard
from .verify import verify_traces
from .foundry import verify


def read(name):
    return json.loads((HERE/name).read_text())


def build():
    data=read('results.json')
    verify_traces(data,read('traces.json'))
    proof=read('verification.json')
    verify(read('agent.json'))
    guard(proof['distinctConversations'] and proof['auditMatched'] and
          proof['A']['answersMatched']==2 and proof['B']['answersMatched']==1)
    calls=iter(data['modelCalls'])
    rows=[]
    for item,record in zip(data['turns'],data['audit']):
        pair=[next(calls),next(calls)] if item['decision']=='synthetic' else []
        rows.append(dict(**item,prompt=QUESTIONS[item['question']],ms=record['elapsedMs'],calls=pair))
    payload={'rows':rows,'ontology':data['ontology'],'manifest':data['manifest']}
    html=(HERE/'template.html').read_text().replace('/*REPLAY*/',json.dumps(payload).replace('<',r'\u003c'))
    (HERE.parent/'Foundry-Pilot.html').write_text(html)


if __name__=='__main__':
    build()
