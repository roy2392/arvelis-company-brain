import json, pathlib, datetime, collections
import pyarrow as pa
from deltalake import write_deltalake
from github_setup import kql, rows

OUT=pathlib.Path('work/arvelis-tables'); OUT.mkdir(exist_ok=True)
q="""JiraIssues
| extend UpdatedAt=todatetime(fields['updated'])
| summarize arg_max(UpdatedAt, *) by ['key']
| project IssueId=id, IssueKey=['key'], Title=tostring(fields['summary']),
    ProjectKey=tostring(fields['project']['key']), ProjectName=tostring(fields['project']['name']),
    IssueType=tostring(fields['issuetype']['name']), Status=tostring(fields['status']['name']),
    StatusGroup=iff(tostring(fields['status']['statusCategory']['key'])=='done','Closed','Open'),
    Priority=tostring(fields['priority']['name']), ParentKey=tostring(fields['parent']['key']),
    ParentType=tostring(fields['parent']['fields']['issuetype']['name']),
    CreatedAt=tostring(fields['created']), UpdatedAt=tostring(UpdatedAt),
    ResolvedAt=tostring(fields['resolutiondate']), Description=tostring(fields['description']),
    FixVersions=fields['fixVersions'], SourceUrl=self
"""
jira=rows(kql(q));keys={r['IssueKey'] for r in jira};ids={r['IssueId']:r['IssueKey'] for r in jira}
tables={};projects={};releases={};release_links=[]
for r in jira:
    projects[r['ProjectKey']]={'ProjectKey':r['ProjectKey'],'ProjectName':r['ProjectName'],'SourceSystem':'EraJira'}
    for v in r.pop('FixVersions') or []:
        rid=r['ProjectKey']+':'+str(v['id'])
        releases[rid]={'ReleaseId':rid,'ProjectKey':r['ProjectKey'],'ReleaseName':v['name'],
            'IsReleased':bool(v.get('released',False)),'IsArchived':bool(v.get('archived',False)),
            'ReleaseDate':v.get('releaseDate') or '', 'Description':v.get('description') or ''}
        release_links.append({'IssueKey':r['IssueKey'],'ReleaseId':rid})
    r['EpicKey']=r['ParentKey'] if r['ParentType']=='Epic' and r['ParentKey'] in keys else ''
    r['SourceSystem']='EraJira'
tables['projects']=list(projects.values());tables['jira_issues']=jira
tables['epics']=[dict(r, EpicKey=r['IssueKey']) for r in jira if r['IssueType']=='Epic']
tables['releases']=list(releases.values());tables['issue_releases']=release_links
for table,source in [('repositories','GitHubRepositories'),('pull_requests','GitHubPullRequests'),('commits','GitHubCommits')]:
    rr=rows(kql(source));tables[table]=rr
    for r in rr:
        if table!='repositories':r['ProjectKey']=r['JiraIssueKey'].rsplit('-',1)[0]
        for k,v in list(r.items()):
            if v is None:r[k]=''
accounts=json.load(open('work/brain_account.json'));cases=json.load(open('work/brain_case.json'))
account_rows=[]
for row in accounts:
    p=json.loads(row['payload_json'])
    account_rows.append({'AccountId':p['Id'],'AccountName':p['Name'],'Industry':p.get('Industry') or '',
        'Tier':p.get('Tier__c') or '', 'Employees':int(p.get('NumberOfEmployees') or 0),
        'AnnualRevenue':float(p.get('AnnualRevenue') or 0),'SourceSystem':'EraSalesforce',
        'SourceUrl':row.get('source_url') or '', 'SnapshotAt':row['collected_at']})
tables['customer_accounts']=account_rows
case_rows=[];case_links=[];all_case_refs=0;unmatched=[]
for row in cases:
    p=json.loads(row['payload_json']); ref=str(p.get('Jira_Issue_Id__c') or '')
    issuekey=ref if ref in keys else ids.get(ref,'')
    if ref:all_case_refs+=1
    if ref and not issuekey:unmatched.append(ref)
    case_rows.append({'CaseId':p['Id'],'AccountId':p.get('AccountId') or '',
        'Subject':p.get('Subject') or '', 'Status':p.get('Status') or '',
        'Priority':p.get('Priority') or '', 'IsEscalated':bool(p.get('IsEscalated',False)),
        'JiraIssueKey':issuekey,'SourceJiraReference':ref,
        'CreatedAt':p.get('CreatedDate') or '', 'UpdatedAt':p.get('LastModifiedDate') or '',
        'Description':p.get('Description') or '', 'SourceSystem':'EraSalesforce',
        'SourceUrl':row.get('source_url') or '', 'SnapshotAt':row['collected_at']})
    if issuekey:case_links.append({'CaseId':p['Id'],'IssueKey':issuekey,'LinkEvidence':'Salesforce Jira_Issue_Id__c'})
tables['support_cases']=case_rows;tables['case_issues']=case_links
manifest={}
for name,rr in tables.items():
    if not rr:continue
    # Preserve source strings and booleans; empty strings denote unavailable values.
    a=pa.Table.from_pylist(rr)
    path=OUT/name
    if path.exists():raise RuntimeError('Refusing overwrite of prepared table '+name)
    write_deltalake(str(path),a,mode='error')
    manifest[name]={'rows':len(rr),'columns':[(f.name,str(f.type)) for f in a.schema]}
report={'tables':manifest,'caseJiraReferences':all_case_refs,'matchedCaseIssueLinks':len(case_links),
    'unmatchedCaseIssueReferences':len(unmatched),'unmatchedExamples':unmatched[:5],
    'createdAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'sourceNote':'Jira and GitHub from TeamBrainEvents; GitHub is synthetic. Salesforce is the existing EraCompanyBrain snapshot.'}
pathlib.Path('work/arvelis-data-manifest.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='tables'},indent=2))
print(json.dumps({n:v['rows'] for n,v in manifest.items()},indent=2))
