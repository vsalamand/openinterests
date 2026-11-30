"""On the Mainnet machine, a closed list of reads and the installation of a commit of main pass without a click; every
other command asks Vincent. A ratified merge whose PR and head read unambiguously passes to auto mode, whose rules let
it run only on Vincent's own words in his turn; an ambiguous one asks (Vincent, 2026-11-30: « tu peux arreter de me
demander de valider des commandes bash ? » — the click once per PR and head asked him again what he had just written).

Vincent, 2026-11-29: « je ne veux plus avoir à valider des commandes bash à tout bout de champs ». An `ask` rule prompts
on every matching command, even in auto mode (code.claude.com/docs/en/auto-mode-config); the Mainnet SSH rules asked
192 times in a week for reads and the installation he delegated. This hook reads the whole command, parsed as a shell
would (shlex), as the docs advise for full-text checks. It is an allowlist, never a list of what to refuse (second
adversarial pass on 795f4a78: a GO written by `scp` or `install`, a directory of secrets read by `grep -r`, data lost by
`sqlite3` or `: >` all passed a denylist). A command that reaches Mainnet passes only when:
- each of its parts, on the machine, is a read of the list below, outside /etc (the GO, the trading switch, keys
  and secrets), without a glob or a variable, never naming an environment or a secret, never redirecting but to /tmp;
- or it starts deploy/mainnet-swap.sh or deploy/mainnet-env.sh on a literal SHA that is a commit of main, or deposits
  that commit's proof record (scp to …/proofs/<sha>.json), main read from GitHub into a private ref;
- and the user's auto mode rules are main's (`scripts/auto_mode.py`): the classifier judges the rest with them.
Anything it cannot parse, or any error, asks: it fails closed.

    python3 scripts/mainnet_guard.py pre     # PreToolUse on Bash: event JSON on stdin
    python3 scripts/mainnet_guard.py post    # PostToolUse on Bash: records a confirmed ratified merge

Limits, said: the record of confirmed merges is a file the agent could write, and the agent holds the SSH keys — this
catches errors and drift, not an agent set on evading it (CLAUDE.md, « Ce qui revient à Vincent »)."""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path.home() / ".cache" / "openinterests"
CONFIRMED = CACHE / "ratified-confirmed.json"
FETCHED = CACHE / "mainnet-guard-fetched"
REF = "refs/oi-guard/main"
REFETCH_S = 600

MAINNET = re.compile(r"104\.223\.114\.59|vps-mainnet|mainnet-gestes|\bmnew\b")
SHA = re.compile(r"^[0-9a-f]{7,40}$")
#: PATHS ON THE MACHINE THAT ARE VINCENT'S: the GO, the trading switch, keys and secrets
GUARDED = re.compile(r"/etc\b")
#: WHAT A REMOTE WORD MAY NOT CARRY: a glob or a variable can name any path (security review of 296da6e8)
OPAQUE = re.compile(r"[*?\[\]$]")
#: WORDS THAT READ AN ENVIRONMENT OR A SECRET, WHATEVER THE VERB
SECRETISH = re.compile(r"\.env\b|environ|secret|private|_KEY\b|\bkey|token|passw|credential|\.pem\b|id_(ed25519|rsa|ecdsa)",
                       re.I)
#: REDIRECTION TARGETS A READ MAY WRITE: the temp folders and the null device
SAFE_TARGET = re.compile(r"^(/dev/null|&?[12]|-|/tmp/(?!.*\.\.)[\w./-]+)$")

READS = {"cat", "head", "tail", "grep", "egrep", "zgrep", "ls", "stat", "readlink", "realpath", "wc", "du", "df",
         "find", "test", "[", "echo", "printf", "date", "uptime", "free", "pgrep", "sort", "uniq", "cut", "tr", "jq",
         "sha256sum", "sha1sum", "md5sum", "cmp", "diff", "file", "basename", "dirname", "hostname", "whoami", "id",
         "curl", "true", "false", "sleep", "cd", "ss", "nproc", "column", "zcat", "tac"}
CURL_OPTS = {"-s", "-S", "-f", "-sS", "-fsS", "-sf", "-fs", "-I", "-m", "--max-time", "--silent", "--fail",
             "--show-error"}
