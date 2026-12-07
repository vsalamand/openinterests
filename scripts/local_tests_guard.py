#!/usr/bin/env python3
"""NO WHOLE SUITE ON THIS MAC (Vincent, 2026-11-21: « conserve les tests locaux ciblés, à un processus en priorité basse,
et les parcours complets en CI » ; « Ne reporte pas la consommation sur des suites complètes systématiques sur mon Mac
ou sur le VPS de production »). Claude Code's PreToolUse hook on `Bash` (event JSON on stdin):

    python3 scripts/local_tests_guard.py hook

A command that runs pytest on the whole `tests` directory, or on several processes (`-n 2`, `-n auto`: the four at
once are the script's own, lot C), or every journey (`-m journey` without a file), is refused — exit 2, the reason on
stderr, which Claude reads — with the way to run what the change concerns: `scripts/local_tests.py`. pytest on named
files, one process, goes. Anything unread lets the
command go (exit 0): this guard never blocks what it does not understand. A test run piped into `tail` or `head` is
refused too: its output goes to a file, its failures read there. A command is read as a shell reads it (adversarial
review of the plan of 2026-12-06, n10: `grep -E "a|pytest" f | head` was refused): quotes kept, the text of a heredoc
read as data left out (a shell's heredoc stays commands), the program run found after its launchers and their values
(`uv run --with pytest python x.py` runs python; after an option it does not know, the search goes on), the
script run by name only when it is run (`grep … local_tests.py | head` goes), a run of no test (`--help`, `--dry`,
`--collect-only`) never refused. Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import re
import shlex
import sys

SAID = ("Not on this Mac (Vincent, 2026-11-21): local tests are targeted, low priority, on the script's processes "
        "alone (four at most, 2026-12-06); the whole suite runs in the proof. Run `python3 scripts/local_tests.py` "
        "(the tests the change concerns, their browser tests by its plan; `--repin` to rewrite the pinned references), or name the test files, without `-n`.")


#: WHAT RUNS ANOTHER COMMAND, and its options that take a value (Codex on fad64cce: `uv run pytest`, `nice -n 19 uv run
#: …`): the program run is read after them — `uv run --with pytest python x.py` runs python, never pytest (n10)
LAUNCHERS = {"nice": {"-n", "--adjustment"}, "env": {"-u", "--unset", "-C", "--chdir"}, "time": set(), "nohup": set(),
             "exec": set(), "command": set(), "caffeinate": {"-t", "-w"}, "timeout": {"-s", "--signal", "-k"},
             "uv": {"--with", "--with-requirements", "--with-editable", "--python", "-p", "--project", "--directory",
                    "--extra", "--group", "--env-file", "--index", "--index-url", "--package", "--from"},
             "poetry": set(), "pipenv": set()}
LAUNCHERS["uvx"] = LAUNCHERS["uv"]
#: A LAUNCHER'S SUBCOMMAND before the program (`uv run`, `uv tool run`), and the positional value `timeout` takes
SUBCOMMANDS = {"run", "tool"}
#: PYTHON'S OPTIONS THAT TAKE A VALUE, before `-m` or the script
PYTHON_VALUED = {"-W", "-X", "--check-hash-based-pycs"}
#: A RUN THAT RUNS NO TEST: its output may be cut
NO_TEST = {"-h", "--help", "--dry", "--co", "--collect-only", "--version"}
#: A HEREDOC'S OPENING (`<<EOF`, `<<-'EOF'`), never a here-string (`<<<`): its lines are data, not commands (n10)
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)(\w+)\1")
#: WHAT READS A HEREDOC AS DATA: its body is never commands (a file written, a commit message, a script of python's).
#: Anything else — a shell above all (`bash <<EOF`, Opus review of #1640, C1) — reads it as commands: kept, read here
READERS = {"cat", "tee", "git", "gh", "jq", "node", "wc"}
#: WHAT RUNS TEXT AS COMMANDS, anywhere on a heredoc's line (`cat <<EOF | bash`): its body is kept
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish", "eval", "xargs", "source", "."}


def _launched(tokens: list, i: int) -> bool:
    """A launcher stands before the program at `i`: an option it does not know may have been taken for the program."""
    return any(t.rsplit("/", 1)[-1] in LAUNCHERS for t in tokens[:i])


#: THE SHELL'S OWN WORDS BEFORE A PROGRAM (adversarial review of #1640, F6): `! pytest tests`, `{ …; }`, `if …; then …`
KEYWORDS = {"!", "{", "}", "if", "then", "do", "else", "elif", "while", "until"}


def _program(tokens: list) -> "int | None":
    """The index of the program this command runs: `VAR=value`, the shell's words, launchers, their options and values
    skipped."""
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if re.fullmatch(r"\w+=\S*", t) or t in KEYWORDS:
            i += 1
            continue
        valued = LAUNCHERS.get(t.rsplit("/", 1)[-1])
        if valued is None:
            return i
        launcher, i = t.rsplit("/", 1)[-1], i + 1
        while i < len(tokens) and (tokens[i].startswith("-") or tokens[i] in SUBCOMMANDS
                                   or re.fullmatch(r"\w+=\S*", tokens[i])):
            i += 2 if tokens[i] in valued else 1
        if launcher == "timeout" and i < len(tokens):
            i += 1                                          # its duration
    return None


#: PYTHON CODE THAT MAY RUN PYTEST (adversarial review of #1640, F6; security review of ad287ccd): `pytest.main`, `from
#: pytest import main`, `import_module('pytest')`, a subprocess — in doubt, a run; `print(pytest.__version__)` is none
RUNS_CODE = re.compile(r"\b(main|console_main|__import__|import_module|exec|eval|subprocess|system|run|call|Popen)\b")


def _python_options(tokens: list, i: int) -> int:
    """The index after python's own options (`-u`, `-I`, `-X dev`), at `-m`, `-c` or the script."""
    while i < len(tokens) and tokens[i].startswith("-") and tokens[i] not in ("-m", "-c") \
            and not tokens[i].startswith(("-m", "-c")):
        i += 2 if tokens[i] in PYTHON_VALUED else 1
    return i


