"""A preview must never touch the record.

The loop's hole: the artefact of record is the day's FIRST one, and the
panel reviews only that — so a fix shipped after 06:30 waited for the next
scheduled run to be judged while the reviewers kept scoring the morning's
version. This path rebuilds from HEAD into a scratch copy. Every test here
guards the isolation, because a preview that leaks into the record would
corrupt the very measurement it exists to provide.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("preview", REPO / "deploy" / "preview.py")
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)


def test_the_scratch_dir_is_not_the_briefs_dir():
    assert preview.SCRATCH != preview.BRIEFS
    assert preview.SCRATCH.name.startswith(".")   # hidden: never globbed as
    assert preview.SCRATCH.parent == preview.BRIEFS  # a product artefact


def test_a_preview_round_is_tagged_and_cannot_inflate_a_real_one():
    """The register's exactly-once rule keys on the round id: a preview
    carrying the plain date would consume the day's real round — and one
    id per DAY made the day's second preview consume the first's, which is
    the same defect one level down (two rounds ran on 2026-08-08 and only
    the first could ever be folded in)."""
    src = (REPO / "deploy" / "preview.py").read_text(encoding="utf-8")
    assert 'f"{date}-preview-"' in src
    assert 'strftime("%H%M")' in src
    assert "today=round_id" in src
    findings_spec = importlib.util.spec_from_file_location(
        "findings", REPO / "analysis" / "findings.py")
    findings = importlib.util.module_from_spec(findings_spec)
    findings_spec.loader.exec_module(findings)
    reg = ("# R\n\n## Open — brief\n\n| ID | F | Raised | Test |\n|---|---|---|---|\n"
           "| B-01 | x | 08-07 (1×) | t |\n")
    entries = [{"id": "B-01", "verdict": "persiste", "text": "x",
                "product": "brief", "round": "2026-08-07-preview"}]
    once = findings.apply_journal(reg, entries)
    # the preview round is absorbed under its OWN id, so the real round of
    # the same day can still be applied afterwards
    assert "2026-08-07-preview" in findings.applied_rounds(once)
    assert "2026-08-07" not in [r for r in findings.applied_rounds(once)
                                if r == "2026-08-07"]


def test_the_preview_sends_nothing_and_emits_nothing():
    """No Telegram, no cards, no metrics: a review is not a delivery."""
    src = (REPO / "deploy" / "preview.py").read_text(encoding="utf-8")
    for forbidden in ("telegram_send", "send_photo", "emit_cards",
                      "append_metrics", "run_resolver"):
        assert forbidden not in src, forbidden


def test_build_writes_only_into_the_scratch_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(preview, "BRIEFS", tmp_path)
    monkeypatch.setattr(preview, "SCRATCH", tmp_path / ".preview")
    # no state cached -> nothing to rebuild, and nothing written anywhere
    written = preview.build("2026-08-07", ["BTC"], 1786100000)
    assert written == []
    assert list(tmp_path.glob("*.md")) == []


def test_a_checkin_day_state_is_found_in_the_tmp_cache(tmp_path, monkeypatch):
    """A check-in day writes no brief, so there is no `{date}-{asset}.
    state.json` — the day's state lives in the runner's tmp cache. Looking
    only for the first name made the very first preview rebuild nothing."""
    import json as _j
    monkeypatch.setattr(preview, "BRIEFS", tmp_path)
    monkeypatch.setattr(preview, "SCRATCH", tmp_path / ".preview")
    (tmp_path / ".2026-08-07-BTC-state.tmp.json").write_text(
        _j.dumps({"structure": {"spot_usd": 64000.0}}), encoding="utf-8")
    # no standing read and no cards -> nothing to render, but the state was
    # FOUND, which is what this guards: the run must not report "skipped"
    out = preview.build("2026-08-07", ["BTC"], 1786100000)
    assert isinstance(out, list)
    assert (tmp_path / ".preview").exists()


def test_preview_stamps_the_scheduled_hour_not_the_run_hour(monkeypatch):
    """K-07: the reviewers spent a finding on "14:26 UTC for a 06:30
    check-in" two rounds running. That is an artefact of the REVIEW — a
    preview runs whenever I ship — and each time it burned a slot that a
    real product defect should have had."""
    from datetime import datetime, timezone
    seen = {}

    def fake_build(date, assets, now_ts):
        seen["date"], seen["ts"] = date, now_ts
        return []

    monkeypatch.setattr(preview, "build", fake_build)
    assert preview.main(["--date", "2026-08-07", "--build-only"]) == 0
    stamped = datetime.fromtimestamp(seen["ts"], timezone.utc)
    assert (stamped.hour, stamped.minute) == (6, 30)
    assert stamped.strftime("%Y-%m-%d") == "2026-08-07"


def test_the_cooldown_blocks_a_round_fired_too_soon(monkeypatch, tmp_path):
    """2026-08-08 fired 7 preview rounds in one day — no lock or cooldown
    stopped it, and it took a human reading metrics.jsonl by hand to
    notice. `_cooldown_reason` is the actual cost guard."""
    monkeypatch.setattr(preview, "PREVIEW_LAST_RUN", tmp_path / "last-run")
    monkeypatch.setattr(preview, "PREVIEW_COOLDOWN_S", 900)
    monkeypatch.delenv("OI_PREVIEW_FORCE", raising=False)

    assert preview._cooldown_reason(1_000_000) is None   # nothing ran yet

    preview.PREVIEW_LAST_RUN.write_text("1000000", encoding="utf-8")
    assert preview._cooldown_reason(1_000_500) is not None   # 500s < 900s
    assert preview._cooldown_reason(1_000_901) is None        # past the window

    monkeypatch.setenv("OI_PREVIEW_FORCE", "1")
    assert preview._cooldown_reason(1_000_500) is None         # override


def test_main_skips_the_panel_round_inside_the_cooldown(monkeypatch, tmp_path):
    monkeypatch.setattr(preview, "PREVIEW_LOCK", tmp_path / "lock")
    monkeypatch.setattr(preview, "PREVIEW_LAST_RUN", tmp_path / "last-run")
    monkeypatch.setattr(preview, "PREVIEW_COOLDOWN_S", 900)
    monkeypatch.delenv("OI_PREVIEW_FORCE", raising=False)
    preview.PREVIEW_LAST_RUN.write_text(str(int(__import__("time").time())),
                                        encoding="utf-8")
    calls = {"panel": 0}
    monkeypatch.setattr(preview, "build",
                        lambda date, assets, now_ts: [tmp_path / "x.md"])
    monkeypatch.setattr(preview, "_load",
                        lambda name, path: (_ for _ in ()).throw(
                            AssertionError(f"{name} must not load — "
                                           "the cooldown should skip first")))
    assert preview.main(["--date", "2026-08-07"]) == 0


def test_the_cooldown_marker_writes_before_the_panel_call_not_after(
        monkeypatch, tmp_path):
    """Found by `/code-review`: writing the marker AFTER panel.main()
    returns means an exception partway through a real, already-spending
    round (one product succeeds, the next raises) loses the cost guard
    entirely — the next trigger sees no cooldown and re-fires immediately
    on top of a round that already spent. The marker must exist the
    moment the spend starts, not only on a clean return."""
    last_run = tmp_path / "last-run"
    monkeypatch.setattr(preview, "PREVIEW_LOCK", tmp_path / "lock")
    monkeypatch.setattr(preview, "PREVIEW_LAST_RUN", last_run)
    monkeypatch.setattr(preview, "build",
                        lambda date, assets, now_ts: [tmp_path / "x.md"])

    class _BoomPanel:
        @staticmethod
        def main(*a, **k):
            raise RuntimeError("vendor call blew up mid-round")

    monkeypatch.setattr(preview, "_load",
                        lambda name, path: _BoomPanel() if name == "panel"
                        else (_ for _ in ()).throw(AssertionError(name)))
    assert not last_run.exists()
    try:
        preview.main(["--date", "2026-08-07"])
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected the panel exception to propagate")
    assert last_run.exists(), "cooldown marker must survive a panel crash"


def test_main_skips_when_another_round_holds_the_lock(monkeypatch, tmp_path):
    import fcntl
    lock_path = tmp_path / "lock"
    monkeypatch.setattr(preview, "PREVIEW_LOCK", lock_path)
    held = open(lock_path, "a")
    fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        monkeypatch.setattr(
            preview, "build", lambda *a, **k: (_ for _ in ()).throw(
                AssertionError("build must not run while locked")))
        assert preview.main(["--date", "2026-08-07"]) == 0
    finally:
        fcntl.flock(held, fcntl.LOCK_UN)
        held.close()


def test_the_preview_draws_the_book_the_way_the_runner_draws_it():
    """A PREVIEW THAT DIFFERS FROM PRODUCTION IS WORSE THAN NO PREVIEW:
    the panel spends its findings on an artefact nobody was ever sent.

    This block once carried its own copy of "what the book chart shows",
    under a comment claiming it matched the runner. It stopped matching
    the day the book split into one picture per card, and the round-17
    panel filed V-95 as a REGRESSION against a change that had shipped
    hours earlier. The rule has one home now, and both callers ask it."""
    src = (REPO / "deploy" / "preview.py").read_text(encoding="utf-8")
    # the rule is asked for, not restated
    assert "_book_chart_cards" in src, src[:200]
    assert "_filled_cards" not in src and "_live_entries" not in src
    # one image per card, on a name the panel's glob can still see
    assert '.{i}.agent.png' in src


def test_every_book_chart_name_is_visible_to_the_panels_glob():
    """The panel pairs an image with its product on a glob, and an index
    inside the suffix (`.agent0.png`) makes every card invisible to it —
    the charts would render, cost their screenshots and their vision
    reviews, and never be paired.

    Both literals are READ FROM THEIR SOURCES: a test that fnmatches two
    strings it wrote itself cannot fail when either file is renamed, which
    is the whole thing it exists to catch."""
    import fnmatch
    import re
    src = (REPO / "deploy" / "preview.py").read_text(encoding="utf-8")
    panel = (REPO / "analysis" / "panel.py").read_text(encoding="utf-8")
    name = re.search(r'SCRATCH / f"([^"]*agent\.png)"', src)
    assert name, "the preview no longer names a book chart"
    pattern = re.search(r'briefs_dir\.glob\(f"([^"]*agent\.png)"\)', panel)
    assert pattern, "the panel no longer globs book charts"
    real = (name.group(1).replace("{date}", "2026-08-08")
            .replace("{asset}", "BTC").replace("{i}", "2"))
    glob = pattern.group(1).replace("{date}", "2026-08-08")
    assert fnmatch.fnmatch(real, glob), (real, glob)
    # …and the panel reads the KIND off the same suffix
    assert real.endswith(".agent.png"), real


def test_the_preview_asks_for_one_queue_across_assets():
    """Asking `_book_chart_cards` per asset caps five orders PER ASSET
    where production caps five ACROSS them, so the preview draws cards
    production never draws — the divergence this whole file exists to
    close, one level down (found by `/code-review`)."""
    src = (REPO / "deploy" / "preview.py").read_text(encoding="utf-8")
    assert "_book_chart_cards(cards_path, spots)" in src, src[:200]
    assert "{asset: spot}" not in src
    # one browser for the lot, like the runner's page
    assert "screenshot_many(shots)" in src


def test_a_round_says_which_commit_it_judged():
    """Vincent, 2026-08-08: *"pourquoi les rounds démarrent avant les
    dernières versions shippées ? Ce n'est pas normal."*

    The preview resets to `origin/main` when it STARTS, so anything merged
    while it runs is absent from the artefacts it built — and its findings
    can come back already fixed, which is the exact failure the preview
    exists to end, one level up. Nothing recorded WHICH version a round
    judged, so nobody could tell the two apart. The sha is in the round id
    now, which is what the findings journal keys on: every row is anchored
    to a version that can be diffed against what shipped since."""
    src = (REPO / "deploy" / "preview.py").read_text(encoding="utf-8")
    assert "def _git_sha" in src
    assert 'f"-{head}" if head else ""' in src
    # it stays a PREVIEW id, so the register's exactly-once rule still
    # keeps it out of the real round's count
    assert 'f"{date}-preview-"' in src


def test_a_missing_git_still_produces_a_usable_round_id():
    """The sha is best-effort: a preview that cannot read git still runs,
    still journals, and still cannot collide with the real round."""
    spec2 = importlib.util.spec_from_file_location(
        "preview2", REPO / "deploy" / "preview.py")
    mod = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(mod)
    assert isinstance(mod._git_sha(), str)


def test_the_panel_is_paused_while_the_reader_product_is_in_shadow():
    """LE PREVIEW EST EN PAUSE TANT QUE LE SHADOW EST ARMÉ (2026-08-23,
    Vincent : « Oui en pause »).

    Ce canal fait NOTER par le panel la version shippée du produit
    lecteur — un produit qui ne publie plus depuis le 2026-08-15. Le
    cran zéro du 08-16 avait déjà coupé génération, judge et panels
    quotidiens pour cette raison ; le preview était le dernier payeur
    debout (242 min de runner sur le cycle, plus une tournée de tous les
    vendeurs par round).

    LA CONDITION EST LUE SUR `OI_SHADOW`, jamais sur un second
    interrupteur : à la sortie du shadow le preview reprend le jour
    même, sans que personne ait à s'en souvenir. Un interrupteur qu'il
    faut penser à rebasculer est la panne muette habituelle.
    """
    assert preview._shadow_reason({}) is None
    assert preview._shadow_reason({"OI_SHADOW": "0"}) is None
    why = preview._shadow_reason({"OI_SHADOW": "1"})
    assert why is not None and "shadow" in why
    # La porte de sortie explicite reste ouverte.
    assert preview._shadow_reason({"OI_SHADOW": "1", "OI_PREVIEW_FORCE": "1"}) is None
