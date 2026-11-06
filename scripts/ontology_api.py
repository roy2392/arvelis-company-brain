"""Compatibility wrapper for the shared scoped Fabric client."""
from fabric_api import token, request, BASE, WS


def api(method, path, body=None):
    url = path if path.startswith("https://") else BASE + path
    return request(method, url, body)
