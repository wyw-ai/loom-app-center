"""Offline publisher checks for the official catalog. Never execute code from a source."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


CATALOG = Path(__file__).with_name("catalog.json")
KEY = re.compile(r"[a-z][a-z0-9._-]{0,62}")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
REPO = re.compile(r"https://github\.com/[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9._-]*")
IMAGE = re.compile(
    r"(?:[a-z0-9][a-z0-9_.-]*/)*[a-z0-9][a-z0-9_.-]*"
    r"(?::[A-Za-z0-9_][\w.-]{0,127}|@sha256:[a-f0-9]{64})",
    re.ASCII,
)
COMMON = "id kind name description category version icon platforms requirements"
FIELDS = {"app": "group source", "toolkit": "requires", "suite": "members"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def fields(obj, path, required, optional=""):
    require(isinstance(obj, dict), f"{path}: expected object")
    keys = set(required.split())
    diff = (keys - obj.keys()) | (obj.keys() - keys - set(optional.split()))
    require(not diff, f"{path}: missing or unexpected fields {sorted(diff)}")


def text(value, path):
    require(isinstance(value, str) and value.strip() and value.isprintable(), f"{path}: expected text")
    return value


def key(value, path):
    require(KEY.fullmatch(text(value, path)), f"{path}: invalid identifier")
    return value


def names(values, path):
    require(isinstance(values, list) and values, f"{path}: expected a nonempty list")
    for value in values:
        key(value, path)
    require(len(set(values)) == len(values), f"{path}: duplicate entries")
    return set(values)


def check_source(source, app):
    fields(source, f"{app}.source", "official", "repository manifest image")
    require(source["official"] == app, f"{app}: mismatched official selector")
    require(("repository" in source) != ("image" in source), f"{app}: choose one upstream")
    if "image" in source:
        image = text(source["image"], app)
        require("manifest" not in source and IMAGE.fullmatch(image) and not image.endswith(":latest"),
                f"{app}: use an explicit image tag or digest")
        return
    url = text(source["repository"], app)
    require(REPO.fullmatch(url), f"{app}: expected a GitHub repository URL")
    if url.startswith("https://github.com/wyw-ai/") or "manifest" in source:
        path = text(source.get("manifest"), f"{app}.source.manifest")
        require(re.fullmatch(r"(?:[a-z0-9][a-z0-9_.-]*/)*deployment\.yaml", path),
                f"{app}: expected a relative deployment.yaml path")


def check_item(row, path):
    require(isinstance(row, dict), f"{path}: expected item")
    app = key(row.get("id"), f"{path}.id")
    kind = text(row.get("kind"), f"{app}.kind")
    require(kind in FIELDS, f"{app}: unknown kind")
    fields(row, app, f"{COMMON} {FIELDS[kind]}", "launch" if kind == "app" else "")
    for field in ("name", "category", "description", "requirements"):
        text(row[field], f"{app}.{field}")
    key(row["icon"], f"{app}.icon")
    require(VERSION.fullmatch(text(row["version"], app)), f"{app}: expected x.y.z")
    platforms = names(row["platforms"], f"{app}.platforms")
    require(platforms <= {"linux", "windows"}, f"{app}: unexpected platform")
    if kind == "app":
        require(row["group"] in ("loom", "infra"), f"{app}: invalid group")
        if "launch" in row:
            text(row["launch"], f"{app}.launch")
        check_source(row["source"], app)
    else:
        names(row[FIELDS[kind]], f"{app}.{FIELDS[kind]}")
    return app


def check_members(items):
    """Check every edge. Reusing a sub-suite from different suites is valid."""
    visited = set()
    active = set()

    def visit(name):
        require(name not in active, f"{name}: cycle in suite")
        if name in visited:
            return
        active.add(name)
        row = items[name]
        for member in row.get("members", []):
            require(member in items, f"{name}: unknown member {member}")
            require(set(row["platforms"]) <= set(items[member]["platforms"]),
                    f"{name}: incompatible platform for {member}")
            visit(member)
        active.remove(name)
        visited.add(name)

    for name in items:
        visit(name)


def validate(raw):
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    fields(doc, "catalog", "version id name items")
    require(type(doc["version"]) is int and doc["version"] == 1, "expected catalog v1")
    key(doc["id"], "catalog.id")
    text(doc["name"], "catalog.name")
    require(isinstance(doc["items"], list) and doc["items"], "expected nonempty items")
    items = {}
    for pos, row in enumerate(doc["items"]):
        ident = check_item(row, f"items[{pos}]")
        require(ident not in items, f"duplicate item: {ident}")
        items[ident] = row
    check_members(items)
    return doc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, default=CATALOG)
    args = parser.parse_args()
    try:
        raw = args.file.read_bytes()
        doc = validate(raw)
    except (ValueError, OSError, RecursionError) as error:
        parser.error(str(error))
    print(json.dumps(dict(id=doc["id"], items=Counter(row["kind"] for row in doc["items"]),
                          sha256=hashlib.sha256(raw).hexdigest())))


if __name__ == "__main__":
    main()