def _invoked(tokens: list) -> "int | None":
    """The index of pytest's first own argument when this command runs pytest, else None."""
    i = _program(tokens)
    if i is None:
        return None
    #: AFTER A LAUNCHER, AN OPTION THE LIST DOES NOT KNOW (`uv run --cache-dir /tmp/c …`) MAY HAVE BEEN TAKEN FOR THE
    #: PROGRAM (Opus review of #1640, C1): the search goes on to the following tokens — at worst a false positive,
    #: never a run let through
    for k in range(i, len(tokens) if _launched(tokens, i) else i + 1):
        head = tokens[k].rsplit("/", 1)[-1]
        if head in ("pytest", "py.test"):
            return k + 1
        if head.startswith("python"):
            j = _python_options(tokens, k + 1)
            if j + 1 < len(tokens) and tokens[j] == "-c" and "pytest" in tokens[j + 1] and RUNS_CODE.search(tokens[j + 1]):
                return len(tokens)                          # F6: pytest run by Python's own code, no target read

            if j + 1 < len(tokens) and tokens[j] == "-m" and tokens[j + 1] == "pytest":
                return j + 2
            if j < len(tokens) and tokens[j] == "-mpytest":
                return j + 1
    return None


def _runs_local_tests(tokens: list) -> bool:
    """This command runs `scripts/local_tests.py` itself — never `grep … local_tests.py` — and runs tests with it."""
    i = _program(tokens)
    if i is None:
        return False
    if _launched(tokens, i):
        at = next((k for k in range(i, len(tokens)) if tokens[k].endswith("local_tests.py")), None)
        return at is not None and not NO_TEST & set(tokens[at + 1:])
    if tokens[i].rsplit("/", 1)[-1].startswith("python"):
        i = _python_options(tokens, i + 1)
    return i < len(tokens) and tokens[i].endswith("local_tests.py") and not NO_TEST & set(tokens[i + 1:])


