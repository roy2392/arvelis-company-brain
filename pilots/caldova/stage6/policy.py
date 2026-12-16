"""Constrain the model to an application-owned question catalog and reviewed evidence."""
import hashlib
import json
from .cloud import guard,HERE
from pilot.semantic import check_model

MANIFEST='984574fb9ef5600eaca30e335551d0fdf19a2f0a34853d74d52bd7b4f1ec3397'
ONTOLOGY='58c33d1a43f05f46742517b36d0ae0ae7cb035392bf5acd0d2d96756fb1de7be'
ROUTES={'renewal':'renewal-risk','support':'renewal-risk','sales':'bookings',
        'slips':'pipeline-slippage','margin':'partner-performance'}


def unique(items):
    obj=dict(items)
    guard(len(obj)==len(items))
    return obj


def plan(question,arguments):
    guard(isinstance(arguments,str) and len(arguments)<=128 and question in ROUTES)
    skill=ROUTES[question]
    guard(json.loads(arguments,object_pairs_hook=unique)=={'skill':skill})
    raw=(HERE/'skills.json').read_bytes()
    guard(hashlib.sha256(raw).hexdigest()==MANIFEST)
    rule=json.loads(raw)[skill]
    guard(rule['version']==1 and rule['status']==('denial-only' if question=='margin' else 'approved'))
    return skill,rule


def resolve(rule):
    if rule['status']=='denial-only':
        return
    model=check_model()
    guard(model['sha256']==ONTOLOGY)
    from pilot.model import ROUTES as CATALOG
    guard(set(rule['terms'])<={term for term,*_ in CATALOG})


def cited(question,persona,data):
    guard(data.get('simulation') is True)
    if data['status']=='denied':
        guard(data=={'status':'denied','simulation':True})
        return 'Access denied.',[]
    guard(data['status']=='synthetic' and data['definitionHash']==ONTOLOGY)
    # Pin every returned business field to the pre-reviewed synthetic snapshot.
    if question in ('renewal','support'):
        saved=json.loads((HERE.parent/'pilot'/'evidence'/f'answer-{persona}.json').read_text())
        for row in saved['rows']:
            series=row.pop('active')
            row['firstUsers'],row['lastUsers']=series[0],series[-1]
        saved.pop('dates')
        saved.pop('readMode')
        guard({k:v for k,v in data.items() if k!='readMode'}==saved)
        flags=[r for r in data['rows'] if r['declining']]
        guard(len(flags)==1 and data['exposed']==flags[0]['arr'])
        r=flags[0]
        refs=[c['ContractId'] for c in r['contracts']]+r['usageKeys']
        text=f"Synthetic Q1 2027 EMEA exposure for {r['name']} is ${r['arr']:,} ARR."
        if question=='support':
            text+=f" Active users fell from {r['firstUsers']} on 7 Aug to {r['lastUsers']} on 4 Nov 2026. The first 83 days are simulated backfill."
        return text+' ['+', '.join(refs)+']',refs
    guard(persona=='A' and question in ('sales','slips'))
    saved=json.loads((HERE.parent/'stage5'/'results.json').read_text())['review']
    guard(dict(data,readMode=saved['readMode'])==saved)
    lines=[]
    refs=[]
    if question=='sales':
        for r in data['regions']:
            keys=[r['targetId']]+[b['id'] for b in r['records']]
            lines.append(f"{r['region']} booked ${r['booked']:,} against ${r['target']:,} [{', '.join(keys)}]")
            refs.extend(keys)
    else:
        for r in data['deals']:
            e=r['evidence']
            keys=[r['id']]+[c['id'] for c in e['citations']]
            reason=e['reason'] or e['state']+' evidence'
            lines.append(f"{r['account']} (${r['amount']:,}) — {reason} [{', '.join(keys)}]")
            refs.extend(keys)
    return 'Synthetic Q3 2026 review. '+' '.join(lines),refs
