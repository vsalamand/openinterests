"""Le contrôle d'effet du déploiement — le garde du garde.

CE FICHIER EXISTE PARCE QUE LE GATE QA A BLOQUÉ SA PROPRE LIVRAISON.
Le premier contrôle demandait « est-ce que data/hlflow_health.json
existe ? » — or le handler SIGTERM du daemon SORTANT écrit exactement ce
fichier en partant. À partir du deuxième déploiement il est donc toujours
là, toujours frais, écrit par le processus qui vient de MOURIR : un
nouveau daemon écrivant zéro octet serait passé à chaque fois. Le
contrôle construit pour attraper la demi-heure à zéro octet l'aurait
masquée.
"""
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "hlflow_effect", REPO / "deploy" / "hlflow_effect.py")
eff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eff)

T = 1_786_650_000


def test_the_outgoing_daemons_farewell_note_is_not_proof_of_life():
    """LE CONSTAT DU GATE, en une assertion. Sans elle, tout déploiement
    ultérieur est vert par construction."""
    ok, why = eff.verdict({"at": T + 1, "stopped": "SIGTERM",
                           "dropped": {}}, T)
    assert ok is False
    assert "farewell" in why or "SIGTERM" in why


def test_a_record_written_before_the_restart_is_stale():
    ok, why = eff.verdict({"at": T - 30, "frames": 900}, T)
    assert ok is False and "BEFORE" in why


def test_a_record_from_this_daemon_passes():
    ok, why = eff.verdict({"at": T + 5, "frames": 68, "uptime_s": 30}, T)
    assert ok is True and str(T + 5) in why


def test_no_record_at_all_fails():
    ok, why = eff.verdict(None, T)
    assert ok is False and "never signed on" in why


def test_a_corrupt_timestamp_fails_rather_than_raising():
    """Un vérificateur qui plante cesse de répondre, et le shell lit ce
    silence comme un code de sortie qu'il n'a pas voulu dire."""
    for bad in ({"at": None}, {"at": "hier"}, {}):
        ok, _ = eff.verdict(bad, T)
        assert ok is False, bad


def test_an_unreadable_file_reads_as_no_record(tmp_path):
    p = tmp_path / "health.json"
    p.write_text("{ pas du json", encoding="utf-8")
    assert eff.read_health(p) is None
    assert eff.read_health(tmp_path / "absent.json") is None


def test_the_exit_code_is_what_the_shell_gates_on(tmp_path, monkeypatch):
    """CONSTAT DU GATE QA : la version précédente finissait par
    `assert "!!" in ... or True` — une assertion qui ne peut JAMAIS
    échouer. Le test serait resté vert même si tout le message
    disparaissait. C'est le motif « vert par absence » que le gate
    existe pour attraper, dans le fichier de test du garde lui-même."""
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"at": T + 5, "frames": 1}), encoding="utf-8")
    monkeypatch.setattr(eff, "read_health", lambda p=None: json.loads(
        good.read_text()))
    assert eff.main([str(T)]) == 0

    farewell = {"at": T + 5, "stopped": "SIGTERM"}
    monkeypatch.setattr(eff, "read_health", lambda p=None: farewell)
    assert eff.main([str(T)]) == 1


def test_the_reason_is_always_printed_whichever_way_it_goes(capsys,
                                                            monkeypatch):
    monkeypatch.setattr(eff, "read_health", lambda p=None: None)
    eff.main([str(T)])
    assert "!!" in capsys.readouterr().out
    monkeypatch.setattr(eff, "read_health",
                        lambda p=None: {"at": T + 1})
    eff.main([str(T)])
    assert "OK:" in capsys.readouterr().out


def test_the_deploy_script_gates_on_the_effect_not_only_on_active():
    """CONSTAT [Q3] DU GATE : la branche d'échec n'était qu'un `echo`,
    seul `is-active` conditionnait l'exit 1 — donc un daemon actif et
    muet laissait le job VERT, et personne ne relit un job vert."""
    sh = (REPO / "deploy" / "restart-hlflow.sh").read_text(encoding="utf-8")
    assert "hlflow_effect.py" in sh
    assert 'if [ "$EFFECT" != "1" ]; then' in sh
    # et l'exit doit être dans la branche, pas seulement un message
    after = sh.split('if [ "$EFFECT" != "1" ]; then', 1)[1]
    assert "exit 1" in after.split("fi", 1)[0]


