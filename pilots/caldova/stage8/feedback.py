"""Offline batch. Only a fixed event taxonomy is allowed. No free-text fields."""
import hashlib
import json
import re
from collections import defaultdict
from .engineering import HERE

KEYS=('skill','tool','term','version','code')
ALLOWED={('renewal-risk','my_emea_renewals','usage',1,'coverage-omitted'),
         ('pipeline-slippage','q3_sales_review','slipped',1,'evidence-conflict')}


def feedback():
    """Generate test events from actual synthetic first-answer coverage omissions."""
    recorded=json.loads((HERE.parent/'stage6/results.json').read_text())
    rows=[]
    for n,t in enumerate(recorded['turns']):
        if t['question']=='renewal' and '83' not in t['answer'] and 'backfill' not in t['answer']:
            key=hashlib.sha256(f"capture-{recorded['checkedAt']}-{n}".encode()).hexdigest()
            rows.append(dict(event=key,skill=t['skill'],tool=t['tool'],term='usage',version=1,code='coverage-omitted'))
    return rows


def group(rows,seen=frozenset()):
    buckets=defaultdict(set)
    events={}
    for row in rows:
        if (type(row)!=dict or set(row)!=set(KEYS)|{'event'} or type(row['version'])!=int
                or any(type(row[k])!=str for k in row if k!='version')
                or not re.fullmatch('[0-9a-f]{64}',row['event'])):
            raise ValueError('Unrecognized feedback format')
        key=tuple(row[k] for k in KEYS)
        event=row['event']
        if key not in ALLOWED or events.setdefault(event,key)!=key:
            raise ValueError('Unrecognized or conflicting feedback category')
        if event not in seen:
            buckets[key].add(event)
    return {key:len(ids) for key,ids in buckets.items()}


def propose(rows,seen=frozenset()):
    groups=group(rows,seen)
    key=('renewal-risk','my_emea_renewals','usage',1,'coverage-omitted')
    if groups.get(key,0)<2:
        return None
    return proposal_for(key,groups[key])


def proposal_for(key,count):
    return dict(zip(KEYS,key),count=count,status='review-only',scenario='Flow 1',
                change='Include generated and original day counts in the first renewal answer.',
                expected='Readers can see the evidence window without a follow-up.',
                rollback='Restore the prior release bundle and renewal-risk v1.')


def batch(events,ledger):
    """Process one sanitized batch. Keep only event digests and counts in the local ledger."""
    import sqlite3
    from contextlib import closing
    if not events:
        return None
    group(events)
    with closing(sqlite3.connect(ledger)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS seen (event TEXT PRIMARY KEY, category TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS proposals (fingerprint TEXT PRIMARY KEY, summary TEXT NOT NULL)')
        changed=False
        for row in events:
            category=json.dumps([row[k] for k in KEYS])
            args=(row['event'],category)
            if db.execute('INSERT OR IGNORE INTO seen VALUES (?,?)',args).rowcount:
                changed=True
            elif db.execute('SELECT category FROM seen WHERE event=?',(row['event'],)).fetchone()[0]!=category:
                raise ValueError('Conflicting replay')
        if not changed:
            return None
        key=('renewal-risk','my_emea_renewals','usage',1,'coverage-omitted')
        category=json.dumps(key)
        count=db.execute('SELECT count(*) FROM seen WHERE category=?',(category,)).fetchone()[0]
        if count<2:
            return None
        recommendation=proposal_for(key,count)
        fingerprint=hashlib.sha256(category.encode()).hexdigest()
        if db.execute('INSERT OR IGNORE INTO proposals VALUES (?,?)',
                      (fingerprint,json.dumps(recommendation))).rowcount:
            return recommendation
    return None


if __name__=='__main__':
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser()
    parser.add_argument('--ledger',type=Path,required=True)
    parser.add_argument('--input',type=Path)
    args=parser.parse_args()
    rows=json.loads(args.input.read_text()) if args.input else feedback()
    if type(rows)!=list or len(rows)>10000:
        raise ValueError('Expected at most 10000 feedback events')
    proposal=batch(rows,args.ledger)
    if proposal:
        print(json.dumps(proposal,indent=2))
