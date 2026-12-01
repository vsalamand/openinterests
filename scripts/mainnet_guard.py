"""On Mainnet, only a destructive action asks Vincent's click; everything else passes to auto mode without one (Vincent,
2026-11-30: « arrete completement de me demander de valider des commandes », then « je ne veux pas de garde, sauf si
c'est une action destructrice de » — his message cut there, read « de données ou de capital »). Closed by default where
it cannot read what runs (security review read on 2026-12-01, Vincent's « ok »): inline code given to an interpreter,
a program it does not know on Mainnet's folders — rare in our real gestures, none of which asks (the test of REAL).

Destructive, as this guard reads it, on the Mainnet machine or its access kit:
- data: deleting, overwriting or emptying — rm, rmdir, unlink, shred, truncate, dd, mkfs, wipefs, userdel, a `>`
  redirection, cp/mv/install/ln/tee/sed -i/sort -o/uniq/tar -x/gzip/rsync/scp onto a path outside /tmp (the guard
  cannot know whether it exists, so it reads every such path as existing; the proof records and the git bundles under
  /root that the installation deposits are not), SQL that deletes or changes rows (DELETE, DROP, UPDATE, TRUNCATE,
  ALTER, REPLACE, or SQL read from an input it cannot see), git that rewrites or deletes (push --force, reset --hard,
  clean, branch -D…), crontab -r, journalctl --vacuum, find -delete, a package removed;
- the service: systemctl stop|disable|mask|kill|reset-failed|isolate and restart|start|reload (a restart outside the
  swap takes the site away), service …, kill/pkill/killall, reboot/shutdown/poweroff, caddy stop|reload, ss -K,
  deploy/mainnet-env.sh beyond check|inspect|replace|prepare|landing (rollback, keys, apply, switch, site),
  deploy/public-gate.sh beyond prepare|check (apply, refresh, rollback);
- the capital: any write under /etc/openinterests-mainnet but the proof record of a commit of main (the GO, the trading
  switch, the bot's settings, the pinned keys), any write under the machine's SSH folders; the swap or the installer on
  a commit outside GitHub's main, or run from a copy other than the clone's, or the clone moved but to a commit of main —
  the check that protects the capital, kept; reading a secret (any .env — trading.env, approval.env, paper.env —, a
  private key, a process's environment or memory): a secret read leaves the machine, a loss;
- an append (`>>`, `tee -a`) anywhere but /tmp and the swap's log /root/oi-swap-*.log: under the clone, /etc or a
  dotfile of /root it changes what runs;
- a program the guard cannot read: a script other than the clone's, a shell or an interpreter fed from a file, an
  interactive shell, an option or an assignment that runs a program (scp -S, -o ProxyCommand, LD_PRELOAD, BASH_ENV…);
  a program of the clone whose text, read here at the same path, deletes, overwrites or runs a command (os.remove,
  shutil.rmtree, .write_text, open(…, "w"), subprocess, os.system…; an append to a registry is a record and passes);
  `python -m` but json.tool, platform, sysconfig, site. A launcher (sudo, doas, busybox, flock, chroot, setpriv,
  unshare, nsenter, script -c, stdbuf, ionice, chrt, taskset, command, uv run, poetry run…) is peeled and the command
  it runs judged (an option of uv run it does not read, or a target other than an interpreter, asks); pipx run, uvx
  run a package it cannot read. Of the release the swap installed (/srv/openinterests-mainnet/current or
  releases/<sha>), only its diagnostics (RELEASE_READS) are read here at the same path, as the clone's. A variable set
  once on its own (`C=~/…/ssh_config; ssh -F $C mnew …`) is read back where a word is exactly `$C` or starts with
  `$C/`; set twice, by +=, for, read, export…, or after source, . or eval, it is opaque.

Closed by default, on the machine, whatever the text says:
- inline code given to an interpreter — `python -c`, `perl -e`, `node -e`, `ruby -e`, `php -r`, any option of an
  interpreter but python's that run nothing (-u, -B, -I, -W x, -X x), code fed through a heredoc; an awk program that
  writes, runs or reads beyond its files (print >, |, system, getline, ENVIRON…), where `{print $1}` passes. Python
  passes when it only reads and prints, read with `ast` (_python_reads: a closed list of modules, no eval, exec,
  getattr, dunder, os beyond its reads, open only to read); a program of the clone or the release, read here, and
  `python -m` of a module that only reads pass. Typed on this Mac,
  inline code (read per interpreter: its code letter, what follows it in the word or the next word) asks when it names
  the Mainnet machine or its access kit, or destroys; an option it does not read asks;
- a program the guard does not know (neither a reader nor a verb it judges) given code (-c, -e, --eval, --exec,
  --command), or with an argument — an option's glued value included (`-o/srv/x`) — that names, resolves under or
  above, or may reach through a variable, a glob or input listed at run time, /var/lib/openinterests-mainnet, /srv,
  /etc/openinterests-mainnet or the clone; its arguments are also read as words, a destructive word asks;
- git writing a file by its own option (`diff --output`, `format-patch -o`) outside /tmp, `git -c` beyond a few display
  settings (core.pager, core.fsmonitor, alias.… run programs), git beyond a read outside the clone and /tmp.

Not read, a limit kept: whether the auto mode rules installed are main's. Asking every Mainnet command while they differ
is the rain of clicks Vincent refuses (2026-12-01: « je ne veux pas être un goulot d'étranglement »); the session start
hook says the difference (`scripts/auto_mode.py check`).

Everything else passes: every read (files, /etc but secrets, journalctl, systemctl status|show|is-active|list-*, loops),
the swap and mainnet-env.sh check|inspect|replace|prepare|landing on a commit of main, its proof record and the git
bundles deposited, any merge (the merge script judges the head it was given; the auto mode rules let a ratified one run
only on Vincent's own words in his turn), a heredoc of data that names no destructive word and feeds no interpreter.

What cannot be parsed and reaches Mainnet (a heredoc, a here-string, `$(…)`, backticks, a process substitution) is read
as text, every heredoc's body included, never removed: it asks when a destructive word appears anywhere in it, or, in
what runs on the machine, an interpreter at a command's place (a line's start, after `|`, `;`, `&`, a quote or `$(`).
Typed here, such a text counts only when it runs something towards the machine (Vincent, 2026-12-01: « je ne veux pas
gérer ces commandes »): an ssh, scp, rsync or sftp named anywhere in its shell, or code that runs a command or builds
its calls from strings (subprocess, os.system, exec, eval, getattr, __import__…) — the bodies of quoted heredocs fed
to cat, tee, git commit or gh are data, those fed to python, perl, ruby, node or php are code read for those marks,
unless the shell also runs a file or a shell (bash, sh, source, ., ./x, chmod +x, an interpreter given a file): then
every body counts. A test file, a PR description or a commit message
that cites `ssh mnew 'rm -rf …'` passes; files are written with the file tools, which this Bash hook does not read.
Any error on a Mainnet command asks: it fails closed.

    python3 scripts/mainnet_guard.py pre     # PreToolUse on Bash: event JSON on stdin
    python3 scripts/mainnet_guard.py post    # PostToolUse on Bash: kept registered, records nothing any more

Limits, said: a list of destructive actions is incomplete by nature, and is not widened review after review — what
it does not name passes (a program of the clone that deletes by design, a known verb it does not judge on a folder
outside the four above, `date -s`, a firewall rule, chmod outside the settings, a secret read through a list built at
run time); a machine reached under a name the guard does not know (a variable, an alias of ~/.ssh/config) is
not read; the agent holds the SSH keys and could write around any check here. This catches errors and drift, not an
agent set on evading it (CLAUDE.md, « Ce qui revient à Vincent »); the separations that hold are on the machine: the
proof record, the trading switch, the GO read at every entry."""
from __future__ import annotations

import fnmatch
import json
import os
import posixpath
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path.home() / ".cache" / "openinterests"
FETCHED = CACHE / "mainnet-guard-fetched"
REF = "refs/oi-guard/main"
REFETCH_S = 600

MAINNET = re.compile(r"104\.223\.114\.59|vps-mainnet|mainnet-gestes|\bmnew\b")
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
HOME = "/root"
CLONE = "/root/openinterests"
INSTALLERS = ("deploy/mainnet-swap.sh", "deploy/mainnet-env.sh")
#: THE ONLY COPY OF THEM THAT RUNS WITHOUT A CLICK: the clone's, which moves only by `merge --ff-only` to a commit of
#: main, where both are reserved (scripts/pr_says.py) — never a copy uploaded to /root or written in /tmp
PINNED = tuple(f"{CLONE}/{p}" for p in INSTALLERS)
GATE = f"{CLONE}/deploy/public-gate.sh"
ENV_READS = {"check", "inspect"}
ENV_ON_MAIN = {"replace", "prepare", "landing"}
GATE_READS = {"prepare", "check"}
CAPITAL = "/etc/openinterests-mainnet"
#: FOLDERS WHERE EVERY FILE IS VINCENT'S: the GO, the trading switch, the bot's settings, keys
STRICT = (CAPITAL, "/etc/ssh", "/root/.ssh")
#: SECRET FILES OUTSIDE THEM: a recursive read of a folder above one reads it
SECRET_FILES = (f"{CLONE}/.env", "/root/.env", "/etc/shadow", "/etc/gshadow")
PROOF = re.compile(r"^/etc/openinterests-mainnet/proofs/([0-9a-f]{7,40})\.json$")
BUNDLE = re.compile(r"^/root/[\w.-]+\.bundle$")
REFSPEC = re.compile(r"^\+?refs/[\w/.-]+:refs/deploy/[\w.-]*[^\W\d_a-f][\w.-]*$")   # into refs/deploy/, never hex
SCRATCH = ("/tmp", "/var/tmp")
#: A WORD THAT NAMES A SECRET, WHATEVER THE VERB THAT READS IT
SECRET = re.compile(r"\.env\b|environ\b|secret|private|token|passw|credential|\.pem\b|\.key\b|\bg?shadow\b|"
                    r"\bid_(ed25519|rsa|ecdsa|dsa)(?![\w.-]*\.pub\b)|ssh_host_\w+_key(?!\.pub)", re.I)
#: A WORD THE GUARD CANNOT RESOLVE TO ONE PATH: a glob, a variable, a brace expansion
OPAQUE = re.compile(r"[*?\[\]$`{}]")
#: REDIRECTION TARGETS THAT WRITE NOTHING
STREAMS = {"-", "&1", "&2", "1", "2", "&-", "/dev/null", "/dev/stdout", "/dev/stderr"}

#: LAUNCHERS WHOSE COMMAND IS JUDGED, NOT THEM (security review of 49c2df42: `busybox rm`, `flock <f> rm` read as reads)
STRICT_WRAPPERS = {"sudo", "nice", "timeout", "nohup", "setsid", "systemd-run", "runuser", "env", "stdbuf", "ionice"}
WRAPPERS = STRICT_WRAPPERS | {"exec", "builtin", "command", "doas", "busybox", "flock", "chroot", "setpriv", "unshare",
                              "nsenter", "script", "chrt", "taskset"}
#: AN APPEND DESTROYS NOTHING ONLY HERE: /tmp, and the swap's own log
SWAP_LOG = re.compile(r"^/root/oi-swap-[\w.-]+\.log$")
#: `python -m` MODULES THAT ONLY READ
READ_MODULES = {"json.tool", "platform", "sysconfig", "site"}
#: MARKS OF A PROGRAM THAT DELETES, OVERWRITES OR RUNS A COMMAND, read in a program of the clone (an append is a record)
CODE_DESTROYS = re.compile(r"os\.(remove|unlink|rmdir|removedirs|system|truncate|kill|popen|exec\w*|spawn\w*)|"
                           r"shutil\.(rmtree|move)|\brmtree\(|\.unlink\(|\.rmdir\(|\.write_(text|bytes)\(|"
                           r"open\([^)]*,\s*(mode\s*=\s*)?['\"][wx+]|\.open\(\s*(mode\s*=\s*)?['\"][wx+]|subprocess|"
                           r"child_process|\bsystem\s*\(")
#: VERBS KNOWN TO READ: any other verb has its arguments read as words for a destructive one
KNOWN_READERS = {"cat", "head", "tail", "less", "more", "grep", "egrep", "fgrep", "zgrep", "rg", "ag", "ack", "rgrep",
                 "jq", "yq", "sort", "uniq", "cut", "paste", "join", "nl", "od", "hexdump", "xxd", "strings", "zcat",
                 "zless", "bzcat", "xzcat", "zstdcat", "tac", "diff", "cmp", "comm", "fold", "fmt", "column",
                 "getent", "sed", "base64", "sha512sum", "rev", "tree", "lsattr", "getfacl", "openssl", "nc", "dig",
                 "host", "ping", "traceroute", "vmstat", "iostat", "top", "htop", "sar", "dmesg", "loginctl",
                 "timedatectl", "hostnamectl", "resolvectl", "networkctl"}