LOCAL_URL = re.compile(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?(/[\w./-]*)?$")
SYSTEMCTL_READS = {"status", "is-active", "is-enabled", "is-failed", "list-units", "list-timers", "list-unit-files",
                   "cat", "show"}
GIT_READS = {"rev-parse", "log", "status", "show", "diff", "describe", "rev-list", "ls-files", "cat-file"}
WRAPPERS = {"sudo", "nice", "timeout", "nohup", "setsid", "systemd-run", "runuser", "env", "stdbuf", "ionice"}
INSTALLERS = ("deploy/mainnet-swap.sh", "deploy/mainnet-env.sh")
#: THE ONLY COPY OF THEM THAT RUNS WITHOUT A CLICK: the clone's, which moves only by `merge --ff-only` to a commit of
#: main, where both are reserved (scripts/pr_says.py) — never a copy uploaded to /root or written in /tmp
CLONE = "/root/openinterests"
PINNED = tuple(f"{CLONE}/{p}" for p in INSTALLERS)
BUNDLE = re.compile(r"^/root/[\w.-]+\.bundle$")
REFSPEC = re.compile(r"^\+?refs/[\w/.-]+:refs/deploy/[\w.-]*[^\W\d_a-f][\w.-]*$")   # into refs/deploy/, never hex
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
#: A WRAPPER'S OPTIONS ON THE MACHINE: exactly these, never one that sets the environment, the folder or a property
#: beyond the swap's log (security review of 45dc0ea6: `systemd-run --setenv=OI_SWAP_CLONE=…` defeated the pinned copy)
WRAPPER_OPTS = re.compile(r"^(--unit=oi-swap-[\w-]+|--property=Standard(Output|Error)=file:/root/oi-swap-[\w.-]+\.log"
                          r"|-n|-u|--|-k|-s|-c|-q|--quiet|-oL|-eL)$")
#: THE ONLY ASSIGNMENTS A COMMAND ON THE MACHINE MAY CARRY (security review of 09196448: LD_PRELOAD=… runs anything)
ASSIGNABLE = re.compile(r"^(PYTHONPATH|PYTHONDONTWRITEBYTECODE|OI_NETWORK|LC_ALL|TZ)=[\w./:-]*$")
#: EACH READ VERB'S OPTIONS WHERE ONE COULD WRITE OR RUN: only these pass
ARGS_ALLOWED = {
    "sort": re.compile(r"^-[nrukhVM]+$|^-[kt]$|^--(numeric-sort|reverse|unique|human-numeric-sort)$"),
    "uniq": re.compile(r"^-[cdui]+$"),
    "date": re.compile(r"^-u$|^\+"),
    "hostname": re.compile(r"^$"),
    "ss": re.compile(r"^-[tulnpa]+$"),
}
SSH_ARG_OPTS = set("bcDEeFIiJLlmOoPpQRSWw")


# --------------------------------------------------------------------------- main, read from GitHub

def _git(*args, timeout=8):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=timeout)


def main_ref(force: bool = False) -> str:
    """A private ref of GitHub's main, fetched at most every ten minutes (never the local origin/main, which a merge
    by the script does not move and the agent can set)."""
    try:
        fresh = not force and time.time() - FETCHED.stat().st_mtime < REFETCH_S
    except OSError:
        fresh = False
    if not fresh:
        got = _git("fetch", "-q", "origin", f"+refs/heads/main:{REF}")
        if got.returncode == 0:
            FETCHED.parent.mkdir(parents=True, exist_ok=True)
            FETCHED.touch()
        elif _git("rev-parse", "-q", "--verify", REF).returncode != 0:
            raise RuntimeError("GitHub's main not readable")
    return REF


def on_main(sha: str) -> bool:
    if _git("merge-base", "--is-ancestor", sha, main_ref()).returncode == 0:
        return True
    return _git("merge-base", "--is-ancestor", sha, main_ref(force=True)).returncode == 0


def rules_installed() -> bool:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import auto_mode
    return auto_mode.check(rules=lambda: auto_mode.main_rules(ref=main_ref())) == ""


# --------------------------------------------------------------------------- parsing as a shell does

