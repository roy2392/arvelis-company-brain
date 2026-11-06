#!/usr/bin/env python3
"""Render the reviewed architecture from local, attributed service SVGs.

No network or credentials are needed. Microsoft icons remain unmodified and
embedded by reference as base64 image content; they retain their own terms.
"""

from __future__ import annotations

import base64
import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ICON_ROOT = "/Azure_Public_Service_Icons/Icons/"
BLUE = "#1764b4"
INK = "#15324d"
MUTED = "#536a80"


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def image(name: str, x: int, y: int, size: int = 48) -> str:
    data = base64.b64encode((HERE / "icons" / name).read_bytes()).decode()
    return (
        f'<image x="{x}" y="{y}" width="{size}" height="{size}" '
        f'href="data:image/svg+xml;base64,{data}" preserveAspectRatio="xMidYMid meet"/>'
    )


def text(x: int, y: int, value: str, size: int = 20, color: str = INK,
         weight: int = 400, anchor: str = "start") -> str:
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{esc(value)}</text>')


def card(x: int, y: int, w: int, h: int, title: str, lines: list[str],
         icon: str, badge: str = "", heading_size: int = 23) -> str:
    parts = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" '
             'fill="white" stroke="#c8d6e5" stroke-width="1.5" filter="url(#shadow)"/>',
             image(icon, x + 20, y + 20),
             text(x + 82, y + 44, title, heading_size, weight=600)]
    if badge:
        parts.append(text(x + 82, y + 69, badge, 15, MUTED, 600))
    for i, line in enumerate(lines):
        parts.append(text(x + 22, y + 100 + i * 26, line, 19, MUTED))
    return "".join(parts)


def line(path: str, label: str = "", label_x: int = 0, label_y: int = 0,
         control: bool = False) -> str:
    color = "#8398ad" if control else BLUE
    dash = "4 7" if control else "8 6"
    parts = [f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.5" '
             f'stroke-dasharray="{dash}" marker-end="url(#{"controlArrow" if control else "arrow"})"/>']
    if label:
        width = len(label) * 8.9 + 16
        parts.append(f'<rect x="{label_x - width / 2}" y="{label_y - 19}" '
                     f'width="{width}" height="27" rx="6" fill="#f7fafd"/>')
        parts.append(text(label_x, label_y, label, 16, color, 500, "middle"))
    return "".join(parts)


