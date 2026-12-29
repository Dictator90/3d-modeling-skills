"""Validate host manifests and project-local skill registration without API calls."""

import json
from pathlib import Path
import tempfile
import re
from agents import ROOT, install, HOSTS


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def run():
    manifest = read("plugin.json")
    for path in (
        ".claude-plugin/plugin.json",
        ".cursor-plugin/plugin.json",
        "gemini-extension.json",
        ".codex-plugin/plugin.json",
    ):
        other = read(path)
        for key in ("name", "version", "description"):
            assert other[key] == manifest[key], (path, key)
    market = ".claude-plugin/marketplace.json"
    if (ROOT / market).is_file():
        entry = read(market)["plugins"][0]
        assert entry["name"] == manifest["name"] and entry["source"] == "./"
    skills = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
    assert len(skills) == 6
    for hosts in (["copilot", "cursor", "opencode", "claude", "gemini"], ["shared"], ["codex"]):
        with tempfile.TemporaryDirectory(prefix="3D agents ") as temp:
            root = Path(temp)
            installed = install(root, hosts)
            runtime = Path(installed["runtime"])
            assert (runtime / "tools/modeling.py").is_file()
            for host in hosts:
                for skill in skills:
                    entry = root / HOSTS[host][0] / "skills" / skill / "SKILL.md"
                    text = entry.read_text(encoding="utf-8")
                    assert f"name: {skill}\n" in text
                    link = re.search(r"\]\(([^)]+)\)", text)[1]
                    source = runtime / "skills" / skill / "SKILL.md"
                    assert (entry.parent / link).samefile(source)
                    assert (
                        source.read_bytes() == (ROOT / "skills" / skill / "SKILL.md").read_bytes()
                    )
            try:
                install(root, hosts)
            except FileExistsError:
                pass
            else:
                raise AssertionError("Existing workspace overwritten")
    print("PASS manifests, six skills, seven locations, shared runtime and collision handling")


if __name__ == "__main__":
    run()