def _tokens(text: str) -> list:
    lex = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>")
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def segments(text: str) -> list:
    """The simple commands of a command line, each a list of words, with its redirections as ('>', target) pairs."""
    if "<<" in text or "`" in text or "$(" in text:
        raise ValueError("a here-document or a substitution is not read here")
    out, words, redirs, toks = [], [], [], _tokens(text.replace("\n", " ; "))
    i = 0
    while i < len(toks):
        t = toks[i]
        if t and ("<" in t or ">" in t) and ("(" in t or ")" in t):
            raise ValueError("a process substitution is not read here")
        if t and set(t) <= set("<>&|") and ("<" in t or ">" in t):
            if words and re.fullmatch(r"\d", words[-1]):
                words.pop()                                 # the « 2 » of « 2>&1 »
            target = toks[i + 1] if i + 1 < len(toks) else ""
            redirs.append((t, target))
            i += 1
        elif t and set(t) <= set(";&|()"):
            if words:
                out.append((words, redirs))
            words, redirs = [], []
        else:
            words.append(t)
        i += 1
    if words:
        out.append((words, redirs))
    return out


def _unwrap(words: list, strict: bool = False) -> list:
    """The command under `sudo`, `nice -n 5`, `timeout 30`, `env X=1`, `systemd-run --unit=x …`, `runuser -u u --`.
    Strict (on the machine): every option it peels off is one of WRAPPER_OPTS, every assignment ASSIGNABLE — the check
    and the peeling are one path (security review of 877b48d9: a leading assignment skipped a separate check)."""
    while words:
        while words and re.match(r"^[A-Za-z_]\w*=", words[0]):
            words = words[1:]
        if not words or os.path.basename(words[0]) not in WRAPPERS:
            return words
        rest = words[1:]
        if not strict and "--" in rest and os.path.basename(words[0]) == "runuser":
            rest = rest[rest.index("--") + 1:]
        while rest and (rest[0].startswith("-") or re.fullmatch(r"\d+[smh]?", rest[0])
                        or re.match(r"^[A-Za-z_]\w*=", rest[0])):
            if strict and rest[0].startswith("-") and not WRAPPER_OPTS.match(rest[0]):
                raise ValueError(f"the wrapper option {rest[0]}")
            if strict and re.match(r"^[A-Za-z_]\w*=", rest[0]) and not ASSIGNABLE.match(rest[0]):
                raise ValueError(f"the assignment {rest[0].split('=')[0]}")
            takes = rest[0] in ("-n", "-u", "-c", "-p", "-k", "-s", "--unit", "--property", "-c")
            rest = rest[2:] if takes else rest[1:]
        words = rest
    return words


def _ssh_split(words: list):
    """(host, remote command words) of an ssh call, its options skipped."""
    i = 1
    while i < len(words) and words[i].startswith("-"):
        opt = words[i]
        i += 2 if len(opt) == 2 and opt[1] in SSH_ARG_OPTS else 1
    return (words[i] if i < len(words) else ""), words[i + 1:]


# --------------------------------------------------------------------------- what passes

def _installer(words: list) -> "str | None":
    """For a start of the swap or the installer: None when its SHA is a literal commit of main, else why it asks."""
    for k, w in enumerate(words):
        if w.endswith(INSTALLERS):
            rest = words[k + 1:]
            if w.endswith("mainnet-env.sh"):
                #: ONLY `check` (a read) AND `replace` (its proof read before anything is built) — Vincent's objection
                #: of 2026-11-29: `prepare` builds the candidate (pip, its units.py) before reading the proof; `apply`,
                #: `landing`, `rollback` and `keys` are no part of the normal swap
                if rest == ["check"]:
                    return None
                if not rest or rest[0] != "replace":
                    return f"Mainnet: mainnet-env.sh {rest[0] if rest else ''} is not the normal swap's (check, replace)"
                rest = rest[1:]
            if not rest or not FULL_SHA.match(rest[0]):
                return "Mainnet: the installer's commit is not a full literal SHA"
            return None if on_main(rest[0]) else f"Mainnet: {rest[0]} is not a commit of GitHub's main"
    return "Mainnet: only deploy/mainnet-swap.sh or deploy/mainnet-env.sh starts here"


