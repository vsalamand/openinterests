#!/usr/bin/env python3
"""Classify an immutable PR diff. CI and the merge gate run this file from the PR's main base."""
import argparse
import re
import subprocess
import sys

SHARE_IMAGE = b"web/landing/assets/share.png"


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
    for metadata, path in zip(entries[::2], entries[1::2]):
        old_mode, new_mode, _, _, status = metadata.split()
        if path != SHARE_IMAGE or (old_mode, new_mode, status) != (b":100644", b"100644", b"M"):
            return "full", f"outside pilot: {path!r} ({status.decode()})"
    if len(entries) != 2:
        return "full", "expected a single modified share image"
    return "targeted", "public landing share image only"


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
