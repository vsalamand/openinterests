#!/usr/bin/env python3
"""Classify an immutable PR diff. CI and the merge gate run this file from the PR's main base."""
import argparse
import re
import subprocess
import sys

SHARE_IMAGE = b"web/landing/assets/share.png"
ASSET_PAGE = b"src/openinterests/app/asset_page.py"
LANDING = b"web/landing/index.html"
ASSET_DESCRIPTION = re.compile(
    rb"^ \.lp \.cdsc\{white-space:normal(?:;overflow-wrap:(?:normal|anywhere|break-word))?\}\n", re.M
)
LANDING_NAV = re.compile(rb'(<a href="#how">)([A-Za-z][A-Za-z ,.!?\'-]{0,30})(</a>)')


def presentation(path, source):
    """Mask only the permitted tokens. All remaining bytes must match."""
    if path == ASSET_PAGE:
        rest, count = ASSET_DESCRIPTION.subn(b" .lp .cdsc{white-space:normal}\n", source)
        if count == 1:
            return rest
    if path == LANDING:
        labels = [match[2] for match in LANDING_NAV.finditer(source)]
        if len(labels) == 2 and labels[0] == labels[1] and b"--" not in labels[0]:
            return LANDING_NAV.sub(rb"\1\3", source)
    return None


def classify(repo, base, head):
    if not all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (base, head)):
        return "full", "unreadable base or head"
    git = ["git", "-C", repo]
    try:
        subprocess.run([*git, "merge-base", "--is-ancestor", base, head], capture_output=True, check=True)
        diff = subprocess.check_output(
            [*git, "diff", "--raw", "--no-renames", "--no-abbrev", "-z", base, head, "--"], stderr=subprocess.PIPE
        )
    except (OSError, subprocess.CalledProcessError):
        return "full", "diff unreadable or head behind base"
    entries = diff.split(b"\0")[:-1]
    if len(entries) != 2:
        return "full", "expected a single modified path"
    metadata, path = entries
    old_mode, new_mode, old_blob, new_blob, status = metadata.split()
    if (old_mode, new_mode, status) != (b":100644", b"100644", b"M"):
        return "full", f"outside pilot: {path!r} ({status.decode()})"
    if path == SHARE_IMAGE:
        return "targeted", "public landing share image only"
    if path in (ASSET_PAGE, LANDING):
        try:
            before, after = (presentation(path, subprocess.check_output(
                [*git, "cat-file", "blob", oid.decode()], stderr=subprocess.PIPE)) for oid in (old_blob, new_blob))
        except (OSError, subprocess.CalledProcessError):
            return "full", "presentation unreadable"
        if before is not None and before == after:
            return "targeted", f"isolated presentation: {path.decode()}"
    return "full", f"outside pilot: {path!r}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("base")
    parser.add_argument("head")
    args = parser.parse_args()
    lane, reason = classify(args.repo, args.base, args.head)
    print(f"delivery base={args.base} head={args.head} lane={lane} reason={reason}", file=sys.stderr)
    print(lane)


if __name__ == "__main__":
    main()
