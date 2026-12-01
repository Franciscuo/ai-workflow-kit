#!/usr/bin/env python3
"""Check that the AI workflow kit is installed completely and its pieces reference each other correctly.

Usage: python3 verify.py <repo root>
Exit 1 when there is at least one error.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

errors, warnings = [], []
err = errors.append
warn = warnings.append

SECRET = re.compile(r"(A[SK]IA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,}|xox[abp]-[A-Za-z0-9-]{10,}"
                    r"|-----BEGIN [A-Z ]*PRIVATE KEY|sk-[A-Za-z0-9_-]{20,}|aws_session_token|AWS_SECRET_ACCESS_KEY=\S)")


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def load_env(path):
    env = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def frontmatter(path):
    text = path.read_text()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return (m.group(1) if m else None), text


def top_key(fm, key):
    m = re.search(rf"^{re.escape(key)}:\s*(.*)$", fm, re.M)
    return m.group(1).strip().strip('"') if m else None


def meta(fm, prefix):
    m = re.search(rf"^(\s*)x-{re.escape(prefix)}-meta:\s*$", fm, re.M)
    if not m:
        return None
    indent = len(m.group(1))
    block = []
    for line in fm[m.end():].splitlines()[1:]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        block.append(line)
    block = "\n".join(block)
    sha = re.search(r"last_verified_sha:\s*\"?([0-9a-f]{40}|[^\"\n]*)\"?", block)
    paths = []
    key = re.search(r"^(\s*)watched_paths:", block, re.M)
    if key:
        key_indent = len(key.group(1))
        for line in block[key.end():].splitlines()[1:]:
            if not line.strip() or line.lstrip().startswith("#"):
                continue  # blank lines and comments do not end the list
            if len(line) - len(line.lstrip()) <= key_indent and not line.lstrip().startswith("-"):
                break  # the next key at the same level ends the list
            item = re.match(r"^\s*-\s*(['\"]?)([^'\"#\n]+?)\1\s*(#.*)?$", line)
            if item:
                paths.append(item.group(2).strip())
    advisory = re.search(r"^\s*advisory:\s*true\s*(#.*)?$", block, re.M) is not None
    return {"sha": sha.group(1).strip() if sha else None, "paths": paths, "advisory": advisory}


def path_matches(repo, spec):
    code, out = git(repo, "ls-files", "--", f":(glob){spec}")
    if out:
        return True
    return any(repo.glob(spec))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    repo = Path(sys.argv[1]).resolve()
    env = load_env(repo / ".claude/kit.env")
    p = env.get("PREFIX")
    if not p:
        refreshers = list((repo / ".claude/agents").glob("*-agent-refresher.md"))
        p = refreshers[0].name[: -len("-agent-refresher.md")] if refreshers else None
    if not p:
        sys.exit("ERROR: cannot find the prefix (.claude/kit.env or *-agent-refresher.md)")
    policy = env.get("TOOLING_POLICY", "committed")
    claude = repo / ".claude"

    # 1. Required files
    required = [f".claude/agents/{p}-agent-refresher.md", f".claude/commands/{p}/ticket.md",
                f".claude/commands/{p}/build.md", f".claude/commands/{p}/review.md",
                f".claude/commands/{p}/docs.md", f".claude/commands/{p}/refresh-agents.md",
                ".claude/commands/total-build.md", ".claude/commands/worklog.md",
                f".claude/skills/{p}-reuse/SKILL.md", ".claude/settings.local.json",
                ".claude/hooks/lib.sh", ".claude/hooks/worklog-prompt.sh", ".claude/hooks/worklog-stop.sh",
                ".claude/hooks/worklog-flag.sh", ".claude/hooks/worklog-saved.sh", "CLAUDE.md", "CLAUDE.local.md"]
    if policy == "committed":
        required.append(".claude/settings.json")
    for rel in required:
        if not (repo / rel).exists():
            err(f"missing {rel}")

    # 1b. Discovery module (installed when scaffold.py --module discovery wrote its manifest)
    manifest = claude / "discovery.manifest"
    discovery = manifest.exists()
    written = set(manifest.read_text().split()) if discovery else set()
    if discovery:
        for rel in [f".claude/agents/{p}-product.md", f".claude/agents/{p}-platform-expert.md",
                    f".claude/commands/{p}/planner.md", ".claude/skills/wayfinder/TRACKER.md"] + \
                   [f".claude/skills/{s}/SKILL.md" for s in ("grilling", "domain-modeling", "research", "prototype",
                                                            "claude-handoff", "kicker", "ticket-shape", "record")]:
            if not (repo / rel).exists():
                err(f"discovery module: missing {rel}")
        for extra in (claude / "skills/wayfinder").glob("TRACKER-*.md"):
            err(f"discovery module: {extra.relative_to(repo)} left over; only TRACKER.md belongs there")
        for s in ("grilling", "domain-modeling", "research", "prototype", "wayfinder", "claude-handoff"):
            rel = f".claude/skills/{s}/SKILL.md"
            f = repo / rel
            if rel in written and f.exists() and "mattpocock/skills" not in f.read_text():
                err(f"{rel}: the MIT attribution line to mattpocock/skills was removed; restore it")
        if ".claude/skills/THIRD_PARTY_NOTICES.md" in written and \
                not (claude / "skills/THIRD_PARTY_NOTICES.md").exists():
            err("discovery module: .claude/skills/THIRD_PARTY_NOTICES.md (the MIT license text) was deleted")
        build = claude / "commands" / p / "build.md"
        if build.exists() and "If the discovery module is installed" not in build.read_text():
            err(f"{build.relative_to(repo)} predates the discovery module: merge its two discovery hooks "
                "(see DISCOVERY.md Phase 1), or the planner and kicker never run")

    # 2. Leftover markers and secrets
    scan = [repo / "CLAUDE.md", repo / "CLAUDE.local.md"]
    for sub in ("agents", "skills", "commands", "hooks"):
        scan += [f for f in (claude / sub).rglob("*") if f.is_file()] if (claude / sub).exists() else []
    scan += [f for f in claude.glob("settings*.json")]
    for f in scan:
        if not f.exists() or f.is_symlink() and not f.exists():
            continue
        text = f.read_text(errors="ignore")
        rel = f.relative_to(repo)
        if "<<FILL" in text:
            err(f"{rel}: {text.count('<<FILL')} <<FILL>> marker(s) left")
        if re.search(r"\{\{[A-Z_]+\}\}", text):
            err(f"{rel}: unsubstituted {{{{VARIABLE}}}}")
        if SECRET.search(text):
            err(f"{rel}: looks like it contains a credential; remove it")

    # 3. Agents
    agents = {}
    for f in sorted((claude / "agents").glob("*.md")) if (claude / "agents").exists() else []:
        fm, text = frontmatter(f)
        rel = f.relative_to(repo)
        if fm is None:
            err(f"{rel}: no frontmatter")
            continue
        name = top_key(fm, "name")
        agents[f.stem] = f
        if name != f.stem:
            err(f"{rel}: name '{name}' does not match the filename")
        if not top_key(fm, "description"):
            err(f"{rel}: no description")
        if not top_key(fm, "model"):
            warn(f"{rel}: no model")
        if top_key(fm, "memory") != "project":
            warn(f"{rel}: memory is not 'project'")
        if f.stat().st_size > 80_000:
            warn(f"{rel}: {f.stat().st_size // 1024} KB; consider moving reference material out")
        m = meta(fm, p)
        if not m:
            err(f"{rel}: no x-{p}-meta block")
        else:
            if not m["sha"] or git(repo, "cat-file", "-e", f"{m['sha']}^{{commit}}")[0] != 0:
                err(f"{rel}: last_verified_sha '{m['sha']}' is not a commit in this repo")
            if not m["paths"] and not m["advisory"]:
                err(f"{rel}: watched_paths is empty (set advisory: true for an agent with no code to watch)")
            for spec in m["paths"]:
                if not path_matches(repo, spec):
                    err(f"{rel}: watched path '{spec}' matches no file")
        mem = claude / "agent-memory" / f.stem
        if mem.is_dir() and any(mem.glob("*.md")) and not (mem / "MEMORY.md").exists():
            err(f".claude/agent-memory/{f.stem}/ has notes but no MEMORY.md, so none are injected")
        elif not (mem / "MEMORY.md").exists():
            warn(f".claude/agent-memory/{f.stem}/MEMORY.md missing")
    if len(agents) < 2:
        warn("no domain agents yet (only the refresher)")

    # 4. Skills
    skills = set()
    for s in sorted((claude / "skills").glob("*/SKILL.md")) if (claude / "skills").exists() else []:
        fm, _ = frontmatter(s)
        rel = s.relative_to(repo)
        skills.add(s.parent.name)
        if fm is None:
            err(f"{rel}: no frontmatter")
            continue
        if top_key(fm, "name") != s.parent.name:
            err(f"{rel}: name does not match the folder")
        if not top_key(fm, "description"):
            err(f"{rel}: no description")
        if s.parent.name.startswith(f"{p}-"):
            m = meta(fm, p)
            if not m:
                err(f"{rel}: no metadata.x-{p}-meta block")
            else:
                for spec in m["paths"]:
                    if not path_matches(repo, spec):
                        err(f"{rel}: watched path '{spec}' matches no file")

    # 5. Cross-references
    known = set(agents) | skills
    if not discovery:  # the base templates mention the optional module's pieces
        known |= {f"{p}-product", f"{p}-platform-expert"}
    for f in scan:
        if not f.exists() or f.suffix != ".md":
            continue
        text = f.read_text(errors="ignore")
        rel = f.relative_to(repo)
        for tok in set(re.findall(rf"(?<![\w/.-]){re.escape(p)}-[a-z0-9]+(?:-[a-z0-9]+)*(?![\w*])", text)):
            if tok not in known:
                warn(f"{rel}: references '{tok}', which is not an agent or skill")
        for cmd in set(re.findall(rf"/{re.escape(p)}:([a-z-]+)", text)):
            if not discovery and cmd == "planner":
                continue  # optional discovery module command, named by the base build command
            if not (claude / "commands" / p / f"{cmd}.md").exists():
                err(f"{rel}: references /{p}:{cmd}, which does not exist")
        for ref in set(re.findall(r"\.claude/(?:commands|agents|hooks)/[\w./{}-]+\.(?:md|sh)", text)):
            if not discovery and ref == f".claude/commands/{p}/planner.md":
                continue
            if "<" not in ref and not (repo / ref).exists():
                err(f"{rel}: references {ref}, which does not exist")

    # 6. Settings and hooks
    for s in claude.glob("settings*.json"):
        try:
            data = json.loads(s.read_text())
        except json.JSONDecodeError as e:
            err(f"{s.relative_to(repo)}: invalid JSON ({e})")
            continue
        for entries in data.get("hooks", {}).values():
            for entry in entries:
                for h in entry.get("hooks", []):
                    for ref in re.findall(r"\.claude/hooks/[\w.-]+\.sh", h.get("command", "")):
                        target = repo / ref
                        if not target.exists():
                            err(f"{s.name}: hook {ref} does not exist")
                        elif not os.access(target, os.X_OK):
                            err(f"{ref} is not executable (chmod +x)")

    # 7. Dangling symlinks
    for f in claude.rglob("*"):
        if f.is_symlink() and not f.exists():
            err(f"dangling symlink {f.relative_to(repo)} -> {os.readlink(f)}")

    # 8. Tooling policy
    personal = ["CLAUDE.local.md", ".claude/settings.local.json", ".claude/worklog/INDEX.md"]
    for rel in personal:
        if git(repo, "check-ignore", "-q", rel)[0] != 0:
            err(f"{rel} is not ignored by git; it is personal")
    refresher = f".claude/agents/{p}-agent-refresher.md"
    if policy == "local":
        if git(repo, "check-ignore", "-q", refresher)[0] != 0:
            err(f"{refresher} is not excluded, but the policy is local")
        _, tracked = git(repo, "log", "--all", "--format=%h %D", "-1", "--", ".claude/agents")
        if tracked:
            err(f".claude/agents is tracked on some branch ({tracked}); checking that branch out and back "
                "will delete the local files. Remove it from that branch or switch to the committed policy.")
    else:
        _, files = git(repo, "ls-files", "--", ".claude/agents")
        if not files:
            warn(".claude/agents is not committed yet (expected until IMPLEMENT phase 9)")

    # 9. Worklog index
    wl = claude / "worklog"
    if (wl / "INDEX.md").exists():
        index = (wl / "INDEX.md").read_text()
        listed = set(re.findall(r"\]\(([^)]+\.md)\)", index)) - {"<file>"}
        for name in listed:
            if not (wl / name).exists():
                warn(f"worklog INDEX.md lists {name}, which does not exist")
        for f in wl.glob("*.md"):
            if f.name != "INDEX.md" and f.name not in listed:
                warn(f"worklog {f.name} has no INDEX.md line")

    # 10. Auto-memory index size
    mem = Path.home() / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(repo)) / "memory/MEMORY.md"
    if mem.exists() and mem.stat().st_size > 20_000:
        warn(f"{mem} is {mem.stat().st_size // 1024} KB; it is truncated near 24 KB. Shorten index lines.")

    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(f"{len(errors)} errors, {len(warnings)} warnings")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
