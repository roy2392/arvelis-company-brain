"""Seed only the private Caldova pilot site. Use item grants without email."""
from .identity import graph,site,identities
from .cloud import *
from secrets import token_hex
from urllib.parse import urlsplit
import zipfile,io,xml.etree.ElementTree as ET
def word_paragraphs(content):
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        check(sum(x.file_size for x in z.infolist())<5000000,"Large document")
        root=ET.fromstring(z.read("word/document.xml"))
        return ["".join(p.itertext()) for p in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p")]
def check_word(obj,content,created):
    url=obj["@microsoft.graph.downloadUrl"]
    u=urlsplit(url)
    check(u.scheme=="https" and u.netloc=="caldova42017720.sharepoint.com" and
          u.path.startswith("/sites/NuveiCaldovaReview/"),"Unexpected download location")
    try:
        with http.build_opener(NoRedirect).open(url,timeout=30) as resp:raw=resp.read(300001)
    except urllib.error.HTTPError as err:
        if err.code!=401:raise ValueError("Cannot read SharePoint Word copy") from None
        # SharePoint stamps Word files on upload. Confirm first revision provenance
        # without treating the local package hash as the hash of the stored copy.
        check(obj["createdBy"]["user"]["id"]==obj["lastModifiedBy"]["user"]["id"] and
              obj["createdDateTime"]==obj["lastModifiedDateTime"] and obj["eTag"].endswith(',1"') and
              obj['file']['mimeType']=='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
              "Unexpected Word revision")
        check(created or (obj["name"]=="Renewal-Account-A.docx" and
              obj["createdDateTime"]=="2026-12-15T18:05:23Z" and obj["size"]==45811) or
              (HERE.parent/".venv"/(obj['name']+".receipt")).read_text()==obj['eTag'],"Unrecognized pilot upload")
        print("Verified first revision metadata only",obj['name'])
        return
    except Exception:raise ValueError("Cannot read SharePoint Word copy") from None
    check(len(raw)==obj["size"]<=300000 and quickhash(raw)==obj["file"]["hashes"]["quickXorHash"] and
        word_paragraphs(raw)==word_paragraphs(content),"Word body mismatch")
def quickhash(data):
    value=0
    for i,b in enumerate(data):
        value^=b << ((11*i)%160)
    value=(value & ((1<<160)-1)) ^ (value>>160) ^ (len(data)<<96)
    return base64.b64encode(value.to_bytes(20,'little')).decode()

def run(create=False,word=False):
    _,users=identities()
    drive=site()
    base="drives/"+drive["id"]
    for name,reason,readers in [
        ("Review","Review renewal usage for the quarter. Cite only the review note available to your portfolio.",users),
        ("Account-A","Pravora Financial needs a follow-up. The customer postponed team onboarding pending a training session.",users[:1]),
        ("Account-B","Beacon Systems needs a follow-up. The customer reported a delayed integration rollout.",users[1:])]:
        if word and name=="Review":continue
        filename="Renewal-"+name+(".docx" if word else ".txt")
        path=base+"/root:/"+filename
        item=call(GRAPH,"/v1.0/"+path,optional=True)
        ref=HERE.parent/".venv"/("caldova-"+name+".ref")
        if item is None and create and not word and not ref.exists():
            ref.write_text(token_hex(6).upper())
            ref.chmod(0o600)
        note="Synthetic pilot renewal review. "+reason+" Review reference "+(ref.read_text() if ref.exists() else "")+"."
        content=note.encode()
        mime="text/plain"
        if word:
            content=(HERE.parent/".venv"/"caldova-fabric"/filename).read_bytes()
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            with zipfile.ZipFile(io.BytesIO(content)) as z:
                text=" ".join(ET.fromstring(z.read("word/document.xml")).itertext())
                check(ref.read_text() in text and reason.split("follow-up. ")[1] in text and
                      reason.split(" needs")[0] in text,"Unexpected Word document")
        created=item is None and create
        if created:
            req=http.Request(GRAPH+"/v1.0/"+path+":/content?@microsoft.graph.conflictBehavior=fail",content,
                 {"Authorization":"Bearer "+token(GRAPH+"/"),"Content-Type":mime,"If-None-Match":"*"},method="PUT")
            with http.build_opener(NoRedirect).open(req,timeout=35) as resp: item=json.load(resp)
        check(item and item["name"]==filename and item["parentReference"]["driveId"]==drive["id"] and
             (item["webUrl"].startswith(drive["webUrl"]+"/") or (word and
             item["webUrl"].startswith("https://caldova42017720.sharepoint.com/sites/NuveiCaldovaReview/_layouts/15/Doc.aspx?"))),"Unverified item")
        link=base+"/items/"+item["id"]
        # Verify the file before granting access. Do not emit temporary download links.
        obj=graph(link)
        expected=quickhash(content) if ref.exists() else ("y1TpDl9lGlc6A3D9CNUkQzPWo8s=" if name=="Review" else None)
        check(obj["createdBy"]["user"]["id"]==graph("me?$select=id")["id"],"Wrong author")
        if word:
            check(obj['eTag']==item['eTag'] and obj['id']==item['id'],"Revision changed")
            check_word(obj,content,created)
            if created:(HERE.parent/".venv"/(filename+".receipt")).write_text(obj["eTag"])
        else:check(expected and obj["file"]["hashes"]["quickXorHash"]==expected,"Wrong note")
        def grants():
            perms=graph(link+"/permissions")
            check("@odata.nextLink" not in perms,"Unexpected additional permissions")
            actual=set()
            for permission in perms["value"]:
                check("link" not in permission or permission["link"]["scope"]=="existingAccess","Unexpected sharing link")
                target=permission.get("grantedToV2") or permission.get("grantedTo",{})
                uid=target.get("user",{}).get("id")
                if uid in users:
                    check(permission["roles"]==["read"],"Unexpected user role")
                    actual.add(uid)
            check(actual<=set(readers),"Cross-portfolio grant")
            return actual
        missing=set(readers)-grants()
        if missing and create:
            graph(link+"/invite",{"recipients":[{"objectId":u} for u in missing],"roles":["read"],
                  "requireSignIn":True,"sendInvitation":False,"retainInheritedPermissions":True})
        check(grants()==set(readers),"Unverified ACL for "+filename)
        print("Verified note and named read grants",filename,len(readers))
if __name__=="__main__":
    check(sys.argv[1:] in (["apply"],["verify"]),"Specify apply or verify")
    try: run(sys.argv[1]=="apply")
    except Failure as e: print(e,e.message[:140]);sys.exit(1)
    except urllib.error.HTTPError as e: print("Graph HTTP",e.code);sys.exit(1)
