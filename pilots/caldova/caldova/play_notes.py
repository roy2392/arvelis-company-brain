"""Populate only an empty private Word description from a verified, matching note."""
from .playground import *
from .cloud import GRAPH, http, NoRedirect
from .note_reader import directory,resolve,receipt,fields
from .notes import word_paragraphs,quickhash
from .delegated import SITE,TENANT

def registry():
    return json.loads((STAGE/"review-items.json").read_text())

def items():
    inv=registry()
    check(re.fullmatch(r"[A-Za-z0-9!_-]+",inv["drive"]),"Drive changed")
    result=[]
    for k in "AB":
        name="Renewal-Account-"+k+".docx"
        entry=inv["items"][name]
        check(re.fullmatch("[A-Za-z0-9]{34}",entry["id"]),"Invalid id")
        result.append(("/drives/"+inv["drive"]+"/items/"+entry["id"],name))
    return result
SELECT="/listItem/fields?$select=FileLeafRef,_ExtendedDescription"
def inspect(a,users,apply):
    active=resolve(a,"txt")
    _,_,body=receipt(directory(a,"blob"),active)
    customer,reason,ref=fields(body)
    h={"Authorization":"Bearer "+get(a,GRAPH+"/")}
    for path,name in items():
        own=active["name"].removesuffix(".txt")==name.removesuffix(".docx")
        try:
            f=call(GRAPH,"/v1.0"+path+SELECT,headers=h)
        except Failure as e:
            check(not own and e.status in (403,404),"Missing access")
            print(a,"opposite file unavailable",e.status)
            continue
        check(own and f["FileLeafRef"]==name,"Unexpected visibility")
        entry=registry()["items"][name]
        obj=call(GRAPH,"/v1.0"+path+"?$select=name,eTag,file,size,sharepointIds,webUrl",headers=h)
        ids=obj["sharepointIds"]
        check(obj["name"]==name and ids["siteUrl"].rstrip("/")==SITE and ids["tenantId"]==TENANT and
              ids["listItemUniqueId"]==entry["uid"] and obj["size"]<300000,"Unverified Word file")
        req=http.Request(GRAPH+"/beta"+path+"/contentStream",headers=h)
        with http.build_opener(NoRedirect).open(req,timeout=40) as resp: raw=resp.read(300001)
        check(len(raw)==obj["size"] and quickhash(raw)==obj["file"]["hashes"]["quickXorHash"],"File changed")
        text=" ".join(word_paragraphs(raw))
        check(all(k in text for k in [customer,reason,ref]),"Word text mismatch")
        def acl():
            p=graph(path[1:]+"/permissions")
            check("@odata.nextLink" not in p,"Unverified ACL")
            grants=set()
            for row in p["value"]:
                check("link" not in row or row["link"]["scope"]=="existingAccess","Unknown link")
                user=(row.get("grantedToV2") or row.get("grantedTo",{})).get("user",{}).get("id")
                if user in users:
                    check(row["roles"]==["read"],"Unexpected grant")
                    grants.add(user)
            check(grants=={users[ALIASES.index(a)]},"Unexpected reader")
            return sorted((r['id'],r["roles"]) for r in p["value"])
        permissions=acl()
        check(f.get("_ExtendedDescription") in [None,"",body.decode()],"Existing metadata")
        print(a,"verified body and ACL, description populated",bool(f.get("_ExtendedDescription")))
        if apply and not f.get("_ExtendedDescription"):
            tag=f["@odata.etag"]
            check(graph(path[1:]+SELECT)==f,"Changed fields")
            call(GRAPH,"/v1.0"+path+"/listItem/fields",{"_ExtendedDescription":body.decode()},"PATCH",headers={"If-Match":tag})
        if apply:
            check(acl()==permissions,"ACL drift")
            check(call(GRAPH,"/v1.0"+path+SELECT,headers=h)["_ExtendedDescription"]==body.decode(),"Readback failed")
            print(a,"description matches verified Work IQ bytes and ACL unchanged")
if __name__=="__main__":
    _,users=identities()
    with ThreadPoolExecutor(2) as p:list(p.map(lambda a:inspect(a,users,sys.argv[1:]==["apply"]),ALIASES))
