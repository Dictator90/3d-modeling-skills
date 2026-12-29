"""Discover agent CLIs and install workspace-only skill entry points."""

import argparse
import json
from pathlib import Path
import shutil
import stat
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {
    "claude": (".claude", "claude"),
    "copilot": (".github", "code"),
    "cursor": (".cursor", "cursor"),
    "opencode": (".opencode", "opencode"),
    "gemini": (".gemini", "gemini"),
    "codex": (".agents", "codex"),
    "shared": (".agents", None),
}


def discover(host):
    cmd = HOSTS[host][1]
    result = shutil.which(cmd) if cmd else None
    if host == "opencode" and not result and sys.platform == "win32":
        for folder in ("ai.opencode.desktop", "@opencodedesktop"):
            exe = Path.home() / "AppData/Local/Programs" / folder / "resources/opencode-cli.exe"
            if exe.is_file():
                return str(exe)
    return result


def targets(hosts):
    if "auto" in hosts:
        if len(hosts) != 1:
            raise ValueError("Choose automatic or explicit host selection.")
        hosts = [h for h, (_, cmd) in HOSTS.items() if cmd and discover(h)]
        if not hosts:
            raise ValueError("No agent CLI detected. Specify --host explicitly.")
        # Gemini and OpenCode already scan .agents/skills when Codex is present.
        if "codex" in hosts:
            hosts = [h for h in hosts if h not in ("opencode", "gemini")]
    found = {}
    for name in dict.fromkeys(hosts):
        if name not in HOSTS:
            raise ValueError(f"Unknown host: {name}")
        found[HOSTS[name][0]] = name
    if "shared" in hosts and len(found) > 1:
        raise ValueError("Install the shared location alone to avoid duplicate discovery.")
    return found


def safe_path(root, relative):
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink() or (
            current.exists()
            and getattr(current.stat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError(f"Refusing a linked directory: {current}")
        if current.exists() and not current.is_dir():
            raise ValueError(f"Not a directory: {current}")
    return current


def install(workspace, hosts):
    workspace = workspace.resolve(strict=True)
    if not workspace.is_dir() or workspace.is_relative_to(ROOT):
        raise ValueError("Select an existing project directory outside this plugin.")
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    if not skills:
        raise ValueError("Missing skill sources")
    folders = targets(hosts)
    version = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
    runtime = Path(".3d-modeling-skills") / version
    files = [runtime]
    for folder in folders:
        files.extend(Path(folder) / "skills" / s.parent.name for s in skills)
    for rel in files:
        dest = safe_path(workspace, rel)
        if dest.exists():
            raise FileExistsError(f"Keep existing files intact. Destination already exists: {dest}")
    # Stage a single runtime. Entrypoints point to the matching bundled instructions.
    with tempfile.TemporaryDirectory(dir=workspace, prefix=".modeling-") as tmp:
        stage = Path(tmp)
        shared = stage / runtime
        shared.mkdir(parents=True)
        for name in ("tools", "skills", "docs", "assets"):
            shutil.copytree(
                ROOT / name, shared / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
            )
        for name in (
            "README.md",
            "LICENSE",
            "NOTICE.md",
            "plugin.json",
            "requirements.txt",
            "requirements-portable.txt",
        ):
            shutil.copy2(ROOT / name, shared / name)
        for rel in files[1:]:
            skill = rel.name
            path = stage / rel
            path.mkdir(parents=True)
            source = (shared / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            header = source.split("---", 2)[1]
            link = "../../../" + runtime.as_posix()
            body = (
                f"---{header}---\n\nRead the [full {skill} instructions]({link}/skills/{skill}/SKILL.md) "
                f"before working. The plugin root is `{link}` relative to this file's directory. "
                "Resolve scripts from the full skill directory. Keep output outside the plugin.\n"
            )
            (path / "SKILL.md").write_text(body, encoding="utf-8")
        for rel in files:
            dest = workspace / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            (stage / rel).rename(dest)
    return dict(runtime=str(workspace / runtime), created=[str(workspace / d) for d in files])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--host", action="append", choices=[*HOSTS, "auto"])
    args = parser.parse_args()
    if bool(args.host) != bool(args.workspace):
        parser.error("Use --workspace and --host together")
    try:
        if args.host:
            result = install(args.workspace, args.host)
        else:
            result = {
                host: dict(executable=discover(host), directory=folder + "/skills")
                for host, (folder, cmd) in HOSTS.items()
            }
        print(json.dumps(result, indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))