def test_the_daemon_signs_its_start_so_silence_is_not_death(tmp_path,
                                                            monkeypatch):
    """Sans signature au démarrage, le fichier de santé n'apparaît qu'au
    premier frame : un marché légitimement calme (week-end, session RWA
    fermée) devient indiscernable d'un daemon qui n'a jamais connecté.

    CONSTAT [Q5] DU GATE : la version précédente cherchait la chaîne
    `'"subscribed": len(coins)'` dans le SOURCE. Elle serait restée verte
    si la ligne existait derrière une condition jamais vraie — la forme
    exacte que ce fichier existe pour attraper. On fait tourner le
    daemon sur une socket qui ne livre AUCUN frame, et on lit le
    fichier de santé.
    """
    import asyncio
    import importlib.util as ilu
    spec = ilu.spec_from_file_location("hlflow_ws",
                                       REPO / "deploy" / "hlflow_ws.py")
    wsmod = ilu.module_from_spec(spec)
    spec.loader.exec_module(wsmod)
    monkeypatch.setattr(wsmod, "REPO", tmp_path)
    monkeypatch.setattr(wsmod, "BACKOFF_S", (0,))

    class _Silent:
        """Une socket qui connecte, accepte l'abonnement, et se tait."""

        def __init__(self):
            self.sent = []

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        async def send(self, frame):
            self.sent.append(frame)

        def __aiter__(self):
            async def gen():
                if False:                      # aucun frame, jamais
                    yield ""
            return gen()

    sock = _Silent()
    calls = []

    def connect(_url):
        calls.append(1)
        if len(calls) > 1:
            # La deuxième tentative arrête la boucle proprement : le
            # daemon a connecté, s'est abonné et n'a rien reçu.
            raise StopAsyncIteration
        return sock

    asyncio.run(wsmod.run(["xyz:GOLD"], connect, out=lambda *_a: None))
    assert sock.sent, "le daemon doit s'abonner avant de se taire"
    health = json.loads(
        (tmp_path / "data" / "hlflow_health.json").read_text(encoding="utf-8"))
    assert health.get("subscribed") == 1, (
        "un daemon connecté et muet doit être discernable d'un daemon mort")


def test_the_deploy_distinguishes_a_broken_checker_from_a_silent_daemon():
    """CONSTAT [Q3] DU GATE QA : si le vérificateur plante (ImportError,
    venv cassé), la version précédente affichait « the daemon is ACTIVE
    and has produced nothing » — une panne du CONTRÔLE déguisée en défaut
    du CONTRÔLÉ. Trois issues, pas deux."""
    sh = (REPO / "deploy" / "restart-hlflow.sh").read_text(encoding="utf-8")
    assert 'EFFECT=x' in sh
    assert "the effect CHECKER itself did not run" in sh
    # et les deux branches sortent en 1 : bloquer est juste dans les deux
    # cas, c'est le DIAGNOSTIC qui devait différer.
    for marker in ('if [ "$EFFECT" = "x" ]; then',
                   'if [ "$EFFECT" != "1" ]; then'):
        # `\nfi`, pas `fi` : couper sur « fi » attrape le « fi » de
        # « fix the checker first » et le test échoue pour une raison qui
        # n'a rien à voir avec ce qu'il mesure.
        assert "exit 1" in sh.split(marker, 1)[1].split("\nfi", 1)[0]


def test_the_deploy_checks_out_everything_the_installer_uses():
    """CONSTAT [Q6] DU GATE QA : restart-hlflow.sh prend 4 fichiers puis
    source hlflow-install.sh, qui pourrait un jour en référencer un 5e —
    absent du checkout, donc pris sur `main`, donc silencieusement
    périmé. Ce test échoue le jour où ça arrive."""
    sh = (REPO / "deploy" / "restart-hlflow.sh").read_text(encoding="utf-8")
    inst = (REPO / "deploy" / "hlflow-install.sh").read_text(encoding="utf-8")
    checked = sh.split("git checkout --quiet FETCH_HEAD --", 1)[1] \
                .split("||", 1)[0]
    for path in ("deploy/hlflow_ws.py", "deploy/hlflow.service"):
        if path.split("/")[-1] in inst:
            assert path in checked, f"{path} used by the installer, not fetched"
    # hlflow_effect.py est lancé par restart-hlflow lui-même : il doit
    # voyager avec, sinon le contrôle tourne dans sa version de `main`.
    assert "hlflow_effect.py" in checked, \
        "the effect checker must be fetched with the code it verifies"


