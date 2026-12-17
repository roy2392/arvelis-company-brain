"""Read the Caldova SQL endpoint using a tenant-scoped token over stdin."""
from .fabric import *
def query(sql):
    p=fab(W+"/lakehouses/"+find("Lakehouse",LAKE))["properties"]["sqlEndpointProperties"]
    server=p["connectionString"]
    check(re.fullmatch(r'[A-Za-z0-9.-]+\.datawarehouse\.fabric\.microsoft\.com',server),"Unexpected SQL host")
    script="""
$ErrorActionPreference="Stop"
$payload=[Console]::In.ReadToEnd() | ConvertFrom-Json
$c=[System.Data.SqlClient.SqlConnection]::new("Server=tcp:$($payload.server),1433;Database=NuveiBrainPilotData;Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;")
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
    proc=subprocess.run(["pwsh","-NoProfile","-NonInteractive","-Command",script],
          input=json.dumps(dict(server=server,token=token("https://database.windows.net/"),sql=sql)),text=True,capture_output=True,timeout=105)
    if proc.returncode:raise ValueError(re.sub(r'[a-zA-Z0-9._-]{75,}','***',proc.stderr)[:610])
    return json.loads(proc.stdout)
RENEWAL="""WITH daily AS (
 SELECT AccountId, COUNT(DISTINCT DayIso) AS days_seen,
 MAX(CASE WHEN DayIso='2026-08-07' THEN ActiveUsers END) AS initial_users,
 MAX(CASE WHEN DayIso='2026-11-04' THEN ActiveUsers END) AS final_users
 FROM dbo.usage_daily WHERE DayIso BETWEEN '2026-08-07' AND '2026-11-04'
 GROUP BY AccountId)
SELECT o.OwnerName,a.AccountName,c.RenewalDate,c.ArrUsd,d.initial_users,d.final_users,d.days_seen
FROM dbo.accounts a JOIN dbo.owners o ON a.OwnerId=o.OwnerId
JOIN dbo.contracts c ON c.AccountId=a.AccountId JOIN daily d ON d.AccountId=a.AccountId
WHERE a.Region='EMEA' AND c.RenewalDate>='2027-01-01' AND c.RenewalDate<'2027-04-01'
AND d.days_seen=90 AND d.initial_users>d.final_users ORDER BY o.OwnerName"""
if __name__=="__main__":
    workspace()
    print(query("SELECT TABLE_SCHEMA,TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA='dbo'"))
    rows=query(RENEWAL)
    print(rows)
    check([(r["OwnerName"],r["ArrUsd"]) for r in rows]==[("AishaW",114000),("KimR",42000)],"Mismatch")
    (HERE/"sql-result.json").write_text(json.dumps(rows,indent=2)+"\n")
