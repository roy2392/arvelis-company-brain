import sys,json,base64,copy,pathlib,urllib.error
from fabric_api import request,BASE,WS,CONFIG
DB=CONFIG['eventhouse_database']['id']
ENDPOINT=CONFIG['eventhouse_database']['properties']['queryServiceUri'].rstrip('/')
OUT=pathlib.Path('outputs')
def kql(q,management=False):
    try:
        return request('POST',ENDPOINT+'/v1/rest/'+('mgmt' if management else 'query'),{'db':DB,'csl':q},resource='https://kusto.kusto.windows.net')[2]
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:5000])
def rows(result):
    t=result['Tables'][0]
    return [dict(zip([c['ColumnName'] for c in t['Columns']],r)) for r in t['Rows']]
COMMON='''JiraIssues
| extend JiraUpdated=todatetime(fields['updated'])
| summarize arg_max(JiraUpdated, *) by ['key']
| project JiraIssueKey=['key'], ProjectKey=tostring(fields['project']['key']), ProjectName=tostring(fields['project']['name']), Summary=tostring(fields['summary']), JiraStatus=tostring(fields['status']['name']), StatusCategory=tostring(fields['status']['statusCategory']['key']), IssueCreated=coalesce(todatetime(fields['created']), datetime(2026-01-01)), JiraUpdated
| where isnotempty(JiraIssueKey) and isnotempty(ProjectKey)
| extend RepositoryId=strcat('synthetic-repo-',ProjectKey), RepositoryName=replace_regex(tolower(ProjectName), @'[^a-z0-9-]+', '-'), PullRequestId=strcat('synthetic-pr-',JiraIssueKey)
| extend UpdatedAt=max_of(coalesce(JiraUpdated, IssueCreated+1d), IssueCreated+30m), AuthorLogin=strcat('synthetic-dev-',tostring(hash(JiraIssueKey,20)+1))
'''
schemas={
'GitHubRepositories':'RepositoryId:string, RepositoryName:string, FullName:string, ProjectKey:string, DefaultBranch:string, Language:string, IsPrivate:bool, IsSynthetic:bool, SourceSystem:string, GeneratorVersion:string, GeneratedAt:datetime',
'GitHubPullRequests':'PullRequestId:string, RepositoryId:string, RepositoryName:string, Number:long, JiraIssueKey:string, Title:string, Body:string, AuthorLogin:string, State:string, IsMerged:bool, CreatedAt:datetime, UpdatedAt:datetime, MergedAt:datetime, HeadBranch:string, BaseBranch:string, Additions:long, Deletions:long, ChangedFiles:long, IsSynthetic:bool, SourceSystem:string, GeneratorVersion:string, GeneratedAt:datetime',
'GitHubCommits':'Sha:string, RepositoryId:string, RepositoryName:string, PullRequestId:string, JiraIssueKey:string, Message:string, AuthorLogin:string, CommittedAt:datetime, Additions:long, Deletions:long, IsSynthetic:bool, SourceSystem:string, GeneratorVersion:string, GeneratedAt:datetime'}
provenance="IsSynthetic=true, SourceSystem='SyntheticGitHubFromEraJira', GeneratorVersion='v1', GeneratedAt=now()"
queries={
'GitHubRepositories':COMMON+'''| summarize by RepositoryId,RepositoryName,ProjectKey
| project RepositoryId, RepositoryName, FullName=strcat('arvelis-synthetic/',RepositoryName), ProjectKey, DefaultBranch='main', Language=case(RepositoryName contains 'dashboard','TypeScript', RepositoryName contains 'risk','Python','Java'), IsPrivate=true, '''+provenance,
'GitHubPullRequests':COMMON+r'''| project PullRequestId, RepositoryId, RepositoryName, Number=tolong(extract(@'-(\d+)$',1,JiraIssueKey)), JiraIssueKey,
Title=strcat(JiraIssueKey, ': ', Summary), Body=strcat('SYNTHETIC DEMO DATA. Implements ',JiraIssueKey,'. Generated from the Jira issue; this is not an observed GitHub pull request.'), AuthorLogin,
State=iff(StatusCategory=='done','closed','open'), IsMerged=StatusCategory=='done', CreatedAt=IssueCreated, UpdatedAt, MergedAt=iff(StatusCategory=='done',UpdatedAt,datetime(null)),
HeadBranch=strcat('feature/',tolower(JiraIssueKey)), BaseBranch='main', Additions=tolong(hash(JiraIssueKey,500)+20), Deletions=tolong(hash(strcat(JiraIssueKey,'del'),100)), ChangedFiles=tolong(hash(strcat(JiraIssueKey,'files'),12)+1), '''+provenance,
'GitHubCommits':COMMON+'''| mv-expand CommitIndex=dynamic([1,2]) to typeof(long)
| project Sha=substring(hash_sha256(strcat('arvelis-synthetic-v1-',JiraIssueKey,'-',CommitIndex)),0,40), RepositoryId, RepositoryName, PullRequestId, JiraIssueKey,
Message=strcat(JiraIssueKey, iff(CommitIndex==1, ': implement ', ': add tests for '),Summary,' [synthetic]'), AuthorLogin, CommittedAt=IssueCreated+CommitIndex*10m,
Additions=tolong(hash(strcat(JiraIssueKey,CommitIndex),250)+10), Deletions=tolong(hash(strcat(JiraIssueKey,CommitIndex,'del'),50)), '''+provenance}
keys={'GitHubRepositories':'RepositoryId','GitHubPullRequests':'PullRequestId','GitHubCommits':'Sha'}
def source_query(table):
    return queries[table]+f'\n| join kind=leftanti ({table} | project {keys[table]}) on {keys[table]}'
