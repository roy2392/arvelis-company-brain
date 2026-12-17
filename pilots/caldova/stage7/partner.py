"""Flow 3 uses real pilot opportunity IDs and strictly local test attributes."""
import time
from concurrent.futures import ThreadPoolExecutor
from pilot.answer import get_scope,read_table
from pilot.model import generate
from pilot.semantic import check_model
from stage6.policy import ONTOLOGY
from stage6.cloud import guard

TEST_POLICY=object()  # simulation-only capability, never accepted from MCP input
LINKS=[('opp-acct-'+i,'acme') for i in ('19','26','134','278')]+[('opp-acct-376','acme-group')]


def fixture(key,account,owner,priority='P1',state='Open'):
    return dict(id=key,account='acct-'+account,owner=owner,priority=priority,state=state,source='#'+key)


CASES=[
    fixture('case-01','19','Support East'),
    fixture('case-02','19','Incident Desk',state='Working'),
    fixture('case-03','26','Support West'),
    fixture('case-04','134','Support East',priority='High'),
    fixture('case-05','134','Support West',state='Closed'),
    fixture('case-06','278','Incident Desk'),
    fixture('case-07','376','Support East'),
]


def select_accounts(scope,accounts):
    keys={row['RecordKey'] for row in scope if row['Kind']=='account' and
          row['SourceSystem']=='Salesforce' and row['TargetField']=='AccountId'}
    expected={r['AccountId'] for r in accounts if r['OwnerId']=='B' and r['Region']=='EMEA'}
    guard(keys<=expected)
    return keys


class Partner:
    def __init__(self,live=False):
        self.live=live
        self.links=LINKS
        self.cases=CASES
        self.now=time.monotonic
        self.threads={}
        self.revoked=set()
        self.calls=[]

    def scope(self):
        rows=get_scope('B',self.live)
        guard(any(r['Kind']=='route' and r['RecordKey']=='my accounts' and
                  r['TargetField']=='accounts.AccountId' and r['SourceSystem']=='Salesforce' for r in rows))
        return select_accounts(rows,generate()['accounts'])-self.revoked

    def opportunities(self):
        self.calls.append('Opportunity')
        model=check_model(self.live)
        guard(model['sha256']==ONTOLOGY)
        t=generate()
        if self.live:
            names=[model['bindings'][x] for x in ('CustomerAccount','Opportunity')]
            with ThreadPoolExecutor(2) as pool:
                for name,rows in zip(names,pool.map(read_table,names)):
                    guard(rows==t[name])
                    t[name]=rows
        return t['accounts'],t['opportunities']

    def start(self,key,persona):
        if persona!='B':
            return {'status':'denied'}
        self.threads.pop((key,persona),None)
        allowed=self.scope()
        if not allowed:
            return {'status':'denied'}
        accounts,opps=self.opportunities()
        names={a['AccountId']:a['AccountName'] for a in accounts}
        partners=dict(self.links)
        guard(len(partners)==len(set(self.links)))
        deals={}
        for o in opps:
            oid,aid=o['OpportunityId'],o['AccountId']
            if (aid in allowed and partners.get(oid)=='acme' and
                    '2026-07-01'<=o['CurrentClose']<'2027-01-01'):
                deal=dict(id=oid,account=aid,name=names[aid],valueUsd=o['AmountUsd'],close=o['CurrentClose'])
                guard(oid not in deals or deals[oid]==deal)
                deals[oid]=deal
        guard(self.scope()==allowed)
        keys=frozenset(d['account'] for d in deals.values())
        if not keys:
            return {'status':'denied'}
        self.threads[key,persona]=(keys,self.now()+600)
        return dict(status='synthetic',deals=list(deals.values()),margin='denied',
                    explanation='Deal values are visible. Margin requires Finance access.')

    def service(self,keys):
        self.calls.append('Service Cloud')
        return [c.copy() for c in self.cases if c['account'] in keys and
                c['priority']=='P1' and c['state'] in ('Open','Working')]

    def follow(self,key,persona,policy=None):
        ctx=self.threads.pop((key,persona),None)
        if persona!='B' or not ctx or self.now()>=ctx[1]:
            return {'status':'denied'}
        if policy is not TEST_POLICY:
            return dict(status='unavailable',reason='No approved Service Cloud P1 and open-state definition.')
        permitted=ctx[0] & self.scope()
        if not permitted:
            return {'status':'denied'}
        cases=self.service(permitted)
        guard(len({c['id'] for c in cases})==len(cases))
        guard(all(c['owner'] and c['source']=='#'+c['id'] and c['account'] in permitted
                  and c['priority']=='P1' and c['state'] in ('Open','Working') for c in cases))
        guard(self.now()<ctx[1] and permitted<=self.scope())
        return dict(status='synthetic',cases=cases,accounts=len({r['account'] for r in cases}),
                    count=len(cases),permitted=len(permitted),excluded=len(ctx[0]-permitted))

    def finance_control(self):
        """Independent mock ERP positive control. Never registered as a gateway tool."""
        self.calls.append('SAP')
        return [dict(id=k,marginUsd=v) for k,v in zip(('opp-acct-19','opp-acct-26','opp-acct-134','opp-acct-278'),
                                                       (9000,18000,21000,14000))]