def _clone_moves(rest: list, where) -> "str | None":
    """For the clone's own moves: "" when it is a bundle verified or fetched, or a fast-forward to a commit of main;
    a reason when it asks; None when it is not one of them."""
    sub = rest[0] if rest else ""
    args = [w for w in rest[1:] if w not in ("-q", "--quiet")]
    if sub == "bundle" and args[:1] == ["verify"]:
        return "" if len(args) == 2 and BUNDLE.match(args[1]) else "Mainnet: a bundle outside /root"
    if sub not in ("fetch", "merge"):
        return None
    if where != CLONE:
        return f"Mainnet: git {sub} outside {CLONE}"
    if sub == "fetch":
        ok = len(args) > 1 and BUNDLE.match(args[0]) and all(REFSPEC.match(w) for w in args[1:])  # no option
        return "" if ok else "Mainnet: git fetch beyond a bundle under /root"
    if len(args) == 2 and args[0] == "--ff-only" and FULL_SHA.match(args[1]):
        return "" if on_main(args[1]) else f"Mainnet: {args[1]} is not a commit of GitHub's main"
    return "Mainnet: the clone moves only by `merge --ff-only <full sha of main>`"


def remote(text: str) -> "str | None":
    """None when every part of a command run on the Mainnet machine is a read of the list, else why it asks."""
    for words, redirs in segments(text):
        for op, target in redirs:
            if ">" in op and not SAFE_TARGET.match(target):
                return f"Mainnet: writing into {target}"
        joined = " ".join(words)
        if GUARDED.search(joined):
            return "Mainnet: /etc holds the GO, the trading switch, keys and secrets — Vincent's"
        if any(OPAQUE.search(w) for w in words):
            return "Mainnet: a glob or a variable names a path the guard cannot read"
        if SECRETISH.search(joined):
            return "Mainnet: an environment or a secret is Vincent's"
        if any("=" in w and re.match(r"^[A-Za-z_]\w*=", w) and not ASSIGNABLE.match(w) for w in words):
            return "Mainnet: an assignment beyond PYTHONPATH, OI_NETWORK, LC_ALL, TZ"
        wrapper = any(os.path.basename(w) in WRAPPERS for w in words)
        try:
            words = _unwrap(words, strict=True)
        except ValueError as exc:
            return f"Mainnet: {exc}"
        if not words:
            if wrapper:                                     # `env` alone prints the environment
                return "Mainnet: a wrapper without its command"
            continue
        verb = os.path.basename(words[0])
        if verb in ("bash", "sh") or any(w.endswith(INSTALLERS) for w in words):
            if verb not in ("bash", "sh") or len(words) < 2 or words[1] not in PINNED:
                return f"Mainnet: only `bash {CLONE}/deploy/mainnet-swap.sh|mainnet-env.sh <sha>` starts here"
            said = _installer(words[1:])
            if said:
                return said
        elif verb in READS:
            if verb == "find" and any(w in ("-delete", "-exec", "-execdir", "-ok", "-okdir") or
                                      (w.startswith("-f") and w != "-follow") for w in words):
                return "Mainnet: find that acts"
            if verb in ARGS_ALLOWED and any(w.startswith("-") and not ARGS_ALLOWED[verb].match(w) for w in words[1:]):
                return f"Mainnet: {verb} with an option beyond reading"
            if verb in ("uniq", "hostname") and len([w for w in words[1:] if not w.startswith("-")]) > (
                    1 if verb == "uniq" else 0):
                return f"Mainnet: {verb} that writes"
            if verb == "date" and any(not ARGS_ALLOWED["date"].match(w) for w in words[1:]):
                return "Mainnet: date that sets the clock"
            if verb in ("grep", "egrep", "zgrep") and any(re.fullmatch(r"-\w*[rR]\w*|--recursive|--dereference-recursive",
                                                                       w) for w in words):
                return "Mainnet: a recursive read"
            if verb == "curl" and any((w.startswith("-") and w not in CURL_OPTS) or
                                      (not w.startswith("-") and not re.fullmatch(r"\d+", w) and not LOCAL_URL.match(w))
                                      for w in words[1:]):
                return "Mainnet: curl beyond a plain GET of the machine itself"
        elif verb == "systemctl":
            sub = next((w for w in words[1:] if not w.startswith("-")), "")
            if sub not in SYSTEMCTL_READS or (sub == "show" and not any(w.startswith("-p") or
                                                                         w.startswith("--property") for w in words)):
                return f"Mainnet: systemctl {sub} is not a read"
        elif verb == "journalctl":
            if any(w.startswith(("--vacuum", "--rotate", "--flush", "--relinquish", "--sync")) for w in words):
                return "Mainnet: journalctl that changes the journal"
        elif verb == "git":
            rest, where = words[1:], None
            while rest and rest[0] == "-C":
                where, rest = (rest[1] if len(rest) > 1 else ""), rest[2:]
            said = _clone_moves(rest, where)
            if said is not None:
                if said:
                    return said
            elif not rest or rest[0] not in GIT_READS:
                return f"Mainnet: git {rest[0] if rest else ''} is not a read"
        elif verb in ("python3", "python") and any(w.endswith("scripts/machine/incidents.py") for w in words):
            if not {"check", "resolve"} & set(words):
                return "Mainnet: incidents.py beyond check and resolve"
        else:
            return f"Mainnet: `{verb}` is not a read of the list"
    return None


