#!/usr/bin/env python3
"""Render the single-Lakehouse target with original, attributed service SVGs.

Offline and reproducible. Source data is verified; consumer cutover is pending.
The SVG and builder JSON share the same node inventory and topology. Microsoft
icons remain unmodified base64-embedded assets under their original terms.
"""
from __future__ import annotations

import base64
import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ICON_ROOT = "/Azure_Public_Service_Icons/Icons/"
BLUE, GREEN, INK, MUTED = "#1764b4", "#117865", "#123B36", "#526B67"

# id: title, x, y, width, height, local icon, builder icon, badge, body lines
NODES = {
    "sources": ("Engineering", 60, 300, 240, 150, "external-data.svg", "general/10801-icon-service-Files.svg", "EXTERNAL DEMO DATA", ["Era Jira snapshots", "Generated GitHub"]),
    "ingest": ("Batch engineering", 370, 300, 270, 150, "fabric-eventhouse.svg", "fabric/fabric-eventhouse.svg", "PIPELINE + KQL", ["Jira REST Copy", "Generated GitHub staging"]),
    "normalize": ("Normalization", 710, 300, 230, 150, "fabric.svg", "fabric/microsoft-fabric.svg", "FABRIC NOTEBOOK", ["Keys + typed contracts", "Curated Delta writes"]),
    "crm": ("CRM snapshots", 710, 510, 230, 145, "external-data.svg", "general/10801-icon-service-Files.svg", "STAGED INPUT", ["Era account/case data", "Dated simulation"]),
    "snowflake": ("Snowflake", 60, 590, 240, 150, "external-data.svg", "general/10801-icon-service-Files.svg", "EXTERNAL SOURCE", ["Six ordinary tables", "Synthetic scenario"]),
    "mirror": ("Native mirror", 370, 590, 270, 150, "fabric.svg", "fabric/microsoft-fabric.svg", "FABRIC MIRRORED DATABASE", ["Six selected tables", "Replication to OneLake"]),
    "lakehouse": ("One Lakehouse", 1030, 300, 360, 440, "fabric-lakehouse.svg", "fabric/fabric-lakehouse.svg", "RETAINED ENGINEERING ITEM", ["Tables/dbo: 11 curated Delta tables", "Tables/snowflake: 6 mirror shortcuts", "Files/raw: 4 unselected RTI shortcuts"]),
    "ontology": ("Generation 2 ontology", 1490, 330, 350, 175, "fabric.svg", "fabric/microsoft-fabric.svg", "SEMANTIC BINDINGS UPDATED", ["15 entities · keys + relationships", "One physical Lakehouse source", "Graph materialization not proven"]),
    "agent": ("Fabric data agent", 1490, 570, 350, 180, "fabric-data-agent.svg", "fabric/fabric-data-agent.svg", "PUBLICATION PENDING", ["One source · 17 semantic tables", "Ontology supplies context", "Queries underlying source"]),
    "client": ("Claude / MCP client", 60, 965, 270, 155, "browser.svg", "general/10783-icon-service-Browser.svg", "EXTERNAL CONSUMER", ["Native path has prior evidence", "Fresh cutover test pending"]),
    "entra": ("Microsoft Entra ID", 60, 1170, 270, 115, "entra-id.svg", "identity/10232-icon-service-App-Registrations.svg", "SIGN-IN + DELEGATED OBO", []),
    "mcp": ("Remote MCP", 400, 965, 310, 155, "azure-container-apps.svg", "other/02884-icon-service-Worker-Container-App.svg", "AZURE CONTAINER APPS", ["Validate caller, then delegate", "Owner-bound query jobs", "Submit and poll"]),
    "vault": ("Key Vault", 800, 1020, 300, 140, "key-vault.svg", "security/10245-icon-service-Key-Vaults.svg", "NSP ENFORCED", ["OBO credential · scoped RBAC"]),
    "jobs": ("Private Blob", 1150, 1020, 300, 140, "storage-account.svg", "storage/10086-icon-service-Storage-Accounts.svg", "NSP ENFORCED", ["Leases, results and expiry"]),
    "logs": ("Log Analytics", 1500, 1020, 340, 140, "log-analytics.svg", "analytics/00009-icon-service-Log-Analytics-Workspaces.svg", "NSP TRANSITION", ["Safe events · no business rows"]),
}
# Shared logical topology; explicit SVG paths keep the editorial layout uncluttered.
EDGES = [
    ("sources", "ingest", "Batch", "M300 375H370", 335, 356, False),
    ("ingest", "normalize", "Shape", "M640 375H710", 675, 356, False),
    ("crm", "normalize", "Staged input", "M825 510V450", 880, 484, False),
    ("normalize", "lakehouse", "", "M940 375H985V435H1030", 0, 0, False),
    ("snowflake", "mirror", "Replicate", "M300 665H370", 335, 647, False),
    ("mirror", "lakehouse", "6 internal table shortcuts", "M640 685H980V550H1030", 810, 710, False),
    ("ingest", "lakehouse", "OneLake availability → 4 Files/raw shortcuts", "M640 425H675V805H1210V740", 1000, 798, False),
    ("lakehouse", "ontology", "Bind", "M1390 410H1490", 1440, 390, False),
    ("ontology", "agent", "Context", "M1665 505V570", 1665, 542, False),
    ("agent", "lakehouse", "SQL query", "M1490 610H1440V550H1390", 1440, 638, False),
    ("client", "mcp", "/mcp", "M330 1040H400", 365, 1020, False),
    ("client", "entra", "Sign in", "M195 1120V1170", 250, 1149, True),
    ("mcp", "entra", "Delegated OBO", "M400 1080H365V1220H330", 440, 1250, True),
    ("mcp", "agent", "Delegated data-agent call", "M555 965V915H1665V750", 1100, 905, False),
    ("mcp", "vault", "", "M555 1120V1210H950V1160", 0, 0, True),
    ("mcp", "jobs", "Managed identity + scoped Azure RBAC", "M555 1210H1300V1160", 1100, 1240, True),
    ("mcp", "logs", "", "M1300 1210H1670V1160", 0, 0, True),
]


