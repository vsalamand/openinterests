"""Automated review panel — vendor selection and consolidation (no network)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

#: legacy fixtures are dated; state their day instead of the wall clock
FIXTURE_DAY = "2026-08-01"
REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("panel", REPO / "analysis" / "panel.py")
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)


@pytest.fixture(autouse=True)
def _a_clean_meter(tmp_path, monkeypatch):
    """`USAGE` is a module global: a fake poster in one test metered, and
    the next `panel.main()` journalled those tokens as its own. The journal
    PATH is redirected suite-wide in `conftest.py` — through the
    environment, because two modules import this file by two routes and
    hold two module objects."""
    panel.USAGE.clear()
    yield
    panel.USAGE.clear()


def test_single_vendor_runs_three_personas():
    calls = []

    def fake_reviewers(env):
        return [("claude", lambda p, b: calls.append((p, b)) or f"review of {b[:10]}")]

    md = panel.run_panel("BRIEF BODY", {"ANTHROPIC_API_KEY": "x"},
                         reviewers_fn=fake_reviewers)
    assert len(calls) == 3                      # persona diversity stands in
    assert "claude · auditeur data" in md
    assert "claude · trader payant" in md
    assert "claude · éditeur produit" in md


def test_multi_vendor_sends_the_same_hybrid_prompt_to_each():
    seen = {}

    def fake_reviewers(env):
        return [("claude", lambda p, b: seen.setdefault("claude", p) or "ok"),
                ("chatgpt", lambda p, b: seen.setdefault("chatgpt", p) or "ok"),
                ("grok", lambda p, b: seen.setdefault("grok", p) or "ok")]

    md = panel.run_panel("BRIEF", {}, reviewers_fn=fake_reviewers)
    assert set(seen) == {"claude", "chatgpt", "grok"}
    assert len(set(seen.values())) == 1         # identical ask, model diversity
    assert "## claude" in md and "## grok" in md


def test_one_vendor_failure_never_kills_the_panel():
    def fake_reviewers(env):
        return [("claude", lambda p, b: "fine"),
                ("grok", lambda p, b: (_ for _ in ()).throw(RuntimeError("boom")))]

    md = panel.run_panel("BRIEF", {}, reviewers_fn=fake_reviewers)
    assert "fine" in md
    assert "review failed: RuntimeError" in md


def test_reviewers_claude_model_order_is_selectable(monkeypatch):
    """Cost arbitration 2026-08-10 (Vincent, mirroring the chart-vision
    Sonnet-first call): the daily panel's Claude voice tries Sonnet
    before Fable by default; comex/research consult rounds and the 10x
    pass ask for FRONTIER_ANTHROPIC_MODELS (Fable first) explicitly."""
    assert panel.ANTHROPIC_MODELS == ("claude-sonnet-5", "claude-fable-5")
    assert panel.FRONTIER_ANTHROPIC_MODELS == ("claude-fable-5",
                                               "claude-sonnet-5")
    seen = {}

    def fake_call(p, b, *, models=()):
        seen["models"] = models
        return "ok"

    monkeypatch.setattr(panel, "_anthropic_call", fake_call)
    default_voice = panel.reviewers({"ANTHROPIC_API_KEY": "a"})[0]
    default_voice[1]("prompt", "brief")
    assert seen["models"] == panel.ANTHROPIC_MODELS
    frontier_voice = panel.reviewers(
        {"ANTHROPIC_API_KEY": "a"}, models=panel.FRONTIER_ANTHROPIC_MODELS)[0]
    frontier_voice[1]("prompt", "brief")
    assert seen["models"] == panel.FRONTIER_ANTHROPIC_MODELS


def test_tenx_uses_frontier_models_when_reviewers_fn_is_the_default(
        tmp_path, monkeypatch):
    seen = {}

    def fake_reviewers(env, *, models=()):
        seen["models"] = models
        return [("claude", lambda p, b: "idea")]

    monkeypatch.setattr(panel, "reviewers", fake_reviewers)
    (tmp_path / "2026-08-10-BTC.md").write_text("brief", encoding="utf-8")
    panel.main(["--tenx"], env={"ANTHROPIC_API_KEY": "a"},
              briefs_dir=tmp_path, today="2026-08-10")
    assert seen["models"] == panel.FRONTIER_ANTHROPIC_MODELS


def test_reviewers_from_env_keys():
    assert [l for l, _ in panel.reviewers({"ANTHROPIC_API_KEY": "a"})] == ["claude"]
    # ChatGPT is opt-in (cut 2026-08-02: valid key, no API credits) — the
    # key alone no longer enables it.
    labels = [l for l, _ in panel.reviewers(
        {"ANTHROPIC_API_KEY": "a", "OPENAI_API_KEY": "o", "XAI_API_KEY": "x"})]
    assert labels == ["claude", "grok"]
    labels = [l for l, _ in panel.reviewers(
        {"ANTHROPIC_API_KEY": "a", "OPENAI_API_KEY": "o", "OI_PANEL_CHATGPT": "1",
         "XAI_API_KEY": "x", "GEMINI_API_KEY": "g"})]
    assert labels == ["claude", "chatgpt", "gemini", "grok"]
    assert panel.reviewers({}) == []


def test_main_reports_missing_brief(tmp_path, capsys):
    rc = panel.main(["--assets", "BTC"],
                    env={"ANTHROPIC_API_KEY": "x"},
                    briefs_dir=tmp_path,
                    reviewers_fn=lambda env: [("claude", lambda p, b: "ok")],
                    today=FIXTURE_DAY)
    out = capsys.readouterr().out
    assert rc == 0 and "(no brief found)" in out
    (tmp_path / "2026-08-01-BTC.md").write_text("# Brief", encoding="utf-8")
    panel.main(["--assets", "BTC"],
               env={"ANTHROPIC_API_KEY": "x"},
               briefs_dir=tmp_path,
               reviewers_fn=lambda env: [("claude", lambda p, b: "solid")],
               today=FIXTURE_DAY)
    out = capsys.readouterr().out
    assert "2026-08-01-BTC.md" in out and "solid" in out


def test_delta_mode_and_panel_files_never_reviewed(tmp_path, capsys):
    (tmp_path / "2026-08-01-BTC.md").write_text("# Brief v2", encoding="utf-8")
    (tmp_path / "2026-07-31-panel-BTC.md").write_text("OLD PANEL FINDINGS",
                                                      encoding="utf-8")
    seen = {}

    def fake_reviewers(env):
        return [("claude",
                 lambda p, b: (seen.setdefault("brief", b), "better")[1])]

    panel.main(["--assets", "BTC"],
               env={"ANTHROPIC_API_KEY": "x"},
               briefs_dir=tmp_path, reviewers_fn=fake_reviewers,
               today=FIXTURE_DAY)
    out = capsys.readouterr().out
    # The BRIEF (not the old panel file) was reviewed, with the previous
    # panel included as delta context.
    assert seen["brief"].startswith("# Brief v2")
    assert "OLD PANEL FINDINGS" in seen["brief"]
    assert "delta vs 2026-07-31-panel-BTC.md" in out
    # Today's result persisted for the NEXT round's delta (dated on the RUN
    # date, not the brief's date — they coincide, the panel is today-only).
    assert (tmp_path / f"{FIXTURE_DAY}-panel-BTC.md").read_text(
        encoding="utf-8").strip().endswith("better")


def test_vendors_flag_filters_and_never_persists(tmp_path, capsys):
    (tmp_path / "2026-08-01-BTC.md").write_text("# Brief", encoding="utf-8")

    def fake_reviewers(env):
        return [("claude", lambda p, b: "claude ok"),
                ("grok", lambda p, b: "grok ok")]

    panel.main(["--assets", "BTC", "--vendors", "grok"],
               env={},
               briefs_dir=tmp_path, reviewers_fn=fake_reviewers,
               today=FIXTURE_DAY)
    out = capsys.readouterr().out
    assert "grok ok" in out and "claude ok" not in out
    # Diagnostic runs must not overwrite the day's panel file.
    assert not list(tmp_path.glob("*-panel-*"))


def test_products_scope_and_tactical_context(tmp_path, capsys):
    (tmp_path / "2026-08-02-BTC.md").write_text("# Swing Brief", encoding="utf-8")
    (tmp_path / "2026-08-02-BTC-tactical.md").write_text("# Tactical Brief",
                                                         encoding="utf-8")
    seen = []

    def fake_reviewers(env):
        return [("claude", lambda p, b: seen.append((p, b)) or "ok")]

    panel.main(["--assets", "BTC"],
               env={"ANTHROPIC_API_KEY": "x"},
               briefs_dir=tmp_path, reviewers_fn=fake_reviewers,
               today="2026-08-02")
    out = capsys.readouterr().out
    # Both products reviewed, each against its own context.
    swing_prompts = [p for p, b in seen if b.startswith("# Swing")]
    tact_prompts = [p for p, b in seen if b.startswith("# Tactical")]
    assert swing_prompts and tact_prompts
    assert all("SWING" in p for p in swing_prompts)
    assert all("DAY TRADE" in p and "bougie 4h" in p for p in tact_prompts)
    assert "# BTC · swing" in out and "# BTC · tactical" in out
    # Separate delta chains persisted (under the run date).
    assert (tmp_path / "2026-08-02-panel-BTC.md").exists()
    assert (tmp_path / "2026-08-02-panel-BTC-tactical.md").exists()


def test_products_flag_scopes_the_run(tmp_path, capsys):
    (tmp_path / "2026-08-02-BTC.md").write_text("# Swing Brief", encoding="utf-8")
    (tmp_path / "2026-08-02-BTC-tactical.md").write_text("# Tactical Brief",
                                                         encoding="utf-8")
    seen = []

    def fake_reviewers(env):
        return [("claude", lambda p, b: seen.append(b) or "ok")]

    panel.main(["--assets", "BTC", "--products", "tactical"],
               env={},
               briefs_dir=tmp_path, reviewers_fn=fake_reviewers,
               today="2026-08-02")
    assert seen and all(b.startswith("# Tactical") for b in seen)
    # Only the tactical delta file is written by a tactical-scoped run.
    assert not (tmp_path / "2026-08-02-panel-BTC.md").exists()
    assert (tmp_path / "2026-08-02-panel-BTC-tactical.md").exists()


def test_tactical_delta_never_reads_swing_panels(tmp_path):
    (tmp_path / "2026-08-02-BTC-tactical.md").write_text("# Tactical v2",
                                                         encoding="utf-8")
    (tmp_path / "2026-08-01-panel-BTC.md").write_text("SWING FINDINGS",
                                                      encoding="utf-8")
    (tmp_path / "2026-08-01-panel-BTC-tactical.md").write_text("TACTICAL FINDINGS",
                                                               encoding="utf-8")
    seen = {}

    def fake_reviewers(env):
        return [("claude", lambda p, b: (seen.setdefault("brief", b), "ok")[1])]

    panel.main(["--assets", "BTC", "--products", "tactical"],
               env={},
               briefs_dir=tmp_path, reviewers_fn=fake_reviewers,
               today="2026-08-02")
    assert "TACTICAL FINDINGS" in seen["brief"]
    assert "SWING FINDINGS" not in seen["brief"]


def test_chart_review_rides_the_panel_when_png_exists(tmp_path, capsys):
    """Reader ask 2026-08-05: the text reviewers never SAW the chart PNG.
    A '## chart' vision section joins the panel when the day's image exists
    — and stays out of diagnostic (--vendors) runs."""
    (tmp_path / "2026-08-02-BTC.md").write_text("# Swing Brief", encoding="utf-8")
    (tmp_path / "2026-08-02-BTC.png").write_bytes(b"\x89PNG fake")

    def fake_reviewers(env):
        return [("claude", lambda p, b: "ok")]

    calls = []
    panel.main(["--assets", "BTC", "--products", "swing"],
               env={"ANTHROPIC_API_KEY": "x"}, briefs_dir=tmp_path,
               reviewers_fn=fake_reviewers,
               chart_review_fn=lambda png, **k: calls.append(png) or "lisible 4/5",
               today="2026-08-02")
    out = capsys.readouterr().out
    assert "## chart" in out and "lisible 4/5" in out
    assert calls and calls[0].name == "2026-08-02-BTC.png"

    # No PNG -> no chart section, no call.
    (tmp_path / "2026-08-02-BTC.png").unlink()
    calls.clear()
    panel.main(["--assets", "BTC", "--products", "swing"],
               env={"ANTHROPIC_API_KEY": "x"}, briefs_dir=tmp_path,
               reviewers_fn=fake_reviewers,
               chart_review_fn=lambda png, **k: calls.append(png) or "x",
               today="2026-08-02")
    assert calls == []


# --- Vision fallback across vendors (2026-08-06) ---------------------------
def test_the_register_reaches_the_vision_reviewers_too(tmp_path):
    """V-66 fixed the TEXT channel and missed the one that produced the
    bug: the chart reviewers filed the dropped stop label twice as NEW
    because they were handed no register at all."""
    from analysis.panel import chart_review
    png = tmp_path / "plan.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n fake")
    seen = {}

    class _Block:
        type, text = "text", "4/5"

    class _Resp:
        content, stop_reason = [_Block()], "end_turn"

    class _Client:
        class messages:
            @staticmethod
            def create(**kw):
                # The prompt+register live in a CACHED system block since
                # 2026-08-10 (the image used to come first, so the shared
                # prompt never cache-hit); only the image varies per call.
                seen["prompt"] = kw["system"][0]["text"]
                seen["cache"] = kw["system"][0].get("cache_control")
                return _Resp()

    chart_review(png, client=_Client(), env={},
                 findings="| V-65 | stop label dropped | reverted |")
    assert "V-65" in seen["prompt"] and "REGRESSION" in seen["prompt"].upper()
    assert seen["cache"] == {"type": "ephemeral"}


def test_a_vision_review_truncated_by_another_vendor_says_so_too(tmp_path):
    """The V-67 notice landed on the Anthropic branch only — and the other
    branch is the one that runs when Anthropic is out of credit."""
    from analysis.panel import chart_review
    png = tmp_path / "plan.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n fake")

    class _Dead:
        class messages:
            @staticmethod
            def create(**kw):
                raise RuntimeError("credit balance is too low")

    def poster(url, body, headers=None):
        assert body["max_completion_tokens"] >= 6000, body
        return {"choices": [{"finish_reason": "length",
                             "message": {"content": "1. **Ecart** — la"}}]}

    out = chart_review(png, client=_Dead(), env={"GEMINI_API_KEY": "k"},
                       poster=poster, findings="")
    assert "TRUNCATED" in out and "were lost" in out


def test_a_truncated_chart_review_says_so(tmp_path):
    """Round 11: two vision reviews stopped mid-sentence at the 2000-token
    cap — no score, no REGISTRE block, and no error. The findings below
    the cut were simply lost, and a truncated review reads exactly like a
    complete one that happened to find fewer things."""
    from analysis.panel import chart_review
    png = tmp_path / "plan.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n fake")

    class _Block:
        type, text = "text", "1. **Ecart au standard** — la ligne LONG est"

    class _Cut:
        content, stop_reason = [_Block()], "max_tokens"

    class _Client:
        class messages:
            @staticmethod
            def create(**kw):
                assert kw["max_tokens"] >= 6000, kw["max_tokens"]
                return _Cut()

    out = chart_review(png, client=_Client(), env={})
    assert "TRUNCATED" in out and "were lost" in out


def test_chart_review_falls_back_to_another_vendor_when_anthropic_is_dead(tmp_path):
    """An exhausted Anthropic balance used to take the whole visual half of
    the audit down, with two other vendor keys sitting right there."""
    from analysis.panel import chart_review
    png = tmp_path / "plan.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n fake")

    class _Dead:
        class messages:
            @staticmethod
            def create(**kw):
                raise RuntimeError("credit balance is too low")

    seen = {}

    def poster(url, body, headers=None):
        seen["url"] = url
        seen["model"] = body["model"]
        assert body["messages"][0]["content"][0]["image_url"]["url"].startswith(
            "data:image/png;base64,")
        return {"choices": [{"message": {"content": "lisible 4/5"}}]}

    out = chart_review(png, client=_Dead(), env={"GEMINI_API_KEY": "k"},
                       poster=poster)
    assert "lisible 4/5" in out
    assert "gemini:" in out
    assert "generativelanguage" in seen["url"]
    # the operator must learn WHY the primary died, and that it is billing
    assert "anthropic vision unavailable" in out and "credits" in out


def test_chart_review_reports_billing_when_every_vendor_is_out(tmp_path):
    from analysis.panel import chart_review
    png = tmp_path / "plan.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n fake")

    class _Dead:
        class messages:
            @staticmethod
            def create(**kw):
                raise RuntimeError("insufficient quota")

    def poster(url, body, headers=None):
        raise RuntimeError("insufficient quota")

    out = chart_review(png, client=_Dead(), env={"XAI_API_KEY": "k"},
                       poster=poster, findings="")
    # The charts are a PANEL now, so a dead vendor reports itself where its
    # review would have been instead of collapsing the whole pass — but the
    # operator still learns it is BILLING, on every one of them.
    assert "review failed" in out and "recharge the console" in out
    assert "anthropic vision unavailable" in out


def test_every_vision_vendor_reviews_the_chart_not_just_the_first(tmp_path):
    """Vincent, 2026-08-07: *"pourquoi sur le chart Grok ne tourne pas ?
    c'est souvent lui qui donne les feedbacks traders et lecteurs les plus
    pertinents"*. Every TEXT product got every voice; the charts got the
    first one that answered, so the trader's eye never saw a chart as long
    as Fable worked."""
    from analysis.panel import chart_review
    png = tmp_path / "plan.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n fake")
    seen = []

    class _Block:
        type, text = "text", "fable dit 4/5"

    class _Resp:
        content, stop_reason = [_Block()], "end_turn"

    class _Client:
        class messages:
            @staticmethod
            def create(**kw):
                seen.append("anthropic")
                return _Resp()

    def poster(url, body, headers=None):
        seen.append(url)
        return {"choices": [{"message": {"content": "grok dit 3/5"}}]}

    out = chart_review(png, client=_Client(), findings="",
                       env={"XAI_API_KEY": "k", "GEMINI_API_KEY": "g"},
                       poster=poster)
    assert "fable dit 4/5" in out and "grok dit 3/5" in out
    assert sum("x.ai" in s for s in seen) == 1
    assert sum("generativelanguage" in s for s in seen) == 1
    # one Anthropic call: two models of ONE provider are one voice
    assert seen.count("anthropic") == 1


def test_chart_review_skips_anthropic_without_a_key(tmp_path):
    from analysis.panel import chart_review
    png = tmp_path / "plan.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n fake")
    out = chart_review(png, env={"GEMINI_API_KEY": "k"},
                       poster=lambda u, b, headers=None: {
                           "choices": [{"message": {"content": "ok 5/5"}}]})
    assert "ok 5/5" in out and "unavailable" not in out


# --- The trading-agent product gets its own review lens (2026-08-06) -------
def test_agent_product_is_reviewed_by_every_vendor_with_its_own_lens(tmp_path):
    """It had no instrument at all: the brief has three voices and a vision
    pass, the agent book had zero — and what is not measured drifts."""
    from analysis import panel
    (tmp_path / f"{FIXTURE_DAY}-agent.md").write_text(
        "<b>Trading agent</b>\n\nBTC\nIN POSITION\n▲ LONG 64,900 · swing",
        encoding="utf-8")
    (tmp_path / f"{FIXTURE_DAY}-BTC.md").write_text("swing brief",
                                                    encoding="utf-8")
    seen = {}

    def fake_reviewers(env):
        def one(prompt, brief):
            seen.setdefault("prompts", []).append(prompt)
            seen.setdefault("briefs", []).append(brief)
            return "hiérarchie claire 4/5"
        return [("claude", one), ("gemini", one), ("grok", one)]

    rc = panel.main(["--products", "agent", "--assets", "BTC,ETH"],
                    env={"ANTHROPIC_API_KEY": "x"}, briefs_dir=tmp_path,
                    reviewers_fn=fake_reviewers,
                    chart_review_fn=lambda png: "unused",
                    today=FIXTURE_DAY)
    assert rc == 0
    # one book, THREE voices (Vincent 2026-08-06), and one review per book
    # — never one per asset
    assert len(seen["prompts"]) == 3
    # Events/state split (2026-08-07): the lens judges an EVENT
    # notification, and must say the book lives on the dashboard —
    # the stale book lens produced a unanimous fake 1/5 (2026-08-10).
    assert "NOTIFICATION D'ÉVÉNEMENT" in seen["prompts"][0]
    assert "DASHBOARD" in seen["prompts"][0]
    # the agent lens is the WHOLE prompt — no brief-review boilerplate
    assert "COPYWRITING" not in seen["prompts"][0]
    assert "BUGS DONNÉES" not in seen["prompts"][0]
    assert "IN POSITION" in seen["briefs"][0]
    # and it never reviews the swing brief under the agent lens
    assert "swing brief" not in seen["briefs"][0]
    # the panel file carries the RUN date, not the artefact's
    assert (tmp_path / f"{FIXTURE_DAY}-panel-agent.md").exists()


def test_agent_file_is_never_picked_up_as_a_swing_brief(tmp_path):
    from analysis.panel import latest_brief
    (tmp_path / "2026-08-06-agent.md").write_text("book", encoding="utf-8")
    assert latest_brief(tmp_path, "BTC", product="swing") is None
    assert latest_brief(tmp_path, "BTC", product="agent").name.endswith("-agent.md")


def test_no_product_is_reviewed_when_nothing_was_produced_today(tmp_path):
    """2026-08-07: a panel round fired on a check-in day and re-reviewed
    YESTERDAY's artefacts — a wasted round and a delta chain polluted with
    findings about something the reader had already moved past."""
    from analysis import panel
    (tmp_path / "2020-01-01-agent.md").write_text("old book", encoding="utf-8")
    (tmp_path / "2020-01-01-BTC-checkin.md").write_text("old check", encoding="utf-8")
    # the SWING brief matters too: restricting the guard to derived products
    # reopened this hole the moment the runner's glob was removed
    (tmp_path / "2020-01-01-BTC.md").write_text("old brief", encoding="utf-8")
    calls = []

    def fake_reviewers(env):
        return [("claude", lambda p, b: calls.append(b) or "x")]

    rc = panel.main(["--products", "swing,agent,checkin", "--assets", "BTC"],
                    env={"ANTHROPIC_API_KEY": "x"}, briefs_dir=tmp_path,
                    reviewers_fn=fake_reviewers, chart_review_fn=lambda p: "",
                    today=FIXTURE_DAY)
    assert rc == 0
    assert calls == []
    assert not list(tmp_path.glob("*-panel-*.md"))


def test_date_flag_reviews_an_older_day(tmp_path, capsys):
    """The today-only guard is right for the automated rounds, but a manual
    round must still be able to review yesterday's artefact on purpose."""
    from analysis import panel
    (tmp_path / "2026-08-02-BTC.md").write_text("# old brief", encoding="utf-8")
    calls = []
    panel.main(["--assets", "BTC", "--products", "swing",
                "--date", "2026-08-02"],
               env={"ANTHROPIC_API_KEY": "x"}, briefs_dir=tmp_path,
               reviewers_fn=lambda e: [("claude", lambda p, b:
                                        calls.append(b) or "ok")],
               chart_review_fn=lambda p: "", today=FIXTURE_DAY)
    assert calls and calls[0].startswith("# old brief")


