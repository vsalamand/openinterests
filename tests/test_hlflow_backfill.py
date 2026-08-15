"""LE BACKFILL DES BUCKETS TRONQUÉS — et son refus d'écrire.

Siège comex, 2026-08-15 : « ajouter un job de backfill unique sur les
708 buckets existants à partir du WAL brut, AVEC CHECKSUM, avant toute
mise en production ».

Le checksum n'est pas décoratif : réécrire un journal que d'autres
lisent est le genre de commodité qui casse en silence. Ce qui est testé
ici est donc surtout le REFUS — un backfill qui écrit toujours serait
pire que pas de backfill.
"""
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

_s = importlib.util.spec_from_file_location(
    "hlflow_backfill", REPO / "analysis" / "hlflow_backfill.py")
bf = importlib.util.module_from_spec(_s)
_s.loader.exec_module(bf)

T0 = 1_786_700_000 // 300 * 300


def _wal(d: Path, book: str, n: int):
    (d / f"hlwal_{book}.jsonl").write_text("".join(
        json.dumps({"coin": book.replace("-", ":", 1),
                    "time": (T0 + i) * 1000,      # la clé que `fold` lit
                    "px": 100.0, "sz": 1.0, "side": "B", "tid": i},
                   sort_keys=True) + "\n" for i in range(n)), encoding="utf-8")


def _buckets(d: Path, book: str, seen: int, venue: int):
    (d / f"hlflow_5m_{book}.jsonl").write_text(json.dumps(
        {"t": T0, "seen": seen, "venue_trades": venue,
         "coverage": round(seen / venue, 4), "v": 1.0}, sort_keys=True) + "\n",
        encoding="utf-8")


def test_a_truncated_bucket_is_recomputed_whole(tmp_path, capsys):
    """LE DÉFAUT RÉEL : le bucket écrit n'a vu que 5 des 9 trades que le
    WAL porte, et il n'a jamais été recalculé."""
    d = tmp_path / "data"; d.mkdir()
    _wal(d, "xyz-GOLD", 9)
    _buckets(d, "xyz-GOLD", seen=5, venue=9)
    assert bf.main(["--data", str(d), "--write"]) == 0
    row = json.loads((d / "hlflow_5m_xyz-GOLD.jsonl").read_text().strip())
    assert row["seen"] == 9 and row["coverage"] == 1.0
    assert (d / "hlflow_5m_xyz-GOLD.jsonl.bak").exists(), "l'ancien est gardé"


def test_it_REFUSES_to_write_when_the_recompute_is_worse(tmp_path, capsys):
    """LE GARDE QUI COMPTE. Si le WAL portait MOINS que le bucket déjà
    écrit, l'écraser détruirait la seule copie encore juste — et un
    backfill destructeur est pire que le défaut qu'il répare."""
    d = tmp_path / "data"; d.mkdir()
    _wal(d, "xyz-GOLD", 3)                    # WAL amputé
    _buckets(d, "xyz-GOLD", seen=9, venue=9)  # bucket complet déjà écrit
    assert bf.main(["--data", str(d), "--write"]) == 1     # sortie NON NULLE
    row = json.loads((d / "hlflow_5m_xyz-GOLD.jsonl").read_text().strip())
    assert row["seen"] == 9, "le bucket juste n'a pas été écrasé"
    assert "DÉGRADÉS" in capsys.readouterr().out


def test_dry_run_writes_nothing(tmp_path):
    """À blanc par défaut : un backfill qui s'applique sans qu'on l'ait
    demandé n'est pas un outil, c'est un accident."""
    d = tmp_path / "data"; d.mkdir()
    _wal(d, "xyz-GOLD", 9)
    _buckets(d, "xyz-GOLD", seen=5, venue=9)
    bf.main(["--data", str(d)])
    row = json.loads((d / "hlflow_5m_xyz-GOLD.jsonl").read_text().strip())
    assert row["seen"] == 5, "rien ne doit changer sans --write"


def test_the_venue_count_survives_the_recompute(tmp_path):
    """Le compte de la venue n'est PAS recalculable depuis le WAL. Le
    perdre supprimerait le dénominateur de la couverture — donc la
    mesure elle-même."""
    d = tmp_path / "data"; d.mkdir()
    _wal(d, "xyz-GOLD", 9)
    _buckets(d, "xyz-GOLD", seen=5, venue=12)
    bf.main(["--data", str(d), "--write"])
    row = json.loads((d / "hlflow_5m_xyz-GOLD.jsonl").read_text().strip())
    assert row["venue_trades"] == 12
    assert row["coverage"] == 0.75           # 9/12, pas 9/9


def test_the_checksum_changes_only_when_the_data_does(tmp_path):
    a = [{"t": 1, "seen": 3}, {"t": 2, "seen": 4}]
    assert bf.checksum(a) == bf.checksum(list(reversed(a)))   # l'ordre n'est pas la donnée
    assert bf.checksum(a) != bf.checksum([{"t": 1, "seen": 3}, {"t": 2, "seen": 5}])
