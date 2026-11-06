import json,pathlib,uuid,base64,re,collections
from deltalake import DeltaTable

from fabric_api import WS, CONFIG
LH=CONFIG['engineering_lakehouse']
manifest=json.load(open('data/engineering/manifest.json'))
root=pathlib.Path('fabric/ArvelisEngineeringOntology');root.mkdir(parents=True,exist_ok=True)
def uid(label):return str(uuid.uuid5(uuid.UUID('c4c11c74-682a-450b-aede-97d63961ee34'),label))
entities={
 'Project':('projects','ProjectKey','A Jira project from Era Arvelis. ProjectKey identifies the project; ProjectName is its descriptive name.',['service','engineering project']),
 'JiraIssue':('jira_issues','IssueKey','An ingested Era Jira issue. IssueType distinguishes Bug, Story (feature work), Task, Subtask, Epic and Change. StatusGroup is Closed only when Jira status category is done. ParentKey preserves the exact upstream parent.',['Jira ticket','bug','feature story','work item']),
 'Epic':('epics','EpicKey','An exact subset of Jira issues with IssueType Epic. Do not add epic rows to JiraIssue counts; they represent the same records. Linked child issues have an explicit Epic parent.',['Jira epic','feature initiative']),
 'Release':('releases','ReleaseId','A Jira fixVersion referenced by one or more issues. ReleaseId combines project key and version ID. ReleaseDate and IsReleased reflect source metadata; a fixVersion is not proof of production deployment. No separate quarterly roadmap has been ingested.',['fix version','target release','release plan']),
 'Repository':('repositories','RepositoryId','A synthetic GitHub repository generated for an Era Jira project. All records have IsSynthetic=true; FullName is a demo name, not a verified live GitHub repository.',['GitHub repo','code repository']),
 'PullRequest':('pull_requests','PullRequestId','A synthetic GitHub pull request linked by JiraIssueKey to an ingested Jira issue. State and IsMerged are generated demo values, not evidence of a real fix or deployment. PR Number is scoped to RepositoryId.',['PR','code change','demo bug fix']),
 'Commit':('commits','Sha','A synthetic GitHub commit. Sha uniquely identifies the generated demo record. PullRequestId and JiraIssueKey are explicit links. Commits do not have an open/closed lifecycle status.',['commit SHA','code commit']),
 'CustomerAccount':('customer_accounts','AccountId','An Era Salesforce account from the existing EraCompanyBrain snapshot. AccountName, Tier, Employees and AnnualRevenue are source values. Do not infer merchant priority or XXL size; those classifications are not present. SnapshotAt is the CRM collection time.',['customer','merchant account','CRM account']),
 'SupportCase':('support_cases','CaseId','An Era Salesforce support case from the existing EraCompanyBrain snapshot. Priority is case priority, not account priority. An escalation link exists only when SourceJiraReference exactly matches an ingested Jira ID or key. Unmatched references are retained without inventing a target.',['customer support ticket','case','support escalation'])
}
parts={};old={}
saved=pathlib.Path('work/arvelis-ontology-current.json')
if saved.exists():
    current=json.loads(saved.read_text()).get('body')
    if current:
        old={p['path']:base64.b64decode(p['payload']).decode() for p in current['definition']['parts']}