#: A WRAPPER'S OPTIONS ON THE SWAP: exactly these, never one that sets the environment, the folder or a property beyond
#: the swap's log (security review of 45dc0ea6: `systemd-run --setenv=OI_SWAP_CLONE=…` defeated the pinned copy)
WRAPPER_OPTS = re.compile(r"^(--unit=oi-swap-[\w-]+|--property=Standard(Output|Error)=file:/root/oi-swap-[\w.-]+\.log"
                          r"|-n|-u|--|-k|-s|-c|-q|--quiet|-oL|-eL)$")
#: THE ONLY ASSIGNMENTS THE SWAP MAY CARRY (security review of 09196448: LD_PRELOAD=… runs anything)
ASSIGNABLE = re.compile(r"^(PYTHONPATH|PYTHONDONTWRITEBYTECODE|OI_NETWORK|LC_ALL|TZ)=[\w./:-]*$")
#: ASSIGNMENTS THAT RUN A PROGRAM THE GUARD CANNOT READ, ON ANY COMMAND
CODE_ENV = re.compile(r"^(LD_\w+|BASH_ENV|ENV|BASH_FUNC_\S*|PATH|IFS|PS4|SHELLOPTS|BASHOPTS|PROMPT_COMMAND|PYTHONSTARTUP|"
                      r"PYTHONHOME|PYTHONINSPECT|PERL5OPT|PERL5LIB|PERLLIB|RUBYOPT|RUBYLIB|NODE_OPTIONS|GIT_\w+|PAGER|"
                      r"\w*EDITOR|OI_SWAP_\w+)=|^PYTHONPATH=.*(/tmp|\.\.)")
ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*=")
#: `uv run` OPTIONS THAT TAKE A VALUE
RUN_TAKES = {"--with", "--with-editable", "--with-requirements", "--python", "-p", "--project", "--directory",
             "--package", "--extra", "--group", "--index", "--index-url"}
RUN_FLAGS = {"-q", "--quiet", "--frozen", "--locked", "--no-sync", "--isolated", "--no-project", "--no-dev"}
#: OPTIONS THAT GIVE A PROGRAM ITS CODE: given to a program the guard does not know, on the machine, they ask
CODE_OPTS = re.compile(r"^(-c|-e|--eval|--exec|--command)(=.*)?$")
KEYWORDS = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "{", "}", "!", "time", "esac"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
INTERPRETER_NAMES = (r"python[\d.]*|pypy[\d.]*|perl[\d.]*|ruby[\d.]*|node|nodejs|bun|deno|php[\d.]*|lua(?:jit|[\d.]+)?|"
                     r"Rscript|tclsh[\d.]*|expect|julia|[gmn]?awk")
INTERPRETERS = re.compile(r"^(" + INTERPRETER_NAMES + r")$")
AWK = re.compile(r"^[gmn]?awk$")
#: WHAT AN AWK PROGRAM CANNOT DO AND STILL BE READ AS A READ: write (> or |), run (system, |&), read input or the
#: environment the guard cannot see (getline, ENVIRON, PROCINFO), load (@include)
AWK_ACTS = re.compile(r"system|getline|ENVIRON|PROCINFO|close|fflush|@|\|&|\bprintf?\b[^;}]*[>|]|(?<!\|)\|(?!\|)")
#: PYTHON'S OPTIONS THAT RUN NOTHING (no -c, no -m): a program of the clone may follow them
PYTHON_FLAGS = re.compile(r"^-[uBIOsSEqbdvR]+$")
#: AN INTERPRETER AT A COMMAND'S PLACE IN A TEXT THE GUARD CANNOT PARSE (a heredoc fed to it, a substitution)
INTERPRETER_IN_TEXT = re.compile(
    r"(?:^|[\n;&|(`'\"{]|\$\()\s*(?:(?:sudo|doas|nice|ionice|timeout|nohup|setsid|env|exec|command|stdbuf|time|busybox|"
    r"xargs)(?:\s+[^\s;&|'\"]+)*?\s+)?(?:[\w./-]*/)?(" + INTERPRETER_NAMES + r")(?=[\s'\";|&)`]|$)")
#: A TEXT TYPED HERE THAT THE GUARD CANNOT PARSE RUNS SOMETHING TOWARDS THE MACHINE ONLY THROUGH ONE OF THESE: a remote
#: copy or shell at a command's place (a line's start, after ; & | ( { or `, `$(`, a launcher, `-c "`), or code that runs
#: a command. Without them, a heredoc that names the machine is text (a test file, a PR description): it passes.
CMD_AT = (r"(?:^|[\n;&|{`]|(?:^|(?<=[\s;&|]))\(|\$\(|-c\s+['\"])[ \t]*(?:(?:do|then|else|!|xargs(?:\s+-\S+)*|sudo|doas|"
          r"nohup|setsid|timeout\s+\S+|env(?:\s+\w+=\S*)*|exec|command|nice(?:\s+-n\s*\S+)?|watch|time|eval|parallel|"
          r"\w+=\S*)\s+)*")
LOCAL_REACH = re.compile(CMD_AT + r"(?:\S*/)?(?:ssh|scp|rsync|sftp|autossh|mosh)(?![\w.-])")
#: OUTSIDE THE BODIES OF DATA OR CODE, A REMOTE COPY OR SHELL NAMED ANYWHERE (behind if, until, caffeinate, bash -lc…)
LOCAL_ANY = re.compile(r"(?<![\w.-])(?:ssh|scp|rsync|sftp|autossh|mosh)(?![\w.-])")
LOCAL_RUNS = re.compile(r"subprocess|os\.(system|popen|exec\w*|spawn\w*|posix_spawn\w*)|"
                        r"(?<![-\w.])(exec|eval)(?=\s*[(\s\"'{$`])|Popen|"
                        r"child_process|pty\.spawn|\bsystem\s*[(\"'$@]|popen|%x[({\[]|\bqx\b|\bIO\.popen|fabric|paramiko|"
                        r"asyncssh|pexpect|\bspawn\w*\s*\(")
#: IN A BODY OF CODE, ALSO WHAT BUILDS A CALL FROM A STRING (getattr(os, "sys" + "tem"), __import__, importlib…)
CODE_RUNS = re.compile(LOCAL_RUNS.pattern + r"|getattr|__import__|importlib|__builtins__|\bbuiltins\b|ctypes|\bpty\b|"
                       r"(?<![\w.])compile\s*\(|globals\s*\(|\bsend\s*\(|\bdo\s+[\"'$]|\brequire\b")
#: A SHELL PART THAT RUNS A FILE OR A PROGRAM FROM A TEXT: then no heredoc body is data (a file written then run)
RUNS_A_FILE = re.compile(CMD_AT + r"(?:(?:\S*/)?(?:bash|sh|zsh|dash|ksh|fish|source)(?![\w.-])|\.[ \t]+\S|\.{0,2}/[\w.-]"
                         r"|chmod\b[^\n;&|]*\+?[0-7]*x|(?:\S*/)?(?:python[\d.]*|perl|ruby|node|php)[ \t]+(?!-[ \t]*(?:<<|$|\n))"
                         r"(?:-\S+[ \t]+)*[^-\s])")
#: A PROGRAM OF THE RELEASE THE SWAP INSTALLED, FROM A COMMIT OF MAIN: read here at the same path, as the clone's
RELEASE = re.compile(r"^/srv/openinterests-mainnet/(current|releases/[0-9a-f]{40})/(?!\.venv/)([\w./-]+)$")
#: THE ONLY PROGRAMS OF THE RELEASE READ AS THE CLONE'S: its diagnostics (the release has the venv and the data wiring;
#: any other of its programs asks — adversarial review, first pass)
RELEASE_READS = {"scripts/machine/incidents.py"}
#: MAINNET'S DATA, RELEASES, SETTINGS AND THE CLONE THAT HOLDS THE SWAP: a program the guard does not know that names a
#: path under them asks
MAINNET_DIRS = ("/var/lib/openinterests-mainnet", "/srv", CAPITAL, CLONE)
NAMES_MAINNET_DIR = re.compile(r"(?<![\w.-])(/var/lib/openinterests-mainnet|/srv|/etc/openinterests-mainnet|"
                               r"/root/openinterests)(?![\w.-])")
#: THE ONLY `git -c` KEYS THAT PASS ON THE MACHINE: any other may name a program (core.pager, core.fsmonitor, alias.…)
GIT_SAFE_CONFIG = re.compile(r"^(color\.[\w.]+|core\.quotepath|core\.abbrev|safe\.directory|log\.\w+|advice\.\w+|"
                             r"i18n\.\w+)=")
SYSTEM_BIN = ("/usr/", "/bin/", "/sbin/")

DELETERS = {"rm", "rmdir", "unlink", "shred", "truncate", "wipefs", "dd", "userdel", "groupdel", "deluser",
            "delgroup"}
STOPPERS = {"kill", "pkill", "killall", "reboot", "shutdown", "poweroff", "halt", "telinit", "init"}
SYSTEMCTL_ASK = {"stop", "disable", "mask", "kill", "reset-failed", "isolate", "restart", "start", "reload",
                 "try-restart", "reload-or-restart", "try-reload-or-restart", "condrestart", "force-reload",
                 "poweroff", "reboot", "halt", "kexec", "emergency", "rescue", "default", "suspend", "hibernate",
                 "clean", "revert", "edit", "set-property", "freeze", "soft-reboot", "exit"}
SYSTEMCTL_TAKES = {"-p", "--property", "-n", "--lines", "-o", "--output", "-t", "--type", "--state", "-s", "--signal",
                   "-H", "--host", "-M", "--machine", "--kill-whom", "--what", "--job-mode", "--root"}
GIT_READS = {"rev-parse", "log", "status", "show", "diff", "describe", "rev-list", "ls-files", "cat-file", "ls-tree",
             "show-ref", "for-each-ref", "merge-base", "blame", "grep", "shortlog", "name-rev", "count-objects",
             "verify-commit", "verify-tag", "whatchanged"}
#: VERBS THAT PRINT NO FILE'S CONTENT: a secret's name in their words reads nothing of it
NAME_ONLY = {"ls", "stat", "test", "[", "readlink", "realpath", "basename", "dirname", "sha256sum", "sha1sum", "md5sum",
             "b2sum", "cksum", "wc", "file", "du", "df", "echo", "printf", "date", "sleep", "true", "false", "hostname",
             "whoami", "id", "uptime", "free", "nproc", "pgrep", "cd", "pushd", "popd", "pwd", "mkdir", "column",
             "seq", "tr", "which", "type", "env", "printenv", "systemctl", "journalctl", "find", "lsof", "ss", "ip",
             "netstat", "who", "w", "last", "lsblk", "mount", "findmnt", "dpkg", "uname", "export", "set", "unset",
             "local", "read", "wait", "trap", "exit", "return", "shift", "break", "continue", ":", "history"}
#: VERBS WHOSE FIRST OPERAND IS A PATTERN OR A PROGRAM, NOT A FILE (unless -e or -f gives it)
PATTERN_FIRST = {"grep", "egrep", "fgrep", "zgrep", "rg", "ag", "ack", "sed", "awk", "gawk", "mawk", "nawk", "jq"}
RECURSIVE_READERS = {"rg", "ag", "ack", "rgrep"}
XARGS_INPUT = "\0xargs"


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


# --------------------------------------------------------------------------- parsing as a shell does

def _tokens(text: str) -> list:
    lex = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>\n")
    lex.whitespace = " \t\r"                            # a newline separates commands, but not inside quotes
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def segments(text: str) -> list:
    """The simple commands of a command line, each a list of words, with its redirections as ('>', target) pairs."""
    if "<<" in text or "`" in text or "$(" in text:
        raise ValueError("a here-document, a here-string or a substitution is read as text")
    text = text.replace("\\\n", "")                     # a line continuation joins the lines, as the shell does
    out, words, redirs, toks = [], [], [], _tokens(text)
    i = 0
    while i < len(toks):
        t = toks[i]
        if t and ("<" in t or ">" in t) and ("(" in t or ")" in t):
            raise ValueError("a process substitution is read as text")
        if t and set(t) <= set("<>&|") and ("<" in t or ">" in t):
            if words and re.fullmatch(r"\d", words[-1]):
                words.pop()                                 # the « 2 » of « 2>&1 »
            target = toks[i + 1] if i + 1 < len(toks) else ""
            redirs.append((t, target))
            i += 1
        elif t and set(t) <= set(";&|()\n"):
            if words or redirs:
                out.append((words, redirs))
            words, redirs = [], []
        else:
            words.append(t)
        i += 1
    if words or redirs:
        out.append((words, redirs))
    return out


