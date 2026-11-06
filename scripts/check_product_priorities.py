from fabric_api import ROOT
import json,os
from pathlib import Path
from collections import Counter,defaultdict
from deltalake import DeltaTable
base=Path('data/engineering')
def rows(n):return DeltaTable(str(base/n)).to_pyarrow_table().to_pylist()
a={r['AccountId']:r for r in rows('customer_accounts')};cases=rows('support_cases');c={r['CaseId']:r for r in cases};j={r['IssueKey']:r for r in rows('jira_issues')};es=rows('epics');p=rows('pull_requests');co=rows('commits')
print('Epic columns',list(es[0]),flush=True)
e={r.get('EpicKey',r.get('IssueKey')):r for r in es}
prs=defaultdict(list);com=defaultdict(set)
for r in p:prs[r['JiraIssueKey']].append(r['PullRequestId'])
for r in co:com[r['JiraIssueKey']].add(r.get('CommitSha',r.get('Sha')))
detail=[]
for link in rows('case_issues'):
 issue=j[link['IssueKey']];case=c[link['CaseId']];account=a[case['AccountId']]
 if issue['StatusGroup']=='Closed':continue
 detail.append({'Customer':account['AccountName'],'AccountId':account['AccountId'],'Tier':account['Tier'],'CaseId':case['CaseId'],'CasePriority':case['Priority'],'CaseStatus':case['Status'],'CaseEscalated':case['IsEscalated'],'CaseSubject':case['Subject'],'CaseDescription':case['Description'],'IssueKey':issue['IssueKey'],'Title':issue['Title'],'IssueType':issue['IssueType'],'JiraPriority':issue['Priority'],'JiraStatus':issue['Status'],'EpicKey':issue['EpicKey'],'ParentKey':issue['ParentKey'],'PRs':prs[issue['IssueKey']],'Commits':len(com[issue['IssueKey']])})
groups=defaultdict(list)
for r in detail:
 if r['EpicKey'] and r['EpicKey'] in e: groups[r['EpicKey']].append(r)
epic_summary=[{'EpicKey':k,'Title':e[k].get('Title'),'Customers':sorted({r['Customer'] for r in rs}),'Issues':sorted({r['IssueKey'] for r in rs})} for k,rs in groups.items()]
epic_summary.sort(key=lambda r:(-len(r['Customers']),-len(r['Issues']),r['EpicKey']))
counts={'detailRows':len(detail),'jiraPriorities':dict(Counter(r['JiraPriority'] for r in detail)),'casePriorities':dict(Counter(r['CasePriority'] for r in detail)),'caseStatuses':dict(Counter(r['CaseStatus'] for r in detail)),'issueTypes':dict(Counter(r['IssueType'] for r in detail)),'epicLinkedIssues':len({r['IssueKey'] for r in detail if r['EpicKey'] in e}),'epicCount':len(epic_summary)}
allcases={aid:{'totalCases':len(rs),'statuses':dict(Counter(r['Status'] for r in rs)),'priorities':dict(Counter(r['Priority'] for r in rs))} for aid,rs in ((aid,[r for r in cases if r['AccountId']==aid]) for aid in {r['AccountId'] for r in detail})}
Path('outputs/product-priorities-independent-verification.json').write_text(json.dumps({'counts':counts,'detail':detail,'epics':epic_summary,'allCasesForAffectedCustomers':allcases},indent=2,default=str)+'\n')
print(json.dumps({'counts':counts,'epics':epic_summary,'issueFacts':[{k:r[k] for k in ['Customer','CaseId','CasePriority','CaseStatus','CaseEscalated','IssueKey','Title','IssueType','JiraPriority','JiraStatus','EpicKey']} for r in detail]},indent=2),flush=True)