parts['.platform']=old.get('.platform',json.dumps({'metadata':{'type':'Ontology','displayName':'ArvelisEngineeringOntology'},'config':{'version':'2.0','logicalId':uid('logical')}}))
parts['database.tmdl']='database\n\tcompatibilityLevel: 1000000\n'
parts['namespaces/default.tmdl']='namespace default\n\tlineageTag: default\n'
parts['expressions.tmdl']=f'expression DirectLakeSource = let Source = AzureStorage.DataLake("https://onelake.dfs.fabric.microsoft.com/{WS}/{LH["id"]}", [HierarchicalNavigation=true]) in Source\n\tlineageTag: {uid("source")}\n'
types={'string':'string','bool':'boolean','int64':'int64','double':'double'}
data={}
for table,meta in manifest['tables'].items():
    data[table]=DeltaTable('data/engineering/'+table).to_pyarrow_table().to_pylist()
    text=f'table {table}\n\tlineageTag: {uid(table)}\n'
    for col,typ in meta['columns']:
        text+=f'\n\tcolumn {col}\n\t\tdataType: {types[typ]}\n\t\tlineageTag: {uid(table+"."+col)}\n\t\tsourceColumn: {col}\n'
    text+=f'\n\tpartition {table} = entity\n\t\tmode: directLake\n\t\tsource\n\t\t\tentityName: {table}\n\t\t\tschemaName: dbo\n\t\t\texpressionSource: DirectLakeSource\n'
    annotations={'ONT_WorkspaceId':WS,'ONT_ItemId':LH['id'],'ONT_ItemKind':'Lakehouse',
       'ONT_WorkspaceName':'Fabric Team Brain - Roey','ONT_ItemName':LH['displayName'],
       'ONT_SqlEndpoint':LH['properties']['sqlEndpointProperties']['connectionString'],
       'ONT_SqlDatabase':LH['displayName'],'ONT_SqlEndpointItemId':LH['properties']['sqlEndpointProperties']['id'],
       'ONT_PinnedAtUtc':manifest['createdAt']}
    for k,v in annotations.items():text+=f'\n\t\tannotation {k} = {v}\n'
    parts['tables/'+table+'.tmdl']=text
for entity,(table,key,description,synonyms) in entities.items():
    values=[r[key] for r in data[table]];assert len(values)==len(set(values)) and all(values),(entity,'invalid keys')
    lineage=uid('entity.'+entity)
    if 'entities/'+entity+'.tmdl' in old:
        m=re.search(r'lineageTag: (.+)',old['entities/'+entity+'.tmdl'])
        if m:lineage=m.group(1).strip()
    t=f'/// {description}\nentity {entity}\n\tlineageTag: {lineage}\n\tbackingTable: {table}\n\tkeyProperty: {key}\n'
    for col,typ in manifest['tables'][table]['columns']:
        t+=f'\n\tproperty {col}\n\t\tdataType: {types[typ]}\n\t\tlineageTag: {uid(entity+".property."+col)}\n\n\t\tbackingConfiguration\n\t\t\tvalueColumn: {table}.{col}\n'
    for s in synonyms:t+=f"\n\tsynonym '{s}'\n"
    t+=f'\n\tannotation SourceSnapshotAt = {manifest["createdAt"]}\n'
    parts['entities/'+entity+'.tmdl']=t
rels=[];erels=[];checks=[]
def physical(name,ft,fc,tt,tc,active=True):
    t=f'relationship {name}\n\tfromColumn: {ft}.{fc}\n\ttoColumn: {tt}.{tc}\n'
    if not active:t+='\tisActive: false\n'
    rels.append(t)
    targets={r[tc] for r in data[tt]}
    checks.append({'relationship':name,'matched':sum(r[fc] in targets for r in data[ft]),
        'unmatchedNonempty':sum(bool(r[fc]) and r[fc] not in targets for r in data[ft])})
def direct(name,src,sc,dst,dc,desc,active=True):
    st=entities[src][0];dt=entities[dst][0];physical(name,st,sc,dt,dc,active)
    erels.append(f'/// {desc}\nentityRelationship {name}\n\tlabel: {name}\n\tlineageTag: {uid(name)}\n\tfromEntity: {src}\n\ttoEntity: {dst}\n\n\tbackingConfiguration\n\t\trelationship: {name}\n')
def junction(name,src,dst,table,sc,dc,desc):
    sr=name+'_source';tr=name+'_target';physical(sr,table,sc,entities[src][0],entities[src][1]);physical(tr,table,dc,entities[dst][0],entities[dst][1],False)
    erels.append(f'/// {desc}\nentityRelationship {name}\n\tlabel: {name}\n\tlineageTag: {uid(name)}\n\tfromEntity: {src}\n\ttoEntity: {dst}\n\n\tbackingConfiguration\n\t\ttype: table\n\t\ttable: {table}\n\t\tfromRelationship: {sr}\n\t\ttoRelationship: {tr}\n')