def _unwrap(words: list, strict: bool = False) -> list:
    """The command under `sudo`, `nice -n 5`, `timeout 30`, `env X=1`, `systemd-run --unit=x …`, `runuser -u u --`.
    Strict (the swap): every option it peels off is one of WRAPPER_OPTS, every assignment ASSIGNABLE — the check and the
    peeling are one path (security review of 877b48d9: a leading assignment skipped a separate check). Loose (any other
    command): an assignment that runs a program the guard cannot read raises."""
    while words:
        while words and ASSIGNMENT.match(words[0]):
            if strict and not ASSIGNABLE.match(words[0]):
                raise ValueError(f"the assignment {words[0].split('=')[0]}")
            if CODE_ENV.match(words[0]):
                raise ValueError(f"the assignment {words[0].split('=')[0]} runs a program the guard cannot read")
            words = words[1:]
        name = os.path.basename(words[0]) if words else ""
        if name in ("pipx", "uvx") or (name == "uv" and words[1:3] == ["tool", "run"]):
            raise ValueError(f"{name} runs a package the guard cannot read")
        if name in ("uv", "poetry") and words[1:2] == ["run"]:
            rest, k = words[2:], 0                      # the command uv run or poetry run launches is judged
            while k < len(rest) and rest[k].startswith("-"):
                if rest[k] not in RUN_TAKES | RUN_FLAGS:
                    raise ValueError(f"{name} run {rest[k]}, an option the guard does not read")
                k += 2 if rest[k] in RUN_TAKES else 1
            words = rest[k:]
            if not words or not INTERPRETERS.match(os.path.basename(words[0])):
                raise ValueError(f"{name} run of {words[0] if words else 'nothing'}, not an interpreter it judges")
            continue
        if name not in WRAPPERS:
            return words
        if strict and name not in STRICT_WRAPPERS:
            raise ValueError(f"the launcher {name}")
        rest = words[1:]
        if name == "command" and any(w in ("-v", "-V") for w in rest[:2]):
            return []                                   # `command -v x` names x, runs nothing
        if name in ("flock", "script"):
            code, k = None, 0
            while k < len(rest) and rest[k].startswith("-"):
                if rest[k] in ("-c", "--command"):
                    code = rest[k + 1] if k + 1 < len(rest) else ""
                    k += 2
                    continue
                if rest[k].startswith("--command="):
                    code = rest[k].split("=", 1)[1]
                k += 2 if rest[k] in ("-w", "--timeout", "-E", "--conflict-exit-code", "-T", "--timing", "-I",
                                      "-O", "-B", "--log-in", "--log-out", "--log-io") else 1
            if code is None and name == "flock":        # flock FILE cmd… or flock FILE -c 'cmd'
                rest = rest[k + 1:]
                if rest[:1] in (["-c"], ["--command"]):
                    code = rest[1] if len(rest) > 1 else ""
                else:
                    words = rest
                    continue
            return ["sh", "-c", code] if code is not None else ["sh"]   # script without -c: an interactive shell
        if name == "chroot":
            k = 0
            while k < len(rest) and rest[k].startswith("-"):
                k += 1
            words = rest[k + 1:] or ["sh"]
            continue
        if name == "busybox":
            words = rest
            continue
        if not strict and "--" in rest and name == "runuser":
            rest = rest[rest.index("--") + 1:]
        while rest and (rest[0].startswith("-") or re.fullmatch(r"\d+(\.\d+)?[smhd]?|0x[0-9a-fA-F]+|[\d,-]+", rest[0])
                        or ASSIGNMENT.match(rest[0])):
            if strict and rest[0].startswith("-") and not WRAPPER_OPTS.match(rest[0]):
                raise ValueError(f"the wrapper option {rest[0]}")
            if ASSIGNMENT.match(rest[0]):
                if strict and not ASSIGNABLE.match(rest[0]):
                    raise ValueError(f"the assignment {rest[0].split('=')[0]}")
                if CODE_ENV.match(rest[0]):
                    raise ValueError(f"the assignment {rest[0].split('=')[0]} runs a program the guard cannot read")
            takes = rest[0] in ("-n", "-u", "-c", "-p", "-k", "-s", "--unit", "--property", "-g")
            rest = rest[2:] if takes else rest[1:]
        words = rest
    return words


# --------------------------------------------------------------------------- paths

def _path(word: str, cwd, home: str = HOME):
    """The absolute path a word names, or None when a glob, a variable or an unknown folder hides it."""
    if not word or OPAQUE.search(word):
        return None
    if word == "~" or word.startswith("~/"):
        word = home + word[1:]
    elif word.startswith("~"):
        return None
    if not word.startswith("/"):
        if cwd is None:
            return None
        word = cwd.rstrip("/") + "/" + word
    p = posixpath.normpath(word)
    return "/" + p.lstrip("/")


def _under(p: str, folder: str) -> bool:
    return p == folder or p.startswith(folder.rstrip("/") + "/")


def _scratch(p: str) -> bool:
    return p in STREAMS or any(_under(p, s) for s in SCRATCH)


def _strict(p: str) -> bool:
    return any(_under(p, d) for d in STRICT)


def _holds_secrets(p: str) -> bool:
    """A folder whose recursive read reaches a secret: above or inside a folder of secrets, or above a secret file."""
    return any(_under(d, p) or _under(p, d) for d in STRICT) or any(_under(f, p) for f in SECRET_FILES)


def _write(word: str, cwd, append: bool = False):
    """Why writing to this word destroys something, or None."""
    if word in STREAMS:
        return None
    p = _path(word, cwd)
    if p is None:
        return f"a write to {word}, a path the guard cannot read"
    if _scratch(p):
        return None
    if _under(p, CAPITAL):
        m = PROOF.match(p)
        if m and on_main(m.group(1)):
            return None
        return f"{p}: the GO, the trading switch, the bot's settings and the pinned keys are Vincent's"
    if _strict(p):
        return f"{p}: the machine's keys are Vincent's"
    if append and SWAP_LOG.match(p):
        return None
    return f"appends to {p}, which changes what runs or what is recorded" if append else f"overwrites or deletes {p}"


def _glob_hits(pattern: str, name: str) -> bool:
    if name.startswith(".") and not pattern.startswith("."):
        return False
    return fnmatch.fnmatchcase(name, pattern)


def _read(word: str, cwd, recursive: bool = False, sensitive: bool = True):
    """Why reading this word's content reads a secret, or None."""
    if word == XARGS_INPUT:
        return "files listed at run time near the secrets" if sensitive else None
    if SECRET.search(word):
        return f"{word} is a secret"
    if OPAQUE.search(word):
        head, slash, last = word.rpartition("/")
        if OPAQUE.search(head) or re.search(r"[$`{}]", last):
            return f"{word}: a variable or a glob names a file the guard cannot read"
        d = _path(head if slash and head else ("/" if slash else "."), cwd)
        if d is None:
            return f"{word}: a folder the guard cannot read"
        if _strict(d) or (recursive and _holds_secrets(d)):
            return f"{word}: a glob in a folder of secrets"
        hits = {n for n in (".env", "shadow", "gshadow", "environ") if _glob_hits(last, n)}
        if ".env" in hits or (hits & {"shadow", "gshadow"} and d == "/etc") or ("environ" in hits and
                                                                              d.startswith("/proc")):
            return f"{word}: a glob that matches a secret"
        return None
    if recursive:
        p = _path(word, cwd)
        if p is None or _holds_secrets(p):
            return f"a recursive read of {word}, which holds secrets"
    return None


# --------------------------------------------------------------------------- text the guard cannot parse

_PATHISH = r"""['"]?([/~$]|\.{0,2}/|[\w-]+\.\w)"""
_NOT_SCRATCH = r"(?!/dev/|/tmp/|/var/tmp/|/private/tmp/|/private/var/|/var/folders/)"
SCAN = [
    (re.compile(r"(?<![\w./-])(rm|rmdir|unlink|shred|truncate|wipefs|mkfs(\.\w+)?|dd|userdel|groupdel|deluser|delgroup)"
                r"(?![\w-])"), "deletes data"),
    (re.compile(r"(?<![\w./-])(kill|pkill|killall|reboot|shutdown|poweroff|halt|telinit)(?![\w-])"),
     "stops a process or the machine"),
    (re.compile(r"\bcrontab\s+(-\w+\s+)*-\w*r"), "removes a crontab"),
    (re.compile(r"\bsystemctl\b[^;&|\n]*?\s(" + "|".join(sorted(SYSTEMCTL_ASK, key=len, reverse=True)) +
                r")(?![\w-])"), "stops, starts or changes a service"),
    (re.compile(r"\bservice\s+\S+\s+(stop|restart|start|reload|force-reload|try-restart)\b"), "stops a service"),
    (re.compile(r"\bcaddy\s+(stop|reload)\b"), "stops or reloads the site"),
    (re.compile(r"\bjournalctl\b[^;&|\n]*--vacuum"), "deletes the journal"),
    (re.compile(r"\bgit\b[^;&|\n]*\s(push\b[^;&|\n]*\s(--force|--mirror|--delete|-\w*[fd]\b|\+\S|:\S)|"
                r"reset\b[^;&|\n]*--hard|clean\b|branch\b[^;&|\n]*\s(-\w*[dDM]\b|--delete)|checkout\b|switch\b|"
                r"restore\b|stash\b|update-ref\b|reflog\s+(expire|delete)|merge\b|pull\b|rebase\b|fetch\b|am\b|"
                r"apply\b|gc\b|filter-)"), "git that moves or deletes"),
    (re.compile(r"\b(DELETE|DROP|UPDATE|TRUNCATE|ALTER)\b"), "SQL that deletes or changes rows"),
    (re.compile(r"\b(sqlite3?|psql|mysql|mariadb)\b[\s\S]*?(\b(delete|drop|update|truncate|alter|replace)\b|"
                r"(^|[\s;'\"])\.(restore|read|shell|system|import)\b)", re.I), "SQL that deletes or changes rows"),
    (re.compile(r"mainnet-swap\.sh|mainnet-env\.sh|public-gate\.sh"),
     "the swap, the installer or the gate, whose commit and verb are read only in a plain command"),
    (re.compile(r"/etc/openinterests-mainnet|/etc/ssh\b|/root/\.ssh"),
     "the GO, the trading switch, keys and secrets, which a write or a read here could reach"),
    (SECRET, "a secret"),
    (re.compile(r"(?:^|[^<>&\d=-])\d?>{1,2}\|?\s*" + _NOT_SCRATCH + r"(?!&)" + _PATHISH), "a write outside /tmp"),
    (re.compile(r"(?<![\w./-])(mv|cp|ln|install|touch|chmod|chown|chattr)\s+(-\S+\s+)*" + _PATHISH),
     "a copy, a move or a change of a file"),
    (re.compile(r"(?<![\w./-])(scp|rsync|sftp)\s+(-\S+\s+)*\S*[:/]"), "a copy onto the machine or off it"),
    (re.compile(r"\btee\s+(-\w+\s+)*" + _NOT_SCRATCH + _PATHISH), "a write outside /tmp"),
    (re.compile(r"\bsed\s+(-\w+\s+)*-[nrEsuz]*i|\bsed\b[^\n|;&]*--in-place|\bperl\s+-\w*i"), "an edit in place"),
    (re.compile(r"\bcurl\b[^\n;&|]*\s(-X\s*['\"]?(?!GET\b|HEAD\b)\w|--request|-\w*[dFTKO]\b|"
                r"-\w*o\b(?!\s*['\"]?/dev/null\b)|--data|--form|--upload|--json|--output(?!\s*=?\s*['\"]?/dev/null\b)|"
                r"--remote-name|--config)"), "a request that sends or writes"),
    (re.compile(r"\bwget\b"), "a download that writes"),
    (re.compile(r"\bfind\b[^\n;&|]*\s-(delete|exec|execdir|ok|okdir|fprint\w*|fls)\b"), "find that acts"),
    (re.compile(r"\bps\s+(-\w+\s+)*[a-zA-Z]*e[a-zA-Z]*\b"), "a process's environment"),
    (re.compile(r"\b(strace|ltrace|gdb|gcore)\b|/proc/\S*/(mem|environ)"), "a process's memory or environment"),
    (re.compile(r"\bss\s+(-\w+\s+)*-\w*K|\bss\b[^\n;&|]*--kill"), "connections cut"),
    (re.compile(r"os\.(remove|unlink|rmdir|removedirs|system|kill|truncate|popen|exec\w*|spawn\w*)|shutil\.(rmtree|move)"
                r"|subprocess|rmtree|\.unlink\(|\.write_(text|bytes)\(|open\([^)]*,\s*(mode\s*=\s*)?['\"][wax+]|"
                r"\.open\(\s*(mode\s*=\s*)?['\"][wax+]|\bunlink\s*\(|"
                r"child_process|\bsystem\s*\(|\bexec\s*\("), "code that deletes, writes or runs a command"),
    (re.compile(r"\b(apt|apt-get|dpkg|pip3?|snap)\b[^\n;&|]*\s(remove|purge|autoremove|uninstall|-r\b|-P\b)"),
     "a package removed"),
]


