"""Contract tests and a regression check for the official DevOps templates."""

import copy
import json
import unittest

from check_catalog import CATALOG, validate, registry_recipes


class RegistryTests(unittest.TestCase):
    def test_public_build_sources(self):
        recipes = registry_recipes(CATALOG.with_name("registry.json").read_bytes())
        oi = "https://github.com/wyw-ai/loom-oi"
        for item in ("app/filesystem", "app/workspace", "bundle/workspace"):
            self.assertIn((oi, item), recipes)
        allowed = {"loom-oi", "loom-chat", "loom-devops-use", "loom-oi-apps"}
        self.assertEqual({url for url, _ in recipes}, {"https://github.com/wyw-ai/" + r for r in allowed})

    def test_only_declarative_recipes(self):
        repo = "https://github.com/example/p"
        row = dict(repository=repo, packages=["app/x"])
        for bad in (dict(row, argv=["run"]), dict(row, packages=["app/x", "app/x"]),
                    dict(row, packages=["app/../x"]), dict(row, repository="file:///tmp")):
            with self.assertRaises(ValueError):
                registry_recipes(json.dumps(dict(version=1, repositories=[bad])).encode())


def check(doc):
    return validate(json.dumps(doc, ensure_ascii=False).encode("utf-8"))


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.raw = CATALOG.read_bytes()
        self.doc = validate(self.raw)
        self.items = {row["id"]: row for row in self.doc["items"]}

    def test_official_catalog(self):
        self.assertEqual((self.doc["id"], self.doc["name"]), ("loom", "Loom 官方"))
        apps = {key: row["group"] for key, row in self.items.items() if row["kind"] == "app"}
        loom = "ra ois devops oic chat registry"
        infra = "postgres redis nginx caddy frps frpc alist"
        self.assertEqual(apps, dict.fromkeys(loom.split(), "loom") | dict.fromkeys(infra.split(), "infra"))
        for key in ("registry", "chat"):
            self.assertTrue(self.items[key]["launch"])

    def test_reviewed_public_upstreams(self):
        # Require review when adding or redirecting a GitHub source.
        repos = {key: row["source"]["repository"] for key, row in self.items.items()
                 if "repository" in row.get("source", {})}
        self.assertEqual(repos, {
            "ra": "https://github.com/wyw-ai/loom-remote-agent",
            "ois": "https://github.com/wyw-ai/loom-oi",
            "oic": "https://github.com/wyw-ai/loom-oi",
            "registry": "https://github.com/wyw-ai/loom-oi",
            "devops": "https://github.com/wyw-ai/loom-devops-use",
            "chat": "https://github.com/wyw-ai/loom-chat",
            "frps": "https://github.com/fatedier/frp",
            "frpc": "https://github.com/fatedier/frp",
        })

    def test_loom_members(self):
        expected = "postgres redis ois oic registry ra chat devops".split()
        self.assertEqual(self.items["loom-full"]["members"], expected)
        self.assertEqual(self.items["loom-collaboration"]["members"], ["loom-minimal", "chat"])
        self.assertEqual(self.items["loom-minimal"]["members"], "postgres redis ois oic ra".split())

    def test_machine_contracts(self):
        for name, platform, requires in (
            ("docker-host", "linux", "docker compose executor"),
            ("windows-builder", "windows", "git python oic build-use msvc"),
        ):
            with self.subTest(name=name):
                self.assertEqual(self.items[name]["platforms"], [platform])
                self.assertEqual(self.items[name]["requires"], requires.split())

    def test_duplicate_keys_and_invalid_encoding(self):
        for raw in (b'{"id":"a","id":"a"}', b'{"a":{"id":"a","id":"b"}}'):
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                validate(raw)
        with self.assertRaises(ValueError):
            validate(b"\xff" + self.raw)

    def test_bad_item(self):
        for patch in ({"kind": "command"}, {"name": " "}, {"version": "latest"},
                      {"id": "../ra"}, {"platforms": []}, {"group": "any"},
                      {"command": "test"}, {"token": "test"}, {"platforms": ["linux", "linux"]}):
            with self.subTest(patch=patch):
                doc = copy.deepcopy(self.doc)
                doc["items"][0].update(patch)
                with self.assertRaises(ValueError):
                    check(doc)
        self.doc["items"].append(self.doc["items"][0])
        with self.assertRaisesRegex(ValueError, "duplicate item"):
            check(self.doc)

    def test_bad_source(self):
        for patch in (
            {"official": "chat"}, {"image": "redis:7"}, {"manifest": "../deploy/deployment.yaml"},
            {"repository": "https://example.org/a/b"}, {"repository": "https://github.com/a/b?ref=main"},
            {"repository": "https://login@github.com/a/b"}, {"script": "test"},
        ):
            with self.subTest(patch=patch):
                doc = copy.deepcopy(self.doc)
                doc["items"][0]["source"].update(patch)
                with self.assertRaises(ValueError):
                    check(doc)
        for image in ("", "redis", "redis:latest", "redis@sha256:abc", "redis:7 --flag"):
            with self.subTest(image=image):
                self.items["redis"]["source"]["image"] = image
                with self.assertRaises(ValueError):
                    check(self.doc)

    def test_bad_members(self):
        for members in ([], ["missing"], ["ra", "ra"], ["windows-builder"], ["loom-collaboration"]):
            with self.subTest(members=members):
                self.items["loom-minimal"]["members"] = members
                with self.assertRaises(ValueError):
                    check(self.doc)

    def test_suites_are_source_local(self):
        for patch in ({"members": ["other/ra"]}, {"extends": "other/base"}):
            with self.subTest(patch=patch):
                doc = copy.deepcopy(self.doc)
                suite = next(item for item in doc["items"] if item["id"] == "loom-full")
                suite.update(patch)
                with self.assertRaises(ValueError):
                    check(doc)

    def test_invalid_tools(self):
        for requires in (["git", "git"], ["install git"], "docker", [None], [], [{"action": "run"}]):
            with self.subTest(requires=requires):
                self.items["windows-builder"]["requires"] = requires
                with self.assertRaises(ValueError):
                    check(self.doc)

    def test_publisher_checks_allow_other_sources_and_shared_dependencies(self):
        self.doc.update(id="team", name="团队软件源")
        with self.assertRaisesRegex(ValueError, "official"):
            check(self.doc)
        for row in self.doc["items"]:
            if row["kind"] == "app":
                del row["source"]["official"]
        self.doc["items"].append(dict(self.items["loom-minimal"], id="desktop", members=["loom-minimal"]))
        self.assertEqual(check(self.doc)["id"], "team")

    def test_bounded_read_and_nesting(self):
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            validate(self.raw.ljust(1024 * 1024 + 1))
        last = "ra"
        for i in range(12):
            name = f"group{i}"
            self.doc["items"].append(dict(self.items["loom-minimal"], id=name, members=[last]))
            last = name
        with self.assertRaisesRegex(ValueError, "nesting"):
            check(self.doc)


if __name__ == "__main__":
    unittest.main()