direct('IssueInProject','JiraIssue','ProjectKey','Project','ProjectKey','Exact project key supplied by Jira.')
direct('RepositoryForProject','Repository','ProjectKey','Project','ProjectKey','Synthetic repository assigned to a Jira project.')
direct('PullRequestImplementsIssue','PullRequest','JiraIssueKey','JiraIssue','IssueKey','Explicit synthetic demo link; not proof of an actual fix.')
direct('CommitInPullRequest','Commit','PullRequestId','PullRequest','PullRequestId','Explicit synthetic commit to pull-request membership.')
direct('PullRequestInRepository','PullRequest','RepositoryId','Repository','RepositoryId','Explicit synthetic repository membership.',False)
direct('CommitInRepository','Commit','RepositoryId','Repository','RepositoryId','Explicit synthetic repository membership.',False)
direct('IssueInEpic','JiraIssue','EpicKey','Epic','EpicKey','Exact Jira parent reference where parent type is Epic; empty for other parent types.',False)
direct('ReleaseForProject','Release','ProjectKey','Project','ProjectKey','Release version belongs to this Jira project.',False)
direct('CaseForCustomer','SupportCase','AccountId','CustomerAccount','AccountId','Exact Salesforce AccountId; no name-based customer inference.')
junction('IssueTargetsRelease','JiraIssue','Release','issue_releases','IssueKey','ReleaseId','Exact Jira fixVersions membership; does not prove production deployment.')
junction('CaseEscalatesToIssue','SupportCase','JiraIssue','case_issues','CaseId','IssueKey','Salesforce Jira_Issue_Id__c exactly matches the current Jira ID or key. Unmatched references are excluded.')
parts['relationships.tmdl']='\n'.join(rels);parts['entityRelationships.tmdl']='\n'.join(erels)
rules={
 'SyntheticGitHub':('All Repository, PullRequest and Commit records are synthetic demo data. Always disclose this when discussing code activity. Never present a synthetic merge or commit as evidence that a customer problem was fixed or deployed.',['Repository','PullRequest','Commit']),
 'StatusSemantics':('For JiraIssue use StatusGroup: Closed means Jira status category done; all other categories are Open. PullRequest.State is independent source status. Commit has no open or closed status. Epics are a subset of JiraIssue and must not be double-counted.',['JiraIssue','Epic','PullRequest','Commit']),
 'CustomerImpactEvidence':('Use only explicit CaseEscalatesToIssue links to connect customers to Jira work. Case Priority is not merchant priority; Tier and Employees are not an XXL classification. Missing mappings mean unknown, not unaffected. CRM SnapshotAt records collection time; these are snapshots, not a live CRM feed.',['CustomerAccount','SupportCase','JiraIssue']),
 'RoadmapEvidence':('Release represents Jira fixVersions. Story issues represent feature work and Bug issues represent reported bugs. There is no separate quarterly roadmap table or verified app versus platform feature classification. Do not infer Q1, customer-requested priority, or delivery commitments without source evidence.',['Release','JiraIssue','Epic'])}
for name,(statement,refs) in rules.items():
    t=f'rule {name}\n\tlineageTag: {uid(name)}\n\tstatement: {statement}\n'
    for e in refs:t+=f'\truleReferencedEntity {e}\n'
    parts['rules/'+name+'.tmdl']=t
parts['model.tmdl']='model Model\n\n'+'\n'.join('ref table '+t for t in manifest['tables'])+'\n\n'+'\n'.join('ref entity '+e for e in entities)+'\n\nref namespace default\n'+'\n'.join('ref rule '+r for r in rules)+'\n'
for p,t in parts.items():
    dest=root/p;dest.parent.mkdir(exist_ok=True,parents=True);dest.write_text(t)
envelope={'definition':{'parts':[{'path':p,'payload':base64.b64encode(t.encode()).decode(),'payloadType':'InlineBase64'} for p,t in parts.items()]}}
pathlib.Path('work/arvelis-ontology-update.json').write_text(json.dumps(envelope))
pathlib.Path('outputs/ontology-data-validation.json').write_text(json.dumps({'entities':{e:manifest['tables'][v[0]]['rows'] for e,v in entities.items()},'relationships':checks,'sourceDetails':manifest},indent=2))
print('parts',len(parts),'entities',len(entities),'relationships',len(erels),'rules',len(rules));print(json.dumps(checks,indent=2))