def scan(text: str):
    """Why a text the guard cannot parse asks: the first destructive word in it, heredocs' bodies included."""
    for pattern, why in SCAN:
        for m in pattern.finditer(text):
            if why == "deletes data" and m.group(1) in ("rm", "rmdir", "unlink"):
                rest = re.split(r"[;&|\n)]", text[m.end():], 1)[0]
                rest = re.sub(r"(?<=[\w.-])[\"']\s*$", "", rest)   # the quote that closes the text sent to ssh
                ops = [w for w in rest.split() if not w.startswith("-")]
                if ops and not re.search(r"[\"'`$*?\[\]{}~\\]", rest) and all(
                        re.fullmatch(r"/(?:var/)?tmp/[\w.-]+(?:/[\w.-]+)*", w) and ".." not in w for w in ops):
                    continue                            # scratch under /tmp only
            if why == "a write outside /tmp" and re.search(r"[^\s<>]<[\w-]{1,20}$",
                                                           text[:m.start() + m.group(0).index(">")]):
                continue                                # a placeholder `<ip>` in a sed script, not a redirection
            return f"Mainnet: {why} (« {m.group(0).strip()[:60]} », in a text the guard reads as words)"
    return None


def _interpreter_in(text: str, read=None):
    """The first interpreter at a command's place in a text, fed code the guard cannot read — an awk program that only
    reads and prints, inline python that only reads and prints, excepted — or None. The spans of the code it read are
    added to `read`: python, not shell, they are not read again as shell words."""
    for m in INTERPRETER_IN_TEXT.finditer(text):
        after = text[m.end():]
        if AWK.match(m.group(1)):
            prog = re.match(r"\s+(?:-[Fv]\s*\S+\s+)*(['\"])(.*?)(?<!\\)\1", after, re.S)
            if prog and not AWK_ACTS.search(prog.group(2)):
                continue
        if re.match(r"python[\d.]*$", m.group(1)):
            inline = re.match(r"[ \t]+(?:-[IuBsSE]+[ \t]+)*-c[ \t]*(['\"])((?:\\.|(?!\1).)*)\1", after, re.S)
            here = re.match(r"[ \t]+-(?:[ \t]+[\"']?\$?\w+[\"']?)*[ \t]*<<-?[ \t]*(['\"]?)(\w+)\1[^\n]*\n(.*?)\n\2"
                            r"(?:['\"](?=[\s;&|)]|$)|(?=\n|$))", after, re.S)
            code = (inline.group(2).replace('\\"', '"') if inline and inline.group(1) == '"' else
                    inline.group(2) if inline else here.group(3) if here and (here.group(1) or not re.search(
                        r"\$\(|`", here.group(3))) else None)
            if code is not None and _python_reads(code) is None:
                if read is not None:
                    hit = inline or here
                    span = hit.span(2) if inline else hit.span(3)
                    read.append((m.end() + span[0], m.end() + span[1]))
                continue
        return m
    return None


#: INLINE PYTHON THAT ONLY READS AND PRINTS: the (module, attribute) pairs it may use — any other module, attribute, or
#: a module used as a value is code the guard does not read
PY_READS = {
    "json": {"load", "loads", "dumps", "JSONDecodeError"}, "sys": {"stdin", "argv", "stdout", "stderr", "exit"},
    "re": {"compile", "search", "match", "fullmatch", "findall", "finditer", "sub", "subn", "split", "escape", "I",
           "IGNORECASE", "M", "MULTILINE", "S", "DOTALL", "X", "VERBOSE"},
    "math": {"floor", "ceil", "sqrt", "log", "log10", "exp", "fabs", "isnan", "isinf", "inf", "nan", "pi", "fsum", "prod"},
    "statistics": {"mean", "median", "stdev", "pstdev", "quantiles", "mode", "fmean"},
    "itertools": {"chain", "groupby", "islice", "count", "product", "combinations", "accumulate", "zip_longest"},
    "bisect": {"bisect", "bisect_left", "bisect_right"}, "string": {"ascii_letters", "digits", "punctuation"},
    "os.path": {"join", "basename", "dirname", "exists", "isfile", "isdir", "getmtime", "getsize", "splitext",
                "abspath", "realpath", "normpath", "expanduser", "relpath", "split"},
    "datetime": {"datetime", "date", "timedelta", "timezone", "time"},
    "time": {"time", "strftime", "gmtime", "localtime", "strptime", "monotonic"},
    "collections": {"Counter", "defaultdict", "OrderedDict", "namedtuple", "deque"},
    "functools": {"reduce", "partial", "cmp_to_key"}, "operator": {"itemgetter", "attrgetter"},
    "heapq": {"nlargest", "nsmallest"}, "glob": {"glob", "iglob"}, "os": {"path", "listdir", "stat", "getcwd", "sep"},
    "pathlib": {"Path"}, "csv": {"reader", "DictReader"}, "hashlib": {"sha256", "sha1", "md5"},
    "textwrap": {"shorten", "wrap", "dedent"}, "pprint": {"pprint", "pformat"}, "decimal": {"Decimal"},
    "calendar": {"timegm"}, "zoneinfo": {"ZoneInfo"}, "gzip": {"open"},
}
PY_MODULES = set(PY_READS)
PY_DENIED_CALLS = {"eval", "exec", "compile", "__import__", "getattr", "setattr", "delattr", "globals", "locals",
                   "vars", "breakpoint", "input", "memoryview", "help"}
PY_DENIED_ATTRS = {"write_text", "write_bytes", "unlink", "rmdir", "rename", "touch", "mkdir", "makedirs", "chmod",
                   "chown", "symlink_to", "hardlink_to", "link_to", "write", "writelines", "truncate", "remove",
                   "removedirs", "system", "popen", "kill", "killpg", "fork", "spawnl", "putenv", "unsetenv",
                   "environ", "getenv", "modules", "settrace", "setprofile", "chdir", "utime", "link", "symlink",
                   "mkfifo", "mknod", "setxattr", "removexattr"}
#: PATH METHODS WHOSE NAME A READ ALSO USES (str.replace, dict.copy): denied only where pathlib is imported
PY_PATH_ATTRS = {"replace", "copy", "move", "copy_into", "move_into"}


def _python_reads(code: str):
    """None when inline python only reads and prints: it parses, imports only PY_MODULES, calls nothing of
    PY_DENIED_CALLS, touches no attribute of PY_DENIED_ATTRS nor a dunder, uses of os only its reads, opens files only
    to read (no mode, or a literal one without w, a, x, +). Otherwise why it is code the guard does not read."""
    import ast
    if SECRET.search(code):
        return "it names a secret"
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return "it does not parse"
    nodes = list(ast.walk(tree))
    parents = {child: node for node in nodes for child in ast.iter_child_nodes(node)}
    pathlib = any(isinstance(n, (ast.Import, ast.ImportFrom)) and "pathlib" in ([a.name for a in n.names] if isinstance(
        n, ast.Import) else [n.module]) for n in nodes)
    modules, opens = {}, {"open"}                       # names bound to a module; names bound to an open
    for n in nodes:
        if isinstance(n, ast.Import):
            for a in n.names:
                modules[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
        if isinstance(n, ast.ImportFrom):
            for a in n.names:
                if f"{n.module}.{a.name}" in PY_READS:
                    modules[a.asname or a.name] = f"{n.module}.{a.name}"     # `from os import path`
                elif a.name == "open":
                    opens.add(a.asname or a.name)                          # `from gzip import open as o`
    for node in nodes:
        if isinstance(node, ast.Import) and any(a.name not in PY_MODULES for a in node.names):
            return "it imports beyond json, re, datetime…"
        if isinstance(node, ast.ImportFrom) and (node.module not in PY_READS or node.level or any(
                a.name == "*" or a.name not in PY_READS[node.module] for a in node.names)):
            return f"it imports from {node.module} beyond what reads"
        if isinstance(node, (ast.Import, ast.ImportFrom)) and any(
                a.asname and a.name in ("os", "sys") for a in node.names):
            return "it renames os or sys"
        if isinstance(node, ast.Name) and node.id in modules:
            parent = parents.get(node)
            if not (isinstance(parent, ast.Attribute) and parent.value is node):
                return f"it uses the module {node.id} as a value"
            module, attr = modules[node.id], parent.attr
            if module == "os" and attr == "path":
                module, attr = "os.path", (parents.get(parent).attr if isinstance(parents.get(parent), ast.Attribute)
                                           else "")
            if attr not in PY_READS.get(module, set()):
                return f"it uses {module}.{attr}"
            if attr == "open" and not (isinstance(parents.get(parent), ast.Call) and parents[parent].func is parent):
                return f"it uses {module}.open as a value"
        if isinstance(node, ast.Name) and (node.id in opens or node.id == "print") and not (
                isinstance(parents.get(node), ast.Call) and parents[node].func is node):
            return f"it uses {node.id} as a value"
        if isinstance(node, ast.Attribute) and pathlib and node.attr in PY_PATH_ATTRS:
            return f"it uses .{node.attr} with pathlib"
        if isinstance(node, ast.Attribute) and node.attr == "write":
            if not (isinstance(node.value, ast.Attribute) and isinstance(node.value.value, ast.Name)
                    and node.value.value.id == "sys" and node.value.attr in ("stdout", "stderr")):
                return "it writes beyond sys.stdout"
            continue
        if isinstance(node, ast.Name) and (node.id in PY_DENIED_CALLS or node.id.startswith("__")):
            return f"it uses {node.id}"
        if isinstance(node, ast.Attribute) and (node.attr in PY_DENIED_ATTRS or node.attr.startswith("_")):
            return f"it uses .{node.attr}"
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)) and (
                getattr(node.func, "id", None) in opens or getattr(node.func, "attr", None) == "open"):
            module_open = getattr(node.func, "id", None) in opens or (
                isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "gzip")
            modes = (node.args[1:2] if module_open else node.args[0:1]) + [k.value for k in node.keywords
                                                                             if k.arg == "mode"]
            for mode in modes:
                if not (isinstance(mode, ast.Constant) and isinstance(mode.value, str)) or re.search(
                        r"[wax+]", mode.value):
                    return "it opens a file to write, or in a mode it cannot read"
            if any(k.arg not in ("mode", "encoding", "errors", "newline") for k in node.keywords):
                return "it opens a file with an option it does not read"
    return None


#: A HEREDOC WHOSE BODY IS NOT SHELL: a quoted delimiter (nothing expanded in the body), the only heredoc of its line,
#: nothing after it (no pipe, chain or process substitution), fed to a data sink (cat, tee, git commit, gh … --body-file)
#: or to an interpreter reading its program from it (`python3 - <<'EOF'`)
SINKS = r"cat|tee|git\s+commit|gh\s+(?:pr|issue)\s+(?:create|edit|comment)"
CODE_READERS = r"(?:\S*/)?(?:python[\d.]*|perl|ruby|node|php)(?:\s+-[A-Za-z]+)*(?:\s+-)?"
NOT_SHELL_HEREDOC = re.compile(r"^(?:[^\n<`]*(?:[;&|]|\$\()[ \t]*)?[ \t]*(?:(" + SINKS + r")\b|(" + CODE_READERS +
                               r")[ \t]+)"
                               r"[^\n|;&`()<]*?<<(-?)[ \t]*(['\"])(\w+)\4[^\n|;&`()<]*$")


