"""THE RULES OF A MESSAGE TO VINCENT, REFUSED BEFORE HE READS IT (Vincent, 2026-11-26: « Je veux que ce contrôle soit fait
pour toutes les règles établies pour le cadrage, la livraison et la qualité »). `scripts/message_rules.py` is the project's
Stop hook: a message that breaks a rule judged from its text is refused, the turn continues and the message is fixed.
The samples below are the assistant's own messages to Vincent, from the project's transcripts (an address or a link
replaced by a placeholder)."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import message_rules as M  # noqa: E402

NO_RECORD = {"marker": Path("/nonexistent/references-ran.json"), "codex": Path("/nonexistent/codex-ran.json"),
             "cwd": None, "toplevel": lambda r: None, "head": lambda r: None}


def broken(text: str, **ctx) -> list:
    return [k for k, _ in M.judge(text, {**NO_RECORD, **ctx})]


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    """Never this Mac's own loop-guard memory."""
    monkeypatch.setattr(M, "STATE", tmp_path / "state")


# ----------------------------------------------------------------------------------------------------------- dora

DORA_TABLE = """**Indicateurs de la semaine jusqu'au 26 novembre**

| Indicateur | Cette semaine | Semaine d'avant | Cible |
|---|---|---|---|
| Délai d'une modification jusqu'au code principal | médiane **1,7 h** | 58 min | moins de 1 h |
| Fréquence | 96 intégrations, 49 mises à jour du serveur Testnet | 100 et 71 | — |
| Modifications qui en corrigent une précédente | **2 %** (2 sur 96) | 0 % | bas |
| Temps de rétablissement | aucun retour en arrière | aucun | — |
| Modifications passées plus d'une fois par les tests | **57 %** (55 sur 96) | 54 % | moins de 45 % |"""


@pytest.mark.parametrize("text", [
    "Tout ce que tu as autorisé est livré et servi sur Testnet (`c2c51f18`). Il ne reste que des sujets à suivre, "
    "aucun blocage.",
    "La livraison est terminée. Tout est servi sur Testnet en **`8c343d8a`**, relu, et ce qui coûte en GitHub Actions "
    "est mesuré.",
    "Le chantier est clos dans son mandat.",
    "Mainnet est livré et ton premier trade réel s'est bien passé.",
])
def test_a_delivery_announced_without_its_five_dora_lines_is_refused(text):
    assert broken(text) == ["dora"]
    assert "délai, fréquence" in M.judge(text, NO_RECORD)[0][1]


def test_a_delivery_announced_with_its_five_dora_lines_passes():
    assert broken("Le chantier est clos : tout est livré et servi.\n\n" + DORA_TABLE) == []


@pytest.mark.parametrize("text", [
    "Ensuite je fais le ménage des copies de travail et je te confirme la clôture du chantier.",
    "Je l'installe sur le nouveau VPS dès qu'il est livré.",
    "Envoie-moi l'adresse IP dès que la machine est livrée.",
    "Le prochain lot avance ; rien n'est encore installé sur Mainnet.",
    "Le dossier est complet : la version installée sur Mainnet est qualifiée, avec le trading encore éteint.",
    "La règle demande d'écrire « Le chantier est clos » uniquement après livraison.",
    "> Le chantier est clos.",
])
def test_no_delivery_announced_nothing_asked(text):
    assert broken(text) == []


# ----------------------------------------------------------------------------------------------------- references

ASK = "La ligne de liquidation attend ta validation sur cette page : https://claude.ai/artifact/EXAMPLE"


def _marker(tmp_path, runs: dict) -> Path:
    m = tmp_path / "references-ran.json"
    m.write_text(json.dumps({"runs": runs}))
    return m


def test_a_validation_asked_without_the_references_run_is_refused():
    assert broken(ASK) == ["references"]
    assert "local_tests.py --references" in M.judge(ASK, NO_RECORD)[0][1]


def test_a_validation_asked_after_the_references_ran_on_this_head_passes(tmp_path):
    marker = _marker(tmp_path, {"/w/x": {"head": "abc", "epoch": time.time(), "pytest_exit": 0, "pages": []}})
    assert broken(ASK, cwd="/w/x", marker=marker, toplevel=lambda r: "/w/x", head=lambda r: "abc") == []