def test_every_channel_that_touches_the_shared_tree_takes_the_lock():
    """TROUVÉ AU PREMIER TIR DU CANAL QA (2026-08-13) :

        error: cannot lock ref 'refs/remotes/origin/<branche>':
               is at 033c5f2 but expected 3625acc

    La sonde précédente tournait encore et tenait la ref pendant que le
    gate la refetchait. Tous les canaux de marqueur partagent UN seul
    ~/openinterests, et chacun avait été écrit comme s'il était seul.

    `-w` et non `-n` : une revue qui attend son tour est correcte, une
    revue SAUTÉE rendrait 0 sans avoir rien jugé — un feu vert
    imaginaire, exactement ce que le gate existe pour empêcher.
    """
    for name in ("run-qa.sh", "restart-hlflow.sh"):
        sh = (REPO / "deploy" / name).read_text(encoding="utf-8")
        assert "/tmp/oi-tree.lock" in sh, name
        assert "flock -w" in sh, f"{name} must WAIT for the tree, not skip"
        assert "flock -n 8" not in sh, name
    # CONSTAT [Q5/Q6] DU GATE : le message de commit nommait TROIS
    # canaux partageant l'arbre, la boucle n'en couvrait que deux. La
    # sonde ne prend pas le verrou parce qu'elle ne touche plus l'arbre
    # du tout — et c'est ÇA qu'il faut verrouiller, sinon la prochaine
    # sonde qui refait un checkout rouvre la course sans que rien ne le
    # dise.
    probe = (REPO / "deploy" / ".probe").read_text(encoding="utf-8")
    touches_tree = any(k in probe for k in ("git checkout", "git fetch",
                                            "git reset"))
    assert not touches_tree or "/tmp/oi-tree.lock" in probe, (
        "deploy/.probe touche l'arbre partagé sans prendre le verrou")


def test_the_aggregator_cron_line_survived_the_move_to_the_installer():
    """CONSTAT [Q4] DU GATE : le bloc qui portait HLAGG_LINE — le
    correctif `env`/flock lui-même — a été RETIRÉ de run-daily.sh et
    déplacé dans l'installeur. Si l'installeur ne la réinstallait pas, le
    correctif ne survivrait que par la crontab déjà posée sur la box :
    une machine reconstruite repartirait sans, et rien ne le dirait."""
    inst = (REPO / "deploy" / "hlflow-install.sh").read_text(encoding="utf-8")
    assert "HLAGG_LINE=" in inst
    line = [ln for ln in inst.splitlines() if ln.startswith("HLAGG_LINE=")][0]
    # flock exec DIRECTEMENT : un VAR=x inline devient le nom du programme
    # et chaque tir meurt dans cron.log en ayant l'air installé.
    assert "flock -n /tmp/oi-hlagg.lock env PYTHONPATH=src" in line
    assert "flock -n /tmp/oi-hlpos.lock env PYTHONPATH=src" in line
    assert "crontab" in inst, "l'installeur doit POSER la ligne, pas la définir"
    daily = (REPO / "deploy" / "run-daily.sh").read_text(encoding="utf-8")
    assert "hlflow-install.sh" in daily, "et le runner doit la sourcer"


def test_the_positioning_counters_survive_the_daily_reset():
    """CONSTAT [Q6] : `data/hlpos_state.json` n'est pas couvert par
    `data/hlpos_*.jsonl` — un `.json` sans `l`. Traçable par git, donc
    effaçable par le `reset --hard` quotidien : `fail_*`, `alerts` et
    `alerts_at` repartiraient de zéro chaque matin et le seuil de deux
    échecs consécutifs ne serait jamais franchi."""
    import subprocess
    r = subprocess.run(["git", "check-ignore", "-q", "data/hlpos_state.json"],
                       cwd=REPO)
    assert r.returncode == 0, "l'état du cron de positioning doit être gitignoré"
    for name in ("run-daily.sh", "run-eventcheck.sh", "run-intraday.sh"):
        sh = (REPO / "deploy" / name).read_text(encoding="utf-8")
        keep = sh.split("DATA_KEEP=", 1)[1][:600]
        assert "data/hlpos_state.json" in keep, name


def test_the_two_runners_that_were_left_behind_now_journal_their_skips():
    """CONSTAT [Q3/Q6] : les trois runners partagent le motif
    verrou-flock-skip, et un seul avait reçu le correctif. `exit 0` sur
    un saut rend le cron VERT sans qu'aucun run ait eu lieu — c'est ce
    qui a rendu la panne des 12-14 août invisible. Les deux autres
    restaient capables de rejouer le même incident muet."""
    for name in ("run-daily.sh", "run-eventcheck.sh", "run-intraday.sh"):
        sh = (REPO / "deploy" / name).read_text(encoding="utf-8")
        block = sh.split("if ! flock -w 120 9; then", 1)[1].split("fi", 1)[0]
        # Les commentaires CITENT `exit 0` pour dire pourquoi il est
        # parti : on juge le code, pas la prose.
        code = "\n".join(ln for ln in block.splitlines()
                         if not ln.lstrip().startswith("#"))
        assert "exit 0" not in code, f"{name}: un saut ne doit pas rendre 0"
        assert "exit 75" in code, name
        assert "daily_skips.log" in code, f"{name}: le saut doit laisser une trace"
        # et le journal doit survivre au reset de CE runner
        keep = sh.split("DATA_KEEP=", 1)[1][:700]
        assert "data/daily_skips.log" in keep, name
        assert "data/hlpos_*.jsonl" in keep, (
            f"{name}: l'archive positioning est irrattrapable — Hyperliquid "
            "ne sert aucun historique")
