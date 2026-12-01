#!/usr/bin/env python3
"""Mirror Claude Code agents and skills for OpenAI Codex. Optional.

Usage: python3 sync-codex.py <repo root>
- .claude/agents/<name>.md -> .codex/agents/<name>.toml (name, description, developer_instructions = body, verbatim)
- .claude/skills/<name>    -> .agents/skills/<name> (relative symlink)
- AGENTS.md                -> symlink to CLAUDE.md, only if AGENTS.md does not exist
Bodies are copied verbatim. Never search-and-replace "claude" in them: paths like .claude/agents are real.
Re-run after every agent refresh.
"""
import json
import os
import re
import sys
from pathlib import Path


def parse(path):
    text = path.read_text()
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return None
    fm, body = m.groups()

    def key(k):
        km = re.search(rf"^{k}:\s*(.*)$", fm, re.M)
        if not km:
            return ""
        v = km.group(1).strip()
        if v.startswith('"'):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return v.strip('"')
        return v.strip("'")

    return key("name") or path.stem, key("description"), body


def toml_multiline(s):
    if "'''" not in s:
        return "'''\n" + s + "'''"
    return json.dumps(s)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    repo = Path(sys.argv[1]).resolve()
    out = repo / ".codex/agents"
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted((repo / ".claude/agents").glob("*.md")):
        parsed = parse(f)
        if not parsed:
            print(f"SKIP {f.name}: no frontmatter")
            continue
        name, desc, body = parsed
        (out / f"{name}.toml").write_text(
            f"name = {json.dumps(name)}\ndescription = {json.dumps(desc)}\n"
            f"developer_instructions = {toml_multiline(body)}\n")
        print(f"WROTE .codex/agents/{name}.toml")

    skills = repo / ".agents/skills"
    skills.mkdir(parents=True, exist_ok=True)
    for s in sorted((repo / ".claude/skills").glob("*/SKILL.md")):
        link = skills / s.parent.name
        if not link.exists() and not link.is_symlink():
            link.symlink_to(os.path.relpath(s.parent, skills))
            print(f"LINK .agents/skills/{s.parent.name}")

    agents_md = repo / "AGENTS.md"
    if not agents_md.exists() and not agents_md.is_symlink() and (repo / "CLAUDE.md").exists():
        agents_md.symlink_to("CLAUDE.md")
        print("LINK AGENTS.md -> CLAUDE.md")
    print("Add .codex/ and .agents/ to the same ignore or commit policy as .claude/.")


if __name__ == "__main__":
    main()
