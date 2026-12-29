# Use the skills in your agent

Choose one discovery route per workspace. Keep a complete plugin copy for shared scripts and guides. The same six skills power all integrations. Your agent needs access to a local shell and the input files to run the geometry tools. Browser chats without local tools can still use the written procedures.

## Codex

Clone the repository and follow the [local marketplace steps](../README.md). Invoke `$reference-accurate-3d` or ask for an optimized GLB. Keep the checkout in place.

## Claude Code

Register this repository as a marketplace and install the plugin in Claude Code.

```sh
claude plugin marketplace add Dictator90/3d-modeling-skills
claude plugin install 3d-modeling-skills@modeling-tools
claude plugin details 3d-modeling-skills
```

For a temporary session from a local checkout, run `claude --plugin-dir .` instead. Invoke `/3d-modeling-skills:reference-accurate-3d` and attach the source views. See [marketplace setup](https://code.claude.com/docs/en/plugins/create-marketplace).

## Gemini CLI

For the full extension, run `gemini extensions install https://github.com/Dictator90/3d-modeling-skills.git` or use `gemini extensions link .` inside a local checkout. Run `gemini skills list --all` and check for the six active skills. The [extension](https://geminicli.com/docs/extensions/reference/) includes shared tools that would be missing from an isolated skills-only copy.

## Workspace installer

Run `python tools/agents.py` for CLI discovery. A missing executable can mean an editor is installed outside PATH. The installer writes only to an existing project you select. Use one of these examples, replacing `../asset-project` with that project's directory.

```sh
python tools/agents.py --workspace ../asset-project --host auto
python tools/agents.py --workspace ../asset-project --host copilot --host cursor --host opencode
python tools/agents.py --workspace ../asset-project --host shared
```

| Host | Skill location | Verification |
| --- | --- | --- |
| Codex | .agents/skills | Native installation and registration |
| Claude Code | .claude/skills | Marketplace installation and skill inventory |
| Gemini CLI | .gemini/skills | Native extension discovery |
| Cursor | .cursor/skills | Workspace layout and manifest only |
| GitHub Copilot in VS Code | .github/skills | Workspace layout only |
| OpenCode | .opencode/skills | Six workspace entries detected by OpenCode CLI 1.19.6 |
| Shared | .agents/skills | Compatibility directory for supporting agents |

Automatic selection checks PATH and known OpenCode Desktop locations on Windows. It shares the Codex directory with Gemini and OpenCode when possible. Use explicit hosts to avoid registering a second copy of an existing native plugin. The installer writes six small entry points per selected host. They link to one full runtime under `.3d-modeling-skills/0.4.0` in the workspace. Each invocation checks for collisions and refuses existing destinations. Select all required host directories in one invocation. Keep the shared option separate. To uninstall, remove only the paths listed by the installer after checking for local edits. To upgrade, preserve edited copies before removing the old entry points.

For [VS Code](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference), select Copilot as the harness. [OpenCode](https://opencode.ai/docs/skills/) and [Gemini CLI](https://geminicli.com/docs/cli/skills/) can also discover shared skills. Reopen the workspace and check the skill inventory. If visibility is restricted by your host, check the workspace trust and agent permissions.

## First task

> Inspect the attached GLB, list the dimensions and material constraints, and make a separate mobile copy under 10,000 triangles with 1024 px PBR maps. Use the portable worker without launching Blender. Reopen the result and report any damaged features.

Inventory checks verify registration. They do not measure the quality of different AI models. The [phone study](backend-study.md) compares geometry workers on identical input.
