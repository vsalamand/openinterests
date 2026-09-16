"""Le script d'installation du runner auto-hébergé.

Il ne peut pas tourner ici (il veut sudo, systemd et une machine de
production), donc ce qui est asséré est ce qui a RÉELLEMENT cassé : les
trois constats du gate QA du 2026-08-23, plus la syntaxe. Un script
d'installation qu'on ne peut lancer qu'une fois, sur la seule machine qui
compte, mérite au moins que ses pièges connus soient épinglés.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = (REPO / "deploy" / "setup-runner.sh").read_text(encoding="utf-8")


def test_the_script_parses():
    """`bash -n` : une faute de frappe dans un script qui tourne en root
    sur la production ne se découvre pas en production."""
    out = subprocess.run(["bash", "-n", str(REPO / "deploy" / "setup-runner.sh")],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr


def test_the_service_name_appears_exactly_once():
    """CONSTAT [Q6] DU GATE, et il était mérité : ce script fermait la
    surface jumelle côté `health_check` tout en écrivant le même nom de
    service à TROIS endroits chez lui. Une seule source, dérivée
    ensuite — et `health_check.runner_unit()` lit cette ligne."""
    hits = re.findall(r"actions\.runner\.openinterests\.dev", SRC)
    assert len(hits) == 1, f"{len(hits)} littéraux du nom de service"
    assert re.search(r"^UNIT=/etc/systemd/system/\S+\.service$", SRC,
                     re.MULTILINE)
    assert 'SERVICE=$(basename "$UNIT" .service)' in SRC
    # …et c'est bien la variable qui est utilisée ensuite.
    assert 'systemctl enable --now "$SERVICE"' in SRC
    assert 'systemctl is-active "$SERVICE"' in SRC


def test_running_as_root_uses_runuser_not_a_broken_sudo():
    """CONSTAT [Q4] : avec `SUDO=""`, `$SUDO -u "$RUNNER_USER" curl …`
    devenait la commande invalide `-u ghrunner curl …`, et sous
    `set -euo pipefail` l'installation cassait au premier
    téléchargement. La branche « déjà root » n'avait jamais pu aboutir."""
    assert 'as_runner() { runuser -u "$RUNNER_USER" -- "$@"; }' in SRC
    assert 'as_runner() { sudo -n -u "$RUNNER_USER" "$@"; }' in SRC
    # Plus aucun appel « en tant que runner » ne passe par `$SUDO -u`.
    # HORS COMMENTAIRES : le commentaire qui EXPLIQUE le bug cite le
    # motif fautif, et une recherche naïve s'attrape elle-même — un test
    # qui échoue sur sa propre documentation apprend à ignorer les tests.
    code = [ln for ln in SRC.splitlines() if not ln.lstrip().startswith("#")]
    assert not [ln for ln in code if "$SUDO -u" in ln]


def _if_block(lines: list, start: int) -> "tuple[list, list]":
    """(corps du `then`, corps du `else`) du `if` ouvert à `start`.

    Compte les `if`/`fi` pour trouver le `fi` CORRESPONDANT, et ne
    reconnaît le `else` qu'à la profondeur 0 — sinon un `if/else` niché
    dans le `then` serait pris pour celui qu'on cherche.
    """
    depth, then_body, else_body, cur = 0, [], [], None
    for ln in lines[start:]:
        st = ln.strip()
        if st.startswith("if ") or st == "if":
            depth += 1
            if depth == 1:
                cur = then_body
                continue
        elif st in ("fi", "fi;"):
            depth -= 1
            if depth == 0:
                break
        elif st == "else" and depth == 1:
            cur = else_body
            continue
        if cur is not None:
            cur.append(ln)
    return then_body, else_body


