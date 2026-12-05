#!/usr/bin/env python3
"""Compares the served FastAPI OpenAPI route set to docs/api-contract.md.

Depends on: a running parity backend and the repository API contract.
Exports: a CLI exit code; 0 means both route sets match, 1 means they differ,
and 2 means the served OpenAPI document could not be retrieved.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

METHOD_PATH_PATTERN = re.compile(r"- \*\*Method / Path:\*\*\s*`([A-Z]+)\s+([^`]+)`")
TABLE_PATTERN = re.compile(r"\|\s*(?:Public|Student|Doctor|Dept Admin|Dean)\s*\|\s*(GET|POST|PUT|PATCH|DELETE)\s*\|\s*`([^`]+)`")
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def normalize_path(path: str) -> str:
    """Normalizes variable parameter names so contract and OpenAPI paths compare structurally."""
    return re.sub(r"\{[^}]+\}", "{id}", path.split("?", maxsplit=1)[0].strip())


def parse_contract_routes(contract_path: Path) -> set[tuple[str, str]]:
    """Extracts every documented route because the contract is the public parity reference."""
    content = contract_path.read_text(encoding="utf-8")
    matches = list(METHOD_PATH_PATTERN.finditer(content)) + list(TABLE_PATTERN.finditer(content))
    return {(match.group(1), normalize_path(match.group(2))) for match in matches}


def fetch_openapi_routes(openapi_url: str) -> set[tuple[str, str]]:
    """Loads the served OpenAPI JSON and returns API routes excluding framework metadata."""
    with urlopen(openapi_url, timeout=5) as response:  # noqa: S310 - local user-provided parity URL
        document = json.load(response)
    return {
        (method.upper(), normalize_path(path))
        for path, operations in document.get("paths", {}).items()
        for method in operations
        if method.lower() in HTTP_METHODS
    }


def print_route_table(contract_routes: set[tuple[str, str]], served_routes: set[tuple[str, str]]) -> None:
    """Prints one auditable status row per route for the Gate 1 report."""
    all_routes = sorted(contract_routes | served_routes)
    print("METHOD  PATH                                             STATUS")
    for method, path in all_routes:
        in_contract = (method, path) in contract_routes
        in_server = (method, path) in served_routes
        status = "implemented" if in_contract and in_server else "missing from server" if in_contract else "undocumented on server"
        print(f"{method:<7} {path:<48} {status}")


def main() -> int:
    """Runs the route-set comparison and returns a CI-friendly result code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--openapi-url", default="http://127.0.0.1:8000/openapi.json")
    parser.add_argument("--contract", default="docs/api-contract.md")
    arguments = parser.parse_args()
    contract_routes = parse_contract_routes(Path(arguments.contract))
    try:
        served_routes = fetch_openapi_routes(arguments.openapi_url)
    except (URLError, TimeoutError, json.JSONDecodeError) as error:
        print(f"ERROR: unable to read served OpenAPI: {error}", file=sys.stderr)
        return 2
    print_route_table(contract_routes, served_routes)
    return 0 if contract_routes == served_routes else 1


if __name__ == "__main__":
    raise SystemExit(main())
