#!/usr/bin/env python3
"""Extract the useful lines from an oversized GitHub Actions API response.

The MCP actions_list response for even a single workflow run is ~100k+ chars
(embedded repo/actor objects) and overflows the session context. The harness
saves it to a file — point this script at that file and get the 5 lines that
matter.

Usage: python3 scripts/dev/gh_run_status.py <saved-tool-result-file> [n]
"""
import json
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__.strip())
        return 2
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    data = json.load(open(sys.argv[1]))
    runs = data.get("workflow_runs") or []
    if not runs:
        print("no workflow runs in file")
        return 1
    for r in runs[:n]:
        print(f"{r['id']}  {r.get('status', '?'):<11} {str(r.get('conclusion')):<9} "
              f"{r.get('head_sha', '')[:7]}  {r.get('created_at', '')}  {r.get('name', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
