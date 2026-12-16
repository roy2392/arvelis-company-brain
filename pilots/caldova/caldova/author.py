"""Enable ontology creation only for a one-member security group."""
from .cloud import *
from .identity import graph,lookup
GROUP="Nuvei Caldova Ontology Authors"
def setting():
    return next(x for x in call(FAB,"/v1/admin/tenantsettings")["tenantSettings"] if x["settingName"]=="OntologyPreview")
def configure(write=False):
    me=graph("me?$select=id,userPrincipalName")
    check(me["userPrincipalName"].lower()=="charlottew@"+DOMAIN,"Wrong user")
    initial=setting()
    check(initial["canSpecifySecurityGroups"],"Groups unsupported")
    gp=lookup("groups","displayName",GROUP)
    if not gp and write and not initial["enabled"]:
        gp=graph("groups",{"displayName":GROUP,"description":"Caldova synthetic pilot ontology authoring",
          "mailNickname":"NuveiCaldovaOntologyAuthors","mailEnabled":False,"securityEnabled":True,
          "members@odata.bind":[GRAPH+"/v1.0/users/"+me["id"]],"owners@odata.bind":[GRAPH+"/v1.0/users/"+me["id"]]})
    check(gp and gp["securityEnabled"] and not gp["mailEnabled"] and gp["description"]=="Caldova synthetic pilot ontology authoring","Unexpected group")
    members=graph("groups/"+gp["id"]+"/members?$select=id")
    check([x["id"] for x in members["value"]]==[me["id"]] and "@odata.nextLink" not in members,"Unexpected membership")
    print("Verified sole member",me["userPrincipalName"])
    def ok(x):return x["enabled"] and [s["graphId"] for s in x.get("enabledSecurityGroups",[])]==[gp["id"]]
    if write and not initial["enabled"]:
        check(not initial.get("enabledSecurityGroups") and not initial.get("excludedSecurityGroups"),"Scope already configured")
        payload={"enabled":True,"enabledSecurityGroups":[{"graphId":gp["id"],"name":GROUP}],"delegateToCapacity":initial["delegateToCapacity"]}
        call(FAB,"/v1/admin/tenantsettings/OntologyPreview/update",payload)
    final=setting()
    check(ok(final),"Ontology scope not yet verified")
    print("Verified OntologyPreview restricted to",GROUP)
if __name__=="__main__":
    try:configure(sys.argv[1:]==["apply"])
    except Failure as e:print(e,e.message[:225]);sys.exit(1)