def test_a_validation_asked_after_the_head_moved_is_refused(tmp_path):
    marker = _marker(tmp_path, {"/w/x": {"head": "abc", "epoch": time.time(), "pytest_exit": 0, "pages": []}})
    why = M.judge(ASK, {**NO_RECORD, "cwd": "/w/x", "marker": marker, "toplevel": lambda r: "/w/x",
                        "head": lambda r: "def"})
    assert [k for k, _ in why] == ["references"] and "abc" in why[0][1] and "def" in why[0][1]


def test_a_run_whose_pytest_failed_does_not_count(tmp_path):
    marker = _marker(tmp_path, {"/w/x": {"head": "abc", "epoch": time.time(), "pytest_exit": 2, "pages": []}})
    assert broken(ASK, cwd="/w/x", marker=marker, toplevel=lambda r: "/w/x", head=lambda r: "abc") == ["references"]


def test_a_run_in_the_worktree_where_the_work_is_built_counts_while_it_has_not_moved(tmp_path):
    """The session sits in the main clone; the screens are built in their own worktree."""
    now = time.time()
    marker = _marker(tmp_path, {"/w/feature": {"head": "abc", "epoch": now - 3600, "pytest_exit": 0, "pages": []}})
    ctx = dict(cwd="/main", marker=marker, toplevel=lambda r: "/main", now=now)
    assert broken(ASK, head=lambda r: "abc" if r == "/w/feature" else "zzz", **ctx) == []
    assert broken(ASK, head=lambda r: "moved", **ctx) == ["references"]
    assert broken(ASK, head=lambda r: "abc" if r == "/w/feature" else "zzz", **{**ctx, "now": now + 13 * 3600}) \
        == ["references"]


@pytest.mark.parametrize("text", [
    "Le premier écran est prêt à valider : https://claude.ai/artifact/EXAMPLE",
    "Oui, voici la page à valider : https://claude.ai/artifact/EXAMPLE",
    "**Il me faut ta validation de la page à `35ad1880`.** Elle sera fusionnée quand Fable lève le gel.",
    "Pour ces trois PR, 140 captures avant et après ne montrent aucune différence. Il me faut ta validation pour "
    "réépingler les pages de référence.",
    "**Décision :** valides-tu ces écrans ? Si oui, je fige les trois références et je merge la pile du lot 2.",
    "Si tu es d'accord avec ma recommandation, écris : « Je valide les écrans sans Mainnet. »",
])
def test_every_way_of_asking_a_validation_of_screens_is_seen(text):
    assert M.asks_validation(text)


@pytest.mark.parametrize("text", [
    "Ta validation est enregistrée sur la PR #1530, à la tête `eb4c769a`.",
    "Je te présenterai alors le résultat consolidé, avec la demande de tes mots pour réépingler la page d'un actif.",
    "Je te les présente sur une page à valider, avec le reste du lot, quand la CI sera verte.",
    "J'ai aussi noté ta consigne : un écran à valider t'arrive toujours sur une page comme celle-ci.",
    "### Déjà pris en compte, rien à valider",
    "Ta décision sur les ordres à cours limité est prise en charge.",
])
def test_a_validation_recorded_to_come_or_stated_as_a_rule_is_not_asked(text):
    assert not M.asks_validation(text)


# ------------------------------------------------------------------------------------------------- recommandation

def test_a_choice_left_to_vincent_without_a_recommendation_is_refused():
    text = ("- **Non fait, à toi de trancher :** masquer « Exit rule · Stop · Target ». Ta décision du lot l'affiche "
            "délibérément, et un test la protège.")
    assert broken(text) == ["recommandation"]


def test_options_asked_as_a_question_without_a_recommendation_are_refused():
    assert broken("Deux voies : l'option A garde la page, l'option B la retire. Laquelle préfères-tu ?") \
        == ["recommandation"]


@pytest.mark.parametrize("reco", ["Je recommande l'option A, parce qu'elle garde la page.",
                                  "Approche retenue : l'option A, parce qu'elle garde la page.",
                                  "**Ma recommandation :** l'option A."])
