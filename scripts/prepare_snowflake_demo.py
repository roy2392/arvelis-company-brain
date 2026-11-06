import csv,json,hashlib,datetime
from pathlib import Path
import argparse
from fabric_api import ROOT
parser=argparse.ArgumentParser(description='Rebuild the deterministic synthetic Snowflake scenario locally.')
parser.add_argument('--output', type=Path, default=ROOT/'work/generated-snowflake')
args=parser.parse_args()
out=args.output;out.mkdir(parents=True,exist_ok=True)
d=json.loads((ROOT/'evidence/2026-11-01/product-priorities-independent-verification.json').read_text())
customers=sorted({(r['AccountId'],r['Customer']) for r in d['detail']})
scenario='ARVELIS_SYNTHETIC_RETENTION_20261104_V1';stamp='2026-11-04 00:00:00';today=datetime.date(2026,11,4)
def common(r):return {**r,'IS_SYNTHETIC':True,'SCENARIO_ID':scenario,'SNAPSHOT_AT':stamp}
features=[('SSO','Enterprise access and SSO'),('RECON','Reconciliation and reporting'),('KYC','KYC and identity checks'),('LEDGER','Ledger and statements'),('MERCHANT','Merchant experience'),('ACH','ACH batch processing'),('DISPUTES','Disputes and chargebacks'),('PAYOUT','Payout scheduling')]
feature_rows=[common({'FEATURE_ID':'demo-feature-'+k.lower(),'FEATURE_NAME':n,'STATUS':'Proposed','ESTIMATED_ENGINEER_DAYS':5+i*3,'ESTIMATE_BASIS':'Synthetic planning assumption'}) for i,(k,n) in enumerate(features)]
contracts=[];health=[];signals=[];links=[];demand=[]
for i,(aid,name) in enumerate(customers):
 arr=24000+(i%7)*18000;renew=today+datetime.timedelta(days=[14,30,60,90,180][i%5]);drop=i%4==0
 contracts.append(common({'CONTRACT_ID':'demo-contract-'+aid,'ACCOUNT_ID':aid,'ACCOUNT_NAME':name,'ARR_USD':arr,'CURRENCY':'USD','START_DATE':str(today-datetime.timedelta(days=365)),'RENEWAL_DATE':str(renew),'CONTRACT_STATUS':'Active','SOURCE_SYSTEM':'SyntheticSnowflakeDemo'}))
 for day in range(7):
  date=today-datetime.timedelta(days=6-day);base=70+i*2;use=base-day*7 if drop else base+day*2
  health.append(common({'HEALTH_ID':f'demo-health-{aid}-{date}','ACCOUNT_ID':aid,'OBSERVATION_DATE':str(date),'ACTIVE_USERS':use,'LICENSED_USERS':base+50,'SUCCESSFUL_TRANSACTIONS':use*120,'FAILED_TRANSACTIONS':(day+1)*15 if drop else 4,'CSAT_SCORE':2 if drop else 4,'HEALTH_SCORE':max(20,80-day*8) if drop else 85,'HEALTH_SCORE_METHOD':'Illustrative seeded score; not a validated prediction'}))
 signals.append(common({'SIGNAL_ID':'demo-signal-'+aid,'ACCOUNT_ID':aid,'SIGNAL_DATE':str(today),'SIGNAL_TYPE':'RenewalConcern' if drop else 'FeatureRequest','DEMO_RISK_TIER':'High' if drop else 'Review','EVIDENCE_TEXT':('Synthetic scenario: customer asks for a resolution before the next renewal.' if drop else 'Synthetic scenario: customer requests product improvements; no cancellation intent assumed.'),'EVIDENCE_SOURCE':'Authored synthetic scenario','IS_EXPLICIT_NONRENEWAL':False}))
issue_to_feature={}
for r in d['detail']:
 text=r['Title'].lower()
 if any(x in text for x in ['sso','api key','two-factor']):k='SSO'
 elif 'reconciliation' in text:k='RECON'
 elif 'kyc' in text:k='KYC'
 elif any(x in text for x in ['ledger','statement','invoice']):k='LEDGER'
 elif 'ach' in text:k='ACH'
 elif 'chargeback' in text:k='DISPUTES'
 elif 'payout' in text:k='PAYOUT'
 else:k='MERCHANT'
 fid='demo-feature-'+k.lower();issue_to_feature[r['IssueKey']]=fid
for issue,fid in sorted(issue_to_feature.items()):
 r=next(r for r in d['detail'] if r['IssueKey']==issue)
 links.append(common({'LINK_ID':'demo-feature-link-'+issue,'ISSUE_KEY':issue,'FEATURE_ID':fid,'MAPPING_BASIS':'Synthetic scenario mapping; not an observed Jira epic relationship'}))
 demand.append(common({'DEMAND_ID':'demo-demand-'+issue,'ACCOUNT_ID':r['AccountId'],'FEATURE_ID':fid,'ISSUE_KEY':issue,'REQUESTED_DATE':str(today),'REQUEST_PRIORITY':'High' if r['CaseStatus']!='Closed' else 'Medium','EVIDENCE_SOURCE':'Synthetic planning scenario based on existing issue identifiers'}))