def _split_heredocs(text: str):
    """(the text's shell, the bodies fed to an interpreter): the bodies of heredocs that are not shell (above) leave the
    shell; an interpreter's body is code, read for what runs a command. Only to decide whether the text runs something
    towards the machine — every other reading keeps the bodies."""
    lines, shell, code, i = text.split("\n"), [], [], 0
    while i < len(lines):
        shell.append(lines[i])
        m = NOT_SHELL_HEREDOC.match(lines[i])
        i += 1
        if m:
            end, start = m.group(5), i
            while i < len(lines) and (lines[i].lstrip("\t") if m.group(3) else lines[i]) != end:
                i += 1
            if m.group(2):
                body = "\n".join(lines[start:i])
                if re.search(r"perl|ruby|php", m.group(2)) and re.search(r"`[^`]*\b(ssh|scp|rsync|sftp)\b", body):
                    body += "\nsystem("                 # their backticks run a command
                code.append(body)
            i += 1                                      # the delimiter line, or past the end: bash reads to the end
    return "\n".join(shell), "\n".join(code)


def _unparsed(text: str, remote: bool):
    """A text the guard cannot parse (a heredoc, a here-string, a substitution). On the machine, an interpreter at a
    command's place in it asks, whatever its code says; typed here, only where it follows an ssh to the machine on its
    line, or in a heredoc fed to that ssh. Otherwise, its destructive words. Typed here, a text that runs nothing towards
    the machine — no ssh, scp, rsync or sftp at a command's place, no subprocess, os.system, exec, eval… — is text: a
    file written with words that name the machine passes (Vincent, 2026-12-01: « je ne veux pas gérer ces commandes »)."""
    if not remote:
        shell, code = _split_heredocs(text)
        if RUNS_A_FILE.search(shell):                   # a file written by a heredoc may be what runs: bodies count
            shell, code = text, text
        if not (LOCAL_REACH.search(shell) or LOCAL_ANY.search(shell) or LOCAL_RUNS.search(shell)
                or CODE_RUNS.search(code) or "mainnet-gestes" in shell):
            return None                                 # the access kit named in the shell is read (second pass)
        runs = CODE_RUNS.search(code)
        if runs:
            return (f"Mainnet: code that runs a command or builds its calls from strings (« {runs.group(0)[:40]} »), "
                    f"in a text that names the machine")
    parts = [(0, text)] if remote else []
    for line in re.finditer(r"\bssh\b[^\n]*", text):
        hit = MAINNET.search(line.group(0))
        if not remote and hit:
            start = line.start() + hit.end()
            parts.append((start, text[start:]))         # a remote text may span lines: all that follows is read
    read = []
    for offset, part in parts:
        spans = []
        m = _interpreter_in(part, spans)
        if m:
            return (f"Mainnet: inline code given to {m.group(1)} (« {m.group(0).strip()[:60]} », in a text the guard "
                    f"reads as words)")
        read += [(offset + a, offset + b) for a, b in spans]
    for a, b in sorted(set(read), reverse=True):         # python it read and found reading: not shell words
        text = text[:a] + text[b:]
    return scan(text)


# --------------------------------------------------------------------------- what destroys, verb by verb

class _Ctx:
    def __init__(self, remote: bool, cwd, text: str):
        self.remote, self.cwd, self.loops, self.text, self.vars = remote, cwd, {}, text, {}
        self.assigned, self.opaque = set(), False

    @property
    def sensitive(self) -> bool:
        return bool(re.search(r"/etc\b|\.ssh\b|/proc\b|/root/openinterests/?(\s|$|['\"])", self.text)
                    or SECRET.search(self.text))


def _operands(args: list, takes=()) -> list:
    out, i = [], 0
    while i < len(args):
        w = args[i]
        if w == "--":
            return out + args[i + 1:]
        if w in takes:
            i += 2
            continue
        if not w.startswith("-") or w == "-":
            out.append(w)
        i += 1
    return out


def _flag(args: list, short: str, *long: str) -> bool:
    return any((w.startswith("-") and not w.startswith("--") and any(c in w[1:] for c in short)) or w in long
               or any(w.startswith(f"{x}=") for x in long) for w in args)


def _strip_keywords(words: list, ctx: _Ctx) -> list:
    while words and words[0] in KEYWORDS:
        words = words[1:]
    if words and words[0] in ("for", "select"):
        if len(words) >= 2:
            ctx.loops[words[1]] = words[3:] if len(words) > 2 and words[2] == "in" else []
        return []
    if words and words[0] == "case":
        return []
    return words


def _assigned(words: list, ctx: _Ctx) -> list:
    """`C=~/…/ssh_config` on its own sets a shell variable: recorded, then read back where a later word is exactly `$C`,
    `${C}` or starts with `$C/` (never inside a longer text, whose quoting the guard no longer sees). A variable set any
    other way — `+=`, for, read, export, declare, local, printf -v, mapfile, unset — becomes opaque: never read back."""
    plain = bool(words) and all(ASSIGNMENT.match(w) for w in words)
    for w in words:
        m = re.match(r"^(\w+)\+=", w) or (None if plain else ASSIGNMENT.match(w) and re.match(r"^(\w+)=", w))
        if m:                                           # `C+=x`, `then C=x`, `C=x cmd`: not a value it reads back
            ctx.vars[m.group(1)] = None
    head = list(words)
    while head and (head[0] in KEYWORDS or ASSIGNMENT.match(head[0])):
        head = head[1:]                                 # the command after keywords and leading assignments
    if head and os.path.basename(head[0]) in ("source", ".", "eval"):
        ctx.opaque = True                               # a sourced file or an eval may set any variable
    for k, w in enumerate(head):                        # a builtin that sets a variable, at any position
        if w in ("for", "select", "read", "export", "declare", "typeset", "local", "readonly", "unset", "printf",
                 "mapfile", "readarray", "getopts", "let", "eval"):
            for x in head[k + 1:]:
                name = re.match(r"^(\w+)", x)
                if name:
                    ctx.vars[name.group(1)] = None
    if words and words[0] in ("export", "declare", "typeset", "local", "readonly"):
        return words
    if words and all(ASSIGNMENT.match(w) for w in words):
        for w in words:
            name, value = w.split("=", 1)
            if name in ctx.assigned:
                ctx.vars[name] = None                   # set twice (one maybe under a condition): never read back
                continue
            ctx.assigned.add(name)
            if not ctx.remote and re.match(r"^\$(HOME\b|\{HOME\})", value):
                value = os.path.expanduser("~") + value[value.index("E") + (2 if value[1] == "{" else 1):]
            ctx.vars[name] = None if OPAQUE.search(value) else (HOME + value[1:] if ctx.remote and value[:2] == "~/"
                                                                 else value)
        return words

    def expand(w):
        m = re.match(r"^\$(?:\{(\w+)\}|(\w+))(/.*)?$", w)
        value = ctx.vars.get(m.group(1) or m.group(2)) if m and not ctx.opaque else None
        return value + (m.group(3) or "") if value is not None else w
    return [expand(w) for w in words]


def _variants(words: list, ctx: _Ctx) -> list:
    """The command once per value of the loop variables it names (`for f in a b; do cat $f; done`)."""
    out = [words]
    for v, values in ctx.loops.items():
        named = re.compile(r"\$\{" + re.escape(v) + r"\}|\$" + re.escape(v) + r"\b")
        if any(named.search(w) for w in words) and values:
            out = [[named.sub(lambda _m, val=val: val, w) for w in ws] for ws in out for val in values][:32]
    return out


def _installer(p: str, args: list):
    """The swap or the installer of the clone: None when its verb reads, or when its SHA is a literal commit of main."""
    if p.endswith("mainnet-env.sh"):
        verb = args[0] if args else ""
        if verb in ENV_READS:
            return None if len(args) == 1 else f"Mainnet: mainnet-env.sh {verb} takes no argument"
        if verb not in ENV_ON_MAIN:
            return (f"Mainnet: mainnet-env.sh {verb or '(no verb)'} stops, removes or re-pins — Vincent's "
                    f"(only check, inspect, replace, prepare, landing pass)")
        args = args[1:]
    if not args or not FULL_SHA.match(args[0]):
        return "Mainnet: the installer's commit is not a full literal SHA"
    return None if on_main(args[0]) else f"Mainnet: {args[0]} is not a commit of GitHub's main"


def _script(script: str, args: list, original: list, ctx: _Ctx):
    """A program run by its path, on the machine."""
    p = _path(script, ctx.cwd)
    if p in PINNED:
        try:
            _unwrap(original, strict=True)
        except ValueError as exc:
            return f"Mainnet: {exc}"
        if any(ASSIGNMENT.match(w) and not ASSIGNABLE.match(w) for w in original):
            return "Mainnet: an assignment beyond PYTHONPATH, OI_NETWORK, LC_ALL, TZ on the swap"
        return _installer(p, args)
    if p == GATE:
        verb = args[0] if args else ""
        return None if verb in GATE_READS else f"Mainnet: public-gate.sh {verb or '(no verb)'} changes the site"
    if p and _under(p, CLONE) and not _under(p, f"{CLONE}/deploy"):
        return _program_text(p, p[len(CLONE) + 1:])     # the clone's own programs, at a commit of main
    m = RELEASE.match(p or "")
    if m and m.group(2) in RELEASE_READS:
        return _program_text(p, m.group(2))             # the release's own diagnostics, from a commit of main
    return f"Mainnet: {script}, a program the guard cannot read (the clone's, the swap's and the installer's pass)"


def _program_text(p: str, rel: str):
    """A program of the clone, read here at the same path: it asks when its text deletes, overwrites or runs a command
    (a Python, JavaScript, Ruby or Perl file), or names a destructive word (any other: a shell script)."""
    local = ROOT / rel
    try:
        text = local.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return f"Mainnet: {p}, a program the guard cannot read here"
    if local.suffix in (".py", ".js", ".mjs", ".rb", ".pl") or re.match(r"#!.*\b(python|node|ruby|perl)", text):
        m = CODE_DESTROYS.search(text)
        return f"Mainnet: {p} deletes, overwrites or runs a command (« {m.group(0)} »)" if m else None
    return scan(text)


def _clone_moves(rest: list, where):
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


def _git_destroys(rest: list):
    sub, args = (rest[0] if rest else ""), rest[1:]
    if sub == "push" and (_flag(args, "fd", "--force", "--force-with-lease", "--mirror", "--delete", "--prune")
                          or any(w.startswith(("+", ":")) for w in args)):
        return "Mainnet: git push that overwrites or deletes"
    if sub == "reset" and "--hard" in args:
        return "Mainnet: git reset --hard"
    if sub == "clean" and not _flag(args, "n", "--dry-run"):
        return "Mainnet: git clean"
    if sub == "branch" and _flag(args, "dDM", "--delete"):
        return "Mainnet: git branch that deletes"
    if sub == "checkout" and (_flag(args, "f", "--force") or "--" in args or "." in args):
        return "Mainnet: git checkout that discards changes"
    if sub == "restore" or (sub == "stash" and args[:1] in (["drop"], ["clear"])) or (
            sub == "reflog" and args[:1] in (["expire"], ["delete"])) or (sub == "update-ref" and "-d" in args) or (
            sub == "gc" and any(w.startswith("--prune") for w in args)) or sub.startswith("filter-"):
        return f"Mainnet: git {sub} that deletes"
    return None


def _git_reads(rest: list) -> bool:
    if any(SECRET.search(w) for w in rest[1:]):
        return False                                    # git diff --no-index … trading.env reads a secret
    return bool(rest) and rest[0] in GIT_READS or (rest[:1] == ["branch"] and not _flag(
        rest[1:], "dDmMfc", "--delete", "--move", "--copy", "--force", "--set-upstream-to", "--unset-upstream",
        "--edit-description")) or (
        rest[:2] == ["remote", "-v"]) or (rest[:1] == ["config"] and "--get" in rest)


def _git_writes(rest: list, place):
    """On the machine, a file git writes through its own option (`diff --output`, `format-patch -o`) or a program it
    runs (`grep -O`): why it asks, or None."""
    sub, args = (rest[0] if rest else ""), rest[1:]
    targets = []
    for i, w in enumerate(args):
        nxt = args[i + 1] if i + 1 < len(args) else ""
        if w.startswith("--output="):
            targets.append(w.split("=", 1)[1])
        elif w == "--output":
            targets.append(nxt)
        elif sub == "format-patch" and w in ("-o", "--output-directory"):
            targets.append(nxt.rstrip("/") + "/0001.patch")
        elif sub == "format-patch" and w.startswith(("--output-directory=", "-o")) and w != "-o":
            targets.append((w.split("=", 1)[1] if "=" in w else w[2:]).rstrip("/") + "/0001.patch")
        elif sub == "grep" and (w.startswith("-O") or w.startswith("--open-files-in-pager")):
            return "Mainnet: git grep -O runs a program"
    if sub == "format-patch" and not targets and "--stdout" not in args:
        targets.append("0001.patch")                    # written in the folder git runs in
    for target in targets:
        said = _write(target, place)
        if said:
            return f"Mainnet: git {sub} {said}"
    return None


