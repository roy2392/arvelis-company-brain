"""Fresh SQL endpoint policy for the isolated pilot. No workspace or item grants."""
from .sql import query,RENEWAL
from .identity import identities
from .fabric import *
admin="LOWER(USER_NAME())='charlottew@"+DOMAIN+"'"
seller="((LOWER(USER_NAME())='aishaw@"+DOMAIN+"' AND @owner='A') OR (LOWER(USER_NAME())='kimr@"+DOMAIN+"' AND @owner='B'))"
functions={
"NuveiOwner":f"(@owner varchar(max)) RETURNS TABLE WITH SCHEMABINDING AS RETURN SELECT 1 AS permitted WHERE {admin} OR {seller}",
"NuveiAccount":f"(@owner varchar(max), @region varchar(max)) RETURNS TABLE WITH SCHEMABINDING AS RETURN SELECT 1 AS permitted WHERE {admin} OR (@region='EMEA' AND {seller})",
"NuveiCustomerRow":f"(@account varchar(max)) RETURNS TABLE WITH SCHEMABINDING AS RETURN SELECT 1 AS permitted WHERE {admin} OR EXISTS (SELECT 1 FROM dbo.accounts AS a WHERE a.AccountId=@account AND a.Region='EMEA' AND {seller.replace('@owner','a.OwnerId')})",
"NuveiAdmin":f"() RETURNS TABLE WITH SCHEMABINDING AS RETURN SELECT 1 AS permitted WHERE {admin}"}
clauses={"owners":"NuveiOwner(OwnerId)","accounts":"NuveiAccount(OwnerId,Region)",
"contracts":"NuveiCustomerRow(AccountId)","usage_daily":"NuveiCustomerRow(AccountId)",
"opportunities":"NuveiAdmin()","bookings":"NuveiAdmin()","targets":"NuveiAdmin()","routes":"NuveiAdmin()"}
def apply():
    workspace()
    check(find("Lakehouse",LAKE)=="a2759026-0b65-4a32-865e-c64823ac3f57","Unexpected Lakehouse")
    _,users=identities()
    m=json.loads((STAGE/"manifest.json").read_text())
    check([m["principals"][k] for k in "AB"]==users,"Principal drift")
    existing=query("SELECT name, OBJECT_DEFINITION(object_id) AS code FROM sys.objects WHERE name LIKE 'Nuvei%' AND schema_id=SCHEMA_ID('dbo')")
    items={x['name']:x.get("code","") for x in existing}
    for name,sql in functions.items():
        ddl="CREATE FUNCTION dbo."+name+sql
        if name in items:check(items[name].strip().lower()==ddl.lower(),"Unexpected "+name)
        else:query(ddl);print("Created",name)
    if "NuveiPortfolioPolicy" not in items:
        query("CREATE SECURITY POLICY dbo.NuveiPortfolioPolicy "+", ".join("ADD FILTER PREDICATE dbo."+fn+" ON dbo."+tbl for tbl,fn in clauses.items())+" WITH (STATE=ON, SCHEMABINDING=ON)")
    rows=query("SELECT OBJECT_NAME(p.target_object_id) AS tbl, s.is_enabled AS active FROM sys.security_predicates p JOIN sys.security_policies s ON s.object_id=p.object_id WHERE s.name='NuveiPortfolioPolicy'")
    check({x["tbl"] for x in rows if x["active"]}==set(clauses),"RLS not confirmed")
    check(query(RENEWAL)==json.loads((HERE/"sql-result.json").read_text()),"Administrator regression")
    print("Eight active SQL predicates, admin reference verified")
    (HERE/"sql-policy.json").write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":apply()