def render_svg() -> str:
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1240" viewBox="0 0 1920 1240" role="img" aria-labelledby="title desc">',
        '<title id="title">Arvelis Company Brain remote MCP reference architecture</title>',
        '<desc id="desc">Claude signs in with Entra ID and calls a remote MCP on Azure Container Apps. Delegated on-behalf-of authentication preserves the user’s access to Fabric ontology and data-agent endpoints. Fabric connects engineering and Snowflake lakehouses. Network Security Perimeter associations enforce Key Vault and Storage access through a subscription rule plus scoped RBAC. Log Analytics uses Transition mode and is not perimeter-enforced. Source ingestion and synthetic data provenance remain explicit.</desc>',
        '<defs><pattern id="dots" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#dce6ef"/></pattern>',
        '<filter id="shadow" x="-10%" y="-10%" width="120%" height="130%"><feDropShadow dx="0" dy="3" stdDeviation="5" flood-color="#264e78" flood-opacity=".06"/></filter>',
        f'<marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8" fill="{BLUE}"/></marker>',
        '<marker id="controlArrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8" fill="#8398ad"/></marker></defs>',
        '<g font-family="Segoe UI, Inter, Arial, sans-serif">',
        '<rect width="1920" height="1240" fill="#f7fafd"/><rect width="1920" height="1240" fill="url(#dots)"/>',
        '<rect x="42" y="34" width="1836" height="84" rx="16" fill="white" stroke="#dce6ef"/>',
        text(70, 72, "ARVELIS COMPANY BRAIN", 27, weight=700),
        text(70, 101, "Remote MCP · delegated access · source-grounded business answers", 20, MUTED),
        text(1844, 73, "REFERENCE ARCHITECTURE", 17, BLUE, 700, "end"),
        text(1844, 99, "Deployment verification tracked separately", 16, MUTED, 400, "end"),
        '<rect x="390" y="285" width="750" height="610" rx="22" fill="#eef5ff" stroke="#b8cde7" stroke-dasharray="5 7"/>',
        '<rect x="1170" y="285" width="650" height="610" rx="22" fill="#eff9f6" stroke="#b5d8cd" stroke-dasharray="5 7"/>',
        text(414, 316, "AZURE RUNTIME · WEST US TARGET", 16, BLUE, 700),
        text(1193, 316, "MICROSOFT FABRIC · CLIENT WORKSPACE", 16, "#276d59", 700),
        '<rect x="402" y="607" width="726" height="195" rx="14" fill="#e5eefb" stroke="#8faacc" stroke-dasharray="4 5"/>',
        line("M340 420H500", "HTTPS /mcp", 420, 402),
        line("M205 330V197H500", "sign in", 350, 187, True),
        line("M705 330V250", "delegated OBO", 815, 272, True),
        line("M910 420H1200", "read-only Fabric MCP", 1055, 402),
        line("M1337 650V520", "bindings", 1337, 589),
        line("M1652 650V520", "bindings", 1652, 589),
        line("M590 510V565H527V620", "secret", 527, 592, True),
        line("M705 510V565H767V620", "owner-bound jobs", 765, 592, True),
        line("M815 510V565H1007V620", "safe events", 1007, 592, True),
        line("M370 1030H440", "ingest", 404, 1013),
        line("M740 1030H1080V850H1337V810", "typed snapshot", 925, 1013),
        line("M1450 1030H1515", "copy", 1482, 1013),
        line("M1652 960V810", "typed rows", 1652, 925),
        card(70, 330, 270, 180, "Claude / MCP client", ["Remote connection", "No local bridge required"], "browser.svg", "EXTERNAL CLIENT", 19),
        card(500, 140, 410, 110, "Microsoft Entra ID", [], "entra-id.svg", "CLAUDE + API · OPTIONAL TEST CLIENT"),
        card(500, 330, 410, 180, "Azure Container Apps", ["Company Brain · Streamable HTTP", "Validate caller → delegate → query", "Short calls + asynchronous polling"], "azure-container-apps.svg", "AUTHENTICATED /mcp ENDPOINT"),
        card(1200, 330, 590, 190, "Fabric IQ ontology + data agent", ["Published knowledge, rules, and selected data", "Upstream calls carry the caller’s delegated token", "Fabric enforces the user’s permissions"], "fabric-data-agent.svg", "READ-ONLY TOOLS · PREVIEW DEPENDENCIES"),
        card(420, 620, 215, 150, "Key Vault", ["OBO credential", "NSP Enforced"], "key-vault.svg", heading_size=20),
        card(660, 620, 215, 150, "Private Blob", ["Leases + results", "NSP Enforced"], "storage-account.svg", heading_size=20),
        card(900, 620, 215, 150, "Log Analytics", ["Safe operations", "NSP Transition"], "log-analytics.svg", heading_size=18),
        text(765, 791, "Network Security Perimeter · Vault/Blob enforced · Logs not enforced", 15, INK, 600, "middle"),
        image("managed-identity.svg", 430, 811, 38),
        text(482, 834, "Subscription-wide network rule + identity-scoped Azure RBAC", 18, INK, 600),
        image("container-registry.svg", 430, 854, 26),
        text(482, 874, "Immutable container image from Azure Container Registry", 16, MUTED),
        card(1200, 650, 275, 160, "Engineering lakehouse", ["Jira + CRM snapshots", "Synthetic GitHub tables"], "fabric-lakehouse.svg", heading_size=17),
        card(1515, 650, 275, 160, "Snowflake lakehouse", ["Six business tables", "287 labeled demo rows"], "fabric-lakehouse.svg", heading_size=17),
        image("onelake.svg", 1410, 839, 34),
        text(1458, 865, "OneLake · exact keys and provenance", 17, "#276d59", 600),
        card(60, 960, 310, 150, "Engineering sources", ["Era Jira + Salesforce", "Generated GitHub activity"], "external-data.svg", "EXTERNAL DEMO DATA", 21),
        card(440, 960, 300, 150, "Fabric ingestion", ["Pipelines + Eventhouse", "Normalize and materialize"], "fabric-pipeline.svg", "PIPELINES + EVENTHOUSE", 21),
        card(1180, 960, 270, 150, "Snowflake", ["Scoped read-only identity", "Six synthetic tables"], "external-data.svg", "EXTERNAL SOURCE", 22),
        card(1515, 960, 275, 150, "Fabric Copy pipeline", ["Staged copy + conversion", "Content and type checks"], "fabric-pipeline.svg", "TYPED INGESTION", 18),
        '<rect x="42" y="1144" width="1836" height="66" rx="14" fill="white" stroke="#dce6ef"/>',
        line("M70 1175H135"),
        text(150, 1182, "Query / data flow", 17, MUTED),
        line("M360 1175H425", control=True),
        text(440, 1182, "Identity / operations", 17, MUTED),
        text(1840, 1174, "All included business data is demonstration data.", 17, INK, 600, "end"),
        text(1840, 1198, "Independent project · Microsoft icons used under their architecture terms", 15, MUTED, 400, "end"),
        '</g></svg>',
    ]
    return "\n".join(parts)


