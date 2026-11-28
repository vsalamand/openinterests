"""`deploy/mainnet-swap.sh`, the agent's swap of Mainnet's served release under a GO in force (Vincent, 2026-11-28):
it starts only when the GO names the release served, rewrites the GO's `commit` field alone, keeps trading closed when
Mainnet is no longer served, and exits 0 only when the replace and the check both succeeded."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SWAP = ROOT / "deploy" / "mainnet-swap.sh"
TEXT = SWAP.read_text(encoding="utf-8")


def test_the_script_parses():
    assert subprocess.run(["bash", "-n", str(SWAP)]).returncode == 0


def test_it_refuses_anything_but_a_full_sha():
    out = subprocess.run(["bash", str(SWAP), "1184537c"], capture_output=True, text=True)
    assert out.returncode == 1 and "40-hex" in out.stdout


def test_nothing_is_done_unless_the_go_names_the_release_served():
    first_removal = TEXT.index('rm -f "$METC/trading.env"')
    guard = TEXT.index('d.get("commit") == sys.argv[2]')
    copies = TEXT.index('cmp -s "$METC/trading.env" "$METC/trading.$TS.env"')
    assert guard < copies < first_removal
    assert 'd.get("network") == "mainnet"' in TEXT


def test_only_the_go_s_commit_field_is_written():
    writes = re.findall(r'd\["(\w+)"\]\s*=', TEXT)
    assert writes == ["commit"]
    assert 'json.load(open(src)); d["commit"] = commit' in TEXT  # from the copy taken before closing, nothing else


def test_trading_stays_closed_when_mainnet_is_no_longer_served():
    branch = TEXT[TEXT.index('if [ "$rc" = 3 ]'):TEXT.index("SERVED=$(basename")]
    assert "exit 3" in branch and "reopen" not in branch


def test_success_needs_the_replace_and_the_check():
    assert '[ "$rc" = 0 ] && [ "$crc" = 0 ] && echo "DONE' in TEXT and TEXT.rstrip().endswith("exit 5")