def test_checkin_has_its_own_lens(tmp_path):
    """Vincent 2026-08-07: "le check-in aussi doit être évalué par le
    panel" — it is the artefact the reader gets five days a week."""
    from analysis import panel
    (tmp_path / f"{FIXTURE_DAY}-BTC-checkin.md").write_text(
        "Swing Check · BTC\nStatus: Bias intact", encoding="utf-8")
    seen = []

    def fake_reviewers(env):
        def one(prompt, brief):
            seen.append((prompt, brief))
            return "clair 4/5"
        return [("claude", one), ("gemini", one), ("grok", one)]

    rc = panel.main(["--products", "checkin", "--assets", "BTC"],
                    env={"ANTHROPIC_API_KEY": "x"}, briefs_dir=tmp_path,
                    reviewers_fn=fake_reviewers, chart_review_fn=lambda p: "",
                    today=FIXTURE_DAY)
    assert rc == 0
    assert len(seen) == 3                       # three voices, like the rest
    assert "ALERTE de continuité" in seen[0][0]  # its own lens, not the brief's
    # The lens states the ARBITRATED shape, or the reviewers file the
    # removed furniture as missing every round (2026-08-07).
    assert "le plus PROCHE" in seen[0][0]
    assert "Status: Bias intact" in seen[0][1]
    assert (tmp_path / f"{FIXTURE_DAY}-panel-BTC-checkin.md").exists()