def render_builder() -> dict:
    entries = [
        ("client", "Claude / MCP client (external)", 70, 330, "general/10783-icon-service-Browser.svg"),
        ("entra", "Microsoft Entra ID OAuth apps", 500, 140, "identity/10232-icon-service-App-Registrations.svg"),
        ("mcp", "Remote MCP — Azure Container Apps", 500, 330, "other/02884-icon-service-Worker-Container-App.svg"),
        ("ontology", "Fabric IQ ontology", 1200, 330, "fabric/microsoft-fabric.svg"),
        ("agent", "Published Fabric data agent", 1520, 330, "fabric/fabric-data-agent.svg"),
        ("vault", "Azure Key Vault — NSP Enforced; PNA disabled", 420, 620, "security/10245-icon-service-Key-Vaults.svg"),
        ("jobs", "Private Blob — NSP Enforced; PNA disabled", 710, 620, "storage/10086-icon-service-Storage-Accounts.svg"),
        ("logs", "Log Analytics — NSP Transition, not enforced", 1000, 620, "analytics/00009-icon-service-Log-Analytics-Workspaces.svg"),
        ("engineering", "Engineering lakehouse", 1300, 650, "fabric/fabric-lakehouse.svg"),
        ("landing", "Snowflake landing lakehouse", 1610, 650, "fabric/fabric-lakehouse.svg"),
        ("sources", "External: Era Jira, CRM + synthetic GitHub", 60, 960, "general/10801-icon-service-Files.svg"),
        ("ingest", "Fabric pipelines + Eventhouse", 440, 960, "fabric/fabric-eventhouse.svg"),
        ("snowflake", "External: Snowflake demo schema", 1190, 960, "general/10801-icon-service-Files.svg"),
        ("copy", "Fabric Snowflake Copy pipeline", 1610, 960, "fabric/fabric-data-pipeline.svg"),
    ]
    links = [
        ("client", "entra", "Sign in"), ("client", "mcp", "HTTPS /mcp"),
        ("mcp", "entra", "Delegated OBO"), ("mcp", "ontology", "Delegated read-only tools"),
        ("mcp", "agent", "Delegated read-only tools"), ("mcp", "vault", "NSP subscription rule + scoped RBAC"),
        ("mcp", "jobs", "NSP + scoped RBAC; owned jobs"), ("mcp", "logs", "Safe events; normal Azure RBAC"),
        ("engineering", "ontology", "Bound entities"), ("landing", "ontology", "Bound entities"),
        ("engineering", "agent", "Selected tables"), ("landing", "agent", "Selected tables"),
        ("ontology", "agent", "Context source"), ("sources", "ingest", "Ingest"),
        ("ingest", "engineering", "Materialize snapshot"), ("snowflake", "copy", "Scoped reader"),
        ("copy", "landing", "Typed rows"),
    ]
    return {
        "nodes": [{"id": i, "type": "azureNode", "position": {"x": x, "y": y},
                   "data": {"label": label, "iconPath": ICON_ROOT + icon},
                   "width": 250, "height": 130, "selected": False, "dragging": False}
                  for i, label, x, y, icon in entries],
        "edges": [{"id": f"{a}-{b}", "source": a, "target": b,
                   "type": "smoothstep", "animated": True, "label": label,
                   "style": {"stroke": BLUE, "strokeWidth": 2},
                   "labelStyle": {"fill": MUTED, "fontSize": 13},
                   "labelBgStyle": {"fill": "#ffffff", "fillOpacity": 0.94},
                   "labelBgPadding": [8, 4], "labelBgBorderRadius": 4}
                  for a, b, label in links],
        "viewport": {"x": 0, "y": 0, "zoom": 0.65},
    }


def main() -> None:
    (HERE / "architecture.svg").write_text(render_svg(), encoding="utf-8")
    (HERE / "architecture.builder.json").write_text(
        json.dumps(render_builder(), indent=2) + "\n", encoding="utf-8")
    print("Wrote architecture.svg and architecture.builder.json")


if __name__ == "__main__":
    main()