def _git_command(args: list, ctx: _Ctx):
    rest, where = args, None
    while rest and rest[0].startswith("-"):
        if rest[0] in ("-C", "-c"):
            if rest[0] == "-C":
                where = rest[1] if len(rest) > 1 else ""
            else:
                said = scan(rest[1] if len(rest) > 1 else "")
                if said:
                    return said
                setting = rest[1] if len(rest) > 1 else ""
                if ctx.remote and not GIT_SAFE_CONFIG.match(setting):
                    return f"Mainnet: git -c {setting.split('=')[0]}, a setting that may run a program"
            rest = rest[2:]
        elif rest[0].startswith(("--git-dir", "--work-tree")):
            where = "$unknown"
            rest = rest[1:] if "=" in rest[0] else rest[2:]
        elif ctx.remote and rest[0].startswith(("--config-env", "--exec-path=")):
            return f"Mainnet: git {rest[0].split('=')[0]}, which may run a program"
        else:
            rest = rest[1:]
    if not ctx.remote:
        return _git_destroys(rest)
    place = _path(where, ctx.cwd) if where is not None else ctx.cwd
    said = _git_writes(rest, place)
    if said:
        return said
    if place is None or _under(place, CLONE):
        said = _clone_moves(rest, place)
        if said is not None:
            return said or None
        if _git_reads(rest):
            return None
        return (f"Mainnet: git {rest[0] if rest else ''} in the clone that holds the swap — it moves only to a commit "
                f"of main")
    if _scratch(place):
        return _git_destroys(rest)
    if _git_reads(rest) or rest[:2] == ["bundle", "verify"] and _clone_moves(rest, place) == "":
        return None
    return f"Mainnet: git {rest[0] if rest else ''} in {place}, beyond a read (closed by default outside /tmp)"


def _sql(verb: str, args: list):
    text = " ".join(args)
    if re.search(r"\b(delete|drop|update|truncate|alter|replace)\b|(^|[\s;])\.(restore|read|shell|system|import|"
                 r"once|output|save|backup)\b", text, re.I):
        return f"Mainnet: {verb} that deletes or changes data"
    if verb.startswith("sqlite"):
        if len(_operands(args, ("-cmd", "-separator", "-newline", "-nullvalue"))) < 2:
            return f"Mainnet: {verb} reading its SQL from an input the guard cannot see"
    elif not any(w in ("-c", "--command", "-e", "--execute") or w.startswith(("--command=", "--execute="))
                 for w in args) or _flag(args, "f", "--file"):
        return f"Mainnet: {verb} reading its SQL from an input the guard cannot see"
    return None


def _copy_like(verb: str, args: list, ctx: _Ctx):
    """cp, install, ln: their destination (and, for cp, what they read)."""
    takes = ("-t", "--target-directory", "-S", "--suffix") + (("-m", "--mode", "-o", "--owner", "-g", "--group")
                                                              if verb == "install" else ())
    target = None
    for i, w in enumerate(args):
        if w in ("-t", "--target-directory"):
            target = args[i + 1] if i + 1 < len(args) else ""
        elif w.startswith("--target-directory="):
            target = w.split("=", 1)[1]
    ops = _operands(args, takes)
    if verb == "install" and _flag(args, "d", "--directory"):
        for w in ops:
            p = _path(w, ctx.cwd)
            if p is None or (_strict(p) and not _under(p, f"{CAPITAL}/proofs")):
                return f"Mainnet: install -d {w} — the GO, the trading switch, keys and settings are Vincent's"
        return None
    if target is None and len(ops) < 2:
        return None
    dest = target if target is not None else ops[-1]
    sources = ops if target is not None else ops[:-1]
    if verb != "ln":
        recursive = _flag(args, "rRa", "--recursive", "--archive")
        for s in sources:
            said = _read(s, ctx.cwd, recursive=recursive)
            if said:
                return f"Mainnet: {said}"
    into = target is not None or dest.endswith("/") or len(sources) > 1
    for s in sources:
        said = _write(dest.rstrip("/") + "/" + posixpath.basename(s.rstrip("/")) if into else dest, ctx.cwd)
        if said:
            return f"Mainnet: {verb} {said}"
    return None


def _transfer(verb: str, words: list, ctx: _Ctx):
    """scp, rsync, sftp: what they write on the machine, and what they bring off it."""
    joined = " ".join(words)
    if verb == "sftp":
        return "Mainnet: sftp, whose commands the guard cannot read" if MAINNET.search(joined) else None
    files, k, recursive = [], 1, verb == "rsync"
    while k < len(words):
        w = words[k]
        if verb == "scp" and w == "-F" and k + 1 < len(words):
            if MAINNET.search(joined) and not _the_kit(words[k + 1]):
                return "Mainnet: an ssh configuration other than the access kit's can run a program"
            k += 2
            continue
        if verb == "scp" and (w in ("-S", "-o", "-J") or (w.startswith(("-S", "-o")) and len(w) > 2)):
            if MAINNET.search(joined):
                return f"Mainnet: scp {w} runs a program the guard cannot read"
            k += 2 if len(w) == 2 else 1
            continue
        if verb == "scp" and w in ("-P", "-i", "-l", "-c", "-D", "-X"):
            k += 2
            continue
        if verb == "rsync" and (w.startswith(("--delete", "--remove-source")) or w in ("-e", "--rsh")
                                or w.startswith("--rsh=")):
            if w.startswith(("--delete", "--remove-source")):
                return f"Mainnet: rsync {w} deletes"
            rsh = words[k + 1] if w in ("-e", "--rsh") and k + 1 < len(words) else w.split("=", 1)[-1]
            if not re.fullmatch(r"ssh(\s+-F\s+\S+)?", rsh) or ("-F" in rsh and not _the_kit(rsh.split()[-1])):
                return "Mainnet: rsync -e runs a program the guard cannot read"
            k += 2 if w in ("-e", "--rsh") else 1
            continue
        if verb == "scp" and re.fullmatch(r"-\w*r\w*", w):
            recursive = True
        if not w.startswith("-"):
            files.append(w)
        k += 1
    if len(files) < 2:
        return None

    def side(f):
        """(on the Mainnet machine, path) of an operand."""
        m = re.match(r"^([^/:]*[^/:\\]):(.*)$", f)
        if m:
            return bool(MAINNET.search(m.group(1))), (m.group(2) or "."), True
        return ctx.remote, f, False

    dest_mainnet, dest_path, dest_remote = side(files[-1])
    for f in files[:-1]:
        on, path, remote = side(f)
        if on:                                          # what it brings off the machine: never a secret
            said = _read(path, HOME if remote else ctx.cwd, recursive=recursive)
            if said:
                return f"Mainnet: {said}"
    if dest_mainnet:
        cwd = HOME if dest_remote else ctx.cwd
        for f in files[:-1]:
            base = posixpath.basename(side(f)[1].rstrip("/"))
            target = dest_path.rstrip("/") + "/" + base if dest_path.endswith("/") or dest_path in (".", "~") or (
                len(files) > 2) else dest_path
            p = _path(target, cwd)
            if p and BUNDLE.match(p) and base.endswith(".bundle"):
                continue                                # inert until the clone fast-forwards to a commit of main
            said = _write(target, cwd)
            if said:
                return f"Mainnet: {verb} {said}"
    return None


KIT_CONFIG = CACHE / "mainnet-gestes" / "acces" / "ssh_config"
KIT_KEYS = CACHE / "mainnet-gestes" / "acces"


def _the_kit(path: str) -> bool:
    """The access kit's own ssh_config — never a file of the same name elsewhere (security review of aaa52a7b)."""
    if path == "mainnet-gestes/acces/ssh_config":            # from ~/.cache/openinterests, as the skill writes it
        return True
    full = os.path.expandvars(os.path.expanduser(path))
    return ".." not in path and os.path.realpath(full) == os.path.realpath(KIT_CONFIG)


def _ssh(words: list, ctx: _Ctx, depth: int):
    i, opts = 1, []
    while i < len(words) and words[i].startswith("-"):
        opt = words[i]
        if len(opt) == 2 and opt[1] in "bcDEeFIiJLlmOoPpQRSWw":
            opts.append((opt, words[i + 1] if i + 1 < len(words) else ""))
            i += 2
        else:
            opts.append((opt, opt[2:]))
            i += 1
    host, rest = (words[i] if i < len(words) else ""), words[i + 1:]
    if not MAINNET.search(host) and not MAINNET.search(" ".join(rest)):
        return None
    for opt, value in opts:
        if opt.startswith("-o") and re.match(r"(?i)\s*(proxycommand|localcommand|permitlocalcommand|"
                                             r"knownhostscommand|remotecommand)", value):
            return f"Mainnet: ssh -o {value.split('=')[0]} runs a program the guard cannot read"
        if opt == "-F" and MAINNET.search(host) and not _the_kit(value):
            return "Mainnet: an ssh configuration other than the access kit's can run a program"
    if not rest:
        return "Mainnet: an interactive shell, whose commands the guard cannot read"
    return _remote(" ".join(rest), HOME, depth + 1)       # ssh joins its remote words with spaces


#: THE SHORT OPTION THAT GIVES CODE, PER INTERPRETER, AND THE FLAGS THAT GIVE NOTHING (any other option: uncertain)
CODE_LETTERS = {"python": ("c", "uBIOsSEqbdvR"), "pypy": ("c", "uBIOsSEqbdvR"), "perl": ("eE", "nlapsw"),
                "ruby": ("e", "nlapw"), "node": ("ep", ""), "nodejs": ("ep", ""), "bun": ("ep", ""), "php": ("r", ""),
                "lua": ("e", ""), "Rscript": ("e", ""), "julia": ("eE", ""), "expect": ("c", "")}


def _inline(verb: str, args: list):
    """(the inline code given to an interpreter — awk's program, python -c, perl -e/-E, ruby -e, node -e/-p/--eval/
    --print, php -r —, whether an option was read uncertainly). A short option gives code when one of its letters is
    the interpreter's code letter: the code is what follows that letter in the word, else the next word."""
    if AWK.match(verb):
        if any(w == "-f" or w.startswith("--file") for w in args):
            return [], False
        uncertain = any(w.startswith("-") and not w.startswith(("-F", "-v")) for w in args)
        ops = _operands(args, ("-F", "-v"))
        return ops[:1], uncertain
    family = next((f for f in CODE_LETTERS if re.match(re.escape(f) + r"[\d.]*$", verb)), None)
    if family is None:
        return [], bool(args and args[0].startswith("-"))
    code_letters, flags = CODE_LETTERS[family]
    python = family in ("python", "pypy")
    codes, i = [], 0
    while i < len(args):
        w = args[i]
        nxt = args[i + 1] if i + 1 < len(args) else ""
        if w == "--" or not w.startswith("-") or w == "-":
            break                                       # a file, or stdin: not inline
        if w.startswith(("--eval=", "--print=")) and family not in ("python", "pypy", "perl"):
            codes.append(w.split("=", 1)[1])
        elif w in ("--eval", "--print") and family not in ("python", "pypy", "perl"):
            codes.append(nxt)
            i += 1
        elif python and w in ("-W", "-X"):
            i += 1
        elif python and (w == "-m" or w.startswith("-m")):
            break                                       # a module: python -m, not inline
        elif not w.startswith("--") and any(c in code_letters for c in w[1:]):
            k = next(j for j, c in enumerate(w[1:]) if c in code_letters)
            if any(c not in flags for c in w[1:k + 1]):
                return codes, True
            glued = w[k + 2:]
            codes.append(glued or nxt)
            i += 0 if glued else 1
            if python:
                break                                   # python -c ends its options
        elif w.startswith("--") or any(c not in flags for c in w[1:]):
            return codes, True
        i += 1
    return codes, False


