"""Fabric notebook source: fresh Eventhouse engineering + staged demo CRM -> Delta.

The deployment renderer prepends a non-secret CONFIG. This file is importable for
offline transformation tests; it runs only inside the generated Fabric notebook.
No local Azure CLI, credential file, filesystem checkout, or Mac is required.
"""
import copy
import datetime as dt
import json
import urllib.parse

JIRA_QUERY = """JiraIssues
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


def normalized_tables(jira, github, accounts, cases):
    """Preserve exact source keys; duplicate/conflicting identities fail closed."""
    jira, accounts, cases = copy.deepcopy(jira), copy.deepcopy(accounts), copy.deepcopy(cases)
    def check(rows, key, label):
        values = [row.get(key) for row in rows]
        if not values or any(not value for value in values) or len(values) != len(set(values)):
            raise ValueError("Empty or non-unique source identity: " + label)
        return set(values)
    keys = check(jira, "IssueKey", "JiraIssue")
    check(jira, "IssueId", "JiraIssue ID")
    account_ids = check(accounts, "AccountId", "CustomerAccount")
    check(cases, "CaseId", "SupportCase")
    ids = {row["IssueId"]: row["IssueKey"] for row in jira}
    projects, releases, release_links = {}, {}, []
    for row in jira:
        projects[row["ProjectKey"]] = {"ProjectKey": row["ProjectKey"], "ProjectName": row["ProjectName"], "SourceSystem": "EraJira"}
        versions = row.pop("FixVersions") or []
        if isinstance(versions, str):
            versions = json.loads(versions)
        for version in versions:
            release_id = row["ProjectKey"] + ":" + str(version["id"])
            releases[release_id] = {"ReleaseId": release_id, "ProjectKey": row["ProjectKey"], "ReleaseName": version["name"],
                "IsReleased": bool(version.get("released", False)), "IsArchived": bool(version.get("archived", False)),
                "ReleaseDate": version.get("releaseDate") or "", "Description": version.get("description") or ""}
            release_links.append({"IssueKey": row["IssueKey"], "ReleaseId": release_id})
        row["EpicKey"] = row["ParentKey"] if row["ParentType"] == "Epic" and row["ParentKey"] in keys else ""
        row["SourceSystem"] = "EraJira"
    tables = {"projects": list(projects.values()), "jira_issues": jira,
        "epics": [dict(row, EpicKey=row["IssueKey"]) for row in jira if row["IssueType"] == "Epic"],
        "releases": list(releases.values()), "issue_releases": release_links, "customer_accounts": accounts}
    for table, key in (("repositories", "RepositoryId"), ("pull_requests", "PullRequestId"), ("commits", "Sha")):
        values = copy.deepcopy(github[table])
        check(values, key, table)
        for row in values:
            if row.get("IsSynthetic") is not True:
                raise ValueError("The demo GitHub path requires explicit synthetic labels")
            if table != "repositories":
                if row["JiraIssueKey"] not in keys:
                    raise ValueError("GitHub activity refers to an unknown Jira issue")
                row["ProjectKey"] = row["JiraIssueKey"].rsplit("-", 1)[0]
            for column, value in list(row.items()):
                if value is None:
                    row[column] = ""
        tables[table] = values
    links, unmatched = [], 0
    for case in cases:
        if case["AccountId"] not in account_ids:
            raise ValueError("Support case refers to an unknown customer")
        reference = str(case.get("SourceJiraReference") or "")
        case["JiraIssueKey"] = reference if reference in keys else ids.get(reference, "")
        if case["JiraIssueKey"]:
            links.append({"CaseId": case["CaseId"], "IssueKey": case["JiraIssueKey"], "LinkEvidence": "Salesforce Jira_Issue_Id__c"})
        elif reference:
            unmatched += 1
    tables.update(support_cases=cases, case_issues=links)
    return tables, {"unmatchedCaseIssueReferences": unmatched, "matchedCaseIssueLinks": len(links)}


def onelake_root(config, endpoint):
    parsed = urllib.parse.urlsplit(endpoint if "://" in endpoint else "https://" + endpoint)
    if (parsed.scheme != "https" or not (parsed.hostname or "").endswith(".fabric.microsoft.com")
        or parsed.username or parsed.password or parsed.port or parsed.query or parsed.fragment
        or parsed.path not in {"", "/"}):
        raise ValueError("Unexpected OneLake endpoint")
    return f'abfss://{config["workspace_id"]}@{parsed.hostname}/{config["engineering_lakehouse_id"]}'


def run(config):
    import requests
    import notebookutils
    from pyspark.sql.types import StructType, StructField, StringType, BooleanType, LongType, DoubleType
    context = notebookutils.runtime.context
    if context["currentWorkspaceId"] != config["workspace_id"]:
        raise ValueError("Notebook is running in a different workspace")
    if config["data_profile"] != "bundled-demo":
        raise ValueError("This notebook is the explicitly labeled reference data profile")
    endpoint = notebookutils.conf.get("trident.onelake.endpoint")
    root = onelake_root(config, endpoint)
    marker = json.loads(notebookutils.fs.head(root + "/Files/bootstrap/deployment.json", 8192))
    if marker != {"workspaceId": config["workspace_id"], "lakehouseId": config["engineering_lakehouse_id"], "profile": "bundled-demo"}:
        raise ValueError("Target lakehouse is not marked as this reference deployment")
    uri = config["kql_query_uri"].rstrip("/")
    parsed = urllib.parse.urlsplit(uri)
    if parsed.scheme != "https" or not (parsed.hostname or "").endswith(".kusto.fabric.microsoft.com") or parsed.username or parsed.password:
        raise ValueError("Unapproved KQL endpoint")
    credential = notebookutils.credentials.getToken(uri)
    def query(text):
        response = requests.post(uri + "/v1/rest/query", headers={"Authorization": "Bearer " + credential},
            json={"db": config["kql_database_id"], "csl": text}, timeout=180, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError("Eventhouse query failed with HTTP " + str(response.status_code))
        result = response.json()
        if result.get("Exceptions") or not result.get("Tables"):
            raise RuntimeError("Eventhouse returned incomplete query results")
        table = result["Tables"][0]
        columns = [column["ColumnName"] for column in table["Columns"]]
        return [dict(zip(columns, row)) for row in table["Rows"]]
    # The Spark session is supplied by the Fabric notebook runtime.
    accounts = [row.asDict() for row in spark.read.format("delta").load(root + "/Files/bootstrap/engineering/customer_accounts").collect()]
    cases = [row.asDict() for row in spark.read.format("delta").load(root + "/Files/bootstrap/engineering/support_cases").collect()]
    github = {table: query(source) for table, source in (("repositories", "GitHubRepositories"), ("pull_requests", "GitHubPullRequests"), ("commits", "GitHubCommits"))}
    tables, quality = normalized_tables(query(JIRA_QUERY), github, accounts, cases)
    types = {"string": StringType(), "bool": BooleanType(), "int64": LongType(), "double": DoubleType()}
    counts = {}
    for table, columns in config["schemas"].items():
        rows = tables[table]
        names = [name for name, _ in columns]
        if any(set(row) != set(names) for row in rows):
            raise ValueError("Source schema drift requires explicit review: " + table)
        schema = StructType([StructField(name, types[kind], True) for name, kind in columns])
        frame = spark.createDataFrame(rows, schema=schema)
        path = root + "/Tables/dbo/" + table
        frame.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(path)
        observed = spark.read.format("delta").load(path)
        if observed.count() != len(rows) or observed.schema != frame.schema:
            raise RuntimeError("Delta readback does not match the transformed source: " + table)
        counts[table] = len(rows)
    report = {"status": "completed", "dataProfile": "bundled-demo", "workspaceId": config["workspace_id"],
        "lakehouseId": config["engineering_lakehouse_id"], "tables": counts, "source": "Live Eventhouse queries plus immutable staged demo CRM",
        "quality": quality, "completedAt": dt.datetime.now(dt.timezone.utc).isoformat()}
    notebookutils.fs.mkdirs(root + "/Files/company-brain")
    notebookutils.fs.put(root + "/Files/company-brain/normalization-result.json", json.dumps(report), True)
    print(json.dumps(report))


if __name__ == "__main__" and "CONFIG" in globals():
    run(CONFIG)