# --- The findings register feeds back into the review (2026-08-07) ---------
def test_open_findings_are_fed_back_so_a_repeat_is_a_regression(tmp_path):
    """Fable's verdict: "trois panels, corrections identiques, zéro
    appliquée". The register is the instrument; it only works if the
    reviewers SEE the rows and can name a repeat by its ID.

    The CLOSED rows travel too, newest first. Feeding the open ones alone
    left the loop blind exactly where it hurts: the open list is empty
    once everything has a verdict, so a reviewer has no ID to cite and a
    reappearance comes back labelled `NEW` — which is how a fix that BROKE
    something was filed twice as a new finding instead of once as a
    regression (2026-08-07).
    """
    reg = tmp_path / "PANEL-FINDINGS.md"
    reg.write_text(
        "# Panel findings\n\n"
        "## Open — brief\n\n| B-01 | IV cited for a later event |\n\n"
        "## Fixed\n\n| ID | Finding |\n|---|---|\n"
        "| A-03 | live price missing | #126 |\n"
        "| A-99 | the newest one | #200 |\n",
        encoding="utf-8")
    text = panel.open_findings(reg)
    assert "B-01" in text
    assert "## Open — brief" in text        # WHICH product the row belongs to
    assert "A-03" in text and "A-99" in text
    assert text.index("A-99") < text.index("A-03")   # newest first
    assert "regression" in text                      # and what to do with them

    seen = {}
    panel.run_panel("BRIEF BODY", {"ANTHROPIC_API_KEY": "x"},
                    reviewers_fn=lambda e: [
                        ("claude", lambda p, b: seen.setdefault("b", b) or "ok")],
                    findings=text)
    assert "B-01" in seen["b"]
    assert "REGRESSION" in seen["b"]   # the instruction rides with it