CUT = ("A test run's output is never cut by `tail` or `head` (2026-11-29: a run piped to `tail` kept 2 of 55 failures' "
       "names): write it to a file (`> <log> 2>&1`), then read its failures there.")


def _runs_tests(tokens: list) -> bool:
    at = _invoked(tokens)
    return (at is not None and not NO_TEST & set(tokens[at:])) or _runs_local_tests(tokens)


def _reads_data(line: str) -> bool:
    """The heredoc this line opens is read as data: the program of each stage opening one is a reader (`READERS`,
    python), and no program of the line runs text as commands (`SHELLS`). In doubt (unreadable), no."""
    try:
        stages = [s for p in _split(_tokens(line)) for s in p]
    except ValueError:
        return False
    programs = [s[k].rsplit("/", 1)[-1] for s in stages for k in [_program(s)] if k is not None]
    openers = [s[k].rsplit("/", 1)[-1] for s in stages for k in [_program(s)]
               if k is not None and any("<<" in t and "<<<" not in t for t in s)]
    return bool(openers) and all(p in READERS or p.startswith("python") for p in openers) \
        and not SHELLS & set(programs)


def _shell_anywhere(lines: list) -> bool:
    """A program of `SHELLS` on any line read, a body's lines included (at worst a false positive)."""
    for line in lines:
        try:
            stages = [s for p in _split(_tokens(line)) for s in p]
        except ValueError:
            continue
        if any(k is not None and s[k].rsplit("/", 1)[-1] in SHELLS for s in stages for k in [_program(s)]):
            return True
    return False


def _without_heredocs(command: str) -> str:
    """The command without the bodies of the heredocs read as data (`_reads_data`): a file written, a commit message —
    never commands. A body a shell reads stays (Opus review of #1640, C1), and an opening whose terminator never comes
    (`<<` quoted, `$((1<<3))`) opened nothing: its lines stay."""
    lines, out, i = command.split("\n"), [], 0
    #: A SHELL ANYWHERE IN THE COMMAND MAY RUN A BODY WRITTEN EARLIER (`cat <<EOF >r.sh` … `sh r.sh` on a later line:
    #: Opus review of #1640, second reading, r1): then every body stays
    if _shell_anywhere(lines):
        return command
    while i < len(lines):
        line = lines[i]
        out.append(line)
        i += 1
        ends, j = [m.group(2) for m in HEREDOC.finditer(line)], i
        for end in ends:
            while j < len(lines) and lines[j].strip() != end:
                j += 1
            if j >= len(lines):
                break
            j += 1
        else:
            if ends and _reads_data(line):
                i = j
    return "\n".join(out)


def _tokens(command: str) -> list:
    """The command's words and operators, quotes respected, `2>&1` kept a redirection; ValueError when unreadable."""
    lex = shlex.shlex(command, posix=True, punctuation_chars=";&|\n()")
    lex.whitespace, lex.whitespace_split, lex.commenters = " \t\r", True, ""
    pieces, opened, prev = [], [], ""
    for t in lex:
        if not set(t) <= set(";&|\n()"):
            pieces.append(t)
            prev = t
            continue
        #: A SUBSHELL'S PARENTHESES ARE NOT A PROGRAM (adversarial review of #1640, F6): `(python3 scripts/
        #: local_tests.py 2>&1) | tail` is the run piped. `$(…)` is a command of its own, cut from the words around it
        #: (R-B, on 96b45ce7: `FOO=$(date) pytest tests` made `date` the program); `$((…))` is arithmetic
        kind = ("arith" if t.startswith("((") else "sub") if prev.endswith("$") and t.startswith("(") else "group"
        kept = ""
        for k, c in enumerate(t):
            if c == "(":
                opened.append(kind if k == 0 or (kind == "arith" and k == 1) else "group")
                c = ";" if opened[-1] == "sub" else ""
            elif c == ")":
                c = ";" if opened and opened.pop() == "sub" else ""
            if c == ";" and kept:
                pieces.append(kept)
                kept = ""
            kept += c
            if c == ";":
                pieces.append(kept)
                kept = ""
        if kept:
            pieces.append(kept)
        prev = t
    tokens = []
    for t in pieces:
        if t == "&" and tokens and tokens[-1].endswith((">", "<")):
            tokens[-1] += t                                 # `2>&1`: a redirection, never `&`
        elif tokens and tokens[-1].endswith(">&") and not set(t) <= set(";&|\n"):
            tokens[-1] += t
        elif tokens and tokens[-1] == "&" and t.startswith(">"):
            tokens[-1] += t                                 # `&>log`
        else:
            tokens.append(t)
    return tokens