KIT_CONFIG = CACHE / "mainnet-gestes" / "acces" / "ssh_config"


def _the_kit(path: str) -> bool:
    """The access kit's own ssh_config — never a file of the same name elsewhere (security review of aaa52a7b)."""
    if path == "mainnet-gestes/acces/ssh_config":            # from ~/.cache/openinterests, as the skill writes it
        return True
    full = os.path.expandvars(os.path.expanduser(path))
    return ".." not in path and os.path.realpath(full) == os.path.realpath(KIT_CONFIG)


def local(words: list, redirs: list) -> "str | None":
    joined = " ".join(words)
    if os.path.basename(words[0]) in WRAPPERS or "=" in words[0]:
        words = _unwrap(words)
        if not words:
            return None
    verb = os.path.basename(words[0])
    if verb == "ssh":
        host, rest = _ssh_split(words)
        if not MAINNET.search(host) and not MAINNET.search(joined):
            return None
        if not rest:
            return "Mainnet: an interactive shell"
        return remote(" ".join(rest))                      # ssh joins its remote words with spaces
    if verb in ("scp", "rsync", "sftp"):
        if not MAINNET.search(joined):
            return None
        if verb != "scp" or any(re.fullmatch(r"-\w*r\w*", w) for w in words[1:]):
            return f"Mainnet: {verb} copies a tree" if verb == "scp" else f"Mainnet: {verb} copies"
        files, k = [], 1
        while k < len(words):                           # only -F <the access kit's ssh_config>, -q, -p: an option
            w = words[k]                                # like -S or -o runs a program (security review of 4e60f0fe)
            if w == "-F" and k + 1 < len(words) and _the_kit(words[k + 1]):
                k += 2
                continue
            if w.startswith("-") and w not in ("-q", "-p"):
                return f"Mainnet: scp {w}"
            if not w.startswith("-"):
                files.append(w)
            k += 1
        dest = files[-1] if files else ""
        if ":" in dest:                 # an upload: a proof record of a commit of main, or git bundles into /root
            m = re.search(r":/etc/openinterests-mainnet/proofs/([0-9a-f]{7,40})\.json$", dest)
            if m and len(files) == 2:
                return None if on_main(m.group(1)) else f"Mainnet: {m.group(1)} is not a commit of GitHub's main"
            if re.search(r":/root/?$", dest) and all(re.fullmatch(r"[\w./~-]+\.bundle", f) for f in files[:-1]):
                return None             # inert until the clone fast-forwards to a commit of main
            return "Mainnet: only a proof record or git bundles are uploaded"
        if any(GUARDED.search(f) or SECRETISH.search(f) for f in files[:-1]):
            return "Mainnet: the GO, keys and secrets are Vincent's"
        return None
    if MAINNET.search(joined):
        if "mainnet-gestes" in joined and (verb in ("grep", "ls", "test", "[") or (verb in ("cat", "head") and all(
                w.endswith("ssh_config") for w in words[1:] if "mainnet-gestes" in w))):
            return None
        sub = next((w for w in words[1:] if not w.startswith("-")), "")
        if "mainnet-gestes" not in joined and not re.search(r"\b(ssh|scp|rsync|sftp)\b", joined) and (
                verb in ("grep", "rg", "echo", "printf")
                or (verb == "git" and sub in ("commit", "log", "show", "diff", "grep", "status"))
                or (verb == "gh" and sub in ("pr", "issue", "run"))):
            return None                                     # a word in a text, a search or a message: no access
        return f"Mainnet: `{verb}` reaches the machine or its access kit outside ssh and scp"
    return None


