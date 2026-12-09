#!/usr/bin/env python3
"""Local speech for /total-build. No network, no API keys.

  voice.py transcribe <audio>              any format -> text on stdout
  voice.py speak "text" [--out f.ogg]      text -> opus ogg (or .wav by suffix)
  voice.py send "text" [--reply-to N]      speak, then post as a Telegram voice note
  voice.py sendtext "text" [--reply-to N]   post as a plain Telegram message
  voice.py sendmd <file.md> [--caption]     markdown -> PDF -> Telegram document
  voice.py voices                          list Kokoro voices

STT  whisper.cpp + ggml-large-v3-turbo, Metal accelerated.
TTS  Kokoro 82M via onnxruntime.

ffmpeg does every format conversion, which is the only reason Telegram voice
notes work at all: they arrive as OGG/Opus and Whisper wants 16 kHz mono PCM,
and sendVoice will only accept OGG/Opus back.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

import chat_tail

BASE = os.path.expanduser("~/.claude/total-build")
MODELS = os.path.join(BASE, "models")
WHISPER_MODEL = os.path.join(MODELS, "ggml-large-v3-turbo.bin")
KOKORO_MODEL = os.path.join(MODELS, "kokoro-v1.0.onnx")
KOKORO_VOICES = os.path.join(MODELS, "voices-v1.0.bin")
DEFAULT_VOICE = "af_heart"
# Measured: at 1.0 the Spanish voice runs "de" into the next word and "de
# PostToolUse" comes back as "the Post Tool use". At 0.9 the boundary survives.
# Round-trip WER on the benchmark sentence: 0.069 -> 0.034, matching the best
# Qwen3-TTS voice at a fifth of the generation time. Costs 0.6s of audio.
# es-419 and comma-padding were tested at the same time and changed nothing.
ES_SPEED = 0.9
MAX_SPEAK_CHARS = 1200


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


# Whisper invents filler on non-speech audio. These are only discarded when
# they are the ENTIRE transcript, so a real sentence ending in "thank you" is
# never touched.
HALLUCINATIONS = {
    "you", "thank you", "thanks", "thanks for watching", "bye", "okay", "oh",
    "please subscribe", "subscribe", "thank you for watching", "the end", "hmm",
}
SILENCE_DBFS = -50.0


def mean_dbfs(path):
    """Mean volume via ffmpeg. -inf (digital silence) comes back as -999."""
    proc = subprocess.run(
        ["ffmpeg", "-i", path, "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    for line in proc.stderr.splitlines():
        if "mean_volume:" in line:
            value = line.split("mean_volume:")[1].strip().split()[0]
            return -999.0 if value.startswith("-inf") else float(value)
    return 0.0


def transcribe(path, lang="auto"):
    """Any audio file -> text. Returns '' when the clip holds no speech."""
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "in.wav")
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", path,
             "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav])
        # Gate before the model, not after: Whisper hallucinates confidently on
        # silence and there is no confidence score to filter on afterwards.
        if mean_dbfs(wav) < SILENCE_DBFS:
            return ""
        out = run(["whisper-cli", "-m", WHISPER_MODEL, "-f", wav,
                   "-l", lang, "-nt", "-np"]).stdout

    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    # whisper emits bracketed markers like [BLANK_AUDIO] for silence
    text = " ".join(ln for ln in lines if not (ln.startswith("[") and ln.endswith("]")))
    if text.strip(" .,!?¿¡").lower() in HALLUCINATIONS:
        return ""
    return text


# Kokoro encodes the language in the voice name's first letter. Deriving it
# beats a text heuristic: picking ef_dora IS the request for Spanish, and a
# mismatched lang makes the model phonemize with the wrong rules.
LANG_BY_PREFIX = {
    "a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi",
    "i": "it", "j": "ja", "p": "pt-br", "z": "cmn",
}

# A Kokoro voice carries its own language, so Spanish text sent through af_heart
# is phonemized with English rules and comes out as an American reading Spanish
# spelling. Pick the voice from the text whenever the caller did not name one.
VOICE_BY_LANG = {"en": DEFAULT_VOICE, "es": "ef_dora"}
# Markers chosen to not collide with the other language: no "no", "a", "son",
# "van", "sin", "me", which are words in both.
ES_WORDS = {
    "que", "de", "la", "el", "los", "las", "del", "para", "con", "una", "un",
    "es", "esta", "como", "pero", "porque", "cuando", "donde", "desde", "hasta",
    "sobre", "entre", "muy", "tambien", "ya", "hola", "gracias", "necesito",
    "quiero", "vamos", "tarea", "tengo", "estoy", "hay", "este", "ese", "esto",
    "su", "mi", "tu", "al", "y", "en", "se", "por", "lo", "correr", "busca",
}
EN_WORDS = {
    "the", "and", "is", "to", "of", "for", "with", "this", "that", "are", "you",
    "it", "be", "on", "in", "have", "not", "will", "was", "but", "from", "they",
    "we", "can", "need", "want", "please", "thanks", "what", "when", "your",
    "its", "has", "do", "does", "should", "would", "there", "here", "about",
}


def detect_lang(text):
    """'es' or 'en'. Only two, because only two are ever spoken in this chat."""
    words = set(re.findall(r"[a-záéíóúüñ]+", text.lower()))
    es = len(words & ES_WORDS) + (2 if re.search(r"[ñ¿¡áéíóú]", text) else 0)
    return "es" if es > len(words & EN_WORDS) else "en"


# Kokoro phonemizes a whole chunk with ONE language. These conversations are
# Spanish prose with English technical terms embedded in it, so the Spanish
# phonemizer gets handed "PostToolUse" and reads it with Spanish letter rules.
# Respelling the terms in Spanish orthography lands close to the English sound:
# "j" carries English /h/, "ch" stands in for /ʃ/, accents force the stress.
# Only applied to Spanish output — English text already phonemizes correctly.
TECH_ES = {
    "hook": "juk", "hooks": "juks",
    "payload": "péilod", "payloads": "péilods",
    "headline": "jédlain", "headlines": "jédlains",
    "background": "bákgraund", "daemon": "dímon", "deadline": "dédlain",
    "tool": "tul", "tools": "tuls", "build": "bild",
    "commit": "comít", "commits": "comíts", "push": "puch",
    "pull request": "pul ricuést", "request": "ricuést", "response": "rispóns",
    "merge": "merch", "tracker": "tráker", "ticket": "tíket",
    "issue": "íchu", "issues": "íchus", "script": "escript",
    "string": "estring", "array": "arréi", "timeout": "táimaut",
    "thread": "dred", "cache": "caché", "queue": "quiú",
    "endpoint": "éndpoint", "backend": "bákend", "frontend": "frónend",
    "framework": "fréimuork", "feature": "fícher", "features": "fíchers",
    "release": "rilís", "deploy": "diplói", "event": "ivént", "events": "ivénts",
    "reducer": "ridiúser", "clock": "clok", "token": "tóuken",
    "health": "jelz", "kill": "kil", "sleep": "eslip", "debug": "dibág",
    "parser": "párser", "wrapper": "rápper", "handler": "jándler",
    "output": "áutput", "input": "ínput", "buffer": "báfer",
    "workflow": "uórkflou", "worklog": "uórklog", "changeset": "chéinchset",
    "milestone": "máilstoun", "default": "difólt", "override": "ouverráid",
    "async": "eisínc", "silent": "sáilent", "working": "uórking",
    "update": "apdéit", "insert": "insért", "upsert": "apsért",
    "review": "riviú", "skill": "eskil", "subagent": "sabéichent",
    "agent": "éichent", "agents": "éichents", "pipeline": "páiplain",
    "rollback": "róulbak", "staging": "estéiching", "runtime": "rántaim",
    "patch": "pach", "diff": "dif", "claude code": "clod coud",
    # CamelCase identifiers are not words, so they need their own entries.
    # These are the most-spoken vocabulary in this project.
    "posttooluse": "poust tul iús", "pretooluse": "pri tul iús",
    "posttoolusefailure": "poust tul iús féilior",
    "sessionstart": "sesión start", "sessionend": "sesión end",
    "userpromptsubmit": "iúser prompt sabmít",
    "subagentstart": "sabéichent start", "subagentstop": "sabéichent stop",
    "stopfailure": "stop féilior", "taskcreated": "task criéited",
    "taskcompleted": "task complíted",
    "permissionrequest": "permisión ricuést", "notification": "notificáchon",
    # git / GitHub. Spanish docs translate the prose and keep the verbs.
    "clear": "clíar", "resume": "risiúm", "rebase": "ribéis",
    "checkout": "chekáut", "clone": "cloun", "stash": "estach",
    "remote": "rimóut", "upstream": "apstrím", "repo": "rípo",
    "squash": "escuách", "revert": "rivért", "runner": "ráner",
    "branch": "branch", "fork": "fork", "tag": "tag",
    # web / backend
    "status": "estátus", "header": "jéder", "headers": "jéders",
    "body": "bódi", "query": "cuíri", "socket": "sóket",
    "websocket": "uebsóket", "stream": "estrim", "streaming": "estrímin",
    "retry": "ritrái", "middleware": "mídeluer", "callback": "cólbak",
    "promise": "prómis", "await": "auéit", "lock": "lok", "race": "réis",
    "hash": "jach", "schema": "eskíma", "batch": "batch",
    # testing
    "suite": "suít", "coverage": "cávarich", "assert": "asért",
    "snapshot": "esnápchot", "flaky": "fleiqui", "linter": "línter",
    "mock": "mok", "stub": "estab", "fixture": "fíkscher",
    # infra
    "container": "contéiner", "cluster": "cláster", "image": "ímich",
    "dashboard": "dáchbord", "cloud": "cláud", "logs": "logs",
    # shell
    "shell": "chel", "path": "paz", "config": "confíg",
    "stdout": "estándar áut", "stderr": "estándar érror",
    # Claude Code / this project
    "transcript": "tránscript", "headless": "jédles", "worktree": "uórktri",
    "backlog": "báklog", "sprint": "esprint", "roadmap": "róudmap",
    "feedback": "fídbak", "linear": "líniar",
    # Programming languages and runtimes. "gui" not "gi", or Spanish says /xi/.
    "python": "páizon", "typescript": "táipscript", "javascript": "chávascript",
    "golang": "góulang", "java": "cháva", "ruby": "rúbi", "rust": "rast",
    "kotlin": "kótlin", "swift": "suíft", "scala": "eskála", "elixir": "elíksir",
    "haskell": "jáskel", "perl": "perl", "bash": "bach", "zsh": "zi chel",
    "node": "nóud", "nodejs": "nóud chei es", "deno": "díno", "bun": "ban",
    "react": "riáct", "vue": "viú", "svelte": "esvélt", "angular": "ánguiular",
    "django": "chángo", "rails": "réils", "dotnet": "dot net",
    # File formats and extensions. Initialisms get spelled out in Spanish letters.
    "json": "chéison", "jsonl": "chéison ele", "yaml": "iámel", "toml": "tómel",
    "csv": "ce ese ve", "xml": "équis eme ele", "html": "áche te eme ele",
    "css": "ce ese ese", "svg": "ese ve ge", "png": "pe ene ge",
    "jpeg": "chei peg", "markdown": "márkdaun", "dotenv": "dot env",
    "tsx": "te ese équis", "jsx": "chota ese équis", "protobuf": "próutobuf",
    # Databases and query languages.
    "database": "déitabeis", "databases": "déitabeises", "dataset": "déitaset",
    "sql": "ese cu ele", "nosql": "no ese cu ele", "graphql": "graf cu ele",
    "postgres": "póustgres", "postgresql": "póustgres ese cu ele",
    "mysql": "mai ese cu ele", "sqlite": "ese cu ele lait",
    "mongodb": "móngo di bi", "redis": "rédis", "migration": "maigréichon",
    "seed": "sid", "shard": "chard", "replica": "réplica", "index": "índeks",
    # Version control. "git" alone is the one that always comes out wrong.
    "git": "guit", "github": "guitjáb", "gitlab": "guitláb",
    "changelog": "chéinchlog", "readme": "rídmi", "license": "láisens",
    # Build, package and test tooling.
    "npm": "ene pe eme", "pnpm": "pe ene pe eme", "yarn": "iarn",
    "webpack": "uébpak", "vite": "vit", "eslint": "i eslint",
    "prettier": "prétier", "jest": "chest", "vitest": "vaitest",
    "pytest": "páitest", "cypress": "sáipres", "playwright": "pléirait",
    "package": "pákech", "library": "láibrari", "dependency": "dipéndensi",
    "dependencies": "dipéndensis", "bundle": "bándel", "compiler": "compáiler",
    # Cloud and hosted services.
    "aws": "éi dábliu ese", "azure": "áchur", "lambda": "lámbda",
    "cloudflare": "cláudfler", "vercel": "versél", "netlify": "nétlifai",
    "heroku": "jeróku", "supabase": "súpabeis", "firebase": "fáierbeis",
    "stripe": "estráip", "slack": "eslak", "jira": "chíra", "notion": "nóuchon",
    "datadog": "dátadog", "sentry": "séntri", "grafana": "grafána",
    "prometheus": "prométius", "kafka": "káfka", "webhook": "uebjúk",
    # Servers, infra and networking.
    "docker": "dóker", "kubernetes": "kubernétis", "ansible": "ánsibol",
    "jenkins": "chénkins", "nginx": "énchin équis", "apache": "apáchi",
    "proxy": "próksi", "firewall": "fáieruol", "load balancer": "loud bálanser",
    "uptime": "áptaim", "downtime": "dáuntaim", "latency": "léitensi",
    "throughput": "zrúput", "bandwidth": "bánduidz", "backup": "bákap",
    "serverless": "sérverles", "monorepo": "mónorepo",
    "deployment": "diplóiment", "environment": "enváironment",
    # Linux and the shell.
    "ssh": "ese ese áche", "curl": "querl", "systemd": "sístem di",
    "launchd": "lonch di", "tmux": "ti maks", "homebrew": "jóumbru",
    "brew": "bru", "kernel": "kérnel", "swap": "suáp", "mount": "máunt",
    "symlink": "símlink", "pipe": "paip", "flag": "flag", "flags": "flags",
    "crash": "krach", "bug": "bag", "bugs": "bags", "stack trace": "estak tréis",
    # Polling. "poller" is spoken constantly in this project and came out as
    # Spanish /po-LLER/; "queue" was already here but nothing around it was.
    "poll": "poul", "polls": "pouls", "polling": "póulin", "poller": "póuler",
    "long polling": "long póulin", "interval": "ínterval", "delay": "diléi",
    "timer": "táimer", "tick": "tik", "heartbeat": "jártbit",
    "watchdog": "uótchdog", "debounce": "dibáuns", "backoff": "bákof",
    # Queues and everything around them.
    "queues": "quiús", "queued": "quiúd", "enqueue": "enquiú",
    "dequeue": "diquiú", "worker": "uórker", "workers": "uórkers",
    "job": "chob", "jobs": "chobs", "pool": "pul", "thread pool": "zred pul",
    "broker": "bróuker", "consumer": "consiúmer", "producer": "prodiúser",
    "publisher": "páblicher", "subscriber": "sabscráiber", "pubsub": "pab sab",
    "topic": "tópik", "partition": "partíchon", "offset": "ófset", "lag": "lag",
    "ack": "ak", "nack": "nak", "dead letter": "ded léter", "dlq": "di ele cu",
    "backpressure": "bákprecher", "throttle": "zrótel", "throttling": "zrótlin",
    "rate limit": "réit límit", "fifo": "fáifo", "lifo": "láifo",
    "spool": "espúl", "drain": "dréin", "flush": "flach", "dispatch": "dispách",
    "scheduler": "eskédiuler", "scheduled": "eskédiuld", "pending": "pénding",
    "inbox": "ínbox", "outbox": "áutbox", "idle": "áidel",
    "concurrency": "concárrensi", "mutex": "miútex", "semaphore": "sémafor",
    "deadlock": "dédlok", "rabbitmq": "rábit eme cu", "sqs": "ese cu ese",
    "celery": "séleri",
    # Claude Code vocabulary needed to explain the platform out loud.
    # NOT added: "primer". It is a real Spanish word ("el primer paso"), so an
    # entry for it would mangle ordinary prose. That collision is why it is a
    # bad name for a skill we discuss by voice.
    "settings": "sétings", "command": "cománd", "prompt": "prómpt",
    "session": "séchon", "startup": "estártap", "compact": "cómpact",
    "frontmatter": "frónt máter", "slash": "slach", "matcher": "mátcher",
    "scratchpad": "escrátchpad", "inline": "ínlain", "knows": "nóus",
    "profile": "próufail", "toggle": "tóguel", "context": "cóntext",
    "statusline": "estátus lain", "stdin": "estándar in", "exit": "éksit",
    "code": "coud", "plugin": "plágin", "banner": "báner",
    # Linear labels and the words around them. The tracker vocabulary is spoken
    # constantly and every one of these came out wrong: "labels" as /la-BELS/,
    # "human" as /u-MAN/, "stack" as /es-TAK/ with the wrong stress.
    # NOT added: "solo". It is a real Spanish word, so an entry would mangle
    # ordinary prose — the same collision that keeps "primer" out above. It is
    # also why "solo" is a good label name to say out loud and "pair" needs help.
    "label": "léibel", "labels": "léibels", "human": "jiúman",
    "pair": "per", "pairing": "péring", "pair programming": "per prográming",
    "stack": "estak", "stacked": "estakt", "full stack": "ful estak",
    "fullstack": "ful estak", "pile": "páil", "piled": "páild",
    "group": "grup", "groups": "grups", "board": "bord",
    "description": "discrípchon", "state": "estéit", "states": "estéits",
    # Acronyms said as letters. "api" is left out: Spanish already reads it
    # as /ápi/, which is what he says.
    "mcp": "eme ce pe", "pr": "pi ar", "prs": "pi ars", "ui": "iu ai",
    # The write path, said out loud on every ticket in this milestone.
    "relay": "riléi", "mailbox": "méilbox", "wake": "uéik",
    "steering": "estíring", "bubble": "bábel", "row": "róu", "rows": "róus",
    # Call-center alerting / observability (2026-11-05).
    "ownership": "óunerchip", "owner": "óuner", "owners": "óuners",
    "digest": "dáiyest", "liveness": "láivnes", "time to value": "táim tu váliu",
    "staff engineer": "estaf enyiníer", "engineer": "enyiníer",
    "desk": "desk", "act now": "akt náu", "take it": "téik it",
    "team lead": "tím líd", "false alarm": "fols alárm", "verdict": "vérdict",
    "on-call": "on cól", "case management": "kéis mánachment",
    "alert": "alért", "alerts": "alérts", "email": "ímeil", "emails": "ímeils",
    "sync": "sink", "subscriptions": "sabscrípchons", "subscription": "sabscrípchon",
    "terraform": "terafórm", "kpi": "kei pi ai", "kpis": "kei pi ais",
    "gateway": "guéituei", "handoff": "jándof", "handoffs": "jándofs",
    "squad": "escuód", "eventbridge": "ivént brich", "synthetics": "sinzétics",
    "schedule": "eskédyul", "ingest": "inyést", "workflows": "uórkflous",
    "shadow": "chádou", "shadow mode": "chádou móud", "kill switch": "kil suích",
    "routing": "ráutin", "outlook": "áutluk", "recovery": "ricóveri",
    "flapping": "flápin", "watermark": "uótermark", "baseline": "béislain",
    "baselines": "béislains", "threshold": "tréchjold", "no data": "nóu déita",
    "excalidraw": "escálidro", "pdf": "pe de efe",
}
# Longest first so "pull request" wins over "request".
_TECH_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in
                      sorted(TECH_ES, key=len, reverse=True)) + r")\b",
    re.IGNORECASE)


def respell_tech(text):
    """English tech terms -> Spanish orthography, for the Spanish phonemizer."""
    return _TECH_RE.sub(lambda m: TECH_ES[m.group(0).lower()], text)


def split_for_speech(text, limit):
    """Pack sentences into <=limit chunks. Kokoro degrades on long input, so we
    synthesize in pieces and stitch, rather than truncating the message."""
    chunks, cur = [], ""
    for piece in re.split(r"(?<=[.!?…])\s+|\n\n+", text.strip()):
        if not piece:
            continue
        while len(piece) > limit:            # single sentence longer than limit
            cut = piece.rfind(" ", 0, limit)
            if cut <= 0:                     # no space to break on: hard cut
                cut = limit
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(piece[:cut])
            piece = piece[cut:].lstrip()
        if len(cur) + len(piece) + 1 > limit:
            chunks.append(cur)
            cur = piece
        else:
            cur = piece if not cur else cur + " " + piece
    if cur:
        chunks.append(cur)
    return chunks or [text]


def synth(text, out, voice=None, speed=None, lang=None):
    """text -> audio file. .ogg gets opus (Telegram), anything else stays wav."""
    import soundfile as sf
    from kokoro_onnx import Kokoro

    text = text.strip()
    voice = voice or VOICE_BY_LANG[detect_lang(text)]
    lang = lang or LANG_BY_PREFIX.get(voice[0], "en-us")
    if speed is None:
        speed = ES_SPEED if lang.startswith("es") else 1.0
    if lang.startswith("es"):
        text = respell_tech(text)
    kokoro = Kokoro(KOKORO_MODEL, KOKORO_VOICES)
    parts = [kokoro.create(c, voice=voice, speed=speed, lang=lang)
             for c in split_for_speech(text, MAX_SPEAK_CHARS)]
    rate = parts[0][1]
    if len(parts) == 1:
        audio = parts[0][0]
    else:
        import numpy as np
        gap = np.zeros(int(rate * 0.3), dtype=parts[0][0].dtype)
        audio = np.concatenate([x for a, _ in parts for x in (a, gap)][:-1])

    if out.endswith(".ogg"):
        with tempfile.TemporaryDirectory() as tmp:
            wav = os.path.join(tmp, "out.wav")
            sf.write(wav, audio, rate)
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav,
                 "-c:a", "libopus", "-b:a", "32k", "-ar", "48000", "-ac", "1", out])
    else:
        sf.write(out, audio, rate)
    return out


def creds():
    env = {}
    with open(os.path.expanduser("~/.claude/telegram.env")) as fh:
        for line in fh:
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    return env["TELEGRAM_BOT_TOKEN"], env["TELEGRAM_CHAT_ID"]


def send_text(text, reply_to=None):
    """Plain Telegram message. A spoken URL is useless: it has to be tappable."""
    import urllib.request, urllib.parse
    token, chat = creds()
    data = {"chat_id": chat, "text": text, "disable_web_page_preview": "true"}
    if reply_to:
        data["reply_to_message_id"] = str(reply_to)
    req = urllib.request.Request(
        "https://api.telegram.org/bot%s/sendMessage" % token,
        data=urllib.parse.urlencode(data).encode())
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["result"]["message_id"]


def send_file(method, field, path, filename, mime, reply_to=None, caption=None):
    """multipart/form-data by hand; stdlib has no multipart encoder."""
    token, chat = creds()
    boundary = "----totalbuild" + os.urandom(8).hex()
    fields = {"chat_id": chat}
    if reply_to:
        fields["reply_to_message_id"] = str(reply_to)
    if caption:
        fields["caption"] = caption[:1024]

    body = b""
    for key, value in fields.items():
        body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                 % (boundary, key, value)).encode()
    with open(path, "rb") as fh:
        blob = fh.read()
    body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"; "
             "filename=\"%s\"\r\nContent-Type: %s\r\n\r\n"
             % (boundary, field, filename, mime)).encode()
    body += blob + ("\r\n--%s--\r\n" % boundary).encode()

    req = urllib.request.Request(
        "https://api.telegram.org/bot{}/{}".format(token, method),
        data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        res = json.load(resp)
    chat_tail.note((res.get("result") or {}).get("message_id"))
    return res


def send_voice(path, reply_to=None, caption=None):
    return send_file("sendVoice", "voice", path, "reply.ogg", "audio/ogg",
                     reply_to=reply_to, caption=caption)


CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PDF_CSS = """
@page { margin: 14mm 12mm; }
body { font: 11pt/1.5 -apple-system, Helvetica, sans-serif; color: #1a1a1a; }
h1 { font-size: 19pt; border-bottom: 2px solid #333; padding-bottom: 4px; }
h2 { font-size: 14pt; margin-top: 18px; border-bottom: 1px solid #ccc; }
h3 { font-size: 12pt; margin-top: 14px; }
code { background: #f2f2f2; padding: 1px 4px; border-radius: 3px; font-size: 9.5pt; }
pre { background: #f6f6f6; padding: 9px; border-radius: 4px; overflow-wrap: break-word;
      white-space: pre-wrap; font-size: 9pt; border-left: 3px solid #999; }
table { border-collapse: collapse; width: 100%; font-size: 9.5pt; margin: 8px 0; }
th, td { border: 1px solid #ccc; padding: 5px 7px; text-align: left; vertical-align: top; }
th { background: #f0f0f0; }
blockquote { border-left: 3px solid #ccc; margin-left: 0; padding-left: 10px; color: #555; }
li { margin: 2px 0; }
"""


def md2pdf(md_path, out_pdf):
    """Markdown -> PDF using headless Chrome. No pandoc, no LaTeX."""
    import markdown as md

    with open(md_path) as fh:
        text = fh.read()
    html = md.markdown(text, extensions=["tables", "fenced_code", "toc", "sane_lists"])
    doc = ("<!doctype html><meta charset='utf-8'><title>%s</title><style>%s</style>%s"
           % (os.path.basename(md_path), PDF_CSS, html))

    if os.path.exists(out_pdf):
        os.remove(out_pdf)
    with tempfile.TemporaryDirectory() as tmp:
        page = os.path.join(tmp, "doc.html")
        with open(page, "w") as fh:
            fh.write(doc)
        try:
            # Chrome on this build writes the PDF and then never exits, so the
            # timeout is the normal path, not the error path. Its own
            # user-data-dir, or it fights the Chrome you have open.
            subprocess.run(
                [CHROME, "--headless=new", "--disable-gpu", "--no-first-run",
                 "--no-default-browser-check", "--disable-extensions",
                 "--no-pdf-header-footer", "--virtual-time-budget=5000",
                 "--user-data-dir=" + os.path.join(tmp, "profile"),
                 "--print-to-pdf=" + out_pdf, "file://" + page],
                capture_output=True, timeout=45,
            )
        except subprocess.TimeoutExpired:
            pass
    if not os.path.exists(out_pdf) or os.path.getsize(out_pdf) < 1000:
        raise RuntimeError("Chrome produced no usable PDF at " + out_pdf)
    return out_pdf


def download_telegram_file(file_id, dest):
    token, _ = creds()
    with urllib.request.urlopen(
        "https://api.telegram.org/bot{}/getFile?file_id={}".format(token, file_id), timeout=30
    ) as resp:
        info = json.load(resp)
    path = info["result"]["file_path"]
    url = "https://api.telegram.org/file/bot{}/{}".format(token, path)
    with urllib.request.urlopen(url, timeout=120) as src, open(dest, "wb") as out:
        out.write(src.read())
    return dest


def arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"

    if cmd == "transcribe":
        print(transcribe(sys.argv[2], lang=arg("--lang", "auto")))

    elif cmd == "speak":
        out = arg("--out", os.path.join(tempfile.gettempdir(), "tb-speak.ogg"))
        print(synth(sys.argv[2], out, voice=arg("--voice"),
                    speed=(float(_s) if (_s := arg("--speed")) else None), lang=arg("--lang")))

    elif cmd == "send":
        out = os.path.join(tempfile.gettempdir(), "tb-send.ogg")
        synth(sys.argv[2], out, voice=arg("--voice"),
              speed=(float(_s) if (_s := arg("--speed")) else None), lang=arg("--lang"))
        reply_to = arg("--reply-to")
        res = send_voice(out, reply_to=int(reply_to) if reply_to else None,
                         caption=arg("--caption"))
        print("sent voice message", res["result"]["message_id"])

    elif cmd == "sendtext":
        print("sent text", send_text(sys.argv[2], reply_to=arg("--reply-to")))

    elif cmd == "sendmd":
        src = sys.argv[2]
        out = arg("--out", os.path.join(tempfile.gettempdir(),
                                        os.path.splitext(os.path.basename(src))[0] + ".pdf"))
        md2pdf(src, out)
        reply_to = arg("--reply-to")
        res = send_file("sendDocument", "document", out, os.path.basename(out),
                        "application/pdf",
                        reply_to=int(reply_to) if reply_to else None,
                        caption=arg("--caption"))
        print("sent document", res["result"]["message_id"], out)

    elif cmd == "respell":   # what the Spanish phonemizer actually receives
        print(respell_tech(sys.argv[2]))

    elif cmd == "fetch":  # used by the poller for inbound voice notes
        print(download_telegram_file(sys.argv[2], sys.argv[3]))

    elif cmd == "selftest":
        cases = [
            # the message that shipped in the wrong voice
            ("Hola Fran. Codigo de run P5. Encontre la tarea: C30-2599, PDF "
             "first-page rendering in the generate-thumbnail worker. Es la "
             "subtarea de backend del story C30-2589.", "es"),
            ("vamos a correr el comando total build en una de mis tasks", "es"),
            ("¿Lo lanzo?", "es"),
            ("Found the backend subtask. Do you want me to start the build?", "en"),
            ("The pipeline depends on C30-2596 being merged, and it is in QA.", "en"),
            ("PDF thumbnail worker", "en"),  # no markers at all -> safe default
            ("", "en"),
        ]
        for text, want in cases:
            got = detect_lang(text)
            assert got == want, "%r -> %s, wanted %s" % (text[:40], got, want)
        assert VOICE_BY_LANG[detect_lang("Hola, necesito la tarea")] == "ef_dora"
        assert LANG_BY_PREFIX["ef_dora"[0]] == "es"
        assert VOICE_BY_LANG[detect_lang("Start the build please")] == "af_heart"
        print("ok, %d cases" % len(cases))

    elif cmd == "voices":
        from kokoro_onnx import Kokoro
        for v in sorted(Kokoro(KOKORO_MODEL, KOKORO_VOICES).get_voices()):
            print(v)

    else:
        print(__doc__)


if __name__ == "__main__":
    main()
