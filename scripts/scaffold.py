#!/usr/bin/env python3
"""Copy the kit templates into a repo, substituting {{VARS}} from kit.env.

Usage: python3 scaffold.py <kit.env> <repo root> [--module discovery]
Never overwrites an existing file (prints SKIP). Re-running is safe.
--module discovery installs modules/discovery/templates (see DISCOVERY.md) instead of the base kit.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
TEMPLATES = KIT / "templates"
VAR = re.compile(r"\{\{([A-Z_]+)\}\}")
REQUIRED = ["PREFIX", "ORG_NAME", "REPO_SLUG", "MAIN_BRANCH", "PROTECTED_BRANCHES", "TRACKER",
            "TRACKER_CREATE_MATCHER", "DOCS_TOOL", "SENSITIVE_DATA", "TEST_ONE_FILE_CMD",
            "TEST_ONE_FILE_PROOF", "TOOLING_POLICY"]
PERSONAL = ["CLAUDE.local.md", ".claude/settings.local.json", ".claude/worklog/",
            ".claude/agent-memory/", ".claude/specs/", ".claude/worktrees/", ".claude/.total-build-*"]
MODULE_REQUIRED = {"discovery": ["PREFIX", "ORG_NAME", "REPO_SLUG", "MAIN_BRANCH", "TRACKER", "TRACKER_KEY", "TRACKER_TEAM",
                                 "PLATFORM", "TOOLING_POLICY"]}
MODULE_TEAM = {"discovery": [".claude/skills/{s}/".format(s=s) for s in
                             ("grilling", "domain-modeling", "research", "prototype", "claude-handoff",
                              "wayfinder", "kicker", "ticket-shape", "record")]
                            + [".claude/skills/THIRD_PARTY_NOTICES.md", ".claude/discovery.manifest"]}
TRACKERS = ("linear", "jira", "github")
TEAM = ["CLAUDE.md", ".claude/settings.json", ".claude/kit.env", ".claude/agents/", ".claude/hooks/",
        ".claude/commands/{p}/", ".claude/commands/total-build.md", ".claude/commands/worklog.md",
        ".claude/skills/{p}-reuse/", ".claude/skills/{p}-database/"]


def load_env(path):
    env = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True).stdout.strip()


def sub(text, env, missing):
    def repl(m):
        if m.group(1) in env:
            return env[m.group(1)]
        missing.add(m.group(1))
        return m.group(0)
    return VAR.sub(repl, text)


def append_unique(path, lines, header):
    path.parent.mkdir(parents=True, exist_ok=True)
    current = path.read_text().splitlines() if path.exists() else []
    new = [l for l in lines if l not in current]
    if new:
        with path.open("a") as f:
            f.write(("\n" if current and current[-1] else "") + header + "\n" + "\n".join(new) + "\n")
    return new


def merge_hooks(dst, src):
    for event, entries in src.get("hooks", {}).items():
        dst.setdefault("hooks", {}).setdefault(event, []).extend(entries)
    return dst


def main():
    args = sys.argv[1:]
    module = None
    if "--module" in args:
        i = args.index("--module")
        module = args[i + 1] if i + 1 < len(args) else None
        del args[i:i + 2]
        if module not in MODULE_REQUIRED:
            sys.exit(f"unknown module '{module}'; known: {', '.join(MODULE_REQUIRED)}")
    if len(args) != 2:
        sys.exit(__doc__)
    env = load_env(args[0])
    repo = Path(args[1]).resolve()
    templates = KIT / "modules" / module / "templates" if module else TEMPLATES
    empty = [k for k in (MODULE_REQUIRED[module] if module else REQUIRED) if not env.get(k)]
    if empty:
        sys.exit(f"kit.env is missing values for: {', '.join(empty)}")
    if env["TOOLING_POLICY"] not in ("committed", "local"):
        sys.exit("TOOLING_POLICY must be 'committed' or 'local'")
    if not git(repo, "rev-parse", "HEAD"):
        sys.exit(f"{repo} is not a git repository with at least one commit")
    if module:
        if not (repo / ".claude/kit.env").exists() or \
                not (repo / f".claude/commands/{env['PREFIX']}/build.md").exists():
            sys.exit("install the base kit first (IMPLEMENT.md): .claude/kit.env or the build command is missing")
        if env["TRACKER"].lower() not in TRACKERS:
            sys.exit(f"TRACKER must be one of {', '.join(TRACKERS)} for the discovery module, not '{env['TRACKER']}'")
        quoted = [k for k in ("ORG_NAME", "PLATFORM") if any(q in env[k] for q in "'\"")]
        if quoted:
            sys.exit(f"remove quotes from {', '.join(quoted)}: they end up inside quoted YAML frontmatter")
    env["INSTALL_SHA"] = git(repo, "rev-parse", "HEAD")
    env["INSTALL_AT"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    local = env["TOOLING_POLICY"] == "local"

    missing = set()
    manifest_path = repo / f".claude/{module}.manifest" if module else None
    manifest = set(manifest_path.read_text().split()) if manifest_path and manifest_path.exists() else set()
    foreign = set()  # skill folders the repo already had that this module did not write
    if module:
        for skill in (templates / ".claude/skills").iterdir():
            mine = f".claude/skills/{skill.name}/SKILL.md"
            if skill.is_dir() and (repo / mine).exists() and mine not in manifest:
                foreign.add(f".claude/skills/{skill.name}/")
                print(f"SKIP .claude/skills/{skill.name}/ (the repo already has this skill; decide which one wins)")
    written = []
    for src in sorted(templates.rglob("*")):
        if not src.is_file() or src.name == ".DS_Store":
            continue
        rel = sub(str(src.relative_to(templates)), env, missing)
        tracker = re.match(r"(.*/)TRACKER-([a-z]+)\.md$", rel)
        if tracker:
            if tracker.group(2) != env["TRACKER"].lower():
                continue  # only the adapter for this repo's tracker is installed
            rel = tracker.group(1) + "TRACKER.md"
        if local and rel == ".claude/settings.json":
            continue  # merged into settings.local.json below
        if any(rel.startswith(f) for f in foreign):
            continue
        dst = repo / rel
        if dst.exists():
            print(f"SKIP {rel} (exists; merge by hand)")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        text = sub(src.read_text(), env, missing)
        if local and rel == ".claude/settings.local.json":
            team = json.loads(sub((TEMPLATES / ".claude/settings.json").read_text(), env, missing))
            text = json.dumps(merge_hooks(json.loads(text), team), indent=2) + "\n"
        dst.write_text(text)
        if dst.suffix == ".sh":
            dst.chmod(0o755)
        print(f"WROTE {rel}")
        written.append(rel)
    if module and written:
        manifest_path.write_text("\n".join(sorted(manifest | set(written))) + "\n")
        print(f"WROTE .claude/{module}.manifest")

    kit_env = repo / ".claude/kit.env"
    if not kit_env.exists():
        shutil.copy(args[0], kit_env)
        print("WROTE .claude/kit.env")
    elif module:
        have = load_env(kit_env)
        lines = kit_env.read_text().splitlines()
        filled = [k for k in MODULE_REQUIRED[module] if k in have and not have[k]]
        if filled:  # the base install copied these keys empty from kit.env.example
            lines = [f"{l.split('=', 1)[0].strip()}={env[l.split('=', 1)[0].strip()]}"
                     if "=" in l and not l.lstrip().startswith("#") and l.split("=", 1)[0].strip() in filled else l
                     for l in lines]
            kit_env.write_text("\n".join(lines) + "\n")
            print(f"FILL {len(filled)} empty keys in .claude/kit.env")
        new = [f"{k}={env[k]}" for k in MODULE_REQUIRED[module] if k not in have]
        if new:
            append_unique(kit_env, new, f"# {module} module")
            print(f"APPEND {len(new)} keys to .claude/kit.env")

    p = env["PREFIX"]
    if local:
        team = MODULE_TEAM[module] if module else TEAM
        added = append_unique(repo / ".git/info/exclude", PERSONAL + [t.format(p=p) for t in team],
                              "# AI workflow kit (local-only policy)")
        print(f"EXCLUDE {len(added)} paths in .git/info/exclude")
    else:
        added = append_unique(repo / ".gitignore", PERSONAL, "# Claude Code personal files")
        print(f"GITIGNORE {len(added)} paths")

    if missing:
        print("WARN unknown variables left as-is: " + ", ".join(sorted(missing)))
    print("Next: fill the <<FILL>> markers, then run verify.py")


if __name__ == "__main__":
    main()