def esc(value): return html.escape(value, quote=True)


def image(name, x, y, size=48):
    data = base64.b64encode((HERE / "icons" / name).read_bytes()).decode()
    return f'<image x="{x}" y="{y}" width="{size}" height="{size}" href="data:image/svg+xml;base64,{data}" preserveAspectRatio="xMidYMid meet"/>'


def text(x, y, value, size=20, color=INK, weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{esc(value)}</text>'


def edge(path, label="", x=0, y=0, control=False):
    color = "#82958F" if control else BLUE
    result = f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.5" stroke-dasharray="{("4 6" if control else "8 6")}" marker-end="url(#{("controlArrow" if control else "arrow")})"/>'
    if label:
        width = len(label) * 8 + 16
        result += f'<rect x="{x-width/2}" y="{y-18}" width="{width}" height="25" rx="5" fill="#F7FAF9"/>'
        result += text(x, y, label, 15, color, 500, "middle")
    return result


def card(key):
    title,x,y,w,h,icon,_,badge,lines=NODES[key]
    output = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="white" stroke="#C9DCD5" stroke-width="1.4"/>'
    output += image(icon,x+18,y+19,44)
    size = 20 if w <= 270 else 23
    output += text(x+76,y+42,title,size,weight=600)
    output += text(x+20,y+77,badge,12,GREEN,700)
    for n,line in enumerate(lines):output += text(x+20,y+104+n*24,line,16,MUTED)
    return output


def lakehouse():
    _,x,y,w,h,icon,_,badge,_=NODES["lakehouse"]
    result=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="#E7F4EE" stroke="{GREEN}" stroke-width="2.5"/>'
    result+=image(icon,x+24,y+24,52)+text(x+92,y+55,"One Lakehouse",28,GREEN,700)
    result+=text(x+24,y+85,badge,13,GREEN,700)
    for top,title,body in [(410,"Tables / dbo","11 curated Delta tables"),(510,"Tables / snowflake","6 native-mirror shortcuts"),(610,"Files / raw","4 RTI inspection shortcuts")]:
        result+=f'<rect x="1050" y="{top}" width="320" height="80" rx="9" fill="white" stroke="#C7DED3"/>'
        result+=text(1068,top+29,title,21,GREEN,600)+text(1068,top+58,body,18,MUTED)
    result+=text(1210,719,"Files/raw is not agent-selected",15,MUTED,500,"middle")
    return result


def render_svg():
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1360" viewBox="0 0 1920 1360" role="img" aria-labelledby="title desc">',
        '<title id="title">One-Lakehouse Company Brain target architecture — consumer cutover pending</title>',
        '<desc id="desc">Batch engineering and staged CRM normalize into eleven dbo Delta tables. Native Snowflake mirroring supplies six table shortcuts in the same Lakehouse. Four raw KQL shortcuts are separate Files paths. Seventeen semantic tables bind to a fifteen-entity Generation 2 ontology and one data-agent source. The data plane is verified, but agent publication and legacy retirement are pending; native ontology MCP authorization remains blocked.</desc>',
        '<defs><pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".8" fill="#DCE8E2"/></pattern>',
        f'<marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8" fill="{BLUE}"/></marker>',
        '<marker id="controlArrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8" fill="#82958F"/></marker></defs>',
        '<g font-family="Segoe UI, Arial, sans-serif"><rect width="1920" height="1360" fill="#F7FAF9"/><rect width="1920" height="1360" fill="url(#dots)"/>',
        text(60,65,"One Lakehouse. Visible semantic bindings.",38,GREEN,700),
        text(60,102,"ARVELIS COMPANY BRAIN  /  FABRIC ENGINEERING REFERENCE",18,MUTED,600),
        text(1840,66,"Independent implementation",16,MUTED,500,"end"),
        text(1840,99,"7 November 2026 · cutover in progress",16,MUTED,400,"end"),
        '<rect x="44" y="136" width="1832" height="72" rx="12" fill="#FFF5E4" stroke="#E8D5AF"/>',
        text(66,163,"DATA PLANE VERIFIED",17,GREEN,700),text(340,163,"CONSUMER CUTOVER IN PROGRESS",17,"#8B5A13",700),
        text(66,191,"Ontology and refresh updated · agent publication pending · legacy items retained · native ontology MCP 401 remains open",18,INK),
        '<rect x="340" y="245" width="1520" height="610" rx="20" fill="#EFF7F3" stroke="#B8D9CA" stroke-dasharray="5 7"/>',
        text(364,274,"MICROSOFT FABRIC  /  ONE CONSUMER LAKEHOUSE",16,GREEN,700),
        '<rect x="370" y="955" width="1490" height="315" rx="18" fill="#F0F5FA" stroke="#C2D5E6" stroke-dasharray="5 7"/>',
        text(800,988,"AZURE QUERY SERVICE  /  SEPARATE FROM DATA REFRESH",16,BLUE,700)]
    for a,b,label,path,x,y,control in EDGES:parts.append(edge(path,label,x,y,control))
    for key in NODES:parts.append(lakehouse() if key=="lakehouse" else card(key))
    parts += [text(364,836,"Batch ingestion, mirror replication and raw OneLake availability have independent freshness and retention.",17,MUTED),
        text(800,1190,"Vault / Blob: NSP Enforced + subscription admission. Logs: Transition, not perimeter-enforced.",15,MUTED),
        edge("M60 1320H125"),text(140,1326,"Data / query flow",16,MUTED),edge("M345 1320H410",control=True),text(425,1326,"Identity / operations",16,MUTED),
        text(1840,1310,"Era Jira/CRM simulations · generated GitHub · synthetic Snowflake",16,INK,500,"end"),
        text(1840,1338,"Original Microsoft service icons · no Microsoft endorsement or production-readiness claim",15,MUTED,400,"end"),'</g></svg>']
    return '\n'.join(parts)


def render_builder():
    nodes=[]
    for key,(title,x,y,w,h,_,icon,badge,lines) in NODES.items():
        nodes.append({"id":key,"type":"azureNode","position":{"x":x,"y":y},
            "data":{"label":title,"iconPath":ICON_ROOT+icon,"description":" · ".join([badge]+lines)},
            "width":w,"height":h,"selected":False,"dragging":False})
    return {"nodes":nodes,"edges":[{"id":a+'-'+b,"source":a,"target":b,"type":"smoothstep","animated":True,"label":label or {("normalize", "lakehouse"): "11 curated Delta tables", ("mcp", "vault"): "OBO credential", ("mcp", "logs"): "Safe operational events"}[(a,b)],
        "style":{"stroke":"#82958F" if control else BLUE,"strokeWidth":2},"labelStyle":{"fill":MUTED,"fontSize":13},
        "labelBgStyle":{"fill":"#ffffff","fillOpacity":.94},"labelBgPadding":[8,4],"labelBgBorderRadius":4}
        for a,b,label,_,_,_,control in EDGES],"viewport":{"x":0,"y":0,"zoom":.65}}


def main():
    (HERE/'architecture.svg').write_text(render_svg(),encoding='utf-8')
    (HERE/'architecture.builder.json').write_text(json.dumps(render_builder(),indent=2)+'\n',encoding='utf-8')
    print('Wrote architecture.svg and architecture.builder.json')


if __name__=='__main__':main()
