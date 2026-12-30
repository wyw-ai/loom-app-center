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


def text(value, path, limit=500):
    require(isinstance(value, str) and 0 < len(value) <= limit and value.strip() == value
            and value.isprintable(), f"{path}: expected text of 1–{limit} characters")
    return value


def key(value, path):
    require(KEY.fullmatch(text(value, path)), f"{path}: invalid identifier")
    return value


def names(values, path):
    require(isinstance(values, list) and 0 < len(values) <= 128, f"{path}: expected 1–128 values")
    for value in values:
        key(value, path)
    require(len(set(values)) == len(values), f"{path}: duplicate entries")
    return set(values)


def check_source(source, app, official):
    fields(source, f"{app}.source", "official" if official else "", "repository manifest image")
    if official:
        require(source["official"] == app, f"{app}: mismatched official selector")
    require(("repository" in source) != ("image" in source), f"{app}: choose one upstream")
    if "image" in source:
        image = text(source["image"], app, 256)
        require("manifest" not in source and IMAGE.fullmatch(image) and not image.endswith(":latest"),
                f"{app}: use an explicit image tag or digest")
        return
    url = text(source["repository"], app)
    require(REPO.fullmatch(url), f"{app}: expected a GitHub repository URL")
    if url.startswith("https://github.com/wyw-ai/") or "manifest" in source:
        path = text(source.get("manifest"), f"{app}.source.manifest", 256)
        require(re.fullmatch(r"(?:[a-z0-9][a-z0-9_.-]*/)*deployment\.yaml", path),
                f"{app}: expected a relative deployment.yaml path")


def check_item(row, path, official):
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
        check_source(row["source"], app, official)
    else:
        names(row[FIELDS[kind]], f"{app}.{FIELDS[kind]}")
    return app


def check_members(items):
    """Check every edge. Reusing a sub-suite from different suites is valid."""
    depths = {}
    active = set()

    def visit(name):
        require(name not in active, f"{name}: cycle in suite")
        if name in depths:
            return depths[name]
        active.add(name)
        row = items[name]
        depth = 1
        for member in row.get("members", []):
            require(member in items, f"{name}: unknown member {member}")
            require(set(row["platforms"]) <= set(items[member]["platforms"]),
                    f"{name}: incompatible platform for {member}")
            depth = max(depth, 1 + visit(member))
            require(depth <= 12, f"{name}: suite nesting exceeds 12 levels")
        active.remove(name)
        depths[name] = depth
        return depth

    for name in items:
        visit(name)


def validate(raw):
    require(len(raw) <= 1024 * 1024, "catalog exceeds 1 MiB")
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    fields(doc, "catalog", "version id name items")
    require(type(doc["version"]) is int and doc["version"] == 1, "expected catalog v1")
    key(doc["id"], "catalog.id")
    text(doc["name"], "catalog.name", 100)
    require(isinstance(doc["items"], list) and 0 < len(doc["items"]) <= 500, "expected 1–500 items")
    items = {}
    for pos, row in enumerate(doc["items"]):
        ident = check_item(row, f"items[{pos}]", doc["id"] == "loom")
        require(ident not in items, f"duplicate item: {ident}")
        items[ident] = row
    check_members(items)
    return doc


def registry_recipes(raw):
    require(len(raw) <= 1024 * 1024, "registry.json exceeds 1 MiB")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    fields(data, "registry", "version repositories")
    rows = data["repositories"]
    require(type(data["version"]) is int and data["version"] == 1 and isinstance(rows, list)
            and 0 < len(rows) <= 128, "invalid registry catalog")
    seen, recipes = set(), set()
    for row in rows:
        fields(row, "registry source", "repository packages")
        url = text(row["repository"], "repository")
        require(REPO.fullmatch(url) and url not in seen, "duplicate or invalid registry repository")
        seen.add(url)
        entries = row["packages"]
        require(isinstance(entries, list) and 0 < len(entries) <= 128, "invalid registry packages")
        for value in entries:
            kind, sep, name = text(value, "package").partition("/")
            require(kind in ("app", "bundle") and sep and KEY.fullmatch(name), "invalid package identity")
            require((url, value) not in recipes, "duplicate package")
            recipes.add((url, value))
    return recipes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, default=CATALOG)
    args = parser.parse_args()
    try:
        raw = args.file.read_bytes()
        doc = validate(raw)
        if args.file.resolve() == CATALOG.resolve():
            registry_recipes(CATALOG.with_name("registry.json").read_bytes())
    except (ValueError, OSError, RecursionError) as error:
        parser.error(str(error))
    print(json.dumps(dict(id=doc["id"], items=Counter(row["kind"] for row in doc["items"]),
                          sha256=hashlib.sha256(raw).hexdigest())))


if __name__ == "__main__":
    main()
