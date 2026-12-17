"""Keep the approved operation within the gateway policy size limit using immutable, content-addressed fragments."""

import hashlib
import html
from xml.etree import ElementTree
from caldova.gateway import ARM, SERVICE, VER, call, check


def name(part, xml):
    return (
        "checkout-review-" + part + "-" + hashlib.sha256(xml.encode()).hexdigest()[:12]
    )


def include(part, xml):
    return f'<include-fragment fragment-id="{name(part, xml)}" />'


def normalized(xml):
    """Normalize APIM's additional escaping and XML whitespace on GET."""

    def text(value):
        return (
            html.unescape(value or "")
            .strip()
            .replace("\r\n", "\n")
            .replace("\n", " ")
            .replace("\t", " ")
        )

    def walk(node):
        return (
            node.tag,
            sorted((k, text(v)) for k, v in node.attrib.items()),
            text(node.text),
            text(node.tail),
            [walk(c) for c in node],
        )

    return walk(ElementTree.fromstring(xml))


def ensure_fragments(apply=False):
    from .index import parts

    for part, xml in parts().items():
        label = name(part, xml)
        url = SERVICE + "/policyFragments/" + label + VER
        expected = {
            "description": "Caldova Checkout private read " + label,
            "value": "<fragment>" + xml + "</fragment>",
            "format": "rawxml",
        }
        check(len(expected["value"].encode()) < 16384, "Fragment too large")
        before = call(ARM, url, optional=True)
        if not before and apply:
            call(
                ARM,
                url,
                {"properties": expected},
                "PUT",
                headers={"If-None-Match": "*"},
            )
            before = call(ARM, url)
        check(
            before
            and before["properties"]["description"] == expected["description"]
            and normalized(before["properties"]["value"])
            == normalized(expected["value"]),
            "Unexpected fragment",
        )
        print(label, "verified")
