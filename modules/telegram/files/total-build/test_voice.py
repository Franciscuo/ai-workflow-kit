#!/usr/bin/env python3
"""Offline check of the tech-term respelling table. No network, no TTS.

Two failure modes this pins, both silent:

  1. A duplicate key in TECH_ES. Python keeps the last one and drops the first
     without a word, so a good respelling can be shadowed by a worse one added
     months later.
  2. An entry that matches ordinary Spanish. The regex is \\b-anchored, so a key
     like "cita" or "banda" would quietly mangle prose that has nothing to do
     with code.

  ~/.claude/total-build/venv/bin/python test_voice.py
"""
import collections
import os
import re
import sys

BASE = os.path.expanduser("~/.claude/total-build")
sys.path.insert(0, BASE)

import voice  # noqa: E402

# 1. No shadowed entries. Read the source, not the dict — by the time it is a
# dict the duplicate is already gone.
src = open(os.path.join(BASE, "voice.py")).read()
block = src.split("TECH_ES = {", 1)[1].split("\n}", 1)[0]
keys = re.findall(r'"([^"]+)":\s*"', block)
dupes = [k for k, n in collections.Counter(keys).items() if n > 1]
assert not dupes, f"duplicate TECH_ES keys, later one wins silently: {dupes}"

# 2. The terms that were coming out with Spanish phonetics.
for term, want in [
    ("json", "chéison"),
    ("python", "páizon"),
    ("typescript", "táipscript"),
    ("database", "déitabeis"),
    ("golang", "góulang"),
    ("git", "guit"),          # bare "git" reads as /xit/ without this
    ("github", "guitjáb"),
    ("kubernetes", "kubernétis"),
    ("poller", "póuler"),     # said constantly here, was reading as /po-ller/
    ("queue", "quiú"),
]:
    got = voice.respell_tech(f"el {term} aqui")
    assert want in got, f"{term!r} -> {got!r}, wanted {want!r}"

# 3. Longest-first ordering still holds, or "pull request" loses to "request".
assert "pul ricuést" in voice.respell_tech("un pull request nuevo")
assert "estak tréis" in voice.respell_tech("mira el stack trace")

# 4. Plain Spanish survives untouched.
for line in [
    "la gente invita a la cita",
    "el mapa y la banda de la izquierda",
    "vamos a revisar el archivo manana",
]:
    assert voice.respell_tech(line) == line, f"mangled plain Spanish: {line!r}"

print(f"ok — {len(keys)} terms, no dupes, no false positives")