def test_a_choice_with_its_recommendation_passes(reco):
    assert broken(f"Deux voies : l'option A garde la page, l'option B la retire. {reco} Laquelle préfères-tu ?") == []


@pytest.mark.parametrize("text", ["Dis-moi lequel c'est (Scaleway, OVH, Gandi…), et je te donne quoi modifier.",
                                  "Si tu visais une autre phrase, dis-moi laquelle.",
                                  "À toi :\n1. Touche `#1 COINA ›`, puis Reject."])
def test_a_question_of_fact_or_a_gesture_is_not_a_choice(text):
    assert broken(text) == []


# -------------------------------------------------------------------------------------------------------- commande

def test_a_command_to_paste_without_a_refused_attempt_is_refused():
    text = ("Autorisation reçue. Lance maintenant l'étape 1 :\n\n```\n! ssh root@192.0.2.1 'bash -s' < "
            "~/.cache/openinterests/mainnet-gestes/arret.sh\n```\n\nDès que je vois « OLD HOST: MAINNET STOPPED », "
            "je copie les données.")
    assert broken(text) == ["commande"]


def test_a_command_inline_to_paste_is_seen():
    assert broken("Ici, tapez `! scw init -p oi-dev` et collez la clé.") == ["commande"]


def test_a_command_to_paste_after_the_permission_check_refused_it_passes():
    text = ("Mon essai a été refusé par le contrôle des permissions : il exige tes mots dans la session qui agit. "
            "Colle ceci :\n\n```\n! gh auth refresh -h github.com -s user\n```")
    assert broken(text) == []


def test_a_shell_block_for_reading_is_not_a_command_to_paste():
    assert broken("Le script se lance ainsi :\n\n```\npython3 scripts/local_tests.py --references\n```") == []


# -------------------------------------------------------------------------------------------------------- francais

@pytest.mark.parametrize("text", [
    "Testnet now serves `9b2e300c`: all of today's fixes, including the asset page. Services are up, no incidents are "
    "open, and pages return 200.",
    "I'm waiting on the two background tasks: the CI of #1455 and the before/after load runs. I'll be notified as each "
    "one finishes.",
    "Bien reçu. The fix is underway, scoped to your words, and it will be deployed once the CI is green.",
])
def test_english_sentences_are_refused(text):
    assert broken(text) == ["francais"]


def test_quoted_labels_code_paths_quotations_and_links_are_never_english_prose():
    text = ("La ligne dit « Open interest climbs as price drops: new shorts are building. », comme sur la carte.\n\n"
            "> Follow a published strategy you can read, or adapt one to your own rules. You review the plan and "
            "confirm the trade yourself.\n\n"
            "Sources : [What Is Pump.fun and How Does It Work?](https://example.com/pump) ; le dossier est dans "
            "`openinterests-reviews/57-beta/README.md`.\n\n```\nThe test that failed before it now passes and this is "
            "a log line.\n```\n\nLe bouton « Review order » reste fermé ; le dépôt openinterests-reviews est à jour.")
    assert broken(text) == []


def test_the_english_words_vincent_named_are_refused_in_a_french_message():
    text = "Je n'ai pas copié le dossier dans le dépôt des revues, puisque le mandat exclut tout push."
    why = M.judge(text, NO_RECORD)
    assert [k for k, _ in why] == ["francais"] and "push" in why[0][1]


def test_claude_code_s_own_lines_are_not_the_assistant_s():
    assert broken("API Error: Can't reach the API server — check your internet or DNS (ENOTFOUND)") == []
    assert broken("You've hit your weekly limit · resets Nov 21 at 8pm (Europe/Paris)") == []


# ---------------------------------------------------------------------------------------------------------- fusion

def test_merging_offered_to_vincent_is_refused():
    text = "La CI est verte, mais le classifieur a refusé mon merge. C'est à toi de la merger."
    assert broken(text) == ["fusion"]


@pytest.mark.parametrize("text", [
    "Cette PR ne doit jamais être fusionnée par Vincent : je la fusionnerai moi-même après ta ratification.",
    "Rien n'est mergé par toi : je fusionne moi-même, après ta ratification.",
])
def test_the_rule_itself_said_is_not_an_offer(text):
    """Codex's review of dd4480f0: a compliant message was refused."""
    assert broken(text) == []


