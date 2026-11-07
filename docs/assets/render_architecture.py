#!/usr/bin/env python3
"""Render the single-Lakehouse architecture with original, attributed service SVGs.

Offline and reproducible. Consumers reach Fabric only through Fabric IQ MCP.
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
    "ontology": ("Generation 2 ontology", 1490, 330, 350, 175, "fabric.svg", "fabric/microsoft-fabric.svg", "BOUND TO ONE LAKEHOUSE", ["15 entities · keys + relationships", "One physical Lakehouse source", "Rules label synthetic domains"]),
    "agent": ("Fabric data agent", 1490, 570, 350, 180, "fabric-data-agent.svg", "fabric/fabric-data-agent.svg", "PUBLISHED · 17 TABLES", ["One Lakehouse datasource", "Ontology supplies context", "Serves the MCP agent tool"]),
    "client": ("Claude", 60, 985, 270, 155, "browser.svg", "general/10783-icon-service-Browser.svg", "DESKTOP OR CODE", ["Asks a business question", "Cites returned evidence"]),
    "entra": ("Microsoft Entra ID", 60, 1185, 270, 100, "entra-id.svg", "identity/10232-icon-service-App-Registrations.svg", "USER SIGN-IN · AZURE CLI", []),
    "bridge": ("Claude bridge", 400, 985, 300, 160, "external-data.svg", "general/10801-icon-service-Files.svg", "LOCAL STDIO · READ-ONLY", ["Allowlisted Fabric tools", "Fresh user token per call", "Labels synthetic sources"]),
    "agentmcp": ("Data agent MCP", 800, 985, 330, 160, "fabric-data-agent.svg", "fabric/fabric-data-agent.svg", "FABRIC IQ MCP · VERIFIED", ["Published agent tool", "Combined answer + CSV", "Fabric checks user access"]),
    "ontmcp": ("Ontology MCP", 1200, 985, 330, 160, "fabric.svg", "fabric/microsoft-fabric.svg", "FABRIC IQ MCP · PREVIEW", ["list_ontology_entities works", "ask_ontology still open", "Fabric checks user access"]),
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
    ("client", "bridge", "stdio", "M330 1060H400", 365, 1042, False),
    ("client", "entra", "az login", "M195 1140V1185", 250, 1168, True),
    ("bridge", "entra", "User token", "M400 1120H365V1235H330", 445, 1262, True),
    ("bridge", "agentmcp", "HTTPS", "M700 1060H800", 750, 1042, False),
    ("bridge", "ontmcp", "HTTPS", "M550 1145V1215H1365V1145", 960, 1240, False),
    ("agentmcp", "agent", "Agent tool call", "M965 985V915H1600V750", 1270, 905, False),
    ("ontmcp", "ontology", "Ontology tools", "M1365 985V940H1870V420H1840", 1700, 958, False),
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
        '<title id="title">One-Lakehouse Company Brain architecture with Fabric IQ MCP</title>',
        '<desc id="desc">Batch engineering and staged CRM normalize into eleven dbo Delta tables. Native Snowflake mirroring supplies six table shortcuts in the same Lakehouse. Four raw KQL shortcuts are separate Files paths. Seventeen semantic tables bind to a fifteen-entity Generation 2 ontology and one published data-agent source. Claude reaches the data agent and ontology through Microsoft-hosted Fabric IQ MCP endpoints via a local read-only bridge that uses the signed-in user token. The data-agent route was verified end to end on 7 November 2026; native ask_ontology remains open.</desc>',
        '<defs><pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".8" fill="#DCE8E2"/></pattern>',
        f'<marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8" fill="{BLUE}"/></marker>',
        '<marker id="controlArrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8" fill="#82958F"/></marker></defs>',
        '<g font-family="Segoe UI, Arial, sans-serif"><rect width="1920" height="1360" fill="#F7FAF9"/><rect width="1920" height="1360" fill="url(#dots)"/>',
        text(60,65,"One Lakehouse. Visible semantic bindings.",38,GREEN,700),
        text(60,102,"ARVELIS COMPANY BRAIN  /  FABRIC ENGINEERING REFERENCE",18,MUTED,600),
        text(1840,66,"Independent implementation",16,MUTED,500,"end"),
        text(1840,99,"7 November 2026 · verified end to end",16,MUTED,400,"end"),
        '<rect x="44" y="136" width="1832" height="72" rx="12" fill="#E7F4EE" stroke="#B8D9CA"/>',
        text(66,163,"VERIFIED END TO END",17,GREEN,700),text(330,163,"OPEN: NATIVE ask_ontology",17,"#8B5A13",700),
        text(66,191,"Agent published with 17 tables · binding readback passed · Claude answered combined questions through Fabric IQ MCP · legacy items await retirement review",18,INK),
        '<rect x="340" y="245" width="1520" height="610" rx="20" fill="#EFF7F3" stroke="#B8D9CA" stroke-dasharray="5 7"/>',
        text(364,274,"MICROSOFT FABRIC  /  ONE CONSUMER LAKEHOUSE",16,GREEN,700),
        '<rect x="770" y="960" width="1090" height="300" rx="18" fill="#F0F5FA" stroke="#C2D5E6" stroke-dasharray="5 7"/>',
        text(1100,1290,"FABRIC IQ MCP  /  MICROSOFT-HOSTED ENDPOINTS ON api.fabric.microsoft.com",16,BLUE,700,"middle")]
    for a,b,label,path,x,y,control in EDGES:parts.append(edge(path,label,x,y,control))
    for key in NODES:parts.append(lakehouse() if key=="lakehouse" else card(key))
    parts += [text(364,836,"Batch ingestion, mirror replication and raw OneLake availability have independent freshness and retention.",17,MUTED),
        text(1700,1030,"No hosted service.",16,INK,600,"middle"),text(1700,1056,"No stored secrets.",16,INK,600,"middle"),
        text(1700,1090,"Fabric enforces each",15,MUTED,400,"middle"),text(1700,1112,"user's item permissions.",15,MUTED,400,"middle"),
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
    return {"nodes":nodes,"edges":[{"id":a+'-'+b,"source":a,"target":b,"type":"smoothstep","animated":True,"label":label or {("normalize", "lakehouse"): "11 curated Delta tables"}[(a,b)],
        "style":{"stroke":"#82958F" if control else BLUE,"strokeWidth":2},"labelStyle":{"fill":MUTED,"fontSize":13},
        "labelBgStyle":{"fill":"#ffffff","fillOpacity":.94},"labelBgPadding":[8,4],"labelBgBorderRadius":4}
        for a,b,label,_,_,_,control in EDGES],"viewport":{"x":0,"y":0,"zoom":.65}}


def main():
    (HERE/'architecture.svg').write_text(render_svg(),encoding='utf-8')
    (HERE/'architecture.builder.json').write_text(json.dumps(render_builder(),indent=2)+'\n',encoding='utf-8')
    print('Wrote architecture.svg and architecture.builder.json')


if __name__=='__main__':main()