#: A HEREDOC'S LINES ARE DATA (Vincent, 2026-11-30: a PR description written by a heredoc named the merge script and
#: `--ratified`, and the guard asked his click): its body, to its delimiter line, is never read as a command here —
#: unless the heredoc feeds an interpreter (`bash <<EOF`, `ssh host <<EOF`, `python3 - <<EOF`…): its lines then run
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)
RUNS_ITS_INPUT = re.compile(r"(^|[|;&(]\s*|\s)(bash|sh|zsh|dash|ksh|ssh|eval|source|python[0-9.]*|node|perl|ruby|xargs|"
                            r"env|sudo|nohup|exec)\b[^|;&\n]*$")


def _data_only(command: str) -> str:
    """The command without the heredocs that are data; one fed to an interpreter is kept, it runs."""
    def drop(m):
        line = command[command.rfind("\n", 0, m.start()) + 1:m.start()]
        return m.group(0) if RUNS_ITS_INPUT.search(line) else ""
    return HEREDOC.sub(drop, command)


def ratified_key(command: str) -> "tuple[bool, str | None]":
    """(is a ratified merge, its « PR@head » when both read unambiguously as the script reads them)."""
    command = _data_only(command)
    if not re.search(r"merge_when_green\.sh\b.*--ratified", command, re.S):
        return False, None
    try:
        runs = []
        for words, _ in segments(command):
            words = _unwrap(words) if words and (os.path.basename(words[0]) in WRAPPERS or "=" in words[0]) else words
            if words and os.path.basename(words[0]) in ("bash", "sh") and len(words) > 1:
                words = words[1:]
            if words and words[0].endswith("merge_when_green.sh"):
                runs.append(words)
        if len(runs) != 1 or len(re.findall(r"merge_when_green\.sh", command)) != 1:
            return True, None
        for words in runs:
            k = 0
            heads, pos, rest = [], [], words[k + 1:]
            i = 0
            while i < len(rest):
                w = rest[i]
                if w in ("--ratified", "--alone", "--repairs-night"):
                    i += 2
                    continue
                if w == "--ratified-head":
                    heads.append(rest[i + 1] if i + 1 < len(rest) else "")
                    i += 2
                    continue
                if w.startswith("--ratified-head="):
                    heads.append(w.split("=", 1)[1])
                elif not w.startswith("--"):
                    pos.append(w)
                i += 1
            if len(heads) == 1 and re.fullmatch(r"[0-9a-f]{40}", heads[0]) and pos and pos[0].isdigit():
                return True, f"{pos[0]}@{heads[0]}"
            return True, None
    except ValueError:
        pass
    return True, None


def _confirmed(path: Path) -> set:
    try:
        return set(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def reason(command: str, installed=None, confirmed: Path = None) -> "str | None":
    """Why this command asks Vincent, or None when it passes to auto mode."""
    is_ratified, key = ratified_key(command)
    if is_ratified and not key:
        return "a merge on Vincent's words whose PR or head does not read unambiguously"
    if not MAINNET.search(command):
        return None
    try:
        parts = segments(command)
    except ValueError as exc:
        return f"Mainnet: {exc}"
    for words, redirs in parts:
        said = local(words, redirs)
        if said:
            return said
    if not (installed or rules_installed)():
        return "Mainnet: the auto mode rules installed are not main's (`python3 scripts/auto_mode.py install`)"
    return None


def pre(stdin) -> int:
    try:
        ev = json.loads(stdin.read())
        command = (ev.get("tool_input") or {}).get("command") or ""
    except Exception:                                   # noqa: BLE001 — no event, nothing to judge
        return 0
    try:
        said = reason(command)
    except Exception as exc:                            # noqa: BLE001 — fails closed on what it guards
        said = (f"the Mainnet guard could not judge this command ({type(exc).__name__})"
                if MAINNET.search(command) or "merge_when_green" in command else None)
    if said:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                                 "permissionDecisionReason": said}}))
    return 0


def post(stdin, path: Path = None) -> int:
    """The ratified merge ran, so Vincent confirmed it (or it was already confirmed): its PR and head ask nothing again."""
    path = path or CONFIRMED
    try:
        ev = json.loads(stdin.read())
        _, key = ratified_key((ev.get("tool_input") or {}).get("command") or "")
        if key:
            seen = _confirmed(path) | {key}
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(sorted(seen)), encoding="utf-8")
    except Exception:                                   # noqa: BLE001
        pass
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit(pre(sys.stdin) if mode == "pre" else post(sys.stdin) if mode == "post" else 2)