def test_the_agent_merging_itself_is_not_an_offer():
    assert broken("Ta ratification est notée : je la fusionne dès que sa CI est verte, puis je merge la pile.") == []


# ----------------------------------------------------------------------------------------------------------- codex

CLAIM = "**PR #1495**, fusionnée en `886e7977`, avec la CI verte. Codex n'a relevé aucun constat."


def _codex(tmp_path, *runs) -> Path:
    r = tmp_path / "codex-ran.json"
    r.write_text(json.dumps({"runs": list(runs)}))
    return r


def test_a_codex_verdict_without_a_review_obtained_is_refused(tmp_path):
    assert broken(CLAIM) == ["codex"]
    failed = _codex(tmp_path, {"exit": 3, "epoch": time.time()})
    assert broken(CLAIM, codex=failed) == ["codex"]
    old = _codex(tmp_path, {"exit": 0, "epoch": time.time() - 25 * 3600})
    assert broken(CLAIM, codex=old) == ["codex"]


def test_a_codex_verdict_after_a_review_obtained_passes(tmp_path):
    assert broken(CLAIM, codex=_codex(tmp_path, {"exit": 0, "epoch": time.time() - 3600})) == []


def test_a_codex_review_planned_is_not_a_verdict():
    assert broken("Quand la CI sera verte, la revue Codex relève peut-être un défaut ; je la lance ensuite.") == []
    assert broken("Je lance la revue Codex sur la tête finale.") == []


# ------------------------------------------------------------------------------------------------------- the hook

def _event(text=None, **kw) -> dict:
    ev = {"session_id": "s-1", "cwd": None, "stop_hook_active": False, "hook_event_name": "Stop"}
    if text is not None:
        ev["last_assistant_message"] = text
    return {**ev, **kw}


ENGLISH = "The correction is with the builder agent, and it will be merged once the CI is green."


def test_a_broken_rule_refuses_the_end_of_the_turn_with_its_reason_in_french():
    out = M.decide(_event(ENGLISH), NO_RECORD)
    assert out["decision"] == "block" and "Texte en anglais" in out["reason"] and "corrige-le" in out["reason"]


def test_a_message_that_breaks_nothing_ends_the_turn():
    assert M.decide(_event("Reçu — je lance les tests ciblés et je reviens avec le résultat."), NO_RECORD) is None


def test_the_loop_guard_warns_instead_of_refusing_the_same_rule_twice():
    assert M.decide(_event(ENGLISH), NO_RECORD)["decision"] == "block"
    again = M.decide(_event(ENGLISH, stop_hook_active=True), NO_RECORD)
    assert "decision" not in again and "pour ne pas boucler" in again["systemMessage"]


def test_the_loop_guard_still_refuses_a_rule_newly_broken_by_the_correction():
    M.decide(_event(ENGLISH), NO_RECORD)
    fixed_but_new = "La correction est confiée à l'agent. C'est à toi de la merger."
    out = M.decide(_event(fixed_but_new, stop_hook_active=True), NO_RECORD)
    assert out["decision"] == "block" and "Fusion proposée" in out["reason"] and "anglais" not in out["reason"]
    assert "pour ne pas boucler" in M.decide(_event(fixed_but_new, stop_hook_active=True), NO_RECORD)["systemMessage"]


def test_the_loop_guard_never_refuses_twice_when_its_memory_is_unreadable(monkeypatch, tmp_path):
    monkeypatch.setattr(M, "STATE", tmp_path / "missing" / "state")
    out = M.decide(_event(ENGLISH, stop_hook_active=True, session_id="other"), NO_RECORD)
    assert "systemMessage" in out and "decision" not in out


def test_a_message_fixed_clears_the_memory():
    M.decide(_event(ENGLISH), NO_RECORD)
    assert M._state("s-1").exists()
    assert M.decide(_event("Corrigé, en français."), NO_RECORD) is None and not M._state("s-1").exists()


def _transcript(tmp_path, *entries) -> Path:
    t = tmp_path / "t.jsonl"
    t.write_text("\n".join(json.dumps(e) for e in entries) + "\n")
    return t