def dataset(table):
    return {'annotations':[],'linkedService':{'name':'TeamBrainEvents','properties':{'annotations':[],'type':'KustoDatabase','typeProperties':{'workspaceId':WS,'endpoint':ENDPOINT,'database':DB}}},'type':'KustoDatabaseTable','schema':[],'typeProperties':{'table':table}}
def definition():
    activities=[]
    for table,schema in schemas.items():
        columns=[x.split(':')[0].strip() for x in schema.split(',')]
        activities.append({'name':'Generate_'+table,'type':'Copy','description':'Synthetic demo only: derived from existing Era Jira issues; skips stable IDs already ingested. Not a live GitHub connection.','dependsOn':[] if not activities else [{'activity':activities[-1]['name'],'dependencyConditions':['Succeeded']}], 'policy':{'timeout':'0.00:20:00','retry':0,'retryIntervalInSeconds':30,'secureOutput':False,'secureInput':False},'typeProperties':{'source':{'type':'KustoDatabaseSource','query':source_query(table),'queryTimeout':'00:10:00','noTruncation':False,'datasetSettings':dataset('JiraIssues')},'sink':{'type':'KustoDatabaseSink','datasetSettings':dataset(table)},'enableStaging':False,'translator':{'type':'TabularTranslator','mappings':[{'source':{'name':c},'sink':{'name':c}} for c in columns],'typeConversion':True,'typeConversionSettings':{'allowDataTruncation':False,'treatBooleanAsNumber':False}}}})
    return {'properties':{'description':'Generate labeled synthetic GitHub demo records linked to Era Arvelis JiraIssues in TeamBrainEvents. No Era GitHub connector is available. Stable IDs and anti-joins skip previously loaded records; sequential manual runs only, no schedule.','activities':activities,'concurrency':1}}
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='preview':
        print('Current principal:',rows(kql('print Details=current_principal_details()')))
        for table,q in queries.items():
            print(table,rows(kql(q+'\n| summarize Records=count()')))
            print('Example',rows(kql(q+'\n| take 1')))
    elif mode=='create':
        existing=rows(kql('.show tables',True))
        assert not any(r['TableName'] in schemas for r in existing),'Target GitHub tables already exist; inspect before creation'
        for table,schema in schemas.items():
            print('Create',table,rows(kql(f'.create-merge table {table} ({schema})',True)))
            kql(f'.alter table {table} docstring "Synthetic GitHub demo data generated from Era Arvelis JiraIssues. IsSynthetic=true; not retrieved from GitHub."',True)
        d=definition()
        OUT.mkdir(exist_ok=True)
        (OUT/'github-pipeline-definition.json').write_text(json.dumps(d,indent=2))
        (OUT/'github-synthetic-queries.kql').write_text('\n\n'.join('// '+t+'\n'+source_query(t) for t in schemas))
        body={'displayName':'github_pipeline','type':'DataPipeline','description':d['properties']['description'],'definition':{'parts':[{'path':'pipeline-content.json','payload':base64.b64encode(json.dumps(d).encode()).decode(),'payloadType':'InlineBase64'}]}}
        status,headers,result=request('POST',f'{BASE}/workspaces/{WS}/items',body)
        pathlib.Path('work/github-create-result.json').write_text(json.dumps({'status':status,'headers':headers,'result':result}))
        print('Pipeline',status,result,headers.get('Location'))