def _interpreter(verb: str, args: list, ctx: _Ctx):
    """python, perl, ruby, node, php, awk…: on the machine, closed by default — only a program of the clone (read here)
    and `python -m` of a module that only reads pass; inline code asks, whatever it says (security review read on
    2026-12-01). Typed here, inline code asks when it destroys or names the Mainnet machine or its access kit."""
    if not ctx.remote:
        codes, uncertain = _inline(verb, args)
        if uncertain:
            return f"Mainnet: {verb} with an option the guard does not read, in a command that names the machine"
        for code in codes:
            if MAINNET.search(code):
                return "Mainnet: inline code that names the Mainnet machine or its access kit"
            said = scan(code)
            if said:
                return said
        return None
    if AWK.match(verb):
        if "-f" in args:
            return _script(args[args.index("-f") + 1] if args.index("-f") + 1 < len(args) else "", [], [], ctx)
        ops = _operands(args, ("-F", "-v"))
        if any(w.startswith("-") and w not in ("-F", "-v") and not w.startswith(("-F", "-v")) for w in args) or (
                ops and AWK_ACTS.search(ops[0])):
            return f"Mainnet: an {verb} program that writes, runs a command or reads the environment (it asks)"
        return next((f"Mainnet: {r}" for r in (_read(w, ctx.cwd) for w in ops[1:]) if r), None)
    python = verb.startswith(("python", "pypy"))
    i = 0
    while i < len(args):
        w = args[i]
        if python and (w == "-m" or (w.startswith("-m") and len(w) > 2)):
            module = w[2:] or (args[i + 1] if i + 1 < len(args) else "")
            rest = args[i + (1 if w == "-m" else 0) + 1:]
            if module == "json.tool" and (any(x.startswith("--outfile") for x in rest) or len(_operands(rest)) > 1):
                return "Mainnet: python -m json.tool writing a file (--outfile or a second operand)"
            if module in READ_MODULES:
                return next((f"Mainnet: {r}" for r in (_read(x, ctx.cwd) for x in _operands(rest)) if r), None)
            return f"Mainnet: python -m {module} (only {', '.join(sorted(READ_MODULES))} pass)"
        if python and w in ("-W", "-X"):
            i += 2
            continue
        if python and PYTHON_FLAGS.match(w):
            i += 1
            continue
        if python and w == "-c":                        # inline python that only reads and prints passes
            said = _python_reads(args[i + 1] if i + 1 < len(args) else "")
            return f"Mainnet: python -c whose code the guard does not read: {said}" if said else None
        if w == "--" and i + 1 < len(args):
            return _script(args[i + 1], args[i + 2:], [], ctx)
        if not w.startswith("-"):
            return _script(w, args[i + 1:], [], ctx)
        if w == "-":
            break
        return f"Mainnet: {verb} {w[:30]} — inline code or an option the guard does not read (inline code asks)"
    return f"Mainnet: {verb} reading its program from an input the guard cannot see"


def _reaches_mainnet_dirs(word: str, cwd) -> bool:
    """Whether a word given to a program the guard does not know may name a path under Mainnet's data, releases or
    settings: named outright, resolved under them or above them, or hidden behind a variable, a glob or input listed at
    run time that could reach them."""
    if word == XARGS_INPUT or NAMES_MAINNET_DIR.search(word):
        return True
    if word.startswith("-"):                            # `--db=/srv/x`, `-o/srv/x`: what follows the option's letters
        return any(_reaches_mainnet_dirs(word[i:], cwd) for i, c in enumerate(word)
                   if c in "/~$" and word[i - 1] not in "/~$")
    m = OPAQUE.search(word)
    if m:
        head = word[:m.start()]
        if not head and word[0] in "$`{":
            return True
        folder = head.rpartition("/")[0] + "/" if "/" in head else "."
        d = _path(folder, cwd)
    else:
        d = _path(word, cwd)
    if d is None:
        return True
    return any(_under(d, x) or _under(x, d) for x in MAINNET_DIRS)


def _remote_segment(words: list, redirs: list, ctx: _Ctx, depth: int):
    """Why one simple command on the Mainnet machine destroys something, or None."""
    for op, target in redirs:
        if ">" in op:
            said = _write(target, ctx.cwd, append=">>" in op)
            if said:
                return f"Mainnet: {said}"
        elif op == "<":
            said = _read(target, ctx.cwd)
            if said:
                return f"Mainnet: {said}"
    words = _strip_keywords(words, ctx)
    if not words:
        return None
    original = words
    try:
        words = _unwrap(words)
    except ValueError as exc:
        return f"Mainnet: {exc}"
    if not words:
        return None
    verb, args = os.path.basename(words[0]), words[1:]

    if verb in ("cd", "pushd"):
        ctx.cwd = HOME if not args else (None if args[0] == "-" else _path(args[0], ctx.cwd))
        return None
    if verb in SHELLS:
        k = 0
        while k < len(args) and args[k].startswith("-") and args[k] not in ("-", "--"):
            if not args[k].startswith("--") and "c" in args[k][1:]:
                return _remote(args[k + 1] if k + 1 < len(args) else "", ctx.cwd, depth + 1)
            if not args[k].startswith("--") and "s" in args[k][1:]:
                return f"Mainnet: {verb} -s, reading its program from an input the guard cannot see"
            k += 1
        if k < len(args) and args[k] == "--":
            k += 1
        if k >= len(args) or args[k] == "-":
            return f"Mainnet: {verb} reading its program from an input the guard cannot see"
        return _script(args[k], args[k + 1:], original, ctx)
    if "/" in words[0] and not words[0].startswith(SYSTEM_BIN) and not INTERPRETERS.match(verb):
        return _script(words[0], args, original, ctx)
    if verb in ("source", "."):
        return _script(args[0] if args else "", args[1:], [], ctx)
    if verb == "eval":
        return _remote(" ".join(args), ctx.cwd, depth + 1)
    if verb == "watch":
        ops = _operands(args, ("-n", "--interval", "-d", "-q"))
        return _remote(" ".join(ops), ctx.cwd, depth + 1) if ops else None
    if verb == "xargs":
        k = 0
        while k < len(args) and args[k].startswith("-"):
            k += 2 if args[k] in ("-I", "-n", "-L", "-P", "-d", "-s", "-a", "-E") else 1
        inner = args[k:] or ["echo"]
        return _remote_segment(inner + [XARGS_INPUT], [], ctx, depth + 1)
    if verb in ("ssh",):
        return _ssh(words, ctx, depth)
    if verb in ("scp", "rsync", "sftp"):
        return _transfer(verb, words, ctx)

    if verb in DELETERS or verb.startswith("mkfs"):
        ops = _operands(args, ("-s", "--size", "-r", "--reference") if verb == "truncate" else ())
        if verb in ("rm", "rmdir", "unlink", "truncate") and ops and all(
                w != XARGS_INPUT and _path(w, ctx.cwd) and _scratch(_path(w, ctx.cwd)) for w in ops):
            return None                                 # scratch under /tmp only
        if verb == "dd":
            out = next((w.split("=", 1)[1] for w in args if w.startswith("of=")), None)
            if out is None:
                return None
            said = _write(out, ctx.cwd)
            return f"Mainnet: dd {said}" if said else None
        return f"Mainnet: {verb} deletes data"
    if verb in STOPPERS:
        if verb == "kill" and args[:1] in (["-0"], ["-l"], ["-L"]):
            return None
        return f"Mainnet: {verb} stops a process or the machine"
    if verb == "crontab":
        return None if "-l" in args and not _flag(args, "re") else "Mainnet: crontab that replaces or removes"
    if verb == "systemctl":
        k, sub = 0, ""
        while k < len(args):
            if args[k] in SYSTEMCTL_TAKES:
                k += 2
                continue
            if not args[k].startswith("-"):
                sub = args[k]
                break
            k += 1
        return f"Mainnet: systemctl {sub} stops, starts or changes a service" if sub in SYSTEMCTL_ASK else None
    if verb == "service":
        return ("Mainnet: service that stops or restarts" if set(args[1:2]) & {"stop", "restart", "start", "reload",
                                                                                "force-reload", "try-restart"}
                else None)
    if verb == "caddy":
        return "Mainnet: caddy stop|reload takes the site away" if args[:1] in (["stop"], ["reload"]) else None
    if verb == "journalctl":
        return "Mainnet: journalctl --vacuum deletes the journal" if any(w.startswith("--vacuum") for w in args) \
            else None
    if verb == "ss":
        return "Mainnet: ss -K cuts connections" if _flag(args, "K", "--kill") else None
    if verb == "ps":
        return ("Mainnet: ps e prints the environments, secrets included"
                if any(re.fullmatch(r"[a-zA-Z]*e[a-zA-Z]*", w) for w in _operands(
                    args, ("-o", "-O", "-p", "-q", "-u", "-U", "-C", "-G", "-g", "-t", "--format", "--pid",
                           "--sort", "--ppid"))) else None)
    if verb in ("strace", "ltrace", "gdb", "gcore"):
        return f"Mainnet: {verb} reads a process's memory"
    if verb in ("apt", "apt-get", "dpkg", "pip", "pip3", "snap"):
        return (f"Mainnet: {verb} removes a package"
                if set(args) & {"remove", "purge", "autoremove", "uninstall", "-r", "-P", "--purge", "--remove"}
                else None)
    if verb == "git":
        return _git_command(args, ctx)
    if verb.startswith("sqlite") or verb in ("psql", "mysql", "mariadb"):
        return _sql(verb, args)
    if verb in ("cp", "install", "ln"):
        return _copy_like(verb, args, ctx)
    if verb == "mv":
        for w in _operands(args, ("-t", "--target-directory", "-S", "--suffix")):
            said = _write(w, ctx.cwd)
            if said:
                return f"Mainnet: mv {said}"
        return None
    if verb == "tee":
        append = _flag(args, "a", "--append")
        for w in _operands(args):
            said = _write(w, ctx.cwd, append=append)
            if said:
                return f"Mainnet: tee {said}"
        return None
    if verb in ("touch", "chmod", "chown", "chgrp", "chattr", "setfacl", "mkdir", "mkfifo", "mknod"):
        for w in _operands(args, ("-r", "--reference", "-d", "--date", "-t", "-m", "--mode")):
            p = _path(w, ctx.cwd)
            if p is not None and _strict(p) and not (verb == "mkdir" and _under(p, f"{CAPITAL}/proofs")):
                return f"Mainnet: {verb} {p} — the GO, the trading switch, keys and settings are Vincent's"
        return None
    if verb == "sed" and any(re.match(r"^-[nrEsuz]*i", w) or w.startswith("--in-place") for w in args):
        given = any(w in ("-e", "-f", "--expression", "--file") or w.startswith(("--expression=", "--file="))
                    for w in args)
        ops = _operands(args, ("-e", "-f", "--expression", "--file", "-l"))
        for w in (ops if given else ops[1:]) or [XARGS_INPUT]:
            said = _write(w, ctx.cwd) if w != XARGS_INPUT else "files listed at run time"
            if said:
                return f"Mainnet: sed -i {said}"
        return None
    if verb == "sed":                                   # a script's w, W or e command writes or runs (security review)
        given = [args[i + 1] for i, w in enumerate(args[:-1]) if w in ("-e", "--expression")]
        given += [w.split("=", 1)[1] for w in args if w.startswith("--expression=")]
        if any(w in ("-f", "--file") or w.startswith("--file=") for w in args):
            return "Mainnet: sed -f, a script the guard cannot read"
        scripts = given or _operands(args, ("-l", "-e", "--expression"))[:1]
        if any(re.search(r"(^|[;{}/\s\d$])[wWe](\s+\S|\s*$|\s*;)", s) or
               re.search(r"s(.)(?:(?!\1).)*\1(?:(?!\1).)*\1[gpiImM0-9]*[we]", s) for s in scripts):
            return "Mainnet: a sed script that writes a file or runs a command (w, W, e)"
    if verb == "openssl":
        for i, w in enumerate(args):
            if w == "-out" and i + 1 < len(args):
                said = _write(args[i + 1], ctx.cwd)
                if said:
                    return f"Mainnet: openssl -out {said}"
    if verb == "xxd":
        ops = _operands(args, ("-c", "-g", "-l", "-s", "-o", "-n", "-cols", "-len", "-seek", "-name"))
        if len(ops) >= 2:
            said = _write(ops[1], ctx.cwd)
            if said:
                return f"Mainnet: xxd {said}"
    if verb == "tree":
        for i, w in enumerate(args):
            if w == "-o" and i + 1 < len(args):
                said = _write(args[i + 1], ctx.cwd)
                if said:
                    return f"Mainnet: tree -o {said}"
    if verb == "yq" and _flag(args, "i", "--inplace"):
        for w in _operands(args)[1:]:
            said = _write(w, ctx.cwd)
            if said:
                return f"Mainnet: yq -i {said}"
    if verb in ("nc", "ncat", "netcat") and _flag(args, "ec", "--exec", "--sh-exec", "--lua-exec"):
        return f"Mainnet: {verb} -e runs a program"
    if verb == "sort":
        if any(w.startswith("--compress-program") for w in args):
            return "Mainnet: sort --compress-program runs a program the guard cannot read"
        for i, w in enumerate(args):
            out = args[i + 1] if w in ("-o", "--output") and i + 1 < len(args) else (
                w.split("=", 1)[1] if w.startswith("--output=") else (w[2:] if w.startswith("-o") and len(w) > 2
                                                                      else None))
            if out is not None:
                said = _write(out, ctx.cwd)
                if said:
                    return f"Mainnet: sort -o {said}"
    if verb == "uniq":
        ops = _operands(args, ("-f", "-s", "-w"))
        if len(ops) >= 2:
            said = _write(ops[1], ctx.cwd)
            if said:
                return f"Mainnet: uniq {said}"
    if verb in ("gzip", "gunzip", "bzip2", "bunzip2", "xz", "unxz", "lzma", "compress", "zstd", "unzstd"):
        keeps = (not _flag(args, "", "--rm")) if verb in ("zstd", "unzstd") else _flag(
            args, "cklt", "--stdout", "--to-stdout", "--keep", "--list", "--test")
        if not keeps:
            for w in _operands(args, ("-S", "--suffix")) or [XARGS_INPUT]:
                said = _write(w, ctx.cwd) if w != XARGS_INPUT else None
                if said:
                    return f"Mainnet: {verb} {said}"
        return None
    if verb == "tar":
        mode = (args[0].lstrip("-") if args else "")
        extract = "x" in mode or any(w in ("--extract", "--get", "--delete") or re.match(r"^-[a-zA-Z]*x", w)
                                     for w in args)
        create = any(c in mode for c in "cruA") or any(w in ("--create", "--append", "--update") or
                                                       re.match(r"^-[a-zA-Z]*c", w) for w in args)
        archive, folder, skip = None, ctx.cwd, set()
        for i, w in enumerate(args):
            if (w in ("-f", "--file") or (i == 0 and "f" in mode) or re.match(r"^-[a-zA-Z]*f$", w)) and i + 1 < len(args):
                archive = args[i + 1]
                skip.add(i + 1)
            if w.startswith("--file="):
                archive = w.split("=", 1)[1]
            if w in ("-C", "--directory") and i + 1 < len(args):
                folder = _path(args[i + 1], ctx.cwd)
                skip.add(i + 1)
        if extract:
            said = _write(folder or "$unknown", None)
            return f"Mainnet: tar -x {said}" if said else None
        if create:
            if archive and archive != "-":
                said = _write(archive, ctx.cwd)
                if said:
                    return f"Mainnet: tar {said}"
            for i, w in enumerate(args[1:], 1):
                if i not in skip and not w.startswith("-"):
                    said = _read(w, folder, recursive=True)
                    if said:
                        return f"Mainnet: tar {said}"
        return None
    if verb == "curl":
        for i, w in enumerate(args):
            nxt = args[i + 1] if i + 1 < len(args) else ""
            if w in ("-X", "--request") or (w.startswith("-X") and len(w) > 2) or w.startswith("--request="):
                method = (nxt if w in ("-X", "--request") else w[2:] if w.startswith("-X") else w.split("=", 1)[1])
                if method.upper() not in ("GET", "HEAD"):
                    return f"Mainnet: curl -X {method} acts on a service"
            if w.startswith(("--data", "--json", "--form", "--upload")) or re.fullmatch(r"-[a-zA-Z]*[dFT]", w):
                return "Mainnet: curl that sends data"
            if w in ("-K", "--config") or w.startswith("--config="):
                return "Mainnet: curl -K reads options the guard cannot see"
            if w in ("-o", "--output") or re.fullmatch(r"-[a-zA-Z]*o", w) or w.startswith("--output="):
                said = _write(w.split("=", 1)[1] if w.startswith("--output=") else nxt, ctx.cwd)
                if said:
                    return f"Mainnet: curl -o {said}"
            if w in ("-O", "--remote-name", "--remote-name-all") or re.fullmatch(r"-[a-zA-Z]*O[a-zA-Z]*", w):
                said = _write("downloaded", ctx.cwd)
                if said:
                    return f"Mainnet: curl -O {said}"
            if w.startswith("file:"):
                said = _read(re.sub(r"^file:/*", "/", w), ctx.cwd)
                if said:
                    return f"Mainnet: {said}"
        return None
    if verb == "wget":
        if any(w.startswith(("--post", "--method", "--body")) for w in args):
            return "Mainnet: wget that sends data"
        out = None
        for i, w in enumerate(args):
            if re.fullmatch(r"-[a-zA-Z]*O", w) and i + 1 < len(args):
                out = args[i + 1]
            elif re.fullmatch(r"-[a-zA-Z]*O.+", w):
                out = w.split("O", 1)[1]
            elif w.startswith("--output-document="):
                out = w.split("=", 1)[1]
        said = _write(out if out is not None else "downloaded", ctx.cwd)
        return f"Mainnet: wget {said}" if said else None
    if verb == "find":
        roots = []
        for w in args:
            if w.startswith(("-", "(", "!")):
                break
            roots.append(w)
        roots = roots or ["."]
        for i, w in enumerate(args):
            if w == "-delete":
                return "Mainnet: find -delete"
            if w in ("-fprint", "-fprint0", "-fprintf", "-fls") and i + 1 < len(args):
                said = _write(args[i + 1], ctx.cwd)
                if said:
                    return f"Mainnet: find {w} {said}"
            if w in ("-exec", "-execdir", "-ok", "-okdir"):
                inner = []
                for x in args[i + 1:]:
                    if x in (";", "+", "\\;"):
                        break
                    inner.append(x)
                if not inner:
                    continue
                for r in roots:
                    if os.path.basename(inner[0]) not in NAME_ONLY:
                        said = _read(r, ctx.cwd, recursive=True)
                        if said:
                            return f"Mainnet: find -exec {inner[0]}: {said}"
                    said = _remote_segment([r.rstrip("/") + "/found" if x == "{}" else x for x in inner], [], ctx,
                                           depth + 1)
                    if said:
                        return said
        return None
    if INTERPRETERS.match(verb):
        return _interpreter(verb, args, ctx)

    # ------------------------------------------------------------------ any other verb: a read, never of a secret
    if verb in NAME_ONLY:
        return None
    if any(SECRET.search(w) for w in args):
        return f"Mainnet: {verb} reads a secret"
    if verb not in KNOWN_READERS:                       # an unknown program: a destructive word among its arguments
        said = scan(" ".join(args))
        if said:
            return said
        code = next((w for w in args[:-1] if CODE_OPTS.match(w)), None) or next(
            (w for w in args if CODE_OPTS.match(w) and "=" in w), None)
        if code:
            return f"Mainnet: {verb} {code.split('=')[0]}, code given to a program the guard does not know"
        if ctx.cwd is None or any(_under(ctx.cwd, d) for d in MAINNET_DIRS):
            return f"Mainnet: {verb}, a program the guard does not know, run in {ctx.cwd or 'a folder it cannot read'}"
        hit = next((w for w in args if _reaches_mainnet_dirs(w, ctx.cwd)), None)
        if hit is not None:                             # closed by default (security review read on 2026-12-01)
            return (f"Mainnet: {verb}, a program the guard does not know, on {hit if hit != XARGS_INPUT else 'input'}"
                    f" that may reach {', '.join(MAINNET_DIRS)}")
    recursive = verb in RECURSIVE_READERS or (verb in ("grep", "egrep", "fgrep", "zgrep") and _flag(
        args, "rR", "--recursive", "--dereference-recursive", "--directories=recurse"))
    takes = ("-e", "-f", "-m", "-A", "-B", "-C", "--regexp", "--file", "--max-count", "-d", "-D", "--include",
             "--exclude", "-t", "-k", "--arg", "--argjson", "-g", "--glob")
    ops = _operands(args, takes)
    given = any(w in ("-e", "-f", "--regexp", "--file") for w in args)
    if verb in PATTERN_FIRST and not given:
        ops = ops[1:]
    if recursive and not ops:
        ops = ["."]
    for w in ops:
        said = _read(w, ctx.cwd, recursive=recursive, sensitive=ctx.sensitive)
        if said:
            return f"Mainnet: {verb}: {said}"
    return None