def test_an_unverifiable_env_refuses_to_install():
    """CONSTAT [Q2], le plus mérité des trois. Le commit affirmait
    « vérifié, pas asserté, parce qu'un commentaire ne protège rien » —
    et une mauvaise résolution de `$VPS_USER` sautait le contrôle EN
    SILENCE, rendant vert un contrôle jamais exécuté. L'inverse exact de
    ce qui était promis, dans la ligne qui le promettait.

    ET LA PREMIÈRE VERSION DE CE TEST REFAISAIT LA MÊME FAUTE (constat
    [Q5] du gate) : elle découpait le texte du premier `if` au marqueur
    `# --- Le runner`, prenait le PREMIER `else` du bloc entier, puis
    cherchait `FATAL`/`exit 1` n'importe où après. Un `if/else` niché, ou
    un `FATAL` appartenant à un tout autre contrôle, suffisait à la faire
    passer alors que la branche « `.env` irrésolu » ne refuserait plus
    rien. Une assertion sur du texte non borné, dans le test censé clouer
    une assertion sur du texte non borné. Le bloc est maintenant délimité
    par son `fi` correspondant, et le `else` reconnu à sa profondeur.
    """
    lines = SRC.splitlines()
    start = next(i for i, ln in enumerate(lines)
                 if ln.strip().startswith('if [ -f "$ENV_FILE" ]'))
    then_body, else_body = _if_block(lines, start)

    # Le `then` fait la vraie vérification et refuse si elle échoue.
    then_txt = "\n".join(then_body)
    assert "as_runner test -r" in then_txt and "exit 1" in then_txt

    # Le `else` — le cas « je ne peux pas vérifier » — REFUSE aussi.
    assert else_body, "le cas « .env introuvable » est encore muet"
    else_txt = "\n".join(else_body)
    assert "FATAL" in else_txt, else_txt
    assert any(ln.strip() == "exit 1" for ln in else_body), else_txt


def test_the_production_env_check_is_opt_in():
    """Mandat Vincent 2026-09-16 : ce script installe maintenant sur un
    hôte de développement/CI, qui n'a structurellement jamais de `.env`
    de production — le VPS de production en est exclu. Le contrôle
    fail-closed d'origine (test ci-dessus) doit rester ENTIER, mais
    n'être armé que par `PRODUCTION_ENV_CHECK=1` : l'armer par défaut sur
    l'hôte de dev FATALerait tous les jours pour une machine qui n'a rien
    à cacher, et une alerte qui se déclenche à vide est une alerte qu'on
    arrête de lire (même doctrine que `RUNNER_EXPECTED_SINCE`)."""
    lines = SRC.splitlines()
    start = next(i for i, ln in enumerate(lines)
                 if ln.strip().startswith('if [ "${PRODUCTION_ENV_CHECK:-0}" = "1" ]'))
    then_body, else_body = _if_block(lines, start)

    # Le `then` contient le contrôle fail-closed d'origine, intact.
    then_txt = "\n".join(then_body)
    assert 'if [ -f "$ENV_FILE" ]' in then_txt, then_txt

    # Le `else` — hôte non-production, le défaut — ne FATAL PAS : il
    # l'annonce et continue.
    assert else_body, "la branche par défaut (hôte non-production) a disparu"
    else_txt = "\n".join(else_body)
    assert "FATAL" not in else_txt, else_txt
    assert "exit 1" not in else_txt, else_txt


def test_no_command_substitution_risk_in_the_unit_heredoc():
    """BUG VÉCU EN PRODUCTION (2026-08-24, run réel du runner.yml) : le
    heredoc qui écrit l'unité systemd est NON QUOTÉ (`<<UNITEOF`, requis
    pour que `$RUNNER_USER`/`$RUNNER_HOME` s'y développent) — donc bash y
    exécute aussi tout backtick ou `$(...)`. Un commentaire citant
    `on-failure` entre backticks a fait tourner la commande inexistante
    `on-failure`, et le job log a montré :
    `deploy/setup-runner.sh: line 145: on-failure: command not found`.
    Cosmétique cette fois (seul un commentaire était touché, la vraie
    directive `Restart=on-failure` sans backticks n'a jamais bougé), mais
    la même faute sur une ligne moins chanceuse écrirait n'importe quoi
    dans l'unité qui tourne en root.

    On rejoue le heredoc réel à travers bash lui-même, jamais une regex
    qui pourrait rater une forme de substitution — c'est l'oracle qui a
    trouvé le bug la première fois.
    """
    m = re.search(r"<<UNITEOF\n(.*?)\nUNITEOF", SRC, re.DOTALL)
    assert m, "le heredoc de l'unité systemd a disparu du script"
    body = m.group(1)

    # Neutralise les variables légitimes ($RUNNER_USER, $RUNNER_HOME) pour
    # ne laisser passer que ce qu'un `$(` ou un backtick ferait vraiment :
    # si bash tente d'exécuter quoi que ce soit, "cat" capture sa sortie.
    probe = f"cat <<UNITEOF\n{body}\nUNITEOF\n"
    import os
    env = dict(os.environ, RUNNER_USER="ghrunner",
               RUNNER_HOME="/var/lib/actions-runner")
    out = subprocess.run(
        ["bash", "-c", probe], env=env, capture_output=True, text=True,
    )
    assert out.returncode == 0, out.stderr
    # Toute substitution de commande imprévue laisserait une trace sur
    # stderr (commande introuvable) — le vrai symptôme observé en prod.
    assert out.stderr == "", out.stderr