def _pipelines(command: str) -> list:
    """`[[stage tokens, …], …]`: the command's pipelines, quotes respected (`grep -E "a|pytest"` is one stage, n10),
    `2>&1` kept a redirection; a command it cannot read is split on its operators as before."""
    command = _without_heredocs(command)
    try:
        return _split(_tokens(command))
    except ValueError:
        return [[s.split() for s in segment.split("|")] for segment in re.split(r"&&|\|\||;|\n", command)]


def _split(tokens: list) -> list:
    """The pipelines of these tokens, their stages' words."""
    pipelines, stages, stage, comment = [], [], [], False
    for t in tokens:
        if set(t) <= set(";&|\n"):
            comment = False
            stages.append(stage)
            stage = []
            if t.strip("\n") not in ("|", "|&"):
                pipelines.append(stages)
                stages = []
        elif comment or t.startswith("#"):
            comment = True
        else:
            stage.append(t)
    pipelines.append(stages + [stage])
    return [[s for s in p if s] for p in pipelines if any(p)]


def cut(command: str) -> "str | None":
    """Why this command cuts a test run's output, or None: pytest or `local_tests.py` piped into `tail` or `head`."""
    for stages in _pipelines(command):
        for k, stage in enumerate(stages[:-1]):
            if not _runs_tests(stage):
                continue
            for later in stages[k + 1:]:
                at = _program(later)
                if at is not None and later[at].rsplit("/", 1)[-1] in ("tail", "head"):
                    return CUT
    return None


RECEIPTS = ("The receipts under ~/.cache/openinterests/local-green are written by `python3 scripts/local_tests.py` "
            "alone (Opus review of #1640, m2; Vincent, 2026-12-07): the merge guard trusts them. Read them with ls, cat, "
            "jq, grep, stat or find, nothing else in the same command; write nothing beside them.")

#: WHAT NAMES THE RECEIPTS, or may (in doubt): the folder, the script's own names for it and its writer, a glob or a
#: variable into the cache folder, the cache folder itself or its parent as a `cd`'s target
#: The paths in any case (Chief's Opus review of 8826d632, C1: APFS ignores case, `~/.cache/openinterests/LOCAL-GREEN`
#: is the receipts' folder on this Mac); the script's own names in Python's, whose case counts
NAMES_RECEIPTS = re.compile(
    r"\bSTAMPS\b|\bstamp\s*\(|\breceipt_of\b|(?i:local[-_ ]?green|\.cache/openinterests/[^/\s'\"]*[*?\[$`]"
    r"|\.cache(?:/openinterests)?/?(?=$|[\s'\";&|)])|\.cache/[^\s'\"]*\.\.|\.\./[^\s'\"]*(?:local|[*?\[]))")
#: A `cd` INTO THE CACHE FOLDER, THEN A `cd` UP OUT OF IT (security review of 645f368e): the receipts' parent reached
#: — the cache folder as a `cd`'s target, never as a program's path (Opus review of 1edc0a6d, 1: `~/.cache/openinterests/
#: venv312/bin/python …; cd ..` was refused)
CD_UP = re.compile(r"\b(?:cd|pushd)\s+[^;&|\n]*(?i:\.cache/openinterests)\b.*\b(?:cd|pushd)\s+[^;&|\n]*\.\.", re.S)
#: WHAT ONLY READS, its output to the terminal or a pipe (a redirection is read apart)
READS = {"ls", "cat", "head", "tail", "wc", "stat", "jq", "grep", "egrep", "fgrep", "rg", "file", "diff", "cmp",
         "sha256sum", "shasum", "du", "echo", "printf", "test", "[", "true", "false", "cd", "pushd", "popd", "realpath",
         "readlink", "basename", "dirname", "date"}