tables={'CUSTOMER_CONTRACTS':contracts,'CUSTOMER_HEALTH_DAILY':health,'RETENTION_SIGNALS':signals,'PRODUCT_FEATURES':feature_rows,'ISSUE_FEATURE_LINKS':links,'FEATURE_DEMAND':demand}
keys={'CUSTOMER_CONTRACTS':'CONTRACT_ID','CUSTOMER_HEALTH_DAILY':'HEALTH_ID','RETENTION_SIGNALS':'SIGNAL_ID','PRODUCT_FEATURES':'FEATURE_ID','ISSUE_FEATURE_LINKS':'LINK_ID','FEATURE_DEMAND':'DEMAND_ID'}
def typ(k,v):
 if isinstance(v,bool):return 'BOOLEAN'
 if isinstance(v,int):return 'NUMBER(18,0)'
 if k=='SNAPSHOT_AT':return 'TIMESTAMP_NTZ'
 if k.endswith('_DATE'):return 'DATE'
 return 'VARCHAR'
def lit(v):
 if isinstance(v,bool):return 'TRUE' if v else 'FALSE'
 if isinstance(v,int):return str(v)
 return "'"+str(v).replace("'","''")+"'"
sql=['-- Synthetic demo only. Run in a Snowflake worksheet with an authorized role and existing warehouse.','-- Isolated schema; INSERT-only MERGE makes repeat runs idempotent. No source tables are replaced.','CREATE DATABASE IF NOT EXISTS ARVELIS_FABRIC_DEMO;','CREATE SCHEMA IF NOT EXISTS ARVELIS_FABRIC_DEMO.V20261104;','USE SCHEMA ARVELIS_FABRIC_DEMO.V20261104;']
for name,rs in tables.items():
 cols=list(rs[0]);assert len({r[keys[name]] for r in rs})==len(rs)
 with (out/(name+'.csv')).open('w',newline='') as f:w=csv.DictWriter(f,cols);w.writeheader();w.writerows(rs)
 sql.append('CREATE TABLE IF NOT EXISTS '+name+' (\n  '+',\n  '.join(k+' '+typ(k,rs[0][k]) for k in cols)+',\n  PRIMARY KEY ('+keys[name]+')\n);')
 vals=',\n  '.join('('+','.join(lit(r[k]) for k in cols)+')' for r in rs)
 selects=', '.join(f'column{i+1}::{typ(k,rs[0][k])} AS {k}' for i,k in enumerate(cols))
 sql.append(f'MERGE INTO {name} t USING (SELECT {selects} FROM VALUES\n  {vals}\n) s ON t.{keys[name]}=s.{keys[name]} WHEN NOT MATCHED THEN INSERT ({", ".join(cols)}) VALUES ({", ".join("s."+k for k in cols)});')
 sql.append(f"SELECT '{name}' AS TABLE_NAME, COUNT(*) AS ROW_COUNT, COUNT_IF(NOT IS_SYNTHETIC) AS UNLABELED_ROWS FROM {name};")
(out/'01-create-and-seed-snowflake.sql').write_text('\n\n'.join(sql)+'\n')
# Cross-table validation against the existing Arvelis snapshot.
aids={a for a,n in customers};fids={r['FEATURE_ID'] for r in feature_rows};issues={r['IssueKey'] for r in d['detail']}
assert all(r['ACCOUNT_ID'] in aids for name in ['CUSTOMER_CONTRACTS','CUSTOMER_HEALTH_DAILY','RETENTION_SIGNALS','FEATURE_DEMAND'] for r in tables[name])
assert all(r['FEATURE_ID'] in fids and r['ISSUE_KEY'] in issues for name in ['ISSUE_FEATURE_LINKS','FEATURE_DEMAND'] for r in tables[name])
assert all(r['IS_SYNTHETIC'] for rs in tables.values() for r in rs)
manifest={'scenarioId':scenario,'createdForDate':str(today),'status':'Prepared locally; not yet executed in Snowflake or ingested from Snowflake','database':'ARVELIS_FABRIC_DEMO','schema':'V20261104','rows':{k:len(v) for k,v in tables.items()},'totalRows':sum(map(len,tables.values())),'accountCount':len(aids),'jiraIssueCount':len(issues),'validation':{'primaryKeysUnique':True,'accountReferencesResolve':True,'featureReferencesResolve':True,'jiraReferencesResolve':True,'allRowsLabeledSynthetic':True},'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob('*.csv')}}
(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest,indent=2))