def test_the_register_exists_and_every_open_row_names_its_test():
    """A fix with no test is a fix with a re-offence date — the register's
    own rule, asserted so it cannot rot into a wish list."""
    from pathlib import Path as _P
    reg = (_P(__file__).resolve().parent.parent / "docs"
           / "PANEL-FINDINGS.md").read_text(encoding="utf-8")
    section, total = None, 0
    for line in reg.splitlines():
        if line.startswith("## "):
            section = line
        if not line.startswith("| ") or line.startswith("| ID") \
                or set(line) <= set("| -:"):
            continue
        total += 1
        cells = [c.strip() for c in line.strip("|").split("|")]
        if section and section.startswith("## Open"):
            assert len(cells) == 4 and cells[3], line
    # No floor on the OPEN count — closing findings is the point, and an
    # earlier version of this test failed the day the list got short.
    assert total >= 10, total
    assert "## Fixed" in reg


def test_every_reviewer_is_asked_for_the_machine_readable_block():
    """The register updates itself only if the block is always requested —
    on every lens, including the vision pass."""
    seen = []
    panel.run_panel("BODY", {}, reviewers_fn=lambda e: [
        ("claude", lambda p, b: seen.append(p) or "ok"),
        ("grok", lambda p, b: seen.append(p) or "ok")], findings="")
    assert seen and all("REGISTRE:" in p for p in seen)
    src = (REPO / "analysis" / "panel.py").read_text(encoding="utf-8")
    assert "CHART_PROMPT + which + REGISTRE" in src   # the vision call too


