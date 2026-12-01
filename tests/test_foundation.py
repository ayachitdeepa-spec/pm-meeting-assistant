import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "pm-meeting-assistant"


def load_manifest(path):
    return json.loads(path.read_text(encoding="utf-8"))


class FoundationTests(unittest.TestCase):
    def test_marketplace_resolves_first_plugin(self):
        catalog = load_manifest(ROOT / ".agents/plugins/marketplace.json")
        self.assertEqual(catalog["name"], "ai-pm-marketplace")
        self.assertTrue(catalog["interface"]["displayName"])
        names = [entry["name"] for entry in catalog["plugins"]]
        self.assertEqual(len(names), len(set(names)))
        entry = next(entry for entry in catalog["plugins"] if entry["name"] == PLUGIN.name)
        self.assertEqual(entry["source"], {"source": "local", "path": f"./plugins/{PLUGIN.name}"})
        self.assertEqual((ROOT / entry["source"]["path"]).resolve(), PLUGIN)
        self.assertEqual(entry["policy"], {"installation": "AVAILABLE", "authentication": "ON_INSTALL"})
        self.assertTrue(entry["category"])

    def test_manifests_agree_on_plugin_identity(self):
        portable = load_manifest(PLUGIN / "plugin.json")
        fallback = load_manifest(PLUGIN / ".codex-plugin/plugin.json")
        self.assertEqual(portable["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
        self.assertEqual(portable["name"], PLUGIN.name)
        self.assertRegex(portable["version"], r"^\d+\.\d+\.\d+$")
        self.assertTrue(portable["description"])
        for key in ("name", "version", "description"):
            self.assertEqual(portable[key], fallback[key])
        self.assertEqual(fallback["skills"], "./skills/")
        self.assertTrue(fallback["interface"]["displayName"])
        extension = portable["extensions"]["com.openai"]
        self.assertEqual(extension["interface"], fallback["interface"])
        self.assertEqual(extension["apps"], fallback["apps"])
        self.assertEqual(extension["apps"], "./.app.json")
        self.assertEqual(extension["onboardingSkill"], fallback["onboardingSkill"])
        setup = PLUGIN / extension["onboardingSkill"]
        self.assertTrue(setup.is_file())
        self.assertIn("name: connect-project-apps", setup.read_text(encoding="utf-8"))
        apps = load_manifest(PLUGIN / ".app.json")["apps"]
        self.assertEqual(apps, {
            "gmail": {"id": "connector_2128aebfecb84f64a069897515042a44", "required": True},
        })
        self.assertEqual(fallback["mcpServers"], "./.mcp.json")
        for filename, transport in (("mcp.json", "streamable-http"), (".mcp.json", "http")):
            servers = load_manifest(PLUGIN / filename)["mcpServers"]
            self.assertEqual(servers, {"atlassian": {"url": "https://mcp.atlassian.com/v2/mcp", "type": transport}})

    def test_skill_resources_and_fixture_are_present(self):
        skill = PLUGIN / "skills/draft-meeting-record"
        instructions = (skill / "SKILL.md").read_text(encoding="utf-8")
        self.assertRegex(instructions, r"\A---\nname: draft-meeting-record\ndescription: .+\n---\n")
        resources = re.findall(r"\]\(((?:assets|references)/[^)]+)\)", instructions)
        self.assertCountEqual(resources, [
            "assets/meeting-record.md", "assets/pm-review.md",
            "references/extraction-rules.md", "references/pm-review.md",
        ])
        for resource in resources:
            self.assertTrue((skill / resource).is_file(), resource)
        self.assertTrue((ROOT / "scenarios/release-checkpoint.md").is_file())
        self.assertTrue((ROOT / "tests/SMOKE.md").is_file())
