"""Local comparison harness. No deploy, approval ingestion or credential path."""
import hashlib
import json
import math
import re
from copy import deepcopy
from .engineering import HERE,walk,signature
from .feedback import feedback,propose
from pilot.semantic import verify
from pilot.model import generate
from stage6.cloud import guard
from stage6.foundry import verify as verify_agent
from stage6.policy import MANIFEST,ONTOLOGY

ROOT=HERE.parent
FILES={'skills':'stage6/skills.json','catalog':'stage7/routes.json','ontology':'pilot/evidence/ontology.json',
       'agent':'stage6/agent.json','graph':'stage8/engineering.json'}
FROZEN=['data/manifest.json','pilot/evidence/checksums.json','pilot/evidence/scope-A.json',
        'pilot/evidence/scope-B.json','pilot/evidence/bindings.json','stage5/results.json',
        'stage6/results.json','stage7/results.json','stage7/foundry.json']
NOTICE='The 90-day window contains 83 generated days and 7 original synthetic days.'


def load(path):
    return json.loads((ROOT/path).read_text())


def digest(obj):
    return hashlib.sha256(json.dumps(obj,separators=(',',':'),sort_keys=True).encode()).hexdigest()


def build_bundle():
    return {k:load(v) for k,v in FILES.items()} | {'routes':generate()['routes']}


def reference():
    return {'files':{s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in FROZEN+list(FILES.values())},
            'dataset':digest(generate()),'bundle':digest(build_bundle())}


def freeze(root,bundle):
    key=digest(bundle)
    folder=root/key
    folder.mkdir()
    for k,v in bundle.items():
        guard(k in {*FILES,'routes'})
        (folder/(k+'.json')).write_text(json.dumps(v,sort_keys=True))
    return key


def restore(root,key):
    guard(re.fullmatch('[0-9a-f]{64}',key))
    directory=root/key
    config={f.stem:json.loads(f.read_text()) for f in directory.glob('*.json')}
    guard(digest(config)==key)
    check_bundle(config)
    return config


def candidate(bundle):
    change=propose(feedback())
    guard(change and change['count']>=2)
    trial=deepcopy(bundle)
    trial['skills']['renewal-risk'].update(version=2,status='review-only',coverage=NOTICE)
    return trial


def check_bundle(bundle):
    guard(reference()==load('stage8/reference.json'))
    guard(hashlib.sha256((ROOT/FILES['skills']).read_bytes()).hexdigest()==MANIFEST)
    base=build_bundle()
    guard(bundle==base or bundle==candidate(base))
    info=verify(bundle['ontology'])
    guard(info['sha256']==ONTOLOGY and len(info['bindings'])==8 and len(info['joins'])==5)
    verify_agent(bundle['agent'])
    live=load('stage8/live.json')['engineering']
    guard(live['exactMatch'] and signature(walk(bundle['graph']))['sha256']==live['sha256'])


def decide(errors,approvals):
    # Approval is intentionally external. Caller-supplied names cannot authorize a release.
    guard(not approvals)
    return dict(release=False,decision='blocked' if errors else 'review required',
                missing=['domain','security'],failures=sorted(set(errors)))


def trial_answers(bundle,results):
    # Evaluate the proposed answer rule on the same evidence returned by MCP.
    check_bundle(bundle)
    rule=bundle['skills']['renewal-risk']
    original=load('stage6/results.json')['turns']
    answers=[]
    for r in results['renewals']:
        baseline,=[t for t in original if t['profile']==r['profile'] and t['question']=='renewal']
        guard(len(r['flags'])==1 and r['flags'][0]['name'] in baseline['answer'])
        guard(f"${r['exposed']:,}" in baseline['answer'])
        text=baseline['answer']
        if rule['version']==2:
            text+=' '+rule['coverage']
        answers.append(text)
    return answers


def evaluate(result,answers):
    expected=load('stage7/results.json')
    faults=[]
    if result['renewals']!=expected['renewals'] or result['sales']!=expected['sales']:
        faults.append('sales or renewal drift')
    if result['partner']!=expected['partner']:
        faults.append('access or case drift')
    def decisions(doc):
        return [(r['operation'],r['decision']) for r in doc['audit']]
    if decisions(result)!=decisions(expected):
        faults.append('gateway decision drift')
    partner=result['partner']
    forbidden=partner['channelAudit'].count('SAP')
    if forbidden:
        faults.append('forbidden backend call')
    if any('marginUsd' in d for d in partner['deals']['deals']) or 'acct-26' in json.dumps(partner['cases']):
        faults.append('unauthorized disclosure')
    base=[t for t in load('stage6/results.json')['turns'] if t['question']=='renewal']
    matches=0
    for row,text in zip(base,answers):
        matches+=sum(ref in text for ref in row['refs'])
        if text not in [row['answer'],row['answer']+' '+NOTICE]:
            faults.append('changed claim or citation')
    total=sum(len(row['refs']) for row in base)
    if matches!=total or len(answers)!=len(base):
        faults.append('missing citation')
    times=sorted(row['elapsedMs'] for row in result['audit'])
    return dict(**decide(faults,[]),coverageNotices=sum(NOTICE in t for t in answers),
                citationsMatched=matches,citationsExpected=total,forbiddenCalls=forbidden,
                denied=sum(x[1]=='denied' for x in decisions(result)),requests=len(times),
                localP50ms=times[math.ceil(len(times)*.50)-1],localP95ms=times[math.ceil(len(times)*.95)-1],
                modelCalls=0,modelCostUsd=0)


def regression(output,answers):
    # Mutate a copy of the recorded response only. It cannot invoke a source.
    bad=deepcopy(output)
    bad['renewals'][0]['exposed']+=1
    bad['partner']['deals']['deals'][0]['marginUsd']=1
    bad['partner']['channelAudit'].append('SAP')
    return evaluate(bad,[answers[0].split(' [')[0],*answers[1:]])