def test_the_agent_charts_reach_the_vision_review(tmp_path, capsys):
    """The book is ONE message carrying one chart PER ASSET, named
    "{date}-{ASSET}.agent.png". `path.with_suffix('.png')` looked for
    "{date}-agent.png" — which never existed, so the charts went unreviewed
    from the day they shipped.

    They ride the DASHBOARD since the split (2026-08-07): the book's
    picture is state, it ships with the state, and it exists on the day the
    dashboard goes out. Left on the `agent` product its glob would be empty
    six days a week — reviewed by nobody, and green.
    """
    (tmp_path / f"{FIXTURE_DAY}-dashboard.md").write_text("d", encoding="utf-8")
    (tmp_path / f"{FIXTURE_DAY}-BTC.agent.png").write_bytes(b"\x89PNG")
    (tmp_path / f"{FIXTURE_DAY}-ETH.agent.png").write_bytes(b"\x89PNG")
    calls = []
    panel.main(["--products", "dashboard", "--assets", "BTC,ETH"],
               env={"ANTHROPIC_API_KEY": "x"}, briefs_dir=tmp_path,
               reviewers_fn=lambda e: [("claude", lambda p, b: "ok")],
               chart_review_fn=lambda png, **k: calls.append((png.name, k.get('kind'))) or "3/5",
               today=FIXTURE_DAY)
    out = capsys.readouterr().out
    assert sorted(n for n, _ in calls) == [f"{FIXTURE_DAY}-BTC.agent.png",
                                          f"{FIXTURE_DAY}-ETH.agent.png"], calls
    # and each image says WHICH product it is: the lens describes both, and
    # one reviewer of three judged the brief charts against the AGENT
    # standard every time — its two lowest scores were entirely that
    assert {k for _, k in calls} == {"agent"}, calls
    assert "## chart · BTC" in out and "## chart · ETH" in out