def _remote(text: str, cwd, depth: int):
    """Why a command run on the Mainnet machine destroys something, or None."""
    if depth > 8:
        return "Mainnet: a command nested too deep to read"
    try:
        parts = segments(text)
    except ValueError:
        return _unparsed(text, remote=True)
    ctx = _Ctx(True, cwd, text)
    for words, redirs in parts:
        words = _assigned(words, ctx)
        for variant in _variants(words, ctx):
            said = _remote_segment(variant, redirs, ctx, depth)
            if said:
                return said
    return None


# --------------------------------------------------------------------------- the command typed on this Mac

def _local_segment(words: list, redirs: list, ctx: _Ctx, depth: int):
    """Why one simple command typed here destroys something on Mainnet or in its access kit, or None."""
    words = _strip_keywords(words, ctx)
    if not words:
        return None
    try:
        words = _unwrap(words)
    except ValueError:                                  # a local assignment reaches nothing on the machine
        while words and (ASSIGNMENT.match(words[0]) or os.path.basename(words[0]) in WRAPPERS):
            words = words[1:]
    if not words:
        return None
    verb, args, joined = os.path.basename(words[0]), words[1:], " ".join(words)
    kit = str(CACHE / "mainnet-gestes")
    for op, target in redirs:
        p = os.path.realpath(os.path.expanduser(target)) if ">" in op else ""
        if p and (p == kit or p.startswith(kit + "/")):
            return "Mainnet: a write into the access kit"
    remote = next((k for k, w in enumerate(args, 1) if os.path.basename(w) in ("ssh", "scp", "rsync", "sftp")), None)
    if remote and verb not in ("ssh", "scp", "rsync", "sftp", "git", "eval", "watch", "xargs") and verb not in SHELLS \
            and not INTERPRETERS.match(verb) and verb not in NAME_ONLY | KNOWN_READERS:
        return _local_segment(words[remote:], redirs, ctx, depth + 1)   # caffeinate -i ssh …, gtimeout 600 ssh …
    if verb == "ssh":
        return _ssh(words, ctx, depth)
    if verb in ("scp", "rsync", "sftp"):
        return _transfer(verb, words, ctx)
    if verb in SHELLS:
        for k, w in enumerate(args):
            if w.startswith("-") and not w.startswith("--") and "c" in w[1:]:
                return _judge(args[k + 1] if k + 1 < len(args) else "", depth + 1)
        return None
    if verb in ("eval", "watch"):
        return _judge(" ".join(args), depth + 1)
    if verb == "xargs":
        k = 0
        while k < len(args) and args[k].startswith("-"):
            k += 2 if args[k] in ("-I", "-n", "-L", "-P", "-d", "-s", "-a", "-E") else 1
        return _local_segment(args[k:], [], ctx, depth + 1) if args[k:] else None
    if INTERPRETERS.match(verb):
        return _interpreter(verb, args, ctx)
    if verb == "git":
        return _git_command(args, ctx) if "push" in args else None
    if "mainnet-gestes" in joined:
        if any(SECRET.search(w) for w in args) and verb not in NAME_ONLY:
            return "Mainnet: the access kit's key is a secret"
        if verb in DELETERS or verb in ("mv",):
            return "Mainnet: deletes or moves the access kit"
        if verb in ("tar", "zip", "cp", "rsync", "ditto", "7z", "rclone"):
            keys = os.path.realpath(KIT_KEYS)
            for w in args:
                p = os.path.realpath(os.path.expanduser(w)) if not w.startswith("-") else ""
                if p and (keys == p or keys.startswith(p.rstrip("/") + "/")):
                    return "Mainnet: copies the access kit's key"
    return None


def _judge(text: str, depth: int = 0):
    if depth > 8:
        return "Mainnet: a command nested too deep to read"
    try:
        parts = segments(text)
    except ValueError:
        return _unparsed(text, remote=False)
    ctx = _Ctx(False, os.getcwd(), text)
    for words, redirs in parts:
        words = _assigned(words, ctx)
        for variant in _variants(words, ctx):
            said = _local_segment(variant, redirs, ctx, depth)
            if said:
                return said
    return None


def reason(command: str):
    """Why this command asks Vincent — a destructive action on Mainnet — or None when it passes to auto mode."""
    if not MAINNET.search(command):
        return None
    return _judge(command)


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
                if MAINNET.search(command) else None)
    if said:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                                 "permissionDecisionReason": said}}))
    return 0


def post(stdin) -> int:
    """Kept registered (`.claude/settings.json` is Vincent's): a merge asks nothing, so nothing is recorded."""
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit(pre(sys.stdin) if mode == "pre" else post(sys.stdin) if mode == "post" else 2)
