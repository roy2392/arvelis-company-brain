"""Read the Caldova SQL endpoint using a tenant-scoped token over stdin."""

from .fabric import *
import subprocess


def query(sql):
    p = fab(W + "/lakehouses/" + find("Lakehouse", LAKE))["properties"][
        "sqlEndpointProperties"
    ]
    server = p["connectionString"]
    check(
        re.fullmatch(r"[A-Za-z0-9.-]+\.datawarehouse\.fabric\.microsoft\.com", server),
        "Unexpected SQL host",
    )
    script = """
$ErrorActionPreference="Stop"
$payload=[Console]::In.ReadToEnd() | ConvertFrom-Json
$c=[System.Data.SqlClient.SqlConnection]::new("Server=tcp:$($payload.server),1433;Database=CheckoutSDLCData;Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;")
$c.AccessToken=$payload.token
try {
$c.Open()
$cmd=$c.CreateCommand()
$cmd.CommandText=$payload.sql
$cmd.CommandTimeout=60
$r=$cmd.ExecuteReader()
$rows=@()
while($r.Read()){
 $row=[ordered]@{}
 for($i=0;$i -lt $r.FieldCount;$i++){ $row[$r.GetName($i)]=$r.GetValue($i) }
 $rows+= $row
}
ConvertTo-Json -InputObject $rows -Compress -Depth 5
} finally { $c.Dispose() }
"""
    proc = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command", script],
        input=json.dumps(
            dict(server=server, token=token("https://database.windows.net/"), sql=sql)
        ),
        text=True,
        capture_output=True,
        timeout=105,
    )
    if proc.returncode:
        raise ValueError(re.sub(r"[a-zA-Z0-9._-]{75,}", "***", proc.stderr)[:610])
    return json.loads(proc.stdout)


if __name__ == "__main__":
    workspace()
    q = " UNION ALL ".join(
        f"SELECT '{name}' AS TableName, COUNT(*) AS RowsRead FROM dbo.[{name}]"
        for name in DATA
    )
    results = query(q)
    check(
        {x["TableName"]: x["RowsRead"] for x in results}
        == {k: len(v) for k, v in DATA.items()},
        "Wrong SQL counts",
    )
    print(results, flush=True)
    joined = query("""SELECT r.ReleaseId,w.WorkId,p.PullId,b.RepoId,COUNT(DISTINCT c.ChangeId) AS Changes,COUNT(DISTINCT k.PageId) AS Pages
    FROM dbo.releases r JOIN dbo.work_items w ON r.ReleaseId=w.ReleaseId JOIN dbo.pull_requests p ON p.WorkId=w.WorkId
    JOIN dbo.repositories b ON p.RepoId=b.RepoId AND b.ReleaseId=r.ReleaseId JOIN dbo.changes c ON c.PullId=p.PullId
    JOIN dbo.pages k ON k.ReleaseId=r.ReleaseId GROUP BY r.ReleaseId,w.WorkId,p.PullId,b.RepoId""")
    check(
        joined
        == [
            dict(
                ReleaseId=R,
                WorkId="2",
                PullId="PR1",
                RepoId="refunds-api",
                Changes=2,
                Pages=2,
            )
        ],
        "Wrong relationships",
    )
    print(joined)
    (HERE / "sql.json").write_text(
        json.dumps(dict(rows=results, join=joined), indent=2) + "\n"
    )
