#!/usr/bin/env python3
"""Copy the kit templates into a repo, substituting {{VARS}} from kit.env.

Usage: python3 scaffold.py <kit.env> <repo root>
Never overwrites an existing file (prints SKIP). Re-running is safe.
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
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    env = load_env(sys.argv[1])
    repo = Path(sys.argv[2]).resolve()
    empty = [k for k in REQUIRED if not env.get(k)]
    if empty:
        sys.exit(f"kit.env is missing values for: {', '.join(empty)}")
    if env["TOOLING_POLICY"] not in ("committed", "local"):
        sys.exit("TOOLING_POLICY must be 'committed' or 'local'")
    if not git(repo, "rev-parse", "HEAD"):
        sys.exit(f"{repo} is not a git repository with at least one commit")
    env["INSTALL_SHA"] = git(repo, "rev-parse", "HEAD")
    env["INSTALL_AT"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    local = env["TOOLING_POLICY"] == "local"

    missing = set()
    for src in sorted(TEMPLATES.rglob("*")):
        if not src.is_file() or src.name == ".DS_Store":
            continue
        rel = sub(str(src.relative_to(TEMPLATES)), env, missing)
        if local and rel == ".claude/settings.json":
            continue  # merged into settings.local.json below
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

    kit_env = repo / ".claude/kit.env"
    if not kit_env.exists():
        shutil.copy(sys.argv[1], kit_env)
        print("WROTE .claude/kit.env")

    p = env["PREFIX"]
    if local:
        added = append_unique(repo / ".git/info/exclude", PERSONAL + [t.format(p=p) for t in TEAM],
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