#: `find` READS, unless one of these runs, deletes or writes
FIND_WRITES = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprint0", "-fprintf", "-fls"}
#: git's AND gh's SUBCOMMANDS that write nothing here (`--output` refused apart): a message may name the receipts
GIT_READS = {"log", "show", "diff", "status", "grep", "commit", "rev-parse", "ls-files", "ls-tree", "cat-file", "branch"}
GH_READS = {"pr", "issue"}
#: THE OPTIONS BEFORE git's OR gh's SUBCOMMAND THAT KEEP IT A READING (security review of 30473537: `git -c core.pager=…`
#: runs a command): any other, refused
FRONT = {"-C": 2, "-R": 2, "--repo": 2, "--no-pager": 1, "-P": 1}
#: OPTIONS THAT MAKE A READING PROGRAM RUN ANOTHER ONE (`rg --pre`) or write a file (`--output`)
RUNS_OR_WRITES = re.compile(r"--(pre|pre-glob|output|ext-diff|textconv|exec-path|config-env)\b")
#: THE SAME OPTIONS OF git'S, BY ANY PREFIX git ACCEPTS (`--op…`, `--ou…`, `--ex…`, `--textc…`, `--conf…`)
GIT_PREFIXED = re.compile(r"--(op|ou|ex|textc|conf)")
#: A REDIRECTION THAT WRITES NO FILE: to the terminal's streams, or nowhere
HARMLESS = re.compile(r"&\d|/dev/null|/dev/std(out|err)")


def _substitutions(command: str) -> list:
    """The text of each `$(…)`, `<(…)`, `>(…)` and backquoted command, nested ones included (quotes not read: in doubt,
    more text, never less)."""
    out, starts = [], []
    for k, c in enumerate(command):
        if c == "(" and k and command[k - 1] in "$<>" and not command[k + 1:k + 2] == "(":
            starts.append(k + 1)
        elif c == "(":
            starts.append(None)
        elif c == ")" and starts:
            at = starts.pop()
            if at is not None:
                out.append(command[at:k])
    return out + re.findall(r"`([^`]*)`", command)


def _writes_a_file(stage: list) -> bool:
    """A redirection of this stage writes a file (`>`, `>>`, `>|`, `&>`, `2>`, `<>`), its target joined or next; a `>`
    inside a word (`cat r>~/…`, stuck to the word before it: Opus review of 645f368e, 1) is one, in doubt."""
    for k, t in enumerate(stage):
        m = re.fullmatch(r"(?:\d*|&)(?:>>?|>\||<>)(.*)", t)
        if m:
            target = m.group(1) or (stage[k + 1] if k + 1 < len(stage) else "")
            if not HARMLESS.fullmatch(target):
                return True
        elif ">" in t:
            return True
    return False


def _only_reads(stage: list) -> bool:
    """This stage runs a program that only reads (`READS`, `find` without its writing actions, git's and gh's reading
    subcommands), with no option that runs another program or writes a file, and writes no file by a redirection.
    `scripts/local_tests.py` never takes a receipt's path: a Python naming the receipts is refused, whatever it runs."""
    if _writes_a_file(stage):
        return False
    i = _program(stage)
    if i is None:
        return False                                        # an assignment alone: its value used later, unread here
    name = stage[i].rsplit("/", 1)[-1]
    #: A VARIABLE SET FOR THE PROGRAM (`GIT_PAGER=…`, `env GIT_EXTERNAL_DIFF=…`) may make it run another: in doubt, no
    if any(re.match(r"\w+=", t) for t in stage[:i]) or any(RUNS_OR_WRITES.match(t) for t in stage[i + 1:]):
        return False
    if name == "find":
        return not FIND_WRITES & set(stage[i + 1:])
    if name in ("git", "gh"):
        j = i + 1
        while j < len(stage) and stage[j].startswith("-"):
            if stage[j] not in FRONT:
                return False
            j += FRONT[stage[j]]
        #: `git grep -O<program>` runs it on the files found; git takes a long option by any unique prefix (`--open=`,
        #: `--outp=`, `--ext`: Opus review of 1edc0a6d, 3)
        if name == "git" and any(t.startswith("-O") or GIT_PREFIXED.match(t) for t in stage[j + 1:]):
            return False
        return j < len(stage) and stage[j] in (GIT_READS if name == "git" else GH_READS)
    return name in READS