def _assistant(*blocks) -> dict:
    return {"type": "assistant", "isSidechain": False, "message": {"role": "assistant", "content": list(blocks)}}


def test_without_its_text_in_the_event_the_last_message_is_read_from_the_transcript(tmp_path):
    t = _transcript(tmp_path,
                    {"type": "user", "message": {"role": "user", "content": "Où en est le chantier ?"}},
                    _assistant({"type": "text", "text": "Je regarde."}, {"type": "tool_use", "name": "Bash"}),
                    {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}},
                    _assistant({"type": "text", "text": "Le chantier est clos."}))
    assert M.last_message(str(t)) == "Le chantier est clos."
    out = M.decide(_event(transcript_path=str(t)), NO_RECORD)
    assert out["decision"] == "block" and "Indicateurs de livraison" in out["reason"]


def _run(stdin: str, tmp_path, **env) -> subprocess.CompletedProcess:
    e = dict(os.environ, OI_MESSAGE_RULES_STATE=str(tmp_path / "state"),
             OI_REFERENCES_MARKER=str(tmp_path / "none.json"), OI_CODEX_RECORD=str(tmp_path / "none.json"), **env)
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "message_rules.py"), "hook"], input=stdin,
                          capture_output=True, text=True, env=e, timeout=20)


def test_the_hook_prints_one_json_refusal_and_exits_zero(tmp_path):
    got = _run(json.dumps(_event(ENGLISH)), tmp_path)
    assert got.returncode == 0 and json.loads(got.stdout)["decision"] == "block"


def test_the_hook_reads_a_real_transcript_line_by_line(tmp_path):
    t = _transcript(tmp_path, _assistant({"type": "text", "text": "Tout est en ordre, rien à signaler."}))
    got = _run(json.dumps({"session_id": "x", "transcript_path": str(t), "stop_hook_active": False}), tmp_path)
    assert got.returncode == 0 and got.stdout == ""


@pytest.mark.parametrize("stdin", ["not json", json.dumps({"transcript_path": "/nonexistent/t.jsonl"})])
def test_the_hook_fails_open_and_says_the_check_did_not_run(tmp_path, stdin):
    got = _run(stdin, tmp_path)
    assert got.returncode == 0 and "non exécuté" in json.loads(got.stdout)["systemMessage"]


def test_the_hook_can_be_turned_off_for_a_session(tmp_path):
    got = _run(json.dumps(_event(ENGLISH)), tmp_path, OI_MESSAGE_RULES="off")
    assert got.returncode == 0 and got.stdout == ""


def test_the_hook_s_check_mode_judges_a_file(tmp_path):
    f = tmp_path / "m.txt"
    f.write_text(ENGLISH)
    assert M.main(["check", str(f)]) == 1
    f.write_text("Reçu, je m'en occupe.")
    assert M.main(["check", str(f)]) == 0


def test_the_project_runs_it_at_the_end_of_every_turn_beside_its_other_hooks():
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]
    stop = [h["command"] for e in hooks["Stop"] for h in e["hooks"] if h["type"] == "command"]
    assert any("scripts/message_rules.py\" hook" in c and c.endswith("|| true") for c in stop)
    assert any("session_rules.py" in h["command"] for e in hooks["SessionStart"] for h in e["hooks"])
    bash = [h["command"] for e in hooks["PreToolUse"] if e.get("matcher") == "Bash" for h in e["hooks"]]
    assert any("local_tests_guard.py" in c for c in bash) and any("command_rules.py" in c for c in bash)
    assert any(e.get("matcher") == "Artifact" for e in hooks["PreToolUse"])


def test_a_long_message_is_judged_well_under_a_second():
    text = ("Le chantier avance : les écrans sont relus à 400 et 1 280 px, la CI tourne. " * 400) + ASK
    t0 = time.perf_counter()
    M.judge(text, NO_RECORD)
    assert time.perf_counter() - t0 < 1.0


def test_a_conforming_message_prints_nothing(capsys):
    assert M.hook(io.StringIO(json.dumps(_event("Reçu.")))) == 0 and capsys.readouterr().out == ""
