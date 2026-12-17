"""One tenant, delegated permissions only, named users only."""
from .cloud import *
import urllib.parse as url
WORK_ID="fdcc1f02-fc51-4226-8753-f668596af7f7"
CLIENT="Nuvei Caldova Work IQ Pilot"
ALIASES=("AishaW","KimR")
def graph(path,body=None,method=None):
    return call(GRAPH,"/v1.0/"+path,body,method)
def lookup(kind,field,value):
    data=graph(kind+"?"+url.urlencode({"$filter":f"{field} eq '{value}'"},quote_via=url.quote))
    check(len(data["value"])<=1 and '@odata.nextLink' not in data,"Ambiguous "+kind)
    return next(iter(data["value"]),None)

def identities():
    me=graph("me?$select=id,userPrincipalName")
    check(me["userPrincipalName"].lower()=="charlottew@"+DOMAIN,"Use approved administrator")
    users=[]
    for alias in ALIASES:
        upn=alias.lower()+"@"+DOMAIN
        user=graph("users/"+upn+"?$select=id,userPrincipalName,accountEnabled,userType")
        check(user["accountEnabled"] and user["userType"]=="Member" and user["userPrincipalName"].lower()==upn,"Invalid user")
        users.append(user["id"])
    check(len(set(users+[me["id"]]))==3,"Duplicate users")
    return me["id"],users

def configure(create=False):
    me,users=identities()
    wi=lookup("servicePrincipals","appId",WORK_ID)
    check(wi and wi['accountEnabled'],"Work IQ missing")
    scope=next(s for s in wi["oauth2PermissionScopes"] if s["value"]=="WorkIQAgent.Ask" and s["isEnabled"])
    access=[{"resourceAppId":WORK_ID,"resourceAccess":[{"id":scope["id"],"type":"Scope"}]}]
    app=lookup("applications","displayName",CLIENT)
    if not app and create:
        app=graph("applications",{"displayName":CLIENT,"signInAudience":"AzureADMyOrg",
          "requiredResourceAccess":access,"notes":"nuvei-caldova-pilot delegated Microsoft 365 retrieval"})
    check(app and app.get("notes")=="nuvei-caldova-pilot delegated Microsoft 365 retrieval" and
          app["requiredResourceAccess"]==access and app["signInAudience"]=="AzureADMyOrg","Unexpected app")
    sp=lookup("servicePrincipals","appId",app["appId"])
    if not sp and create:
        sp=graph("servicePrincipals",{"appId":app["appId"],"appRoleAssignmentRequired":True})
    check(sp and sp["appRoleAssignmentRequired"] and sp['accountEnabled'],"Assignment required")
    path="servicePrincipals/"+sp["id"]
    def current():
        a=graph(path+"/appRoleAssignedTo")
        g=graph(path+"/oauth2PermissionGrants")
        check("@odata.nextLink" not in a and "@odata.nextLink" not in g,"Check pagination")
        assignments={x["principalId"] for x in a["value"]}
        grants={x["principalId"] for x in g["value"]}
        check(assignments<=set(users) and grants<=set(users) and all(x["consentType"]=="Principal"
            and x["resourceId"]==wi["id"] and x["scope"]==scope['value'] for x in g["value"]),"Unexpected permissions")
        return assignments,grants
    assigned,consented=current()
    if create:
        for user in users:
            if user not in assigned:
                graph(path+"/appRoleAssignedTo",{"principalId":user,"resourceId":sp["id"],
                    "appRoleId":"00000000-0000-0000-0000-000000000000"})
            if user not in consented:
                graph("oauth2PermissionGrants",{"clientId":sp["id"],"consentType":"Principal",
                    "principalId":user,"resourceId":wi["id"],"scope":scope["value"]})
    assigned,consented=current()
    check(assigned==consented==set(users),"Pending named assignments or delegated grants")
    print("Verified assignment-required app and two principal-specific grants", CLIENT)
    return app

def site(create=False):
    me,_=identities()
    nick="NuveiCaldovaReview"
    g=lookup("groups","mailNickname",nick)
    if not g and create:
        g=graph("groups",{"displayName":"Nuvei Caldova Review","mailNickname":nick,
          "description":"Synthetic pilot renewal notes. Restricted membership.",
          "mailEnabled":True,"securityEnabled":False,"visibility":"Private","groupTypes":["Unified"],
          "resourceBehaviorOptions":["WelcomeEmailDisabled"],
          "owners@odata.bind":[GRAPH+"/v1.0/users/"+me],"members@odata.bind":[GRAPH+"/v1.0/users/"+me]})
    check(g and g["visibility"]=="Private" and g["description"]=="Synthetic pilot renewal notes. Restricted membership.","Unexpected site group")
    base="groups/"+g["id"]
    for rel in ("members","owners"):
        r=graph(base+"/"+rel+"?$select=id")
        check([x["id"] for x in r["value"]]==[me] and "@odata.nextLink" not in r,"Unexpected site "+rel)
    print("Private group verified")
    drive=graph(base+"/drive?$select=id,webUrl")
    check(drive["webUrl"].startswith("https://caldova42017720.sharepoint.com/"),"Wrong drive")
    print(drive["webUrl"])
    return drive

if __name__=="__main__":
    check(sys.argv[1:] in (["apply"],["verify"]),"Use apply or verify")
    errors=0
    for f in (configure,site):
        try: f(sys.argv[1]=="apply")
        except Failure as e: print(f.__name__,e,e.message[:170]);errors+=1
        except ValueError as e: print(f.__name__,e);errors+=1
    sys.exit(errors)