def receipts(command: str) -> "str | None":
    """Why this command may write a receipt by hand, or None. A command naming the receipts (`NAMES_RECEIPTS`, a
    heredoc's body included) goes only when each stage that names them, and each one after a `cd` into them, only reads
    (`_only_reads`); a command substituted (`$(…)`, backquotes) that names them, or a command that cannot be read,
    never goes."""
    try:
        stages = [s for p in _split(_tokens(command)) for s in p]
    except ValueError:
        stages = None
    #: THE TEXT, AND ITS WORDS AS THE SHELL GIVES THEM, quotes and escapes removed (`local-gr""een`: security review of
    #: 30473537)
    if not NAMES_RECEIPTS.search(command) and not CD_UP.search(command) \
            and not any(NAMES_RECEIPTS.search(t) for s in stages or [] for t in s):
        return None
    if stages is None or any(NAMES_RECEIPTS.search(s) for s in _substitutions(command)):
        return RECEIPTS
    inside = seen = cache = False
    for stage in stages:
        i = _program(stage)
        moves = i is not None and stage[i] in ("cd", "pushd")
        inside = inside or (moves and any(NAMES_RECEIPTS.search(t) or (cache and ".." in t) for t in stage[i + 1:]))
        cache = cache or (moves and any(".cache" in t.lower() for t in stage[i + 1:]))
        named = inside or any(NAMES_RECEIPTS.search(t) for t in stage)
        seen = seen or named
        if named and not _only_reads(stage):
            return RECEIPTS
    #: NAMED IN THE TEXT, BY NO STAGE READ (`local_tests.stamp(…)` in a heredoc's body, its parenthesis read as the
    #: shell's): in doubt, refused
    return None if seen else RECEIPTS


def refused(command: str) -> "str | None":
    """Why this shell command is refused here, or None."""
    if receipts(command):
        return RECEIPTS
    if cut(command):
        return CUT
    for tokens in (stage for stages in _pipelines(command) for stage in stages):
        at = _invoked(tokens)
        if at is None:
            continue
        args = tokens[at:]
        if NO_TEST & set(args):
            continue                                        # collected or helped, never run
        if any(t.rstrip("/") in ("tests", "./tests") for t in args):
            return SAID
        #: ONE PROCESS BY HAND: the four at once are the script's own (lot C, #1639; Vincent, 2026-12-06: « Oui, mais au
        #: plus 4 »). `-n N`, `-nN`, `--numprocesses[=]N` over 1, or a count the machine decides (`auto`), refused
        counts = [args[k + 1] for k, t in enumerate(args) if t in ("-n", "--numprocesses") and k + 1 < len(args)]
        counts += [m.group(1) for t in args for m in [re.fullmatch(r"(?:-n|--numprocesses=)(.+)", t)] if m]
        if any(not (c.isdigit() and int(c) <= 1) for c in counts):
            return SAID
        targets = [t for t in args if not t.startswith("-") and ("/" in t or t.endswith(".py") or "::" in t)]
        if not targets:
            return SAID                                     # no target: `testpaths`, the whole suite
    return None


def hook(stdin) -> int:
    try:
        ev = json.loads(stdin.read())
        command = (ev.get("tool_input") or {}).get("command") or ""
    except (ValueError, AttributeError):
        return 0
    why = refused(command)
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook(sys.stdin))
    print(__doc__)