def test_start_limit_lives_in_the_unit_section():
    """BUG VÉCU EN PRODUCTION (2026-08-24, sondé sur le VPS après le
    premier tir réel du service) : `StartLimitIntervalSec=` sous
    `[Service]` est une clé INCONNUE pour ce systemd —
    `systemd-analyze verify` et le journal ont tous deux imprimé
    « Unknown key name 'StartLimitIntervalSec' in section 'Service',
    ignoring » — donc la limite de rafale retombait sur le défaut
    (10 s). `RestartSec=30` étant plus long que cette fenêtre, le
    compteur de rafale ne s'accumulait jamais : le service aurait
    redémarré à l'infini, l'exact défaut que le siège CTO avait tranché
    de fermer (« la mort doit crier, jamais boucler »).

    `StartLimitBurst=`/`StartLimitIntervalSec=` configurent une limite
    au niveau de l'UNITÉ — leur place canonique, valable quelle que
    soit la version de systemd, est `[Unit]`, jamais `[Service]`.
    """
    m = re.search(r"<<UNITEOF\n(.*?)\nUNITEOF", SRC, re.DOTALL)
    assert m, "le heredoc de l'unité systemd a disparu du script"
    body = m.group(1)

    section, in_unit, in_service = None, [], []
    for ln in body.splitlines():
        st = ln.strip()
        if st.startswith("[") and st.endswith("]"):
            section = st
            continue
        if section == "[Unit]":
            in_unit.append(ln)
        elif section == "[Service]":
            in_service.append(ln)

    unit_txt, service_txt = "\n".join(in_unit), "\n".join(in_service)
    assert "StartLimitBurst=4" in unit_txt, unit_txt
    assert "StartLimitIntervalSec=600" in unit_txt, unit_txt
    assert "StartLimitBurst" not in service_txt, service_txt
    assert "StartLimitIntervalSec" not in service_txt, service_txt
    # Et Restart=/RestartSec=, eux, restent bien où systemd les attend :
    # ce sont des réglages PAR TENTATIVE de redémarrage, propres au
    # service — les déplacer serait la même faute dans l'autre sens.
    assert "Restart=on-failure" in service_txt, service_txt
    assert "RestartSec=30" in service_txt, service_txt


def test_the_seat_s_settled_semantics_are_in_the_unit_file():
    """Ce que le round CTO a tranché, 3 voix contre 1 : `on-failure`,
    jamais `always` — « la mort doit crier, jamais boucler » — avec la
    limite de rafale qui garantit qu'un service qui bat de l'aile FINIT
    en échec au lieu de se réparer en silence pour toujours."""
    assert "Restart=on-failure" in SRC
    assert "Restart=always" not in SRC
    assert "StartLimitBurst=" in SRC and "StartLimitIntervalSec=" in SRC
    # Et les décisions d'isolation du siège.
    assert "--disableupdate" in SRC          # version épinglée
    assert "/usr/sbin/nologin" in SRC        # pas de shell
    assert "SystemMaxUse=" in SRC            # journald borné AVANT