def test_the_panel_meters_its_own_tokens_and_journals_them(tmp_path):
    """COÛTS said "hors panels (non instrumentés)" for a week and the
    reviewers filed it every round — the panels are the unmeasured half of
    a 50$/month cap. Every vendor call meters, text and vision alike, and
    the round writes ONE row into the journal the budget line reads."""
    import json
    panel.USAGE.clear()

    def fake_poster(url, body, headers=None, timeout=None):
        return {"choices": [{"message": {"content": "review"},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 1200, "completion_tokens": 300}}

    txt = panel._openai_compat_call("SYS", "BRIEF", url="u", key="k",
                                    model="grok-4", poster=fake_poster)
    assert txt == "review"
    assert panel.USAGE == [{"vendor": "text", "model": "grok-4",
                            "in": 1200, "out": 300}]
    mp = tmp_path / "metrics.jsonl"
    row = panel.journal_usage(round_id="2026-08-08", path=mp)
    assert row["product"] == "panel" and row["calls"] == 1
    assert row["tokens_in"] == 1200 and row["tokens_out"] == 300
    # NEVER a dollar figure: this repo has no rate card for the review
    # vendors, and an invented one lands on the line whose whole job is to
    # say whether we are under the cap.
    assert "cost_usd" not in row
    assert json.loads(mp.read_text(encoding="utf-8").strip())["product"] == "panel"
    panel.USAGE.clear()


def test_a_round_that_called_nobody_journals_nothing(tmp_path):
    """An empty row would read as a panel that ran and cost nothing."""
    panel.USAGE.clear()
    mp = tmp_path / "metrics.jsonl"
    assert panel.journal_usage(round_id="2026-08-08", path=mp) is None
    assert not mp.exists()


def test_the_meter_is_drained_per_round(tmp_path):
    """The tokens belong to the round that spent them. Left in place they
    would ride the next round too — and a process running two rounds would
    count the first one's twice."""
    panel._meter("text", "grok-4", 100, 10)
    first = panel.journal_usage(round_id="r1", path=tmp_path / "m.jsonl")
    assert first["tokens_in"] == 100
    assert panel.journal_usage(round_id="r2", path=tmp_path / "m.jsonl") is None
    panel._meter("text", "grok-4", 5, 1)
    second = panel.journal_usage(round_id="r3", path=tmp_path / "m.jsonl")
    assert second["tokens_in"] == 5      # not 105


def test_a_preview_meters_under_its_own_round_id(tmp_path):
    """A preview spends real tokens against the same cap, so it counts —
    and it carries its own round id, so its spend stays distinguishable
    from the scheduled round of the same day."""
    src = (REPO / "deploy" / "preview.py").read_text(encoding="utf-8")
    assert "round_id=round_id" in src
    panel._meter("text", "grok-4", 7, 2)
    mp = tmp_path / "m.jsonl"
    row = panel.journal_usage(round_id="2026-08-08-preview-1423", path=mp)
    assert row["round"] == "2026-08-08-preview-1423"
    assert "round_id" in panel.main.__code__.co_varnames


def test_the_tenx_pass_asks_one_idea_per_voice_per_product(tmp_path):
    """The weekly 10x lens (Vincent, 2026-08-08). The defect lenses
    converge on zero — this one asks the OTHER question, and its output is
    an IDEAS file for the round-2 queue, never a registre block: ideas are
    not defects, and folding them into the register would put them in
    front of reviewers as things to re-file."""
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    (briefs / "2026-08-06-BTC.md").write_text("le brief", encoding="utf-8")
    (briefs / "2026-08-08-BTC-checkin.md").write_text("le check",
                                                      encoding="utf-8")
    (briefs / "2026-08-07-dashboard.md").write_text("le dash",
                                                    encoding="utf-8")
    seen = []
    voices = [("claude", lambda p, b: seen.append(("claude", p, b))
               or "idée A"),
              ("grok", lambda p, b: seen.append(("grok", p, b)) or "idée B")]
    out = panel.run_tenx(briefs, {"ANTHROPIC_API_KEY": "x"},
                         reviewers_fn=lambda env: voices,
                         date="2026-08-08")
    assert out == briefs / "2026-08-08-tenx.md"
    text = out.read_text(encoding="utf-8")
    # every voice asked on every product, latest artefact of each
    assert len(seen) == 6
    assert {v for v, _, _ in seen} == {"claude", "grok"}
    assert {b for _, _, b in seen} == {"le brief", "le check", "le dash"}
    # the question is the 10x one, role-cast per product, and it forbids
    # the defect list the other lenses already produce
    for _, prompt, _ in seen:
        assert "10x PLUS PRÉCIEUX" in prompt
        assert "NE LISTE AUCUN défaut" in prompt
        assert "round 2" in prompt
    # no registre machinery: the file is a queue, not a register feed
    assert "REGISTRE" not in text
    assert "idée A" in text and "idée B" in text


def test_the_tenx_pass_survives_a_missing_artefact_and_a_dead_voice(tmp_path):
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    (briefs / "2026-08-06-BTC.md").write_text("le brief", encoding="utf-8")

    def boom(p, b):
        raise RuntimeError("quota")
    out = panel.run_tenx(briefs, {}, reviewers_fn=lambda env: [
        ("gemini", boom), ("claude", lambda p, b: "idée")],
        date="2026-08-08")
    text = out.read_text(encoding="utf-8")
    assert "(failed: RuntimeError" in text     # one voice, not the pass
    assert "idée" in text                      # the other still answered
    assert "(no artefact)" in text             # checkin/dashboard absent
