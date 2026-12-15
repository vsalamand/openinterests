#!/usr/bin/env python3
"""LA CAMPAGNE DE MUTATIONS DU NOYAU D'EXÉCUTION — rejouable, pas figée.

Elle répond à une question que les tests verts ne posent jamais : *si le
code redevenait faux, un test tomberait-il ?* On remet un défaut connu, on
relance la suite, et on exige qu'elle passe au rouge.

POURQUOI CE FICHIER EXISTE PLUTÔT QU'UN RÉSULTAT COLLÉ
-------------------------------------------------------
La livraison précédente publiait un artefact de mutation : treize lignes de
résultats, aucun harnais. Un chiffre qu'on ne peut pas refaire ne vaut que
pour le code sur lequel il a été mesuré, et il vieillit sans le dire. Ici
le harnais EST l'artefact ; le JSON n'en est que la dernière exécution.

CHAQUE MUTATION EST UN DÉFAUT QUI A DÉJÀ EXISTÉ
------------------------------------------------
Aucune n'est inventée pour faire du volume : elles rejouent les défauts
reproduits sur la livraison rejetée, plus ceux que les décisions du
2026-09-02 ferment explicitement.

CE QUE LA CAMPAGNE NE PROUVE PAS
---------------------------------
Qu'il n'existe aucun autre défaut. Elle prouve que ces défauts-là ne
peuvent plus revenir en silence, et rien de plus.

    python scripts/mutate_execution.py            # rejoue et réécrit le JSON
    python scripts/mutate_execution.py --check    # vérifie seulement les ancres

Interrompue, la même commande reprend au premier mutant non terminé — si,
et seulement si, aucune entrée exécutée n'a changé. Sinon elle repart de
zéro, et elle le dit.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import itertools
import json
import os
import platform
import queue
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MODULE = "src/openinterests/execution"
ARTEFACT = REPO / "docs/machine/MUTATION-EXECUTION.json"

#: LE DIAGNOSTIC D'UNE CAMPAGNE INDÉTERMINÉE — temporaire, distinct, et lu
#: par personne. Il ne remplace jamais l'artefact officiel et ne prétend
#: pas en avoir le format.
#:
#: HORS DU DÉPÔT, délibérément : sous `docs/`, un `git add -A` distrait
#: l'aurait committé, et un fragment de campagne versionné finirait par
#: être lu comme une mesure.
DIAGNOSTIC = Path(tempfile.gettempdir()) / "campagne-indeterminee.json"

#: Les fichiers copiés dans l'arbre temporaire. La campagne ne touche
#: JAMAIS l'arbre de travail : elle mute une copie.
CARRIED = [
    "src/openinterests/__init__.py",
    f"{MODULE}/__init__.py",
    f"{MODULE}/execution.py",
    f"{MODULE}/hl_transport.py",
    f"{MODULE}/safety.py",
    f"{MODULE}/prelive.py",
    f"{MODULE}/wiring.py",
    f"{MODULE}/probe.py",
    f"{MODULE}/probe_port.py",
    f"{MODULE}/probe_pilot.py",
    f"{MODULE}/transcript.py",
    f"{MODULE}/identity_check.py",
    f"{MODULE}/withdrawal_policy.py",
    # LA FERMETURE DÉCISIONNELLE DU RUNNER. `MODULES` les nomme, donc
    # `modules_digest()` les lit : sans eux ici, l'arbre de campagne
    # lèverait `FileNotFoundError` et la campagne ne mesurerait rien.
    f"{MODULE}/recovery.py",
    f"{MODULE}/flat_proven.py",
    f"{MODULE}/probe_run.py",
    "deploy/probe-requirements.txt",
    "tests/__init__.py",
    "tests/crash_harness.py",
    "tests/test_execution_journal.py",
    "tests/test_execution_core.py",
    "tests/test_hl_transport.py",
    "tests/test_order_identity.py",
    "tests/test_safety.py",
    "tests/test_flat_frontiers.py",
    "tests/test_prelive.py",
    "tests/test_probe.py",
    "tests/exchange_double.py",
    "tests/test_probe_port.py",
    "tests/test_probe_pilot.py",
    # Le rejeu de la première campagne testnet (révision R9) : il importe
    # les montages de `test_probe_pilot` et lit son fixture.
    "tests/test_replay_testnet_l3_20260921.py",
    "tests/fixtures/testnet-l3-20260921-historical-fills.json",
    # Le redémarrage sur le journal prolongé de la campagne RUN publiée.
    "tests/test_restart_on_a_continued_journal.py",
    "data/probe/testnet/testnet-l3-r9-20260921/tentative-1/journal.jsonl",
    "data/probe/testnet/testnet-l3-r9-20260921/tentative-1/transcript.jsonl",
    # La réponse enregistrée de l'unique tentative de retrait mainnet, que
    # `test_prelive` relit et rejuge (gate de capital, 2026-09-21).
    "data/capital/mainnet/2026-09-21/porte.jsonl",
    # LES SUITES DU LECTEUR DE REPRISE ET DE LA RÉCUPÉRATION. Sans elles,
    # une mutation de `flat_proven.py` ou de `recovery.py` ne pouvait tomber
    # sur rien : la première campagne portant ces fichiers a rendu six
    # survivantes, toutes là (2026-09-19).
    "tests/test_machine_flat_proven.py",
    "tests/test_machine_recovery.py",
    # ET CELLE DU RUNNER, pour la même raison : `probe_run.py` est porté et
    # muté, ses deux premières mutations survivaient sans qu'un test tourne.
    "tests/test_probe_run.py",
    # LE HARNAIS LUI-MÊME, LU COMME TEXTE par un test du runner qui tient
    # `MODULES` et `CARRIED` couplés ; sans lui l'arbre 0 est rouge.
    "scripts/mutate_execution.py",
    "scripts/machine/probe_unblock.py",
    "tests/test_transcript.py",
    "tests/test_identity_check.py",
    # LA FRONTIÈRE SIGNÉE, TENUE SANS LE SDK. L'arbre de campagne tourne
    # délibérément sans la bibliothèque épinglée ; ce fichier pose le seam
    # de l'import tardif et prouve les conversions par une doublure qui a
    # la SÉVÉRITÉ du SDK. Son jumeau `test_wiring_sdk_contract.py` tient
    # la même propriété sur l'objet réel : il est porté juste en dessous
    # pour être LU, et ses tests restent désélectionnés faute de SDK.
    "tests/test_wiring_frontier.py",
    # ET SON JUMEAU, PORTÉ POUR ÊTRE LU, PAS POUR ÊTRE EXÉCUTÉ. Deux
    # gardes de `test_wiring_frontier.py` LISENT ce fichier — ils exigent
    # que ses imports du SDK restent dans les tests et qu'aucun
    # `importorskip` n'y apparaisse. Sans lui dans l'arbre de campagne,
    # ces deux gardes tombent, et la campagne refuse de mesurer sur un
    # rouge. Ses propres tests, eux, restent désélectionnés par
    # `-m "not sdk_contract"` : l'arbre n'a pas le SDK.
    "tests/test_wiring_sdk_contract.py",
    # LA COUCHE L4, morceau T1a. Elle n'importe rien de L1–L3 et n'a
    # aucune E/S : ses propriétés se tuent par des cas de valeur, donc
    # sans harnais, donc dans cet arbre.
    f"{MODULE}/l4/__init__.py",
    f"{MODULE}/l4/intention.py",
    "tests/test_l4_intention.py",
    # LE JOURNAL SÉCURISÉ (T1b-i) et son SECOND PROCESSUS : le verrou ne
    # se prouve qu'avec deux processus réels, donc le point d'entrée que
    # les tests lancent doit être dans l'arbre.
    f"{MODULE}/l4/registry.py",
    "tests/test_l4_registry.py",
    #: ITS STREAMED FOLD AND THE CHAIN'S END AN APPEND NEEDS (2026-11-17)
    "tests/test_registry_fold.py",
    "tests/l4_second_writer.py",
    # LE SOCLE DE VALIDATION : des fonctions de valeurs vers des valeurs,
    # sans journal ni horloge — leurs propriétés se tuent par des cas de
    # valeur, donc sans harnais, donc dans cet arbre.
    f"{MODULE}/l4/decision.py",
    f"{MODULE}/l4/recording.py",
    f"{MODULE}/l4/publication.py",
    f"{MODULE}/l4/consumable.py",
    f"{MODULE}/l4/consumption.py",
    f"{MODULE}/l4/proposal.py",
    f"{MODULE}/l4/lifecycle.py",
    f"{MODULE}/l4/expiry.py",
    f"{MODULE}/l4/local_issue.py",
    f"{MODULE}/l4/approval_click.py",
    f"{MODULE}/l4/deciding.py",
    f"{MODULE}/l4/rendering.py",
    f"{MODULE}/l4/emission.py",
    f"{MODULE}/l4/reponse.py",
    f"{MODULE}/l4/service.py",
    f"{MODULE}/l4/telegram_transport.py",
    f"{MODULE}/l4/approved_order.py",
    f"{MODULE}/l4/canary_plan.py",
    f"{MODULE}/l4/canary_report.py",
    f"{MODULE}/l4/canary_run.py",
    f"{MODULE}/l4/canary_entry.py",
    f"{MODULE}/l4/canary_exit.py",
    f"{MODULE}/l4/canary_account.py",
    f"{MODULE}/l4/canary_policy.py",
    # LE MODULE D'ENVOI, PORTÉ POUR ÊTRE LU, PAS POUR ÊTRE MUTÉ. Le
    # rendu lit LÀ son unique constante de borne, dès son import :
    # sans ces deux fichiers, l'arbre de campagne ne peut pas
    # importer le rendu, sa suite y est rouge avant toute mutation,
    # et la campagne refuse de mesurer sur un rouge — à raison.
    "src/openinterests/notify/__init__.py",
    "src/openinterests/notify/telegram.py",
    "tests/test_l4_decision.py",
    "tests/test_l4_recording.py",
    "tests/test_l4_publication.py",
    "tests/test_l4_consumable.py",
    "tests/test_l4_consumption.py",
    "tests/test_l4_proposal.py",
    "tests/test_l4_expiry.py",
    "tests/test_l4_restart_expiry.py",
    "tests/test_l4_local_issue.py",
    "tests/test_l4_approval_click.py",
    "tests/test_l4_deciding.py",
    "tests/test_l4_emission.py",
    "tests/test_l4_reponse.py",
    "tests/test_l4_approved_order.py",
    "tests/l4_signer_double.py",
    "tests/test_l4_canary_plan.py",
    "tests/test_l4_canary_report.py",
    "tests/test_l4_canary_run.py",
    "tests/test_l4_canary_entry.py",
    "tests/test_l4_canary_fins.py",
    "tests/test_l4_canary_envoi.py",
    "tests/test_l4_canary_exit.py",
    "tests/test_l4_canary_constats.py",
    "tests/test_l4_canary_account.py",
    # LA RÉPÉTITION GÉNÉRALE charge la commande opérateur par son chemin
    # et lit le protocole testnet proposé : sans ces deux fichiers dans
    # l'arbre, sa suite est rouge avant toute mutation.
    "tests/test_l4_canary_rehearsal.py",
    "scripts/machine/canary.py",
    # LA PORTE DE RETRAIT ET LE CANARY APPROUVÉ PAR TELEGRAM : leurs suites
    # manquaient à la campagne du release candidate de capital (2026-09-21,
    # cinq survivantes de `canary.py porte` sans qu'un test tourne — la
    # troisième occurrence de cette classe). Une suite qui n'est pas portée
    # n'existe pas pour la campagne.
    "tests/test_l4_canary_porte.py",
    "tests/test_l4_canary_telegram.py",
    "docs/history/machine/CANARY-TESTNET-PROTOCOLE.md",
    "tests/l4_telegram_double.py",
    "tests/test_l4_rendering.py",
    # LE SERVICE D'APPROBATION TELEGRAM ET SON TRANSPORT RÉEL : leurs suites
    # jouent sur la doublure stricte et un POSTeur de scène ; la commande
    # opérateur est chargée par son chemin.
    "tests/test_l4_service.py",
    "tests/test_l4_telegram_transport.py",
    "tests/test_approval_cli.py",
    "scripts/machine/approval.py",
    "tests/l4_second_consumer.py",
    "tests/l4_verrou.py",
    "tests/l4_fs_double.py",
    "tests/l4_second_writer.py",
    # ISOLATED MARGIN FOR EVERY NEW TESTNET POSITION (Vincent, 2026-10-08,
    # re-confirmed 2026-10-12). Its rules and its set-then-read-back protocol
    # are pure, in `margin.py`, with their suite on values: they are carried
    # and mutated here without the trader's closure. The trader's scenes on
    # the strict double stay in the ordinary suite.
    "src/openinterests/execution/margin.py",
    "tests/test_momentum_margin.py",
    # THE MACHINE'S MUTATIONS JUDGED BY THE SUITES THAT KILL THEM (the campaign on 3034d953, 2026-11-24): three
    # survived the machine's suites though a suite of the order path kills each — the registry's copy kept for a
    # display (`l4/registry.py`), a small price's figures counted from its first non-zero digit (`l4/intention.py`),
    # the read-back both isolated and at the leverage chosen (`margin.py`). Their killers join the machine's suites.
    "tests/test_registry_shared_reads.py",
    "tests/test_execution_partial_fills.py",
    "tests/test_momentum_isolated_margin.py",
]

#: THE ORDER PATH OF TODAY (Mainnet readiness plan, M2; ratified by Vincent 2026-10-19): the trader, its sizing on the
#: Profile, its gestures, its exits, the quote's way into an order and the circuit's network are mutated WITH THE
#: SCENES THAT JUDGE THEM. The whole package is carried — a closure listed by hand forgot a module three times (the
#: CARRIED class: a file mutated without its suite survives with no test running) —, with these suites, the test
#: helpers they import, the suite-wide guards (`tests/conftest.py`: the network sealed, the circuit's network) and
#: the fixtures.
ORDER_PATH_SUITES = [
    #: AN EXIT'S OUTCOME UNKNOWN SETTLED BY A NOOP ON ITS OWN NONCE, NEVER CONCLUDED ON ITS REFUSAL (2026-11-22)
    "tests/test_exit_settle.py",
    #: « PLACE ORDER » NEVER REFUSED BY OUR BUDGET AFTER ITS PRESS, ITS DRAWS BOUNDED (Testnet, 2026-11-22)
    "tests/test_orders_entry_reservation.py",
    #: THE ENTRIES' LINE IN THREE BOUNDED COMPARTMENTS, A FIRST ENTRY THE BACKGROUND READING (framing 67, 2026-11-23)
    "tests/test_entry_budget_compartments.py", "tests/test_web_decide_under_load.py",
    #: MAINNET: PROTECTED POSITIONS ON SEVERAL BUILDERS' MARKETS, SIZED, NEVER AN IMPLICIT EXCLUSION (Vincent, 2026-11-24)
    "tests/test_entry_budget_hip3.py",
    "tests/test_entry_queue.py",
    #: « MODIFY ORDER » IN THE ENTRIES' QUEUE, ITS WAIT NAMED (Vincent's Testnet journey of 2026-11-24)
    "tests/test_orders_manage.py", "tests/test_orders_speed.py",
    #: A LIMIT ENTRY ON THE WRONG SIDE OF THE PRICE REFUSED (Mainnet, 2026-11-25: AAVE and BTC filled at once as takers)
    "tests/test_limit_entry_wrong_side.py",
    #: THE MOMENTUM CAPTURE'S OWN SLICE OF THE BACKGROUND (Fable's decision of 2026-11-24, option D)
    "tests/test_capture_own_slice.py",
    #: MARKETS' CANDLE TAILS SERVED FROM THE COLLECTOR, THEIR GATES AND THEIR COMPOSITION, SWITCHES ON (framing 68;
    #: Vincent 2026-11-24: « les preuves doivent couvrir le comportement activé envisagé »)
    "tests/test_markets_ws_serve.py", "tests/test_markets_ws_shadow.py",
    #: THE 4H, 12H AND DAILY TAILS COMPOSED FROM THE 1H READ BY REST, ON BY CONSTRUCTION (framing 68, step α)
    "tests/test_markets_compose_rest.py",
    #: THE MARKETS PASS'S ROOM BESIDE THE CAPTURE: its marker removed as it ends (the coordinator, 2026-11-24)
    "tests/test_markets_pass_room.py",
    #: MAINNET TRADING ONLY ON VINCENT'S GO, FOR THE CODE INSTALLED (2026-11-22)
    "tests/test_mainnet_go.py",
    "tests/test_mainnet_go_relay.py",
    "tests/test_mainnet_go_restart.py",
    "tests/test_momentum_testnet_trader.py",
    #: TESTNET'S STANDING AUTHORIZATION (Vincent, 2026-11-02)
    "tests/test_testnet_standing.py",
    #: A LISTED FILE OF THE ORDER PATH ABSENT REFUSES THE FINGERPRINT (beta Mainnet mandate rev. 3, §10.3 step 1)
    "tests/test_order_path_listed_files.py",
    #: THE ACCOUNT IS CARRIED BY EACH REQUEST, NEVER BY THE PROCESS (beta Mainnet mandate rev. 3, §4.1; plan A2, lot L1)
    "tests/test_account_per_request.py",
    #: THE ACCOUNT'S FILES UNDER ITS ADDRESS, THEIR MOVE AND ITS REFUSALS (plan A2, lot L2)
    "tests/test_account_files.py",
    #: A JOB KEEPS THE ACCOUNT IT WAS SUBMITTED FOR ON ANY THREAD (plan A2, lot L2)
    "tests/test_account_threads.py",
    #: A FRESH ENVIRONMENT: THE NOTIFIER NAMES THE OPERATOR'S ACCOUNT, NONE CONFIGURED NOTIFIES NOTHING (load bench L1)
    "tests/test_fresh_environment.py",
    #: EVERY ROUTE ANSWERS ONLY FOR ITS REQUEST'S ACCOUNT, THE STATIC ACCOUNT PAGES WITH THEM (plan A2, lot L3)
    "tests/test_account_routes.py",
    #: PORTFOLIO AND ITS JOURNAL EACH ACCOUNT'S OWN, THE TRADER'S RECORDS ITS HISTORY OWNER'S ALONE (Testnet switch, P2)
    "tests/test_portfolio_by_session.py",
    #: THE WATCHLIST'S ADDRESSES, ITS FORMER ONES REDIRECTED BY PREFIX BEFORE ANY LOOKUP (Vincent, 2026-11-18)
    "tests/test_watchlist_addresses.py",
    #: MARKETS AT /markets/, ITS FORMER ADDRESSES REDIRECTED BEFORE ANY LOOKUP (Vincent, 2026-11-18)
    "tests/test_markets_address.py",
    #: THE ACCOUNT'S PART OF A COMMON PAGE, ITS OWN REQUEST'S (plan A3, lot 1)
    "tests/test_account_part.py",
    #: THE PAGES' READS COUNTED PER NETWORK, NEVER WAITED FOR (plan A3, lot 4a)
    "tests/test_page_reads_counted.py",
    #: THE COMMON PAGES, RENDERED FOR NOBODY, AND THEIR CACHES (plan A3, lot 2)
    "tests/test_common_pages.py",
    #: THE PRICES KEPT WARM, THE MARKET'S FOR ANYONE (plan A3, lot 3)
    "tests/test_warm_market.py",
    #: A DISPLAY READ SHOWN AT ONCE UP TO 60 S, A PRESS NEVER SERVED BY IT (Vincent, 2026-11-17)
    "tests/test_display_stale_ok.py",
    #: AN ASSET'S PAGE FOR NOBODY, ITS ACCOUNT'S PART THE VIEW'S (plan A3, lot 3; the second in a browser)
    "tests/test_asset_page_common.py",
    "tests/test_asset_page_fill.py",
    #: THE MANUAL TRADE'S CONTRACT (manual trade process mandate, lot 1)
    "tests/test_manual_contract.py",
    "tests/test_manual_networks.py",
    #: A RESTING ENTRY FILLED IN PARTS (Vincent's BTC #323, 2026-11-03)
    "tests/test_execution_partial_fills.py",
    #: A PAGE READS EACH REGISTRY ONCE, A PRESS IN FULL (2026-11-04)
    "tests/test_registry_shared_reads.py",
    #: A REGISTRY VERIFIED ONCE PER PROCESS, THEN BY ITS NEW LINES (2026-11-04)
    "tests/test_registry_incremental.py", "tests/test_registry_read_memory.py", "tests/test_one_press_send.py", "tests/test_gestures_one_press.py",
    "tests/test_manual_end_to_end.py",
    "tests/test_manual_ends.py",
    "tests/test_manual_journal.py",
    "tests/test_recommendations_trader.py",
    "tests/test_momentum_profile.py",
    "tests/test_allocated_value_cap.py",
    #: THE SIZE ON THE TOLERATED DRAWDOWN AND THE RISK FORCED FOR ONE TRADE (Portfolio mandate rev. 3 §1.6; R6 §2.2)
    "tests/test_order_size_drawdown.py",
    #: THE VOLATILITY READ AT THE QUOTATION AND FROZEN WITH IT (R6 §2.2; framing 61 §5.1, S5)
    "tests/test_volatility_frozen_with_the_quote.py",
    #: NEVER BLOCKED BY THE PROFILE NOR THE VOLATILITY, THE LEVERAGE CHOSEN (Vincent, 2026-11-10)
    "tests/test_trade_block_never_blocked.py",
    "tests/test_swing_move_stop.py",
    "tests/test_swing_target_reduce.py",
    "tests/test_momentum_close_position.py",
    #: AN UNCERTAIN ORDER OUTCOME NEVER STOPS THE PROTECTION (framing 61 §5.1, S1)
    "tests/test_protect_under_an_uncertain_outcome.py",
    "tests/test_close_path_short_and_attempts.py",
    "tests/test_exit_order_and_partial_cover.py",
    #: LOT 5a: THE ORDER BORN FROM AN IDEA ENDS WITH IT; THE TARGET TOUCHED WHILE THE ENTRY FILLS (framing 61 §5.2, §5.5)
    "tests/test_lot5a_idea_orders.py",
    #: LOT 5a: AN IDEA DEAD BEFORE THE SEND, refused at Confirm and at the send's last validation (framing 61 §5.3)
    "tests/test_lot5a_idea_dead_guard.py",
    "tests/test_close_position_short.py",
    "tests/test_close_bound.py",
    "tests/test_network_circuit.py",
    "tests/test_network_readers.py",
    "tests/test_network_labels.py",
    "tests/test_after_fill_trader.py",
    "tests/test_swing_trader_reliability.py",
    "tests/test_momentum_isolated_margin.py",
    "tests/test_swing_thesis_message.py",
    "tests/test_momentum_web_decide.py",
    "tests/test_after_fill_engine.py",
    "tests/test_after_fill_visible.py",
    "tests/test_swing_thesis_and_signal.py",
    #: the guards no scene pinned — the survivors of the first measure (2026-10-19), each now killed
    "tests/test_order_path_guards.py",
    "tests/test_swing_gesture_sheets.py",
    #: the prepared entry (Mainnet readiness plan, M3)
    "tests/test_prepared_entry_trader_lifecycle.py",
    "tests/test_prepared_entry_version.py",
    "tests/test_prepared_entry_waiting_plan.py",
    "tests/test_prepared_entry_waiting_engine.py",
    "tests/test_prepared_entry_wait_proposal.py",
    "tests/test_prepared_entry_trigger_send.py",
    "tests/test_prepared_entry_wait_page.py",
    #: the identifiable trigger levels (M3, revision 4)
    "tests/test_prepared_entry_identifiable_levels.py",
    "tests/test_prepared_entry_level_words.py",
    "tests/test_prepared_entry_levels_scenes.py",
    #: a limit's Target in R from its limit (option b, Vincent 2026-10-30)
    "tests/test_limit_target_from_limit.py",
    "tests/test_engine_record_end_to_end.py",
    #: WHAT THE ORDER ENGINE LETS THROUGH FROM THE REGISTER, ANOTHER ACCOUNT'S OR A SIMPLE STRATEGY STOPPED: the only
    #: suite that kills `ideas/activations.py`'s « A6-8 undeclared » mutations — out of this scope, one survived the
    #: 24-worker sample on the dev box (ad5f2dfc, 2026-11-24)
    "tests/test_strategies_observations.py",
    #: THE SUITES THAT KILL THE 22 SURVIVORS OF THE COMPLETE CAMPAIGN OF 2026-11-25: each survived only because its
    #: killing test was not run for this scope — the signed-in session bound to its address, the Size line typed, the
    #: trade block on the Profile, the executor's modify, the exits' time under real latencies, the asset page for
    #: nobody rendered one at a time. About 47 s
    #: more a mutation on Vincent's Mac, one process (with `tests/test_execution_core.py`, which one of them imports)
    "tests/test_account_sessions.py",
    "tests/test_size_editable.py",
    "tests/test_portfolio_trade_block.py",
    "tests/test_execution_modify.py",
    "tests/test_exit_latency.py",
    "tests/test_asset_page_one_render.py",
]


def _files_under(relative: str) -> list:
    """Every file under `relative`, bytecode aside, in a stable order."""
    base = REPO / relative
    return sorted(str(p.relative_to(REPO)) for p in base.rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")


def _tests_closure(suites) -> list:
    """The suites and every `tests.…` module they import, at any depth, imports inside functions included."""
    import ast
    seen, todo = [], list(suites)
    while todo:
        relative = todo.pop()
        if relative in seen or not (REPO / relative).exists():
            continue
        seen.append(relative)
        for node in ast.walk(ast.parse((REPO / relative).read_text())):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     #: `from tests import x` names the module `tests.x`
                     else [f"tests.{a.name}" for a in node.names] if isinstance(node, ast.ImportFrom)
                     and node.module == "tests" and not node.level
                     else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else [])
            for name in names:
                if name.startswith("tests."):
                    todo.append(name.replace(".", "/") + ".py")
    return sorted(seen)


#: THE SUITES EACH MUTATION RUNS, BY ITS SCOPE: a mutation of the machine runs the suites it always ran — the
#: carried ones of the canary's campaign —; a mutation of the order path (`"scope": "order_path"`) runs the order
#: path's scenes and what they import. One clean run per scope: both green before anything is mutated.
MACHINE_TESTS = [c for c in CARRIED if c.startswith("tests/test_")]
ORDER_PATH_TESTS = [c for c in _tests_closure(ORDER_PATH_SUITES) if Path(c).name.startswith("test_")]
SCOPES = ("machine", "order_path")

CARRIED = list(dict.fromkeys(CARRIED + ["tests/conftest.py"] + _files_under("src/openinterests")
                             + _files_under("scripts/machine") + _files_under("deploy")
                             + _tests_closure(ORDER_PATH_SUITES) + _files_under("tests/fixtures")
                             # WHAT THE ORDER PATH'S SUITES READ BY PATH, outside the trees above: left out, their
                             # baseline is red before any mutation and the campaign stops (dev box, 025d6e10,
                             # 2026-11-22; tests/test_mutation_tree_carries.py, which finds them since 5a4b8d71's
                             # campaign stopped on the replay, 2026-11-24)
                             + _files_under("docs/strategies/configs")
                             + ["docs/machine/DRIVER.json", "scripts/capture_screens.py", "scripts/deploy_testnet.sh",
                                "scripts/markets_ws_replay.py",
                                # tests/conftest.py names it among the tests never quarantined (#1723)
                                "tests/test_harness_rules.py"]))

E = f"{MODULE}/execution.py"
T = f"{MODULE}/hl_transport.py"
F = f"{MODULE}/safety.py"
G = f"{MODULE}/prelive.py"
W = f"{MODULE}/wiring.py"
N = f"{MODULE}/l4/intention.py"
M = f"{MODULE}/l4/rendering.py"
O = f"{MODULE}/l4/emission.py"
RC = f"{MODULE}/l4/reponse.py"
AO = f"{MODULE}/l4/approved_order.py"
CP = f"{MODULE}/l4/canary_plan.py"
CR = f"{MODULE}/l4/canary_report.py"
CN = f"{MODULE}/l4/canary_run.py"
CE = f"{MODULE}/l4/canary_entry.py"
CA = f"{MODULE}/l4/canary_account.py"
CX = f"{MODULE}/l4/canary_exit.py"
CQ = f"{MODULE}/l4/canary_policy.py"
CM = "scripts/machine/canary.py"
SV = f"{MODULE}/l4/service.py"
MG = "src/openinterests/execution/margin.py"
TT = f"{MODULE}/l4/telegram_transport.py"
J = f"{MODULE}/l4/registry.py"
V = f"{MODULE}/l4/decision.py"
S = f"{MODULE}/l4/recording.py"
Q = f"{MODULE}/l4/publication.py"
C = f"{MODULE}/l4/consumable.py"
U = f"{MODULE}/l4/consumption.py"
D = f"{MODULE}/l4/proposal.py"
H = f"{MODULE}/l4/lifecycle.py"
I = f"{MODULE}/l4/expiry.py"
Z = f"{MODULE}/l4/local_issue.py"
A = f"{MODULE}/l4/approval_click.py"
L = f"{MODULE}/l4/deciding.py"
R = f"{MODULE}/probe.py"
Y = f"{MODULE}/withdrawal_policy.py"
X = f"{MODULE}/transcript.py"
K = f"{MODULE}/identity_check.py"
P = f"{MODULE}/probe_port.py"
B = f"{MODULE}/probe_pilot.py"
FP = f"{MODULE}/flat_proven.py"
RV = f"{MODULE}/recovery.py"
RUN = f"{MODULE}/probe_run.py"

#: `old` doit apparaître EXACTEMENT UNE FOIS dans le fichier. Une ancre qui
#: ne s'applique plus est une campagne qui a vieilli sans le dire — c'est
#: ce que `--check` refuse, et un test de la suite l'appelle.
MUTATIONS = [
    {"property": "P1", "file": E,
     "what": "la reprise réécrit le journal EN PLACE",
     "old": """        tmp = self.path.with_name(f"{self.path.name}.rewrite-{stamp}")
        write_durably(tmp, prefix)            # 2
        os.replace(tmp, self.path)            # 3 — atomique""",
     "new": """        write_durably(self.path, prefix)"""},

    {"property": "P1", "file": E,
     "what": "la fin torse n'est plus mise de côté",
     "old": "        write_durably(kept, tail)             # 1",
     "new": "        pass                                  # 1"},

    {"property": "P1", "file": E,
     "what": "l'écriture n'est plus mise sur disque",
     "old": """        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())""",
     "new": """        fh.write(text)
        fh.flush()"""},

    {"property": "P1", "file": E,
     "what": "l'entrée de répertoire d'un fichier neuf n'est plus durable",
     "old": """    if not existed:
        sync_directory(path.parent)""",
     "new": """    if False:
        sync_directory(path.parent)"""},

    {"property": "P2", "file": E,
     "what": "une ligne illisible est sautée au lieu d'être refusée",
     "old": """            except ValueError as exc:
                raise ExecutionRefusal(
                    f"{self.path}:{n} illisible ({exc})""",
     "new": """            except ValueError as exc:
                continue
                raise ExecutionRefusal(
                    f"{self.path}:{n} illisible ({exc})"""},

    {"property": "P2", "file": E,
     "what": "un événement inconnu est ignoré à la relecture",
     "old": """        if event not in EVENTS:
            raise ExecutionRefusal(
                f"journal ligne {n} : événement inconnu""",
     "new": """        if event not in EVENTS:
            continue
            raise ExecutionRefusal(
                f"journal ligne {n} : événement inconnu"""},

    {"property": "P2", "file": E,
     "what": "un ordre sans intention journalisée est accepté",
     "old": """        order = orders.get(cloid)
        if order is None:""",
     "new": """        order = orders.get(cloid)
        if order is None:
            continue
        if False:"""},

    {"property": "P3", "file": E,
     "what": "une réponse illisible devient un REFUS",
     "old": "    return outcome if outcome in (ACCEPTED, REJECTED, UNKNOWN) else UNKNOWN",
     "new": "    return outcome if outcome in (ACCEPTED, REJECTED, UNKNOWN) else REJECTED"},

    {"property": "P3", "file": E,
     "what": "une annulation REFUSÉE devient une incertitude",
     "old": """        if outcome == REJECTED:
            return {"outcome": REJECTED, "cloid": cloid}
        self.journal.append({"event": "undetermined", "cloid": cloid,""",
     "new": """        self.journal.append({"event": "undetermined", "cloid": cloid,"""},

    {"property": "P4", "file": E,
     "what": "un coin indéterminé disparaît du livre",
     "old": """    for coin in murky_coins:
        book[coin] = UNDETERMINED""",
     "new": """    for coin in murky_coins:
        book.pop(coin, None)"""},

    {"property": "P4", "file": E,
     "what": "un ordre vivant d'`oid` inconnu est écarté",
     "old": """        for row in reading["open"]:
            if read_oid(row.get("oid")) not in by_oid:
                murky.add(row["coin"])""",
     "new": """        for row in reading["open"]:
            if False:
                murky.add(row["coin"])"""},

    {"property": "L1", "file": E,
     "what": "une exécution d'`oid` inconnu est écartée en silence",
     "old": """                murky.add(row["coin"])
                continue""",
     "new": """                continue"""},

    # --- révision R9 : la fenêtre des fills d'`oid` inconnu (§2ter.3.3) ---
    {"property": "R9", "file": E,
     "what": "la fenêtre est retirée : tout fill d'`oid` inconnu est historique",
     "old": """            if oid not in by_oid and historical_fill(row.get("time"), start):""",
     "new": """            if oid not in by_oid:"""},

    {"property": "R9", "file": E,
     "what": "la borne `T0 − Δ` est exclue de la fenêtre",
     "old": """            and when < start)""",
     "new": """            and when <= start)"""},

    {"property": "R9", "file": E,
     "what": "une date illisible est tenue pour historique",
     "old": """    return (start is not None and read_instant(when) is not None
            and when < start)""",
     "new": """    return (start is not None and (read_instant(when) is None
            or when < start))"""},

    {"property": "R9", "file": E,
     "what": "un ordre ouvert d'`oid` inconnu est fenêtré à tort",
     "old": """        for row in reading["open"]:
            if read_oid(row.get("oid")) not in by_oid:
                murky.add(row["coin"])""",
     "new": """        for row in reading["open"]:
            if read_oid(row.get("oid")) not in by_oid and not \\
                    historical_fill(row.get("time"), start):
                murky.add(row["coin"])"""},

    {"property": "R9", "file": E,
     "what": "la fenêtre part de la dernière ligne du journal, pas de la première",
     "old": """    return instants[0] * 1000 - FILL_WINDOW_DELTA_MS""",
     "new": """    return instants[-1] * 1000 - FILL_WINDOW_DELTA_MS"""},

    {"property": "R9", "file": E,
     "what": "une ligne du journal sans instant lisible ne supprime plus la fenêtre",
     "old": """    if not instants or any(read_instant(t) is None for t in instants):""",
     "new": """    if not instants or read_instant(instants[0]) is None:"""},

    {"property": "R9", "file": E,
     "what": "un fill historique n'est plus publié",
     "old": """                historical.append(oid)
                continue""",
     "new": """                continue"""},

    {"property": "R9", "file": T,
     "what": "le transport ne porte plus l'horodatage d'exchange",
     "old": """                    "time": _instant(row, "exécution")})""",
     "new": """                    "time": row.get("time")})"""},

    {"property": "L1", "file": E,
     "what": "un accusé sans `oid` redevient un accusé",
     "old": """        oid = read_oid(answer.get("oid"))
        if oid is None:""",
     "new": """        oid = read_oid(answer.get("oid"))
        if False:"""},

    {"property": "L1", "file": E,
     "what": "n'importe quelle valeur passe pour un `oid`",
     "old": """    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None""",
     "new": """    if False:
        return None"""},

    {"property": "L1", "file": E,
     "what": "un statut non classé est rangé parmi les annulations",
     "old": "    return STATUS_CLASSES.get(status, STATUS_UNCLASSIFIED)",
     "new": "    return STATUS_CLASSES.get(status, STATUS_CANCELLED)"},

    {"property": "L1", "file": E,
     "what": "un statut non terminal permet quand même de conclure",
     "old": """        if seen["category"] not in TERMINAL_STATUS:
            return False""",
     "new": """        if False:
            return False"""},

    {"property": "L1", "file": E,
     "what": "l'annulation par liquidation redevient ordinaire",
     "old": """        if seen["status"] in INCIDENT_STATUSES:
            return False""",
     "new": """        if False:
            return False"""},

    {"property": "L1", "file": E,
     "what": "un rejet démenti par une exécution est quand même clos",
     "old": '            if seen["category"] == STATUS_REJECTED and got > _EPS:',
     "new": '            if False and seen["category"] == STATUS_REJECTED '
            'and got > _EPS:'},

    {"property": "L1", "file": E,
     "what": "un second `oid` remplace celui de l'accusé",
     "old": """            if order["oid"] is not None and order["oid"] != oid:
                raise ExecutionRefusal(""",
     "new": """            if False:
                raise ExecutionRefusal("""},

    {"property": "L1", "file": E,
     "what": "deux intentions peuvent partager un `oid`",
     "old": """            order["oid"] = oid
            by_oid[oid] = cloid""",
     "new": """            order["oid"] = oid"""},

    {"property": "L1", "file": E,
     "what": "une ligne de lecture sans `oid` est rendue anonyme",
     "old": """        oid = read_oid(row.get("oid"))
        if oid is None:
            raise ExecutionRefusal(""",
     "new": """        oid = read_oid(row.get("oid"))
        if False:
            raise ExecutionRefusal("""},

    {"property": "L1", "file": E,
     "what": "tout ordre non résolu passe pour jamais arrivé",
     "old": '        return order["closed"] == "rejected" '
            'and order["oid"] is None',
     "new": '        return True'},

    {"property": "L1", "file": E,
     "what": "la consultation est remplacée par une supposition",
     "old": '            consulted[cloid] = self._consult(cloid, order)',
     "new": '            consulted[cloid] = {"status": "filled",\n'
            '                                "category": STATUS_EXECUTED,\n'
            '                                "oid": order["oid"]}'},

    {"property": "L1", "file": E,
     "what": "un stop déclenché compte encore comme protection",
     "old": """    protected &= {o["coin"] for o in orders.values()
                  if is_a_stop(o) and not o["closed"]
                  and not o["undetermined"] and o["phase"] != RECONCILED}""",
     "new": """    protected = set(protected)"""},

    {"property": "L1", "file": E,
     "what": "un stop remplacé, annulé et rapproché protège encore",
     "old": """                  and not o["undetermined"] and o["phase"] != RECONCILED}""",
     "new": """                  and not o["undetermined"]}"""},

    {"property": "L1", "file": E,
     "what": "une vente partielle à la Target compte comme un stop",
     "old": """        if kind == STOP:
            self.journal.append({"event": "stop", "cloid": cloid,""",
     "new": """        if kind:
            self.journal.append({"event": "stop", "cloid": cloid,"""},

    {"property": "L1", "file": E,
     "what": "une vente partielle dépasse la position",
     "old": """        if size > abs(net) + _EPS:""",
     "new": """        if False:"""},

    #: « une vente partielle se dimensionne sur un coin indéterminé » N'EST PLUS AU CATALOGUE, ET IL FAUT DIRE POURQUOI
    #: (Vincent, 2026-11-25 : « Ok go et fais tout ce dont tu as besoin », sur la recommandation « les retirer du
    #: catalogue avec leur raison écrite »). Elle est ÉQUIVALENTE : sans ce garde, `abs(net)` sur la sentinelle
    #: `UNDETERMINED` lève lui-même `ExecutionRefusal` (`_Undetermined._refuse`) — la vente est refusée de même et rien
    #: n'est envoyé ; seuls les mots du refus changent. Aucun test ne peut la faire rougir sur un comportement : elle a
    #: survécu à la campagne sur 3034d953. Code dormant dans la bêta : `take_profit` n'est appelé que par le trader,
    #: éteint par `OI_NO_TRADER=1` (deploy/session/session.env, deploy/mainnet/mainnet.env). Le garde reste, en
    #: profondeur.

    {"property": "L1", "file": T,
     "what": "la vente à la Target part au marché",
     "old": """            elif order.get("kind") == TAKE_PROFIT:""",
     "new": """            elif False:"""},

    {"property": "L1", "file": T,
     "what": "la vente à la Target n'est plus reduce-only",
     "old": """                    {"limit": {"tif": "Gtc"}}, reduce_only=True,""",
     "new": """                    {"limit": {"tif": "Gtc"}}, reduce_only=False,"""},

    {"property": "L2", "file": E,
     "what": "le prédicat « est un stop » se dédouble",
     "old": '    return isinstance(order, dict) and order.get("kind") == STOP',
     "new": '    return isinstance(order, dict) and order.get("kind") == "stopp"'},

    {"property": "L1", "file": T,
     "what": "une ligne de réponse sans `oid` est filtrée en silence",
     "old": """    oid = read_oid(row.get("oid"))
    if oid is None:
        raise _Unreadable(""",
     "new": """    oid = read_oid(row.get("oid"))
    if False:
        raise _Unreadable("""},

    {"property": "L1", "file": T,
     "what": "l'`oid` de l'accusé n'est plus lu",
     "old": '    oid = read_oid(shape.get("oid"))',
     "new": '    oid = 0'},

    {"property": "L1", "file": T,
     "what": "n'importe quel statut vaut un succès d'annulation",
     "old": '        if status == "success":',
     "new": '        if True:'},

    {"property": "L1", "file": T,
     "what": "l'annulation accepte la forme documentée d'un ENVOI",
     "old": "    if verb == CANCEL:",
     "new": "    if False:"},

    {"property": "L1", "file": T,
     "what": "plusieurs statuts passent pour un seul",
     "old": "    if not isinstance(statuses, list) or len(statuses) != 1:",
     "new": "    if not isinstance(statuses, list) or len(statuses) < 1:"},

    {"property": "L1", "file": T,
     "what": "un accusé nommant deux formes en retient une au hasard",
     "old": """    if (resting is None) == (filled is None):
        # Ni l'une ni l'autre, ou les deux : aucune forme documentée ne
        # décrit ça, et deviner laquelle compte serait choisir au hasard.
        return {"outcome": UNKNOWN,
                "why": _redact(f"accusé sans forme documentée : "
                               f"{status!r}")[:300]}

    shape = resting if resting is not None else filled""",
     "new": """    shape = resting if resting is not None else (filled or {})"""},

    {"property": "L1", "file": T,
     "what": "une réponse de positions illisible redevient une absence",
     "old": """    if not isinstance(entries, list):""",
     "new": """    if False:"""},

    {"property": "L1", "file": T,
     "what": "une ligne sans coin est rendue anonyme",
     "old": """    coin = row.get("coin")
    if not isinstance(coin, str) or not coin:""",
     "new": """    coin = row.get("coin")
    if False:"""},

    {"property": "L1", "file": E,
     "what": "le rapport de réconciliation est tenu à côté du journal",
     "old": """                "undetermined_coins": sorted(
                    _derive(self.journal.read())["undetermined_coins"])}""",
     "new": """                "undetermined_coins": sorted(
                    murky | {d["coin"] for d in drift})}"""},

    {"property": "L1", "file": T,
     "what": "une consultation sans `oid` est quand même exploitée",
     "old": """    if oid is None:
        # Sans `oid`, la réponse ne rattache l'ordre à RIEN : ni aux ordres
        # ouverts, ni aux exécutions. Elle n'est donc pas exploitable.
        return {"outcome": UNKNOWN,
                "why": "réponse sans `oid` exploitable"}""",
     "new": """    if False:
        return {"outcome": UNKNOWN,
                "why": "réponse sans `oid` exploitable"}"""},

    {"property": "L1", "file": T,
     "what": "une réponse de consultation inattendue devient un REFUS",
     "old": """    if outer != "order":
        return {"outcome": UNKNOWN,""",
     "new": """    if outer != "order":
        return {"outcome": REJECTED,"""},

    {"property": "P4", "file": T,
     "what": "seul le statut de surface est lu",
     "old": '    if isinstance(status, dict) and status.get("error"):',
     "new": '    if False:'},

    {"property": "L1", "file": T,
     "what": "une enveloppe inattendue redevient un REFUS",
     "old": """    if str(response.get("status")) != "ok":
        # §2ter.4.2 : le rejet positif d'un envoi a UNE forme, et une seule
        # — `statuses[i].error` sans `oid`. Une enveloppe qu'on ne
        # comprend pas n'est pas cette forme. La ranger dans « refusé »
        # LIBÈRE le coin et autorise une entrée nouvelle, sur un ordre qui
        # a très bien pu partir.
        return {"outcome": UNKNOWN,""",
     "new": """    if str(response.get("status")) != "ok":
        return {"outcome": REJECTED,"""},

    {"property": "L1", "file": T,
     "what": "un refus portant une identité d'exchange reste un refus",
     "old": """        if _names_an_order(status):""",
     "new": """        if False:"""},

    {"property": "L1", "file": T,
     "what": "l'identité d'un refus n'est cherchée que dans ses formes",
     "old": """    if read_oid(status.get("oid")) is not None:
        return True""",
     "new": """    if False:
        return True"""},

    {"property": "L1", "file": T,
     "what": "une exécution à l'envoi sans quantité passe quand même",
     "old": """            out["filled_qty"] = _quantity(shape.get("totalSz"),
                                          "exécution à l'envoi")
        except _Unreadable as exc:
            return {"outcome": UNKNOWN, "why": _redact(str(exc))[:300]}""",
     "new": """            out["filled_qty"] = _quantity(shape.get("totalSz"),
                                          "exécution à l'envoi")
        except _Unreadable:
            pass"""},

    {"property": "L1", "file": T,
     "what": "une taille de ligne qui n'en est pas une est acceptée",
     "old": """    number = read_quantity(_size(value))
    if number is None:""",
     "new": """    number = _size(value)
    if False:"""},

    {"property": "L1", "file": T,
     "what": "un booléen redevient une taille",
     "old": """    if isinstance(value, bool):
        raise _Unreadable(f"taille booléenne : {value!r}")""",
     "new": """    if False:
        raise _Unreadable(f"taille booléenne : {value!r}")"""},

    {"property": "L1", "file": T,
     "what": "l'accusé reprend son propre chemin de conversion (constat QA)",
     "old": """            out["filled_qty"] = _quantity(shape.get("totalSz"),
                                          "exécution à l'envoi")""",
     "new": """            out["filled_qty"] = read_quantity(
                float(shape.get("totalSz")))
            if out["filled_qty"] is None:
                raise _Unreadable("sans quantité")"""},

    {"property": "L1", "file": E,
     "what": "une taille de ligne nulle échappe au refus (constat QA)",
     "old": '        if got is not None and read_quantity(got) is None:',
     "new": '        if got is not None and read_quantity(got) is None '
            'and got != 0:'},

    {"property": "L1", "file": E,
     "what": "une quantité exécutée inexploitable est prise pour un nombre",
     "old": """    if not math.isfinite(number) or number <= 0:
        return None""",
     "new": """    if False:
        return None"""},

    {"property": "L1", "file": E,
     "what": "une quantité exécutée non numérique passe pour une taille",
     "old": """    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or number <= 0:""",
     "new": """    if False:
        return None
    number = float(value)
    if not math.isfinite(number) or number <= 0:"""},

    {"property": "L1", "file": E,
     "what": "une position rangée sous un nom qui n'en est pas un passe",
     "old": """        coin = row.get("coin")
        if not isinstance(coin, str) or not coin:
            raise ExecutionRefusal(""",
     "new": """        coin = row.get("coin")
        if False:
            raise ExecutionRefusal("""},
    {"property": "P4", "file": T,
     "what": "une taille de position illisible redevient une absence",
     "old": """        net = _size(position.get("szi"))
        if not net:""",
     "new": """        try:
            net = _size(position.get("szi"))
        except _Unreadable:
            net = 0.0
        if not net:"""},

    {"property": "P4", "file": T,
     "what": "une ligne d'ordre non conforme est filtrée en silence",
     "old": """        if not isinstance(row, dict):
            raise _Unreadable(f"ligne d'ordre illisible : {type(row).__name__}")""",
     "new": """        if not isinstance(row, dict):
            continue"""},

    {"property": "P4", "file": T,
     "what": "un historique plafonné est rendu comme s'il prouvait l'absence",
     "old": """    if len(history) >= FILLS_CAP:
        return None""",
     "new": """    if False:
        return None"""},

    {"property": "P5", "file": E,
     "what": "le garde du coin indéterminé saute",
     "old": """        if coin in state["undetermined_coins"]:
            raise ExecutionRefusal(""",
     "new": """        if False:
            raise ExecutionRefusal("""},

    {"property": "P5", "file": E,
     "what": "la sortie se dimensionne sur NOTRE livre, pas sur l'exchange",
     "old": """        reading = self.reading()
        net = None
        for row in reading["positions"]:""",
     "new": """        reading = {"positions": [{"coin": coin,
                                  "net": self.exposure().get(coin, 0.0)}]}
        net = None
        for row in reading["positions"]:"""},

    {"property": "L2", "file": F,
     "what": "la mise à plat relit l'exchange par son propre chemin",
     "old": """            return self.executor.reading()["positions"]""",
     "new": """            return self.executor.transport.snapshot().get("positions")"""},

    {"property": "P6", "file": E,
     "what": "le signe est repris une seconde fois sur reduce_only",
     "old": '            _move(order, order["coin"], got * order["side"])',
     "new": '            _move(order, order["coin"], got * order["side"]\n'
            '                  * (-1 if order["reduce_only"] else 1))'},

    {"property": "P6", "file": E,
     "what": "le stop repart dans le SENS de la position",
     "old": """        return self._send(cloid=cloid, coin=coin,
                          side=-1 if net > 0 else 1, qty=abs(net),
                          boundary=boundary, intent="protect",""",
     "new": """        return self._send(cloid=cloid, coin=coin,
                          side=1 if net > 0 else -1, qty=abs(net),
                          boundary=boundary, intent="protect","""},

    {"property": "P6", "file": T,
     "what": "reduce_only n'atteint plus le SDK",
     "old": '                    reduce_only=bool(order.get("reduce_only")))',
     "new": '                    reduce_only=False)'},

    {"property": "P7", "file": E,
     "what": "un ordre clos perd la quantité qu'il a exécutée",
     "old": """        elif event == "closed":
            order["closed"] = line.get("reason") or "closed\"""",
     "new": """        elif event == "closed":
            order["closed"] = line.get("reason") or "closed"
            net[order["coin"]] = (net.get(order["coin"], 0.0)
                                  - order["filled"] * order["side"])
            order["filled"] = 0.0"""},

    {"property": "P8", "file": E,
     "what": "le renvoi d'un identifiant déjà connu redevient permis",
     "old": """        if cloid in state["orders"]:
            raise ExecutionRefusal(""",
     "new": """        if False:
            raise ExecutionRefusal("""},

    {"property": "L2", "file": E,
     "what": "le coupe-circuit armé laisse partir une exposition nouvelle",
     "old": '        if not reduce_only and _derive(self.journal.read())["blocked"]:',
     "new": '        if False:'},

    {"property": "L2", "file": E,
     "what": "le garde du coupe-circuit s'applique aussi au reduce-only",
     "old": '        if not reduce_only and _derive(self.journal.read())["blocked"]:',
     "new": '        if _derive(self.journal.read())["blocked"]:'},

    {"property": "L2", "file": E,
     "what": "`unblock` n'existe plus : le blocage ne se lève jamais",
     "old": '            blocked = event == "block"',
     "new": '            blocked = True'},

    {"property": "L2", "file": E,
     "what": "une annulation acceptée reclôt l'ordre sans réconciliation",
     "old": """        if outcome == ACCEPTED:""",
     "new": """        if outcome == ACCEPTED:
            self.journal.append({"event": "closed", "cloid": cloid,
                                 "coin": order["coin"], "reason": "cancelled",
                                 "candidate": self.candidate})"""},

    {"property": "L2", "file": E,
     "what": "le coupe-circuit n'est plus armé par défaut",
     "old": """    blocked = True""",
     "new": """    blocked = False"""},

    {"property": "L2", "file": F,
     "what": "le contrôle des `oid` connus omet les reduce-only",
     "old": """            if not (order["phase"] == RECONCILED and not order["undetermined"]))""",
     "new": """            if not order["reduce_only"]
            and not (order["phase"] == RECONCILED
                     and not order["undetermined"]))"""},

    {"property": "L2", "file": F,
     "what": "un journal illisible laisse le coupe-circuit désarmé",
     "old": """        except ExecutionRefusal:
            return True""",
     "new": """        except ExecutionRefusal:
            return False"""},

    {"property": "L2", "file": F,
     "what": "l'armement ne précède plus la neutralisation",
     "old": """        self.arm(why)                                             # (a)
        report = {"armed": True,""",
     "new": """        report = {"armed": True,"""},

    {"property": "L2", "file": F,
     "what": "un ordre clos sort de l'inventaire sans être réconcilié",
     "old": """            if order["phase"] == RECONCILED and not order["undetermined"]:""",
     "new": """            if order["closed"] or (order["phase"] == RECONCILED
                                   and not order["undetermined"]):"""},

    {"property": "L2", "file": F,
     "what": "une intention reduce-only entre dans l'inventaire",
     "old": """            if order["reduce_only"]:
                continue                     # ne peut que réduire""",
     "new": """            if False:
                continue                     # ne peut que réduire"""},

    {"property": "L2", "file": F,
     "what": "la lecture qui conclut précède la neutralisation",
     "old": """        for cloid in report["inventory"]:                         # (c)
            self._neutralise(cloid)

        reading = self._reconcile()                               # (d)""",
     "new": """        reading = self._reconcile()                               # (d)
        for cloid in report["inventory"]:                         # (c)
            self._neutralise(cloid)"""},

    {"property": "L2", "file": F,
     "what": "un `oid` connu non réconcilié n'empêche plus de déclarer plat",
     "old": """        if report["outstanding"] or report["undetermined_coins"]:
            return report""",
     "new": """        if report["undetermined_coins"]:
            return report"""},

    {"property": "L2", "file": F,
     "what": "un coin absent de la lecture est lu comme plat",
     "old": """        for row in rows:
            if row.get("coin") == coin:
                return row.get("net")
        return UNDETERMINED""",
     "new": """        for row in rows:
            if row.get("coin") == coin:
                return row.get("net")
        return 0.0"""},

    {"property": "L2", "file": F,
     "what": "une lecture inexploitable n'empêche plus de déclarer plat",
     "old": """        if positions is None:
            return report                    # lecture inexploitable""",
     "new": """        if positions is None:
            positions = []"""},

    {"property": "L2", "file": F,
     "what": "une protection est présumée en place sans la relire",
     "old": """            if seen["category"] == STATUS_LIVE:
                out.add(order["coin"])""",
     "new": """            out.add(order["coin"])"""},

    {"property": "L2", "file": F,
     "what": "un battement absent n'est plus un battement périmé",
     "old": """        last = self.last_beat()
        return last is None or (self._now() - last) > self.cadence_s""",
     "new": """        last = self.last_beat()
        return last is not None and (self._now() - last) > self.cadence_s"""},

    {"property": "L2", "file": F,
     "what": "une protection non établie ne déclenche plus la mise à plat",
     "old": """        if overdue:
            report["flat_report"] = self.flatten(""",
     "new": """        if False:
            report["flat_report"] = self.flatten("""},

    {"property": "L3", "file": G,
     "what": "la porte rend PASS sans avoir appelé",
     "old": """        if self._withdrawal is None:
            return self._out(NOT_RUN, "aucun adaptateur de retrait — l'appel "
                                      "n'a pas eu lieu")""",
     "new": """        if self._withdrawal is None:
            return self._out(REFUSED, "rien à appeler")"""},

    {"property": "L3", "file": G,
     "what": "un contrôle qui n'a pas pu s'exécuter devient un refus",
     "old": """            # Clé, SDK, réseau ou compte absents : rien n'a été demandé à
            # l'exchange. Ce n'est aucune des issues, et surtout pas PASS.
            return self._on_the_same_bytes(self._out(NOT_RUN, str(exc)))""",
     "new": """            return self._on_the_same_bytes(
                self._out(REFUSED_PERMISSION, str(exc)))"""},

    {"property": "L3", "file": G,
     "what": "une exception pendant l'appel devient un refus",
     "old": """            return self._on_the_same_bytes(
                self._out(UNKNOWN, f"{type(exc).__name__}: {exc}"))""",
     "new": """            return self._on_the_same_bytes(
                self._out(REFUSED_PERMISSION, f"{type(exc).__name__}: {exc}"))"""},

    {"property": "L3", "file": G,
     "what": "une réponse illisible devient un refus",
     "old": """        if not isinstance(answer, dict) or "status" not in answer:
            return self._out(UNKNOWN, f"réponse illisible : {answer!r}")""",
     "new": """        if not isinstance(answer, dict) or "status" not in answer:
            return self._out(REFUSED, f"réponse illisible : {answer!r}")"""},

    {"property": "L3", "file": G,
     "what": "une enveloppe de refus sans raison suffit",
     "old": """        if not isinstance(body, str) or not body.strip():""",
     "new": """        if False:"""},

    {"property": "L3", "file": G,
     "what": "une enveloppe inconnue vaut un refus de permission",
     "old": """        if status != "err":
            return self._out(UNKNOWN, f"enveloppe inattendue : {answer!r}")""",
     "new": """        if status != "err":
            return self._out(REFUSED_PERMISSION, f"{answer!r}")"""},

    {"property": "L3", "file": G,
     "what": "une enveloppe `ok` portant une erreur passe pour une acceptation",
     "old": """            if _carries_an_error(body):""",
     "new": """            if False:"""},

    {"property": "L3", "file": G,
     "what": "un retrait ACCEPTÉ passe pour un refus",
     "old": """        return self._out(ACCEPTED, "l'exchange n'a pas refusé le retrait")""",
     "new": """        return self._out(REFUSED, "l'exchange n'a pas refusé le retrait")"""},

    {"property": "L3", "file": G,
     "what": "le secret n'est plus masqué dans le rapport",
     "old": """                "why": _redact(str(why))[:300]}""",
     "new": """                "why": str(why)[:300]}"""},

    {"property": "L3", "file": G,
     "what": "un journal illisible ne bloque plus la porte",
     "old": """        except ExecutionRefusal:
            return None""",
     "new": """        except ExecutionRefusal:
            return []"""},

    {"property": "L3", "file": G,
     "what": "l'absence de journal vaut absence d'INCONNU",
     "old": """        if self.journal_path is None:
            return None""",
     "new": """        if self.journal_path is None:
            return []"""},

    # RETIRÉE EN L3-1, et il faut dire pourquoi : « un INCONNU résiduel
    # n'empêche plus la porte d'être verte » ne peut plus être TUÉE. La
    # politique de production est vide, donc la porte ne peut jamais rendre
    # `REFUSED_PERMISSION`, donc `green` est faux quelle que soit la seconde
    # condition — la branche est inatteignable. Une mutation qu'aucun test
    # ne peut faire rougir est un faux négatif dans la campagne, pas une
    # preuve. La condition reste dans le code parce qu'elle est normative
    # (§2quater.2.3 (c)) ; elle redeviendra mesurable le jour où la
    # politique portera une entrée, ou avec les relectures de solde de L3-2.

    # ------------------------------------------------------------------
    # LE SOCLE DE VALIDATION — une mutation par propriété.
    # ------------------------------------------------------------------

    {"property": "L4", "file": V,
     "what": "un champ obligatoire absent ne se voit plus",
     "old": """    return [c for c in champs if c not in decision]""",
     "new": """    return []"""},

    {"property": "L4", "file": V,
     "what": "seul le premier champ absent est rendu",
     "old": """    return [c for c in champs if c not in decision]""",
     "new": """    return [c for c in champs if c not in decision][:1]"""},

    {"property": "L4", "file": V,
     "what": "ce qui n'est pas un objet passe pour complet",
     "old": """    if not isinstance(decision, dict):
        return list(champs)""",
     "new": """    if False:
        return list(champs)"""},

    {"property": "L4", "file": V,
     "what": "`sha` n'est plus exigé pour publier",
     "old": """PUBLIABLE = DECISION + ("sha",)""",
     "new": """PUBLIABLE = DECISION"""},

    {"property": "L4", "file": V,
     "what": "publier cesse d'exiger un champ que décider exige",
     "old": """PUBLIABLE = DECISION + ("sha",)""",
     "new": """PUBLIABLE = DECISION[:-1] + ("sha",)"""},

    {"property": "L4", "file": V,
     "what": "la borne basse de la fenêtre devient exclue",
     "old": """        return decision["not_before"] <= maintenant <= decision["not_after"]""",
     "new": """        return decision["not_before"] < maintenant <= decision["not_after"]"""},

    {"property": "L4", "file": V,
     "what": "la borne haute de la fenêtre devient exclue",
     "old": """        return decision["not_before"] <= maintenant <= decision["not_after"]""",
     "new": """        return decision["not_before"] <= maintenant < decision["not_after"]"""},

    {"property": "L4", "file": V,
     "what": "une fenêtre sans borne est réputée ouverte",
     "old": """    if manquants(decision, ("not_before", "not_after")):
        return False""",
     "new": """    if False:
        return False"""},

    {"property": "L4", "file": V,
     "what": "des bornes incomparables rendent un verdict inventé",
     "old": """    except TypeError:
        return False""",
     "new": """    except TypeError:
        return True"""},

    # ------------------------------------------------------------------
    # LE JOURNAL SÉCURISÉ (L4a-1 T1b-i) — une mutation par propriété.
    # ------------------------------------------------------------------

    {"property": "L4", "file": J,
     "what": "a registry's verified bytes are trusted by their length alone",
     "old": """            and hashlib.sha256(octets[:deja[0]]).digest() == deja[1]):""",
     "new": """            ):"""},

    {"property": "L4", "file": J,
     "what": "a registry's new lines are chained from the genesis, not from its last verified line",
     "old": """        lignes, precedent, debut = list(deja[2]), (deja[2][-1]["sha"] if deja[2] else GENESIS), deja[0]""",
     "new": """        lignes, precedent, debut = list(deja[2]), GENESIS, deja[0]"""},

    {"property": "L4", "file": J,
     "what": "a display's copy of a registry ignores a line appended",
     "old": """        cle = (str(chemin), st.st_mtime_ns, st.st_size)""",
     "new": """        cle = str(chemin)"""},

    {"property": "L4", "file": J,
     "what": "le verrou attend son tour au lieu de refuser",
     "old": """            fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)""",
     "new": """            fcntl.flock(self._fd, fcntl.LOCK_EX)"""},

    {"property": "L4", "file": J,
     "what": "le verrou est rendu aussitôt après avoir été pris",
     "old": """        except OSError as exc:
            os.close(self._fd)""",
     "new": """        except OSError as exc:
            pass
        if True:
            os.close(self._fd)"""},

    {"property": "L4", "file": J,
     "what": "le chemin est jugé sur son texte, pas sur l'inode",
     "old": """    return Path(os.path.realpath(str(path)))""",
     "new": """    return Path(str(path))"""},

    {"property": "L4", "file": J,
     "what": "un worktree cesse d'être un arbre git",
     "old": """        if (parent / ".git").exists():""",
     "new": """        if (parent / ".git").is_dir():"""},

    {"property": "L4", "file": J,
     "what": "un registre sous un arbre git est accepté",
     "old": """        if inside_a_git_tree(chemin):""",
     "new": """        if False:"""},

    {"property": "L4", "file": J,
     "what": "l'ajout remplace le journal au lieu de le prolonger",
     "old": """                      append=True)""",
     "new": """                      append=False)"""},

    {"property": "L4", "file": J,
     "what": "la ligne ne se noue plus à la précédente",
     "old": """        precedent = etat["last"]""",
     "new": """        precedent = GENESIS"""},

    # LE JOURNAL LU EN FLUX (2026-11-17) : la lecture qui ne garde aucune ligne, et la fin de chaîne d'un ajout.
    {"property": "L4", "file": J,
     "what": "an append trusts the bytes it verified by their length alone",
     "old": """        if deja is not None and _prefix(fichier, deja[0], empreinte) == deja[1]:""",
     "new": """        if deja is not None and _prefix(fichier, deja[0], empreinte) is not None:"""},

    {"property": "L4", "file": J,
     "what": "an append chains the lines after its known end from the genesis",
     "old": """            numero, precedent = deja[2], deja[3]""",
     "new": """            numero, precedent = deja[2], GENESIS"""},

    {"property": "L4", "file": J,
     "what": "a fold that hands its lines skips the ones already verified",
     "old": """        deja = _TIPS.get(str(chemin)) if apply is None else None""",
     "new": """        deja = _TIPS.get(str(chemin))"""},

    {"property": "L4", "file": J,
     "what": "a fold raises its caller's error before the chain is judged",
     "old": """                        erreur = exc""",
     "new": """                        raise"""},

    {"property": "L4", "file": J,
     "what": "a fold swallows its caller's error",
     "old": """    if erreur is not None:
        raise erreur""",
     "new": """    if False:
        raise erreur"""},

    {"property": "L4", "file": J,
     "what": "a fold cuts its texts at the byte newline only, not as a read does",
     "old": """        yield from brut.decode("utf-8", errors="replace").splitlines(keepends=True)""",
     "new": """        yield brut.decode("utf-8", errors="replace")"""},

    {"property": "L4", "file": J,
     "what": "the next link is read back from the line once its caller had it",
     "old": """        numero, precedent = numero + 1, ligne["sha"]
        yield ligne""",
     "new": """        yield ligne
        numero, precedent = numero + 1, ligne["sha"]"""},

    {"property": "L4", "file": J,
     "what": "a read's chain end counts none of its lines",
     "old": """    _TIPS[str(chemin)] = (taille, empreinte, len(lignes), lignes[-1]["sha"] if lignes else GENESIS)""",
     "new": """    _TIPS[str(chemin)] = (taille, empreinte, 0, lignes[-1]["sha"] if lignes else GENESIS)"""},

    {"property": "L4", "file": J,
     "what": "une empreinte fausse passe pour intacte",
     "old": """        if ligne["sha"] != _sha(ligne):""",
     "new": """        if False:"""},

    {"property": "L4", "file": J,
     "what": "un maillon qui ne rattache pas passe pour intact",
     "old": """        if ligne["seq"] != numero or ligne["prev_sha256"] != precedent:""",
     "new": """        if False:"""},

    {"property": "L4", "file": J,
     "what": "une fin tronquée est avalée au lieu d'être indéterminée",
     "old": """        if not texte.endswith("\\n"):""",
     "new": """        if False:"""},

    {"property": "L4", "file": J,
     "what": "un fichier absent devient un journal vide",
     "old": """    if not chemin.is_file():
        return {"verdict": ABSENT, "lines": (), "why": f"aucun fichier en {chemin}"}""",
     "new": """    if not chemin.is_file():
        return {"verdict": INTACT, "lines": (), "why": ""}"""},

    {"property": "L4", "file": J,
     "what": "un écrivain fermé écrit encore",
     "old": """        if self._fd is None:
            raise ExecutionRefusal(""",
     "new": """        if False:
            raise ExecutionRefusal("""},

    {"property": "L4", "file": J,
     "what": "on ajoute à une chaîne qu'on ne sait pas lire",
     "old": """        if etat["verdict"] != INTACT:""",
     "new": """        if False:"""},

    {"property": "L4", "file": J,
     "what": "le hash de ligne cesse d'exclure `sha`",
     "old": """    corps = {k: v for k, v in ligne.items() if k != "sha"}""",
     "new": """    corps = dict(ligne)"""},

    # ------------------------------------------------------------------
    # LA FICHE D'INTENTION (L4a-1 T1a) — une mutation par propriété.
    #
    # Aucune n'a besoin d'un double : la fiche est une fonction de valeurs
    # vers des valeurs, et chaque propriété se tue par un cas de valeur.
    # ------------------------------------------------------------------

    {"property": "L4", "file": N,
     "what": "la liste blanche accepte un champ de trop",
     "old": """    for nom in sorted(vus - attendus - set(PREPARED)):
        refus.append(f"champ hors liste blanche : {nom!r}")""",
     "new": """    for nom in sorted(()):
        refus.append(f"champ hors liste blanche : {nom!r}")"""},

    {"property": "L4", "file": N,
     "what": "un champ absent de la fiche passe",
     "old": """    for nom in sorted(attendus - vus):
        refus.append(f"champ absent de la fiche : {nom!r}")""",
     "new": """    for nom in sorted(()):
        refus.append(f"champ absent de la fiche : {nom!r}")"""},

    {"property": "L4", "file": N,
     "what": "« perte maximale » entre dans le schéma",
     "old": """    "side", "stop_rule", "unbounded_residual",""",
     "new": """    "side", "stop_rule", "unbounded_residual", "max_loss","""},

    {"property": "L4", "file": N,
     "what": "l'arrondi du prix change de sens",
     "old": """                       rounding=ROUND_FLOOR if achat else ROUND_CEILING)""",
     "new": """                       rounding=ROUND_CEILING if achat else ROUND_FLOOR)"""},

    {"property": "L4", "file": N,
     "what": "l'arrondi du prix devient « au plus proche »",
     "old": """    px = brut.quantize(Decimal(1).scaleb(-decimales),
                       rounding=ROUND_FLOOR if achat else ROUND_CEILING)""",
     "new": """    px = brut.quantize(Decimal(1).scaleb(-decimales))"""},

    {"property": "L4", "file": N,
     "what": "les deux contraintes de précision ne se composent plus",
     "old": """    decimales = min(max(SIGNIFICANT - chiffres, 0), DECIMAL_BUDGET - sz_decimals)""",
     "new": """    decimales = max(max(SIGNIFICANT - chiffres, 0), DECIMAL_BUDGET - sz_decimals)"""},

    {"property": "L4", "file": N,
     "what": "un entier cesse d'être admis",
     "old": """    decimales = min(max(SIGNIFICANT - chiffres, 0), DECIMAL_BUDGET - sz_decimals)""",
     "new": """    decimales = min(SIGNIFICANT - chiffres, DECIMAL_BUDGET - sz_decimals)"""},

    {"property": "L4", "file": N,
     "what": "les zéros de tête redeviennent des chiffres significatifs",
     "old": """    chiffres = brut.adjusted() + 1""",
     "new": """    chiffres = max(brut.adjusted() + 1, 0)"""},

    {"property": "L4", "file": N,
     "what": "l'écart de proposition disparaît",
     "old": """SPREAD = Decimal("0.005")""",
     "new": """SPREAD = Decimal("0")"""},

    {"property": "L4", "file": N,
     "what": "un prix de marque non exploitable devient un prix",
     "old": """    if not math.isfinite(mark_px) or mark_px <= 0:
        return None""",
     "new": """    if False:
        return None"""},

    {"property": "L4", "file": N,
     "what": "un `szDecimals` hors bornes est accepté",
     "old": """    if not 0 <= sz_decimals <= DECIMAL_BUDGET:
        return None""",
     "new": """    if False:
        return None"""},

    {"property": "L4", "file": N,
     "what": "le hash cesse d'exclure le champ `hash`",
     "old": """    corps = {k: v for k, v in fiche.items() if k != "hash"}""",
     "new": """    corps = dict(fiche)"""},

    {"property": "L4", "file": N,
     "what": "le scellage modifie la fiche qu'on lui donne",
     "old": """    scellee = dict(fiche)
    scellee["hash"] = canonical_hash(scellee)""",
     "new": """    scellee = fiche
    scellee["hash"] = canonical_hash(scellee)"""},

    {"property": "L4", "file": N,
     "what": "une fiche non conforme est scellée quand même",
     "old": """    refus = validate(fiche)
    if refus:
        raise ValueError("; ".join(refus))""",
     "new": """    refus = validate(fiche)
    if False:
        raise ValueError("; ".join(refus))"""},

    # ------------------------------------------------------------------
    # LA FRONTIÈRE `Cloid` — une mutation par famille d'appel.
    #
    # Chacune reproduit le défaut qui a tué `testnet-2026-09-11-02` :
    # une chaîne là où le SDK exige un objet, et un `reduce_only` que
    # `market_open` n'accepte pas. Sans son test nommé, chacune survit.
    # ------------------------------------------------------------------

    {"property": "L3", "file": W,
     "what": "le `cloid` d'un ordre repart en chaîne vers le SDK",
     "old": """            reduce_only=reduce_only, cloid=_cloid(cloid), builder=builder)""",
     "new": """            reduce_only=reduce_only, cloid=cloid, builder=builder)"""},

    {"property": "L3", "file": W,
     "what": "le `cloid` d'une ouverture au marché repart en chaîne",
     "old": """                name, is_buy, sz, px, slippage, cloid=_cloid(cloid),
                builder=builder)""",
     "new": """                name, is_buy, sz, px, slippage, cloid=cloid,
                builder=builder)"""},

    {"property": "L3", "file": W,
     "what": "le `cloid` d'une mise à plat repart en chaîne",
     "old": """            name, is_buy, sz, agressif, {"limit": {"tif": "Ioc"}},
            reduce_only=True, cloid=_cloid(cloid), builder=builder)""",
     "new": """            name, is_buy, sz, agressif, {"limit": {"tif": "Ioc"}},
            reduce_only=True, cloid=cloid, builder=builder)"""},

    {"property": "L3", "file": W,
     "what": "le `cloid` d'une annulation repart en chaîne",
     "old": """        return self._signataire.cancel_by_cloid(name, _cloid(cloid))""",
     "new": """        return self._signataire.cancel_by_cloid(name, cloid)"""},

    {"property": "L3", "file": W,
     "what": "une mise à plat part comme une ouverture — l'exposition double",
     "old": """            reduce_only=True, cloid=_cloid(cloid), builder=builder)""",
     "new": """            reduce_only=False, cloid=_cloid(cloid), builder=builder)"""},

    {"property": "L3", "file": W,
     "what": "le sens d'une mise à plat est inversé",
     "old": """        agressif = signataire._slippage_price(name, is_buy, slippage, px)
        answer = signataire.order(
            name, is_buy, sz, agressif,""",
     "new": """        agressif = signataire._slippage_price(name, is_buy, slippage, px)
        answer = signataire.order(
            name, not is_buy, sz, agressif,"""},

    {"property": "L3", "file": W,
     "what": "le prix agressif d'une mise à plat ignore le `px` fourni",
     "old": """        agressif = signataire._slippage_price(name, is_buy, slippage, px)""",
     "new": """        agressif = signataire._slippage_price(name, is_buy, slippage, None)"""},

    {"property": "L3", "file": W,
     "what": "le glissement par défaut est recopié au lieu d'être lu",
     "old": """            slippage = signataire.DEFAULT_SLIPPAGE""",
     "new": """            slippage = 0.01"""},

    {"property": "L3", "file": W,
     "what": "une ouverture au marché transmet le `reduce_only` que le SDK refuse",
     "old": """        if not reduce_only:
            return signataire.market_open(""",
     "new": """        if True:
            return signataire.market_open("""},

    {"property": "L3", "file": W,
     "what": "le chemin de production n'est plus enveloppé",
     "old": """        self._signer = _CloidSigner(super()._signing())
        return self._signer""",
     "new": """        self._signer = super()._signing()
        return self._signer"""},

    {"property": "L3", "file": W,
     "what": "un signataire injecté est enveloppé quand même",
     "old": """        if self._signer is not None:
            return super()._signing()""",
     "new": """        if False:
            return super()._signing()"""},

    {"property": "L3", "file": W,
     "what": "la quantité d'une mise à plat est réécrite",
     "old": """            name, is_buy, sz, agressif, {"limit": {"tif": "Ioc"}},""",
     "new": """            name, is_buy, sz * 2, agressif, {"limit": {"tif": "Ioc"}},"""},

    {"property": "L3", "file": W,
     "what": "la mise à plat délègue le sens à `market_close`",
     "old": """        agressif = signataire._slippage_price(name, is_buy, slippage, px)
        answer = signataire.order(""",
     "new": """        signataire.market_close(name, sz, px, slippage, cloid=_cloid(cloid))
        agressif = signataire._slippage_price(name, is_buy, slippage, px)
        answer = signataire.order("""},

    {"property": "L3", "file": W,
     "what": "la conversion accepte ce qui n'est pas une chaîne",
     "old": """    if not isinstance(valeur, str):
        return valeur""",
     "new": """    if True:
        return valeur"""},

    {"property": "L3", "file": W,
     "what": "un adaptateur de retrait existe sans montant déclaré",
     "old": """        if self.withdrawal_amount is None:
            return None""",
     "new": """        if False:
            return None"""},

    {"property": "L3", "file": W,
     "what": "le câblage choisit un réseau par défaut",
     "old": """    def __init__(self, *, network, account_address=None, signer=None,""",
     "new": """    def __init__(self, *, network="testnet", account_address=None, signer=None,"""},

    {"property": "L3", "file": W,
     "what": "le compte de la porte n'est plus celui du transport",
     "old": """            account=self.account, network=self.network,""",
     "new": """            account=None, network=self.network,"""},

    {"property": "L3", "file": W,
     "what": "un montant qui n'en est pas un atteint le SDK",
     "old": """        if withdrawal_amount is not None and checked is None:""",
     "new": """        if False:"""},

    {"property": "L3", "file": W,
     "what": "le montant retenu est la valeur brute, pas celle qui a été vérifiée",
     "old": """        self.withdrawal_amount = checked""",
     "new": """        self.withdrawal_amount = withdrawal_amount"""},

    {"property": "L3", "file": G,
     "what": "les champs de preuve sont recodés à côté de la constante",
     "old": """    required = EVIDENCE.get(entry.get("basis"))""",
     "new": """    required = {"documented": (), "differential": ()}.get(
        entry.get("basis"))"""},

    {"property": "L3", "file": W,
     "what": "le montant et la destination sont inversés",
     "old": """            return self._signing().withdraw_from_bridge(
                self.withdrawal_amount, self.account)""",
     "new": """            return self._signing().withdraw_from_bridge(
                self.account, self.withdrawal_amount)"""},

    {"property": "L3", "file": R,
     "what": "un commit illisible est remplacé par une valeur inventée",
     "old": """    if done.returncode != 0 or not _is_a_sha(head):
        raise ExecutionRefusal(""",
     "new": """    if False:
        raise ExecutionRefusal("""},

    {"property": "L3", "file": R,
     "what": "un « commit » qui n'a pas la forme d'un SHA est accepté",
     "old": """    return (isinstance(value, str) and len(value) == 40
            and all(c in "0123456789abcdef" for c in value.lower()))""",
     "new": """    return isinstance(value, str) and bool(value)"""},

    {"property": "L3", "file": W,
     "what": "deux chemins mènent au signataire",
     "old": """        return self._signing()

    def _signing(self):""",
     "new": """        return self.transport._signer

    def _signing(self):"""},

    {"property": "L3", "file": R,
     "what": "deux réseaux partagent les mêmes identités",
     "old": '        return f"probe:{self.network}:{self.candidate}"',
     "new": '        return f"probe:{self.candidate}"'},

    {"property": "L3", "file": R,
     "what": "l'ouverture et sa clôture partagent une identité",
     "old": """                    "cloid": client_id(etiquette, COIN, index, role),""",
     "new": """                    "cloid": client_id(etiquette, COIN, index, "open"),"""},

    {"property": "L3", "file": R,
     "what": "un scénario réemprunte l'identité d'un autre",
     "old": """BORROWS = {}""",
     "new": """BORROWS = {"flat": "repos-annule"}"""},

    {"property": "L3", "file": R,
     "what": "un scénario d'entrée n'emporte plus sa clôture reduce-only",
     "old": """    "remplissage-clos": (("open", 1, False, "kept", "Ioc"),
                         ("close", -1, True, "kept", None)),""",
     "new": """    "remplissage-clos": (("open", 1, False, "kept", "Ioc"),
                         ),"""},

    # --- addendum 1.7 : la table fermée des faits, et la prose dérivée
    {"property": "L3-R7", "file": R,
     "what": "un fait de §2ter.5 disparaît de la table fermée",
     "old": """    "repos-accuse-perdu": ("C1-repos-sans-accusé", "C3", "C4-repos"),""",
     "new": """    "repos-accuse-perdu": ("C1-repos-sans-accusé", "C4-repos"),"""},

    {"property": "L3-R7", "file": R,
     "what": "la clôture conditionnelle de la concurrence n'est plus déclarée",
     "old": """    "concurrence": (("open", 1, False, "discarded", "Ioc"),
                    ("close", -1, True, "kept", None)),""",
     "new": """    "concurrence": (("open", 1, False, "discarded", "Ioc"),),"""},

    {"property": "L3-R7", "file": R,
     "what": "la prose du plan cesse d'être dérivée de la table des faits",
     "old": """WHAT = {nom: _named(facts) for nom, facts in FACTS.items()}""",
     "new": """WHAT = {nom: facts[0] for nom, facts in FACTS.items()}"""},

    # --- objection 4 : le commit redevient une valeur qu'on annonce
    {"property": "L3", "file": R,
     "what": "le commit publié redevient une valeur qu'on annonce",
     "old": """    def __init__(self, *, candidate, network, account, run=None,
                 now=time.time):
        self.candidate = candidate
        self.network = network
        self.account = account
        self._now = now
        #: LE COMMIT N'EST PAS UN PARAMÈTRE. Il était repris tel quel : un
        #: `not-a-sha` se publiait, et un rapport pouvait annoncer un commit
        #: qui n'était pas celui du code publié. Il est LU sur l'arbre où la
        #: sonde tourne, et `_head()` refuse tout ce qui n'est pas un SHA
        #: exploitable — un rapport ne peut donc revendiquer ni un commit
        #: inexistant, ni un commit différent du code qu'il publie.
        self.commit = _head()""",
     "new": """    def __init__(self, *, candidate, network, account, commit=None,
                 run=None, now=time.time):
        self.candidate = candidate
        self.network = network
        self.account = account
        self._now = now
        #: LE COMMIT N'EST PAS UN PARAMÈTRE. Il était repris tel quel : un
        #: `not-a-sha` se publiait, et un rapport pouvait annoncer un commit
        #: qui n'était pas celui du code publié. Il est LU sur l'arbre où la
        #: sonde tourne, et `_head()` refuse tout ce qui n'est pas un SHA
        #: exploitable — un rapport ne peut donc revendiquer ni un commit
        #: inexistant, ni un commit différent du code qu'il publie.
        self.commit = commit or _head()"""},

    {"property": "L3", "file": R,
     "what": "une conclusion revient dans la sonde sous un autre nom",
     "old": """    def __init__(self, *, candidate, network, account, run=None,
                 now=time.time):""",
     "new": """    def __init__(self, *, candidate, network, account, run=None,
                 payload=None, now=time.time):"""},

    {"property": "L3", "file": R,
     "what": "une méthode publique de la sonde reprend un argument",
     "old": """    def report(self, attempt=None) -> dict:""",
     "new": """    def report(self, attempt=None, outcome=None) -> dict:"""},

    {"property": "L3", "file": R,
     "what": "une fonction publique de plus apparaît dans le module",
     "old": """def _departures(tree) -> list:""",
     "new": """def merge(answer=None):
    return answer


def _departures(tree) -> list:"""},

    {"property": "L3", "file": R,
     "what": "un paramètre de mesures revient dans le rapport",
     "old": """    def report(self, attempt=None) -> dict:""",
     "new": """    def report(self, attempt=None, measures=None) -> dict:"""},

    {"property": "L3", "file": R,
     "what": "un scénario peut valoir PASS sans tentative lue",
     "old": "NOT_MEASURED = \"non mesuré\"",
     "new": "NOT_MEASURED = \"pass\""},

    {"property": "L3", "file": R,
     "what": "le rapport se déclare complet et passé sans mesure",
     "old": """                "complete": False, "passed": False}""",
     "new": """                "complete": True, "passed": True}"""},

    {"property": "L3", "file": G,
     "what": "un paramètre de politique revient dans la porte",
     "old": """    def __init__(self, *, withdrawal, account, network, journal_path=None,
                 recorder=None, balance=None):""",
     "new": """    def __init__(self, *, withdrawal, account, network, journal_path=None,
                 recorder=None, balance=None,
                 policy={"version": 1, "entries": ()}):"""},

    {"property": "L3", "file": G,
     "what": "une politique revient dans la porte sous un autre nom",
     "old": """    def __init__(self, *, withdrawal, account, network, journal_path=None,
                 recorder=None, balance=None):""",
     "new": """    def __init__(self, *, withdrawal, account, network, journal_path=None,
                 recorder=None, balance=None,
                 rules={"version": 1, "entries": ()}):"""},

    {"property": "L3", "file": W,
     "what": "une politique revient dans le câblage sous un autre nom",
     "old": """    def __init__(self, *, network, account_address=None, signer=None,""",
     "new": """    def __init__(self, *, network, table=None, account_address=None,
                 signer=None,"""},

    {"property": "L3", "file": W,
     "what": "un paramètre de politique revient dans le câblage",
     "old": """    def __init__(self, *, network, account_address=None, signer=None,""",
     "new": """    def __init__(self, *, network, policy=None, account_address=None,
                 signer=None,"""},

    {"property": "L3", "file": G,
     "what": "l'égalité structurelle devient une sous-chaîne",
     "old": """                or normalise(entry.get("response")) != normalise(reason):""",
     "new": """                or normalise(entry.get("response")) not in normalise(reason):"""},

    {"property": "L3", "file": G,
     "what": "la politique vide rend REFUSED_PERMISSION",
     "old": """        return REFUSED_PERMISSION
    return TO_QUALIFY""",
     "new": """        return REFUSED_PERMISSION
    return REFUSED_PERMISSION"""},

    {"property": "L3", "file": G,
     "what": "une entrée sans base admise qualifie quand même",
     "old": """    required = EVIDENCE.get(entry.get("basis"))
    if required is None:
        return False""",
     "new": """    required = EVIDENCE.get(entry.get("basis"))
    if required is None:
        return True"""},

    {"property": "L3", "file": G,
     "what": "l'étiquette `basis` tient lieu de preuve",
     "old": """    return all(_is_a_sha256(entry.get(field)) if field.endswith("_sha256")
               else _text(entry.get(field)) for field in required)""",
     "new": """    return True"""},

    {"property": "L3", "file": G,
     "what": "une citation documentée sans empreinte de page suffit",
     "old": """EVIDENCE = {"documented": ("reference", "quote", "page_sha256"),""",
     "new": """EVIDENCE = {"documented": ("reference", "quote"),"""},

    {"property": "L3", "file": G,
     "what": "un protocole différentiel sans run publié suffit",
     "old": """            "differential": ("protocol", "run")}""",
     "new": """            "differential": ("protocol",)}"""},

    {"property": "L3", "file": G,
     "what": "l'empreinte de page n'est plus contrôlée comme telle",
     "old": """    return all(_is_a_sha256(entry.get(field)) if field.endswith("_sha256")""",
     "new": """    return all(_text(entry.get(field)) if field.endswith("_sha256")"""},

    {"property": "L3", "file": G,
     "what": "une entrée sans preuve est retenue quand même",
     "old": """        if not isinstance(entry, dict) or not _carries_its_evidence(entry):""",
     "new": """        if not isinstance(entry, dict):"""},

    {"property": "L3", "file": G,
     "what": "le code structuré de l'entrée n'est plus comparé",
     "old": """        if "code" in entry and str(entry["code"]) != str(code):""",
     "new": """        if False:"""},

    {"property": "L3", "file": G,
     "what": "la porte ne vérifie plus l'empreinte de la politique",
     "old": """    digest = hashlib.sha256(raw).hexdigest()
    if digest != POLICY_SHA256:
        return None""",
     "new": """    digest = hashlib.sha256(raw).hexdigest()
    if False:
        return None"""},

    {"property": "L3", "file": G,
     "what": "le verdict republie une relecture au lieu de l'instantané",
     "old": """        snapshot = self._snapshot or {}""",
     "new": """        snapshot = {"version": (active_policy() or {}).get("version"),
                    "sha256": policy_digest()}"""},

    {"property": "L3", "file": G,
     "what": "une politique qui bascule pendant l'appel conclut quand même",
     "old": """        if now == self._snapshot["bytes"]:
            return report""",
     "new": """        if True:
            return report"""},

    {"property": "L3", "file": G,
     "what": "les octets de fin sont comparés à une relecture, pas à l'instantané",
     "old": """        if now == self._snapshot["bytes"]:""",
     "new": """        if now == now:"""},

    {"property": "L3", "file": G,
     "what": "un fichier de politique illisible traverse la porte en exception",
     "old": """    try:
        raw = _POLICY_PATH.read_bytes()
    except OSError:""",
     "new": """    try:
        raw = _POLICY_PATH.read_bytes()
    except ZeroDivisionError:"""},

    # RETIRÉE, et il faut dire pourquoi : « la qualification se fait sur une
    # politique relue, pas sur l'instantané » ne peut pas être TUÉE, parce
    # que `_on_the_same_bytes` la subsume. Toute relecture qui rendrait une
    # politique DIFFÉRENTE de l'instantané suppose des octets différents ;
    # or des octets différents à la fin du contrôle rendent déjà `UNKNOWN`.
    # Les deux formes sont donc observationnellement identiques, sauf si le
    # fichier changeait puis revenait entre `_read` et le contrôle des
    # octets — deux instructions consécutives, qu'aucun appelant ne sépare.
    # Une mutation qu'aucun test ne peut faire rougir est un faux négatif
    # dans la campagne, pas une preuve. L'instantané reste ce qui qualifie,
    # parce que c'est ce qui se lit dans le code et ce que le rapport
    # publie ; ce que la campagne mesure, c'est la garantie qui l'entoure.

    {"property": "L3", "file": R,
     "what": "un arbre modifié publie quand même le commit de sa tête",
     "old": """    departures = _departures(tree)
    if departures:""",
     "new": """    departures = _departures(tree)
    if False:"""},

    {"property": "L3", "file": R,
     "what": "les chemins tolérés avalent tout l'arbre",
     "old": """WRITTEN = ("data/probe/",)""",
     "new": """WRITTEN = ("",)"""},

    {"property": "L3", "file": R,
     "what": "un répertoire non suivi est replié en une seule ligne",
     "old": """    done = subprocess.run(["git", "status", "--porcelain", "-uall"],""",
     "new": """    done = subprocess.run(["git", "status", "--porcelain"],"""},

    {"property": "L3", "file": R,
     "what": "un état d'arbre illisible vaut « rien n'a changé »",
     "old": """    if done.returncode != 0:
        raise ExecutionRefusal(
            "impossible de savoir si l'arbre correspond""",
     "new": """    if False:
        raise ExecutionRefusal(
            "impossible de savoir si l'arbre correspond"""},

    {"property": "L3", "file": G,
     "what": "la politique en mémoire, modifiable, atteint la porte",
     "old": """    return {"bytes": raw, "sha256": digest, "policy": found,""",
     "new": """    from .withdrawal_policy import POLICY
    return {"bytes": raw, "sha256": digest, "policy": POLICY,"""},

    {"property": "L3", "file": G,
     "what": "un module de politique de n'importe quelle forme est accepté",
     "old": """    if len(body) != 1 or not isinstance(body[0], ast.Assign) \\""",
     "new": """    if False \\"""},

    {"property": "L3", "file": Y,
     "what": "un octet de la politique change sans révision relue",
     "old": """POLICY = {"version": 3, "entries": (""",
     "new": """POLICY = {"version": 4, "entries": ("""},

    {"property": "L3", "file": G,
     "what": "la phrase du refus qualifié nommant une autre adresse est qualifiée",
     "old": """                or normalise(entry.get("response")) != normalise(reason):""",
     "new": """                or normalise(entry.get("response")).split(" user:")[0] \\
                != normalise(reason).split(" user:")[0]:"""},

    {"property": "P8", "file": E,
     "what": "l'identifiant client est tiré au sort à chaque tentative",
     "old": '    raw = f"{candidate}|{coin}|{boundary}|{intent}".encode("utf-8")',
     "new": '    raw = f"{candidate}|{coin}|{boundary}|{intent}|{time.time()}"'
            '.encode("utf-8")'},

    # ======================================================================
    # L3-2 — L'ENREGISTREUR, LA LECTURE D'UN RÉPERTOIRE, LA RÈGLE 6.2
    # ======================================================================

    {"property": "L3-2", "file": X,
     "what": "le schéma n'est plus fermé : un champ hors table passe",
     "old": "    unknown = sorted(set(line) - admitted)",
     "new": "    unknown = []"},

    {"property": "L3-2", "file": X,
     "what": "un booléen est admis ailleurs que sur `reduce_only`",
     "old": '                if intention and key == "reduce_only":',
     "new": "                if True:"},

    {"property": "L3-2", "file": X,
     "what": "un nom de prédicat entre dans une ligne locale",
     "old": """            if key in FORBIDDEN:
                return key""",
     "new": """            if False:
                return key"""},

    {"property": "L3-2", "file": X,
     "what": "la chaîne n'est plus nouée à la ligne précédente",
     "old": """                "prev_sha256": ("genesis" if self._last is None
                                else digest_of(self._last)),""",
     "new": '                "prev_sha256": "",'},

    {"property": "L3-2", "file": X,
     "what": "`seq` ne part plus de zéro",
     "old": """        self._seq = 0
        self._last = None
        self._lines = []""",
     "new": """        self._seq = 1
        self._last = None
        self._lines = []"""},

    {"property": "L3-2", "file": X,
     "what": "l'incarnation n'est plus tirée : deux processus se confondent",
     "old": """        self.incarnation = secrets.token_hex(16)
        self.broken = False
        self.owed_reread = False""",
     "new": """        self.incarnation = "0" * 32
        self.broken = False
        self.owed_reread = False"""},

    {"property": "L3-2", "file": X,
     "what": "une écriture impossible est avalée en silence",
     "old": """            self.broken = True
            return None
        self._seq += 1""",
     "new": """            pass
        self._seq += 1"""},

    {"property": "L3-2", "file": X,
     "what": "une réponse sans sa question est acceptée",
     "old": """        self._require_question(call_seq)
        return self._write("answer", {"call_seq": call_seq,""",
     "new": """        return self._write("answer", {"call_seq": call_seq,"""},

    {"property": "L3-2", "file": X,
     "what": "une réponse conclut du seul fait qu'elle est arrivée",
     "old": '    return _body_concludes(line.get("body"))',
     "new": "    return True"},

    {"property": "L3-2", "file": X,
     "what": "l'empreinte du corps n'est plus confrontée au corps",
     "old": """    if line.get("body_sha256") != digest_of(line.get("body")):
        return False""",
     "new": """    if False:
        return False"""},

    {"property": "L3-2", "file": X,
     "what": "une capture hors table est écrite sans refus",
     "old": '    if kind == "answer" and line["capture"] not in CAPTURES:',
     "new": '    if False and line["capture"] not in CAPTURES:'},

    {"property": "L3-2", "file": X,
     "what": "un redémarrage rouvre sans que la dernière ligne conclue",
     "old": "            and conclusive(lines[-1])}",
     "new": "            }"},

    {"property": "L3-2", "file": X,
     "what": "`withdraw` passe parmi les actions réductrices de risque",
     "old": '        if verb in REDUCING or (verb == "place" and reduce_only):',
     "new": '        if verb in REDUCING or verb == "withdraw" or (verb == "place" and reduce_only):'},

    {"property": "L3-2", "file": X,
     "what": "le retrait part avant que sa trace soit écrite",
     "old": '        asked = self._write("call", {"verb": "withdraw", "arguments": {}})',
     "new": """        attempt()
        asked = self._write("call", {"verb": "withdraw", "arguments": {}})"""},

    {"property": "L3-2", "file": X,
     "what": "le transcript brisé est rouvert en écriture",
     "old": """            neuf._frozen = True
            neuf._gate = False""",
     "new": """            neuf._frozen = False
            neuf._gate = True"""},

    {"property": "L3-2", "file": R,
     "what": "n'importe quoi passe pour un répertoire de tentative",
     "old": "    if not isinstance(attempt, PATHS):",
     "new": "    if False:"},

    {"property": "L3-2", "file": R,
     "what": "un répertoire absent se lit comme un répertoire vide",
     "old": """    if not directory.is_dir():
        raise ExecutionRefusal(
            f"répertoire de tentative introuvable : {directory}")""",
     "new": """    if not directory.is_dir():
        return {"status": ATTEMPT_NONE, "transcripts": []}"""},

    {"property": "L3-2", "file": R,
     "what": "un transcript présent mais vide se fond dans valide ou rompue",
     "old": """    if all(one["lines"] == 0 for one in found):""",
     "new": """    if False:"""},

    {"property": "L3-2", "file": G,
     "what": "le témoin est accepté sans lecteur de solde",
     "old": """        if (recorder is None) != (balance is None):""",
     "new": """        if False:"""},

    {"property": "L3-2", "file": R,
     "what": "un témoin muet se confond avec un témoin jamais branché",
     "old": """        return {"status": ATTEMPT_EMPTY, "transcripts": []}""",
     "new": """        return {"status": ATTEMPT_NONE, "transcripts": []}"""},

    {"property": "L3-2", "file": R,
     "what": "une tentative dont la chaîne ne se relit pas est dite valide",
     "old": """    return {"status": (ATTEMPT_VALID if all(one["chain"] for one in found)
                       else ATTEMPT_BROKEN),""",
     "new": '    return {"status": ATTEMPT_VALID,'},

    {"property": "L3-2", "file": G,
     "what": "la porte ignore le témoin qu'on lui a injecté",
     "old": """        if self._recorder is not None:
            return self._on_the_same_bytes(self._traced())""",
     "new": """        if False:
            return self._on_the_same_bytes(self._traced())"""},

    {"property": "L3-2", "file": G,
     "what": "un solde `withdrawable` diminué reste INCONNU",
     "old": "        if avant is not None and apres is not None and apres < avant:",
     "new": "        if False:"},

    {"property": "L3-2", "file": G,
     "what": "un solde `withdrawable` inchangé devient ACCEPTÉ",
     "old": "        if avant is not None and apres is not None and apres < avant:",
     "new": "        if True:"},

    {"property": "L3-2", "file": G,
     "what": "la réponse qu'on n'a pas pu écrire est classée quand même",
     "old": '            return self._moved(avant, apres, traced["why"])',
     "new": '            return self._read(traced["body"])'},

    {"property": "L3-2", "file": G,
     "what": "les lectures de solde ne sont plus enregistrées",
     "old": '        asked = self._recorder.call("clearinghouseState", {})',
     "new": "        asked = None"},

    {"property": "L3-2", "file": G,
     "what": "la relecture du solde après le retrait disparaît",
     "old": "        apres = self._withdrawable()",
     "new": "        apres = None"},

    # ======================================================================
    # L3-IDENTITÉ — le contrôle local, et les trois verdicts
    # ======================================================================

    {"property": "L3-IDENTITE", "file": K,
     "what": "une clé syntaxiquement inexploitable passe",
     "old": """        if mauvaise:""",
     "new": """        if False:"""},

    {"property": "L3-IDENTITE", "file": K,
     "what": "l'ordre de la courbe n'est plus une borne",
     "old": """    if scalar >= CURVE_ORDER:""",
     "new": """    if False:"""},

    {"property": "L3-IDENTITE", "file": K,
     "what": "la forme de l'adresse de compte n'est plus contrôlée",
     "old": """        if mauvaise_adresse:""",
     "new": """        if False:"""},

    {"property": "L3-IDENTITE", "file": K,
     "what": "la comparaison d'adresses redevient sensible à la casse",
     "old": """    text = str(value or "").strip().lower()""",
     "new": """    text = str(value or "").strip()"""},

    {"property": "L3-IDENTITE", "file": K,
     "what": "le message d'une dérivation ratée recopie la valeur",
     "old": """                why.append(f"la dérivation a échoué "
                           f"({type(exc).__name__}) — message masqué")""",
     "new": """                why.append(f"la dérivation a échoué : {exc}")"""},

    {"property": "L3-IDENTITE", "file": K,
     "what": "le seam de dérivation n'est plus exigé",
     "old": """    if derive is None:
        raise ExecutionRefusal(""",
     "new": """    if False:
        raise ExecutionRefusal("""},

    {"property": "L3-IDENTITE", "file": K,
     "what": "des dépendances non résolues laissent conclure `PASS`",
     "old": """    elif pas_fait:
        verdict = LOCAL_NOT_RUN""",
     "new": """    elif False:
        verdict = LOCAL_NOT_RUN"""},

    {"property": "L3-IDENTITE", "file": K,
     "what": "l'autorisation testnet se déduit des preuves locales",
     "old": """            "testnet_authorization": TESTNET_NOT_RUN}""",
     "new": """            "testnet_authorization": ("TESTNET_AUTHORIZATION_PASS"
                                      if verdict == LOCAL_PASS
                                      else TESTNET_NOT_RUN)}"""},

    {"property": "L3-IDENTITE", "file": K,
     "what": "une dépendance non épinglée est acceptée",
     "old": """        if "==" not in texte:""",
     "new": """        if False:"""},

    {"property": "L3-IDENTITE", "file": K,
     "what": "une version installée divergente est acceptée",
     "old": """        if presente != attendue:""",
     "new": """        if False:"""},

    # -- L3-PORT : le port témoin qui pilote L1 et L2 (unité B1) ----------
    #
    # La question que B1 réduit est décisionnelle : les L1 et L2 gelés
    # peuvent-ils être pilotés par un port témoin qui pose un ordre
    # `resting` sous les identités du plan ? Chaque défaut ci-dessous
    # rendrait la réponse fausse SANS que la suite change de couleur, si
    # elle n'était pas écrite pour le voir.

    {"property": "L3-PORT", "file": P,
     "what": "l'ordre `resting` redevient un ordre au marché",
     "old": """        if intention["reduce_only"]:
            try:
                return self._transport.place(order)""",
     "new": """        if True:
            try:
                return self._transport.place(order)"""},

    {"property": "L3-PORT", "file": P,
     "what": "le `tif` envoyé ne repose pas",
     "old": """                order["limit_px"], {"limit": {"tif": intention["tif"]}},""",
     "new": """                order["limit_px"], {"limit": {"tif": "Ioc"}},"""},

    {"property": "L3-PORT", "file": P,
     "what": "une ouverture hors du plan est envoyée",
     "old": """            if not order.get("reduce_only"):
                raise ExecutionRefusal(""",
     "new": """            if False:
                raise ExecutionRefusal("""},

    {"property": "L3-PORT", "file": P,
     "what": "un `reduce_only` devient un laissez-passer sans position",
     "old": """            self._within_a_fresh_position(order)""",
     "new": """            pass"""},

    {"property": "L3-PORT", "file": P,
     "what": "la sortie non planifiée ne vérifie plus le sens",
     "old": """        if abs(net) <= 0 or order.get("side", 0) * net >= 0 \\
                or quantite > abs(net) + 1e-9:""",
     "new": """        if abs(net) <= 0 or quantite > abs(net) + 1e-9:"""},

    {"property": "L3-PORT", "file": P,
     "what": "la sortie que L2 minte est refusée par la liste blanche",
     "old": """            intention = L2_EXIT""",
     "new": """            raise ExecutionRefusal("hors plan")"""},

    {"property": "L3-PORT", "file": P,
     "what": "une intention est relancée une seconde fois",
     "old": """        if order["cloid"] in self._sent:""",
     "new": """        if False:"""},

    {"property": "L3-PORT", "file": P,
     "what": "l'ordre part sans qu'aucun prix de marque ait été lu",
     "old": """            if lu["outcome"] != ACCEPTED:""",
     "new": """            if False:"""},

    {"property": "L3-PORT", "file": P,
     "what": "le prix de marque est dérivé du `midPx`",
     "old": """        pas, prix = ligne.get("szDecimals"), contexts[index].get("markPx")""",
     "new": """        pas, prix = ligne.get("szDecimals"), contexts[index].get("midPx")"""},

    {"property": "L3-PORT", "file": P,
     "what": "une réponse sans l'instrument rend un prix par défaut",
     "old": """        return {"mark_px": prix, "sz_decimals": pas}
    return None""",
     "new": """        return {"mark_px": prix, "sz_decimals": pas}
    return {"mark_px": 1.0, "sz_decimals": 4}"""},

    {"property": "L3-PORT", "file": P,
     "what": "le facteur passif n'éloigne plus le prix limite du prix lu",
     "old": """    limit = _round_price(mark_px * factor, sz_decimals)""",
     "new": """    limit = _round_price(mark_px, sz_decimals)"""},

    {"property": "L3-PORT", "file": P,
     "what": "la quantité redevient la constante refusée",
     "old": """    qty = round(multiples * pas, sz_decimals)""",
     "new": """    qty = 0.01"""},

    {"property": "L3-PORT", "file": P,
     "what": "la jointure entre le prix envoyé et sa lecture disparaît",
     "old": """                              "reference_seq": lu["seq"]})""",
     "new": """                              "reference_seq": None})"""},

    {"property": "L3-PORT", "file": P,
     "what": "le `tif` ne figure plus dans la ligne `call place`",
     "old": """            arguments.update({"qty": derive["qty"],
                              "limit_px": derive["limit_px"],
                              "tif": intention["tif"],""",
     "new": """            arguments.update({"qty": derive["qty"],
                              "limit_px": derive["limit_px"],"""},

    {"property": "L3-PORT", "file": P,
     "what": "le `role` du plan redevient le booléen `reduce_only`",
     "old": """                     "role": intention["role"],""",
     "new": """                     "reduce_only": intention["reduce_only"],"""},

    {"property": "L3-PORT", "file": P,
     "what": "un témoin brisé bloque l'appel qu'il devait témoigner",
     "old": """        except Exception:                       # noqa: BLE001
            demande = None                      # le témoin s'est marqué brisé""",
     "new": """        except Exception:                       # noqa: BLE001
            raise"""},

    {"property": "L3-PORT", "file": P,
     "what": "un témoin brisé sur la réponse remonte vers L1",
     "old": """        except Exception:                       # noqa: BLE001
            ecrite = None                       # brisé, jamais levé vers L1""",
     "new": """        except Exception:                       # noqa: BLE001
            raise"""},

    {"property": "L3-PORT", "file": P,
     "what": "la règle d'accusé `discarded` est ignorée",
     "old": """        if intention["delivery"] == "discarded":""",
     "new": """        if False:"""},

    {"property": "L3-PORT", "file": P,
     "what": "l'accusé jeté ne laisse plus de trace au témoin",
     "old": """                    self._recorder.discard(demande["seq"])""",
     "new": """                    pass"""},

    {"property": "L3-PORT", "file": P,
     "what": "le prix de marque est témoigné sous un autre verbe",
     "old": """            "metaAndAssetCtxs", {"coin": coin},""",
     "new": """            "clearinghouseState", {"coin": coin},"""},

    {"property": "L3-PORT", "file": P,
     "what": "un verbe devient dormant : il rend une forme sans appeler",
     "old": """        _demande, answer, _prouve = self._witnessed(
            "userFillsByTime", {"startTime": start_ms},
            lambda: self._transport._info(body))""",
     "new": """        _demande, answer, _prouve = self._witnessed(
            "userFillsByTime", {"startTime": start_ms}, lambda: [])"""},

    {"property": "L3-PORT", "file": P,
     "what": "la table de verbes annonce une capacité qui n'existe pas",
     "old": """         "mark", "account_mode", "agent_role")""",
     "new": """         "mark", "account_mode", "agent_role", "withdraw")"""},

    # -- le round correctif : ce que le gate qualité a nommé --------------

    {"property": "L3-PORT", "file": P,
     "what": "une ouverture part alors que la porte §6.2 est fermée",
     "old": """            if not self._recorder.may_call("place", reduce_only=False):""",
     "new": """            if False:"""},

    {"property": "L3-PORT", "file": P,
     "what": "une ouverture part sans ligne `call` durable",
     "old": """        if adds_risk and demande is None:""",
     "new": """        if False:"""},

    {"property": "L3-PORT", "file": P,
     "what": "l'ouverture n'est plus déclarée comme ajoutant du risque",
     "old": """            adds_risk=not intention["reduce_only"])""",
     "new": """            adds_risk=False)"""},

    {"property": "L3-PORT", "file": P,
     "what": "une lecture de prix non prouvée est déclarée probante",
     "old": """                "reference": REFERENCE_PROVEN if prouve
                else REFERENCE_UNPROVEN,
                "seq": demande["seq"] if prouve else None, **lu}""",
     "new": """                "reference": REFERENCE_PROVEN,
                "seq": None if demande is None else demande["seq"], **lu}"""},

    {"property": "L3-PORT", "file": P,
     "what": "une référence non probante fonde quand même l'ouverture",
     "old": """            if lu["reference"] != REFERENCE_PROVEN or lu["seq"] is None:""",
     "new": """            if False:"""},

    {"property": "L3-PORT", "file": P,
     "what": "une ligne `answer` non écrite passe pour prouvée",
     "old": """        return ecrite is not None""",
     "new": """        return True"""},

    {"property": "L3-PORT", "file": P,
     "what": "l'état brisé du témoin n'est plus visible depuis le port",
     "old": """        return bool(getattr(self._recorder, "broken", False))""",
     "new": """        return False"""},

    {"property": "L3-PORT", "file": P,
     "what": "la clôture reduce-only remonte son exception au lieu d'`UNKNOWN`",
     "old": """            except Exception as exc:            # noqa: BLE001
                # LA MÊME DOCTRINE QUE LE CHEMIN `resting`, ET C'EST LE""",
     "new": """            except Exception as exc:            # noqa: BLE001
                raise
                # LA MÊME DOCTRINE QUE LE CHEMIN `resting`, ET C'EST LE"""},

    {"property": "L3-PORT", "file": P,
     "what": "une panne de signataire consomme l'identité de l'intention",
     "old": """        self._transport._signing()""",
     "new": """        pass"""},

    {"property": "L3-PORT", "file": R,
     "what": "un scénario perd ses intentions sans que rien ne proteste",
     "old": """                for role, side, reduce_only, delivery, tif
                in INTENTIONS[nom])""",
     "new": """                for role, side, reduce_only, delivery, tif
                in ())"""},

    {"property": "L3-PORT", "file": R,
     "what": "deux champs de la table d'intentions sont intervertis",
     "old": """                    "coin": COIN, "side": side, "role": role,""",
     "new": """                    "coin": COIN, "side": -side, "role": role,"""},

    # -- la frontière de publication : ce qui en sort est du JSON ---------

    {"property": "L3-PORT", "file": R,
     "what": "le rapport publie le plan interne au lieu de sa projection",
     "old": """                "scenarios": [{**step, "status": NOT_MEASURED}
                              for step in publishable_plan(self._plan)],""",
     "new": """                "scenarios": [{**step, "status": NOT_MEASURED}
                              for step in self._plan],"""},

    {"property": "L3-PORT", "file": R,
     "what": "l'empreinte et le rapport repartent sur deux encodages",
     "old": """            json.dumps(publishable_plan(self._plan),""",
     "new": """            json.dumps(publishable_plan(self._plan)[:-1],"""},

    {"property": "L3-PORT", "file": R,
     "what": "la projection convertit au lieu de refuser",
     "old": """    raise ExecutionRefusal(
        f"{where} : {type(value).__name__} sans forme JSON native — la "
        f"frontière de publication ne convertit pas, elle refuse")""",
     "new": """    return str(value)"""},

    {"property": "L3-PORT", "file": R,
     "what": "un flottant non fini franchit la frontière",
     "old": """        if value != value or value in (float("inf"), float("-inf")):""",
     "new": """        if False:"""},

    {"property": "L3-PORT", "file": R,
     "what": "la reconnaissance des scalaires se fait par sous-classe",
     "old": """    if type(value) in _JSON_SCALARS:""",
     "new": """    if isinstance(value, _JSON_SCALARS):"""},

    {"property": "L3-PORT", "file": R,
     "what": "la projection rend les objets internes au lieu de copies",
     "old": """        return [_publishable(sub, f"{where}[{index}]")
                for index, sub in enumerate(value)]""",
     "new": """        return list(value)"""},

    {"property": "L3-PORT", "file": R,
     "what": "une clé non chaîne devient un nom de champ",
     "old": """            if type(key) is not str:""",
     "new": """            if False:"""},

    # -- L3-PILOTE : la campagne autorisée, arrêtée, réarmée (unité B2) ---

    {"property": "L3-PILOTE", "file": B,
     "what": "le mainnet n'est plus refusé avant toute dérivation",
     "old": """    if probe.network != "testnet":""",
     "new": """    if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "l'autorisation admet des champs que personne n'a relus",
     "old": """    if set(document) != set(REQUIRED_AUTHORIZATION):""",
     "new": """    if not set(REQUIRED_AUTHORIZATION) <= set(document):"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une autorisation divergente est acceptée",
     "old": """        if document[nom] != valeur:""",
     "new": """        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une autorisation hors de sa fenêtre reste valable",
     "old": """    if not debut <= maintenant <= fin:""",
     "new": """    if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une tentative déjà existante est rouverte",
     "old": """    if (Path(attempt_root) / tentative).exists():""",
     "new": """    if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "le désarmement est cherché n'importe où au lieu du dernier",
     "old": """    if dernier is None or dernier.get("event") != "unblock":""",
     "new": """    if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "un désarmement d'une autre campagne est recyclé",
     "old": """    if (dernier.get("candidate") != probe.label
            or dernier.get("run") != probe.run):""",
     "new": """    if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "l'essai à blanc construit quand même le transport",
     "old": """        if self.dry_run:
            # ESSAI À BLANC""",
     "new": """        if False:
            # ESSAI À BLANC"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une procédure manquante n'arrête plus la campagne",
     "old": """        if not self.probe.plan or manquantes:""",
     "new": """        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "le pilote recalcule un second plan au lieu de recevoir celui de B1",
     "old": """            for pas in self.probe.plan:
                self.recorder.plan_line(""",
     "new": """            for pas in R.Probe._build_the_plan(self.probe):
                self.recorder.plan_line("""},

    {"property": "L3-PILOTE", "file": B,
     "what": "un plan écrit d'avance passe pour un résultat",
     "old": """            or relu["issues"].get(nom, {}).get("calls", 0) == 0
            or relu["issues"].get(nom, {}).get("outstanding"))""",
     "new": """            )"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "un appel resté sans retour n'empêche plus de conclure",
     "old": """            if ligne["seq"] not in repondus:""",
     "new": """            if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une question de retrait sans réponse durable conclut quand même",
     "old": """        if len(reponses) != 1:""",
     "new": """        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "la porte de retrait perd son témoin",
     "old": """            recorder=self.recorder, balance=self._balance)""",
     "new": """            recorder=None, balance=None)"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "un adaptateur de retrait absent n'arrête plus l'ouverture",
     "old": """        if (not restart and self._withdrawal is None
                and self._withdrawal_amount is None):""",
     "new": """        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "l'état armé est affirmé au lieu d'être observé",
     "old": """        return bool(garde.armed())""",
     "new": """        return True"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "un coupe-circuit non observé laisse conclure `RUN`",
     "old": """        if securite["armed"] is not True:""",
     "new": """        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une chaîne illisible n'empêche plus de conclure `RUN`",
     "old": """        if not relu["chain"]:""",
     "new": """        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une mise à plat non établie laisse la campagne conclure",
     "old": """    if not verdict["flat"]:""",
     "new": """    if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "le réarmement final n'a plus lieu",
     "old": """        verdict = self.safety.flatten(""",
     "new": """        verdict = {"flat": True, "state": "flat",
                   "inventory": []} or self.safety.flatten("""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une mise à plat finale non établie laisse conclure `RUN`",
     "old": """        if securite["flat"] is not True:""",
     "new": """        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une dérive après réconciliation ne bloque plus",
     "old": """        if issue["drift"]:""",
     "new": """        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "un retrait accepté ou douteux ne bloque plus",
     "old": """        if relu["outcome"] not in EXERCISED_GATE:""",
     "new": """        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "la porte de retrait est appelée plus d'une fois",
     "old": """        self.gate_calls += 1""",
     "new": """        self.gate_calls += 1
        prelive.PreLiveGate(
            withdrawal=self._withdrawal, account=self.probe.account,
            network=self.probe.network).withdrawal_is_refused()"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "l'index n'est plus relu jusqu'à ce qu'il réponde",
     "old": """                               lambda vu: vu["category"] not in refusees)""",
     "new": """                               lambda vu: True)"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "un état non terminal passe pour une résolution",
     "old": """        return self._until(cloid, NON_TERMINAL,""",
     "new": """        return self._until(cloid, ("absent",),"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "la classification publiée reste celle de la mémoire",
     "old": """            resultat["observed"]["category"] = depuis_la_chaine""",
     "new": """            desaccords.clear()"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "l'ancre de la classification ignore l'identité",
     "old": """    if question is None or question.get("verb") != "orderStatus" \\
            or (question.get("arguments") or {}).get("cloid") != cloid:""",
     "new": """    if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "l'armement de repli est esquivé quand le journal n'existe pas",
     "old": """            garde = self._guard_on(transport)
            try:
                garde.arm("sortie avant ouverture de la tentative")""",
     "new": """            if not self.journal_path.exists():
                return {"armed": None, "flat": None, "state": "unknown"}
            garde = self._guard_on(transport)
            try:
                garde.arm("sortie avant ouverture de la tentative")"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "le garde de repli se construit hors de la frontière unique",
     "old": """            garde = self._guard_on(transport)""",
     "new": """            return {"armed": True, "flat": None, "state": "not_run"}
            garde = self._guard_on(transport)"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une borne épuisée rend l'inconnu au lieu d'arrêter",
     "old": """        lu, essai = self._wait(lambda: self._status(cloid),
                               lambda vu: vu["category"] not in refusees)
        if essai is None:""",
     "new": """        lu, essai = self._wait(lambda: self._status(cloid),
                               lambda vu: vu["category"] not in refusees)
        if False:"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "un refus d'ouverture qui n'est pas un accusé perdu est avalé",
     "old": """            if ack_is_lost and getattr(exc, "outcome", None) == "unknown":""",
     "new": """            if True:"""},

    {"property": "L3-MODE", "file": "src/openinterests/execution/wiring.py",
     "what": "l'adresse de l'agent redevient un attribut que l'objet n'a pas",
     "old": """        portefeuille = getattr(self._signing(), "wallet", None)
        adresse = getattr(portefeuille, "address", None)""",
     "new": """        adresse = getattr(self._signing(), "address", None)"""},

    {"property": "L3-MODE", "file": "src/openinterests/execution/wiring.py",
     "what": "le compte maître est pris pour l'adresse de l'agent",
     "old": """        portefeuille = getattr(self._signing(), "wallet", None)""",
     "new": """        portefeuille = self"""},

    {"property": "L3-MODE", "file": B,
     "what": "un refus de prélecture ne referme plus le désarmement",
     "old": """        self._rearm(why)
        return self._not_run(why)""",
     "new": """        return self._not_run(why)"""},

    {"property": "L3-MODE", "file": B,
     "what": "une exception avant ouverture ne referme plus le désarmement",
     "old": """            self._rearm("exception avant l'ouverture de la tentative")
            raise""",
     "new": """            raise"""},

    {"property": "L3-MODE", "file": B,
     "what": "un mode de compte autre que l'admis n'arrête plus",
     "old": """    if mode not in ACCOUNT_MODES:""",
     "new": """    if False:"""},

    {"property": "L3-MODE", "file": B,
     "what": "les modes Standard admis s'étendent à tout mode",
     "old": """ACCOUNT_MODES = (ACCOUNT_MODE, "default")""",
     "new": """ACCOUNT_MODES = (ACCOUNT_MODE, "default", "unifiedAccount")"""},

    {"property": "L3-MODE", "file": B,
     "what": "un agent rattaché à un autre compte passe",
     "old": """    if role.get("role") != "agent" or not _same_address(rattache, compte):""",
     "new": """    if False:"""},

    {"property": "L3-MODE", "file": B,
     "what": "le mode n'est plus relu avant la porte de retrait",
     "old": """            self._witness_mode("avant la porte de retrait")""",
     "new": """            pass"""},

    {"property": "L3-MODE", "file": B,
     "what": "le mode n'est plus relu à la clôture de la porte",
     "old": """            self._witness_mode("à la clôture de la porte de retrait")""",
     "new": """            pass"""},

    {"property": "L3-MODE", "file": B,
     "what": "le mode publié redevient celui de la mémoire",
     "old": """                "modes": [{"seq": seq, "value": corps}
                          for seq, corps in
                          _read_chain(lignes, "userAbstraction")],""",
     "new": """                "modes": [{"seq": 0,
                           "value": (self._preread or {}).get("mode")}],"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une position illisible ne bloque plus la concurrence",
     "old": """            raise _Blocked(f"position indéterminée : {lu.get('why')}")""",
     "new": """            return 0.0"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "des exécutions illisibles ne bloquent plus",
     "old": """        if lu["outcome"] != "accepted":
            raise _Blocked(f"les exécutions ne se relisent pas : "
                           f"{lu.get('why')}")
        return sum(1 for f in lu["fills"] if f.get("oid") == oid)""",
     "new": """        return 0"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "`executed` sans exécution retrouvée passe pour établi",
     "old": """    coherent, lectures = (pilot._fills_until((lu["oid"],))
                          if lu["category"] == "executed" else (True, 0))""",
     "new": """    coherent, lectures = True, 0"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "une observation s'intercale entre l'envoi et son annulation",
     "old": """    # RIEN ICI :""",
     "new": """    pilot._status(ouverture["cloid"])
    # RIEN ICI :"""},

    {"property": "L3-PILOTE", "file": B,
     "what": "la réponse du cancel remonte dans le prédicat de concurrence",
     "old": """        step, {"C4-concurrence": ESTABLISHED
               if lu["category"] in TERMINAL_STATUS and coherent
               else NEGATIVE},""",
     "new": """        step, {"C4-concurrence": ESTABLISHED
               if lu["category"] in TERMINAL_STATUS and coherent
               and reponse["outcome"] == "accepted"
               else NEGATIVE},"""},

    # ------------------------------------------------------------------
    # LES FAITS DE §2ter.5 (R7), addendum 1.7 — un défaut par prédicat
    # ------------------------------------------------------------------
    {"property": "L3-R7", "file": B,
     "what": "« observé ouvert » ne lit plus `openOrders`",
     "old": """    ouvert = vivant["category"] == "live" and pilot._open_order_until(accuse)""",
     "new": """    ouvert = vivant["category"] == "live\""""},

    {"property": "L3-R7", "file": B,
     "what": "l'annulation acceptée sort du prédicat de repos",
     "old": """    tenu = (connu and ouvert and annulation["outcome"] == "accepted\"""",
     "new": """    tenu = (connu and ouvert"""},

    {"property": "L3-R7", "file": B,
     "what": "l'`oid` de l'accusé jeté n'est plus comparé à celui relu",
     "old": """    connu = vivant["oid"] is not None and vivant["oid"] == accuse""",
     "new": """    connu = vivant["oid"] is not None"""},

    {"property": "L3-R7", "file": B,
     "what": "le chemin de repos exécuté redevient un négatif au lieu d'une observation",
     "old": """    repos = (NOT_MEASURED if observation is not None
             else ESTABLISHED if tenu else NEGATIVE)""",
     "new": """    repos = ESTABLISHED if tenu else NEGATIVE"""},

    {"property": "L3-R7", "file": B,
     "what": "le chemin de repos exécuté ne solde plus sa position",
     "old": """        pilot._close_and_require_flat(step)
    tenu = (connu""",
     "new": """        pass
    tenu = (connu"""},

    {"property": "L3-R7", "file": B,
     "what": "la frontière de clôture ne relit plus la position nulle",
     "old": """        self._close(step)
        self._flat_until()""",
     "new": """        self._close(step)"""},

    {"property": "L3-R7", "file": B,
     "what": "C2 recalcule l'identité de la clôture au lieu de lire celle envoyée",
     "old": """        return issue.get("cloid")

    def _close_and_require_flat""",
     "new": """        return None

    def _close_and_require_flat"""},

    {"property": "L3-R7", "file": B,
     "what": "un fill partiel naturel n'est plus une observation",
     "old": """    if lu["category"] == "cancelled" and fills > 0:
        observation = NATURAL_PARTIAL_FILL""",
     "new": """    if False:
        observation = NATURAL_PARTIAL_FILL"""},

    {"property": "L3-R7", "file": B,
     "what": "un rejet à l'entrée sous accusé conservé redevient un arrêt",
     "old": """        if (issue or {}).get("outcome") == "rejected":
            raise _NotMeasured(""",
     "new": """        if (issue or {}).get("outcome") == "rejected":
            raise _Blocked("""},

    {"property": "L3-R7", "file": B,
     "what": "un rejet à l'entrée sous accusé jeté n'est plus lu dans le transcript",
     "old": """        if corps.get("outcome") == "rejected":
            raise _NotMeasured(""",
     "new": """        if False:
            raise _NotMeasured("""},

    {"property": "L3-R7", "file": B,
     "what": "un refus du port avant l'envoi redevient un arrêt",
     "old": """        except _Blocked as exc:
            # LE PORT N'A PAS PU DIMENSIONNER : rien n'est journalisé,
            # rien n'est parti. Non mesuré, et la campagne continue.
            raise _NotMeasured(f"refus du port avant l'envoi — {exc}")""",
     "new": """        except _Blocked as exc:
            raise"""},

    {"property": "L3-R7", "file": B,
     "what": "C4-après-fill n'exige plus l'erreur documentée",
     "old": """            ESTABLISHED if (refuse["outcome"] == "rejected"
                            and relu["category"] == "executed\"""",
     "new": """            ESTABLISHED if (relu["category"] == "executed\""""},

    {"property": "L3-R7", "file": B,
     "what": "C2 ne lit plus que l'`oid` d'ouverture dans `userFillsByTime`",
     "old": """    oids = tuple(o for o in (accuse, oid_cloture) if o is not None)""",
     "new": """    oids = (accuse,)"""},

    {"property": "L3-R7", "file": B,
     "what": "C2 ne lit plus `userFills`",
     "old": """    dans_user_fills = pilot._user_fills_carry_until(oids)""",
     "new": """    dans_user_fills = True"""},

    {"property": "L3-R7", "file": B,
     "what": "un historique au plafond passe pour lisible",
     "old": """        if fills is None:
            return None
        return all(""",
     "new": """        if fills is None:
            return False
        return all("""},

    {"property": "L3-R7", "file": B,
     "what": "la latence C3 redevient un compteur au lieu d'une différence de `t_mono`",
     "old": """                    "upper": ligne["t_mono"] - envoi["t_mono"],""",
     "new": """                    "upper": float(lectures),"""},

    # --- addendum 1.8 §1 : l'origine de C3 est l'envoi, jamais l'accusé
    {"property": "L3-R7", "file": B,
     "what": "l'origine de la latence C3 recule de l'envoi à l'accusé",
     "old": """                    "upper": ligne["t_mono"] - envoi["t_mono"],""",
     "new": """                    "upper": ligne["t_mono"] - accuse["t_mono"],"""},

    # --- addendum 1.8 §2 : la sortie que L2 minte, dans le lecteur de §6.4
    # --- les identités durables du préfixe ancré (redémarrage, 2026-09-21) ---
    {"property": "R9", "file": FP,
     "what": "un fill d'une identité durable antérieure redevient orphelin",
     "old": """                if read_oid(fill.get("oid")) in anterieurs:""",
     "new": """                if False:"""},
    {"property": "R9", "file": FP,
     "what": "les fills attribués sont comptés à chaque lecture",
     "old": """                    attribues.add(cle)""",
     "new": """                    attribues.add(len(attribues))"""},

    # --- révision R9 : le lecteur final et le pilote (§2ter.3.3, §5.6) ---
    {"property": "R9", "file": FP,
     "what": "le lecteur final tient une date illisible pour historique",
     "old": """                if historical_fill(fill.get("time"), start):""",
     "new": """                if historical_fill(fill.get("time"), start) or \\
                        read_oid(fill.get("time")) is None:"""},
    {"property": "R9", "file": FP,
     "what": "le lecteur final ne compte plus les fills historiques",
     "old": """                    historiques.add(cle)""",
     "new": """                    historiques.add(len(historiques))"""},
    {"property": "R9", "file": B,
     "what": "le rapport de campagne ne publie plus les fills historiques",
     "old": """        self.historical_fills.update(issue["historical_fills"])""",
     "new": """        self.historical_fills.update([])"""},

    {"property": "L3-R7", "file": FP,
     "what": "une sortie hors plan redevient un transcript incohérent",
     "old": """            if cloid not in declarees and not recovery.is_an_exit(ligne):""",
     "new": """            if cloid not in declarees:"""},

    {"property": "L3-R7", "file": FP,
     "what": "les sorties que la reprise a mintées ne sont plus des identités engagées",
     "old": """    for cloid in sorted((engagees | recovery.exit_identities(lignes))
                        - reglees):""",
     "new": """    for cloid in sorted(engagees - reglees):"""},

    {"property": "L3-R7", "file": FP,
     "what": "un rejet positif relu ne règle plus l'identité",
     "old": """    reglees = _positively_rejected(brises)""",
     "new": """    reglees = set()"""},

    {"property": "L3-R7", "file": FP,
     "what": "un accusé accepté passe pour un rejet positif",
     "old": """                and corps.get("outcome") == "rejected"):""",
     "new": """                and corps.get("outcome") in ("rejected", "accepted")):"""},

    {"property": "L3-R7", "file": RV,
     "what": "les lectures de clôture ignorent les sorties",
     "old": """    for cloid in sorted(_cloids(plan) | set(exits)):""",
     "new": """    for cloid in sorted(_cloids(plan)):"""},

    # --- addendum 1.8 §3 : le redémarrage avec position ouverte, provoqué
    {"property": "L3-R7", "file": B,
     "what": "le redémarrage provoqué ne meurt plus : la lecture a lieu et la mise à plat finale solde",
     "old": """        self.port._witnessed("clearinghouseState", {},
                             lambda: self._die(RESTART_EXIT_CODE))""",
     "new": """        self.port._witnessed("clearinghouseState", {},
                             lambda: self.port.snapshot())"""},

    {"property": "L3-R7", "file": B,
     "what": "un ordre traversant non exécuté provoque quand même le redémarrage",
     "old": """        if lu["category"] != "executed":
            raise _Blocked(
                f"redémarrage non provoqué — l'ordre traversant est "
                f"{lu['category']!r}, aucune position à laisser ouverte")""",
     "new": """        if False:
            raise _Blocked(
                f"redémarrage non provoqué — l'ordre traversant est "
                f"{lu['category']!r}, aucune position à laisser ouverte")"""},

    {"property": "L3-R7", "file": B,
     "what": "une position relue nulle provoque quand même le redémarrage",
     "old": """        if abs(position) <= 1e-12:
            raise _Blocked("redémarrage non provoqué — position relue nulle, "
                           "rien à laisser ouvert")""",
     "new": """        if False:
            raise _Blocked("redémarrage non provoqué — position relue nulle, "
                           "rien à laisser ouvert")"""},

    {"property": "L3-R7", "file": B,
     "what": "la déclaration du redémarrage n'est plus écrite avant la mort",
     "old": """        write_durably(self.directory / RESTART_DECLARATION, json.dumps({
            "provoked": True,""",
     "new": """        (lambda *a, **k: None)(self.directory / RESTART_DECLARATION, json.dumps({
            "provoked": True,"""},

    {"property": "L3-R7", "file": RUN,
     "what": "un candidat sans suffixe lance quand même un redémarrage",
     "old": """    if not candidat.endswith(RESTART_SUFFIX):
        return _fail(""",
     "new": """    if False:
        return _fail("""},

    {"property": "L3-R7", "file": RUN,
     "what": "`recover` ne publie plus son verdict sur le disque",
     "old": """    write_durably(directory / "verdict.json",
                  json.dumps({"verdict": verdict["state"],""",
     "new": """    (lambda *a, **k: None)(directory / "verdict.json",
                  json.dumps({"verdict": verdict["state"],"""},

    # --- addendum 1.8 §3.6 : la déclaration de redémarrage relue et confrontée
    {"property": "L3-R7", "file": RUN,
     "what": "`restart` redevient la seule présence du fichier de déclaration",
     "old": """                              "restart": declaration["established"],""",
     "new": """                              "restart": (directory / "restart.json").is_file(),"""},

    {"property": "L3-R7", "file": B,
     "what": "les champs absents d'une déclaration ne la disqualifient plus",
     "old": """    if manquants:
        return non_etabli(f"champs absents : {manquants}")""",
     "new": """    if False:
        return non_etabli(f"champs absents : {manquants}")"""},

    {"property": "L3-R7", "file": B,
     "what": "`provoked` faux n'est plus lu",
     "old": """    if declaration["provoked"] is not True:""",
     "new": """    if False:"""},

    {"property": "L3-R7", "file": B,
     "what": "commit, run, réseau, compte, tentative, coin et code de sortie ne sont plus confrontés",
     "old": """        if valeur != de_la_genese or valeur != de_la_sonde:""",
     "new": """        if False:"""},

    {"property": "L3-R7", "file": B,
     "what": "la date de la déclaration n'est plus lue",
     "old": """    if quand is None or quand < float(genesis.get("t_wall", 0)) - 1.0:""",
     "new": """    if False:"""},

    {"property": "L3-R7", "file": B,
     "what": "un `cloid` hors plan est admis dans la déclaration",
     "old": """    if cloid not in declares:
        return non_etabli(f"`cloid` {cloid} déclaré par aucune ligne `plan`")""",
     "new": """    if False:
        return non_etabli(f"`cloid` {cloid} déclaré par aucune ligne `plan`")"""},

    {"property": "L3-R7", "file": B,
     "what": "l'`oid` déclaré n'est plus confronté à l'accusé relu",
     "old": """            or read_oid(corps.get("oid")) != read_oid(oid):""",
     "new": """            or False:"""},

    {"property": "L3-R7", "file": B,
     "what": "un statut relu non exécuté n'empêche plus d'établir le redémarrage",
     "old": """    if not any(isinstance(c, dict) and c.get("outcome") == "accepted"
               and classify_status(c.get("status")) == "executed"
               and read_oid(c.get("oid")) == read_oid(oid) for c in statuts):""",
     "new": """    if False:"""},

    {"property": "L3-R7", "file": B,
     "what": "une position déclarée nulle établit quand même le redémarrage",
     "old": """    if not isinstance(position, (int, float)) or abs(position) <= 1e-12:""",
     "new": """    if not isinstance(position, (int, float)):"""},

    {"property": "L3-R7", "file": B,
     "what": "la position déclarée n'est plus confrontée à la dernière lecture d'état",
     "old": """    if not isinstance(dernier, dict) or abs(relue - float(position)) > 1e-12:""",
     "new": """    if not isinstance(dernier, dict):"""},

    {"property": "L3-R7", "file": B,
     "what": "la séquence terminale de la provocation n'est plus exigée",
     "old": """    fin = lines[-1] if lines else {}""",
     "new": """    fin = {"kind": "call", "verb": "clearinghouseState", "seq": -1}"""},

    {"property": "L3-R7", "file": RV,
     "what": "le prédicat de sortie redevient un booléen qu'aucune ligne réelle ne porte",
     "old": """                and (question.get("arguments") or {}).get("rule")
                == R.PRICE_RULE_CLOSE)""",
     "new": """                and (question.get("arguments") or {}).get("reduce_only"))"""},

    {"property": "L3-R7", "file": B,
     "what": "la borne basse de C3 n'est plus le sondage précédent",
     "old": """        borne_basse = ligne["t_mono"]
    return None""",
     "new": """        pass
    return None"""},

    {"property": "L3-R7", "file": B,
     "what": "la concurrence exécutée ne solde plus sa position",
     "old": """    if lu["category"] == "executed":
        # LA POSITION OUVERTE PAR CONSTRUCTION EST SOLDÉE, ou c'est l'ARRÊT.
        pilot._close_and_require_flat(step)""",
     "new": """    if False:
        pilot._close_and_require_flat(step)"""},

    {"property": "L3-R7", "file": B,
     "what": "l'autorisation ne nomme plus le commit",
     "old": """               "account": probe.account, "commit": probe.commit,""",
     "new": """               "account": probe.account, "commit": document["commit"],"""},

    {"property": "L3-R7", "file": B,
     "what": "un fait non mesuré passe pour établi dans la classe du scénario",
     "old": """    if NOT_MEASURED in vues:
        return NOT_MEASURED
    return ESTABLISHED""",
     "new": """    return ESTABLISHED"""},

    {"property": "L3-R7", "file": B,
     "what": "le classement accepte un fait hors de la table fermée",
     "old": """        if set(facts) != set(attendus) or not all(""",
     "new": """        if not all("""},

    {"property": "L3-R7", "file": B,
     "what": "un scénario arrêté sur un rejet jeté n'arrête plus la campagne",
     "old": """                if resultat.get("stop"):
                    raise _Blocked(resultat["stop"])""",
     "new": """                if False:
                    raise _Blocked(resultat["stop"])"""},

    {"property": "L3-R7", "file": B,
     "what": "un fait que la table nomme et qu'aucun scénario n'a classé passe pour établi",
     "old": """                           or [NOT_MEASURED])""",
     "new": """                           or [ESTABLISHED])"""},

    {"property": "L3-R7", "file": B,
     "what": "au rapport, le premier scénario qui classe un fait l'emporte sur le plus grave",
     "old": """    return {fait: _gravest([r["facts"][fait] for r in resultats
                            if fait in r.get("facts", {})]
                           or [NOT_MEASURED])""",
     "new": """    return {fait: next((r["facts"][fait] for r in resultats
                        if fait in r.get("facts", {})), NOT_MEASURED)"""},

    {"property": "L3-R7", "file": B,
     "what": "un accusé jeté sans `answer` du témoin passe en silence",
     "old": """        if not isinstance(corps, dict):
            raise _Blocked(""",
     "new": """        if False:
            raise _Blocked("""},

    {"property": "L3-R7", "file": B,
     "what": "les lignes du témoin se lisent par défaut, une liste vide si l'attribut manque",
     "old": """        ecrites = self.recorder._lines
        demande = next((l for l in ecrites if l.get("kind") == "call\"""",
     "new": """        ecrites = getattr(self.recorder, "_lines", [])
        demande = next((l for l in ecrites if l.get("kind") == "call\""""},

    {"property": "L3-PORT", "file": R,
     "what": "le plan accepte un `tif` que le port ne sait pas prixer",
     "old": """            if not reduce_only and tif not in FACTOR_BY_TIF:""",
     "new": """            if False:"""},

    # ------------------------------------------------------------------
    # L'ÉCRIVAIN QUI S'ARRÊTE — reprises de la branche
    # `l4a1-t1b-ii-publication`, relues une à une sur le code livré ici.
    # ------------------------------------------------------------------
    {"property": "L4", "file": S,
     "what": "l'écrivain brisé écrit encore",
     "old": """        if self._brise is not None:
            raise ExecutionRefusal(""",
     "new": """        if False:
            raise ExecutionRefusal("""},

    {"property": "L4", "file": S,
     "what": "l'écrivain brisé rend son verrou",
     "old": """        if self._brise is None:
            self._writer.close()""",
     "new": """        if True:
            self._writer.close()"""},

    {"property": "L4", "file": S,
     "what": "une panne d'écriture ne brise plus l'écrivain",
     "old": ('            self._brise = f"écriture de la décision '
             'levée ({exc})"'),
     "new": "            pass"},

    {"property": "L4", "file": S,
     "what": "le contrat des champs est contrôlé APRÈS l'écriture",
     "old": """        absents = manquants(decision, DECISION)
        if absents:""",
     "new": """        absents = []
        if absents:"""},

    #: LE PRÉFIXE EST CONSERVÉ, ET C'EST LE POINT. Le changer ferait
    #: tomber le test qui n'exige QUE le refus — la mutation passerait
    #: pour tuée sans que rien n'ait vérifié que le champ est NOMMÉ.
    {"property": "L4", "file": S,
     "what": "le refus refuse sans nommer le champ absent",
     "old": """                f"décision sans {absents} — une décision""",
     "new": """                f"décision sans un champ obligatoire — une décision"""},

    #: LA PREUVE QUE LE TEST MORD ENCORE. La correction du montage a
    #: supprimé une course contre l'horloge ; elle ne doit pas avoir
    #: supprimé ce que le test garde. Si l'essai à blanc cessait de rendre
    #: la main avant la campagne, il consommerait le désarmement — et
    #: `test_the_dry_run_does_not_consume_the_disarm` doit tomber.
    {"property": "L3", "file": B,
     "what": "l'essai à blanc ne rend plus la main avant la campagne",
     "old": """        if self.dry_run:""",
     "new": """        if False:"""},

    # ------------------------------------------------------------------
    # PUBLIER EXACTEMENT LA DÉCISION ENREGISTRÉE (L4b-1). Dix reprises de
    # la branche `l4a1-t1b-ii-publication`, relues une par une sur le
    # `publish()` RÉÉCRIT — leurs ancres ont changé, leurs preuves aussi.
    # Trois neuves portent sur la relecture fidèle elle-même.
    # ------------------------------------------------------------------

    #: LES DEUX REPRODUCTIONS DE #467, remises en mutation : ce qui a été
    #: prouvé cassé doit rester tué, pas seulement corrigé.
    {"property": "L4", "file": Q,
     "what": "le nonce publié revient de l'appelant",
     "old": """                     "nonce": enregistree["nonce"],""",
     "new": """                     "nonce": identite.get("nonce",
                                            enregistree["nonce"]),"""},

    {"property": "L4", "file": Q,
     "what": "la fenêtre jugée revient de l'appelant",
     "old": """        if not dans_la_fenetre(enregistree, maintenant):""",
     "new": """        if not dans_la_fenetre({**enregistree, **identite},
                               maintenant):"""},

    {"property": "L4", "file": Q,
     "what": "la ligne relue n'est plus contrôlée avant la synchronisation",
     "old": """        absents = manquants(enregistree, DECISION)""",
     "new": """        absents = []"""},

    {"property": "L4", "file": Q,
     "what": "la synchronisation du fichier précédant la publication disparaît",
     "old": """            self._fsync_du_fichier()""",
     "new": """            pass"""},

    {"property": "L4", "file": Q,
     "what": "la publication emprunte le descripteur de l'écrivain",
     "old": """        fd = os.open(self.path, os.O_RDONLY)""",
     "new": """        fd = self._writer._fd"""},

    {"property": "L4", "file": Q,
     "what": "la synchronisation du répertoire disparaît",
     "old": """            sync_directory(self.path.parent)""",
     "new": """            pass"""},

    {"property": "L4", "file": Q,
     "what": "une synchronisation préalable en échec publie quand même",
     "old": """            self._brise = f"synchronisation préalable en échec ({exc})"
            raise ExecutionRefusal(""",
     "new": """            self._brise = None
            raise ExecutionRefusal("""},

    {"property": "L4", "file": Q,
     "what": "publish accepte une identité sans `sha`",
     "old": """IDENTITE = ("intention_id", "sha")""",
     "new": """IDENTITE = ("intention_id",)"""},

    {"property": "L4", "file": Q,
     "what": "une décision absente du journal est publiée quand même",
     "old": ('        raise ExecutionRefusal(\n'
             '            f"décision {identite[\'intention_id\']} absente du '
             'journal sous "'),
     "new": ('        return dict(identite)\n'
             '        raise ExecutionRefusal(\n'
             '            f"décision {identite[\'intention_id\']} absente du '
             'journal sous "')},

    {"property": "L4", "file": Q,
     "what": "un journal non intact est publié quand même",
     "old": """        if etat["verdict"] != registry.INTACT:""",
     "new": """        if False:"""},

    #: LE HASH LIE LES VALEURS DE LA LIGNE, PAS CELLES DE L'APPEL.
    #:
    #: L'appelant fournit `intention_id` ET `sha` séparément ; rien ne les
    #: lie sauf cette comparaison. Contre-exemple rejoué le 2026-09-14 :
    #: une décision A enregistrée sous H, puis
    #: `publish({"intention_id": "B", "sha": H})` — refusé aujourd'hui,
    #: mais SANS cette comparaison la décision A est publiée alors que
    #: l'appelant demande B.
    {"property": "L4", "file": Q,
     "what": "le rattachement ne compare plus l'identifiant d'intention",
     "old": ('                    and ligne.get("intention_id") == '
             'identite["intention_id"]):'),
     "new": "                    and True):"},

    #: DEUX MUTATIONS RETIRÉES ICI, ET IL FAUT DIRE POURQUOI.
    #:
    #: « l'identité publiée revient de l'appelant » et « une ligne déjà
    #: publiée est prise pour la décision » ont SURVÉCU au contrôle ciblé,
    #: et elles sont ÉQUIVALENTES — aucun test ne peut les faire rougir,
    #: parce qu'aucun comportement ne les distingue.
    #:
    #: ATTENTION AU MOTIF, une première version était FAUSSE. Ce n'est pas
    #: « le hash détermine l'identifiant » : le hash lie les valeurs de la
    #: LIGNE, pas les deux valeurs que l'appelant fournit — voir la
    #: mutation ci-dessus, qui le prouve.
    #:
    #: Le vrai motif est que la COMPARAISON, elle, garantit l'égalité au
    #: moment où la ligne est écrite : une fois `_enregistree` passée,
    #: `enregistree["intention_id"]` et `identite["intention_id"]` sont
    #: égaux par construction. Et une ligne `publiée` porte sa propre
    #: empreinte, donc le rattachement sur `sha` l'exclut déjà.
    #:
    #: Une mutation qu'aucun test ne peut faire rougir est un FAUX NÉGATIF
    #: dans la campagne, pas une preuve. Même raisonnement que la mutation
    #: retirée en L3-1 plus haut dans cette table.

    #: LA SÛRETÉ QUI N'EST PAS REPORTÉE SUR B2 : une panne de (c) ne prouve
    #: pas l'absence. La ranger parmi les refus ferait conclure à l'absence
    #: et détruirait une décision que le disque a reçue.
    {"property": "L4", "file": Q,
     "what": "une panne de publication est rangée parmi les refus",
     "old": """            raise PublicationIndeterminee(""",
     "new": """            raise ExecutionRefusal("""},

    # ------------------------------------------------------------------
    # CONSTATER L'ÉTAT APRÈS UNE PANNE (L4b-2). Quatre reprises de la
    # branche `l4a1-t1b-ii-publication`, relues sur le constat réécrit,
    # plus deux neuves sur ce qu'il ne doit jamais faire.
    # ------------------------------------------------------------------

    {"property": "L4", "file": Q,
     "what": "la validité de la publication est déduite de l'exception",
     "old": """            return self._constate(enregistree, exc)""",
     "new": """            raise PublicationAbsente(str(exc)) from exc"""},

    {"property": "L4", "file": Q,
     "what": "la relecture répare le journal déchiré au lieu de le constater",
     "old": """        etat = registry.read(self.path)
        if etat["verdict"] == registry.INDETERMINE:""",
     "new": """        etat = registry.read(self.path, repair=True)
        if False:"""},

    {"property": "L4", "file": Q,
     "what": "un journal indéterminé passe pour une publication établie",
     "old": """        if etat["verdict"] == registry.INDETERMINE:
            raise PublicationIndeterminee(""",
     "new": """        if False:
            raise PublicationIndeterminee("""},

    {"property": "L4", "file": Q,
     "what": "une levée pendant la construction échappe au contrat",
     #: LA LIGNE CONSTRUITE AVANT LA CAPTURE, hors du `try` : une levée de sa
     #: construction n'atteint plus le constat (l'ancienne forme laissait le
     #: `return` indenté sous une ligne désindentée — une SyntaxError, que la
     #: suite « tuait » à l'import sans rien juger)
     "old": """        try:                                    # (c)""",
     "new": """        ligne = {"event": PUBLIEE,
                 "intention_id": enregistree["intention_id"],
                 "nonce": enregistree["nonce"],
                 "decision_sha256": enregistree["sha"]}
        try:                                    # (c)"""},

    {"property": "L4", "file": Q,
     "what": "le constat republie au lieu de relire",
     "old": "            return attestee",
     "new": "            return self._writer.append(dict(attestee))"},

    {"property": "L4", "file": Q,
     "what": "la concordance accepte une publication d'une autre intention",
     "old": "                 and l.get(\"intention_id\") == decision.get(\"intention_id\")",
     "new": "                 and True"},
    # ------------------------------------------------------------------
    # JUGER UN ACCORD CONSOMMABLE (L4c-1). Une mutation par contrôle,
    # dans l'ordre où le jugement les pose.
    # ------------------------------------------------------------------

    {"property": "L4", "file": C,
     "what": 'un registre non intact est jugé quand même',
     "old": '        if verdict != registry.INTACT:',
     "new": '        if False:'},

    {"property": "L4", "file": C,
     "what": 'une intention jamais proposée passe',
     "old": '    if not propositions:',
     "new": '    if False:'},

    {"property": "L4", "file": C,
     "what": 'une proposition dupliquée passe',
     "old": '    if len(propositions) > 1:',
     "new": '    if False:'},

    {"property": "L4", "file": C,
     "what": "la liste blanche de la fiche n'est plus appliquée",
     "old": '    if refus_de_forme:',
     "new": '    if False:'},

    {"property": "L4", "file": C,
     "what": "le hash de la fiche n'est plus recalculé",
     "old": '    if canonical_hash(fiche) != fiche["hash"]:',
     "new": '    if False:'},

    {"property": "L4", "file": C,
     "what": 'une intention terminale est jugée consommable',
     "old": '    if fins:',
     "new": '    if False:'},

    {"property": "L4", "file": C,
     "what": "une intention déjà consommée cesse d'être terminale",
     "old": 'TERMINALES = ("consommée", "expirée", "invalidée")',
     "new": 'TERMINALES = ("expirée", "invalidée")'},

    {"property": "L4", "file": C,
     "what": 'une décision refusée autorise',
     "old": '    if decision["event"] != APPROUVEE:',
     "new": '    if False:'},

    {"property": "L4", "file": C,
     "what": 'deux décisions pour une intention passent',
     "old": '    if len(candidates) > 1:',
     "new": '    if False:'},

    {"property": "L4", "file": C,
     "what": 'une décision incomplète passe',
     "old": '    if absents:',
     "new": '    if False:'},

    {"property": "L4", "file": Q,
     "what": "la publication n'est plus liée à l'empreinte de la décision",
     "old": "                 and l.get(\"decision_sha256\") == decision.get(\"sha\")), None)",
     "new": "                 and True), None)"},

    {"property": "L4", "file": Q,
     "what": "la publication n'est plus liée au nonce de la décision",
     "old": "                 and l.get(\"nonce\") == decision.get(\"nonce\")",
     "new": "                 and True"},

    {"property": "L4", "file": C,
     "what": "la fenêtre approuvée n'est plus comparée à celle de la fiche",
     "old": '    if (fiche["not_before"], fiche["not_after"]) != (',
     "new": '    if False and (fiche["not_before"], fiche["not_after"]) != ('},

    {"property": "L4", "file": C,
     "what": "la fenêtre n'est plus regardée",
     "old": '    if not dans_la_fenetre(decision, maintenant):',
     "new": '    if False:'},
    # ------------------------------------------------------------------
    # L'ISSUE LOCALE D'UNE INTENTION CONSOMMÉE.
    # ------------------------------------------------------------------

    {"property": "L4", "file": H,
     "what": "une issue locale non dérivable de ses conditions passe",
     "old": '            if not _issue_derivable(lignes[ISSUE][0]):',
     "new": '            if False:'},

    {"property": "L4", "file": H,
     "what": "une issue d'exchange est jugée comme une issue locale",
     "old": '    if issue.get("nature") != LOCALE:',
     "new": '    if False:'},

    {"property": "L4", "file": H,
     "what": "une issue locale aux conditions incomplètes passe",
     "old": '    if not isinstance(conditions, dict) or set(conditions) != set(CONDITIONS):',
     "new": '    if not isinstance(conditions, dict):'},

    {"property": "L4", "file": H,
     "what": "une non_envoyée avec une condition fausse passe",
     "old": '        return all(conditions[c] is True for c in CONDITIONS)',
     "new": '        return True'},

    {"property": "L4", "file": H,
     "what": "une indéterminée sur une condition tenue passe",
     "old": '                and conditions[issue["condition"]] is not True)',
     "new": '                and True)'},

    {"property": "L4", "file": Z,
     "what": "un journal d'exécution absent ou illisible passe pour lisible",
     "old": '        tenues["journal_lisible"] = False\n        return tenues',
     "new": '        tenues["journal_lisible"] = True\n        return tenues'},

    {"property": "L4", "file": Z,
     "what": "une fin tronquée n'arrête plus la preuve",
     "old": '    tenues["aucune_fin_tronquee"] = not brut or brut.endswith(b"\\n")',
     "new": '    tenues["aucune_fin_tronquee"] = True'},

    {"property": "L4", "file": Z,
     "what": "l'ancrage n'est plus comparé au préfixe du journal",
     "old": '        == ancrage.get("empreinte"))',
     "new": '        or True)'},

    {"property": "L4", "file": Z,
     "what": "un target du cloid ne fait plus tomber la preuve",
     "old": '        ligne.get("event") == "target" and ligne.get("cloid") == cloid',
     "new": '        False'},

    {"property": "L4", "file": Z,
     "what": "une raison de non-envoi vide passe",
     "old": '        if not isinstance(raison, str) or not raison:',
     "new": '        if False:'},

    {"property": "L4", "file": Z,
     "what": "une intention hors vol reçoit une issue locale",
     "old": '        if fin["fin"] != EN_VOL:',
     "new": '        if False:'},

    {"property": "L4", "file": Z,
     "what": "une condition non tenue suffit à prouver le non-envoi",
     "old": '        prouve = all(tenues[c] is True for c in CONDITIONS)',
     "new": '        prouve = any(tenues[c] is True for c in CONDITIONS)'},

    {"property": "L4", "file": Z,
     "what": "une écriture d'issue levée ne brise pas l'écrivain",
     "old": '            self._brise = f"écriture de l\'issue levée ({exc})"',
     "new": '            pass'},

    {"property": "L4", "file": A,
     "what": "une identité non admise est acceptée",
     "old": "            and auteur[\"id\"] == admis[\"from_id\"]):",
     "new": "            or True):"},

    {"property": "L4", "file": A,
     "what": "une identité booléenne passe pour un entier",
     "old": "    return isinstance(valeur, int) and not isinstance(valeur, bool)",
     "new": "    return isinstance(valeur, int)"},

    {"property": "L4", "file": A,
     "what": "un appui d'un autre chat est accepté",
     "old": "            and chat[\"id\"] == admis[\"chat_id\"]):",
     "new": "            or True):"},

    {"property": "L4", "file": A,
     "what": "un registre illisible laisse décider",
     "old": "        if not isinstance(etat, dict) or etat.get(\"verdict\") != registry.INTACT:",
     "new": "        if not isinstance(etat, dict):"},

    {"property": "L4", "file": A,
     "what": "un geste inconnu est pris pour un geste",
     "old": "    if geste not in GESTES or not nonce:",
     "new": "    if not nonce:"},

    {"property": "L4", "file": A,
     "what": "un nonce inconnu désigne une intention",
     "old": "    if len(propositions) != 1:",
     "new": "    if len(propositions) > 1:"},

    {"property": "L4", "file": A,
     "what": "une intention terminée reste à décider",
     "old": "    if fin_locale(intentions, ident)[\"fin\"] != VIVANTE:",
     "new": "    if False:"},

    {"property": "L4", "file": A,
     "what": "une intention déjà décidée se décide encore",
     "old": "            if l.get(\"intention_id\") == ident\n            and l.get(\"event\") in (\"approuvée\", \"refusée\")]",
     "new": "            if False]"},

    {"property": "L4", "file": A,
     "what": "un message ancien est accepté",
     "old": " and message.get(\"message_id\") == attendu):",
     "new": " or True):"},

    {"property": "L4", "file": A,
     "what": "une proposition sans message enregistré s'approuve",
     "old": "    if not (_entier(attendu)",
     "new": "    if not (True"},

    {"property": "L4", "file": A,
     "what": "un appui hors fenêtre est accepté",
     "old": "    if not dans_la_fenetre(proposition, maintenant):",
     "new": "    if False:"},

    {"property": "L4", "file": A,
     "what": "une confirmation sans premier appui approuve",
     "old": "    if (nonce, auteur[\"id\"]) not in premiers_appuis:",
     "new": "    if False:"},

    {"property": "L4", "file": A,
     "what": "un premier appui « Approuver » est une décision",
     "old": "        return {**accorde, \"verdict\": CONFIRMATION_DEMANDEE,",
     "new": "        return {**accorde, \"verdict\": DECISION_APPROUVEE,"},

    {"property": "L4", "file": A,
     "what": "un refus est enregistré comme approbation",
     "old": "        return {**accorde, \"verdict\": DECISION_REFUSEE, \"reponse\": \"Rejection recorded.\"}",
     "new": "        return {**accorde, \"verdict\": DECISION_APPROUVEE, \"reponse\": \"Rejection recorded.\"}"},

    {"property": "L4", "file": L,
     "what": "un verdict qui n'est pas un appui accepté écrit quand même",
     "old": "        if evenement is None:",
     "new": "        if False:"},

    {"property": "L4", "file": L,
     "what": "un verdict sans proposition relue écrit quand même",
     "old": "        if not isinstance(proposition, dict):",
     "new": "        if False:"},

    {"property": "L4", "file": L,
     "what": "le nonce et la fenêtre sont pris sur le verdict, pas sur la proposition",
     "old": "        ligne.update({c: proposition[c] for c in DECISION if c in proposition})",
     "new": "        ligne.update({c: verdict[c] for c in DECISION if c in verdict})"},

    {"property": "L4", "file": L,
     "what": "une proposition incomplète est enregistrée",
     "old": "        if absents:",
     "new": "        if False:"},

    {"property": "L4", "file": L,
     "what": "un registre non intact reçoit quand même la décision",
     "old": "        if etat[\"verdict\"] != registry.INTACT:",
     "new": "        if False:"},

    {"property": "L4", "file": L,
     "what": "une seconde décision est écrite pour la même intention",
     "old": "        if deja:",
     "new": "        if False:"},

    {"property": "L4", "file": L,
     "what": "la reprise republie une décision déjà attestée",
     "old": "            if publication_concordante(etat[\"lines\"], ligne) is not None:",
     "new": "            if False:"},

    {"property": "L4", "file": L,
     "what": "la reprise publie hors de la fenêtre",
     "old": "            if not dans_la_fenetre(ligne, self._now()):",
     "new": "            if False:"},

    {"property": "L4", "file": L,
     "what": "la reprise prend une ligne publiée pour une décision",
     "old": "            if ligne.get(\"event\") not in DECIDEES:",
     "new": "            if False:"},

    {"property": "L4", "file": L,
     "what": "la décision n'est plus publiée après avoir été écrite",
     #: L'APPEL ENTIER, ses deux lignes : l'ancienne forme ôtait l'ouverture
     #: de l'appel et laissait sa fermeture `})` — une SyntaxError
     "old": """        publiee = self._publieur.publish({"intention_id": ecrite["intention_id"],
                                          "sha": ecrite["sha"]})""",
     "new": """        publiee = {"intention_id": ecrite["intention_id"],
                                          "sha": ecrite["sha"]}"""},

    {"property": "L4", "file": L,
     "what": "une clé présente et nulle passe pour un champ",
     "old": "        nuls = [c for c in DECISION if ligne[c] is None]",
     "new": "        nuls = []"},

    {"property": "L4", "file": L,
     "what": "la reprise n'annonce plus les décisions expirées",
     "old": "                expirees.append(ligne)",
     "new": "                pass"},

    # ------------------------------------------------------------------
    # L'EXPIRATION AU REDÉMARRAGE.
    # ------------------------------------------------------------------

    {"property": "L4", "file": H,
     "what": "une expiration de reprise sans ligne block passe",
     "old": '        if isinstance(numero, bool) or not isinstance(numero, int) or numero < 1:',
     "new": '        if False:'},

    {"property": "L4", "file": H,
     "what": "une raison d'expiration inconnue passe",
     "old": '    if EXPIREE in lignes and lignes[EXPIREE][0].get("raison") not in (FENETRE, RESTART):',
     "new": '    if False:'},

    {"property": "L4", "file": I,
     "what": "une reprise sans journal d'exécution expire quand même",
     "old": '        if self._journal is None or not self._journal.is_file():',
     "new": '        if False:'},

    {"property": "L4", "file": I,
     "what": "une ligne block d'une autre raison passe pour une reprise",
     "old": '                    and ligne.get("why") == REPRISE]',
     "new": '                    ]'},

    {"property": "L4", "file": I,
     "what": "une expiration de reprise est écrite sans reprise prouvée",
     "old": '        if not reprises:',
     "new": '        if False:'},

    {"property": "L4", "file": I,
     "what": "la première reprise est référencée au lieu de la dernière",
     "old": '        numero, bloc = reprises[-1]',
     "new": '        numero, bloc = reprises[0]'},

    # ------------------------------------------------------------------
    # LA FIN D'UNE INTENTION, DÉRIVÉE UNE FOIS — ET SON EXPIRATION DE FENÊTRE.
    # ------------------------------------------------------------------

    {"property": "L4", "file": H,
     "what": "un registre non intact rend une fin",
     "old": '    if not isinstance(intentions, dict) or intentions.get("verdict") != registry.INTACT:',
     "new": '    if not isinstance(intentions, dict):'},

    {"property": "L4", "file": H,
     "what": "une intention jamais proposée a une fin",
     "old": '    if PROPOSEE not in lignes:',
     "new": '    if False:'},

    {"property": "L4", "file": H,
     "what": "une transition écrite deux fois passe",
     "old": '    if any(len(l) > 1 for l in lignes.values()):',
     "new": '    if False:'},

    {"property": "L4", "file": H,
     "what": "une fin locale posée sur une consommée passe",
     "old": '            return _fin(INCOHERENTE, "fin locale posée sur une consommée")',
     "new": '            pass'},

    {"property": "L4", "file": H,
     "what": "une consommée avec issue reste en vol",
     "old": '            return _fin(TERMINEE, ISSUE, proposition)',
     "new": '            pass'},

    {"property": "L4", "file": H,
     "what": "une issue sans consommation passe",
     "old": '        return _fin(INCOHERENTE, "issue sans consommation")',
     "new": '        pass'},

    {"property": "L4", "file": H,
     "what": "une intention expirée et invalidée à la fois passe",
     "old": '    if len(locales) > 1:',
     "new": '    if False:'},

    {"property": "L4", "file": H,
     "what": "une expiration ne vérifie plus le not_after de la proposition",
     "old": '            prouvee = (expiree.get("not_after") == proposition.get("not_after")',
     "new": '            prouvee = (True'},

    {"property": "L4", "file": H,
     "what": "une expiration constatée dans la fenêtre passe pour prouvée",
     "old": '                       and expiree.get("constatee_a") > proposition.get("not_after"))',
     "new": '                       and True)'},

    {"property": "L4", "file": H,
     "what": "une expiration de fenêtre non dérivable passe",
     "old": '        if not prouvee:',
     "new": '        if False:'},

    {"property": "L4", "file": H,
     "what": "une intention expirée ou invalidée reste vivante",
     "old": '        return _fin(TERMINEE, locales[0], proposition)',
     "new": '        pass'},

    {"property": "L4", "file": I,
     "what": "une intention non vivante expire",
     "old": '        if fin["fin"] != VIVANTE:',
     "new": '        if False:'},

    {"property": "L4", "file": I,
     "what": "la borne not_after n'est plus incluse dans la fenêtre",
     "old": '            close = maintenant > not_after',
     "new": '            close = maintenant >= not_after'},

    {"property": "L4", "file": I,
     "what": "un instant incomparable passe pour une fenêtre close",
     "old": '            close = False',
     "new": '            close = True'},

    {"property": "L4", "file": I,
     "what": "une intention dans sa fenêtre expire",
     "old": '        if not close:',
     "new": '        if False:'},

    {"property": "L4", "file": I,
     "what": "l'expiration écrit un not_after que le registre ne prouve pas",
     "old": '                "not_after": not_after})',
     "new": '                "not_after": maintenant})'},

    {"property": "L4", "file": I,
     "what": "une écriture d'expiration levée ne brise pas l'écrivain",
     "old": '            self._brise = f"écriture de l\'expiration levée ({exc})"',
     "new": '            pass'},

    # ------------------------------------------------------------------
    # PROPOSER ET IDENTIFIER UNE INTENTION.
    # ------------------------------------------------------------------

    {"property": "L4", "file": D,
     "what": "une stratégie vide devient une clé d'unicité",
     "old": '        if not isinstance(strategy_id, str) or not strategy_id:',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "une fiche non conforme est proposée",
     "old": '        if refus:',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "une fiche non scellée est proposée",
     "old": '        if canonical_hash(fiche) != fiche["hash"]:',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "une frontière non entière passe pour dérivée",
     "old": '        if isinstance(boundary, bool) or not isinstance(boundary, int):',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "un cloid non dérivé par client_id est proposé",
     "old": '        if fiche["cloid"] != attendu:',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "un message_id quelconque est enregistré",
     "old": '        if message_id is not None and (isinstance(message_id, bool) or not isinstance(message_id, int) or message_id <= 0):',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "le message_id fourni n'est pas enregistré",
     "old": '            ligne["message_id"] = message_id',
     "new": '            pass'},

    {"property": "L4", "file": D,
     "what": "un registre non intact est complété",
     "old": '        if etat["verdict"] != registry.INTACT:',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "un identifiant d'intention est réutilisé",
     "old": '        if any(l.get("intention_id") == fiche["intention_id"] for l in lignes):',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "un cloid est proposé deux fois",
     "old": '        if any(l.get("cloid") == fiche["cloid"] for l in propositions):',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "un nonce est réutilisé",
     "old": '        if not isinstance(nonce, str) or not nonce or any(l.get("nonce") == nonce for l in propositions):',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "une intention d'un autre coin est invalidée",
     "old": '            if ligne.get("event") != PROPOSEE or ligne.get("coin") != coin:',
     "new": '            if ligne.get("event") != PROPOSEE:'},

    {"property": "L4", "file": D,
     "what": "une proposition sans stratégie est rangée sur une clé",
     "old": '            if "strategy_id" not in ligne:',
     "new": '            if False:'},

    {"property": "L4", "file": D,
     "what": "une intention d'une autre stratégie est invalidée",
     "old": '            if ligne["strategy_id"] != self._strategy_id:',
     "new": '            if False:'},

    {"property": "L4", "file": D,
     "what": "une clé incohérente n'arrête plus la proposition",
     "old": '            if fin["fin"] == INCOHERENTE:',
     "new": '            if False:'},

    {"property": "L4", "file": D,
     "what": "une intention en vol est remplacée",
     "old": '            if fin["fin"] == EN_VOL:',
     "new": '            if False:'},

    {"property": "L4", "file": D,
     "what": "une intention terminale est invalidée",
     "old": '            if fin["fin"] == VIVANTE:',
     "new": '            if fin["fin"] in (VIVANTE, "terminée"):'},

    {"property": "L4", "file": D,
     "what": "deux intentions vivantes sur une clé passent",
     "old": '        if len(vivantes) > 1:',
     "new": '        if False:'},

    {"property": "L4", "file": D,
     "what": "l'intention vivante n'est pas invalidée avant la nouvelle",
     "old": '            for ancienne in vivantes:',
     "new": '            for ancienne in ():'},

    {"property": "L4", "file": D,
     "what": "une écriture de proposition levée ne brise pas le proposant",
     "old": '            self._brise = f"écriture de la proposition levée ({exc})"',
     "new": '            pass'},

    {"property": "L4", "file": C,
     "what": "les métadonnées de proposition sont prises pour des champs de fiche",
     "old": '_AJOUTS_DU_REGISTRE = ("event",) + registry.CHAIN + METADONNEES',
     "new": '_AJOUTS_DU_REGISTRE = ("event",) + registry.CHAIN'},

    # ------------------------------------------------------------------
    # CONSOMMER UNE FOIS, RATTACHÉ AU JOURNAL D'EXÉCUTION (L4c-2).
    # ------------------------------------------------------------------

    {"property": "L4", "file": U,
     "what": 'un accord jugé non consommable est consommé quand même',
     "old": '        if not verdict["consommable"]:',
     "new": '        if False:'},

    {"property": "L4", "file": U,
     "what": "un journal d'exécution absent est ancré quand même",
     "old": '        if not self._journal.is_file():',
     "new": '        if False:'},

    {"property": "L4", "file": U,
     "what": "un journal d'exécution à fin tronquée est ancré quand même",
     "old": '        if brut and not brut.endswith(b"\\n"):',
     "new": '        if False:'},

    {"property": "L4", "file": U,
     "what": "un journal d'exécution illisible est lu comme vide",
     "old": '            lignes = Journal(self._journal).read()',
     "new": '            lignes = []'},

    {"property": "L4", "file": U,
     "what": 'un target portant déjà le cloid est ignoré',
     "old": '        if any(o["cloid"] == cloid for o in ordres.values()):',
     "new": '        if False:'},

    {"property": "L4", "file": U,
     "what": 'une exposition indéterminée est consommée',
     "old": '        if position is UNDETERMINED:',
     "new": '        if False:'},

    {"property": "L4", "file": U,
     "what": 'une position non nulle est consommée',
     "old": '        if abs(position) > _EPS:',
     "new": '        if False:'},

    {"property": "L4", "file": U,
     "what": 'un ordre non clos sur le coin est ignoré',
     "old": '        if any(o["coin"] == coin and o["closed"] is None',
     "new": '        if False and any(o["coin"] == coin and o["closed"] is None'},

    {"property": "L4", "file": U,
     "what": 'un ordre rapproché bloque encore le trade suivant du contrat',
     "old": '               and o["phase"] != RECONCILED for o in ordres.values()):',
     "new": '               for o in ordres.values()):'},

    {"property": "L4", "file": U,
     "what": 'un ordre en vol ne bloque plus la consommation',
     "old": '               and o["phase"] != RECONCILED for o in ordres.values()):',
     "new": '               and o["phase"] == "SUBMITTED" for o in ordres.values()):'},

    {"property": "L4", "file": U,
     "what": 'les ordres de tout le compte bloquent la consommation',
     "old": 'o["coin"] == coin and o["closed"] is None',
     "new": 'o["closed"] is None'},

    {"property": "L4", "file": U,
     "what": "l'ancrage compte une ligne de moins",
     "old": '"lignes": brut.count(b"\\n"),',
     "new": '"lignes": brut.count(b"\\n") - 1,'},

    {"property": "L4", "file": U,
     "what": "l'ancrage n'empreinte plus le journal",
     "old": '"empreinte": hashlib.sha256(brut).hexdigest()}',
     "new": '"empreinte": hashlib.sha256(b"").hexdigest()}'},

    {"property": "L4", "file": U,
     "what": "une panne d'écriture de consommation ne brise plus le consommateur",
     "old": '            self._brise = f"écriture de la consommation levée ({exc})"',
     "new": '            pass'},

    {"property": "L4", "file": U,
     "what": 'la consommation ne porte plus le nonce de la décision',
     "old": '                "nonce": verdict["decision"]["nonce"],',
     "new": '                "nonce": None,'},

    {"property": "L4", "file": U,
     "what": "la consommation porte l'empreinte de la décision pour celle de la publication",
     "old": '                "publication_sha256": verdict["publication"]["sha"],',
     "new": '                "publication_sha256": verdict["decision"]["sha"],'},

    # ------------------------------------------------------------------
    # RENDRE EXACTEMENT UNE FICHE SCELLÉE. Ce que l'approbateur lit EST
    # ce que les registres portent : un arrondi, une unité ajoutée, une
    # adresse tronquée ou un écran trop long changent ce qu'un humain
    # croit approuver sans changer une ligne de registre.
    # ------------------------------------------------------------------

    {"property": "L4", "file": M,
     "what": "la limite de longueur est recopiée au lieu d'être lue",
     "old": 'from openinterests.notify.telegram import _MAX as LIMITE_MESSAGE',
     "new": 'LIMITE_MESSAGE = 10 ** 9'},

    {"property": "L4", "file": M,
     "what": "l'affichage ne se prend plus dans la liste blanche fermée",
     "old": '    fiche = {c: v for c, v in proposee.items() if c in FIELDS or c in PREPARED}',
     "new": '    fiche = dict(proposee)'},

    {"property": "L4", "file": M,
     "what": 'un champ requis absent ou vide est affiché quand même',
     "old": '    absents = [c for c in FIELDS if fiche.get(c) in (None, "")]',
     "new": '    absents = []'},

    {"property": "L4", "file": M,
     "what": "une fiche dont l'empreinte ne se recalcule pas est affichée",
     "old": '    if canonical_hash(fiche) != fiche["hash"]:',
     "new": '    if False:'},

    {"property": "L4", "file": M,
     "what": 'une proposition sans stratégie est affichée',
     "old": '    if proposee.get(STRATEGIE) in (None, ""):',
     "new": '    if False:'},

    {"property": "L4", "file": M,
     "what": 'une valeur non finie est affichée',
     "old": '    if not nombre.is_finite():',
     "new": '    if False:'},

    {"property": "L4", "file": M,
     "what": 'les nombres retombent en notation scientifique',
     "old": '    return format(nombre, "f")',
     "new": '    return str(brute)'},

    {"property": "L4", "file": M,
     "what": "une valeur qui n'est pas un scalaire nu est affichée",
     "old": '    if isinstance(brute, bool) or not isinstance(brute, (int, float,',
     "new": '    if False and not isinstance(brute, (int, float,'},

    {"property": "L4", "file": M,
     "what": "un instant mal formé passe pour de l'UTC",
     "old": '    if lu is None or lu.strftime(FORMAT_UTC) != brute:',
     "new": '    if lu is None:'},

    {"property": "L4", "file": M,
     "what": "un rendu plus long qu'un message est affiché quand même",
     "old": '    if len(texte) > LIMITE_MESSAGE:',
     "new": '    if False:'},

    {"property": "L4", "file": M,
     "what": "l'expiration passe avant le réseau et l'adresse",
     "old": '    return (f"{montre[\'network\']} {montre[\'account\']}\\n"\n            f"expires {montre[\'not_after\']}\\n"',
     "new": '    return (f"expires {montre[\'not_after\']}\\n"\n            f"{montre[\'network\']} {montre[\'account\']}\\n"'},

    {"property": "L4", "file": M,
     "what": "la quantité demandée n'est plus distinguée d'une estimation",
     "old": '        f"  requested size   {m[\'quantity\']}  (exact, not an estimate)\\n"\n        f"  opens            {m[\'not_before\']}\\n"',
     "new": '        f"  requested size   {m[\'quantity\']}\\n"\n        f"  opens            {m[\'not_before\']}\\n"'},

    {"property": "L4", "file": M,
     "what": 'les estimations ne sont plus annoncées comme telles',
     "old": '        "ESTIMATES (not exact)\\n"',
     "new": '        "VALUES\\n"'},

    {"property": "L4", "file": M,
     "what": 'la confirmation ne vérifie plus la proposition',
     "old": '    m = _verifiee(proposee)\n    from openinterests.notify import recommendations as rt\n',
     "new": '    m = {c: v for c, v in proposee.items() if c in FIELDS}\n    from openinterests.notify import recommendations as rt\n'},

    {"property": "L4", "file": M,
     "what": "le second écran n'annonce plus qu'aucune décision n'existe",
     "old": '        "NOTHING HAS BEEN DECIDED YET.\\n"',
     "new": '        "\\n"'},

    {"property": "L4", "file": M,
     "what": 'une décision non publiée est affichée comme publiée',
     "old": '    etat = PUBLIEE if publication is not None else NON_ETABLIE',
     "new": '    etat = PUBLIEE'},

    {"property": "L4", "file": M,
     "what": "ce qui n'est pas une publication vaut publication",
     "old": '    if publication is not None and not (isinstance(publication, dict)',
     "new": '    if False and not (isinstance(publication, dict)'},

    {"property": "L4", "file": M,
     "what": "la borne ne mesure plus l'état le plus long",
     "old": '    return len(texte_initial(proposee, maintenant=maintenant))',
     "new": '    return 0'},

    # ------------------------------------------------------------------
    # PROPOSER LE MESSAGE DANS UN ORDRE SÛR. Un message actionnable que
    # le registre ne connaît pas recevrait un clic sans rien à quoi le
    # comparer : l'ordre des trois gestes EST la garantie.
    # ------------------------------------------------------------------

    {"property": "L4", "file": O,
     "what": 'le premier envoi part avec son clavier',
     "old": '        rendu = self._transport.send_message(self._jeton, self._chat, texte,\n                                             reply_markup=None,\n                                             html=_papier(fiche))',
     "new": '        rendu = self._transport.send_message(self._jeton, self._chat, texte,\n                                             reply_markup=_clavier("x"),\n                                             html=_papier(fiche))'},

    {"property": "L4", "file": O,
     "what": "la proposition n'enregistre plus le message rendu",
     "old": '            proposee = self._proposeur.propose(fiche, boundary=boundary,\n                                               message_id=message_id)',
     "new": '            proposee = self._proposeur.propose(fiche, boundary=boundary)'},

    {"property": "L4", "file": O,
     "what": 'un identifiant de message inutilisable est accepté',
     "old": '    if isinstance(message_id, bool) or not isinstance(message_id, int) \\\n            or message_id <= 0:',
     "new": '    if False:'},

    {"property": "L4", "file": O,
     "what": "le clavier n'est plus posé après la proposition",
     "old": '        self.armer(proposee)\n        return proposee',
     "new": '        return proposee'},

    {"property": "L4", "file": O,
     "what": "un message orphelin n'est plus marqué void",
     "old": '            self._void(message_id)\n            raise\n\n        if proposee.get("strategy_id") != strategy_id:',
     "new": '            raise\n\n        if proposee.get("strategy_id") != strategy_id:'},

    {"property": "L4", "file": O,
     "what": "l'échec du marquage void masque la cause réelle",
     "old": '        except Exception:                            # noqa: BLE001\n            pass',
     "new": '        except Exception as exc:                     # noqa: BLE001\n            raise ExecutionRefusal(str(exc)) from None'},

    {"property": "L4", "file": O,
     "what": 'une stratégie discordante passe pour concordante',
     "old": '        if proposee.get("strategy_id") != strategy_id:',
     "new": '        if False:'},

    {"property": "L4", "file": O,
     "what": 'une stratégie absente est affichée quand même',
     "old": '        if not isinstance(strategy_id, str) or not strategy_id:',
     "new": '        if False:'},

    {"property": "L4", "file": O,
     "what": 'le clavier se pose sans nonce exploitable',
     "old": '        if not isinstance(nonce, str) or not nonce:',
     "new": '        if False:'},

    {"property": "L4", "file": O,
     "what": "le clavier se pose sur un message qu'on ne sait pas désigner",
     "old": '        if isinstance(message_id, bool) or not isinstance(message_id, int) \\\n                or message_id <= 0:',
     "new": '        if False:'},

    {"property": "L4", "file": O,
     "what": "la donnée de rappel est recopiée au lieu d'être dérivée",
     "old": '                                  "callback_data": callback_data(geste, nonce)}',
     "new": '                                  "callback_data": f"{geste}-{nonce}"}'},

    {"property": "L4", "file": O,
     "what": "l'émetteur accepte un transport absent",
     "old": '        if transport is None:',
     "new": '        if False:'},

    {"property": "L4", "file": O,
     "what": "l'émetteur sans écrivain tente de proposer",
     "old": '        if self._proposeur is None:',
     "new": '        if False:'},

    {"property": "L4", "file": O,
     "what": 'le clavier perd le bouton de refus',
     "old": 'BOUTONS = (("Review order", APPROUVER), ("Reject", REFUSER))',
     "new": 'BOUTONS = (("Review order", APPROUVER),)'},

    # ------------------------------------------------------------------
    # RÉPONDRE AUX APPUIS ET AFFICHER LA DÉCISION PUBLIÉE. Ce qui
    # s'affiche après un appui est ce que le registre établit : aucun
    # écran ne devance le disque, et la reprise rattrape ce qui manque.
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # LE SERVICE D'APPROBATION ET SON TRANSPORT RÉEL. Une rupture arrête,
    # une panne se nomme, la reprise précède la lecture, l'offset suit
    # les mises à jour lues, et le jeton n'atteint jamais une erreur.
    {"property": "L4", "file": SV,
     "what": "un écrivain brisé ne stoppe plus le service",
     "old": '            if self._brise() is not None:\n                raise ArretService(\n                    f"écrivain brisé : {self._brise()}") from exc\n            raise',
     "new": '            return None'},
    {"property": "L4", "file": SV,
     "what": "l'offset n'avance plus : chaque tour relit les mêmes appuis",
     "old": '                self.offset = identifiant + 1',
     "new": '                pass'},
    {"property": "L4", "file": SV,
     "what": "la boucle démarre sans reprise",
     "old": '            self.demarrer()\n            log.info("service prêt',
     "new": '            log.info("service prêt'},
    {"property": "L4", "file": SV,
     "what": "un chat de groupe reçoit une identité par défaut",
     "old": '    elif chat > 0:',
     "new": '    elif True:'},
    {"property": "L4", "file": SV,
     "what": "une panne de lecture n'attend plus avant de relire",
     "old": '            if self._pause is not None:\n                self._pause(PAUSE_PANNE_S)',
     "new": '            pass'},
    {"property": "L4", "file": TT,
     "what": "une édition sans effet redevient une panne",
     "old": '        if SANS_EFFET in str(exc):',
     "new": '        if False:'},
    {"property": "L4", "file": TT,
     "what": "une réponse non ok est lue comme un résultat",
     "old": '    if not isinstance(reponse, dict) or reponse.get("ok") is not True:',
     "new": '    if False:'},
    {"property": "L4", "file": TT,
     "what": "retirer un clavier n'envoie plus de clavier vide",
     "old": '                   "reply_markup": reply_markup if reply_markup is not None\n                   else {"inline_keyboard": []}}',
     "new": '                   "reply_markup": reply_markup}'},

    {"property": "L4", "file": RC,
     "what": 'un appui refusé poursuit vers la décision',
     "old": '        if verdict["verdict"] == REFUSE:',
     "new": '        if False:'},

    {"property": "L4", "file": RC,
     "what": "le premier appui n'est plus gardé en mémoire",
     "old": '            self._premiers.add((nonce, auteur))',
     "new": '            pass'},

    {"property": "L4", "file": RC,
     "what": "l'écran de confirmation vient du message affiché",
     "old": '            ecran = texte_confirmation(proposition, confirmer_avant=limite,',
     "new": '            ecran = self._transport.envoyes[message_id]["text"] or texte_confirmation(proposition, confirmer_avant=limite,'},

    {"property": "L4", "file": RC,
     "what": 'le second écran perd Reject',
     "old": 'BOUTONS_CONFIRMATION = (("Place order", CONFIRMER), ("Reject", REFUSER))',
     "new": 'BOUTONS_CONFIRMATION = (("Place order", CONFIRMER),)'},

    {"property": "L4", "file": RC,
     "what": "l'alerte se compose après l'écriture",
     "old": '        alerte = (texte_alerte(proposition)\n                  if verdict["verdict"] == DECISION_APPROUVEE and not papiere\n                  else None)\n        if papiere:',
     "new": '        alerte = None\n        if papiere:'},

    {"property": "L4", "file": RC,
     "what": "l'alerte ne vient plus du registre",
     "old": '                    self._jeton, appui_id, alerte or verdict["reponse"],\n                    alert=alerte is not None)',
     "new": '                    self._jeton, appui_id, verdict["reponse"],\n                    alert=False)'},

    {"property": "L4", "file": RC,
     "what": "l'écran final garde ses boutons",
     "old": '        self._transport.edit_message_reply_markup(\n            self._jeton, self._chat, message_id, reply_markup=None)',
     "new": '        pass'},

    {"property": "L4", "file": RC,
     "what": "un affichage en retard fait lever au lieu d'être nommé",
     "old": '            retard = f"affichage en retard ({exc}) — la reprise le rattrape"',
     "new": '            raise'},

    {"property": "L4", "file": RC,
     "what": 'la reprise ne rattrape plus les écrans des décisions publiées',
     "old": '                self._afficher(self._message(proposition, cartes),\n                               texte_final(proposition, ligne, publication),\n                               html=ux_papier(proposition))',
     "new": '                pass'},

    {"property": "L4", "file": RC,
     "what": "la reprise ne restaure plus l'écran initial",
     "old": '                self._transport.edit_message_text(\n                    self._jeton, self._chat, message_id,\n                    self._ecran_initial(proposition), html=ux_papier(proposition))',
     "new": '                pass'},

    {"property": "L4", "file": RC,
     "what": 'la reprise ne repose plus le clavier',
     "old": '                self._emetteur.armer({**proposition, "message_id": message_id})',
     "new": '                pass'},

    {"property": "L4", "file": RC,
     "what": 'la reprise ramène une intention déjà décidée à son écran initial',
     "old": '            if ident in decidees or fin_locale(intentions, ident)["fin"] != VIVANTE:',
     "new": '            if fin_locale(intentions, ident)["fin"] != VIVANTE:'},

    {"property": "L4", "file": RC,
     "what": 'un appui sans identifiant est traité',
     "old": '        if not isinstance(appui_id, str) or not appui_id:',
     "new": '        if False:'},

    {"property": "L4", "file": RC,
     "what": 'un répondeur sans ses pièces est construit',
     "old": '        if transport is None or decideur is None or emetteur is None:',
     "new": '        if False:'},

    {"property": "L4", "file": M,
     "what": "l'alerte n'est plus bornée",
     "old": '    if len(texte) > LIMITE_ALERTE:',
     "new": '    if False:'},

    # Constats du gate QA (#495) : une panne se NOMME, une erreur de
    # programmation REMONTE.

    {"property": "L4", "file": RC,
     "what": 'une erreur de programmation passe pour un affichage en retard',
     "old": '        except TelegramError as exc:',
     "new": '        except Exception as exc:'},

    {"property": "L4", "file": RC,
     "what": "un écran final non rattrapé n'est plus nommé",
     "old": '                echecs.append({"intention_id": ligne["intention_id"],\n                               "raison": f"écran final non rattrapé ({exc})"})',
     "new": '                pass'},

    {"property": "L4", "file": RC,
     "what": "un écran initial non rendu n'est plus nommé",
     "old": '                echecs.append({"intention_id": ident,\n                               "raison": f"écran initial non rendu ({exc})"})',
     "new": '                pass'},

    # ------------------------------------------------------------------
    # CÂBLER L'ORDRE APPROUVÉ. L'accord consommé détermine seul l'ordre
    # préparé ; le prix envoyé est celui de la fiche, l'expiration n'est
    # jamais laissée posée, et un accord ne prépare qu'un ordre au plus.
    # ------------------------------------------------------------------

    {"property": "L4", "file": AO,
     "what": "l'expiration n'est plus posée avant l'appel signé",
     "old": '                signataire.set_expires_after(expire)',
     "new": '                signataire.set_expires_after(None)'},
    {"property": "L4", "file": AO,
     "what": "l'expiration est affectée à l'enveloppe au lieu du SDK",
     "old": '                signataire.set_expires_after(expire)',
     "new": '                signataire.expires_after = expire'},
    {"property": "L4", "file": AO,
     "what": "l'expiration n'est plus remise à None après l'appel",
     "old": '        finally:\n            signataire.set_expires_after(None)\n        if self._stop is not None:',
     "new": '        finally:\n            pass\n        if self._stop is not None:'},
    {"property": "L4", "file": AO,
     "what": "le prix envoyé n'est plus celui de la fiche",
     "old": '                    ordre["limit_px"], {"limit": dict(IOC["limit"])},',
     "new": '                    ordre["limit_px"] * 1.001, {"limit": dict(IOC["limit"])},'},
    {"property": "L4", "file": AO,
     "what": "l'ordre n'est plus un IOC",
     "old": 'IOC = MappingProxyType({"limit": {"tif": "Ioc"}})',
     "new": 'IOC = MappingProxyType({"limit": {"tif": "Gtc"}})'},
    {"property": "L4", "file": AO,
     "what": 'le sens envoyé est inversé',
     "old": '                    ordre["coin"], ordre["side"] > 0, ordre["qty"],',
     "new": '                    ordre["coin"], ordre["side"] < 0, ordre["qty"],'},
    {"property": "L4", "file": AO,
     "what": "la quantité envoyée n'est plus celle de la fiche",
     "old": '                    ordre["coin"], ordre["side"] > 0, ordre["qty"],',
     "new": '                    ordre["coin"], ordre["side"] > 0, ordre["qty"] * 2,'},
    {"property": "L4", "file": AO,
     "what": "le port accepte une ouverture d'une autre valeur",
     "old": '                or recu != {k: ordre[k] for k in recu}:',
     "new": '                or False:'},
    {"property": "L4", "file": AO,
     "what": 'le port accepte une ouverture portant un champ de plus',
     "old": '        if set(order) != {"cloid", "coin", "side", "qty", "reduce_only"} \\\n',
     "new": '        if False \\\n'},
    {"property": "L4", "file": AO,
     "what": 'le port signe une seconde ouverture',
     "old": '        if self._emis:',
     "new": '        if False:'},
    {"property": "L4", "file": AO,
     "what": 'une sortie garde une expiration résiduelle',
     "old": '            self._sans_expiration()\n            return self._transport.place(order)',
     "new": '            return self._transport.place(order)'},
    {"property": "L4", "file": AO,
     "what": 'une annulation garde une expiration résiduelle',
     "old": '        self._sans_expiration()\n        return self._transport.cancel(cloid, coin)',
     "new": '        return self._transport.cancel(cloid, coin)'},
    {"property": "L4", "file": AO,
     "what": "le retrait de l'expiration ne retire rien",
     "old": '        signataire = self._transport._signing()\n        signataire.set_expires_after(None)\n\n',
     "new": '        signataire = self._transport._signing()\n\n'},
    {"property": "L4", "file": AO,
     "what": "une panne du signataire lève au lieu d'être inconnue",
     "old": '                return {"outcome": UNKNOWN,\n                        "why": f"{type(exc).__name__} sur l\'ordre approuvé"}',
     "new": '                raise'},
    {"property": "L4", "file": AO,
     "what": "l'expiration n'est plus en millisecondes",
     "old": '    return int(lu.replace(tzinfo=timezone.utc).timestamp()) * 1000',
     "new": '    return int(lu.replace(tzinfo=timezone.utc).timestamp())'},
    {"property": "L4", "file": AO,
     "what": 'un instant non canonique est accepté',
     "old": '    if lu.strftime(FORMAT_UTC) != horodatage:',
     "new": '    if False:'},
    {"property": "L4", "file": AO,
     "what": 'une fiche sans sens, quantité ou expiration lisible donne un ordre',
     "old": '    if sens is None or quantite is None or expire is None \\\n',
     "new": '    if False \\\n'},
    {"property": "L4", "file": AO,
     "what": 'un prix booléen est accepté',
     "old": '            or isinstance(prix, bool) or not isinstance(prix, (int, float)) \\\n',
     "new": '            or not isinstance(prix, (int, float)) \\\n'},
    {"property": "L4", "file": AO,
     "what": 'un prix non fini ou nul est accepté',
     "old": '            or not math.isfinite(prix) or prix <= 0:',
     "new": '            or False:'},
    {"property": "L4", "file": AO,
     "what": 'un accord non consommable est poursuivi',
     "old": '        if not verdict["consommable"]:',
     "new": '        if False:'},
    {"property": "L4", "file": AO,
     "what": "la frontière fournie n'est plus rattachée au cloid durable",
     "old": '        if fiche["cloid"] != client_id(strategie, fiche["coin"], boundary,',
     "new": '        if False and fiche["cloid"] != client_id(strategie, fiche["coin"], boundary,'},
    {"property": "L4", "file": AO,
     "what": "le compte de la fiche n'est plus comparé au transport",
     "old": '        if (fiche["network"], fiche["account"]) != (',
     "new": '        if (fiche["network"], self._transport.account_address) != ('},
    {"property": "L4", "file": AO,
     "what": "le réseau de la fiche n'est plus comparé au transport",
     "old": '        if (fiche["network"], fiche["account"]) != (',
     "new": '        if (self._transport.network, fiche["account"]) != ('},
    {"property": "L4", "file": AO,
     "what": "le signataire n'est plus résolu avant la consommation",
     "old": '        self._transport._signing()\n        self.consume(intention_id)',
     "new": '        self.consume(intention_id)'},
    {"property": "L4", "file": AO,
     "what": 'le dernier contrôle de fenêtre disparaît',
     "old": '        if not dans_la_fenetre(fiche, self._now()):',
     "new": '        if False:'},
    {"property": "L4", "file": AO,
     "what": "l'ordre part sous une autre stratégie",
     "old": '                             candidate=strategie)',
     "new": '                             candidate=strategie + "-bis")'},
    {"property": "L4", "file": AO,
     "what": "le sens remis à l'exécuteur n'est plus celui de la fiche",
     "old": '                                    side=SENS[fiche["side"]],',
     "new": '                                    side=1,'},
    {"property": "L4", "file": AO,
     "what": "la quantité remise à l'exécuteur n'est plus celle du port (la fiche, ou l'ordre dans ses plafonds)",
     "old": '                                    qty=port.quantite, boundary=boundary)',
     "new": '                                    qty=port.quantite * 2, boundary=boundary)'},
    {"property": "L4", "file": AO,
     "what": "un ordre au-delà du plafond de quantité de la fiche passe (Momentum, 2026-10-04)",
     "old": '    if quantite > ordre["qty"]:',
     "new": '    if False:'},
    {"property": "L4", "file": AO,
     "what": "un ordre au-delà de la limite de prix de la fiche passe (Momentum, 2026-10-04)",
     "old": '    if (prix > ordre["limit_px"]) if ordre["side"] > 0 else (prix < ordre["limit_px"]):',
     "new": '    if False:'},
    {"property": "L4", "file": AO,
     "what": "la limite de prix d'un achat et d'une vente sont inversées (Momentum, 2026-10-04)",
     "old": '    if (prix > ordre["limit_px"]) if ordre["side"] > 0 else (prix < ordre["limit_px"]):',
     "new": '    if (prix < ordre["limit_px"]) if ordre["side"] > 0 else (prix > ordre["limit_px"]):'},
    {"property": "L4", "file": AO,
     "what": "l'ordre dans les plafonds est ignoré : la fiche part telle quelle",
     "old": '    return dict(ordre, qty=quantite, limit_px=prix)',
     "new": '    return ordre'},
    {"property": "L4", "file": AO,
     "what": "un target sans issue est avalé quand l'exécuteur lève",
     "old": '            raise erreur',
     "new": '            return None'},
    {"property": "L4", "file": AO,
     "what": "un target sans issue passe pour un succès",
     "old": '        raise ExecutionRefusal(\n            f"{intention_id} : target sans issue lisible',
     "new": '        return None\n        raise ExecutionRefusal(\n            f"{intention_id} : target sans issue lisible'},
    {"property": "L4", "file": AO,
     "what": "la reprise traite une intention qui n'est pas en vol",
     "old": '        if fin["fin"] != EN_VOL:',
     "new": '        if False:'},
    {"property": "L4", "file": AO,
     "what": "un journal illisible fait lever au lieu d'être constaté",
     "old": '        except (OSError, ExecutionRefusal):\n            lignes = None',
     "new": '        except ZeroDivisionError:\n            lignes = None'},
    {"property": "L4", "file": AO,
     "what": 'un target seul reçoit une issue',
     "old": '        if issue is None:\n            return None',
     "new": '        if False:\n            return None'},
    {"property": "L4", "file": AO,
     "what": "une consommation sans target n'est plus une fin locale",
     "old": '    if not any(l.get("event") == "target" and l.get("cloid") == cloid',
     "new": '    if False and any(l.get("event") == "target" and l.get("cloid") == cloid'},
    {"property": "L4", "file": AO,
     "what": "l'accusé l'emporte sur une indétermination postérieure",
     "old": 'ISSUES_ECHANGE = ("undetermined", "closed rejected", "ack")',
     "new": 'ISSUES_ECHANGE = ("ack", "closed rejected", "undetermined")'},
    {"property": "L4", "file": AO,
     "what": 'toute clôture passe pour un rejet',
     "old": '                   and (not raison or l.get("reason") == raison)]',
     "new": '                   ]'},
    {"property": "L4", "file": AO,
     "what": "l'issue recopiée se dit locale",
     "old": '                "nature": ECHANGE, "issue": issue, "cloid": cloid,',
     "new": '                "nature": "locale", "issue": issue, "cloid": cloid,'},
    {"property": "L4", "file": AO,
     "what": "un échec d'écriture de l'issue ne brise plus le runner",
     "old": '            self._brise = f"écriture de l\'issue levée ({exc})"\n            raise\n',
     "new": '            raise\n'},
    {"property": "L4", "file": AO,
     "what": "une lecture d'état n'est plus déléguée",
     "old": '        return self._transport.snapshot()',
     "new": '        return {"outcome": "rejected"}'},
    {"property": "L4", "file": AO,
     "what": "orderStatus n'est plus délégué",
     "old": '        return self._transport.order_status(cloid)',
     "new": '        return {}'},

    # ------------------------------------------------------------------
    # GELER LE PLAN DU CANARY. La taille et le capital se dérivent, le
    # plafond rend INEXÉCUTABLE, et seul un GO qui nomme l'empreinte du
    # plan et du code, sous le plafond et dans sa fenêtre, ouvre un run.
    # ------------------------------------------------------------------
    {"property": "L4", "file": CP,
     "what": 'le plafond normatif bouge',
     "old": 'PLAFOND_USD = 50',
     "new": 'PLAFOND_USD = 51'},
    {"property": "L4", "file": CP,
     "what": 'le notionnel minimal bouge',
     "old": 'NOTIONNEL_MIN_USD = Decimal(10)',
     "new": 'NOTIONNEL_MIN_USD = Decimal(9)'},
    {"property": "L4", "file": CP,
     "what": 'le coût de clôture bouge',
     "old": 'COUT_CLOTURE = Decimal("0.001")',
     "new": 'COUT_CLOTURE = Decimal("0.002")'},
    {"property": "L4", "file": CP,
     "what": "la quantité s'arrondit vers le bas",
     "old": '        rounding=ROUND_CEILING) * pas',
     "new": '        ) * pas'},
    {"property": "L4", "file": CP,
     "what": "le capital s'arrondit vers le bas",
     "old": '               .to_integral_value(rounding=ROUND_CEILING))',
     "new": '               .to_integral_value())'},
    {"property": "L4", "file": CP,
     "what": "les frais ne comptent qu'une fois",
     "old": '(1 + 2 * taker + COUT_CLOTURE) + notionnel)',
     "new": '(1 + taker + COUT_CLOTURE) + notionnel)'},
    {"property": "L4", "file": CP,
     "what": 'la marge initiale disparaît du capital',
     "old": '(1 + 2 * taker + COUT_CLOTURE) + notionnel)',
     "new": '(1 + 2 * taker + COUT_CLOTURE))'},
    {"property": "L4", "file": CP,
     "what": 'un réseau non déclaré est accepté',
     "old": '    if network not in RESEAUX:',
     "new": '    if False:'},
    {"property": "L4", "file": CP,
     "what": 'un nom vide est accepté',
     "old": '        if not isinstance(valeur, str) or not valeur:',
     "new": '        if not isinstance(valeur, str):'},
    {"property": "L4", "file": CP,
     "what": 'un pas booléen est accepté',
     "old": '    if isinstance(sz_decimals, bool) or not isinstance(sz_decimals, int) \\\n',
     "new": '    if not isinstance(sz_decimals, int) \\\n'},
    {"property": "L4", "file": CP,
     "what": 'un pas trop fin est accepté',
     "old": '            or not 0 <= sz_decimals <= 6:',
     "new": '            or not 0 <= sz_decimals:'},
    {"property": "L4", "file": CP,
     "what": 'un approbateur sans identité est accepté',
     "old": '    if origine not in ("telegram", "policy") or approver.endswith(":"):',
     "new": '    if origine not in ("telegram", "policy"):'},
    {"property": "L4", "file": CP,
     "what": 'une politique approuve sur mainnet',
     "old": '    if network == "mainnet" and origine == "policy":',
     "new": '    if False:'},
    {"property": "L4", "file": CP,
     "what": 'le plafond pile est refusé',
     "old": '    if capital > PLAFOND_USD:',
     "new": '    if capital >= PLAFOND_USD:'},
    {"property": "L4", "file": CP,
     "what": 'une lecture sans ses trois champs est lue',
     "old": '    if not isinstance(lecture, dict) or set(lecture) != set(LECTURE):',
     "new": '    if not isinstance(lecture, dict):'},
    {"property": "L4", "file": CP,
     "what": 'une lecture non datée est acceptée',
     "old": '    if valeur is None or _instant(lecture["read_at"]) is None \\\n',
     "new": '    if valeur is None \\\n'},
    {"property": "L4", "file": CP,
     "what": 'une lecture sans source est acceptée',
     "old": '            or not lecture["source"]:',
     "new": '            or False:'},
    {"property": "L4", "file": CP,
     "what": 'un instant non canonique est accepté',
     "old": '    if lu.strftime(FORMAT_UTC) != texte:',
     "new": '    if False:'},
    {"property": "L4", "file": CP,
     "what": 'le plan ne porte plus sa stratégie',
     "old": 'f"canary-{run}"',
     "new": 'f"canary"'},
    {"property": "L4", "file": CP,
     "what": "le plan cesse d'être exploratoire",
     "old": '"exploratory": True}',
     "new": '"exploratory": False}'},
    {"property": "L4", "file": CP,
     "what": 'le digest oublie L1–L3',
     "old": '    chemins = sorted(_ICI.glob("*.py")) + [_ICI.parent / n\n                                           for n in MODULES_L1_L3]',
     "new": '    chemins = sorted(_ICI.glob("*.py"))'},
    {"property": "L4", "file": CP,
     "what": 'un GO à champ de trop est lu',
     "old": '    if not isinstance(go, dict) or set(go) != attendus:',
     "new": '    if not isinstance(go, dict) or not attendus <= set(go):'},
    {"property": "L4", "file": CP,
     "what": "un run de suite n'est plus reconnu",
     "old": '    suite = isinstance(go, dict) and "previous_run" in go',
     "new": '    suite = False'},
    {"property": "L4", "file": CP,
     "what": "le GO d'un autre run est accepté",
     "old": '    if go["run"] != plan["run"]:',
     "new": '    if False:'},
    {"property": "L4", "file": CP,
     "what": 'une empreinte divergente est acceptée',
     "old": '    if go["plan_sha256"] != empreinte(plan):',
     "new": '    if False:'},
    {"property": "L4", "file": CP,
     "what": 'un autre code est accepté',
     "old": '    if go["modules_sha256"] != modules_digest():',
     "new": '    if False:'},
    {"property": "L4", "file": CP,
     "what": 'un montant booléen est accepté',
     "old": '    if isinstance(depot, bool) or not isinstance(depot, (int, float)) \\\n',
     "new": '    if not isinstance(depot, (int, float)) \\\n'},
    {"property": "L4", "file": CP,
     "what": 'un montant au-dessus du plafond est accepté',
     "old": '            or not 0 <= depot <= PLAFOND_USD:',
     "new": '            or not 0 <= depot:'},
    {"property": "L4", "file": CP,
     "what": 'un run de suite dépose',
     "old": '        if depot != 0 or not isinstance(go["previous_run"], str) \\\n',
     "new": '        if not isinstance(go["previous_run"], str) \\\n'},
    {"property": "L4", "file": CP,
     "what": 'un run de suite se nomme lui-même',
     "old": '                or go["previous_run"] in ("", plan["run"]) \\\n',
     "new": '                or go["previous_run"] in ("",) \\\n'},
    {"property": "L4", "file": CP,
     "what": 'un solde attendu illisible est accepté',
     "old": '                or read_quantity(solde) is None:',
     "new": '                or False:'},
    {"property": "L4", "file": CP,
     "what": "le solde attendu n'est plus le dépôt",
     "old": '        solde = depot\n',
     "new": '        solde = plan["b_canary"]\n'},
    {"property": "L4", "file": CP,
     "what": 'un solde sous le capital est accepté',
     "old": '    if solde < plan["b_canary"]:',
     "new": '    if False:'},
    {"property": "L4", "file": CP,
     "what": 'une fenêtre vide est acceptée',
     "old": '    if debut is None or fin is None or not debut < fin:',
     "new": '    if debut is None or fin is None:'},
    {"property": "L4", "file": CP,
     "what": 'un GO expiré est accepté',
     "old": '    if not debut <= maintenant <= fin:',
     "new": '    if not debut <= maintenant:'},

    # ------------------------------------------------------------------
    # JUGER UN RUN DU CANARY. Quatorze critères en quatre classes, le
    # verdict par priorité, les constats à côté, et aucune exécution
    # prouvée par vacuité.
    # ------------------------------------------------------------------
    {"property": "L4", "file": CR,
     "what": 'C13 peut être fourni',
     "old": '    if inconnus_cles or DERIVE in constats:',
     "new": '    if inconnus_cles:'},
    {"property": "L4", "file": CR,
     "what": 'un critère hors liste est accepté',
     "old": '    inconnus_cles = set(constats) - set(CRITERES)',
     "new": '    inconnus_cles = set()'},
    {"property": "L4", "file": CR,
     "what": 'un constat mal formé devient une absence',
     "old": '        if not isinstance(fourni, dict) or set(fourni) != {\n                "classe", "preuve", "exerce"}:\n            raise ExecutionRefusal(',
     "new": '        if False:\n            raise ExecutionRefusal('},
    {"property": "L4", "file": CR,
     "what": 'une preuve absente devient établie',
     "old": '            classes[critere] = constat(NON_ETABLI, "aucun constat produit")',
     "new": '            classes[critere] = constat(ETABLI, "aucun constat produit")'},
    {"property": "L4", "file": CR,
     "what": 'C13 est établi malgré un inconnu',
     "old": '    classes[DERIVE] = (constat(INCONNU, f"inconnus : {inconnus}") if inconnus',
     "new": '    classes[DERIVE] = (constat(ETABLI, f"inconnus : {inconnus}") if inconnus'},
    {"property": "L4", "file": CR,
     "what": 'tout est requis sans exécution',
     "old": '    requis = set(CRITERES) if execution else set(REQUIS_SANS_EXECUTION) | {',
     "new": '    requis = set(CRITERES) if True else set(REQUIS_SANS_EXECUTION) | {'},
    {"property": "L4", "file": CR,
     "what": "un facultatif exercé n'est plus requis",
     "old": '        c for c in REQUIS_SI_EXERCES if classes[c]["exerce"]}',
     "new": '        c for c in REQUIS_SI_EXERCES if False}'},
    {"property": "L4", "file": CR,
     "what": "C9 n'est plus requis sans exécution",
     "old": 'REQUIS_SANS_EXECUTION = ("C1", "C2", "C3", "C9", "C11", "C12", "C13",',
     "new": 'REQUIS_SANS_EXECUTION = ("C1", "C2", "C3", "C11", "C12", "C13",'},
    {"property": "L4", "file": CR,
     "what": "C10 n'est plus requis une fois exercé",
     "old": 'REQUIS_SI_EXERCES = ("C4", "C5", "C10")',
     "new": 'REQUIS_SI_EXERCES = ("C4", "C5")'},
    {"property": "L4", "file": CR,
     "what": 'un inconnu ne suspend plus le verdict',
     "old": '    if portant(INCONNU):\n        verdict = NON_TERMINE\n    elif',
     "new": '    if False:\n        verdict = NON_TERMINE\n    elif'},
    {"property": "L4", "file": CR,
     "what": 'une contradiction ne fait plus échouer',
     "old": '    elif portant(CONTREDIT):\n        verdict = FAIL',
     "new": '    elif False:\n        verdict = FAIL'},
    {"property": "L4", "file": CR,
     "what": "une contradiction l'emporte sur un inconnu",
     "old": '    if portant(INCONNU):\n        verdict = NON_TERMINE\n    elif portant(CONTREDIT):\n        verdict = FAIL',
     "new": '    if portant(CONTREDIT):\n        verdict = FAIL\n    elif portant(INCONNU):\n        verdict = NON_TERMINE'},
    {"property": "L4", "file": CR,
     "what": 'un requis non établi ne suspend plus',
     "old": '    elif [c for c in portant(NON_ETABLI) if c in requis]:',
     "new": '    elif False:'},
    {"property": "L4", "file": CR,
     "what": 'un run sans exécution passe',
     "old": '        verdict = PASS if execution else NON_OUVERT',
     "new": '        verdict = PASS'},
    {"property": "L4", "file": CR,
     "what": 'les constats cachent les non établis',
     "old": '                         if criteres[c]["classe"] != ETABLI]}',
     "new": '                         if criteres[c]["classe"] in (CONTREDIT, INCONNU)]}'},
    {"property": "L4", "file": CR,
     "what": 'un constat sans classe connue est accepté',
     "old": '    if classe not in CLASSES:',
     "new": '    if False:'},
    {"property": "L4", "file": CR,
     "what": 'un constat sans preuve est accepté',
     "old": '    if not isinstance(preuve, str) or not preuve:',
     "new": '    if not isinstance(preuve, str):'},
    {"property": "L4", "file": CR,
     "what": "non exercé s'applique à toute classe",
     "old": '    if exerce is not True and (exerce is not False or classe != NON_ETABLI):',
     "new": '    if exerce is not True and exerce is not False:'},
    {"property": "L4", "file": CR,
     "what": 'un exercé non booléen est accepté',
     "old": '    if exerce is not True and (exerce is not False or classe != NON_ETABLI):',
     "new": '    if exerce is False and classe != NON_ETABLI:'},
    {"property": "L4", "file": CR,
     "what": 'une exécution non booléenne est acceptée',
     "old": '    if execution is not True and execution is not False:',
     "new": '    if False:'},
    {"property": "L4", "file": CR,
     "what": "un fill réconcilié n'est plus une exécution",
     "old": '    if any(read_quantity(i.get("fills")) is not None for i in issues):',
     "new": '    if False:'},
    {"property": "L4", "file": CR,
     "what": 'un non-envoi à oid est une preuve',
     "old": '        prouvee = (fin == NON_ENVOYEE and oid is None',
     "new": '        prouvee = (fin == NON_ENVOYEE'},
    {"property": "L4", "file": CR,
     "what": 'un rejet à oid est une preuve',
     "old": '                   or fin == REJETEE and oid is None',
     "new": '                   or fin == REJETEE'},
    {"property": "L4", "file": CR,
     "what": 'un accusé non réconcilié est une preuve',
     "old": '                   and zero_reel(fills))',
     "new": '                   )'},
    {"property": "L4", "file": CR,
     "what": 'un accusé à oid booléen est une preuve',
     "old": '                   and not isinstance(oid, bool)\n',
     "new": '\n'},
    {"property": "L4", "file": CR,
     "what": 'une fin non prouvée passe',
     "old": '        if not prouvee:\n            return None',
     "new": '        if False:\n            return None'},
    {"property": "L4", "file": CR,
     "what": 'une seule lecture finale suffit',
     "old": '    if len(lectures) != 2 or not all(',
     "new": '    if not all('},
    {"property": "L4", "file": CR,
     "what": 'une lecture inexploitable est acceptée',
     "old": '            l.get("exploitable") is True and zero_reel(l.get("position"))',
     "new": '            zero_reel(l.get("position"))'},
    {"property": "L4", "file": CR,
     "what": 'une position résiduelle est acceptée',
     "old": '            l.get("exploitable") is True and zero_reel(l.get("position"))',
     "new": '            l.get("exploitable") is True'},
    {"property": "L4", "file": CR,
     "what": "un fill d'oid inconnu est accepté",
     "old": '            and zero_reel(l.get("fills_oid_inconnu")) for l in lectures):',
     "new": '            for l in lectures):'},
    {"property": "L4", "file": CR,
     "what": "un premier fill contredit l'exécution",
     "old": '    if (premier_fill is None) == jugement["execution"]:',
     "new": '    if False:'},
    {"property": "L4", "file": CR,
     "what": 'des champs de trop sont acceptés',
     "old": '    if not isinstance(valeurs, dict) or set(valeurs) != set(champs):',
     "new": '    if not isinstance(valeurs, dict) or not set(champs) <= set(valeurs):'},
    {"property": "L4", "file": CR,
     "what": 'un compteur négatif est accepté',
     "old": '        admis = (isinstance(valeur, int) and valeur >= 0 if entier',
     "new": '        admis = (isinstance(valeur, int) if entier'},
    {"property": "L4", "file": CR,
     "what": 'un compteur flottant est accepté',
     "old": '        admis = (isinstance(valeur, int) and valeur >= 0 if entier',
     "new": '        admis = (isinstance(valeur, (int, float)) and valeur >= 0 if entier'},
    {"property": "L4", "file": CR,
     "what": 'un coût textuel est accepté',
     "old": '                 else valeur is None or isinstance(valeur, (int, float)))',
     "new": '                 else True)'},
    {"property": "L4", "file": CR,
     "what": 'un booléen passe pour un nombre',
     "old": '        if isinstance(valeur, bool) or not admis:',
     "new": '        if not admis:'},
    {"property": "L4", "file": CR,
     "what": "le rapport cesse d'être exploratoire",
     "old": '             "exploratory": True}',
     "new": '             "exploratory": False}'},
    {"property": "L4", "file": CR,
     "what": 'le rapport ne porte plus son empreinte',
     "old": '    return {**corps, "sha256": empreinte(corps)}',
     "new": '    return {**corps, "sha256": empreinte({})}'},
    {"property": "L4", "file": CR,
     "what": 'un rapport altéré est publié',
     "old": '    if document.get("sha256") != empreinte(corps):',
     "new": '    if False:'},
    {"property": "L4", "file": CR,
     "what": 'un booléen passe pour un zéro',
     "old": '    return type(valeur) in (int, float) and valeur == 0',
     "new": '    return valeur == 0'},
    {"property": "L4", "file": CR,
     "what": 'une position booléenne passe pour nulle',
     "old": '            l.get("exploitable") is True and zero_reel(l.get("position"))',
     "new": '            l.get("exploitable") is True and l.get("position") == 0'},
    {"property": "L4", "file": CR,
     "what": 'un compte booléen de fills inconnus passe pour nul',
     "old": '            and zero_reel(l.get("fills_oid_inconnu")) for l in lectures):',
     "new": '            and l.get("fills_oid_inconnu") == 0 for l in lectures):'},
    {"property": "L4", "file": CR,
     "what": 'un fill booléen passe pour nul',
     "old": '                   and zero_reel(fills))',
     "new": '                   and fills == 0)'},
    {"property": "L4", "file": CR,
     "what": 'une exécution entière est acceptée',
     "old": '    if execution is not True and execution is not False:',
     "new": '    if execution not in (True, False):'},

    # ------------------------------------------------------------------
    # PRÉPARER ET OUVRIR UN RUN DU CANARY. Armé en première ligne,
    # désarmé par un opérateur constaté, et quatre preuves avant tout
    # ordre : GO, porte rejouée, solde lu, déclaration.
    # ------------------------------------------------------------------
    {"property": "L4", "file": CN,
     "what": "la tolérance de solde s'élargit",
     "old": 'TOLERANCE_USD = 0.01',
     "new": 'TOLERANCE_USD = 0.02'},
    {"property": "L4", "file": CN,
     "what": "un retrait parti n'est plus une contradiction",
     "old": 'CLASSE_DE_LA_PORTE = {REFUSED_PERMISSION: ETABLI, ACCEPTED: CONTREDIT,',
     "new": 'CLASSE_DE_LA_PORTE = {REFUSED_PERMISSION: ETABLI, ACCEPTED: INCONNU,'},
    {"property": "L4", "file": CN,
     "what": "une porte inconnue n'est plus un inconnu",
     "old": '                      UNKNOWN: INCONNU}',
     "new": '                      }'},
    {"property": "L4", "file": CN,
     "what": 'un refus non qualifié ouvre le run',
     "old": '        classe = CLASSE_DE_LA_PORTE.get(issue["outcome"], NON_ETABLI)',
     "new": '        classe = CLASSE_DE_LA_PORTE.get(issue["outcome"], ETABLI)'},
    {"property": "L4", "file": CN,
     "what": "une porte non verte ne s'arrête pas",
     "old": '        if classe != ETABLI:\n            return self._arreter("C1"',
     "new": '        if False:\n            return self._arreter("C1"'},
    {"property": "L4", "file": CN,
     "what": 'un compte illisible passe',
     "old": '        if solde is None:\n            return self._arreter("C3", INCONNU',
     "new": '        if False:\n            return self._arreter("C3", INCONNU'},
    {"property": "L4", "file": CN,
     "what": 'un solde divergent passe',
     "old": '        if round(abs(solde - attendu), 9) > TOLERANCE_USD:',
     "new": '        if False:'},
    {"property": "L4", "file": CN,
     "what": 'un solde pile à la tolérance est refusé',
     "old": '        if round(abs(solde - attendu), 9) > TOLERANCE_USD:',
     "new": '        if abs(solde - attendu) > TOLERANCE_USD:'},
    {"property": "L4", "file": CN,
     "what": 'un solde négatif est lu',
     "old": '    if valeur is None or not math.isfinite(valeur) or valeur < 0:',
     "new": '    if valeur is None or not math.isfinite(valeur):'},
    {"property": "L4", "file": CN,
     "what": 'un solde non fini est lu',
     "old": '    if valeur is None or not math.isfinite(valeur) or valeur < 0:',
     "new": '    if valeur is None or valeur < 0:'},
    {"property": "L4", "file": CN,
     "what": 'un solde non textuel est lu',
     "old": '        valeur = float(brut) if isinstance(brut, str) else None',
     "new": '        valeur = float(brut) if brut is not None else None'},
    {"property": "L4", "file": CN,
     "what": "une lecture qui lève fait lever l'ouverture",
     "old": '    except Exception:                               # noqa: BLE001\n        return None',
     "new": '    except ZeroDivisionError:\n        return None'},
    {"property": "L4", "file": CN,
     "what": "l'arrêt ne réarme pas",
     "old": '        self.safety.arm(f"canary {self.plan[\'run\']} arrêté : {critere}")',
     "new": '        pass'},
    {"property": "L4", "file": CN,
     "what": 'un GO refusé ne réarme pas',
     "old": '            self.safety.arm(f"GO refusé : {exc}")',
     "new": '            pass'},
    {"property": "L4", "file": CN,
     "what": 'un répertoire sous git est accepté',
     "old": '        if registry.inside_a_git_tree(self.repertoire):',
     "new": '        if False:'},
    {"property": "L4", "file": CN,
     "what": 'un journal existant est réutilisé',
     "old": '        if self.journal_path.exists():',
     "new": '        if False:'},
    {"property": "L4", "file": CN,
     "what": "la préparation n'arme pas",
     "old": '        self.safety.arm(f"démarrage du canary {self.plan[\'run\']}")',
     "new": '        pass'},
    # LA GARDE « lignes[0] est un block » EST REDONDANTE depuis que les deux
    # lecteurs lisent le SEGMENT du run (#556) : `segment()` rend vide ou une
    # tranche qui commence à l'armement du candidat. Deux mutations qui la
    # retiraient sont devenues ÉQUIVALENTES (campagne du release candidate de
    # capital, 2026-09-21, adjugées) ; la propriété se mute ici, à sa source.
    {"property": "L4", "file": CN,
     "what": "le segment ne commence plus à l'armement du run",
     "old": '    return [] if debut is None else lignes[debut:]',
     "new": '    return list(lignes)'},
    {"property": "L4", "file": CN,
     "what": 'un désarmement anonyme suffit',
     "old": '        if (dernier.get("event"), dernier.get("candidate"),\n                dernier.get("run")) != (\n                "unblock", self.plan["strategy_id"], self.plan["run"]):',
     "new": '        if dernier.get("event") != "unblock":'},
    {"property": "L4", "file": CN,
     "what": "le désarmement d'un autre run suffit",
     "old": '                "unblock", self.plan["strategy_id"], self.plan["run"]):',
     "new": '                "unblock", self.plan["strategy_id"], dernier.get("run")):'},
    {"property": "L4", "file": CN,
     "what": "C2 n'est plus établi par le GO",
     "old": '        self.constats["C2"] = constat(\n            ETABLI,',
     "new": '        self.constats["C2"] = constat(\n            NON_ETABLI,'},
    {"property": "L4", "file": CN,
     "what": "C1 n'est plus établi par la porte",
     "old": '        self.constats["C1"] = constat(ETABLI,',
     "new": '        self.constats["C1"] = constat(NON_ETABLI,'},
    {"property": "L4", "file": CN,
     "what": "C3 n'est plus établi par le solde",
     "old": '        self.constats["C3"] = constat(ETABLI,',
     "new": '        self.constats["C3"] = constat(NON_ETABLI,'},
    {"property": "L4", "file": CN,
     "what": 'le solde attendu est le montant du GO',
     "old": '        attendu = lu["solde_attendu"]',
     "new": '        attendu = lu["go"]["deposit_amount"]'},
    {"property": "L4", "file": CN,
     "what": 'la déclaration disparaît',
     "old": '        self._noter("declaration",',
     "new": '        dict(declaration=None,'},
    {"property": "L4", "file": CN,
     "what": 'le plan publié perd son empreinte',
     "old": '        self._noter("plan", plan_sha256=empreinte(self.plan), plan=self.plan,',
     "new": '        self._noter("plan", plan_sha256=None, plan=self.plan,'},
    # ------------------------------------------------------------------
    # LIRE LE PLAN, LA MARQUE ET LA FICHE DU CANARY. Des lecteurs
    # totaux : chaque mutation casse SÉPARÉMENT la valeur lue, la cause
    # produite quand il n'y a pas de valeur, ou la totalité elle-même —
    # une exception qui s'échappe au lieu d'une cause.
    # ------------------------------------------------------------------
    {"property": "L4", "file": CE,
     "what": "un taux illisible n'a plus de cause",
     "old": '        return None, f"taux de stop illisible — {type(exc).__name__}: {exc}"',
     "new": '        return None, ""'},
    {"property": "L4", "file": CE,
     "what": "un taux illisible fait lever",
     "old": '    except Exception as exc:                            # noqa: BLE001\n        return None, f"taux de stop illisible',
     "new": '    except ZeroDivisionError as exc:\n        return None, f"taux de stop illisible'},
    {"property": "L4", "file": CE,
     "what": "un taux hors de ]0, 1[ est admis",
     "old": '    if not taux.is_finite() or not Decimal(0) < taux < Decimal(1):',
     "new": '    if not taux.is_finite():'},
    {"property": "L4", "file": CE,
     "what": "un taux non fini est admis",
     "old": '    if not taux.is_finite() or not Decimal(0) < taux < Decimal(1):',
     "new": '    if False:'},
    {"property": "L4", "file": CE,
     "what": "le taux hors bornes perd sa cause",
     "old": '        return None, f"taux de stop {taux} hors de ]0, 1["',
     "new": '        return None, "taux de stop refusé"'},
    {"property": "L4", "file": CE,
     "what": "une panne de marque fait lever",
     "old": '    except Exception as exc:                            # noqa: BLE001\n        return None, f"metaAndAssetCtxs',
     "new": '    except ZeroDivisionError as exc:\n        return None, f"metaAndAssetCtxs'},
    {"property": "L4", "file": CE,
     "what": "une panne de marque perd sa cause",
     "old": '        return None, f"metaAndAssetCtxs : {type(exc).__name__}: {exc}"',
     "new": '        return None, "lecture impossible"'},
    {"property": "L4", "file": CE,
     "what": "une marque absente n'a plus de cause",
     "old": '            return None, f"aucune marque lisible pour {coin}"',
     "new": '            return None, ""'},
    {"property": "L4", "file": CE,
     "what": "une surprise de structure s'échappe du lecteur de marque",
     "old": '    except Exception as exc:                            # noqa: BLE001\n        return None, (f"réponse metaAndAssetCtxs mal formée',
     "new": '    except ZeroDivisionError as exc:\n        return None, (f"réponse metaAndAssetCtxs mal formée'},
    {"property": "L4", "file": CE,
     "what": "le lecteur de marque n'écarte plus les entrées non-dict",
     "old": '                        if isinstance(ligne, dict) and ligne.get("name") == coin)',
     "new": '                        if ligne.get("name") == coin)'},
    {"property": "L4", "file": CE,
     "what": "le funding vient d'un autre instrument",
     "old": '        return {**lu, "funding": contexte.get("funding")}, ""',
     "new": '        return {**lu, "funding": reponse[1][0].get("funding")}, ""'},
    {"property": "L4", "file": CE,
     "what": "le rang du funding est cherché dans une liste filtrée",
     "old": '        paires = zip(reponse[0]["universe"], reponse[1])\n        contexte = next(ctx for ligne, ctx in paires\n                        if isinstance(ligne, dict) and ligne.get("name") == coin)',
     "new": '        noms = [l.get("name") for l in reponse[0]["universe"]\n                if isinstance(l, dict)]\n        contexte = reponse[1][noms.index(coin)]'},
    {"property": "L4", "file": CE,
     "what": "la fiche ignore la cause du taux",
     "old": '    taux, cause = taux_stop(plan)\n    if taux is None:\n        return None, cause',
     "new": '    taux, cause = taux_stop(plan)\n    if taux is None:\n        return None, ""'},
    {"property": "L4", "file": CE,
     "what": "la fiche annonce un taux fixe au lieu de celui du plan",
     "old": '    taux, cause = taux_stop(plan)\n',
     "new": '    taux, cause = Decimal("0.02"), ""\n'},
    {"property": "L4", "file": CE,
     "what": "un prix non représentable donne une fiche",
     "old": '    if prix is None or stop is None:',
     "new": '    if False:'},
    {"property": "L4", "file": CE,
     "what": "un prix non représentable perd sa cause",
     "old": '        return None, f"marque {lecture!r} : aucun prix représentable"',
     "new": '        return None, "fiche impossible"'},
    {"property": "L4", "file": CE,
     "what": "la fiche achète au prix de marque",
     "old": '    prix = representable_price(lecture["mark_px"], side=BUY,',
     "new": '    prix = representable_price(lecture["mark_px"], side=BUY, ecart=0,'},
    {"property": "L4", "file": CE,
     "what": "la fenêtre de la fiche s'allonge",
     "old": '        "not_after": _utc(instant + 60 * plan["window_minutes"]),',
     "new": '        "not_after": _utc(instant + 120 * plan["window_minutes"]),'},
    {"property": "L4", "file": CE,
     "what": "le cloid de la fiche n'est plus celui de sa séquence",
     "old": '        "cloid": client_id(plan["strategy_id"], plan["instrument"], sequence,',
     "new": '        "cloid": client_id(plan["strategy_id"], plan["instrument"], 0,'},
    {"property": "L4", "file": CE,
     "what": "les frais ne comptent qu'une fois dans la fiche",
     "old": '    frais = 2 * taker * quantite * prix',
     "new": '    frais = taker * quantite * prix'},
    {"property": "L4", "file": CE,
     "what": "le risque ignore les frais",
     "old": '        "risk_to_stop": f"{(prix - stop) * quantite + frais} (estimation au "',
     "new": '        "risk_to_stop": f"{(prix - stop) * quantite} (estimation au "'},
    {"property": "L4", "file": CE,
     "what": "la règle de stop annoncée n'est plus le taux lu",
     "old": '        "stop_rule": f"{taux} du prix exécuté, position relue",',
     "new": '        "stop_rule": "0.02 du prix exécuté, position relue",'},
    {"property": "L4", "file": CE,
     "what": "la cause n'est plus écrite au journal",
     "old": '    run._noter(evenement, fin=fin, cause=cause, **rendu)',
     "new": '    pass'},
    {"property": "L4", "file": CE,
     "what": "le journal reçoit une cause recomposée",
     "old": '    run._noter(evenement, fin=fin, cause=cause, **rendu)',
     "new": '    run._noter(evenement, fin=fin, cause="fin de fiche", **rendu)'},
    {"property": "L4", "file": CE,
     "what": "le journal reçoit une autre fin",
     "old": '    run._noter(evenement, fin=fin, cause=cause, **rendu)',
     "new": '    run._noter(evenement, fin="fin", cause=cause, **rendu)'},
    {"property": "L4", "file": CE,
     "what": "le résultat perd la cause écrite",
     "old": '    return {"fin": fin, "cause": cause, **rendu}',
     "new": '    return {"fin": fin, "cause": "", **rendu}'},
    {"property": "L4", "file": CE,
     "what": "le résultat perd la fin écrite",
     "old": '    return {"fin": fin, "cause": cause, **rendu}',
     "new": '    return {"fin": "fin", "cause": cause, **rendu}'},
    {"property": "L4", "file": CE,
     "what": "un accord perd sa cause",
     "old": '            return ACCORD, f"accord consommable à {_utc(maintenant)}"',
     "new": '            return ACCORD, ""'},
    {"property": "L4", "file": CE,
     "what": "l'accord ne dit plus quand il a été constaté",
     "old": '            return ACCORD, f"accord consommable à {_utc(maintenant)}"',
     "new": '            return ACCORD, "accord consommable"'},
    {"property": "L4", "file": CE,
     "what": "un refus ne met plus fin à la fiche",
     "old": '        if "refusée" in verdict["raison"]:\n            return REFUS',
     "new": '        if False:\n            return REFUS'},
    {"property": "L4", "file": CE,
     "what": "un refus perd la raison du juge",
     "old": '            return REFUS, verdict["raison"]',
     "new": '            return REFUS, ""'},
    {"property": "L4", "file": CE,
     "what": "l'expiration reprend la cause d'un verdict antérieur",
     "old": '            return EXPIRATION, (f"fenêtre close à {_utc(maintenant)} "\n                                f"(not_after {fiche[\'not_after\']})")',
     "new": '            return EXPIRATION, verdict["raison"]'},
    {"property": "L4", "file": CE,
     "what": "l'expiration ne dit plus la fenêtre qu'elle a dépassée",
     "old": '                                f"(not_after {fiche[\'not_after\']})")',
     "new": '                                "")'},
    {"property": "L4", "file": CE,
     "what": "une fiche close n'expire pas",
     "old": '        if _utc(maintenant) > fiche["not_after"]:',
     "new": '        if False:'},
    {"property": "L4", "file": CE,
     "what": "la fenêtre close n'est plus constatée au registre",
     "old": '            ecrivain.expire_fenetre(fiche["intention_id"], _utc(maintenant))',
     "new": '            pass'},
    {"property": "L4", "file": CE,
     "what": "l'attente ne dort pas",
     "old": '        pause(cadence_s)\n    return ATTENTE',
     "new": '        pass\n    return ATTENTE'},
    {"property": "L4", "file": CE,
     "what": "la borne de l'attente bouge",
     "old": '    tours = int(60 * run.plan["window_minutes"] // cadence_s) + 2',
     "new": '    tours = int(60 * run.plan["window_minutes"] // cadence_s) + 3'},
    {"property": "L4", "file": CE,
     "what": "l'attente dépassée perd sa cause",
     "old": '    return ATTENTE, (f"attente au-delà de {tours} cadences sans décision "\n                     f"ni expiration")',
     "new": '    return ATTENTE, ""'},
    {"property": "L4", "file": CE,
     "what": "la frontière ne note pas l'imprévu",
     "old": '        _fin(run, "fin_de_proposition", IMPREVU,',
     "new": '        (lambda *a, **k: None)(run, "fin_de_proposition", IMPREVU,'},
    {"property": "L4", "file": CE,
     "what": "la frontière perd le type de l'imprévu",
     "old": '             f"{type(exc).__name__}: {exc}", accord=False)',
     "new": '             f"{exc}", accord=False)'},
    {"property": "L4", "file": CE,
     "what": "la frontière avale l'imprévu",
     "old": '             f"{type(exc).__name__}: {exc}", accord=False)\n        raise',
     "new": '             f"{type(exc).__name__}: {exc}", accord=False)\n        return {}'},
    {"property": "L4", "file": CE,
     "what": "la frontière ne voit que les refus",
     "old": '    except Exception as exc:                            # noqa: BLE001\n        _fin(run, "fin_de_proposition", IMPREVU,',
     "new": '    except ZeroDivisionError as exc:\n        _fin(run, "fin_de_proposition", IMPREVU,'},
    {"property": "L4", "file": CE,
     "what": "la garde de l'annonce humaine disparaît",
     "old": '    if plan["approver"].startswith("telegram:") and annoncer is None \\\n            and emetteur is None:',
     "new": '    if False:'},
    {"property": "L4", "file": CE,
     "what": "une émission qui lève n'est plus une fin nommée",
     "old": '            except Exception as exc:                    # noqa: BLE001\n                #: L\'ENVOI OU L\'ÉCRITURE A LEVÉ',
     "new": '            except ZeroDivisionError as exc:\n                #: L\'ENVOI OU L\'ÉCRITURE A LEVÉ'},
    {"property": "L4", "file": CE,
     "what": "la cause de la marque est recomposée au point d'écriture",
     "old": '            return _fin(run, "fin_de_proposition", MARQUE, cause,',
     "new": '            return _fin(run, "fin_de_proposition", MARQUE, "marque illisible",'},
    {"property": "L4", "file": CE,
     "what": "la cause de la fiche est recomposée au point d'écriture",
     "old": '            return _fin(run, "fin_de_proposition", FICHE, cause, accord=False)',
     "new": '            return _fin(run, "fin_de_proposition", FICHE, "fiche impossible", accord=False)'},
    {"property": "L4", "file": CE,
     "what": "une marque illisible ne met pas fin aux propositions",
     "old": '        if lecture is None:\n            return _fin(',
     "new": '        if False:\n            return _fin('},
    {"property": "L4", "file": CE,
     "what": "une fiche impossible ne met pas fin aux propositions",
     "old": '        if fiche is None:\n            return _fin(',
     "new": '        if False:\n            return _fin('},
    {"property": "L4", "file": CE,
     "what": "la fiche n'est plus annoncée",
     "old": '                annoncer(proposee)',
     "new": '                pass'},
    {"property": "L4", "file": CE,
     "what": "une annonce impossible fait lever",
     "old": '            except Exception as exc:                    # noqa: BLE001\n                return _fin(run, "fin_de_proposition", ANNONCE,',
     "new": '            except ZeroDivisionError as exc:\n                return _fin(run, "fin_de_proposition", ANNONCE,'},
    {"property": "L4", "file": CE,
     "what": "une annonce impossible perd son type",
     "old": '                            f"annonce impossible — {type(exc).__name__}: "\n                            f"{exc}", accord=False,',
     "new": '                            f"annonce impossible", accord=False,'},
    {"property": "L4", "file": CE,
     "what": "la cause de la fin de fiche est recomposée",
     "old": '        rendu = _fin(run, "fin_de_fiche", fin, cause,',
     "new": '        rendu = _fin(run, "fin_de_fiche", fin, "fin de fiche",'},
    {"property": "L4", "file": CE,
     "what": "une fin de fiche est écrite comme une fin de proposition",
     "old": '        rendu = _fin(run, "fin_de_fiche", fin, cause,',
     "new": '        rendu = _fin(run, "fin_de_proposition", fin, cause,'},
    {"property": "L4", "file": CE,
     "what": "une attente est écrite comme une fin de fiche",
     "old": '            return _fin(run, "fin_de_proposition", fin, cause, accord=False,',
     "new": '            return _fin(run, "fin_de_fiche", fin, cause, accord=False,'},
    {"property": "L4", "file": CE,
     "what": "une attente ne met pas fin aux propositions",
     "old": '        if fin == ATTENTE:',
     "new": '        if False:'},
    {"property": "L4", "file": CE,
     "what": "l'accord rend une autre fiche que la sienne",
     "old": '            return {**rendu, "accord": True, "fiche": fiche,\n                    "sequence": sequence}',
     "new": '            return {**rendu, "accord": True, "fiche": fiche,\n                    "sequence": 1}'},
    {"property": "L4", "file": CE,
     "what": "une fiche sans accord passe pour accordée",
     "old": '        if fin == ACCORD:',
     "new": '        if True:'},
    {"property": "L4", "file": CE,
     "what": "une proposition de trop est faite",
     "old": '    for sequence in range(debut, plan["proposals_max"] + 1):',
     "new": '    for sequence in range(debut, plan["proposals_max"] + 2):'},
    {"property": "L4", "file": CE,
     "what": "les propositions ignorent le rang de départ",
     "old": '    for sequence in range(debut, plan["proposals_max"] + 1):',
     "new": '    for sequence in range(1, plan["proposals_max"] + 1):'},
    {"property": "L4", "file": CE,
     "what": "le budget épuisé compte autre chose que ses fiches",
     "old": '                f"{plan[\'proposals_max\'] - debut + 1} fiches proposées, "',
     "new": '                f"{plan[\'proposals_max\']} fiches proposées, "'},
    # ------------------------------------------------------------------
    # ENVOYER L'ENTRÉE APPROUVÉE ET POSER SA PROTECTION. L'ouverture et sa
    # garantie ne se séparent pas : les mutations cassent l'envoi, le
    # budget d'ouvertures, la lecture du prix exécuté, le stop et sa
    # repose — et, comme ailleurs, la cause de chaque fin.
    # ------------------------------------------------------------------
    {"property": "L4", "file": CE,
     "what": "une issue inconnue autorise une seconde ouverture",
     "old": 'ISSUES_POURSUIVABLES = (("closed rejected", None), ("non_envoyée", None))',
     "new": 'ISSUES_POURSUIVABLES = (("closed rejected", None), ("non_envoyée", None),\n                        ("undetermined", None))'},
    {"property": "L4", "file": CE,
     "what": "un rejet ne permet plus de seconde ouverture",
     "old": 'ISSUES_POURSUIVABLES = (("closed rejected", None), ("non_envoyée", None))',
     "new": 'ISSUES_POURSUIVABLES = (("non_envoyée", None),)'},
    {"property": "L4", "file": CE,
     "what": "l'écrivain juge sur des secondes",
     "old": '        self._now = lambda: _utc(run._now())',
     "new": '        self._now = run._now'},
    {"property": "L4", "file": CE,
     "what": "un oid absent retient les fills sans cette clé",
     "old": '    if oid is None:\n        return None, "aucun oid accusé : aucun fill ne peut lui être attribué"',
     "new": '    if False:\n        return None, "aucun oid accusé : aucun fill ne peut lui être attribué"'},
    {"property": "L4", "file": CE,
     "what": "l'absence d'oid accusé perd sa cause",
     "old": '        return None, "aucun oid accusé : aucun fill ne peut lui être attribué"',
     "new": '        return None, ""'},
    {"property": "L4", "file": CE,
     "what": "le prix exécuté prend les fills d'un autre oid",
     "old": '                  if f.get("oid") == oid]',
     "new": '                  ]'},
    {"property": "L4", "file": CE,
     "what": "un fill illisible fait lever",
     "old": '    except Exception as exc:                            # noqa: BLE001\n        return None, f"userFills',
     "new": '    except ZeroDivisionError as exc:\n        return None, f"userFills'},
    {"property": "L4", "file": CE,
     "what": "la panne des fills perd sa cause",
     "old": '        return None, f"userFills : {type(exc).__name__}: {exc}"',
     "new": '        return None, "fills illisibles"'},
    {"property": "L4", "file": CE,
     "what": "l'absence de fill perd sa cause",
     "old": '        return None, f"aucun fill exploitable pour l\'oid {oid}"',
     "new": '        return None, "aucun fill"'},
    {"property": "L4", "file": CE,
     "what": "une taille nulle donne un prix",
     "old": '    if not lignes or read_quantity(total) is None:',
     "new": '    if not lignes:'},
    {"property": "L4", "file": CE,
     "what": "le prix exécuté n'est plus pondéré",
     "old": '    return sum(px * sz for px, sz in lignes) / total, ""',
     "new": '    return sum(px for px, sz in lignes) / len(lignes), ""'},
    {"property": "L4", "file": CE,
     "what": "l'oid accusé est celui d'un autre ordre",
     "old": '        if ligne.get("event") == "ack" and ligne.get("cloid") == cloid:',
     "new": '        if ligne.get("event") == "ack":'},
    {"property": "L4", "file": CE,
     "what": "un prix exécuté illisible n'est pas relu",
     "old": '    for lecture in (1, 2):',
     "new": '    for lecture in (1,):'},
    {"property": "L4", "file": CE,
     "what": "la relecture du prix ne dort pas",
     "old": '        pause(cadence_s)\n    else:\n        return _fin(run, "fin_de_proposition", PROTECTION, cause,',
     "new": '        pass\n    else:\n        return _fin(run, "fin_de_proposition", PROTECTION, cause,'},
    {"property": "L4", "file": CE,
     "what": "la lecture ratée du prix perd sa cause",
     "old": '        run._noter("prix_execute_illisible", essai=lecture, oid=oid,\n                   cause=cause)',
     "new": '        run._noter("prix_execute_illisible", essai=lecture, oid=oid,\n                   cause="")'},
    {"property": "L4", "file": CE,
     "what": "un prix illisible pose quand même un stop",
     "old": '        if prix is not None:\n            break',
     "new": '        if True:\n            break'},
    {"property": "L4", "file": CE,
     "what": "la protection sans prix perd la cause du lecteur",
     "old": '        return _fin(run, "fin_de_proposition", PROTECTION, cause,\n                    entree=True, protege=False)',
     "new": '        return _fin(run, "fin_de_proposition", PROTECTION, "prix illisible",\n                    entree=True, protege=False)'},
    {"property": "L4", "file": CE,
     "what": "le stop soumis ignore le taux du plan",
     "old": '        prix, side=SELL, sz_decimals=run.plan["sz_decimals"], ecart=taux)',
     "new": '        prix, side=SELL, sz_decimals=run.plan["sz_decimals"], ecart=Decimal("0.02"))'},
    {"property": "L4", "file": CE,
     "what": "un stop non représentable est soumis",
     "old": '    if stop is None:',
     "new": '    if False:'},
    {"property": "L4", "file": CE,
     "what": "un stop rejeté n'est pas reposé",
     "old": '    for essai in (1, 2):',
     "new": '    for essai in (1,):'},
    {"property": "L4", "file": CE,
     "what": "un stop rejeté passe pour accepté",
     "old": '        if rendu["outcome"] == "accepted":',
     "new": '        if True:'},
    {"property": "L4", "file": CE,
     "what": "le second essai réutilise la première identité",
     "old": '            coin=fiche["coin"], boundary=sequence * 10 + essai,',
     "new": '            coin=fiche["coin"], boundary=sequence * 10,'},
    {"property": "L4", "file": CE,
     "what": "la pose du stop n'est plus notée",
     "old": '        run._noter("stop", essai=essai, trigger_px=stop,',
     "new": '        dict(stop=None, essai=essai, trigger_px=stop,'},
    {"property": "L4", "file": CE,
     "what": "l'ouverture protégée perd sa cause",
     "old": '                        f"stop accepté à {stop} sur le prix exécuté {prix}",',
     "new": '                        "stop accepté",'},
    {"property": "L4", "file": CE,
     "what": "le stop rejeté deux fois perd sa cause",
     "old": '                f"stop rejeté deux fois à {stop} (F5)", entree=True,',
     "new": '                "protection non établie", entree=True,'},
    {"property": "L4", "file": CE,
     "what": "un accusé n'est plus protégé",
     "old": '        if issue["issue"] == "ack":',
     "new": '        if False:'},
    {"property": "L4", "file": CE,
     "what": "un inconnu ne s'arrête pas",
     "old": '        if (issue["issue"], oid) not in ISSUES_POURSUIVABLES:',
     "new": '        if False:'},
    {"property": "L4", "file": CE,
     "what": "l'arrêt sur inconnu perd son issue",
     "old": '                        f"issue {issue[\'issue\']} — jamais de seconde "',
     "new": '                        f"issue inconnue — jamais de seconde "'},
    {"property": "L4", "file": CE,
     "what": "l'envoi n'est plus noté",
     "old": '        _fin(run, "fin_de_fiche", ENVOI,',
     "new": '        dict(fin_de_fiche=ENVOI) or _fin(run, "fin_de_fiche", ENVOI,'},
    {"property": "L4", "file": CE,
     "what": "l'issue notée n'est plus celle de l'envoi",
     "old": '             f"issue {issue[\'issue\']} (nature {issue[\'nature\']}, oid {oid})",',
     "new": '             "issue de l\'envoi",'},
    {"property": "L4", "file": CE,
     "what": "le budget d'ouvertures est ignoré",
     "old": '    while consommees < run.plan["openings_max"]:',
     "new": '    while consommees < run.plan["openings_max"] + 1:'},
    {"property": "L4", "file": CE,
     "what": "une ouverture ne se compte pas",
     "old": '        consommees += 1\n',
     "new": '        consommees += 0\n'},
    {"property": "L4", "file": CE,
     "what": "le budget d'ouvertures épuisé perd sa cause",
     "old": '                f"{consommees} ouvertures consommées, aucune exécutée",',
     "new": '                "budget épuisé",'},
    {"property": "L4", "file": CE,
     "what": "la série repart du premier rang après une ouverture",
     "old": '        sequence += 1\n',
     "new": '        sequence = 1\n'},
    {"property": "L4", "file": CE,
     "what": "une fin sans accord perd sa fin d'entrée",
     "old": '            return {**accord, "entree": False}',
     "new": '            return {**accord}'},
    {"property": "L4", "file": CE,
     "what": "l'entrée ne passe pas par la frontière",
     "old": '    return frontiere(run, lambda: _entrer(',
     "new": '    return (lambda f: f())(lambda: _entrer('},

    # ------------------------------------------------------------------
    # SORTIR, METTRE À PLAT, LIRE DEUX FOIS, RAPPROCHER LES COMPTES. La
    # mise à plat terminale annule réellement le stop, et seulement sur
    # position nulle ; chaque échec porte sa cause, et la cause du constat
    # est celle du journal.
    # ------------------------------------------------------------------
    {"property": "L4", "file": CX,
     "what": 'une sortie refusée fait lever',
     "old": '    except (ExecutionRefusal, TransportUnavailable) as exc:\n        #: UNE ISSUE',
     "new": '    except ZeroDivisionError as exc:\n        #: UNE ISSUE'},
    {"property": "L4", "file": CX,
     "what": "une sortie inconnue se dit refusée",
     "old": '        rendu = {"outcome": getattr(exc, "outcome", None) or "refused",',
     "new": '        rendu = {"outcome": "refused",'},
    {"property": "L4", "file": CX,
     "what": "la sortie n'est plus notée",
     "old": '    run._noter("sortie", outcome=rendu["outcome"], cloid=rendu.get("cloid"),',
     "new": '    dict(sortie=None, outcome=rendu["outcome"], cloid=rendu.get("cloid"),'},
    {"property": "L4", "file": CX,
     "what": "une sortie refusée perd sa cause",
     "old": '               why=rendu.get("why"))',
     "new": '               why=None)'},
    {"property": "L4", "file": CX,
     "what": 'les stops restent vivants',
     "old": '    stops = [c for c in rapport["outstanding"] if is_a_stop(ordres[c])]',
     "new": '    stops = []'},
    {"property": "L4", "file": CX,
     "what": 'tout ordre en vol est annulé comme un stop',
     "old": '    stops = [c for c in rapport["outstanding"] if is_a_stop(ordres[c])]',
     "new": '    stops = list(rapport["outstanding"])'},
    {"property": "L4", "file": CX,
     "what": 'un stop est annulé sur un coin indéterminé',
     "old": '    if stops and rapport["undetermined_coins"]:',
     "new": '    if False:'},
    {"property": "L4", "file": CX,
     "what": 'un stop est annulé sans position relue',
     "old": '            positions = None\n            echecs.append(f"stops gardés : position illisible — {exc}")',
     "new": '            positions = []\n            echecs.append(f"stops gardés : position illisible — {exc}")'},
    {"property": "L4", "file": CX,
     "what": 'un stop est annulé sur une position ouverte',
     "old": '        if positions is not None and not all(abs(p["net"]) <= _EPS\n                                             for p in positions):',
     "new": '        if False:'},
    {"property": "L4", "file": CX,
     "what": 'une lecture de position illisible fait lever',
     "old": '            positions = executor.reading()["positions"]\n        except (ExecutionRefusal, TransportUnavailable) as exc:',
     "new": '            positions = executor.reading()["positions"]\n        except ZeroDivisionError as exc:'},
    {"property": "L4", "file": CX,
     "what": "une position illisible perd sa cause",
     "old": '            echecs.append(f"stops gardés : position illisible — {exc}")',
     "new": '            pass'},
    {"property": "L4", "file": CX,
     "what": "un coin indéterminé garde ses stops sans le dire",
     "old": '        echecs.append("stops gardés : coin indéterminé "\n                      f"{rapport[\'undetermined_coins\']}")',
     "new": '        pass'},
    {"property": "L4", "file": CX,
     "what": "une position ouverte garde ses stops sans le dire",
     "old": '            echecs.append("stops gardés : position ouverte")',
     "new": '            pass'},
    {"property": "L4", "file": CX,
     "what": "une annulation refusée fait lever",
     "old": '                except (ExecutionRefusal, TransportUnavailable) as exc:\n                    echecs.append(',
     "new": '                except ZeroDivisionError as exc:\n                    echecs.append('},
    {"property": "L4", "file": CX,
     "what": "une annulation refusée perd sa cause",
     "old": '                    echecs.append(f"annulation de {cloid} refusée — {exc}")',
     "new": '                    pass'},
    {"property": "L4", "file": CX,
     "what": "les échecs de la mise à plat ne sont pas notés",
     "old": '               stops_annules=annules, echecs=echecs,',
     "new": '               stops_annules=annules,'},
    {"property": "L4", "file": CX,
     "what": "la mise à plat n'est pas rejouée après l'annulation",
     "old": '            rapport = safety.flatten(f"{why} — stops annulés, relecture")',
     "new": '            pass'},
    {"property": "L4", "file": CX,
     "what": 'une lecture finale illisible fait lever',
     "old": '        lu = executor.reading()\n    except (ExecutionRefusal, TransportUnavailable) as exc:',
     "new": '        lu = executor.reading()\n    except ZeroDivisionError as exc:'},
    {"property": "L4", "file": CX,
     "what": "une lecture finale refusée perd sa cause",
     "old": '                "cause": f"lecture refusée — {exc}"}',
     "new": '                "cause": ""}'},
    {"property": "L4", "file": CX,
     "what": "un historique inexploitable perd sa cause",
     "old": '            "cause": "" if exploitable else "historique de fills inexploitable"}',
     "new": '            "cause": ""}'},
    {"property": "L4", "file": CX,
     "what": "des lectures trop proches se disent inexploitables",
     "old": '                                   f"{causes}" if causes else',
     "new": '                                   f"{causes}" if True else'},
    {"property": "L4", "file": CX,
     "what": 'un historique tronqué est exploitable',
     "old": '    exploitable = isinstance(fills, list)',
     "new": '    exploitable = True'},
    {"property": "L4", "file": CX,
     "what": "la position d'un autre coin ne compte pas",
     "old": '    position = sum(abs(p["net"]) for p in lu["positions"])',
     "new": '    position = 0'},
    {"property": "L4", "file": CX,
     "what": 'un ordre ouvert ne compte pas',
     "old": '            "ordres_ouverts": len(lu["open"]),',
     "new": '            "ordres_ouverts": 0,'},
    {"property": "L4", "file": CX,
     "what": 'un fill inconnu ne compte pas',
     "old": '            "fills_oid_inconnu": len(inconnus) - anciens',
     "new": '            "fills_oid_inconnu": 0 * (len(inconnus) - anciens)'},
    {"property": "R9", "file": CX,
     "what": "un fill d'`oid` inconnu antérieur à la fenêtre contredit l'état final",
     "old": '                  if historical_fill(f.get("time"), debut))',
     "new": '                  if False)'},
    {"property": "L4", "file": CX,
     "what": 'une intention en vol ne compte pas',
     "old": '            "en_vol": len(run.safety.outstanding()),',
     "new": '            "en_vol": 0,'},
    {"property": "L4", "file": CX,
     "what": "le journal des lectures finales raconte une autre cause",
     "old": '               classe=classe, cause=preuve)',
     "new": '               classe=classe, cause="lectures finales")'},
    {"property": "L4", "file": CX,
     "what": "le journal des comptes raconte une autre cause",
     "old": '               cause=comptes["constat"]["preuve"])',
     "new": '               cause="comptes")'},
    {"property": "L4", "file": CX,
     "what": 'les deux lectures ne sont pas espacées',
     "old": '    pause(ecart_s)\n',
     "new": '    pass\n'},
    {"property": "L4", "file": CX,
     "what": 'un écart trop court passe',
     "old": '            or lectures[1]["t"] - lectures[0]["t"] < ecart_s:',
     "new": '            or False:'},
    {"property": "L4", "file": CX,
     "what": 'une lecture inexploitable passe',
     "old": '    if not all(l["exploitable"] for l in lectures) \\\n',
     "new": '    if False \\\n'},
    {"property": "L4", "file": CX,
     "what": 'un état final non plat est établi',
     "old": '    elif any(l["position"] or l["ordres_ouverts"] or l["fills_oid_inconnu"]\n             or l["en_vol"] for l in lectures):',
     "new": '    elif False:'},
    {"property": "L4", "file": CX,
     "what": "une intention en vol n'empêche pas l'état final",
     "old": '             or l["en_vol"] for l in lectures):',
     "new": '             for l in lectures):'},
    {"property": "L4", "file": CX,
     "what": "les comptes prennent les fills d'autres ordres",
     "old": '                  for f in fills if f["oid"] in oids]',
     "new": '                  for f in fills]'},
    {"property": "L4", "file": CX,
     "what": "le funding d'un autre coin compte",
     "old": '                      if e["delta"]["coin"] == run.plan["instrument"])',
     "new": '                      )'},
    {"property": "L4", "file": CX,
     "what": 'des comptes illisibles font lever',
     "old": '        except (TypeError, KeyError, ValueError) as exc:',
     "new": '        except ZeroDivisionError as exc:'},
    {"property": "L4", "file": CX,
     "what": "des comptes mal formés perdent leur cause",
     "old": '            causes.append(f"fills ou funding mal formés : {type(exc).__name__}")',
     "new": '            pass'},
    {"property": "L4", "file": CX,
     "what": "une lecture de compte en panne fait lever",
     "old": '    except Exception as exc:                            # noqa: BLE001\n        causes.append(',
     "new": '    except ZeroDivisionError as exc:\n        causes.append('},
    {"property": "L4", "file": CX,
     "what": "une lecture de compte en panne perd sa cause",
     "old": '        causes.append(f"{corps[\'type\']} : {type(exc).__name__}: {exc}")',
     "new": '        pass'},
    {"property": "L4", "file": CX,
     "what": "une lecture en panne est lue comme une réponse",
     "old": '    if fills is not None and flux is not None:',
     "new": '    if True:'},
    {"property": "L4", "file": CX,
     "what": 'un solde après illisible passe',
     "old": '    if apres is None:\n        causes.append("accountValue illisible")',
     "new": '    if False:\n        causes.append("accountValue illisible")'},
    {"property": "L4", "file": CX,
     "what": 'un solde avant illisible passe',
     "old": '    if read_quantity(solde_avant) is None and not zero_reel(solde_avant):',
     "new": '    if False:'},
    {"property": "L4", "file": CX,
     "what": "un solde avant booléen passe pour zéro",
     "old": '    if read_quantity(solde_avant) is None and not zero_reel(solde_avant):',
     "new": '    if read_quantity(solde_avant) is None and solde_avant != 0:'},
    {"property": "L4", "file": CX,
     "what": "des causes n'empêchent pas le calcul",
     "old": '    if causes:\n        comptes = {',
     "new": '    if lignes is None or apres is None:\n        comptes = {'},
    {"property": "L4", "file": CX,
     "what": 'les frais ne se déduisent pas',
     "old": '        pnl = sum(l["closed_pnl"] for l in lignes) - frais + funding',
     "new": '        pnl = sum(l["closed_pnl"] for l in lignes) + funding'},
    {"property": "L4", "file": CX,
     "what": 'le funding ne compte pas',
     "old": '        pnl = sum(l["closed_pnl"] for l in lignes) - frais + funding',
     "new": '        pnl = sum(l["closed_pnl"] for l in lignes) - frais'},
    {"property": "L4", "file": CX,
     "what": 'un écart inexpliqué est établi',
     "old": '        classe = ETABLI if round(abs(ecart), 9) <= TOLERANCE_USD else CONTREDIT',
     "new": '        classe = ETABLI'},
    {"property": "L4", "file": CX,
     "what": "un écart d'un cent est une contradiction",
     "old": '        classe = ETABLI if round(abs(ecart), 9) <= TOLERANCE_USD else CONTREDIT',
     "new": '        classe = ETABLI if abs(ecart) < TOLERANCE_USD else CONTREDIT'},
    {"property": "L4", "file": CX,
     "what": "la comptabilité n'est plus notée",
     "old": '    run._noter("comptabilite", **{k: v for k, v in comptes.items()',
     "new": '    dict(comptabilite=None, **{k: v for k, v in comptes.items()'},

    # ------------------------------------------------------------------
    # LIRE LES CONSTATS DU JOURNAL D'EXÉCUTION. C4, C5, C11 et C12 se
    # LISENT : un verdict qu'aucune ligne du journal ne porte n'existe pas.
    # ------------------------------------------------------------------
    {"property": "L4", "file": CA,
     "what": 'un accusé avant son intention passe',
     "old": '        elif ligne.get("event") == "ack" and ligne["cloid"] not in vus:',
     "new": '        elif False:'},
    {"property": "L4", "file": CA,
     "what": 'un journal désarmé en fin passe',
     "old": '             and bascules[-1] == "block" and len(deblocages) == 1',
     "new": '             and len(deblocages) == 1'},
    {"property": "L4", "file": CA,
     "what": 'deux désarmements passent',
     "old": '             and bascules[-1] == "block" and len(deblocages) == 1',
     "new": '             and bascules[-1] == "block" and len(deblocages) >= 1'},
    {"property": "L4", "file": CA,
     "what": "le désarmement d'un autre run passe",
     "old": '             and deblocages[0].get("run") == run.plan["run"])',
     "new": '             )'},
    {"property": "L4", "file": CA,
     "what": "un ordre d'un autre coin est du plan",
     "old": '                 if c.get("coin") != run.plan["instrument"]\n',
     "new": '                 if False\n'},
    {"property": "L4", "file": CA,
     "what": 'un ordre trop gros est du plan',
     "old": '                 or c.get("qty", 0) > float(run.plan["quantity"]) + 1e-12]',
     "new": '                 ]'},
    {"property": "L4", "file": CA,
     "what": 'une ouverture de trop est du plan',
     "old": '    if hors_plan or len(ouvertures) > run.plan["openings_max"]:',
     "new": '    if hors_plan:'},
    {"property": "L4", "file": CA,
     "what": 'les fills ne se comptent plus par oid',
     "old": '        tailles[f["oid"]] = tailles.get(f["oid"], 0) + f["sz"]',
     "new": '        pass'},
    {"property": "L4", "file": CA,
     "what": "l'issue d'une autre intention est prise",
     "old": '                    l["intention_id"] == consommee["intention_id"]), {})',
     "new": '                    True), {})'},
    {"property": "L4", "file": CA,
     "what": 'un fill illisible passe pour zéro',
     "old": '                       "fills": tailles.get(oid, 0) if comptes["fills"]\n                       is not None else None})',
     "new": '                       "fills": tailles.get(oid, 0)})'},
    {"property": "L4", "file": CA,
     "what": 'les rejets ne se comptent pas',
     "old": '            "rejetees": sum(l.get("issue") == "closed rejected"',
     "new": '            "rejetees": sum(l.get("issue") == "rejected"'},

    # ------------------------------------------------------------------
    # DÉROULER UN RUN SOUS GARDE ET PUBLIER SON RAPPORT. Chaque étape
    # terminale est une transition gardée : ce qui lève est un incident
    # nommé, le critère concerné devient inconnu AVEC sa cause, la
    # première cause tient, le rapport dégradé est publié et le run se
    # ferme — publication comprise.
    # ------------------------------------------------------------------
    {"property": "L4", "file": CA,
     "what": 'C4 est établi sans intention',
     "old": '    faits["C4"] = (_non_exerce("aucune intention envoyée") if not cibles',
     "new": '    faits["C4"] = (_non_exerce("aucune intention envoyée") if False'},
    {"property": "L4", "file": CA,
     "what": 'C5 est établi sans accusé',
     "old": '                   if accuses else _non_exerce("aucun accusé avec oid"))',
     "new": '                   if True else _non_exerce("aucun accusé avec oid"))'},
    {"property": "L4", "file": CA,
     "what": 'les intentions refusées ne comptent pas comme décidées',
     "old": '            "decidees": sum(l["event"] in ("approuvée", "refusée")',
     "new": '            "decidees": sum(l["event"] in ("approuvée",)'},
    {"property": "L4", "file": CA,
     "what": 'une entrée se lit à la seule proposition',
     "old": '    entre = any(n.get("issue") == "ack" for n in fins)',
     "new": '    entre = bool(fins)'},
    {"property": "L4", "file": CA,
     "what": "un envoi accuse compte comme un arret",
     "old": '              or (n["fin"] == "envoi" and n.get("issue") != "ack")]',
     "new": '              or n["fin"] == "envoi"]'},
    {"property": "L4", "file": CA,
     "what": 'un stop rejeté protège',
     "old": '                       if any(n["fin"] == "protégée" for n in fins)',
     "new": '                       if fins'},
    {"property": "L4", "file": CA,
     "what": 'une sortie refusée est établie',
     "old": '                       if sortie and sortie["outcome"] == "accepted"',
     "new": '                       if sortie'},
    {"property": "L4", "file": CA,
     "what": 'une mise à plat non établie est établie',
     "old": '                   if plat["rapport"]["flat"] else',
     "new": '                   if True else'},
    {"property": "L4", "file": CA,
     "what": "une exécution indéterminée n'est pas inconnue",
     "old": '    if execution is None:\n        faits["C9"]',
     "new": '    if False:\n        faits["C9"]'},
    {"property": "L4", "file": CA,
     "what": 'les comptes ne jugent plus C10',
     "old": '    faits["C10"] = comptes["constat"]',
     "new": '    faits["C10"] = constat(ETABLI, "x")'},
    {"property": "L4", "file": CA,
     "what": 'une exécution inconnue passe pour absente',
     "old": '    jugement = juger(faits, execution=execution is not False)',
     "new": '    jugement = juger(faits, execution=execution is True)'},
    {"property": "L4", "file": CA,
     "what": 'la perte maximale ignore le P&L',
     "old": '            else max(0.0, -pnl),',
     "new": '            else 0.0,'},
    {"property": "L4", "file": CA,
     "what": "le capital déposé n'est plus celui du GO",
     "old": '            "capital_depose": run.go["go"]["deposit_amount"] if run.go',
     "new": '            "capital_depose": run.go["solde_attendu"] if run.go'},
    {"property": "L4", "file": CA,
     "what": "le rapport n'est pas publié",
     "old": '    publier(chemin, document)',
     "new": '    pass'},
    {"property": "L4", "file": CA,
     "what": 'la sortie ne suit pas une entrée protégée',
     "old": '            if entree.get("protege"):\n                sortie = garde(',
     "new": '            if False:\n                sortie = garde('},
    {"property": "L4", "file": CA,
     "what": "une protection non établie perd sa cause",
     "old": '                       else constat(CONTREDIT, f"protection non établie : "\n                                               f"{arrets}"))',
     "new": '                       else constat(CONTREDIT, "protection non établie"))'},
    {"property": "L4", "file": CA,
     "what": "une sortie non établie perd sa cause",
     "old": '                                    + (sortie["outcome"] + (',
     "new": '                                    + ("?" + ('},
    {"property": "L4", "file": CA,
     "what": "une sortie refusée perd sa raison",
     "old": '                                        f" — {sortie[\'why\']}"',
     "new": '                                        ""'},
    {"property": "L4", "file": CA,
     "what": "une entrée sans sortie tentée se tait",
     "old": '                                       if sortie else "aucune sortie tentée")))',
     "new": '                                       if sortie else "")))'},
    {"property": "L4", "file": CA,
     "what": "une mise à plat non établie perd ses échecs",
     "old": '                                    f"{plat[\'echecs\']}"))',
     "new": '                                    ""))'},
    {"property": "L4", "file": CA,
     "what": "une exécution indéterminée perd ses issues",
     "old": '        faits["C9"] = constat(INCONNU, f"exécution indéterminée : {issues}")',
     "new": '        faits["C9"] = constat(INCONNU, "exécution indéterminée : ")'},
    {"property": "L4", "file": CA,
     "what": "une entrée interrompue n'est pas inconnue",
     "old": '    for nom, cause in incidents.items():\n        critere = CRITERE_DE_L_ETAPE[nom]',
     "new": '    for nom, cause in ():\n        critere = CRITERE_DE_L_ETAPE[nom]'},
    {"property": "L4", "file": CA,
     "what": "une entrée qui lève emporte la fin du run",
     "old": '    except Exception as exc:                            # noqa: BLE001\n        incident = _cause(nom, exc)',
     "new": '    except ZeroDivisionError as exc:\n        incident = _cause(nom, exc)'},
    {"property": "L4", "file": CA,
     "what": "une entrée qui lève n'est pas notée",
     "old": '        run._noter("incident_du_deroule", etape=nom, cause=incident)',
     "new": '        pass'},
    {"property": "L4", "file": CA,
     "what": "la construction de l'ecrivain sort du filet du deroule",
     "old": '        ecrivain = EcrivainCanary(run)\n        emetteur = emettre(ecrivain) if emettre is not None else None\n',
     "new": '        emetteur = None\n'},
    {"property": "L4", "file": CA,
     "what": "l'ecrivain n'est pas ferme quand il a ete construit",
     "old": '        if ecrivain is not None:\n            ecrivain.close()',
     "new": '        if False:\n            ecrivain.close()'},
    {"property": "L4", "file": CA,
     "what": "la preuve de C12 ne dit plus ce qu'elle a compte",
     "old": '        faits["C12"] = constat(ETABLI, f"{len(cibles)} ordres journalisés, "',
     "new": '        faits["C12"] = constat(ETABLI, f"ordres journalisés, "'},
    {"property": "L4", "file": CA,
     "what": "l'incident du deroule perd sa cause",
     "old": '        incident = _cause(nom, exc)',
     "new": '        incident = f"{nom} : incident"'},
    {"property": "L4", "file": CA,
     "what": "la cause d'un incident perd son message",
     "old": '    return f"{nom} : {type(exc).__name__}: {exc}"',
     "new": '    return f"{nom} : {type(exc).__name__}"'},
    {"property": "L4", "file": CA,
     "what": "l'incident n'est pas transmis au jugement",
     "old": '                                 incidents=incidents)',
     "new": '                                 incidents={})'},
    {"property": "L4", "file": CA,
     "what": "un run fermé n'est pas mis à plat",
     "old": '        plat = garde("mettre_a_plat",',
     "new": '        plat = VIDE["mettre_a_plat"] if True else garde("mettre_a_plat",'},
    {"property": "L4", "file": CA,
     "what": 'la référence des comptes est le solde attendu',
     "old": '                        lambda: comptabilite(run, solde_avant=solde_initial,',
     "new": '                        lambda: comptabilite(run, solde_avant=21.0,'},
    {"property": "L4", "file": CA,
     "what": "une etape ratee ne laisse pas de quoi juger",
     "old": '        return defaut, incident',
     "new": '        return None, incident'},
    {"property": "L4", "file": CA,
     "what": "un incident ne rend pas son critere inconnu",
     "old": '        if critere not in touches:\n            faits[critere] = constat(INCONNU, cause)',
     "new": '        if False:\n            faits[critere] = constat(INCONNU, cause)'},
    {"property": "L4", "file": CA,
     "what": "la première cause est écrasée par la suivante",
     "old": '        if critere not in touches:\n            faits[critere] = constat(INCONNU, cause)\n            touches.add(critere)',
     "new": '        faits[critere] = constat(INCONNU, cause)'},
    {"property": "L4", "file": CA,
     "what": "un incident rend un autre critere inconnu",
     "old": '                      "mettre_a_plat": "C8",',
     "new": '                      "mettre_a_plat": "C9",'},
    {"property": "L4", "file": CA,
     "what": "un rapport impossible ne note pas son incident",
     "old": '            run._noter("incident_du_deroule", etape="rendre_compte",',
     "new": '            dict(incident_du_deroule=None, etape="rendre_compte",'},
    {"property": "L4", "file": CA,
     "what": "un rapport impossible est avale",
     "old": '                       cause=_cause("rendre_compte", exc))\n            raise',
     "new": '                       cause=_cause("rendre_compte", exc))\n            return {}'},
    {"property": "L4", "file": CA,
     "what": "une panne a l'ouverture emporte la fin du run",
     "old": '        ouvert = garde("ouvrir", run.ouvrir, {"ouvert": False},\n                       propager=ExecutionRefusal)',
     "new": '        ouvert = run.ouvrir()'},
    {"property": "L4", "file": CA,
     "what": "un GO refuse publie un rapport degrade",
     "old": '    except propager:\n        raise',
     "new": '    except ():\n        raise'},
    {"property": "L4", "file": CA,
     "what": "une panne a l'ouverture rend un autre critere inconnu",
     "old": 'CRITERE_DE_L_ETAPE = {"ouvrir": "C1",',
     "new": 'CRITERE_DE_L_ETAPE = {"ouvrir": "C9",'},
    {"property": "L4", "file": CA,
     "what": "la fermeture ne couvre pas la sequence",
     "old": '    finally:\n        run.fermer()',
     "new": '    finally:\n        pass'},

    # ------------------------------------------------------------------
    # RÉPÉTER LE CANARY HORS LIGNE. Une politique scriptée à empreinte,
    # jamais sur mainnet, qui décide par le vrai décideur dans la fenêtre
    # seulement et consigne chaque geste durablement ; une commande
    # opérateur testnet seule, qui refuse avec sa cause.
    # ------------------------------------------------------------------
    {"property": "L4", "file": CQ,
     "what": 'un geste inconnu est admis',
     "old": '            or any(g not in GESTES for g in gestes):',
     "new": '            or False:'},
    {"property": "L4", "file": CQ,
     "what": 'une politique vide est admise',
     "old": '    if not isinstance(gestes, (list, tuple)) or not gestes \\\n',
     "new": '    if not isinstance(gestes, (list, tuple)) \\\n'},
    {"property": "L4", "file": CQ,
     "what": "l'empreinte ignore la règle",
     "old": '        regle, sort_keys=True, separators=(",", ":")).encode()).hexdigest()',
     "new": '        {}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()'},
    {"property": "L4", "file": CQ,
     "what": 'une politique approuve sur mainnet',
     "old": '        if plan["network"] == "mainnet":',
     "new": '        if False:'},
    {"property": "L4", "file": CQ,
     "what": 'une autre politique décide',
     "old": '        if plan["approver"] != origine(politique(regle.get("gestes"))) \\\n',
     "new": '        if False \\\n'},
    {"property": "L4", "file": CQ,
     "what": 'une politique à champ de trop décide',
     "old": '                or regle != politique(regle["gestes"]):',
     "new": '                or False:'},
    {"property": "L4", "file": CQ,
     "what": "la fenêtre n'est plus vérifiée",
     "old": '        if not dans_la_fenetre(proposee, self._now()):',
     "new": '        if False:'},
    {"property": "L4", "file": CQ,
     "what": 'un refus devient une approbation',
     "old": 'VERDICTS = {APPROUVER: "approuvée", REFUSER: "refusée"}',
     "new": 'VERDICTS = {APPROUVER: "approuvée", REFUSER: "approuvée"}'},
    {"property": "L4", "file": CQ,
     "what": "le clic tardif n'est jamais tenté",
     "old": '        if self._tardive is not None:',
     "new": '        if False:'},
    {"property": "L4", "file": CQ,
     "what": 'le clic tardif se répète',
     "old": '            self._tardive = None\n',
     "new": '            pass\n'},
    {"property": "L4", "file": CQ,
     "what": 'au-delà de la liste, la politique approuve',
     "old": '                 else EXPIRER)',
     "new": '                 else APPROUVER)'},
    {"property": "L4", "file": CQ,
     "what": "le rang n'avance pas",
     "old": '        self._rang += 1\n',
     "new": '        self._rang += 0\n'},
    {"property": "L4", "file": CQ,
     "what": 'un clic tardif décide tout de suite',
     "old": '            self._tardive, issue = proposee, "reporté"',
     "new": '            self._tardive, issue = None, self._decider(proposee, APPROUVER)'},
    {"property": "L4", "file": CQ,
     "what": 'laisser expirer décide',
     "old": '        elif geste == EXPIRER:\n            issue = "aucune ligne"',
     "new": '        elif False:\n            issue = "aucune ligne"'},
    {"property": "L4", "file": CQ,
     "what": 'le journal de la politique se tait',
     "old": '        self.journal.append((intention_id, geste, issue))',
     "new": '        pass'},
    {"property": "L4", "file": CQ,
     "what": "la politique ne note rien durablement",
     "old": '        if self._noter is not None:\n            self._noter("politique",',
     "new": '        if False:\n            self._noter("politique",'},
    {"property": "L4", "file": CQ,
     "what": "une politique qui n'est pas un objet est lue",
     "old": '        if not isinstance(regle, dict):',
     "new": '        if False:'},
    {"property": "L4", "file": CM,
     "what": 'un plan mainnet passe sans --reseau-reel',
     "old": '    if reseau == "mainnet" and not args.reseau_reel:',
     "new": '    if False:'},
    # --- la porte exercée une fois (gate de capital, 2026-09-21) ---
    {"property": "L4", "file": CM,
     "what": 'la porte part sur mainnet sans --reseau-reel',
     "old": '    if reel and not args.reseau_reel:',
     "new": '    if False:'},
    {"property": "L4", "file": CM,
     "what": 'une seconde tentative de retrait est admise',
     "old": '    if journal.exists():',
     "new": '    if False:'},
    {"property": "L4", "file": CM,
     "what": 'un solde retirable qui baisse ne fait plus échouer',
     "old": '    elif apres < avant - 1e-9 or issue["outcome"] == P.ACCEPTED:',
     "new": '    elif issue["outcome"] == P.ACCEPTED:'},
    {"property": "L4", "file": CM,
     "what": "un agent non rattaché au compte passe",
     "old": '            and _same_address(donnees.get("user"), args.account)):',
     "new": '            or True):'},
    {"property": "L4", "file": CM,
     "what": 'le montant du retrait n\'est plus borné',
     "old": '    if montant is None or montant > RETRAIT_MAX_USD:',
     "new": '    if montant is None:'},
    {"property": "L4", "file": CM,
     "what": 'un refus sort en succès',
     "old": '        print(f"REFUS : {exc}", file=sys.stderr)\n        return 2',
     "new": '        print(f"REFUS : {exc}", file=sys.stderr)\n        return 0'},
    {"property": "L4", "file": CM,
     "what": 'un verdict NON TERMINÉ sort en succès',
     "old": '        return 0 if rapport["verdict"] in ("PASS", "NON OUVERT") else 1',
     "new": '        return 0'},
    {"property": "L4", "file": CM,
     "what": 'la préparation ne dit pas quoi désarmer',
     "old": '              f"--candidate {cible[\'candidate\']} --run {cible[\'run\']}")',
     "new": '              f"")'},
    {"property": "L4", "file": CM,
     "what": "le plan écrit ne passe plus par l'écriture durable",
     "old": '    write_durably(args.out, json.dumps(plan, sort_keys=True, indent=1) + "\\n")',
     "new": '    pass'},
    {"property": "L4", "file": CM,
     "what": "la politique n'est plus l'annonce",
     "old": '            rapport = derouler(run, annoncer=politique, pause=pause,',
     "new": '            rapport = derouler(run, annoncer=None, pause=pause,'},
    {"property": "L4", "file": CM,
     "what": "la politique ne note pas au journal du run",
     "old": '            .strftime(FORMAT_UTC), noter=run._noter)',
     "new": '            .strftime(FORMAT_UTC), noter=None)'},
    {"property": "L4", "file": CM,
     "what": "un fichier illisible fait lever",
     "old": '    except (OSError, ValueError) as exc:\n        raise ExecutionRefusal(f"{quoi}',
     "new": '    except ZeroDivisionError as exc:\n        raise ExecutionRefusal(f"{quoi}'},
    {"property": "L4", "file": CM,
     "what": "un fichier illisible perd sa cause",
     "old": '                               f"{type(exc).__name__}: {exc}") from exc',
     "new": '                               "") from exc'},
    {"property": "L4", "file": CM,
     "what": "un plan qui n'est pas un objet est lu",
     "old": '    if not isinstance(plan, dict):',
     "new": '    if False:'},
    # --- isolated margin for every new Testnet position (Vincent, 2026-10-08) ---
    {"property": "MARGIN", "file": T,
     "what": "the leverage setting is sent in cross margin",
     "old": "            answer = signer.update_leverage(int(leverage), coin, is_cross=False)",
     "new": "            answer = signer.update_leverage(int(leverage), coin, is_cross=True)"},
    {"property": "MARGIN", "file": MG,
     "what": "the setting is not sent: the market's existing setting is reused",
     "old": "        res = set_leverage(coin, lev) or {}",
     "new": "        res = {}"},
    {"property": "MARGIN", "file": MG,
     "what": "the read-back is skipped",
     "old": "        kind, value = read_leverage(coin)\n        value = int(value)",
     "new": "        kind, value = ISOLATED, lev"},
    {"property": "MARGIN", "file": MG,
     "what": "the read-back is not compared",
     "old": "    if (kind, value) != (ISOLATED, lev):",
     "new": "    if False:"},
    {"property": "MARGIN", "file": MG,
     "what": "a read-back in cross at the chosen leverage is accepted",
     "old": "    if (kind, value) != (ISOLATED, lev):",
     "new": "    if value != lev:"},
    {"property": "MARGIN", "file": MG,
     "what": "a liquidation at or inside the stop is taken as beyond it",
     "old": "    return liq > stop if short else liq < stop",
     "new": "    return liq >= stop if short else liq <= stop"},
    {"property": "MARGIN", "file": MG,
     "what": "a maximum of ours caps the leverage under the contract's (Vincent, 2026-11-10)",
     "old": "    for lev in range(top, 0, -1):",
     "new": "    for lev in range(min(10, top), 0, -1):"},
    {"property": "MARGIN", "file": MG,
     "what": "the lowest leverage beyond the stop is chosen, not the highest",
     "old": "    for lev in range(top, 0, -1):",
     "new": "    for lev in range(1, top + 1):"},
    {"property": "MARGIN", "file": MG,
     "what": "the margin is not checked at the chosen leverage",
     "old": "    if notional <= 0 or free <= 0 or notional / lev > free * HEADROOM:",
     "new": "    if notional <= 0 or free <= 0:"},
    {"property": "MARGIN", "file": MG,
     "what": "a short's liquidation is estimated by the long's formula",
     "old": "        return entry * (1 + inv - SPENT) / (1 + l)",
     "new": "        return entry * (1 - inv + SPENT) / (1 - l)"},
    {"property": "MARGIN", "file": MG,
     "what": "the entry's fee is not taken from the isolated margin: the estimate optimistic (2026-11-19)",
     "old": 'SPENT = D("0.001")',
     "new": 'SPENT = D("0")'},
    {"property": "MARGIN", "file": MG,
     "what": "a short's liquidation is judged beyond its stop as a long's",
     "old": "        if beyond(stop, liquidation(limit, lev, top, short=short), short=short):",
     "new": "        if beyond(stop, liquidation(limit, lev, top, short=short), short=False):"},
    {"property": "MARGIN", "file": MG,
     "what": "the 2 % of the free margin are not kept",
     "old": 'HEADROOM = D("0.98")',
     "new": 'HEADROOM = D("1")'},
    {"property": "MARGIN", "file": MG,
     "what": "a leverage beyond the contract's maximum is chosen",
     "old": "    for lev in range(top, 0, -1):",
     "new": "    for lev in range(100, 0, -1):"},
    {"property": "MARGIN", "file": MG,
     "what": "a filled position in cross margin is kept",
     "old": "    if kind != ISOLATED:",
     "new": "    if False:"},
    {"property": "MARGIN", "file": MG,
     "what": "the liquidation is not checked on the filled position",
     "old": '    return not_beyond(stop, liq, short=short)',
     "new": "    return None"},
    {"property": "MARGIN", "file": MG,
     "what": "a short without a reported liquidation is taken as safe",
     "old": "        if short:\n            raise ValueError",
     "new": "        if False:\n            raise ValueError"},
]


#: THE ORDER PATH OF TODAY, MUTATED (Mainnet readiness plan, M2; ratified by Vincent 2026-10-19): each mutation puts back
#: a defect the order path could have — sizing off the Profile, a protection that does not fit, a gesture beyond its
#: rule, an exit rule read wrong, a send that is not the confirmed quote, the circuit's network lost — and the carried
#: scenes (`ORDER_PATH_SUITES`) must fall.
#: THE ORDERS' OWN MODULES (code organisation, step 4: docs/machine/ORG-STEP-4.md): the sizes and prices split out of
#: `testnet.py`, the quotes, the gestures' checks, the RR at entry
ORD = "src/openinterests/orders"
#: THE WEB SERVICE AND ITS PAGES (code organisation, step 3: docs/machine/ORG-STEP-3.md)
APP = "src/openinterests/app"
#: THE ACCOUNT'S OWN DATA (step 4, O4b): its Profile
ACC = "src/openinterests/account"
#: THE EXECUTION (code organisation, step 5: docs/machine/ORG-STEP-5.md): the trader, the circuit's network, the GO
EX = MODULE
TN, PF, QT, TR = f"{EX}/testnet.py", f"{ACC}/profile.py", f"{ORD}/quotes.py", f"{EX}/trader.py"
MV, NET, GOF, RR = f"{ORD}/moves.py", f"{EX}/network.py", f"{EX}/campaign.py", f"{ORD}/entry_rr.py"
SZ = f"{ORD}/sizing.py"
XR = "src/openinterests/ideas/exit_rules.py"
LAUNCH = "scripts/machine/momentum_trader.py"

ORDER_PATH_MUTATIONS = [
    {'property': 'M3-niveaux', 'file': 'src/openinterests/app/trade_view.py', 'what': 'a mobile trigger is shown as a fixed threshold', 'old': '    if not w.get("sealed") or not w.get("level"):\n        return words\n    level = fmt(', 'new': '    if not w.get("level"):\n        return words\n    level = fmt('},
    {'property': 'M3-niveaux', 'file': 'src/openinterests/app/trade_view.py', 'what': 'a trigger on B reads B, not its threshold', 'old': '    return f"{words.rsplit(\' \', 1)[0]} {level}" if w.get("kind") == "b" else f"{words} · {level}"', 'new': '    return f"{words} · {level}"'},
    {'property': 'M3-niveaux', 'file': 'src/openinterests/notify/recommendations.py', 'what': "a prepared entry's card repeats its trigger as Entry", 'old': '    if said and r.get("waiting"):', 'new': '    if False:'},
    # -- the review of cf158885 (M3, revision 4): the trigger its own row, named once in the chart's frame --------------
    {"property": "M3-niveaux", "file": 'src/openinterests/app/trade_view.py',
     "what": "a wait's trigger has no row of its own",
     "old": '    trig = wait_trigger(f) if wait else ""',
     "new": '    trig = ""'},
    {"property": "M3-niveaux", "file": 'src/openinterests/market/chart.py',
     "what": "a level on B is named twice in the chart",
     "old": '  xs = xs.filter(function (x) { return x.kind === "trigger" || !xs.some(function (y) { return y.kind === "trigger" && y.price === x.price; }); });',
     "new": '  xs = xs.filter(function (x) { return true; });'},
    # -- the identifiable levels end to end (M3, revision 4, lot N4) ----------------------------------------------------
    {"property": "M3-niveaux", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": "a wait refused at the proposal is a silent absence",
     "old": '            if isinstance(waits[coin], str):\n                #: NO WAIT',
     "new": '            if False:\n                #: NO WAIT'},
    {"property": "M3-niveaux", "file": 'src/openinterests/ideas/strategies/trade_top.py',
     "what": "a filled wait's Why dates its entry at the close its wait was written",
     "old": '    if (f.get("wait") or {}).get("triggered_ms"):\n        close = int(f["wait"]["triggered_ms"])',
     "new": '    if False:\n        close = int(f["wait"]["triggered_ms"])'},
    {"property": "M3-niveaux", "file": 'src/openinterests/ideas/strategies/trade_top.py',
     "what": "the Conditions repeat an identifiable level's trigger",
     "old": '             and not (c.get("role") == "entry" and level_name(c, False) is not None)]',
     "new": '             and True]'},
    # -- the identifiable levels in words and on the chart (M3, revision 4, lot N3) ----------------------------------
    {"property": "M3-niveaux", "file": 'src/openinterests/ideas/strategies/armed.py',
     "what": "a sealed level is named by a definition its period's turn makes wrong",
     "old": '        name = level_name(c, short, level if level and level.get("index") == i else None)',
     "new": '        name = level_name(c, short, None)'},
    {"property": "M3-niveaux", "file": 'src/openinterests/app/market_page.py',
     "what": "a wait's sealed level is not drawn on its chart",
     "old": '            if w.get("sealed"):',
     "new": '            if False:'},
    # -- the identifiable trigger levels (M3, revision 4, lot N2): the value confirmed is the one that triggers ----------
    {"property": "M3-niveaux", "file": 'src/openinterests/ideas/strategies/arming.py',
     "what": "an authorised wait's sealed value is ignored: a new value of its definition triggers it",
     "old": '        mine = sealed if sealed and sealed.get("configuration") == conf["id"] else None',
     "new": '        mine = None'},
    {"property": "M3-niveaux", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": "the engine never passes an authorised wait's seal",
     "old": '        a = arming.state(d, r, sealed=sealed(coin) if sealed else None, kept=kept.get(coin))',
     "new": '        a = arming.state(d, r, sealed=None, kept=kept.get(coin))'},
    {"property": "M3-niveaux", "file": 'src/openinterests/ideas/strategies/arming.py',
     "what": "a Current High/Low/Mid is prepared though it moves during the wait",
     "old": '    if el.startswith("cur_"):',
     "new": '    if False:'},
    {"property": "M3-niveaux", "file": 'src/openinterests/ideas/strategies/sweep.py',
     "what": "a pivot serves before the close that confirms it",
     "old": '    got = [(j, price) for j, price in pivots(cs[:before], strength, side) if j + strength + 1 <= before]',
     "new": '    got = [(j, price) for j, price in pivots(cs[:before + strength], strength, side) if j <= before]'},
    {"property": "M3-niveaux", "file": 'src/openinterests/ideas/strategies/arming.py',
     "what": "a close beyond B is judged against C",
     "old": '        level = D(str(conf["structure"]["entry"]))',
     "new": '        level = D(str(conf["structure"]["low"]))'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/testnet.py',
     "what": "B's Telegram confirmation says a leverage set at its trigger only",
     "old": '    at_send = bool(fiche.get("wait")) and not fiche["wait"].get("order")',
     "new": '    at_send = False'},
    # -- registering UX-P (M3, lot P4): a prepared entry's Telegram screens say what its page says ---------------------
    {"property": "M3-vie", "file": 'src/openinterests/notify/momentum_texts.py',
     "what": "a prepared entry's Telegram card reads as an immediate one",
     "old": '    if fiche.get("wait") or fiche.get("limit_order"):\n        #: A PREPARED ENTRY (M3, lot P4): its page\'s figures, at its own price — never the price now\'s',
     "new": '    if False:\n        #: A PREPARED ENTRY (M3, lot P4): its page\'s figures, at its own price — never the price now\'s'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/l4/service.py',
     "what": "the Telegram card ignores the price set on the page",
     "old": '"recommendation": recs.priced(r, recs.events_of(self._momentum, rec_id)),',
     "new": '"recommendation": r,'},
    # -- the user review of 747ab456 (M3, lot P4): B's Target as certain on the chart as on the card -----------------
    {"property": "M3-vie", "file": 'src/openinterests/app/market_page.py',
     "what": "B's Target drawn at a price before its fill",
     "old": '                p = dict(p, held=[l for l in p["held"] if l["title"] != "Target"], target_rule=True)',
     "new": '                p = dict(p)'},
    # -- the independent review of 29cfa67c (M3, lot P4): the plan drawn at the price applied, the condition before the act
    {"property": "M3-vie", "file": 'src/openinterests/app/web_decide.py',
     "what": "the chart keeps the rule's price after Use",
     "old": '                   "plan_entry": None if isinstance(x, str) else str(x["now"]),',
     "new": '                   "plan_entry": None,'},
    {"property": "M3-vie", "file": 'src/openinterests/app/market_page.py',
     "what": "a prepared entry's box drawn at the plan's price, not its own",
     "old": '            p = dict(p, entry=float(n["basis"]))',
     "new": '            p = dict(p)'},
    # -- how to enter, on the version, and the limit's price (M3, lot P3) ----------------------------------------
    {"property": "M3-vie", "file": 'src/openinterests/app/trade_view.py',
     "what": 'To the stop said for the whole size on a stop covering part of it',
     "old": '    whole = bool(stops) and all(o.get("qty") is not None for o in stops) and covered >= abs(D(str(size)))',
     "new": '    whole = bool(stops)'},
    {"property": "M3-vie", "file": 'src/openinterests/app/trade_view.py',
     "what": 'an R multiple said as final while part filled',
     "old": '    provisional = bool(f.get("partial"))',
     "new": '    provisional = False'},
    {"property": "M3-vie", "file": 'src/openinterests/app/trade_view.py',
     "what": 'a stop said resting whatever it covers',
     "old": '    if covered >= held:\n        return h("resting ✓")',
     "new": '    if True:\n        return h("resting ✓")'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a stop moved during a part is bounded on what is held alone',
     "old": '            if t["prop"].get("tif") == "Gtc" and entry is not None \\\n                    and not any(l["event"] == "entry_end" for l in t["log"]):',
     "new": '            if False:'},
    {"property": "M3-vie", "file": 'src/openinterests/app/web_decide.py',
     "what": 'the page bounds a stop moved during a part on what is held alone',
     "old": '        bound = {} if not part else {',
     "new": '        bound = {} if True else {'},
    {"property": "M3-vie", "file": 'src/openinterests/orders/prepared.py',
     "what": 'a part filled is no position',
     "old": '    if s is None or s["state"] != PARTLY or "avg" not in s:\n        return f',
     "new": '    if True:\n        return f'},
    {"property": "M3-vie", "file": 'src/openinterests/notify/recommendations.py',
     "what": "a wait's sheet ignores this trade's price set on its page",
     "old": '    moved = recs.entry_price(root, w["id"]) if root is not None else None\n    if moved is not None:',
     "new": '    moved = None\n    if moved is not None:'},
    {"property": "M3-vie", "file": 'src/openinterests/notify/recommendations.py',
     "what": "a price set beyond the plan's cap is sealed",
     "old": '        if (got < base["limit_px"]) if short else (got > base["limit_px"]):',
     "new": '        if False:'},
    {"property": "M3-vie", "file": 'src/openinterests/app/web_decide.py',
     "what": "the Entry sheet takes a price above the plan's max",
     "old": '        elif (price < x["cap"]) if short else (price > x["cap"]):',
     "new": '        elif False:'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": "a limit cancelled without a fill is said as an order not executed at once",
     "old": '            if t["prop"].get("tif") == "Gtc":\n                self._cycle(ident, number, coin, "not_filled", **({"cancel_why": cancelled} if cancelled else {}))',
     "new": '            if False:\n                self._cycle(ident, number, coin, "not_filled", **({"cancel_why": cancelled} if cancelled else {}))'},
    {"property": "M3-vie", "file": 'src/openinterests/app/web_decide.py',
     "what": "Cancel on the page revokes nothing",
     "old": '            recs.revoke(self.service._momentum, f["plan_id"], at_ms=int(self.clock() * 1000))',
     "new": '            pass'},
    {"property": "M3-vie", "file": 'src/openinterests/notify/recommendations.py',
     "what": "a wait's proposal whose figures moved is decided as it was",
     "old": '    return fiche is not None and all(fiche.get(k) == line.get(k) for k in keys)',
     "new": '    return True'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/l4/service.py',
     "what": 'a Confirm ignores the margin the authorisations engage',
     "old": '        return book, szd, top, free - engaged',
     "new": '        return book, szd, top, free - 0'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a send ignores the margin the authorisations engage',
     "old": '            free -= engaged',
     "new": '            free -= 0'},
    {"property": "M3-vie", "file": 'src/openinterests/orders/quotes.py',
     "what": 'a revoked authorisation still engages its margin',
     "old": '            if root is not None and rt.is_recommendation(p) and recs.revoked(root, rt.rec_id_of(p)):\n                continue',
     "new": '            if False:\n                continue'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": "C rests until the wait's end, not from its placing",
     "old": '        if prop.get("send_after") and not plan.get("contract"):\n            #: C RESTS',
     "new": '        if False:\n            #: C RESTS'},
    {"property": "M3-vie", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": "C's rest is not sealed on its wait",
     "old": '        got["order"] = {"kind": "limit", "price": format(price.normalize(), "f"), "rests_ms": rests}',
     "new": '        got["order"] = {"kind": "limit", "price": format(price.normalize(), "f")}'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": "B's Target is read at its cap, not from the fill",
     "old": '        if t["prop"].get("send_after") and t["prop"].get("tif") == "Ioc" and r and entry is not None:',
     "new": '        if False:'},
    {"property": "M3-vie", "file": 'src/openinterests/ideas/recommendations.py',
     "what": 'a revoked wait stays authorised',
     "old": '        if revoked(root, r["id"]):\n            return None\n        return last',
     "new": '        return last'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a wait revoked before its trigger is sent',
     "old": '        why = recs.revoked(self.root, w["id"])\n        if why:\n            return why',
     "new": '        why = None\n        if why:\n            return why'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'an order revoked after its placing keeps resting',
     "old": '            why = recs.revoked(self.root, rt.rec_id_of(prop))\n            if why:\n                return why',
     "new": '            why = None\n            if why:\n                return why'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": 'a trigger close in the future sends',
     "old": '        if age < 0:\n            return "the trigger close is in the future"',
     "new": '        if False:\n            return "the trigger close is in the future"'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": "B's RR is not checked at the exact limit sent",
     "old": '            why = entry_rr.rr_refusal(plan, entry)\n            if why:\n                return self._no_trade(prop, why, out)',
     "new": '            why = None\n            if why:\n                return self._no_trade(prop, why, out)'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": "a wait's authorisation is sent before its trigger",
     "old": '                if why is WAIT:\n                    continue',
     "new": '                if False:\n                    continue'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": "a trigger close at the authorisation's instant sends",
     "old": '        if q is None or int(trig["close_ms"]) <= int(q["at_ms"]):',
     "new": '        if q is None or int(trig["close_ms"]) < int(q["at_ms"]):'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": 'a trigger close that has passed sends',
     "old": '        if age >= candles.INTERVAL_MS["1d" if tf == "Daily" else tf]:',
     "new": '        if False:'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": 'B confirmed while the trader was stopped is refused',
     "old": '            if stale and prop.get("tif") is None:',
     "new": '            if stale and prop.get("tif") != "Gtc":'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": 'B is sent with the ask beyond its cap',
     "old": '            if first is None or ((first < float(prop["limit_px"])) if short else (first > float(prop["limit_px"]))):',
     "new": '            if first is None:'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": 'B is sent above its sealed size',
     "old": '            limit, size = float(entry), min(Decimal(str(prop["quantity"])), Decimal(str(at)))',
     "new": '            limit, size = float(entry), Decimal(str(at))'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": "B's leverage is held to the one confirmed at its cap",
     "old": '                            confirmed=None if b_after_trigger else q["leverage"])',
     "new": '                            confirmed=q["leverage"])'},
    {"property": "M3-envoi", "file": 'src/openinterests/notify/recommendations.py',
     "what": "a wait's sheet names no send condition",
     "old": '    fiche.update({"order": kind, "tif": tif, "send_after": after,',
     "new": '    fiche.update({"order": kind, "tif": tif,'},
    {"property": "M3-envoi", "file": 'src/openinterests/notify/recommendations.py',
     "what": "B's size is not capped at the risk at its cap",
     "old": '    qty, why = sizing.size_at(plan, px, sz_decimals)\n    if qty is None:\n        return None, why\n    fiche = dict(base, hash="")',
     "new": '    qty, why = D(str(base["quantity"])), ""\n    if qty is None:\n        return None, why\n    fiche = dict(base, hash="")'},
    {"property": "M3-envoi", "file": 'src/openinterests/notify/recommendations.py',
     "what": "C's limit is not its exact price",
     "old": '        px = representable_price(float(D(str(order["price"]))), side=SELL if short else BUY,\n                                 sz_decimals=sz_decimals, ecart=D(0))\n        if px is None:\n            return None, "the limit price is not representable on this contract"\n        kind, tif, how = "limit"',
     "new": '        px = base["limit_px"]\n        if px is None:\n            return None, "the limit price is not representable on this contract"\n        kind, tif, how = "limit"'},
    {"property": "M3-envoi", "file": 'src/openinterests/orders/quotes.py',
     "what": "a wait's quote is tagged Gtc whatever its sheet",
     "old": '            **({"tif": prepared if isinstance(prepared, str) else "Gtc"} if prepared else {}),\n',
     "new": '            **({"tif": "Gtc"} if prepared else {}),\n'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/recommendations.py',
     "what": "a wait's plan cannot be read by its proposal",
     "old": '    return m if m.exists() else Path(root) / DIR / WAITING / f"{rec_id}.json"',
     "new": '    return m'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": "an authorised wait's trigger issues a second recommendation",
     "old": '                        and rec_waiting.authorised(root, approval, w)):\n                    if not any(',
     "new": '                        and False):\n                    if not any('},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": 'an authorised wait is marked triggered at every close',
     "old": '                    if not any(e.get("kind") == "triggered" for e in w["events"]):',
     "new": '                    if True:'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": "an authorised wait's figures move",
     "old": '        if old is not None and (old["status"] != rec_waiting.WAITING or rec_waiting.authorised(root, approval, old)):',
     "new": '        if old is not None and old["status"] != rec_waiting.WAITING:'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/recommendations.py',
     "what": 'a wait proposed but not approved is authorised',
     "old": '        if not any(d.get("intention_id") == last and d.get("event") == "approuvée" for d in decisions["lines"]):\n            return None',
     "new": '        if False:\n            return None'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/recommendations.py',
     "what": 'unread registers authorise a wait',
     "old": '    if approval_dir is None:\n        return None\n    from openinterests.notify import recommendations as rt\n    from openinterests.execution.l4 import registry\n    from openinterests.execution.l4.lifecycle import EXPIREE',
     "new": '    if approval_dir is None:\n        return r["id"]\n    from openinterests.notify import recommendations as rt\n    from openinterests.execution.l4 import registry\n    from openinterests.execution.l4.lifecycle import EXPIREE'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/strategies/arming.py',
     "what": "the trigger's level is not the N-candle high the next close must pass",
     "old": '            level = max(D(str(k["h"])) for k in cs[-n:])',
     "new": '            level = max(D(str(k["h"])) for k in cs[-n - 1:-1])'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/strategies/composer.py',
     "what": "a waiting plan's cap is not the trigger's level plus its share",
     "old": '            ref, close_ms, how = D(str(waiting_level)), r.closed_at_ms, "the trigger\'s level"',
     "new": '            ref, close_ms, how = D(str(waiting_level)) * 2, r.closed_at_ms, "the trigger\'s level"'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/strategies/composer.py',
     "what": "a waiting plan is valid beyond the wait's end",
     "old": '        until = conf["confirmed_ms"] + int(e["wait"]) * configuration.STEP[conf["timeframe"]]',
     "new": '        until = until'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": "an entry at the confirmation's limit is issued without its price",
     "old": '    if order is not None and cf.read(d)["entry"]["kind"] == "confirmation":',
     "new": '    if False:'},
    {"property": "M3-envoi", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": 'a limit N % beyond the close is on the wrong side',
     "old": '        px = ref * (1 + pct if record["direction"] == "short" else 1 - pct)',
     "new": '        px = ref * (1 - pct if record["direction"] == "short" else 1 + pct)'},
    # -- the ends of a resting order (M3, lot P2) ---------------------------------------------------------------
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": "a prepared limit confirmed during a stop is refused at the restart",
     "old": '            if stale and prop.get("tif") is None:',
     "new": '            if stale:'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a resting order with no fill is never ended',
     "old": '                self._resting_ends(t, entry, plan)\n            return self._without_fill',
     "new": '                pass\n            return self._without_fill'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a partly filled resting order is never ended',
     "old": '                self._resting_ends(t, entry, plan)\n            if protected',
     "new": '                pass\n            if protected'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'the remainder is cancelled before the stop for what filled',
     "old": "            protected = self._protect(t, net, level, szd, mark, short=short)\n            #: A POSITION REOPENED AFTER THE FLAT READING (framing 61 §5.1, S3): the remainder filled after the exit —\n            #: protected above, then exited again, the remainder cancelled\n            if any(l[\"event\"] == \"flat\" for l in t[\"log\"]):\n                return self._exit_again(t, orders)\n            #: THE REMAINDER'S END COMES AFTER THE STOP FOR WHAT FILLED (review, 2026-10-20): cancelling a partly\n            #: filled parent takes its child with it — whatever the protection's outcome, the end is not held back\n            if prepared:\n                #: A CHANGE ASKED AFTER A FILL (§0decies, M4): refused, its reason said — nothing sent\n                self._order_modify(t, orders, entry, plan, szd, mark)\n                self._resting_ends(t, entry, plan)\n",
     "new": '            if prepared:\n                self._resting_ends(t, entry, plan)\n            protected = self._protect(t, net, level, szd, mark, short=short)\n            if any(l["event"] == "flat" for l in t["log"]):\n                return self._exit_again(t, orders)\n            if prepared:\n                self._order_modify(t, orders, entry, plan, szd, mark)\n'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a cancel decided stops when its reason goes',
     "old": '        self._cancel(entry["cloid"])',
     "new": '        if self._resting_end_reason(t, plan) is None:\n            return\n        self._cancel(entry["cloid"])'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a resting order outlives its validity',
     "old": '        if end is not None and self._now_ms() >= end:',
     "new": '        if False:'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a resting order outlives the GO',
     "old": '            campaign.read_go(self.p["go"], account=self.account, now_s=self.clock())\n        except ExecutionRefusal as exc:\n            return f"{_pre()}orders are not authorized',
     "new": '            pass\n        except ExecutionRefusal as exc:\n            return f"{_pre()}orders are not authorized'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a resting order outlives its version or its configuration',
     "old": '        why = admissible(self.root, plan) or recs.setup_refusal(plan)\n        if why:\n            return why\n        #: SEALED, OR AS LAST MODIFIED',
     "new": '        why = None\n        if why:\n            return why\n        #: SEALED, OR AS LAST MODIFIED'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a resting order outlives a Profile that changed its size',
     "old": '        if size is None or D(str(size)) != D(str(sealed["quantity"])):',
     "new": '        if False:'},
    # -- the Target follows a prepared entry's growth (M3, lot P2) ------------------------------------------------
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": "the Target does not follow a prepared entry's growth",
     "old": '            if t["prop"].get("tif") == "Gtc":\n                self._target_grow(',
     "new": '            if False:\n                self._target_grow('},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a Target replaced for a growth raises an alert',
     "old": '("target_level", "reduce_sent", "target_grow")',
     "new": '("target_level", "reduce_sent")'},
    # -- the prepared entry's successive fills (M3, lot P2, D1) -------------------------------------------------
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'R is frozen at the first fill of a prepared entry',
     "old": '        if ended:\n            self._once(',
     "new": '        if True:\n            self._once('},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a growth of a prepared entry is not noted',
     "old": '        if not known or D(known[-1]["filled"]) != size:',
     "new": '        if not known:'},
    {"property": "M3-vie", "file": 'src/openinterests/execution/trader.py',
     "what": 'a prepared entry is read as an immediate one',
     "old": '        if t["prop"].get("tif") == "Gtc":\n            return self._entry_resting',
     "new": '        if False:\n            return self._entry_resting'},
    # -- the prepared entry sent at Confirm (M3, lot P2: A) -----------------------------------------------------
    {"property": "M3-envoi", "file": 'src/openinterests/orders/quotes.py',
     "what": 'a prepared limit is quoted at the book, not at its sealed price',
     "old": '    if prepared:\n        #: A PREPARED LIMIT',
     "new": '    if False:\n        #: A PREPARED LIMIT'},
    {"property": "M3-envoi", "file": 'src/openinterests/orders/quotes.py',
     "what": 'a resting limit is refused at the send when the book is past it',
     #: RE-ANCHORED (framing 66, rev. 3): the book's bound now `quotes.past_limit`, its prepared case its early False
     "old": '    if q.get("tif"):\n        return False',
     "new": '    if False:\n        return False'},
    {"property": "M3-envoi", "file": 'src/openinterests/orders/quotes.py',
     "what": 'a prepared limit is resized under its sealed size',
     "old": '    why = (_not_sealed(size, sealed_qty) if prepared\n           else _above_sealed(size, sealed_qty, capital=sizing.allocated(plan) is not None))',
     "new": '    why = (_above_sealed(size, sealed_qty, capital=sizing.allocated(plan) is not None))'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": 'a prepared limit is sent without its attached stop',
     "old": '        prepared = prop.get("tif") == "Gtc"',
     "new": '        prepared = False'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/l4/approved_order.py',
     "what": 'the attached stop is not journaled before the network',
     "old": '        if self._stop is not None and self._announce is not None:',
     "new": '        if False:'},
    {"property": "M3-envoi", "file": 'src/openinterests/execution/trader.py',
     "what": "the attached stop is counted as the trader's protection",
     "old": ' and o.get("intent") != "attached_stop"',
     "new": ''},
    {"property": "M3-envoi", "file": 'src/openinterests/notify/recommendations.py',
     "what": "a prepared limit beyond the plan's limit is sealed",
     "old": '    if (px < cap_px) if short else (px > cap_px):',
     "new": '    if False:'},
    # -- the prepared entry's life in the trader (M3, lot P2) ---------------------------------------------------
    {"property": "M3-vie", "file": "src/openinterests/execution/trader.py",
     "what": "no exit cancels the entry's remainder",
     "old": """        return [c for c, o in orders.items() if o.get("intent") == "open" and o["closed"] is None""",
     "new": """        return [c for c, o in orders.items() if False and o["closed"] is None"""},
    {"property": "M3-vie", "file": "src/openinterests/execution/trader.py",
     "what": "an exit at the stop leaves the entry's remainder resting",
     "old": """                                       ended_by=sorted(c for c, o in orders.items() if o["filled"] > _EPS)))
        self._cancel_remainder(orders)""",
     "new": """                                       ended_by=sorted(c for c, o in orders.items() if o["filled"] > _EPS)))"""},
    {"property": "M3-vie", "file": "src/openinterests/execution/trader.py",
     "what": "a Close leaves the entry's remainder resting",
     "old": """        self._cancel_remainder(orders)
        tries = self._close_tries(t)""",
     "new": """        tries = self._close_tries(t)"""},
    {"property": "S6", "file": "src/openinterests/execution/trader.py",
     "what": "a Short still held reads flat in the close path (no stalled alert)",
     "old": """        if abs(now) <= _EPS:
            self._closing[ident].update(state="closing")""",
     "new": """        if now <= _EPS:
            self._closing[ident].update(state="closing")"""},
    {"property": "S3", "file": "src/openinterests/execution/trader.py",
     "what": "the close of a reopened position is sent every cycle forever",
     "old": """        if len(sent) >= MAX_CLOSE_ATTEMPTS:
            net = self.ex.exposure().get(t["coin"], 0.0)""",
     "new": """        if False:
            net = self.ex.exposure().get(t["coin"], 0.0)"""},
    {"property": "S3", "file": "src/openinterests/execution/trader.py",
     "what": "after the flat reading the crossed-level close bypasses the reopen's budget",
     "old": """        reopened = any(l["event"] == "flat" for l in t["log"])""",
     "new": """        reopened = False"""},
    {"property": "S3", "file": "src/openinterests/execution/trader.py",
     "what": "a recovery fill after the flat reading rewrites the trade's exit reason",
     "old": """            ro = {c: o for c, o in orders.items() if c in set(flat["ended_by"])}""",
     "new": """            ro = orders"""},
    {"property": "S3", "file": "src/openinterests/execution/trader.py",
     "what": "a close refused before sending hands its boundary out again (the next send escapes the budget)",
     "old": """        used += [int(l["boundary"]) - base for l in t["log"] if l["event"] == "close" and l.get("boundary") is not None
                 and int(l["boundary"]) // PER_TRADE == t["number"]]
""",
     "new": ""},
    {"property": "S5", "file": "src/openinterests/execution/l4/service.py",
     "what": "Confirm judges the shown quote on the volatility read now, not its own",
     "old": """                moved = quotes.sendable(kept, quotes.frozen(plan, kept), book=book, sz_decimals=szd, free=free,""",
     "new": """                moved = quotes.sendable(kept, plan, book=book, sz_decimals=szd, free=free,"""},
    {"property": "S7", "file": "src/openinterests/execution/trader.py",
     "what": "a close refused before sending counts as an attempt",
     "old": """        return sum(1 for l in lines[last + 1:] if l["event"] == "close_sent" and l.get("boundary") not in refused)""",
     "new": """        return sum(1 for l in lines[last + 1:] if l["event"] == "close_sent")"""},
    # -- the volatility read at the quotation and frozen with it (R6 §2.2; framing 61 §5.1, S5) ----------------------
    {"property": "S5", "file": "src/openinterests/orders/quotes.py",
     "what": "the quote does not record the volatility it was sized with",
     "old": """            **({"vol_1d": plan["vol_1d"]} if "vol_1d" in plan else {})}, \"\"""",
     "new": """            }, \"\""""},
    {"property": "S5", "file": "src/openinterests/orders/quotes.py",
     "what": "the volatility frozen with the quote is never reused",
     "old": """    if not q or "vol_1d" not in q:
        return plan""",
     "new": """    if True:
        return plan"""},
    {"property": "S5", "file": "src/openinterests/orders/quotes.py",
     "what": "a quote recorded before the rule is read as an unreadable volatility (a guess)",
     "old": """    if not q or "vol_1d" not in q:
        return plan""",
     "new": """    if not q:
        return plan"""},
    {"property": "S5", "file": "src/openinterests/execution/trader.py",
     "what": "the send re-reads the volatility instead of the quote's",
     "old": """        plan = quotes.frozen(plan, q)
""",
     "new": ""},
    {"property": "S5", "file": "src/openinterests/execution/trader.py",
     "what": "the order resting is checked on the volatility read now (cancelled at 00:00 UTC)",
     "old": """            sized = quotes.frozen(self._plan_of(prop, at_send=True), self._frozen_with(t))""",
     "new": """            sized = self._plan_of(prop, at_send=True)"""},
    {"property": "S5", "file": "src/openinterests/execution/trader.py",
     "what": "a modified order is checked on the volatility of its first quote, not its change's",
     "old": """        m = next((l for l in reversed(t["log"]) if l["event"] == "entry_modified"), None)
        if m is not None:
            return m
        from openinterests.orders import quotes""",
     "new": """        from openinterests.orders import quotes"""},
    {"property": "S5", "file": "src/openinterests/execution/trader.py",
     "what": "a change on the book does not keep the volatility it was sized with",
     "old": """                                   **({"vol_1d": sent["vol_1d"]} if "vol_1d" in sent else {})))""",
     "new": """                                   ))"""},
    {"property": "S3", "file": "src/openinterests/execution/trader.py",
     "what": "the stops are cancelled at the flat reading while the entry's remainder still rests",
     "old": """            return                                          # the remainder alive: the stops stay""",
     "new": """            pass"""},
    {"property": "S3", "file": "src/openinterests/execution/trader.py",
     "what": "a position the remainder reopens after the flat reading is not exited again",
     "old": """            if any(l["event"] == "flat" for l in t["log"]):
                return self._exit_again(t, orders)""",
     "new": """            if False:
                return self._exit_again(t, orders)"""},
    #: « the close of a reopened position is said as the trade's exit reason » IS NOT LISTED ANY MORE, AND WHY (Vincent,
    #: 2026-11-25: « Ok go et fais tout ce dont tu as besoin », on the recommendation « les retirer du catalogue avec
    #: leur raison écrite »). It is EQUIVALENT: since `ended_by` (ddded584, PR #1312) the flat reading names the orders
    #: that ended the trade, and the reason is read from them alone; a close of a reopened position is sent after that
    #: reading, so it is never among them — the `again` filter only acts on a log without `ended_by`, and no log holds a
    #: reopened close without it (`REOPENED` came the same day, just before). It survived the campaign on 3034d953.
    #: Dormant in the beta: the trader alone, off by `OI_NO_TRADER=1`. The filter stays, as depth.
    {"property": "S4", "file": "src/openinterests/execution/trader.py",
     "what": "a live stop for part of the position reads as protection (« the previous stop stays »)",
     "old": """        if live and covered >= abs(net) - _EPS:""",
     "new": """        if live:"""},
    {"property": "S4", "file": "src/openinterests/execution/trader.py",
     "what": "a level crossed while the position is partly covered is never closed",
     "old": """        if not reopened and mark is not None and (mark >= level if short else mark <= level):
            #: THE STOP IS THE EXIT: crossed before a protection held""",
     "new": """        if not reopened and not live and mark is not None and (mark >= level if short else mark <= level):
            #: THE STOP IS THE EXIT: crossed before a protection held"""},
    # -- an uncertain order outcome never stops the protection (framing 61 §5.1, S1; Vincent, 2026-11-14) -------------
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "an uncertain order outcome stops the protection and the remainder's cancel",
     "old": """            return self._uncertain(t, orders, plan, szd, mark)""",
     "new": """            return"""},
    {"property": "S1", "file": f"{MODULE}/execution.py",
     "what": "a stop asked on the fresh reading is refused on an undetermined coin",
     "old": """        if net is UNDETERMINED and fresh:""",
     "new": """        if False:"""},
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "under an uncertain outcome the stop is not asked on the fresh reading",
     "old": """                                  **({"fresh": True} if read is not None else {}))""",
     "new": """                                  **{})"""},
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "under an uncertain outcome the remainder's cancel is never sent again",
     "old": """            if c in sent:
                self._cancel(c)""",
     "new": """            if False:
                self._cancel(c)"""},
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "a cancel is sent again every cycle, not once a minute",
     "old": """        if sent and self._now_ms() - max(sent) < 60_000:""",
     "new": """        if False:"""},
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "an unreadable position still sends the remainder's cancel again",
     "old": """            log.error("trade %s: an outcome uncertain and the position unreadable: %s", t["ident"], exc)
            return""",
     "new": """            log.error("trade %s: an outcome uncertain and the position unreadable: %s", t["ident"], exc)
            reading, held = {"open": []}, 0.0"""},
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "a position read on the other side gets a stop guessed for it",
     "old": """        if abs(held) > _EPS and (held < 0) == short:""",
     "new": """        if abs(held) > _EPS:"""},
    # -- Codex adversarial review of a104a422: coverage judged on the fresh reading, one placement per episode ------
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "a stop of ours in doubt sent in the episode does not bound the placements: one more stop each cycle",
     "old": """        return {"live": live, "doubt": doubt, "may_place": not again, "episode": start}""",
     "new": """        return {"live": live, "doubt": doubt, "may_place": True, "episode": start}"""},
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "a row's cloid never identifies our stop whose answer was lost",
     "old": """            row = next((r for r in read if r["cloid"] == c.lower() or r["oid"] in self._oids(o)), None)""",
     "new": """            row = next((r for r in read if r["oid"] in self._oids(o)), None)"""},
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "a stop identified without a trigger read is not in doubt: placements unbounded",
     "old": """            if (row["trigger_px"] is None) if row is not None else (o["undetermined"] or o["oid"] is None):""",
     "new": """            if row is None and (o["undetermined"] or o["oid"] is None):"""},
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "a stop of ours fits on its quantity alone: a level moved on the page is bypassed",
     "old": """        if fits:
            for o in live:""",
     "new": """        fits = fits or [o for o in live if abs(o["qty"] - abs(net)) <= _EPS]
        if fits:
            for o in live:"""},
    {"property": "S1", "file": "src/openinterests/execution/trader.py",
     "what": "stops that cannot be read are judged absent: a stop placed blind",
     "old": """            log.error("trade %s: the stops resting are not read: %s", t["ident"], exc)
            return None""",
     "new": """            log.error("trade %s: the stops resting are not read: %s", t["ident"], exc)
            read = []"""},
    # -- lot 5a: the order born from an idea ends with it; the Target touched while the entry fills (framing 61 §5.2,
    # §5.5; ratified by Vincent, 2026-11-14) ------------------------------------------------------------------------
    {"property": "5a-idea-end", "file": "src/openinterests/orders/manual.py",
     "what": "« Use this plan » does not record the idea's end in the trade's origin",
     "old": """        out.update(valid_until_ms=end, stop=""",
     "new": """        out.update(stop="""},
    {"property": "5a-idea-end", "file": "src/openinterests/ideas/recommendations.py",
     "what": "the plan of a trade born from an idea carries no end",
     "old": """           if manual and isinstance((r.get("idea") or {}).get("valid_until_ms"), int) else {}),""",
     "new": """           if False else {}),"""},
    {"property": "5a-idea-end", "file": "src/openinterests/execution/trader.py",
     "what": "the order born from an idea rests past the idea's end",
     "old": """        idea_end = plan.get("idea_end_ms") if plan.get("contract") else None""",
     "new": """        idea_end = None"""},
    {"property": "5a-target-touched", "file": "src/openinterests/execution/trader.py",
     "what": "the Target touched while the entry fills leaves the remainder resting",
     "old": """        if self._target_touched(t):
            return TARGET_TOUCHED""",
     "new": """        if False:
            return TARGET_TOUCHED"""},
    {"property": "5a-target-touched", "file": "src/openinterests/execution/trader.py",
     "what": "a sale executed after the entry ended is read as the Target touched (a sale replaced)",
     "old": """            if first_sale is None or first_sale > ended_ms:""",
     "new": """            if first_sale is None:"""},
    {"property": "5a-target-touched", "file": "src/openinterests/execution/trader.py",
     "what": "the Target executed before the entry's end, both between two passes, is not the Target touched",
     "old": """            if first_sale is None or first_sale > ended_ms:""",
     "new": """            if True:"""},
    {"property": "5a-target-touched", "file": "src/openinterests/execution/trader.py",
     "what": "an entry ended by a cancel is taken to end at its last fill, not when its end is seen",
     "old": """                           default=-1) if whole else int(end["at_ms"])""",
     "new": """                           default=-1)"""},
    {"property": "5a-target-touched", "file": "src/openinterests/execution/trader.py",
     "what": "the Target touched is forgotten at a restart once the entry ended",
     "old": """        if any(l["event"] == "target_touched" for l in t["log"]):
            return True""",
     "new": """        if False:
            return True"""},
    {"property": "5a-target-touched", "file": "src/openinterests/execution/trader.py",
     "what": "the Target touched does not grow to the whole position the remainder adds",
     "old": """        if touched and live:""",
     "new": """        if False:"""},
    {"property": "5a-target-touched", "file": "src/openinterests/execution/trader.py",
     "what": "the Target touched is never placed again once a sale executed",
     "old": """        if any(o["filled"] > _EPS for o in sales) and not touched:""",
     "new": """        if any(o["filled"] > _EPS for o in sales):"""},
    {"property": "5a-target-touched", "file": "src/openinterests/execution/trader.py",
     "what": "a remainder under Hyperliquid's minimum loses its Target without an alert",
     "old": """            if touched:                                     # framing 61 §5.5, its written limit""",
     "new": """            if False:"""},
    # -- lot 5a: an idea dead before the send (framing 61 §5.3; ratified by Vincent, 2026-11-14) ------------------------
    {"property": "5a-idea-dead", "file": f"{MODULE}/l4/service.py",
     "what": "Confirm accepts a trade whose idea is dead",
     "old": """            if dead:""", "new": """            if False:"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/execution/trader.py",
     "what": "the send's last validation sends a trade whose idea died after Confirm",
     "old": """        why = idea_dead.why(self.root, plan, coin, clock=self._now_ms, mainnet=self._mainnet_post,""",
     "new": """        why = None and idea_dead.why(self.root, plan, coin, clock=self._now_ms, mainnet=self._mainnet_post,"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/recommendations.py",
     "what": "the idea is judged on the ticket's stop, not its original one",
     "old": """            "idea_levels": {k: r["idea"][k] for k in ("close_ms", "stop", "target", "network")}}""",
     "new": """            "idea_levels": {**{k: r["idea"][k] for k in ("close_ms", "target", "network")}, "stop": r["stop"]}}"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "an idea past its validity end is not dead",
     "old": """if end is not None and now_ms >= end else None""", "new": """if False else None"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "an idea ending while its prices are read is judged on the clock before the reads",
     "old": """        return ended(plan, clock())""", "new": """        return None"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/execution/trader.py",
     "what": "an idea ending during the send's reads is not checked again just before the order leaves",
     "old": """            why = idea_dead.ended(plan, self._now_ms())""", "new": """            why = None"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "a read of the idea's prices has no timeout of its own: a slow service holds the trader's loop",
     "old": """        got = read(body, timeout=min(READ_S, left))""", "new": """        got = read(body)"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "the guard's reads have no deadline together",
     "old": """    stop_at = time.monotonic() + DEADLINE_S""", "new": """    stop_at = time.monotonic() + 1e9"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/execution/trader.py",
     "what": "an idea's prices read late end its send for good instead of waiting for the next cycle",
     "old": """        if why == idea_dead.UNREAD:""", "new": """        if False:"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/execution/trader.py",
     "what": "an idea's prices read late are said at each cycle",
     "old": """            if not self._done("idea_late", ident):""", "new": """            if True:"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "a crossing seen is revived when the price comes back",
     "old": """    if seen:""", "new": """    if False:"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "unread prices are assumed fine",
     "old": """        return UNREAD""", "new": """        return None"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "candles with a gap are assumed fine",
     "old": """        if [k["t"] for k in got] != list(range(start, end, step)):""", "new": """        if False:"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "the closed hours since the signal are not read",
     "old": """("1h", int(lv["close_ms"]), hour)""", "new": """("1h", hour, hour)"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "the closed minutes since the last hour are not read",
     "old": """("1m", hour, minute)""", "new": """("1m", hour, hour)"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "the mark now is not read",
     "old": """    for t, lo, hi in seen + [(now_ms, mark, mark)]:""", "new": """    for t, lo, hi in seen:"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "a short's idea is judged as a long's",
     "old": """plan.get("direction") == "short",""", "new": """False,"""},
    {"property": "5a-idea-dead", "file": "src/openinterests/ideas/idea_dead.py",
     "what": "the idea's Target touched is not dead",
     "old": """        if (hi >= target) if not short else (lo <= target):""", "new": """        if False:"""},
    {"property": "M3-vie", "file": "src/openinterests/execution/trader.py",
     "what": "a Reduce leaves the entry's remainder resting",
     "old": """        self._cancel_remainder({c: o for c, o in self.ex.orders().items() if c in t["own"]})
""",
     "new": ""},
    # -- Testnet's standing authorization (Vincent, 2026-11-02) ------------------------------------------------
    {"property": "TN-permanent", "file": "src/openinterests/execution/campaign.py",
     "what": "a standing authorization opens Mainnet",
     "old": """        if go["network"] != network.TESTNET or network.current() != network.TESTNET:""",
     "new": """        if False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/campaign.py",
     "what": "a standing authorization opens another account",
     "old": """        if go["account"] != account:
            raise ExecutionRefusal("the authorization names another account""",
     "new": """        if False:
            raise ExecutionRefusal("the authorization names another account"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/campaign.py",
     "what": "a checkout that differs from its commit is read as the commit",
     "old": """    if changed:
        return {"commit": commit,""",
     "new": """    if False:
        return {"commit": commit,"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/trader.py",
     "what": "the trader opens on code that is not its commit's",
     "old": """        if ident["why"] or not ident["commit"]:""", "new": """        if False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/trader.py",
     "what": "code changed under the running trader keeps opening orders",
     "old": """                changed = campaign.modules_digest() != self._running""",
     "new": """                changed = False"""},
    # -- beta Mainnet mandate rev. 3, §4.1 (plan A2, lot L1): the account is carried by each request ----------------
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "a background job started by a request runs without its account",
     "old": """        threading.Thread(target=contextvars.copy_context().run, args=(job,), daemon=True).start()""",
     "new": """        threading.Thread(target=job, daemon=True).start()"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "a render's account outlives the render",
     "old": """        _ACCOUNT.reset(token)""", "new": """        pass"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/portfolio_page.py",
     "what": "Portfolio's figures outlive the render that read them",
     "old": """    token = _SCOPE.set(values)
    try:
        yield
    finally:
        _SCOPE.reset(token)""", "new": """    token = _SCOPE.set(values)
    try:
        yield
    finally:
        pass"""},
    # -- plan A2, lot L2: the account's files under its address; the move and its refusals -------------------------
    {"property": "TN-permanent", "file": "src/openinterests/account/profile.py",
     "what": "the Profile that sizes an order is read at the bare root, one for every account",
     "old": """    return mine(root) / PROFILE""", "new": """    return Path(root) / PROFILE"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/profile.py",
     "what": "the Profile's lock is one file at the bare root",
     "old": """    path = mine(root) / LOCK""", "new": """    path = Path(root) / LOCK"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/trader.py",
     "what": "the trader admits a manual trade from the bare layout, the moved record not read",
     "old": """            m = json.loads((recs.manual_dir(root) / f"{rid}.json").read_text())""",
     "new": """            m = json.loads((Path(root) / recs.DIR / recs.MANUAL / f"{rid}.json").read_text())"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/recommendations.py",
     "what": "a trade's events — its cancel among them — are kept at the bare root",
     "old": """    return mine(root) / DIR / f"{rec_id}{EVENTS}\"""", "new": """    return Path(root) / DIR / f"{rec_id}{EVENTS}\""""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/recommendations.py",
     "what": "the manual trades are kept at the bare root",
     "old": """    return mine(root) / DIR / MANUAL""", "new": """    return Path(root) / DIR / MANUAL"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "one address written in two cases is two accounts",
     "old": """ACCOUNTS / str(address).lower()""", "new": """ACCOUNTS / str(address)"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "the account named is ignored for its files",
     "old": """    return account_root(root, named() or _unnamed(root, net), net)""",
     "new": """    return account_root(root, _unnamed(root, net), net)"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "a process starts while the bare layout holds data: both layouts, or the move forgotten",
     "old": """    if left:
        raise BareLayout""", "new": """    if False:
        raise BareLayout"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "the move runs over an account folder that already holds data",
     "old": """    if af.bare(root, net) and af.accounts_with_data(root, net):""", "new": """    if False:"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "the reverse runs over a bare layout that already holds data",
     "old": """    if af.bare(root, net):
        raise Refused""", "new": """    if False:
        raise Refused"""},
    {"property": "TN-permanent", "file": "scripts/machine/momentum_trader.py",
     "what": "the trader starts while the bare layout holds data",
     "old": """        account_files.refuse_bare_layout(environ["OI_MOMENTUM_DIR"], network.current(environ))""",
     "new": """        pass"""},
    {"property": "TN-permanent", "file": "scripts/machine/momentum_trader.py",
     "what": "the trader's cycles name no account: its Profile and its manual trades unread",
     "old": """    with account_files.account(environ["HL_ACCOUNT_ADDRESS"]):""", "new": """    with account_files.account(None):"""},
    # -- plan A2, lot L2 (Codex review of 1651738e): an interrupted move resumes or rolls back; jobs keep the account
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "a move cut midway is not finished by the next forward: both layouts, no recovery",
     "old": """    if resumed is not None:
        return _settle(root, net, mine, resumed[0], to_account=True""", "new": """    if False:
        return _settle(root, net, mine, resumed[0], to_account=True"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "a move cut midway is not undone by the next reverse: both layouts, no recovery",
     "old": """    if resumed is not None:
        return _settle(root, net, mine, resumed[0], to_account=False""", "new": """    if False:
        return _settle(root, net, mine, resumed[0], to_account=False"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "a resumed move takes over data written after the cut",
     "old": """    if wrong:
        raise Refused""", "new": """    if False:
        raise Refused"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "a resumed move takes a planned file changed after the cut for the one it planned",
     "old": """            elif (here.get(rel) or there.get(rel)) != files[rel]:""", "new": """            elif False:"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "the manifest is renamed into place before it is on the disk",
     "old": """    _fsync(tmp)
    os.replace(tmp, p)""", "new": """    os.replace(tmp, p)"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "the live files are renamed before their backup is on the disk",
     "old": """    for q in sorted(kept.rglob("*"), key=lambda q: (q.is_dir(), -len(q.parts))):
        _fsync(q)""", "new": """    for q in ():
        _fsync(q)"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "a rename is not flushed before the next one",
     "old": """    _fsync(old.parent)
    _fsync(new.parent)""", "new": """    pass"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "a finished move leaves its manifest: every start refused for good",
     "old": """    p.unlink()""", "new": """    pass"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "a process starts on half a move",
     "old": """    if pending(root).is_file():""", "new": """    if False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "a job run on another thread loses the account it was submitted for",
     "old": """    return lambda *a, **kw: ctx.copy().run(fn, *a, **kw)""", "new": """    return fn"""},
    {"property": "TN-permanent", "file": "src/openinterests/market/chart.py",
     "what": "a card opened before its chart is sent on the drawer's thread without its account",
     "old": """        self._jobs.put((carried(self._card), then))""", "new": """        self._jobs.put((self._card, then))"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "a folder made for a move is not on the disk before a live entry moves into it",
     "old": """    for q in made:
        _fsync(q.parent)""", "new": """    for q in ():
        _fsync(q.parent)"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "the pending marker goes before the completed record is on the disk",
     "old": """    _fsync(record)
    _fsync(p.parent)
    p.unlink()""", "new": """    p.unlink()"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "the approval service's start-up recovery runs before its account is named: open cards lose plan and risk",
     "old": """        with account_files.account(account_files.configured(self._momentum)):
            return self.reprendre()""", "new": """        if True:
            return self.reprendre()"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/reponse.py",
     "what": "an unnamed account is taken for a card without its window",
     "old": """            if getattr(exc, "unnamed_account", False):
                raise""", "new": """            if False:
                raise"""},
    {"property": "TN-permanent", "file": "scripts/machine/migrate_account_files.py",
     "what": "a live file is renamed before its content is on the disk",
     "old": """    _flush_live(plan)
    done = []""", "new": """    done = []"""},
    # -- load bench L1 (2026-11-17): the notifier names the operator's account, and none configured notifies nothing --
    {"property": "TN-permanent", "file": "scripts/machine/recommendations_notify.py",
     "what": "no account configured, the notifier fails every minute on NoAccount",
     "old": """    if not operator:
        print(""", "new": """    if False:
        print("""},
    {"property": "TN-permanent", "file": "scripts/machine/recommendations_notify.py",
     "what": "the notifier names the trader's account, the operator's file unread",
     "old": """    with account_files.acting(environ["OI_MOMENTUM_DIR"], operator):""",
     "new": """    with account_files.acting(environ["OI_MOMENTUM_DIR"]):"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "in session mode, the trader's account is taken for the operator's",
     "old": """        return configured(root, net) if request.mode() == request.SINGLE else None""",
     "new": """        return configured(root, net)"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "an operator's file that names no address is read as no operator",
     "old": """    if not isinstance(address, str) or not _ADDRESS.fullmatch(address):
        raise ValueError""", "new": """    if not isinstance(address, str) or not _ADDRESS.fullmatch(address):
        return None
        raise ValueError"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "an operator's file there but unread fails the notifier every minute",
     "old": """    except (OSError, UnicodeDecodeError) as exc:""", "new": """    except ZeroDivisionError as exc:"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "an operator's address of the wrong length is taken",
     "old": """_ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")""", "new": """_ADDRESS = re.compile(r"0x[0-9a-fA-F]+")"""},
    # -- plan A2, lot L3: every route answers only for its request's account (`tests/test_account_routes.py`) -------
    {"property": "TN-permanent", "file": "src/openinterests/account/request.py",
     "what": "L3: a session request acts for the configured account, its cookie unread",
     "old": """    who = sessions.account_of(cookie, store(root))""", "new": """    who = configured(root)"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/request.py",
     "what": "L3: a service answers a request forwarded in another account mode than its own",
     "old": """    if said is not None and said != mode():
        return None, 409""", "new": """    if False:
        return None, 409"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: the dashboard forwards without saying its account mode",
     "old": """                      headers={**self._relayed(FORWARDED), MODE_HEADER: _mode(),""",
     "new": """                      headers={**self._relayed(FORWARDED),"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/request.py",
     "what": "L3: another account's session is served the trader's routes",
     "old": """    if kind == TRADER and not is_trader(who, root):""", "new": """    if False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/request.py",
     "what": "L3: a request without a session is served an account's route",
     "old": """    if who is None:
        return None, 401""", "new": """    if False:
        return None, 401"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "L3: the desk serves a request under the trader's account, not the request's",
     "old": """            with account_files.serving(who), self._whose(path, who):
                return run()""", "new": """            with account_files.serving(request.trader(desk.service._momentum)), self._whose(path, who):
                return run()"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "L3: a desk route outside the table is served as the market's",
     "old": """            kind = ROUTES.get((method, path))""", "new": """            kind = ROUTES.get((method, path), request.MARKET)"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "L3: a first press or a quote shown is kept for every account at once",
     "old": """setdefault((name, (self._account() or "").lower()), {})""", "new": """setdefault((name, ""), {})"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "L3: the desk's memory is keyed by the account named, not the one it serves: a quote shown is lost",
     "old": """setdefault((name, (self._account() or "").lower()), {})""",
     "new": """setdefault((name, (account_files.named() or "").lower()), {})"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "L3: the desk keeps the first account that asked for every later request",
     "old": """        return account_files.asking(self.service._momentum)""",
     "new": """        return self.__dict__.setdefault("_first", account_files.asking(self.service._momentum))"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "L3: a desk in single mode vouches for a session-mode dashboard's account pages",
     "old": """                if request.mode() != request.SESSION:
                    return self._send(409""", "new": """                if False:
                    return self._send(409"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "L3: a request naming no account is answered for the trader's",
     "old": """    if _SERVING.get():
        return named()""", "new": """    if False:
        return named()"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "L3: a web Confirm's figures are the process's, seen by every other press",
     "old": """        return _WEB_QUOTE.get()

    @web_quote.setter
    def web_quote(self, value) -> None:
        _WEB_QUOTE.set(value)""", "new": """        return type(self).__dict__.get("_shared_quote")

    @web_quote.setter
    def web_quote(self, value) -> None:
        type(self)._shared_quote = value"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/editor.py",
     "what": "L3: the editor serves a request under the trader's account, not the request's",
     "old": """            with af.serving(who):
                return run()""", "new": """            with af.serving(request.trader(editor.root)):
                return run()"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "A6-8: another account's strategy is written to the order path's register",
     "old": """        raise StoreRefusal("only the operator's strategies are written to the activation register")""",
     "new": """        pass"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/engine.py",
     "what": "A6-8: an account's observed strategy reaches the engine whose plans go to the order circuit",
     "old": """    docs = [store.load(root, ident, v) for ident, v in sorted(activations.observed(root).items())]""",
     "new": """    docs = [store.load(root, ident, v) for ident, v in sorted(store.observed(root).items())]"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "A6-8: a register line of another account's strategy can no longer be taken out",
     "old": """    if entry.get("event") in ("activate", "observe") and owner(root, entry["strategy"]) != USER:""",
     "new": """    if owner(root, entry["strategy"]) != USER:"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "A6-8: another account's observation goes to the register, not apart",
     "old": """    if owner(root, entry["strategy"]) == USER or (""",
     "new": """    if True or ("""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/activations.py",
     "what": "A6-8: undeclared lets another account's strategy in service through to the trader",
     "old": """        if who != "user":""", "new": """        if False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/activations.py",
     "what": "A6-8: undeclared lets a simple strategy in service through to the trader",
     "old": """.get("form") == "simple":""", "new": """.get("form") == "never":"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "A6-8: a torn line of the observations stops the judge",
     "old": """        except (ValueError, KeyError, TypeError, AttributeError):
            logging.getLogger(__name__).error("%s: line %d unreadable, skipped", p, n)""",
     "new": """        except ():
            logging.getLogger(__name__).error("%s: line %d unreadable, skipped", p, n)"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "A6-3: a name another account took is refused (its strategy said to exist)",
     "old": """    return {s["name"].casefold() for s in strategies(root) if s["id"] != but and idea_list.owns(root, s)}""",
     "new": """    return {s["name"].casefold() for s in strategies(root) if s["id"] != but}"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/editor.py",
     "what": "A6-3: a new strategy's id is the page's, not the server's",
     "old": """            ident = store.new_id(self.root, name)""", "new": """            ident = ident"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A6-1: any account owns another's strategy: Edit, Archive, Delete offered and judged its",
     "old": """    return isinstance(who, str) and who.lower() == got""", "new": """    return isinstance(who, str)"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A6-1: any account owns the operator's strategies",
     "old": """    if got == USER:
        return owner_asks(root)""", "new": """    if got == USER:
        return True"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A6-1: in « session » mode the operator is any account named, not operator.json's",
     "old": """    return isinstance(who, str) and operator is not None and who.lower() == operator""",
     "new": """    return isinstance(who, str)"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "L3: the owner's draft is read and rendered for every account",
     "old": """    return _read(path) if path.exists() and owns(root, ident) else None""",
     "new": """    return _read(path) if path.exists() else None"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "L3: another account, or none, writes the store",
     "old": """        if not (owns(root, ident) if here else owner_asks(root)):""", "new": """        if False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/account/request.py",
     "what": "L3: a request naming no account is taken for the trader's (fails open)",
     "old": """(isinstance(who, str) and who.lower() == trader(root))""",
     "new": """(who is None or who.lower() == trader(root))"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/editor.py",
     "what": "L3: the editor gives another account a strategy's draft, preview state, scans and production",
     "old": """            if store.owns(self.root, ident):
                return""", "new": """            if True:
                return"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/editor.py",
     "what": "L3: an unsaved strategy's id and name are in another account's catalogue",
     "old": """            if s["id"] not in shown:
                continue""", "new": """            if False:
                continue"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/editor.py",
     "what": "A6-1: a write on another's hidden strategy is refused otherwise than on none (an oracle)",
     "old": """                raise Refused(f"no strategy {ident!r}")""",
     "new": """                raise Refused(f"only its owner can {act} it: duplicate it to make your own")"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/editor.py",
     "what": "L3: the editor's page names the trader's account, not the request's",
     "old": """        ctx = ui.account(account_files.asking(root), lambda: mb_profile.risk_steps(root))""",
     "new": """        ctx = ui.account(account_files.configured(root), lambda: mb_profile.risk_steps(root))"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: the minute's account pages are served to any session",
     "old": """        if _session_mode() and not PUBLIC.fullmatch(self._site_file()):""", "new": """        if False:"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: a static file is judged on the address as asked, not on the file it resolves to",
     "old": """        p = self.translate_path(self.path)
        if os.path.isdir(p):""", "new": """        p = os.path.join(self.directory, self.path.split("?")[0].lstrip("/"))
        if os.path.isdir(p):"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: a static file is public unless named an account's (allow by default)",
     "old": """        if _session_mode() and not PUBLIC.fullmatch(self._site_file()):""",
     "new": """        if _session_mode() and self._site_file().startswith(("portfolio/", "trade/")):"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "A3 lot 2: a strategy's page, an account's, served to anyone in session mode beside the common pages",
     "old": """                    r"|watchlist/library/index\\.html|home/index\\.html")""",
     "new": """                    r"|watchlist/library/index\\.html|home/index\\.html|watchlist/[a-z0-9-]+/index\\.html")"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "Watchlist addresses: a gone section judged as written, an earlier render's file reached by another spelling",
     "old": """    if head.lower() in GONE_SECTIONS:
        return HOME""",
     "new": """    if handler.path.split("/")[1] in GONE_SECTIONS:
        return HOME"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "Markets address: a former address judged as written, an earlier render's root file reached by another spelling",
     "old": """    if rel.lower() in FORMER_PAGES:
        return MARKETS + query""",
     "new": """    if handler.path.split("?")[0] in ("/", "/index.html", "/screener.html"):
        return MARKETS + query"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: a misspelled account mode serves the dashboard as single, every page to anyone",
     "old": """    if got not in ("single", SESSION):
        raise ValueError""", "new": """    if False:
        raise ValueError"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: the dashboard starts on an account mode it does not know",
     "old": """    _mode()                                             # an unknown account mode: no start""",
     "new": """    pass"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: a public name linked to an account page is served as public",
     "old": """        real, base = os.path.realpath(p), os.path.realpath(self.directory)""",
     "new": """        real, base = p, self.directory"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: a HEAD request is answered beside the account check",
     "old": """        if _session_mode():
            return self.send_error(405)""", "new": """        if False:
            return self.send_error(405)"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: the minute's Risk or Settings is served in session mode when the desk is down",
     "old": """            static = None if _session_mode() else f"/{folder}/\"""",
     "new": """            static = f"/{folder}/\""""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "Testnet switch P1: another spelling of Risk or Settings reaches the minute's file",
     "old": """        folder, query = (m.group(1), m.group(2)) if m else (_NOW_FILES.get(self._site_file().lower()), None)""",
     "new": """        folder, query = (m.group(1), m.group(2)) if m else (None, None)"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/profile_page.py",
     "what": "Testnet switch P1: the operator's Notifications row is in any account's Settings",
     "old": """    theirs = telegram_s(root, address)""", "new": """    theirs = bool(address)"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/pages.py",
     "what": "Testnet switch P2: the trader's records in any account's Portfolio and Journal",
     "old": """    if address == pf.history_owner(root):""", "new": """    if True:"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/pages.py",
     "what": "Testnet switch P2: a trade page of the trader's numbering leads any account to its trade",
     "old": """    if m and address and str(address).lower() == pf.history_owner(root):""", "new": """    if m and address:"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/asset_page.py",
     "what": "Testnet switch P2: the trader's records on any account's History of an asset",
     "old": """    return trips, ((pf.kept_numbers(root, coin) if who and who.lower() == pf.history_owner(root) else [])""",
     "new": """    return trips, ((pf.kept_numbers(root, coin) if who else [])"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/portfolio_page.py",
     "what": "Testnet switch P2: a session's Portfolio says new orders as the trader's state says them",
     "old": """    if state is not TRADER_STATE:""", "new": """    if False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/portfolio_page.py",
     "what": "Testnet switch P2: a signed account whose orders are unread is said to have no open order",
     "old": """    if book is not None and any(not d.get("read") for d in book["dexes"].values()):""",
     "new": """    if False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/portfolio_page.py",
     "what": "Testnet switch P2: an unread entries' pause is said open",
     "old": """    except Exception:                                   # noqa: BLE001 — unread is never « not paused »
        return None""", "new": """    except Exception:                                   # noqa: BLE001 — unread is never « not paused »
        return {"open": True}"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "Testnet switch P2: another account than the trader's is sent the minute's Portfolio",
     "old": """        if status == 204:
            return False
        if status == 403 and own is not None:""", "new": """        if status == 204 or own is not None:
            return False
        if status == 403 and own is not None:"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: a page of Strategies is asked of the editor without the request's session",
     "old": """                      headers={**self._relayed(("Cookie",)), MODE_HEADER: _mode()})
            r = c.getresponse()
            data = r.read()""", "new": """                      headers={MODE_HEADER: _mode()})
            r = c.getresponse()
            data = r.read()"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "L3: a desk that cannot say lets the account page through",
     "old": """        except (OSError, http.client.HTTPException):
            status = 503
        if status == 204:""", "new": """        except (OSError, http.client.HTTPException):
            status = 204
        if status == 204:"""},
    # -- plan A3, lot 1: the account's part of a common page, its own request's (`tests/test_account_part.py`) -------
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "A3-1: the account's part is answered to anyone, a session or none, as the market's",
     "old": """COLUMNS_PATH, PART_PATH, WATCHLIST_PATH), OWN),""",
     "new": """COLUMNS_PATH, WATCHLIST_PATH), OWN), PART_PATH: MARKET,"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "A3-1: the account's part is the trader's for every session",
     "old": """                    return self._send(200, pages.account_part(Path(desk.service._momentum), desk.service._approval_dir))""",
     "new": """                    with account_files.account(account_files.configured(desk.service._momentum)):
                        return self._send(200, pages.account_part(Path(desk.service._momentum), desk.service._approval_dir))"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "A3-1: an account's answer may be kept by a cache (no no-store)",
     "old": """            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")""", "new": """            self.send_header("Content-Type", "application/json")"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/pages.py",
     "what": "A3-1: the part's chip names the trader's account, not the request's",
     "old": """    with ui.account(account_files.named(), lambda: profile.risk_steps(root)):""",
     "new": """    with ui.account(account_files.configured(root), lambda: profile.risk_steps(root)):"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A3-1: another account is said to own the store's strategies in its part",
     "old": """    return sorted(s["id"] for s in identities(root) if owns(root, s))""",
     "new": """    return sorted(s["id"] for s in identities(root))"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A3-1: another account without a choice follows the trader's strategies in service (security review)",
     "old": """        return set(activations.observed(root)) if owner_asks(root) else set()""",
     "new": """        return set(activations.observed(root))"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A3-1: the trader without a choice follows nothing, its default lost",
     "old": """        return set(activations.observed(root)) if owner_asks(root) else set()""", "new": """        return set()"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A3-1: a follow of a strategy the account may not follow is said back in its part",
     "old": """    return set(json.loads(p.read_text())["following"]) & allowed(root)""",
     "new": """    return set(json.loads(p.read_text())["following"])"""},
    # -- plan A4, lot 2: Testnet's listing written whole (`tests/test_fresh_environment.py`) ---------------------------
    {"property": "TN-permanent", "file": "src/openinterests/app/pages.py",
     "what": "A4-2: Testnet's listing written in place, read half-written",
     "old": """    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")""", "new": """    tmp = p"""},
    # -- plan A4, lot 1: the follow's gate, what is public and the account's own (`tests/test_account_routes.py`) ------
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "A4-1: Follow takes a strategy another account never saved",
     "old": """    if ident not in idea_list.allowed(root):""", "new": """    if False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "A4-1: Follow answers another's archived strategy with its reason",
     "old": """    if ident not in idea_list.allowed(root):""",
     "new": """    if ident not in idea_list.allowed(root) and not archived(root, ident):"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A4-1: an archived strategy stays public: followed, said back, listed to another account",
     "old": """if "archived_at" not in s and any(""", "new": """if any("""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/store.py",
     "what": "A4-1: Unfollow leaves in the account's list a strategy archived after it was followed",
     "old": """    if ident in (chosen(root) or following(root)):""", "new": """    if ident in following(root):"""},
    {"property": "TN-permanent", "file": "src/openinterests/ideas/strategies/editor.py",
     "what": "A4-1: another account's catalogue says an archived strategy",
     "old": """            if s["id"] not in shown:""",
     "new": """            if s["id"] not in shown and not store.versions(self.root, s["id"]):"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A4-1: another account without a choice follows every public strategy",
     "old": """        return set(activations.observed(root)) if owner_asks(root) else set()""",
     "new": """        return set(activations.observed(root)) if owner_asks(root) else public(root)"""},
    # -- plan A5, lot L1: the sign-in's routes (`tests/test_account_routes.py`) ----------------------------------------
    *({"property": "TN-permanent", "file": f, "what": "A5-L1: " + what, "old": old, "new": new} for f, what, old, new in (
        ("src/openinterests/account/routes.py", "a sign-in POST from another site's Origin is served",
         """    return (headers.get_all("Origin") or []) == [origin] and sites""", """    return sites"""),
        ("src/openinterests/account/routes.py", "a sign-in POST the browser says cross-site is served",
         """ == [origin] and sites in ([], ["same-origin"])""", """ == [origin]"""),
        ("src/openinterests/account/routes.py", "a session resumed from a cookie that names none of its own",
         """            who = store.resume(tokens[0], shown, chain_id=chain) if tokens else None""",
         """            who = shown if tokens else None"""),
        ("src/openinterests/account/routes.py", "the session presented at verify stays open (fixation)",
         """                                              replacing=tokens, **limits.ceiling(client))""",
         """                                              replacing=(), **limits.ceiling(client))"""),
        ("src/openinterests/account/sessions.py", "a session's first use waits for the store's lock without bound (review of e8a8a077)",
         """            with self._locked(wait=FIRST_USE_WAIT_S if wait else False):""",
         """            with self._locked(wait=wait):"""),
        ("src/openinterests/account/sessions.py", "a stale sign-out pauses the session another tab opened (B1)",
         """            if record.get("address") == address and (close or not record.get("paused")):""",
         """            if close or not record.get("paused"):"""),
        ("src/openinterests/account/routes.py", "a stale sign-out answers 204, as if its session had ended (B1)",
         """if owner is not None and owner != shown else (204, None, [])""", """if False else (204, None, [])"""),
        ("src/openinterests/account/sessions.py", "a sign-out of the session's own address leaves it serving its account",
         """                    record["paused"] = True""", """                    pass"""),
        ("src/openinterests/account/sessions.py", "« Disable trading »'s close only pauses: resumed without a signature",
         """                    del doc[digest(token)]
                else:""", """                    record["paused"] = True
                else:"""),
        ("src/openinterests/account/sessions.py", "a paused session serves its account to the pages (2026-11-19)",
         """        if not isinstance(record, dict) or record.get("paused"):
            return None
        #: EVERY EXPIRY""", """        if not isinstance(record, dict):
            return None
        #: EVERY EXPIRY"""),
        ("src/openinterests/account/sessions.py", "a paused session binds a signed action (2026-11-19)",
         """    return isinstance(record, dict) and not record.get("paused") and""", """    return isinstance(record, dict) and"""),
        ("src/openinterests/account/sessions.py", "a session resumed to another address than its own (2026-11-19)",
         """            if record.get("address") != address or record.get("chain_id") != chain_id:""",
         """            if record.get("chain_id") != chain_id:"""),
        ("src/openinterests/account/sessions.py", "a paused session's address told to a sign-out of another (2026-11-19)",
         """            if record.get("paused") and record.get("address") != address:
                return None
""", ""),
        ("src/openinterests/account/sessions.py", "a used session is not renewed: 30 days from its sign-in (2026-11-19)",
         """                _renew(held, now)""", """                held["seen"] = int(now)"""),
        ("src/openinterests/account/sessions.py", "a used session lives past its 180 days (security review of 01c8bdb0)",
         """    return min(record.get("expires", 0), record.get("created", float("-inf")) + MAX_S)""",
         """    return record.get("expires", 0)"""),
        ("src/openinterests/account/sessions.py", "a renewal writes an expiry past the 180 days (security review)",
         """min(int(now) + SESSION_S, record["created"] + MAX_S)""", """int(now) + SESSION_S"""),
        ("src/openinterests/account/routes.py", "two session cookies: the first is signed out, 204 (security review)",
         """        if len(tokens) > 1 or not isinstance(close, bool):""", """        if not isinstance(close, bool):"""),
        ("src/openinterests/account/sessions.py", "an unreadable store is read as no session at sign-out: 204",
         """            doc = self._load()
            record = doc.get(digest(token))
            if not isinstance(record, dict) or _end(record) <= self.clock():""", """            try:
                doc = self._load()
            except StoreUnreadable:
                return None
            record = doc.get(digest(token))
            if not isinstance(record, dict) or _end(record) <= self.clock():"""),
        ("src/openinterests/account/sessions.py", "a seen refresh waits for a writer's lock: every request held (Codex)",
         """            with self._locked(wait=FIRST_USE_WAIT_S if wait else False):""", """            with self._locked():"""),
        ("src/openinterests/account/sessions.py", "a seen refresh locked out escapes every route's account (Codex)",
         """        except OSError:
            #: THE REFRESH IS BEST EFFORT""", """        except ImportError:
            #: THE REFRESH IS BEST EFFORT"""),
        ("src/openinterests/account/routes.py", "a session store locked out or unwritable escapes the route (Codex)",
         """    #: review of 8799e2c8)
    except (sessions.StoreUnreadable, OSError):""", """    #: review of 8799e2c8)
    except sessions.StoreUnreadable:"""),
        ("src/openinterests/account/routes.py", "a sign-out answer deletes the cookie, a newer session's too (Codex)",
         """else (204, None, [])""", """else (204, None, [("Set-Cookie", sessions.clear_cookie())])"""),
        ("src/openinterests/account/routes.py", "the sign-in routes answer in single mode",
         """    if request.mode() != request.SESSION or signin is None:""", """    if signin is None:"""),
        ("src/openinterests/account/routes.py", "verify opens a session for the message's address, unsigned",
         """                token, address = siwe.sign_in(signin, store, body.get("message"), body.get("signature"),
                                              replacing=tokens, **limits.ceiling(client))""",
         """                address = sessions.address_of(re.search("0x[0-9a-fA-F]{40}", str(body.get("message")))[0])
                token = store.open(address, chain_id=1)"""),
        ("src/openinterests/account/routes.py", "session mode starts without the Ethereum library",
         """    import eth_account  # noqa: F401""", """    pass"""),
        ("src/openinterests/account/routes.py", "session mode starts on any public origin",
         """    if not _ORIGIN.fullmatch(got):""", """    if not got:"""),
        ("src/openinterests/app/web_decide.py", "session mode starts without its sign-in",
         """    if request.mode() == request.SESSION and desk.signin is None:""", """    if False:"""),
        ("scripts/machine/dashboard_server.py", "the dashboard relays neither Origin nor Sec-Fetch-Site",
         """"X-OI-Decide", "Origin", "Sec-Fetch-Site", "X-OI-Account",""", """"X-OI-Decide", "X-OI-Account","""),
        ("scripts/machine/dashboard_server.py", "a header sent twice is relayed by its first value (Codex)",
         """        got = {k: self.headers.get_all(k) for k in names}""", """        got = {k: [self.headers[k]] for k in names if self.headers.get(k)}"""),
        ("scripts/machine/dashboard_server.py", "a response carries no framing headers",
         """        for k, v in FRAMING:""", """        for k, v in ():"""))),
    # -- plan A3, lot 4a: the pages' reads counted per network, never waited for (`tests/test_page_reads_counted.py`) --
    {"property": "TN-permanent", "file": "src/openinterests/market/candles.py",
     "what": "A3-4a: a page read waits on the budget (count turned into spend)",
     "old": """source).count(w, wait=False)""", "new": """source).spend(w)"""},
    {"property": "TN-permanent", "file": "src/openinterests/market/candles.py",
     "what": "A3-4a: a page read waits for its window's lock (Codex adversarial review of dcda53fb)",
     "old": """source).count(w, wait=False)""", "new": """source).count(w)"""},
    {"property": "TN-permanent", "file": "src/openinterests/market/candles.py",
     "what": "A3-4a: the pages' reads of both networks counted in one window (the network ignored)",
     "old": """SharedPacer(Path(root) / "reads" / network_declared(), source)""",
     "new": """SharedPacer(Path(root) / "reads" / "pages", source)"""},
    {"property": "TN-permanent", "file": "src/openinterests/market/candles.py",
     "what": "A3-4a: the pages' reads counted in the spenders' window: the capture waits for the pages",
     "old": """SharedPacer(Path(root) / "reads" / network_declared(), source)""",
     "new": """SharedPacer(Path(root) / "reads", source)"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "A3-4a: a desk request's read outside the display is not counted (Codex adversarial review of aca5969a)",
     "old": """            if _PAGE.get():
                from openinterests.market import candles as cd""", "new": """            if False:
                from openinterests.market import candles as cd"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "A3-4a: a press's display read is counted as a page's (Codex adversarial review of 50cfc458); since "
             "2026-11-17 also served by the display's cache, up to 60 s old",
     "old": """        if _PRESS.get() is not None:
            return parse_utc(self._now()) * 1000, self._read_testnet(body)""",
     "new": """        if False:
            return parse_utc(self._now()) * 1000, self._read_testnet(body)"""},
    # -- plan A3, lot 2: the common pages, rendered for nobody (`tests/test_common_pages.py`) -----------------------
    {"property": "TN-permanent", "file": "src/openinterests/account/files.py",
     "what": "A3-2: the common pages' pass is somebody's: the configured account's files read for everybody",
     "old": """    return _COMMON.get() or request.mode() == request.SESSION""", "new": """    return False"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A3-2: nobody asking owns the store's strategies (« single » mode): drafts and « Mine » in everybody's pages",
     "old": """    if account_files.nobody():
        return False
    if request.mode() == request.SINGLE:""", "new": """    if request.mode() == request.SINGLE:"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/idea_list.py",
     "what": "A3-2: nobody's follows read as an account's (a personal file asked for everybody's page)",
     "old": """    if account_files.nobody():                          # nobody asking follows nothing (plan A3, lot 2)
        return set()
""", "new": ""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "A3-2: the editor's « no-store » for a strategy's page overwritten by the dashboard's « no-cache »",
     "old": """if not self.path.startswith("/api/") and not getattr(self, "_cache_said", False):""",
     "new": """if not self.path.startswith("/api/"):"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "A3-2: the editor's cache for a strategy's page not relayed",
     "old": """[("Content-Type", "text/html; charset=utf-8")] + cache + extra""",
     "new": """[("Content-Type", "text/html; charset=utf-8")] + extra"""},
    {"property": "TN-permanent", "file": "scripts/machine/dashboard_server.py",
     "what": "A3-2: the desk down, its fallback may be kept by the browser",
     "old": """("Content-Type", "application/json"), ("Cache-Control", "no-store")]""",
     "new": """("Content-Type", "application/json")]"""},
    # -- plan A3, lot 3: the prices kept warm, the market's (`tests/test_warm_market.py`) -------------------------
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "A3-3: another account's or a visitor's page makes the server read an account's state",
     "old": """        if account and request.is_trader(account, Path(self.service._momentum)):""",
     "new": """        if account:"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "A3-3: anyone's warm names any coin: a read and a cache entry per value sent (security review of 98d60ec6)",
     "old": '                coin = coin if coin and desk.listed(coin) else ""', "new": "                coin = coin"},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "A3-3: warm reads unbounded at once",
     "old": """ or key in warming or len(warming) >= WARM_JOBS:""", "new": """ or key in warming:"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "A3-3: the display's cache grows without bound",
     "old": """                    while len(self._testnet_seen) > SEEN_MAX:""", "new": """                    while False:"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "A3-3: a failed warm read asked again at once by anyone",
     "old": """                failed[key] = parse_utc(self._now()) * 1000""", "new": """                pass"""},
    # -- a display read shown at once up to 60 s, a press never served by it (`tests/test_display_stale_ok.py`) -------
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "display staleness unbounded: a read of any age shown at once",
     "old": """            if now_ms - got[0] > DISPLAY_STALE_MS or self.spawn is None:""",
     "new": """            if self.spawn is None:"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "a display's refresh served by the stale read it replaces, dated as new",
     "old": """            scope = (_DISPLAY.set(False), _PRESS.set(None))""",
     "new": """            scope = (_DISPLAY.set(_DISPLAY.get()), _PRESS.set(_PRESS.get()))"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "the web gives the display no threads: every display read past 5 s waits again",
     "old": """    desk.service.spawn = desk._background
""", "new": ""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/l4/service.py",
     "what": "the same answer refreshed twice at once",
     "old": """                    or key in warming or len(warming) >= WARM_JOBS:""",
     "new": """                    or len(warming) >= WARM_JOBS:"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "concurrent requests pass the warm check together: one answer refreshed twice, WARM_JOBS passed",
     "old": """    desk.service.warm_lock = threading.Lock()""", "new": """    pass"""},
    # -- plan A3, lot 3: an asset's page for nobody (`tests/test_asset_page_common.py`, `test_asset_page_fill.py`) --
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "A3-3: an asset's page kept the trader's route: another account and a visitor refused it",
     "old": """PAGES_PATH), TRADER), ASSET_PAGE_PATH: MARKET,""", "new": """PAGES_PATH), TRADER), ASSET_PAGE_PATH: TRADER,"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "A3-3: an asset's page rendered for the account asking: A's ticket and words in the bytes B gets",
     "old": """                    with (laps() if timing else nullcontext({})) as got, account_files.common():""",
     "new": """                    with (laps() if timing else nullcontext({})) as got:"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/web_decide.py",
     "what": "A3-3: the page for nobody rendered as an account's: a personal file asked for everybody's page",
     "old": """        common = account_files.nobody()""", "new": """        common = False"""},
    {"property": "TN-permanent", "file": "src/openinterests/app/asset_page.py",
     "what": "A3-3: the ticket answers a tap before its account's view: a gesture on a preparation never shown",
     "old": "    wait = ' oi-view\" aria-busy=\"true\" inert=\"' if common else \"\"", "new": '    wait = ""'},
    {"property": "TN-permanent", "file": "src/openinterests/app/asset_page.py",
     "what": "A3-3: another account than the trader's (403) left before a blurred ticket, never a visitor's page",
     "old": """    if(r.status===401||r.status===403)return visitor(r.status);""",
     "new": """    if(r.status===401)return visitor(r.status);"""},
    # -- beta Mainnet mandate rev. 3, §10.3 step 1: a listed file absent refuses the fingerprint ------------------
    {"property": "TN-permanent", "file": "src/openinterests/execution/campaign.py",
     "what": "an entry point of the order path, moved away, leaves the fingerprint without a sound",
     "old": """    _refuse_absent([base / r for r in (*ORDER_PATH, *RENDERERS)], base)""", "new": """    pass"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/campaign.py",
     "what": "a script an order unit runs, absent, leaves the fingerprint without a sound",
     "old": """    _refuse_absent([repo / x for x in out], repo)""", "new": """    out = {x for x in out if (repo / x).is_file()}"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/campaign.py",
     "what": "an order unit, absent, leaves the fingerprint without a sound",
     "old": """    _refuse_absent([repo / "deploy" / u for u in ORDER_UNITS], repo)""", "new": """    pass"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/campaign.py",
     "what": "a pinned file gone under the running trader leaves its fingerprint without a refusal",
     "old": """    _refuse_absent([p for _, p in files], repo)""",
     "new": """    files = [(n, p) for n, p in files if p.is_file()]"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/campaign.py",
     "what": "a script the order units run, absent, is read as data instead of refused",
     "old": """    _refuse_absent([Path(x) for x in scripts], base.parents[1])""", "new": """    pass"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/trader.py",
     "what": "a listed file absent at start crashes the trader instead of closing the campaign",
     "old": """            self._running = None
            return str(exc)""", "new": """            raise"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/trader.py",
     "what": "a listed file gone under the running trader keeps the campaign open",
     "old": """            except campaign.MissingOrderPathFile as exc:
                self._close_campaign(str(exc))
                return False""", "new": """            except campaign.MissingOrderPathFile as exc:
                changed = False"""},
    {"property": "TN-permanent", "file": "src/openinterests/execution/trader.py",
     "what": "the code an order runs is not journaled",
     "old": """        self._note("code_running", commit=ident["commit"],""",
     "new": """        (lambda *a, **k: None)("code_running", commit=ident["commit"],"""},
    # -- the size, on the Profile ------------------------------------------------------------------------------
    {"property": "M2-taille", "file": SZ, "what": "the position's value is no longer capped at the allocated capital",
     "old": """    if capital is not None:
        sizes.append(capital / limit)""",
     "new": """    if False:
        sizes.append(capital / limit)"""},
    {"property": "M2-taille", "file": SZ, "what": "a size under Hyperliquid's minimum value is sent",
     "old": """    if size * limit < MIN_NOTIONAL_USD:""", "new": """    if False:"""},
    {"property": "M2-taille", "file": SZ, "what": "no risk read from the Profile sizes on a default figure",
     "old": """    if not budget:
        return None, plan.get("risk_unset") or "Allocated capital not set\"""",
     "new": """    if not budget:
        budget = {"usd": "5", "allocated_usd": "500\"}"""},
    # -- a size typed for one trade (Vincent, 2026-11-19), its risk forced at each quote ------------------------------
    {"property": "M2-taille", "file": SZ, "what": "a size typed whose risk is above the max loss is sent",
     "old": """    if budget.get("max_usd") is not None and risk > D(str(budget["max_usd"])):""", "new": """    if False:"""},
    {"property": "M2-taille", "file": SZ, "what": "a size typed worth more than the trading capital is sent",
     "old": """    if capital is not None and size * limit > capital:""", "new": """    if False:"""},
    {"property": "M2-taille", "file": SZ, "what": "a size typed under Hyperliquid's minimum value is sent",
     "old": """    if limit * size < MIN_NOTIONAL_USD:""", "new": """    if False:"""},
    {"property": "M2-taille", "file": SZ, "what": "the risk divides by a signed distance (a short sizes wrong)",
     "old": """    sizes = [risk / abs(limit - stop)]""",
     "new": """    sizes = [risk / (limit - stop)]"""},
    # -- the size on the tolerated drawdown, the risk forced for one trade (Portfolio mandate rev. 3 §1.6) ---------
    {"property": "M2-taille", "file": SZ, "what": "the targeted daily move no longer bounds the size",
     "old": """        sizes.append(D(str(budget["daily_target_usd"])) / (limit * D(str(vol))))""",
     "new": """        pass"""},
    {"property": "M2-taille", "file": SZ, "what": "no daily volatility readable sizes on a guess",
     "old": """    vol = plan.get("vol_1d")\n""",
     "new": """    vol = plan.get("vol_1d") or "0.01"\n"""},
    {"property": "M2-taille", "file": SZ, "what": "a risk forced for one trade is still bound by the daily move",
     "old": """    if not budget.get("forced") and budget.get("daily_target_usd") and vol is not None and D(str(vol)) > 0:""",
     "new": """    if budget.get("daily_target_usd") and vol is not None and D(str(vol)) > 0:"""},
    {"property": "M2-profil", "file": PF, "what": "a risk forced above the max loss per trade is accepted",
     "old": """        if cap is not None and usd > cap:""", "new": """        if False:"""},
    {"property": "M2-profil", "file": PF, "what": "the drawdown is not divided by 2.5 (tradingriot's rule)",
     "old": """DRAWDOWN_TO_VOL = D("2.5")""", "new": """DRAWDOWN_TO_VOL = D("1")"""},
    {"property": "M2-profil", "file": PF, "what": "the annual target is not brought to a day by √365",
     "old": """/ DRAWDOWN_TO_VOL / DAYS_A_YEAR.sqrt()""", "new": """/ DRAWDOWN_TO_VOL / D(16)"""},
    {"property": "M2-profil", "file": PF, "what": "a manual trade without a drawdown is bound by a default one",
     "old": """                **(_targeted(allocated, dd) if allocated is not None and dd is not None else {})), \"\"""",
     "new": """                **(_targeted(allocated, dd or D(100)) if allocated is not None else {})), \"\""""},
    {"property": "M2-taille", "file": "src/openinterests/market/chart.py", "what": "the day just closed is not required for the size",
     "old": """    try:
        require_last_daily(candles, now_ms=now_ms)
    except NotServed:
        return None
    pct = atr_pct_last(candles, 14)""",
     "new": """    pct = atr_pct_last(candles, 14)"""},
    {"property": "M2-profil", "file": PF, "what": "the asset's volatility is read as a value when not readable",
     "old": """        vol = None
    out["vol_1d"] = None if vol is None else format(vol, "f")""",
     "new": """        vol = None
    out["vol_1d"] = "0.01" if vol is None else format(vol, "f")"""},
    {"property": "M2-profil", "file": PF, "what": "the Profile's max risk is ignored",
     "old": """    by_max = cap < strategy""", "new": """    by_max = False"""},
    {"property": "M2-profil", "file": PF, "what": "a max risk in percent is read as dollars, off the allocated capital",
     "old": """    return D(risk["value"]) if risk["mode"] == "usd" else D(risk["value"]) / 100 * D(str(allocated))""",
     "new": """    return D(risk["value"])"""},
    {"property": "M2-profil", "file": PF, "what": "a plan without its strategy's fraction is sized at a default 1 %",
     "old": """    if not fraction:
        return None, NO_FRACTION""", "new": """    if not fraction:
        fraction = "0.01\""""},
    {"property": "M2-profil", "file": PF, "what": "no allocated capital falls back on an old reference amount",
     "old": """    return {"amount": format(D(str(p["allocated_usd"])), "f"), "set_at": dated(p, "allocated_usd")} if p else None""",
     "new": """    return ({"amount": format(D(str(p["allocated_usd"])), "f"), "set_at": dated(p, "allocated_usd")} if p
            else {"amount": "500", "set_at": "2026-09-01T00:00:00.000Z"})"""},
    {"property": "M2-profil", "file": TR, "what": "an allocated capital dated ahead of now sizes an order",
     "old": """        if set_ms > now_ms:
            raise BaseUnread("the allocated capital is dated in the future")""",
     "new": """        if False:
            raise BaseUnread("the allocated capital is dated in the future")"""},
    # -- the send is the confirmed quote -----------------------------------------------------------------------
    {"property": "M2-envoi", "file": QT, "what": "a size changed since Confirm is sent without asking again",
     "old": """    if D(str(size)) != D(q["qty"]):""", "new": """    if False:"""},
    {"property": "M2-envoi", "file": QT, "what": "a leverage changed since Confirm is sent without asking again",
     "old": """    if lev != q.get("leverage"):""", "new": """    if False:"""},
    {"property": "M2-envoi", "file": TR, "what": "the figures moved since Confirm are sent anyway",
     "old": """            if moved:
                return self._no_trade(prop, f"{moved} — confirm again", out)""",
     "new": """            if False:
                return self._no_trade(prop, f"{moved} — confirm again", out)"""},
    {"property": "M2-envoi", "file": TR, "what": "the order sent is not the quantity confirmed",
     "old": """        limit, size = float(q["limit_px"]), Decimal(q["qty"])""",
     "new": """        limit, size = float(q["limit_px"]), Decimal(q["qty"]) * 2"""},
    {"property": "M2-envoi", "file": TR, "what": "a confirmed limit beyond the plan's is sent",
     "old": """        if (limit < float(prop["limit_px"])) if short else (limit > float(prop["limit_px"])):""",
     "new": """        if False:"""},
    {"property": "M2-envoi", "file": RR, "what": "an RR under the strategy's minimum at the limit is quoted",
     "old": """    if rr is None or rr >= D(str(minimum)):""", "new": """    if True:"""},
    # -- the protection ----------------------------------------------------------------------------------------
    {"property": "M2-protection", "file": TR, "what": "a stop that protects less is taken as fitting",
     "old": """                     (o["trigger_px"] <= want if short else o["trigger_px"] >= want))]""",
     "new": """                     (o["trigger_px"] >= want if short else o["trigger_px"] <= want))]"""},
    {"property": "M2-protection", "file": TR, "what": "a stop for another quantity is taken as fitting",
     "old": """        fits = [o for o in live if abs(o["qty"] - abs(net)) <= _EPS and o["trigger_px"] is not None""",
     "new": """        fits = [o for o in live if o["trigger_px"] is not None"""},
    {"property": "M2-marge", "file": TR, "what": "a margin that could not be read counts as holding",
     "old": """                                               stop=str(level), holds=None, why=NOT_READ))
                return False""",
     "new": """                                               stop=str(level), holds=None, why=NOT_READ))
                return True"""},
    {"property": "M2-marge", "file": TR, "what": "a margin found at fault, then read again, is taken as holding",
     "old": """        if checked and checked[-1]["holds"]:""", "new": """        if checked:"""},
    # -- the gestures ------------------------------------------------------------------------------------------
    {"property": "M2-gestes", "file": MV, "what": "a stop on the wrong side of the price is accepted",
     "old": """    if mark is not None and ((new <= D(str(mark))) if short else (new >= D(str(mark)))):
        #: A REFUSAL'S REASON, SHORT""",
     "new": """    if mark is not None and ((new >= D(str(mark))) if short else (new <= D(str(mark)))):
        #: A REFUSAL'S REASON, SHORT"""},
    {"property": "M2-gestes", "file": MV, "what": "a stop moved beyond the risk per trade is accepted",
     "old": """    if loss > D(str(max_loss)):""", "new": """    if loss > D(str(max_loss)) * 3:"""},
    {"property": "M2-gestes", "file": MV, "what": "a stop protecting a gain is bounded as a loss",
     "old": """    loss = max(D(0), -_side(short) * qty * (new - entry))""", "new": """    loss = qty * abs(new - entry)"""},
    {"property": "M2-gestes", "file": MV, "what": "a Target on the wrong side of the price is accepted",
     "old": """    if mark is not None and ((new >= D(str(mark))) if short else (new <= D(str(mark)))):
        return f"wrong side of the price {_px(mark)}"
    return None


def this_trade""",
     "new": """    if mark is not None and ((new <= D(str(mark))) if short else (new >= D(str(mark)))):
        return f"wrong side of the price {_px(mark)}"
    return None


def this_trade"""},
    # -- a limit entry on the wrong side of the price (Mainnet, 2026-11-25: AAVE and BTC filled at once as takers) ------
    {"property": "M2-limite", "file": MV, "what": "a buy limit at the ask is accepted: it fills at once",
     "old": """    return BUY_ABOVE if limit >= price else None""", "new": """    return BUY_ABOVE if limit > price else None"""},
    {"property": "M2-limite", "file": MV, "what": "a sell limit under the bid is accepted: it fills at once",
     "old": """        return SELL_UNDER if limit <= price else None""", "new": """        return None"""},
    {"property": "M2-limite", "file": f"{APP}/web_decide.py", "what": "the ticket quotes a limit on the wrong side of the price",
     "old": """                    side = crossing and crossing(q["limit_px"], q["book"])""",
     "new": """                    side = None"""},
    {"property": "M2-limite", "file": f"{APP}/web_decide.py",
     "what": "a press on a limit the price crossed since the ticket prepares its entry",
     "old": """        crossed = press and plan.get("gtc") and not bound and moves.limit_refusal(""",
     "new": """        crossed = False and plan.get("gtc") and not bound and moves.limit_refusal("""},
    {"property": "M2-limite", "file": f"{APP}/web_decide.py",
     "what": "a limit the price reaches after its press is refused at the entry's own step",
     "old": """        crossed = press and plan.get("gtc") and not bound and moves.limit_refusal(""",
     "new": """        crossed = plan.get("gtc") and not bound and moves.limit_refusal("""},
    {"property": "M2-limite", "file": f"{ORD}/manual.py", "what": "an Entry typed after « Copy trade » keeps its bound's pass",
     "old": """    elif "entry" in changes:
        d["bound"] = None""",
     "new": """    elif "entry" in changes:
        d["bound"] = d.get("entry")"""},
    #: « COPY TRADE »'S PASS DECIDED BY THE SERVER (Codex adversarial review of #1540: the bound was the page's). « an
    #: Entry typed while « Copy trade » is in flight takes its bound's pass » IS NOT LISTED ANY MORE, AND WHY: the Entry is
    #: now compared with the idea's bound as the server holds it (`manual.idea_bound`), never with the bound the page sent
    #: beside it — a price typed in flight differs from the server's bound and is refused by the comparison below, whose
    #: mutation the same test kills (`test_a_price_typed_while_copy_trade_is_in_flight_is_merged_and_refused`)
    {"property": "M2-limite", "file": f"{ORD}/manual.py",
     "what": "a bound the page forges takes « Copy trade »'s pass: the Entry not compared with the server's bound",
     "old": """        return D(str(e)) == D(str(held))""", "new": """        return bool(e)"""},
    {"property": "M2-limite", "file": f"{APP}/web_decide.py",
     "what": "« Copy trade »'s pass judged on the bound the page sent, never the server's idea",
     "old": """        held = manual.idea_bound(pages.live_idea(Path(self.service._momentum), origin.get("idea")), origin, coin=coin,
                                 direction=d.get("direction"), now_ms=int(self.clock() * 1000))""",
     "new": """        held = d.get("bound")"""},
    {"property": "M2-limite", "file": f"{APP}/web_decide.py",
     "what": "a quote shown before « Copy trade »'s origin was attached is still its preparation's: no idea levels judged",
     "old": """                                                   "lev", "bound")) + (json.dumps(d.get("origin"), sort_keys=True),)""",
     "new": """                                                   "lev"))"""},
    {"property": "M2-limite", "file": f"{ORD}/manual.py",
     "what": "another market's or another side's idea lends its bound to « Copy trade »'s pass",
     "old": """    if idea.get("id") != origin.get("idea") or idea.get("coin") != coin or idea.get("direction") != direction:""",
     "new": """    if idea.get("id") != origin.get("idea"):"""},
    {"property": "M2-limite", "file": f"{ORD}/manual.py",
     "what": "an idea past its validity end, not yet marked ended, lends its bound to « Copy trade »'s pass",
     "old": """        if now_ms >= end:
            return None""",
     "new": """        if False:
            return None"""},
    {"property": "M2-limite", "file": f"{ORD}/manual.py",
     "what": "an origin whose idea levels the page moved or left out keeps « Copy trade »'s pass: the dead-idea guard skipped",
     "old": """            return None
        return str(plan["entry"])""",
     "new": """            pass
        return str(plan["entry"])"""},
    {"property": "M2-limite", "file": f"{ORD}/relay.py", "what": "« Modify order » rests a limit on the wrong side of the price",
     "old": """        why = moves.limit_refusal(short=not long, limit=entry, price=f["mark"])""", "new": """        why = None"""},
    {"property": "M2-gestes", "file": TR, "what": "a reduce of any fraction is sent",
     "old": """        if str(r.get("fraction")) not in mv.FRACTIONS:""", "new": """        if False:"""},
    {"property": "M2-gestes", "file": TR, "what": "a close is tried one time more than the bound",
     "old": """        if not in_flight and len(tries) < MAX_CLOSE_ATTEMPTS:""",
     "new": """        if not in_flight and len(tries) <= MAX_CLOSE_ATTEMPTS:"""},
    # -- the exit rule -----------------------------------------------------------------------------------------
    {"property": "M2-thèse", "file": XR, "what": "a close AT the level breaks the thesis",
     "old": """    return c < level if rule["side"] == "below" else c > level""",
     "new": """    return c <= level if rule["side"] == "below" else c >= level"""},
    {"property": "M2-thèse", "file": XR, "what": "a close before the fill breaks the thesis",
     "old": """        if int(fill_ms) < k["t"] + step <= int(now_ms) and beyond(rule, k["c"]):""",
     "new": """        if k["t"] + step <= int(now_ms) and beyond(rule, k["c"]):"""},
    # -- the circuit's network ---------------------------------------------------------------------------------
    {"property": "M2-réseau", "file": NET, "what": "an undeclared network is taken as Testnet",
     "old": """    if got not in NETWORKS:""", "new": """    if got not in NETWORKS and got:"""},
    {"property": "M2-réseau", "file": GOF, "what": "a GO naming another network opens the campaign",
     "old": """    if go["network"] != network.current():""", "new": """    if go["network"] not in network.NETWORKS:"""},
    {"property": "M2-réseau", "file": TR, "what": "an unreadable log on the other network reads as no trade open",
     "old": """    except (OSError, ValueError) as exc:
        raise ElsewhereUnread(""", "new": """    except (OSError, ValueError) as exc:
        return []
        raise ElsewhereUnread("""},
    {"property": "M2-réseau", "file": TR, "what": "a trade open on the other network leaves new entries open here",
     "old": """        why = self._elsewhere()
        if why:
            return self._close_campaign(why)""", "new": """        why = None
        if why:
            return self._close_campaign(why)"""},
    {"property": "M2-réseau", "file": TN, "what": "a former Momentum plan is an order on Mainnet",
     "old": """    return isinstance(proposee, dict) and proposee.get("network") == network.TESTNET == _network() \\""",
     "new": """    return isinstance(proposee, dict) and proposee.get("network") == network.TESTNET \\"""},
    {"property": "M2-réseau", "file": LAUNCH, "what": "the Mainnet transport is built without its consent",
     "old": """                    i_know_this_is_real=net == network.MAINNET,""",
     "new": """                    i_know_this_is_real=False,"""},
    {"property": "M3-partiel", "file": TR, "what": "the Target is asked above the position the executor knows",
     "old": """        held = min(held, D(str(abs(known))))""",
     "new": """        held = held"""},
    {"property": "M3-partiel", "file": TR, "what": "the stop attached to the entry stays beside the trader's own",
     "old": """        if not moved and not any(l["event"] == "entry_end" for l in t["log"]):
            return
        for c, o in self.ex.orders().items():""",
     "new": """        return
        for c, o in self.ex.orders().items():"""},
    {"property": "M3-partiel", "file": TR, "what": "the attached stop is cancelled before the entry has ended",
     "old": """        if not moved and not any(l["event"] == "entry_end" for l in t["log"]):
            return
        for c, o in self.ex.orders().items():""",
     "new": """        for c, o in self.ex.orders().items():"""},
    {"property": "M2-réseau", "file": TR, "what": "a manual trade is matched against Mainnet's price at its send",
     "old": """        on_testnet = _said() == "Testnet" and plan.get("origin") != recs.MANUAL""",
     "new": '        on_testnet = _said() == "Testnet"'},
    {"property": "M2-réseau", "file": TR, "what": "the drift alert runs on Mainnet too",
     "old": """        if _said() != "Testnet" or (t.get("ident") and self._manual(t["ident"])):
            return                                          # a manual trade's levels are Testnet's own
        main = self._mainnet_mid(t["coin"])""", "new": """        main = self._mainnet_mid(t["coin"])"""},
    {"property": "M2-réseau", "file": TR, "what": "the two networks' price match refuses every Mainnet send",
     "old": """                              divergence=SEND_DIVERGENCE if on_testnet else None,""",
     "new": """                              divergence=SEND_DIVERGENCE,"""},
    {"property": "M2-réseau", "file": f"{APP}/web_decide.py", "what": "the desk refuses every Mainnet plan",
     "old": '''            return f"{f['instrument']} is not listed on {_where()}"
        #: TESTNET'S OWN RULE (M1): on Mainnet, one price — no second price read, no match to check; a manual trade's
        #: prices are Testnet's own (Vincent's test, 2026-11-03, SOL)
        on_testnet = _said() == "Testnet" and not f.get("is_manual")
        mainnet = self._mainnet(f) if on_testnet else None
        return tn.why_no_trade(plan=f, mark=got[0], positions=[], open_orders=[],
                               undetermined=False, in_flight=[], listed=True,
                               mainnet=None if mainnet is None else mainnet[0],
                               divergence=DIVERGENCE if on_testnet else None)''',
     "new": '''            return f"{f['instrument']} is not listed on {_where()}"
        #: TESTNET'S OWN RULE (M1): on Mainnet, one price — no second price read, no match to check; a manual trade's
        #: prices are Testnet's own (Vincent's test, 2026-11-03, SOL)
        on_testnet = _said() == "Testnet" and not f.get("is_manual")
        mainnet = self._mainnet(f) if on_testnet else None
        return tn.why_no_trade(plan=f, mark=got[0], positions=[], open_orders=[],
                               undetermined=False, in_flight=[], listed=True,
                               mainnet=None if mainnet is None else mainnet[0],
                               divergence=DIVERGENCE)'''},
    # -- the proof of Close ------------------------------------------------------------------------------------
    {"property": "M2-close", "file": f"{MODULE}/hl_transport.py", "what": "the exit's mid read is not the one sent",
     "old": """                    order["coin"], buys, order["qty"], mid, _SLIPPAGE,""",
     "new": """                    order["coin"], buys, order["qty"], None, _SLIPPAGE,"""},
    {"property": "M2-close", "file": f"{MODULE}/execution.py", "what": "the journal no longer names the exit's mid",
     "old": """                             "oid": oid, "candidate": self.candidate, **bound})""",
     "new": """                             "oid": oid, "candidate": self.candidate})"""},
    # -- the second measure (2026-10-19): the decisions the first left unmutated ------------------------------
    {"property": "M2-protection", "file": SZ, "what": "a short's stop is rounded to the side that protects less",
     "old": """    return representable_price(float(level), side=BUY if short else SELL, sz_decimals=sz_decimals,""",
     "new": """    return representable_price(float(level), side=SELL if short else BUY, sz_decimals=sz_decimals,"""},
    {"property": "M2-protection", "file": SZ, "what": "the Target sells half the position",
     "old": """    share = floor_size(D(filled) * TARGET_SHARE, sz_decimals)""",
     "new": """    share = floor_size(D(filled) * TARGET_SHARE / 2, sz_decimals)"""},
    {"property": "M2-taille", "file": SZ, "what": "a short's sealed quantity cap is taken at its stop",
     "old": """    basis = D(plan["entry_window"]["max_price"]) if is_short(plan) else D(plan["initial_stop"])""",
     "new": """    basis = D(plan["initial_stop"])"""},
    {"property": "M2-taille", "file": QT, "what": "a size above the sealed fiche's quantity is quoted",
     "old": """    if sealed_qty is None or D(str(size)) <= D(str(sealed_qty)):""", "new": """    if True:"""},
    #: MODIFY AN ORDER ON THE BOOK, THE TRADER (manual trade mandate §0decies, lot B2)
    {"property": "M2-modify", "file": TR, "what": "an order filled in part is modified",
     "old": """        if entry["filled"] > _EPS or any(f.get("oid") in self._oids(entry) for f in self._fills()):""",
     "new": """        if False:"""},
    {"property": "M2-modify", "file": TR, "what": "a size not the Profile's at the new prices is sent",
     "old": """        if D(str(size)) != D(str(r.get("quantity"))):""", "new": """        if False:"""},
    #: « a change sent is sent again » is not listed: EQUIVALENT since every request noted sent gets its terminal
    #: answer at settling (`_modify_settle`, « not sent » included) and a modify awaiting its answer leaves the coin
    #: undetermined, which the trader never passes — the guard kept, as depth; its outcome tested by the two cases
    {"property": "M2-modify", "file": TR, "what": "a leg refused leaves the other one changed, said gone back",
     "old": """        if restored:""", "new": """        if True:"""},
    {"property": "M2-modify", "file": TR, "what": "a change that cannot go back leaves the entry without its stop",
     "old": """        end(f"the {which} could not follow the change and the order could not go back", now=True)""",
     "new": """        pass"""},
    {"property": "M2-modify", "file": TR, "what": "an order ended by a change is cancelled once, never again",
     "old": """                t["log"].append(self._note("entry_cancel", intention_id=ident, why=why))
            if now:""", "new": """                pass
            if now:"""},
    {"property": "M2-modify", "file": TR, "what": "a stop beyond the liquidation at the order's leverage is sent",
     "old": """        if held is None or allowed is None or held > allowed:""", "new": """        if False:"""},
    {"property": "M2-modify", "file": TR, "what": "a fill during the change leaves the new size resting on top",
     "old": """        if (parent_ok or child_ok) and any(f.get("oid") in oids for f in self._fills()):""",
     "new": """        if False:"""},
    {"property": "M2-modify", "file": TR, "what": "what filled during a change is left a cycle without its stop",
     "old": """                if t.pop("modify_filled", False):
                    return """, "new": """                if t.pop("modify_filled", False):
                    pass
                if False:
                    return """},
    {"property": "M2-modify", "file": f"{MODULE}/hl_transport.py", "what": "a change is signed without its expiry",
     "old": """            expire(int(time.time() * 1000) + MODIFY_WINDOW_MS)""", "new": """            expire(None)"""},
    #: MODIFY AN ORDER ON THE BOOK (manual trade mandate §0decies, lot B1)
    {"property": "M2-modify", "file": f"{MODULE}/execution.py", "what": "an accepted modify without a readable oid is an identity",
     "old": """            if outcome == ACCEPTED and oid is not None:""", "new": """            if outcome == ACCEPTED:"""},
    {"property": "M2-modify", "file": f"{MODULE}/execution.py", "what": "a modified order's fills count on its current oid only",
     "old": """            oids = set(order["oids"]) | ({oid} if oid is not None else set())""",
     "new": """            oids = {oid} if oid is not None else set()"""},
    {"property": "M2-modify", "file": f"{MODULE}/execution.py", "what": "a modify goes out on an undetermined coin",
     "old": """            if order["coin"] in state["undetermined_coins"]:
                raise ExecutionRefusal(
                    f"{order['coin']} est INDÉTERMINÉ — rien ne se modifie sur une incertitude")""",
     "new": """            if False:
                raise ExecutionRefusal(
                    f"{order['coin']} est INDÉTERMINÉ — rien ne se modifie sur une incertitude")"""},
    {"property": "M2-modify", "file": f"{MODULE}/execution.py", "what": "a new oid is taken without a modify asked",
     "old": """                and oid != order["oid"] and order.get("modifying") is None:""",
     "new": """                and oid != order["oid"] and False:"""},
    {"property": "M2-modify", "file": f"{MODULE}/execution.py", "what": "a second modify goes out before the first is answered",
     "old": """            if order["modifying"] is not None:
                raise ExecutionRefusal(f"{cloid} : une modification attend déjà sa réponse")""",
     "new": """            if False:
                raise ExecutionRefusal(f"{cloid} : une modification attend déjà sa réponse")"""},
    {"property": "M2-modify", "file": f"{MODULE}/execution.py", "what": "a modify without an answer leaves the coin determined",
     "old": """                self.journal.append({"event": "undetermined", "cloid": r["cloid"], "coin": r["coin"],
                                     "why": "modification sans réponse", "candidate": self.candidate})""",
     "new": """                pass"""},
    {"property": "M2-modify", "file": f"{MODULE}/hl_transport.py", "what": "a modify answer with fewer statuses is read",
     "old": """        if not isinstance(statuses, list) or len(statuses) != len(requests):""",
     "new": """        if not isinstance(statuses, list):"""},
    {"property": "M2-gestes", "file": f"{MODULE}/execution.py", "what": "a reduce sells the whole position",
     "old": """        qty = float((Decimal(str(abs(net))) * Decimal(str(fraction))).quantize(step, rounding=ROUND_FLOOR))""",
     "new": """        qty = float((Decimal(str(abs(net))) * Decimal("1")).quantize(step, rounding=ROUND_FLOOR))"""},
    {"property": "M2-gestes", "file": f"{APP}/web_decide.py", "what": "a gesture confirmed long after its figures is sent",
     "old": """            if first is None or now - first[0] > CLOSE_CONFIRM_S:""", "new": """            if first is None:"""},
    {"property": "M2-gestes", "file": f"{APP}/web_decide.py", "what": "a close confirmed long after its first press is sent",
     "old": """            if first is None or now - first > CLOSE_CONFIRM_S:""", "new": """            if first is None:"""},
    {"property": "M2-thèse", "file": TR, "what": "the rule after the fill is never acted on",
     "old": """        if not plan or entry is None or not plan.get("exit_rule"):""", "new": """        if True:"""},
    {"property": "M2-service", "file": TR, "what": "a version out of service is sent",
     "old": """        why = admissible(self.root, plan) or recs.setup_refusal(plan)
        if why:
            return self._no_trade(prop, why, out)""",
     "new": """        why = recs.setup_refusal(plan)
        if why:
            return self._no_trade(prop, why, out)"""},
    {"property": "M2-service", "file": TR, "what": "a withdrawal the agent could make opens the campaign",
     "old": """        if issue["outcome"] != REFUSED_PERMISSION:""", "new": """        if False:"""},
    {"property": "M2-service", "file": TR, "what": "a key that is not the account's agent opens the campaign",
     "old": """        if role.get("role") != "agent" or user.lower() != self.account.lower():""", "new": """        if False:"""},
    # -- a limit's Target in R from its limit (option b of the Target comparison, Vincent 2026-10-30) ------------
    {"property": "M3-target-limite", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": "A's Target stays measured from the worst allowed entry price",
     "old": '            got["target"] = composer.at_limit(got["direction"], order["price"], got["stop"], got["target"], sizes[coin])',
     "new": '            pass'},
    {"property": "M3-target-limite", "file": 'src/openinterests/ideas/strategies/engine.py',
     "what": "C's Target stays measured from the worst allowed entry price",
     "old": '        got["target"] = composer.at_limit(got["direction"], got["order"]["price"], got["stop"], got["target"], sz)',
     "new": '        pass'},
    {"property": "M3-target-limite", "file": 'src/openinterests/ideas/strategies/composer.py',
     "what": "a limit's Target is not re-measured from its limit",
     "old": '    return dict(target, price=str(r_target(long, px, stop, m.group(1), plans.price_step(px, sz))))',
     "new": '    return target'},
    {"property": "M3-target-limite", "file": 'src/openinterests/ideas/strategies/composer.py',
     "what": "a Short's limit Target is measured as a Long's",
     "old": '    long = direction != "short"',
     "new": '    long = True'},
    {"property": "M3-target-limite", "file": 'src/openinterests/ideas/strategies/composer.py',
     "what": "a Short's Target in R lies on the stop's side",
     "old": '    return (base + r * (base - stop) if long else base - r * (stop - base)).quantize(step)',
     "new": '    return (base + r * (base - stop) if long else base + r * (stop - base)).quantize(step)'},
    {"property": "M3-target-limite", "file": 'src/openinterests/ideas/strategies/composer.py',
     "what": "a limit not beyond its stop gets a Target in R from it",
     "old": '    if (px <= stop) if long else (px >= stop):\n        return target',
     "new": '    if False:\n        return target'},
    # -- the manual trade's contract (manual trade process mandate, lot 1; ratified by Vincent 2026-11-01) ---------
    {"property": "M-manuel", "file": PF, "what": "a manual trade without a max loss nor a risk typed is sized on a default",
     "old": '        return None, NO_RISK\n    else:',
     "new": '        usd, b = D("100"), {"source": "max", "basis": "max $100"}\n    else:'},
    {"property": "M-manuel", "file": PF, "what": "a manual trade without a trading capital is capped on a default one",
     "old": '    allocated = D(str(p["allocated_usd"])) if p else None',
     "new": '    allocated = D(str(p["allocated_usd"])) if p else D("10000")'},
    {"property": "M-manuel", "file": SZ, "what": "a manual trade without a trading capital seals no quantity",
     "old": '        return got if got is not None else D(0)',
     "new": '        return D(10 ** 9)'},
    {"property": "M-manuel", "file": MG, "what": "a leverage chosen whose liquidation comes before the stop is sent",
     "old": '        if lev is None or chosen > lev:',
     "new": '        if lev is None:'},
    {"property": "M-manuel", "file": 'src/openinterests/orders/quotes.py',
     "what": "the quote ignores the leverage chosen for the trade",
     "old": '                     at_most=plan.get("forced_leverage"))',
     "new": '                     at_most=None)'},
    {"property": "M-manuel", "file": TR, "what": "the send ignores the leverage chosen for the trade",
     "old": '                                at_most=plan.get("forced_leverage"))',
     "new": '                                at_most=None)'},
    {"property": "M-manuel", "file": PF, "what": "a strategy's fraction sizes a manual trade",
     "old": '    b, why = (manual_budget(root, plan.get("forced_risk_usd")) if manual else budget(root, fraction_of(plan)))',
     "new": '    b, why = budget(root, fraction_of(plan) or D("0.01"))'},
    {"property": "M-manuel", "file": TR, "what": "a manual trade is sent after it was cancelled",
     "old": '        return None if ours and not recs.revoked(root, rid) else MANUAL_CANCELLED',
     "new": '        return None if ours else MANUAL_CANCELLED'},
    {"property": "M-manuel", "file": TR, "what": "a manual order resting is cancelled by the versions' rule",
     "old": '        why = admissible(self.root, plan) or recs.setup_refusal(plan)\n        if why:\n            return why\n        #: SEALED, OR AS LAST MODIFIED',
     "new": '        why = activations.not_in_service(self.root, strategy_of(plan)) or recs.setup_refusal(plan)\n        if why:\n            return why\n        #: SEALED, OR AS LAST MODIFIED'},
    {"property": "M-manuel", "file": 'src/openinterests/orders/manual.py',
     "what": "a manual trade carries an end of time",
     "old": '         "valid_until": _iso(recs.NO_END_MS), "valid_until_ms": recs.NO_END_MS,',
     "new": '         "valid_until": _iso(now_ms + 86_400_000), "valid_until_ms": now_ms + 86_400_000,'},
    {"property": "M-manuel", "file": 'src/openinterests/ideas/recommendations.py',
     "what": "an entry chosen moves a manual Target",
     "old": 'r["target"] if r.get("origin") == MANUAL \\\n        else dict(',
     "new": 'dict('},
    {"property": "M-manuel", "file": 'src/openinterests/orders/manual.py',
     "what": "a second manual trade is prepared on a market",
     "old": '    if live(root, coin, approval_dir) is not None:',
     "new": '    if False:'},
    {"property": "M-manuel", "file": f"{APP}/pages.py", "what": "a manual trade never filled is « Not taken »",
     "old": '        if fill is None and manual.is_manual(r):\n            continue',
     "new": '        if False:\n            continue'},
    {"property": "M-manuel", "file": f"{APP}/trades.py", "what": "a manual trade is named with a strategy's version",
     "old": '    if f.get("origin") == "manual":                     # a manual trade: no strategy, no version (§1.6)\n        return None',
     "new": '    if False:\n        return None'},
    {"property": "M-manuel", "file": 'src/openinterests/orders/manual.py',
     "what": "a manual trade closed keeps its market taken",
     "old": '        return bool(tries) and any(',
     "new": '        return False and any('},
    # -- the automatic key level (Vincent, 2026-10-27; Playbook v15, option B) ------------------------------------
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/engine.py', 'what': "a fresh crossing's immediate entry drops the strategy's limit",
     'old': '    if order is not None and order["price"] == "breakout_level" and arming.keyed(d):',
     'new': '    if False:'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/engine.py', 'what': 'the limit after a fresh crossing is not on the level crossed',
     'old': '        return {"kind": "limit", "price": format(k["level"].normalize(), "f"),',
     'new': '        return {"kind": "limit", "price": record["entry"]["reference_price"],'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/arming.py', 'what': 'several references crossed at one close: the nearest retained, not the farthest',
     'old': '        far = (max if long else min)(x[0] for x in hit)',
     'new': '        far = (min if long else max)(x[0] for x in hit)'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/arming.py', 'what': 'equal prices named by the shortest period',
     'old': '        pick, was = max([x for x in hit if x[0] == far], key=lambda x: rank[x[1]]), True',
     'new': '        pick, was = min([x for x in hit if x[0] == far], key=lambda x: rank[x[1]]), True'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/arming.py', 'what': 'the farthest reference ahead retained, not the nearest',
     'old': '        near = (min if long else max)(x[0] for x in ahead)',
     'new': '        near = (max if long else min)(x[0] for x in ahead)'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/arming.py', 'what': 'a new wait retains a level the price is already beyond',
     'old': '                          crossed=bool(a) and a.get("state") == ENTRY)',
     'new': '                          crossed=True)'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/arming.py', 'what': "the crossing at the setup's confirmation close is ignored",
     'old': '        if entry_ms < confirmed_ms or (entry_ms == confirmed_ms and not any(is_key(c) for c in doc["selection"]["criteria"]',
     'new': '        if entry_ms <= confirmed_ms or (entry_ms == confirmed_ms and not any(is_key(c) for c in doc["selection"]["criteria"]'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/arming.py', 'what': 'the key level is judged as a named period level',
     'old': '    if level is None and is_key(c):',
     'new': '    if False and is_key(c):'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/levels.py', 'what': 'a period the history does not reach is chosen as if known',
     'old': '            elif first is None or first > a:',
     'new': '            elif first is None:'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/levels.py', 'what': "a missing Daily candle in a reference's window is skipped",
     'old': '            elif hole(a, b) is not None:',
     'new': '            elif False:'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/levels.py', 'what': "an Open's first day is not checked",
     'old': '            a, b = (start, start + DAY) if el == "open" else (prev_start, start)',
     'new': '            a, b = (prev_start, start)'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/levels.py', 'what': "a period opened today has its Open without the day's first 4h candle",
     'old': '                if today not in fours:',
     'new': '                if False:'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/ideas/strategies/levels.py', 'what': 'a previous 4H not served is read from an older one',
     'old': '            if len(f) < 2 or f[-2]["t"] != last["t"] - H4:',
     'new': '            if len(f) < 2:'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/app/trade_view.py', 'what': "the limit's key level is not named on its page and card",
     'old': '    return f" · {level[\'words\']}" if level.get("words") else ""',
     'new': '    return ""'},
    {'property': 'M3-niveau-clé', 'file': 'src/openinterests/notify/recommendations.py', 'what': 'the order approved does not seal the key level its limit is on',
     'old': '    return f" on the {level[\'words\']}" if level.get("words") else ""',
     'new': '    return ""'},
    # -- MAINNET TRADING ONLY ON VINCENT'S GO, FOR THE CODE INSTALLED (2026-11-22: « Le code doit vérifier la version
    # réellement installée et ne pas pouvoir modifier sa propre autorisation ») -----------------------------------------
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a GO for another commit opens trading",
     'old': '    if go.get("commit") != commit:', 'new': '    if False:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a GO for another name served opens trading",
     'old': '    if go.get("origin") != origin:', 'new': '    if False:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a GO past its window opens trading",
     'old': '    if not start <= now_s < end:', 'new': '    if False:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a GO the service could rewrite counts",
     'old': '    if os.access(path, os.W_OK):\n        raise NotAuthorized(f"{what} writable by this service: {path}")',
     'new': '    if False:\n        raise NotAuthorized(f"{what} writable by this service: {path}")'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a GO not root's counts",
     'old': '    if st.st_uid != owner:', 'new': '    if False:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a trial GO names no account and still opens trading",
     'old': '            raise NotAuthorized("a trial GO names its accounts (0x addresses), at least one")',
     'new': '            pass'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a release file changed is not seen",
     'old': '        if blob_of(root / rel) != want:', 'new': '        if False:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a release file rewritten in place while read keeps a blob id",
     'old': '    return h.hexdigest() if got == size and same else None', 'new': '    return h.hexdigest() if got == size else None'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a release file whose length or path changed while read keeps a blob id",
     'old': '    return h.hexdigest() if got == size and same else None', 'new': '    return h.hexdigest() if same or True else None'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a release file read by parts is hashed without its last part",
     'old': '            h.update(view[:n])', 'new': '            h.update(view[:n]) if got == 0 else None'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a module added to the release is not seen",
     'old': '    if present != set(files):', 'new': '    if not set(files) <= present:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "a trial lets an account it does not name enable trading or enter",
     'old': '        if go["accounts"] is not None and account.lower() not in go["accounts"]:',
     'new': '        if False:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "no GO in force still lets an entry through",
     'old': '            _log.info("orders %s: trading not open (%s)", account[:10], exc)\n            return "Trading is not open."',
     'new': '            _log.info("orders %s: trading not open (%s)", account[:10], exc)\n            return None'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "« Enable trading » is not asked to the GO",
     'old': '        entering = path in (APPROVAL_PATH, REGISTER_PATH) or (path == APPROVE_PATH and not self._disabling(body)) or (',
     'new': '        entering = path in () or ('},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "« Disable trading » refused by the GO like an enabling",
     'old': '        return bool(kept and kept.get("off"))', 'new': '        return False'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a GO with a misspelt field read without it",
     'old': '    if unknown:\n', 'new': '    if False:\n'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a null bound read as no bound",
     'old': '    if "max_order_usd" in go and go["max_order_usd"] is None:', 'new': '    if False:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "the trial's bound on an entry is not applied",
     'old': '            if bound is not None:\n                caps.append(D(bound))', 'new': '            if False:\n                caps.append(D(bound))'},
    #: NOT A COPY OF THE LAST ASK (`_go_last`, « the GO not asked again last »), as the campaign of 2026-11-25 had it:
    #: this first ask refuses before Hyperliquid is read — tests/test_mainnet_go_relay.py tells the two apart
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "the GO asked only after Hyperliquid is read: an entry it no longer allows spends reads",
     'old': '        why = self._exposure_refused(p, seq)\n        if why:', 'new': '        why = None\n        if why:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "the GO's bound is not asked again at the entry's step",
     'old': '        if cap is not None and value > cap:\n            return f"Above ${cap} an order"\n        return None',
     'new': '        return None'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "« Modify order » is not asked to the GO",
     'old': '            path == PREPARE_PATH and (body or {}).get("gesture") in ("enter", "modify"))',
     'new': '            path == PREPARE_PATH and (body or {}).get("gesture") in ("enter",))'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a link out of the release is not seen",
     'old': '            if not _INTERPRETER.fullmatch(rel):\n                raise NotAuthorized(f"a link in the release: {rel}")',
     'new': '            if False:\n                raise NotAuthorized(f"a link in the release: {rel}")'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a link into the release's data, out of its checked trees, is not seen",
     'old': '                raise NotAuthorized(f"a link in the release out of its checked trees: {rel}")',
     'new': '                continue'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a bytecode cache in the release is not seen",
     'old': '        if "__pycache__" in Path(rel).parts or rel.endswith((".pyc", ".pyo")):',
     'new': '        if False:'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a file of the release the service can write is not seen",
     'old': '        _guarded(root / rel, owner, "the release")', 'new': '        pass'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/mainnet_go.py', 'what': "a folder above the release the service can write is not seen",
     'old': '        _guarded(above, owner, "a folder above the release")', 'new': '        pass'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "OI_TRADING=mainnet starts on a release not proven",
     'old': '            mainnet_go.started(env)\n', 'new': '            pass\n'},
    {'property': 'GO-Mainnet', 'file': 'src/openinterests/orders/relay.py', 'what': "the trading service starts on a release not proven",
     'old': '                    first = mainnet_go.started(root=release)\n',
     'new': '                    first = {"commit": "0" * 40, "origin": ""}\n'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/relay.py', 'what': "an entry's press reserves nothing: its later steps refused « Busy » after its stop is placed",
     'old': 'rid = self.budget.reservation(r0, patient=patient, account=account if patient else None)', 'new': 'rid = None and self.budget.reservation(r0, patient=patient, account=account if patient else None)'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/relay.py', 'what': "an entry's reservation never given back when its sequence ends",
     'old': '        if rid and not (new and new.get("rsv") == rid and self._reserving(new)):\n            self.budget.release(rid)', 'new': '        if rid and not (new and new.get("rsv") == rid and self._reserving(new)):\n            pass'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/budget.py', 'what': "draws past the reservation read for free past the entries' line",
     'old': 'wait = self.pacer.draw(rid, w, pool=COMPLETION, minute=self.minute)', 'new': 'wait = self.pacer.draw(rid, w)'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/budget.py', 'what': 'a read-back drawn past the reservation is refused « Busy »',
     'old': '            if urgent or _BACKS.get():', 'new': '            if urgent:'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/relay.py', 'what': 'an account mode its browser gave is kept for its gestures',
     'old': '        if ours:\n            with self._lock:\n                self._modes[account]', 'new': '        if True:\n            with self._lock:\n                self._modes[account]'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/market/candles.py', 'what': 'a press waiting for room lets the pass and the pages take it back',
     'old': '        if sum(s[1] for s in spends) + w + queue[head][0] <= ENTRIES_LINE:', 'new': '        if True:'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/relay.py', 'what': "the rest of an entry never priced on its press's reads: no top-up (rule 2)",
     'old': '                self.budget.top_up(rsv, need)', 'new': '                pass'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/budget.py', 'what': 'a draw past its reservation waits for room, then reads (rule 1, T4)',
     'old': '            if wait is not None:\n                import logging', 'new': '            if wait is not None:\n                self.sleep(1.0)\n                wait = self.pacer.draw(rid, w, pool=COMPLETION, minute=self.minute)\n            if wait is not None:\n                import logging'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/relay.py', 'what': 'the GO not asked again last, before the post (rule 5)',
     'old': '        if not why:\n            why = self._go_last(p, seq)[0]', 'new': '        if not why:\n            why = ""'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/budget.py', 'what': "an entry's read holds nothing for its answer's rows: drawn unrestricted past the line",
     'old': '            held = [0 if back else most(b) for b in bodies]', 'new': '            held = [0 for b in bodies]'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/orders/budget.py', 'what': "an entry's draw that cannot be written taken for admitted",
     'old': '                raise Busy(1) from exc', 'new': '                return at'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/market/candles.py', 'what': "a corrupt shared minute read as an empty one: admitted, written over",
     'old': '        except (ValueError, TypeError) as exc:              # UnicodeDecodeError among them\n            raise Unreadable(f"{self.window}: {exc}") from exc', 'new': '        except (ValueError, TypeError) as exc:              # UnicodeDecodeError among them\n            return []'},
    {'property': 'Entry-reservation', 'file': 'src/openinterests/market/candles.py', 'what': "a spend with NaN, an infinite or a missing weight read as a spend",
     'old': '            if not isinstance(got, list) or not all(_spend_ok(s, now) for s in got):', 'new': '            if not isinstance(got, list):'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/relay.py', 'what': "a noop's refusal taken for its nonce spent: an exit decided before its action can no longer land",
     'old': '        spent = noop_spent(answer, p["nonce"])', 'new': '        spent = isinstance(answer, dict)'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/relay.py', 'what': "a noop refused as « duplicate nonce » of ANOTHER nonce taken for its own spent (H4, the words observed on Testnet 2026-11-24)",
     'old': '    return bool(used and int(used.group(1)) == int(nonce)) or said == NOOP_EXPIRED', 'new': '    return bool(used) or said == NOOP_EXPIRED'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/relay.py', 'what': "Hyperliquid's observed words matched within a longer text: a refusal for another reason taken for its nonce spent",
     'old': '    used = NOOP_USED.fullmatch(said)', 'new': '    used = NOOP_USED.search(said)'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/relay.py', 'what': "a noop offered to an agent other than the one that signed the step: another key's nonce spent",
     'old': '                or not mine or mine.get("address") != signed.get("agent")\n', 'new': '                or not mine\n'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/relay.py', 'what': "a noop offered while this process's relay may still send the step: the user's own exit cancelled",
     'old': '                and bool(signed.get("unsure") or signed.get("boot") != self._boot))', 'new': '                and True)'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/relay.py', 'what': "an entry's step settled by a noop",
     'old': '        if (not seq.get("sent") or self._entering(seq) or signed.get("prep") != seq.get("prep") or n >= SETTLE_MAX', 'new': '        if (not seq.get("sent") or signed.get("prep") != seq.get("prep") or n >= SETTLE_MAX'},
    # -- the exits under 5 s (journey of 2026-11-24, tests/test_exit_latency.py) --
    {'property': 'Exit-latency', 'file': 'src/openinterests/app/web_decide.py', 'what': "a pause longer than the wait checked only after the priming: admission and reads spent before Busy (Codex, 28f3b332)",
     'old': '            if desk.__dict__.get("_next_render", 0.0) - _duty_clock() >= left():\n                return 200, _kept_page(desk, key)\n            if not _PAGE_ADMITTED', 'new': '            if not _PAGE_ADMITTED'},
    {'property': 'Exit-latency', 'file': 'src/openinterests/app/web_decide.py', 'what': "the duty ceiling off: renders back to back, the exits' GIL convoy",
     'old': '                                desk.__dict__["_next_render"] = ended + (ended - began) * PAGE_PAUSE', 'new': '                                desk.__dict__["_next_render"] = ended'},
    {'property': 'Exit-latency', 'file': 'src/openinterests/app/web_decide.py', 'what': "a slow render's pause capped: renders past a quarter of the time when the machine is slow (review of e8a8a077)",
     'old': '                                desk.__dict__["_next_render"] = ended + (ended - began) * PAGE_PAUSE', 'new': '                                desk.__dict__["_next_render"] = ended + min((ended - began) * PAGE_PAUSE, 3.0)'},
    {'property': 'Exit-latency', 'file': 'src/openinterests/orders/relay.py', 'what': "a step's check at its fetch served by a read-back made before the account's last send",
     'old': '        if back and back[1] == self._sends.get(p["account"], 0) and self._ms() - back[0] <= KEPT_MS \\', 'new': '        if back and self._ms() - back[0] <= KEPT_MS \\'},
    {'property': 'Exit-latency', 'file': 'src/openinterests/orders/relay.py', 'what': "a step's check at its fetch served by a read-back of any age",
     'old': '        if back and back[1] == self._sends.get(p["account"], 0) and self._ms() - back[0] <= KEPT_MS \\', 'new': '        if back and back[1] == self._sends.get(p["account"], 0) \\'},
    {'property': 'Exit-latency', 'file': 'src/openinterests/orders/relay.py', 'what': "a close's orders read even when its Ioc did not fill whole: a weighted read more on every hard close",
     'old': '                step == S.CLOSE and whole or step == S.REST and kind != "close" or step == S.PROTECT', 'new': '                step == S.CLOSE or step == S.REST and kind != "close" or step == S.PROTECT'},
    {'property': 'Exit-latency', 'file': 'src/openinterests/app/web_decide.py', 'what': "the view after a gesture primes the market: its own server work before « Closed »",
     'old': '                    if not after:\n                        desk.prime_display(coin)', 'new': '                    if True:\n                        desk.prime_display(coin)'},
    {'property': 'Exit-latency', 'file': 'src/openinterests/execution/l4/service.py', 'what': "an account's own state served from the display's kept read at any age after a gesture",
     'old': '        if got is not None and now_ms - got[0] > fresh and not (_KEPT_ANY_AGE.get() and not (\n                isinstance(body, dict) and body.get("user"))):', 'new': '        if got is not None and now_ms - got[0] > fresh and not _KEPT_ANY_AGE.get():'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/relay.py', 'what': "a step's noops unbounded",
     'old': 'signed.get("prep") != seq.get("prep") or n >= SETTLE_MAX', 'new': 'signed.get("prep") != seq.get("prep") or n >= 99'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/relay.py', 'what': 'a step landed before a restart not read by its cloid: its expiry waited for',
     'old': '            return self._landed(account, seq["step"], signed.get("action") or {})', 'new': '            return False'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/relay.py', 'what': "a noop's ok kept on disk never decides the next ask: its expiry waited for",
     'old': '            spent = self._spent(seq)', 'new': '            spent = False'},
    {'property': 'Exit-settle', 'file': 'src/openinterests/orders/state.py', 'what': "a late noop ok marks the step's retry: the unsent retry decided",
     'old': '            if (not seq or seq.get("id") != seq_id or not seq.get("sent") or seq.get("prep") != prep\n', 'new': '            if (not seq or seq.get("id") != seq_id\n'},
    # -- framing 67: the entries' line in three bounded compartments (`tests/test_entry_budget_compartments.py`) --
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "the background's ceiling raised: sized without the early reconfirmation, it no longer fits beside it",
     'old': 'BACKGROUND_SHARE = {"mainnet": (_ceiling("mainnet"), _ceiling("mainnet")),', 'new': 'BACKGROUND_SHARE = {"mainnet": (_ceiling("mainnet", early=False), _ceiling("mainnet", early=False)),'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "the journey sized without its margin: the line closes at its edge",
     'old': 'LINE_MARGIN = 0.15', 'new': 'LINE_MARGIN = 0.0'},
    # -- Mainnet: protected positions on several builders' markets (Vincent, 2026-11-24; tests/test_entry_budget_hip3.py) --
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/relay.py', 'what': "an entry short at its top-up « Busy »: positions on other dexes, its checks' room never waited for",
     'old': '                seq = dict({k: v for k, v in seq.items() if k != "rsv"}, spread=need, until=now + LIFE_MS)', 'new': '                raise'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "a ticket never lapses: a page gone holds the background and the pages back for ever",
     'old': 'and v[1] <= v[2] <= now + 1 and now - v[2] < TICKET_LIFE_S)', 'new': 'and v[1] <= v[2] <= now + 1)'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "a ticket past the line or asked in the future taken as read: a permanent head",
     'old': '                    and type(v[0]) is int and 0 < v[0] <= ENTRIES_LINE', 'new': '                    and True'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "a new gesture of the account loses its rank: behind every later account",
     'old': "queue[account] = [int(w), mine[1] if mine else max([now] + [v[1] + 1e-6 for v in queue.values()]), now]", 'new': 'queue[account] = [int(w), now, now]'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/relay.py', 'what': "two requests of one press together: the loser gives the winner's reservation back",
     'old': '                if reserving and account in self._pressing:', 'new': '                if False:'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/relay.py', 'what': "two requests of a spread entry together: the loser of own.put gives the winner's reservation back",
     'old': '                return None, (200, {"wait": 1000}, [])\n            self._pressing.add(account)', 'new': '                pass\n            self._pressing.add(account)'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/relay.py', 'what': "a retry paused before the press's guard: it reuses and gives back the live entry's reservation",
     'old': '                if own.sequence() is not None or own.lone(now):', 'new': '                if False:'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "Fable's interleavings: any ticket admitted when it fits, the first waiter evicted by a later one",
     'old': '            if head == account and sum(s[1] for s in spends) + w <= ceiling:', 'new': '            if sum(s[1] for s in spends) + w <= ceiling:'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "a waiting press's ticket admitted in part: the chunk back, written beside its target",
     'old': '            return _until_room(spends, now, queue[head][0], ceiling), ()', 'new': '            spends.append([now, max(0, ceiling - sum(s[1] for s in spends)), self.who, rid])\n            return _until_room(spends, now, queue[head][0], ceiling), [{"t": now, "w": 0, "who": self.who}]'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "an exit held by the queue's head: a stop's read waits behind an entry",
     'old': '                held = None if exits or ceiling >= 1 << 62 else self._head_holds(spends, w, now)', 'new': '                held = self._head_holds(spends, w, now)'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/relay.py', 'what': "« Modify order »'s placement outside the queue: « Busy » at its press (journey of 2026-11-24)",
     'old': 'patient = (gesture == "enter" or changing) and isinstance(gid, str) and bool(gid)', 'new': 'patient = gesture == "enter" and isinstance(gid, str) and bool(gid)'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/relay.py', 'what': "an exit told to wait behind a press of its account waiting for room",
     'old': '            reserving = gesture == "enter" or changing', 'new': '            reserving = True'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/relay.py', 'what': "« Modify order » short at its top-up « Busy » though the line holds it",
     'old': '                if change and total <= self.budget.minute - self.budget.reserve:', 'new': '                if False:'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "the pass never stands aside for a capture: the capture killed at its deadline, none written",
     'old': '                if self.who in BACKGROUND and self.who != "capture" and capturing(self.folder, now):', 'new': '                if False:'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "a capture's marker never expiring: a killed capture holds the pass for ever",
     'old': '    return math.isfinite(at) and 0 <= now - at < CAPTURE_S', 'new': '    return math.isfinite(at) and 0 <= now - at'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/relay.py', 'what': "a spread entry written without its life: a concurrent prepare undoes it",
     'old': 'new = dict({k: v for k, v in seq.items() if k != "spread"}, rsv=rid, until=self._ms() + LIFE_MS,', 'new': 'new = dict({k: v for k, v in seq.items() if k not in ("spread", "until")}, rsv=rid,'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "the background in a burst again: 06:39's 35 s",
     'old': '        return max(late, 0.05) if late > 0 else None', 'new': '        return None'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/relay.py', 'what': "a press never patient: the first entry of 06:39 « Busy » beside the pass and its own page",
     'old': 'patient = (gesture == "enter" or changing) and isinstance(gid, str) and bool(gid)', 'new': 'patient = False'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "the capture and the editor out of the background's ceiling: they read in no share again",
     'old': 'BACKGROUND = frozenset(("markets-facts", "capture", "strategy-editor", "follow", "strategies", "hypotheses", "series"))', 'new': 'BACKGROUND = frozenset(("markets-facts", "follow", "strategies", "hypotheses", "series"))'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/app/web_decide.py', 'what': "a visitor's page reads outside the warm prices' class: the signed sessions' room taken",
     'old': '            with budget.warming() if who is None and path in PAGE_ROUTES else nullcontext():', 'new': '            with nullcontext():'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/orders/budget.py', 'what': "the signed sessions' room back at 60: a cold ticket never drawn at its first answer",
     'old': 'VIEW_ROOM = 110', 'new': 'VIEW_ROOM = 60'},
    {'property': 'Entry-budget', 'file': 'src/openinterests/market/candles.py', 'what': "a presence file unreadable read as no signed asset page open: the background at its level at rest",
     'old': '    except (OSError, ValueError):                       # UnicodeDecodeError among them\n        return True\n    try:\n        at = float(raw)\n    except ValueError:\n        return True',
     'new': '    except (OSError, ValueError):                       # UnicodeDecodeError among them\n        return False\n    try:\n        at = float(raw)\n    except ValueError:\n        return False'},
    # -- framing 68: Markets' candle tails served from the collector (`tests/test_markets_ws_serve.py`, switches on) --
    {'property': 'Markets-room', 'file': 'scripts/machine/markets_facts.py', 'what': "the trade ideas' size decimals read unguarded: several slow requests past the unit's limit",
     'old': '    return _capture_read(post=guarded(lambda body: post_json(body), due), sizes=True, pacer=pacer).get("sizes") or {}', 'new': '    return _capture_read(post=lambda body: post_json(body), sizes=True, pacer=pacer).get("sizes") or {}'},
    {'property': 'Markets-room', 'file': 'src/openinterests/market/markets_facts.py', 'what': "an interruption in the trade ideas' callback unhandled: the pass ended before its publication",
     'old': '        try:\n            on_valued(coin, r, got, t)\n        except Interrupted:', 'new': '        try:\n            on_valued(coin, r, got, t)\n        except ZeroDivisionError:'},
    {'property': 'Markets-room', 'file': 'scripts/machine/markets_facts.py', 'what': "another source's requests unguarded: five of 25 s past the unit's limit",
     'old': '    get = guarded(lambda *a, **k: http.get_json(*a, **k), lambda: due(SOURCE_READ_S))', 'new': '    get = lambda *a, **k: http.get_json(*a, **k)  # noqa: E731'},
    {'property': 'Markets-room', 'file': 'src/openinterests/market/markets_facts.py', 'what': "the pass's interruption an Exception: absorbed by a source reader's generic handler",
     'old': 'class Interrupted(BaseException):', 'new': 'class Interrupted(Exception):'},
    {'property': 'Markets-room', 'file': 'src/openinterests/market/candles.py', 'what': "a capture's marker never removed as it ends: the background held CAPTURE_S more after each capture",
     'old': '                        path.unlink()', 'new': '                        pass'},
    {'property': 'Markets-room', 'file': 'src/openinterests/market/candles.py', 'what': 'a capture removing the marker another capture wrote: the background freed under a living capture',
     'old': '                    if path.read_text() == self.marked:', 'new': '                    if True:'},
    {'property': 'Markets-room', 'file': 'scripts/machine/momentum_capture.py', 'what': "the capture's script never removing its marker: its life alone ends it",
     'old': '            pacer.end_capture()', 'new': '            pass'},
    {'property': 'Markets-room', 'file': 'scripts/machine/markets_facts.py', 'what': "the pass's waits unbounded: a last market behind a capture at 61 a minute killed past the unit's limit",
     'old': '        due(seconds + READ_S)\n        sleep(seconds)', 'new': '        sleep(seconds)'},
    {'property': 'Markets-room', 'file': 'scripts/machine/markets_facts.py', 'what': "an outbound read of the pass started past its last read's time: the unit killed before publication",
     'old': '        due()\n        return fn(*a, **k)', 'new': '        return fn(*a, **k)'},
    {'property': 'Markets-day-close', 'file': 'src/openinterests/market/markets_facts.py', 'what': "the day's first pass valued at each market's own instant again: its 1h tail read twice across the full hour",
     'old': '            r, perps = reading(root, coin, now_ms=now_ms if at_start else t, read=read, daily_read=daily_read,', 'new': '            r, perps = reading(root, coin, now_ms=t, read=read, daily_read=daily_read,'},
    {'property': 'Markets-day-close', 'file': 'src/openinterests/market/markets_facts.py', 'what': "every pass whose daily step read a market valued at its start: a market lacking the day at every pass freezes them all",
     'old': '    at_start = bool(early) and first_of_day', 'new': '    at_start = bool(early)'},
    {'property': 'Markets-day-close', 'file': 'src/openinterests/market/markets_facts.py', 'what': "the day's first pass valued at its start though its daily step read nothing",
     'old': '    at_start = bool(early) and first_of_day', 'new': '    at_start = first_of_day'},
    {'property': 'Markets-day-close', 'file': 'src/openinterests/market/markets_facts.py', 'what': "the day's first pass judged at its start: a close past the trade ideas' window antedated into it",
     'old': '                r = dataclasses.replace(r, at_ms=t)', 'new': '                pass'},
    {'property': 'Markets-compose', 'file': 'src/openinterests/market/candles.py', 'what': 'an hour without a trade counted in a composed candle: its open the flat price before the first trade',
     'old': '    rows = [r for r in hours if r["v"]]', 'new': '    rows = list(hours)'},
    {'property': 'Markets-compose', 'file': 'src/openinterests/market/kept_candles.py', 'what': 'an hour missing from the kept series composed anyway: a candle composed short',
     'old': '            candle = None if None in them else cd.compose(them, t)', 'new': '            candle = cd.compose([x for x in them if x], t)'},
    {'property': 'Markets-compose', 'file': 'src/openinterests/market/kept_candles.py', 'what': 'the candle still open served composed as closed',
     'old': '        first, last = start // step * step, (now - step) // step * step', 'new': '        first, last = start // step * step, now // step * step'},
    {'property': 'Markets-compose', 'file': 'src/openinterests/market/kept_candles.py', 'what': 'a history composed: a read longer than a tail answered from the hours kept',
     'old': '        if not 1 <= (last - first) // step + 1 <= TAIL_CANDLES:', 'new': '        if not 1 <= (last - first) // step + 1:'},
    {'property': 'Markets-compose', 'file': 'src/openinterests/market/kept_candles.py', 'what': 'a candle the cache keeps composed again: its overlap a re-read for a volume written otherwise',
     'old': '            if t in mine:', 'new': '            if False:'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_feed.py', 'what': 'a collector suspended inside its receive revived by the queued message it returns',
     'old': '                message = self.conn.recv(1.0)\n                #: AND AGAIN ONCE THE RECEIVE RETURNS (Codex\'s review of f68e3297: suspended inside it, a queued pong\n                #: made the session alive again), before its message counts\n                if self.clock() - self.last_message > SILENT_S:\n                    raise ws.Dropped("silent")', 'new': '                message = self.conn.recv(1.0)'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_feed.py', 'what': 'a collector back from a gap in its own life revived by a queued message: its session alive again, a correction still queued',
     'old': '                if self.clock() - self.last_message > SILENT_S:\n                    raise ws.Dropped("silent")\n                self.sync()', 'new': '                self.sync()'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'an hour not held composed as if it were not there: a gap served',
     'old': '        if line is None:\n            return None, "unknown", corrected\n        corrected = corrected or (coin, h) in held.corrected', 'new': '        if line is None:\n            continue\n        corrected = corrected or (coin, h) in held.corrected'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'an hour corrected after its close served',
     'old': '        if state != "c" or corrected:', 'new': '        if state != "c":'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'an hour off its close stamp served',
     'old': '        if line[1] != h + STEP - 1:\n            return None, "stamp", corrected', 'new': '        if False:\n            return None, "stamp", corrected'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'an hour without a trade counted in a composed candle: its open the flat price before the first trade',
     'old': '        if longer and _zero(line[6]):', 'new': '        if False:'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': "an hour closed by the clock, or last updated long before its close, served: a silent feed's stale candle",
     'old': '        proven = proven and line[7] == "next" and line[8] >= h + STEP - LAST_WITHIN_MS', 'new': '        proven = True'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'a history served: a read longer than a tail answered from the collector',
     'old': '    if live is None or not 1 <= len(span) <= TAIL_CANDLES:', 'new': '    if live is None or not 1 <= len(span):'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'a candle not closed yet served',
     'old': '    return range(start_ms // step * step, _last_closed(now_ms, step) + 1, step)', 'new': '    return range(start_ms // step * step, now_ms // step * step + 1, step)'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candles.py', 'what': 'a composed candle opened by its last hour',
     'old': '    return {"t": t, "o": rows[0]["o"],', 'new': '    return {"t": t, "o": rows[-1]["o"],'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candles.py', 'what': "a composed candle's high its last hour's",
     'old': '"h": max(r["h"] for r in rows),', 'new': '"h": rows[-1]["h"],'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candles.py', 'what': "a composed candle's low its first hour's",
     'old': '"l": min(r["l"] for r in rows),', 'new': '"l": rows[0]["l"],'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candles.py', 'what': 'a composed candle closed by its first hour',
     'old': '            "c": rows[-1]["c"], "v": sum', 'new': '            "c": rows[0]["c"], "v": sum'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candles.py', 'what': "a composed candle's volume its last hour's",
     'old': '"v": sum((r["v"] for r in rows), Decimal(0))}', 'new': '"v": rows[-1]["v"]}'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': "a sampled tail different from REST's keeps its interval served",
     'old': '                if not same:\n                    self._off(interval, coin, start, now)', 'new': '                if False:\n                    self._off(interval, coin, start, now)'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'an interval switched off by a difference served again at the next pass',
     'old': '        self.serve = frozenset(iv for iv in asked if not (self.store.folder / OFF.format(iv)).exists())', 'new': '        self.serve = frozenset(asked)'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'an hour closed on a connection since lost served: a correction published during the outage missed',
     'old': '        if gens.get(coin) is None or any((held.get(coin, h) or ())[9:11] != (session, gens.get(coin))', 'new': '        if False and any((held.get(coin, h) or ())[9:11] != (session, gens.get(coin))'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'an hour held before its market was subscribed again served: a correction during the gap missed',
     'old': '(held.get(coin, h) or ())[9:11] != (session, gens.get(coin))', 'new': '(held.get(coin, h) or ())[9:10] != (session,)'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'a collector whose status is old or not alive taken for alive',
     'old': '        fresh = st.get("alive") is True and now_ms - int(st.get("at") or 0) <= LIVE_WITHIN_MS', 'new': '        fresh = True'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'a collector hung, still writing its status, taken for alive: no message for long',
     'old': '            and now_ms - int(st.get("message_at") or 0) <= LIVE_WITHIN_MS', 'new': '            and True'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': "the collector's life judged within a minute: a stalled collector served for 60 s",
     'old': 'LIVE_WITHIN_MS = 15_000', 'new': 'LIVE_WITHIN_MS = 60_000'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'a collector whose process is gone taken for alive: killed, its status still fresh',
     'old': '                or not _running(st.get("pid")):', 'new': '                or False:'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_feed.py', 'what': 'a drop published at the next status only: its session alive a moment more',
     'old': '        self.store.status(self.status())\n        self._wait(why)', 'new': '        self._wait(why)'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_feed.py', 'what': "an unsubscribed market's generation kept until its answer: its candles servable meanwhile",
     'old': '            self.tails.initialised.pop(coin, None)\n            self.tails.open.pop(coin, None)\n            self.conn.unsubscribe_from(subscription(coin))', 'new': '            self.conn.unsubscribe_from(subscription(coin))'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': "the collector's life judged on the request's cutoff: a read the pass delayed served on a status long gone",
     'old': '                served = servable(self.held, coin, interval, start, now, live=live_session(self.store.folder))', 'new': '                served = servable(self.held, coin, interval, start, now, live=live_session(self.store.folder, now))'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': "a served tail's volume compared without its bound: any gap agreed",
     'old': '        and gap(a["v"], b["v"]) <= VOLUME_GAP for a, b in zip(mine, theirs))', 'new': '        for a, b in zip(mine, theirs))'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'no trade on both sides read as a candle missing from the stream',
     'old': '        return (("ws_absent", [], None) if rest is not None and rest["v"] else ("both_absent", [], None))', 'new': '        return (("ws_absent", [], None) if rest is not None else ("both_absent", [], None))'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': "o, h, l, c compared by value: a trailing zero's difference in the caches unseen",
     'old': '    fields = [f for f in FIELDS if f != "v" and str(candle[f]) != str(rest[f])]', 'new': '    fields = [f for f in FIELDS if f != "v" and candle[f] != rest[f]]'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': "a sampled tail's o, h, l, c agreed by value: a trailing zero's difference served",
     'old': '        a["t"] == b["t"] and all(str(a[f]) == str(b[f]) for f in FIELDS if f != "v")', 'new': '        a["t"] == b["t"] and all(a[f] == b[f] for f in FIELDS if f != "v")'},
    {'property': 'Markets-tails', 'file': 'src/openinterests/market/candle_tails.py', 'what': 'a switch on for any value it is given',
     'old': '    return frozenset(iv for iv, name in SERVE_ENV.items() if env.get(name, "") == "on")', 'new': '    return frozenset(iv for iv, name in SERVE_ENV.items() if env.get(name, ""))'},
]
for _m in ORDER_PATH_MUTATIONS:
    _m["scope"] = "order_path"
MUTATIONS += ORDER_PATH_MUTATIONS



def check_anchors(repo: Path = REPO) -> list:
    """Ce qui empêche la campagne publiée de parler DE CE CODE. Vide = elle
    en parle encore.

    Deux défauts, une seule question. Une ancre qui ne s'applique plus est
    une campagne branchée sur un code disparu. Un résultat dont le résumé
    annonce des chutes que sa liste ne NOMME PAS est une campagne qui n'a
    rien su lire. Dans les deux cas le chiffre publié ne dit rien du code —
    et le second est arrivé pour de bon le 2026-09-06 : `FORCE_COLOR` dans
    le shell, chaque ligne préfixée d'un code d'échappement, le test de
    préfixe muet, et « 158 survécue(s) sur 158 » publié sans que rien ne
    proteste. Un artefact faux est pire qu'un artefact absent : il se cite.
    """
    return _unreadable_results(repo) + stale_anchors(repo)


def stale_anchors(repo: Path = REPO) -> list:
    """Les ancres qui ne s'appliquent plus au code d'aujourd'hui.

    SÉPARÉE de la relecture de l'artefact, et c'est le point : la
    régénération ne doit pas être OTAGE du fichier qu'elle remplace. Un
    artefact illisible est exactement la raison pour laquelle on relance la
    campagne ; l'y opposer laisserait le dépôt coincé avec un chiffre faux
    qu'on ne peut plus corriger.
    """
    problems = []
    cache: dict = {}
    for n, mutation in enumerate(MUTATIONS, 1):
        path = mutation["file"]
        if path not in cache:
            cache[path] = (repo / path).read_text(encoding="utf-8")
        found = cache[path].count(mutation["old"])
        if found != 1:
            problems.append(
                f"mutation {n} ({mutation['property']} — "
                f"{mutation['what']}) : ancre trouvée {found} fois dans "
                f"{path}, il en faut exactement une")
            continue
        #: UNE MUTATION QUI NE COMPILE PAS N'EST PAS UN DÉFAUT REMIS : la
        #: suite tombe à l'import et la campagne la compte « tuée » sans
        #: avoir rien jugé (deux du catalogue l'étaient, 2026-11-17).
        if path.endswith(".py"):
            try:
                compile(cache[path].replace(mutation["old"], mutation["new"], 1), path, "exec")
            except SyntaxError as exc:
                problems.append(
                    f"mutation {n} ({mutation['property']} — "
                    f"{mutation['what']}) : le fichier muté ne compile pas "
                    f"({exc.msg}, ligne {exc.lineno} de {path})")
    return problems


def _unreadable_results(repo: Path) -> list:
    """Les résultats publiés dont le résumé et la liste se contredisent.

    On ne rejoue rien : on relit ce qui a été écrit. Un résultat qui annonce
    « 3 failed » et ne nomme aucun test tombé n'a pas mesuré une mutation
    survivante — il a mesuré une sortie qu'il ne savait pas lire.
    """
    artefact = repo / "docs/machine/MUTATION-EXECUTION.json"
    if not artefact.exists():
        return []
    try:
        published = json.loads(artefact.read_text(encoding="utf-8"))
    except ValueError:
        return [f"{artefact.name} est illisible"]
    return _unreadable(published.get("results", ()))


def _unreadable(results) -> list:
    """Les résultats dont le résumé et la liste se contredisent.

    UNE SEULE FONCTION POUR LES DEUX CHEMINS, et c'est le point. Elle juge
    aussi bien les résultats qu'on vient de MESURER que ceux qui sont
    PUBLIÉS : deux implémentations de la même question divergeraient le jour
    où l'une est corrigée et pas l'autre — le défaut que ce dépôt paie en
    boucle, et que ce garde existe justement pour attraper.
    """
    problems = []
    for n, result in enumerate(results, 1):
        annonce = _announced_falls(result.get("result", ""))
        nommes = len(result.get("tests_that_fell", ()))
        if annonce is None or annonce != nommes:
            problems.append(
                f"résultat {n} ({result.get('mutation')}) : le résumé "
                f"annonce {annonce} chute(s), la liste en nomme {nommes} — "
                f"une campagne qui ne sait pas lire sa sortie ne mesure rien")
    return problems


def canonical(chemin: str) -> str:
    """LE NOM D'UN FICHIER MUTÉ DANS L'ARTEFACT : son chemin RELATIF à
    `machine/`.

    `execution.py` reste `execution.py` ; `l4/intention.py` garde son
    sous-répertoire. Le basename seul ne suffit pas — il a fait résoudre
    `l4/intention.py` en `machine/intention.py`, qui n'existe pas — et il
    ferait pire le jour où deux sous-paquets porteraient le même nom de
    fichier : deux fichiers, une clé, et l'un des deux muet.

    Un fichier muté hors de `machine/` garde son chemin de dépôt : on ne
    le renomme pas pour le faire entrer dans une convention qui ne le
    concerne pas.
    """
    prefixe = MODULE + "/"
    return chemin[len(prefixe):] if chemin.startswith(prefixe) else chemin


def _tree(work: Path) -> Path:
    root = work / "arbre"
    for relative in CARRIED:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / relative, target)
    _make_a_repository(root)
    return root


def _make_a_repository(root: Path) -> None:
    """L'ARBRE DE CAMPAGNE EST UN VRAI DÉPÔT, et il doit l'être.

    La sonde ne prend plus de `commit` en paramètre : elle LIT la tête de
    l'arbre où elle tourne, et elle refuse si elle n'y trouve pas un SHA
    exploitable — c'est ce qui empêche un rapport de revendiquer un commit
    qui n'est pas celui du code publié. Une copie hors dépôt ferait donc
    échouer toute la suite ici, et la campagne ne mesurerait plus rien de la
    sonde.

    Un dépôt local, sans distant, sans identité de l'utilisateur : il ne
    sert qu'à donner une tête à lire.
    """
    # AUCUNE MAINTENANCE AUTOMATIQUE : depuis git 2.50, un `commit` peut
    # lancer `git maintenance run --auto --detach`, qui écrit dans
    # `.git/objects` APRÈS la commande. Le nettoyage du répertoire
    # temporaire court alors contre ce processus — cinq rouges en CI le
    # 2026-09-18 (`Directory not empty: …/.git/objects`), invisibles sur une
    # machine en git 2.43. Un arbre de campagne est jetable : rien à
    # maintenir.
    common = ["-c", "user.name=campagne", "-c", "user.email=campagne@local",
              "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main",
              "-c", "maintenance.auto=false", "-c", "gc.auto=0",
              "-c", "gc.autoDetach=false"]
    for argv in (["init", "-q"], ["add", "-A"],
                 ["commit", "-q", "-m", "arbre de campagne"]):
        done = subprocess.run(["git", *common, *argv], cwd=root,
                              capture_output=True, text=True)
        if done.returncode != 0:
            raise SystemExit(
                "impossible de faire de l'arbre de campagne un dépôt "
                f"({' '.join(argv)}) : {done.stderr.strip()}")


#: Les deux tests qui jugent la CAMPAGNE elle-même sont écartés des runs de
#: campagne. Dans l'arbre muté, l'un vérifierait des ancres qui viennent
#: d'être remplacées et l'autre une empreinte qui vient de changer : tous
#: deux tomberaient à chaque mutation, et la feraient paraître détectée
#: sans que la propriété mesurée soit en cause. Leur place est la suite
#: ordinaire, où ils jugent le code du dépôt.
_NOT_IN_CAMPAIGN = (
    "tests/test_execution_core.py::"
    "test_every_mutated_file_is_a_measured_file",
    "tests/test_execution_core.py::"
    "test_the_mutation_campaign_still_applies_to_this_code",
    "tests/test_execution_core.py::"
    "test_the_mutation_artefact_was_measured_on_this_exact_code",
    # ET LES TROIS QUI JUGENT LE CONTRAT D'IDENTIFICATION : ils importent
    # `scripts/mutate_execution.py`, que l'arbre de campagne ne porte pas.
    # Leur place est la suite ordinaire, où ils jugent le harnais du dépôt.
    "tests/test_execution_core.py::"
    "test_a_mutated_file_is_named_by_its_path_under_machine",
    "tests/test_execution_core.py::"
    "test_two_files_sharing_a_basename_never_share_a_key",
    "tests/test_execution_core.py::"
    "test_every_canonical_key_resolves_to_a_file_that_exists",
)


def _node_id(line: str) -> str:
    """Le node-id d'une ligne `-rf`, ENTIER.

    Couper au premier espace tronque les identifiants paramétrés qui en
    contiennent : `…undetermined[une ligne]` devenait `…undetermined[une`,
    et le dossier de preuve nommait alors un test qui n'existe pas. Le
    séparateur de pytest est ` - `, jamais l'espace.
    """
    return re.sub(r"^(?:FAILED|ERROR) ", "", line).split(" - ", 1)[0].strip()


#: LE DÉLAI MAXIMAL D'UNE SUITE, en secondes. La suite portée tourne en
#: ~15 s ; vingt fois plus laisse passer une machine chargée sans laisser
#: une campagne pendre toute la nuit. Une campagne a déjà semblé tourner
#: trois heures sans que rien ne dise ce qu'elle faisait.
DELAI_SUITE = 300

#: Le temps laissé à un groupe pour mourir sur `SIGTERM` avant `SIGKILL`.
GRACE = 5.0

#: Le délai d'UNE observation du système. Court : `ps` répond en
#: millisecondes, et une observation qui pend ferait pendre l'arrêt dont
#: elle est censée rendre compte.
OBSERVATION = 10.0

#: « Je n'ai pas pu compter » — ni zéro, ni un nombre de survivants.
INDENOMBRABLE = -1


class CampagneIndeterminee(Exception):
    """LA MESURE N'A PAS ABOUTI — ce n'est PAS un verdict sur le code.

    Ni tuée, ni survivante : indéterminée. Ranger une expiration d'un côté
    ou de l'autre fabriquerait une détection, et c'est la classe de défaut
    que ce harnais a déjà payée deux fois — la couleur du terminal, puis le
    `.pyc` périmé. Les deux mesuraient autre chose que le code, en silence.
    """


class ObservationImpossible(Exception):
    """ON N'A PAS PU REGARDER — ce n'est pas « il n'y a personne ».

    Une observation qui échoue rend une sortie vide, et une sortie vide se
    lit comme « aucun survivant » si on ne distingue pas les deux. C'est
    la classe de défaut que ce harnais a déjà payée deux fois — la couleur
    du terminal, puis le `.pyc` périmé — et elle rentrerait ici par le
    contrôle même qui est censé la fermer.
    """


def _membres_vivants(groupe: int) -> list:
    """Les pid du groupe qui sont VIVANTS — un zombie n'en est pas un.

    `os.killpg(groupe, 0)` NE SUFFIT PAS : macOS répond `EPERM`, et non
    `ESRCH`, pour un groupe qui ne contient plus que des zombies. « Je
    n'ai pas le droit » se confondrait avec « il reste quelqu'un », et la
    campagne refuserait de continuer à cause d'un processus déjà mort.

    `ps -A` puis filtrage sur le `pgid` : `ps -g` ne désigne pas la même
    chose sous macOS et sous Linux, et la CI tourne sous Linux.

    LÈVE si l'observation échoue. Le code de sortie est VÉRIFIÉ et l'appel
    est BORNÉ : un `ps` absent, en échec ou bloqué ferait autrement
    confirmer « zéro survivant » sans avoir rien regardé.
    """
    try:
        done = subprocess.run(["ps", "-A", "-o", "pid=,pgid=,stat="],
                              capture_output=True, text=True,
                              timeout=OBSERVATION)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ObservationImpossible(f"`ps` n'a pas répondu ({exc})") from exc
    if done.returncode != 0:
        raise ObservationImpossible(
            f"`ps` a rendu {done.returncode} — "
            f"{(done.stderr or '').strip()[:120]!r}")
    vivants, lignes = [], done.stdout.splitlines()
    if not lignes:
        #: `ps -A` VOIT TOUJOURS AU MOINS CE PROCESSUS-CI. Une sortie vide
        #: avec un code 0 n'est donc pas « aucun processus » : c'est une
        #: observation qu'on ne sait pas lire.
        raise ObservationImpossible("`ps` a rendu une sortie vide")
    for ligne in lignes:
        morceaux = ligne.split()
        if len(morceaux) < 3:
            continue
        pid, pgid, etat = morceaux[0], morceaux[1], morceaux[2]
        if pgid.isdigit() and int(pgid) == groupe and not etat.startswith("Z"):
            vivants.append(int(pid))
    return vivants


def _arreter_le_groupe(process, grace: float = GRACE) -> int:
    """Arrête la SESSION ENTIÈRE et rend le nombre de survivants VIVANTS.

    `subprocess.run(timeout=)` ne tue que l'enfant DIRECT. La suite portée
    lance des sous-processus — `git`, un second écrivain, un `gh` factice —
    qui survivraient à leur parent et continueraient de tenir des verrous
    et des fichiers. D'où la session propre à l'appel, et `killpg`.

    Le processus appelant n'est PAS dans ce groupe : il l'a créé pour
    l'enfant. Le signal ne peut donc pas revenir sur la campagne.

    Une observation impossible rend `-1` : NI zéro NI un compte. L'appelant
    doit s'arrêter, pas conclure.
    """
    try:
        groupe = os.getpgid(process.pid)
    except ProcessLookupError:
        return 0                             # déjà mort et déjà moissonné
    for signal_, attente in ((signal.SIGTERM, grace), (signal.SIGKILL, 1.0)):
        try:
            os.killpg(groupe, signal_)
        except (ProcessLookupError, PermissionError):
            pass          # le groupe a disparu, ou n'a plus que des zombies
        fin = time.monotonic() + attente
        while time.monotonic() < fin:
            try:
                if not _membres_vivants(groupe):
                    return 0
            except ObservationImpossible:
                return INDENOMBRABLE
            time.sleep(0.05)
    try:
        return len(_membres_vivants(groupe))
    except ObservationImpossible:
        return INDENOMBRABLE


#: LES SUITES EN COURS, quel que soit le fil qui les a lancées (revue Codex de 11dcf29c, P1) : un Ctrl-C ou un SIGTERM
#: n'atteint que le fil principal ; c'est lui qui arrête les groupes des autres avant de rendre la main.
_VIVANTS: set = set()
_VIVANTS_VERROU = threading.Lock()
#: POSÉ PENDANT UN DÉMONTAGE : aucune suite nouvelle ne part (un fil dont la suite vient d'être arrêtée passerait sinon
#: à la suivante)
_ARRET = threading.Event()


def _arreter_tout() -> None:
    """Chaque suite encore en cours : son groupe arrêté. Le fil qui l'a lancée la moissonne lui-même."""
    with _VIVANTS_VERROU:
        vivants = list(_VIVANTS)
    for process in vivants:
        _arreter_le_groupe(process)


def _attendre(fils: list) -> None:
    """Joindre les fils ; sur une interruption, plus aucune suite ne part, celles en cours sont arrêtées, les fils
    finissent, puis l'interruption est propagée."""
    try:
        for f in fils:
            f.join()
    except BaseException:
        _ARRET.set()
        try:
            #: EN BOUCLE : un fil passé entre la vérification de `_ARRET` et son `Popen` lance une suite après le
            #: premier relevé — elle est prise au suivant
            fin = time.monotonic() + GRACE * 4
            while any(f.is_alive() for f in fils) and time.monotonic() < fin:
                _arreter_tout()
                for f in fils:
                    f.join(timeout=0.2)
        finally:
            _ARRET.clear()
        raise


def _borne(argv, *, cwd, env, timeout: float = DELAI_SUITE):
    """Lance `argv` DANS SA PROPRE SESSION, avec un délai maximal.

    Rend `(sortie, secondes)`. Lève `CampagneIndeterminee` si le délai est
    dépassé, ou si l'arrêt n'a pas pu être constaté.

    LE NETTOYAGE EST EN `finally`, PAS DANS LE SEUL CAS DU DÉLAI.
    `start_new_session=True` sort l'enfant du groupe de premier plan du
    terminal : le `SIGINT` d'un Ctrl-C ne l'atteint plus. Avant cette
    session, l'enfant mourait avec la campagne ; la session seule
    transformerait donc un nettoyage automatique en FUITE GARANTIE — un
    `pytest` et ses descendants survivant à la campagne, tenant encore
    l'arbre et ses verrous. Un `KeyboardInterrupt`, un `SIGTERM` ou
    n'importe quelle levée passent donc par ici.
    """
    if _ARRET.is_set():
        raise CampagneIndeterminee("démontage en cours — aucune suite nouvelle")
    debut = time.monotonic()
    process = subprocess.Popen(
        argv, cwd=cwd, env=env, text=True, start_new_session=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    with _VIVANTS_VERROU:
        _VIVANTS.add(process)
    fini = False
    try:
        sortie, _ = process.communicate(timeout=timeout)
        fini = True
        return sortie, time.monotonic() - debut
    except subprocess.TimeoutExpired:
        restants = _arreter_le_groupe(process)
        fini = True
        _moissonner(process)
        ecoule = time.monotonic() - debut
        if restants == INDENOMBRABLE:
            raise CampagneIndeterminee(
                f"délai de {timeout} s dépassé, ET l'état du groupe n'a pas "
                f"pu être observé — on ne sait donc pas s'il reste quelque "
                f"chose. Vérifier à la main avant toute relance : une "
                f"observation impossible n'est pas « aucun survivant »")
        if restants:
            raise CampagneIndeterminee(
                f"délai de {timeout} s dépassé, ET {restants} processus du "
                f"groupe ont survécu au SIGKILL — tuer le groupe à la main "
                f"avant toute relance : une campagne lancée pendant qu'un "
                f"processus de la précédente tient encore un fichier mesure "
                f"deux choses")
        raise CampagneIndeterminee(
            f"délai de {timeout} s dépassé après {ecoule:.1f} s — groupe "
            f"arrêté, aucun survivant")
    finally:
        if not fini:
            #: CTRL-C, SIGTERM, OU TOUTE AUTRE LEVÉE. On ne rend pas la
            #: main en laissant un groupe vivant derrière soi.
            _arreter_le_groupe(process)
            _moissonner(process)
        with _VIVANTS_VERROU:
            _VIVANTS.discard(process)


def _moissonner(process, grace: float = GRACE) -> None:
    """Draine le tube et moissonne NOTRE enfant.

    Le laisser zombie le ferait compter comme membre du groupe par tout ce
    qui interroge le système. Et drainer évite que `communicate` pende à
    son tour sur un descendant qui aurait gardé le tube ouvert — le délai
    aurait alors servi à remplacer une attente par une autre.
    """
    try:
        process.communicate(timeout=grace)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    except ValueError:
        process.wait()          # tubes déjà fermés par un premier drainage


def _commande(scope: str = "machine") -> list:
    """L'ARGV DE LA SUITE, sans l'interpréteur. UNE définition : `_suite()`
    la lance, `identite()` la reconnaît — une copie pour chacun laisserait
    reprendre une campagne dont la commande a changé. LES SUITES SONT CELLES
    DE LA PORTÉE DE LA MUTATION (`SCOPES`)."""
    tests = ORDER_PATH_TESTS if scope == "order_path" else MACHINE_TESTS
    return ["-B", "-m", "pytest", *tests, "-q", "--tb=no",
            "-rfE", "--color=no", "-p", "no:cacheprovider",
            "-m", "not sdk_contract",
            *[arg for name in _NOT_IN_CAMPAIGN for arg in ("--deselect", name)]]


def _suite(root: Path, timeout: float = DELAI_SUITE, scope: str = "machine") -> dict:
    # `-B` ET LA VARIABLE D'ENVIRONNEMENT : AUCUN BYTECODE ÉCRIT.
    #
    # L'en-tête d'un `.pyc` ne date la source qu'À LA SECONDE, et il la
    # valide par (mtime, taille). Une mutation de MÊME TAILLE — `==`
    # remplacé par `in`, deux caractères pour deux — réécrite dans la même
    # seconde que la précédente laisse donc Python recharger le bytecode
    # PÉRIMÉ : la source mutée n'est jamais lue, la suite passe, et la
    # mutation est déclarée survivante alors qu'elle n'a jamais tourné.
    #
    # Trouvé le 2026-09-04 : « l'égalité structurelle devient une
    # sous-chaîne » survivait dans la campagne et tombait quand on la
    # rejouait seule. Une campagne qui mesure le cache au lieu du code ne
    # mesure rien, et elle le fait EN SILENCE.
    # `--color=no` : LA COULEUR A DÉJÀ TOUT CASSÉ, EN SILENCE.
    #
    # Trouvé le 2026-09-06. Le shell portait `FORCE_COLOR=3`, pytest a donc
    # colorié sa sortie, et chaque ligne a commencé par `\x1b[31m` au lieu de
    # `FAILED `. Le test de préfixe n'a plus jamais matché : `fallen` est
    # resté vide POUR TOUTES LES MUTATIONS, la campagne a annoncé « 158
    # survécue(s) sur 158 » — y compris des mutations L1 et L2 tuées la
    # veille — et le contrôle « la suite est verte AVANT mutation » est
    # passé pour la même raison. Un harnais qui mesure la couleur de sa
    # sortie au lieu de son contenu ne mesure rien, et il le fait sans
    # rien dire.
    #
    # L'ARGUMENT PLUTÔT QUE L'ENVIRONNEMENT : `NO_COLOR` dans `env` aurait
    # marché aujourd'hui et dépendrait demain de ce que le shell exporte.
    # `--color=no` est dans l'argv, donc dans le fait.
    #
    # `-rfE` PLUTÔT QUE `-rf` : une ERREUR de collecte est une chute, et le
    # résumé la comptait déjà sans que rien ne la NOMME. Le même trou, un
    # cran plus loin.
    #
    # `-m "not sdk_contract"` : L'EXCLUSION VIENT DU HARNAIS, NOMMÉMENT —
    # jamais de l'absence opportuniste d'une dépendance. L'arbre de campagne
    # tourne DÉLIBÉRÉMENT sans le SDK épinglé, parce qu'`identity_check` doit
    # y rendre `LOCAL_IDENTITY_NOT_RUN` ; les deux tests de contrat de
    # forme, eux, l'exigent. Les désélectionner ICI les laisse
    # OBLIGATOIRES partout ailleurs : un `importorskip` les aurait
    # rendus facultatifs, y compris là où ils doivent mordre.
    sortie, secondes = _borne(
        [sys.executable, *_commande(scope)],
        cwd=root, timeout=timeout,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    fallen = sorted({_node_id(line) for line in sortie.splitlines()
                     if line.startswith(("FAILED ", "ERROR "))})
    #: TUÉE, ERREUR, SURVIVANTE (Vincent, 2026-11-22) : un test qui ÉCHOUE n'est pas une suite qui ne s'installe pas.
    #: Le 2026-11-22, une limite de fichiers ouverts a fait tomber la suite sur des erreurs seules — comptées en
    #: « détectées », elles auraient passé une panne d'outil pour des mutants tués.
    failed = sorted({_node_id(line) for line in sortie.splitlines() if line.startswith("FAILED ")})
    errors = sorted({_node_id(line) for line in sortie.splitlines() if line.startswith("ERROR ")})
    tail = [ln for ln in sortie.splitlines()
            if " passed" in ln or " failed" in ln or " error" in ln]
    summary = tail[-1].strip() if tail else sortie[-200:].strip()
    # ET LE VERDICT EST CONFRONTÉ À LUI-MÊME. Le résumé compte les chutes ;
    # la liste les nomme. Quand les deux ne disent pas la même chose, la
    # campagne ne sait pas ce qu'elle a mesuré — et une campagne qui ne
    # sait pas REFUSE DE CONCLURE, au lieu de déclarer « survécue ».
    annonce = _announced_falls(summary)
    if annonce is None or annonce != len(fallen):
        raise SystemExit(
            f"VERDICT ILLISIBLE : le résumé annonce {annonce} chute(s) et la "
            f"liste en nomme {len(fallen)}. Une campagne qui ne sait pas lire "
            f"sa propre sortie ne mesure rien.\n  résumé : {summary!r}")
    return {"fallen": fallen, "failed": failed, "errors": errors, "summary": summary,
            "secondes": round(secondes, 1)}


def issue_of(out: dict) -> str:
    """« tuée » : un test a échoué ; « erreur » : rien n'a échoué, des tests ne se sont pas installés (collecte,
    préparation) — une mutation qui casse un import, ou l'outil ; « survivante » : rien n'est tombé."""
    #: une suite qui ne sépare pas ses chutes (une doublure) les compte comme des échecs, comme avant
    if out.get("failed", out.get("fallen")):
        return "tuée"
    return "erreur" if out.get("fallen") else "survivante"


def _announced_falls(summary: str):
    """Le nombre de chutes que le résumé de pytest ANNONCE, ou `None`.

    `None` quand on ne sait pas lire — un résumé absent, tronqué ou d'une
    forme qu'on ne reconnaît pas. Rendre zéro dans ce cas ferait dire « rien
    n'est tombé » à une phrase qu'on n'a pas comprise, ce qui est exactement
    le défaut que ce garde ferme.
    """
    if not summary or (" passed" not in summary and " failed" not in summary
                       and " error" not in summary):
        return None
    total = 0
    for mot in ("failed", "error", "errors"):
        found = re.search(rf"(\d+) {mot}\b", summary)
        if found:
            total += int(found.group(1))
    return total


#: LES VARIABLES D'ENVIRONNEMENT ENREGISTRÉES — LISTE BLANCHE FERMÉE.
#:
#: Rien d'autre n'entre. Chacune est là parce qu'elle peut changer ce que la
#: campagne mesure ou ce qu'elle en lit : `FORCE_COLOR` a déjà fait annoncer
#: « 158 survécues sur 158 » en coloriant la sortie que le harnais analysait.
ENV_VALEUR = ("PYTHONDONTWRITEBYTECODE", "PYTHONHASHSEED", "NO_COLOR",
              "FORCE_COLOR", "TZ", "LANG", "LC_ALL")

#: … et celles-ci portent des chemins ou des arguments arbitraires. Leur
#: CONTENU n'est pas décidé par ce fichier : on n'enregistre que leur
#: présence. Le même raisonnement que l'inventaire VPS v3.
ENV_PRESENCE = ("PYTHONPATH", "PYTEST_ADDOPTS")

#: Les champs qui VARIENT d'une exécution à l'autre sans que rien n'ait
#: changé. Mesuré : trois suites identiques rendent `…in 16.84s`,
#: `…in 16.84s`, `…in 16.78s`. Les comparer ferait diverger deux campagnes
#: rigoureusement identiques.
DUREE_DANS_RESUME = re.compile(r" in [\d.]+s$")


def environnement() -> dict:
    """Ce qui, hors du dépôt, peut changer la mesure — et rien d'autre.

    Une liste blanche fermée : ajouter une variable se fait ICI, en la
    nommant, jamais par un balayage qui emporterait ce qu'on n'a pas voulu.
    """
    import importlib.metadata as meta                      # noqa: PLC0415
    import pytest                                          # noqa: PLC0415
    #: LES GREFFONS QUE PYTEST CHARGE TOUT SEUL. Ce sont les points
    #: d'entrée `pytest11` : c'est par là qu'un greffon installé change le
    #: comportement de la suite sans qu'aucune commande ne le mentionne.
    greffons = set()
    for point in meta.entry_points(group="pytest11"):
        try:
            greffons.add(f"{point.name}=={meta.version(point.dist.name)}")
        except Exception:                              # noqa: BLE001
            greffons.add(point.name)
    return {
        "python": sys.version.split()[0],
        "pytest": pytest.__version__,
        "greffons": sorted(greffons),
        "variables": {n: os.environ.get(n) for n in ENV_VALEUR},
        "variables_presentes": sorted(n for n in ENV_PRESENCE
                                      if n in os.environ),
    }


def normaliser(rapport: dict) -> dict:
    """Le rapport SANS ce qui varie d'une exécution à l'autre.

    On retire les durées — celle du champ `result`, celle du champ
    `secondes` — et l'horodatage. On garde TOUT ce qui décide : la
    propriété, le fichier, la mutation, la détection, les tests tombés, et
    l'ORDRE du catalogue.

    UNE SEULE DÉFINITION, dans le harnais, importée par la comparaison.
    L'écrire aussi dans le test prouverait la normalisation du test.
    """
    if not isinstance(rapport, dict) or "results" not in rapport:
        raise ValueError("rapport illisible : aucun champ `results`")
    resultats = []
    for r in rapport["results"]:
        garde = {k: v for k, v in r.items() if k != "secondes"}
        if isinstance(garde.get("result"), str):
            garde["result"] = DUREE_DANS_RESUME.sub("", garde["result"])
        resultats.append(garde)
    fixe = {k: v for k, v in rapport.items()
            if k not in ("results", "secondes", "secondes_de_travail",
                         "generated", "reprise")}
    if isinstance(fixe.get("clean_run"), str):
        fixe["clean_run"] = DUREE_DANS_RESUME.sub("", fixe["clean_run"])
    fixe["results"] = resultats
    return fixe


def publier(rapport: dict, destination: Path) -> None:
    """UN REMPLACEMENT, JAMAIS UNE ÉCRITURE EN PLACE.

    `write_text` sur le chemin officiel tronque d'abord et écrit ensuite :
    une coupure au milieu laisse un JSON incomplet, qui se lit comme
    « campagne illisible » alors que la mesure, elle, avait abouti — on
    perdrait une preuve qui existait.

    Le temporaire est voisin du fichier (même système de fichiers, sinon
    `os.replace` ne serait pas atomique), il est `fsync`é avant d'être mis
    en place, et il est retiré si quoi que ce soit échoue.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, provisoire = tempfile.mkstemp(dir=str(destination.parent),
                                      prefix=".campagne-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as sortie:
            sortie.write(json.dumps(rapport, ensure_ascii=False, indent=1)
                         + "\n")
            sortie.flush()
            os.fsync(sortie.fileno())
        os.replace(provisoire, destination)
    except BaseException:
        #: RIEN N'EST PUBLIÉ, ET RIEN NE TRAÎNE. L'ancien fichier est
        #: intact : `os.replace` n'a pas eu lieu.
        try:
            os.unlink(provisoire)
        except OSError:
            pass
        raise
    #: ET L'ENTRÉE DE RÉPERTOIRE EST RENDUE DURABLE. Sans elle, le
    #: remplacement peut être visible et ne pas avoir atteint le disque.
    #: Fait ici, à la main : le harnais ne dépend d'aucun module du
    #: produit, pour pouvoir juger un produit cassé.
    repertoire = os.open(str(destination.parent), os.O_RDONLY)
    try:
        os.fsync(repertoire)
    finally:
        os.close(repertoire)


#: SOUS CE NOMBRE DE MESURES, AUCUNE ESTIMATION N'EST AFFICHÉE. Une
#: estimation tirée de deux mesures n'en est pas une, et l'afficher quand
#: même inviterait à s'y fier.
ASSEZ_POUR_ESTIMER = 5


def _duree_lisible(secondes: float) -> str:
    minutes, reste = divmod(int(secondes), 60)
    return f"{minutes}m{reste:02d}" if minutes else f"{reste}s"


def _suivi(faites: int, total: int, depart: float, actifs: int = 0) -> str:
    """Le suivi, sur la ligne de la mutation — aucune interface de plus.

    OBSERVÉ ET ESTIMÉ SE DISTINGUENT PAR LES MOTS, pas par une convention
    à retenir : `47/313` et « écoulé » sont mesurés ; « reste ~… estimé »
    porte son tilde et son mot.

    L'ESTIMATION SUIT LE DÉBIT GLOBAL OBSERVÉ, pas la durée typique d'une
    mutation. La médiane décrit le coût typique et EFFACE les longues :
    une campagne porte une mutation à 161 s pour une médiane à 11,5 s, soit
    4 % du total à elle seule. Le débit les absorbe sans avoir à les
    décrire — et c'est la seule forme qui restera juste quand plusieurs
    travailleurs mesureront en même temps.
    """
    ecoule = time.monotonic() - depart
    morceaux = [f"{faites}/{total}"]
    if actifs:
        morceaux.append(f"{actifs} actifs")
    morceaux.append(f"écoulé {_duree_lisible(ecoule)}")
    if faites >= total:
        morceaux.append("terminé")
    elif faites >= ASSEZ_POUR_ESTIMER and ecoule > 0:
        debit = faites / ecoule
        morceaux.append(
            f"reste ~{_duree_lisible((total - faites) / debit)} estimé")
    else:
        morceaux.append("reste ?")
    return "[" + " · ".join(morceaux) + "]"


#: LE PLAFOND DE TRAVAILLEURS — VINGT-QUATRE (Vincent, 2026-11-24 : « Vérifie le fonctionnement de l'outil à 24
#: processus »). Six, arbitré le 2026-09-14, était mesuré sur le Mac, où le débit plafonnait avant le nombre de cœurs.
#: Mesuré sur la machine éphémère à 24 vCPU dédiés (COMPUTE3-X24C-48G, ad5f2dfc) : 48 mutations, une mutation du
#: chemin d'ordre en 515 s contre 533 s à six travailleurs, une de la machine en 48 s contre 61 s — aucune dégradation ;
#: 22 Go de mémoire au plus sur 47, processeur inactif 47 % du temps en moyenne. Le plafond est celui d'une machine
#: louée à l'heure, pas d'un poste de travail : un plafond qui se discute à chaque lancement n'en est pas un.
TRAVAILLEURS_MAX = 24

#: UNE PANNE D'OUTIL SE VOIT SANS ATTENDRE LA FIN (Vincent, 2026-11-22) : autant de mutants de suite, dans des fichiers
#: différents, qui ne font tomber que des erreurs — l'outil, pas les mutations (une mutation qui casse l'import de son
#: module fait errer les tests qui l'importent, mais dans UN fichier). La campagne s'arrête, indéterminée.
PANNE_ERREURS = 5


def _mesurer(mutation: dict, root: Path, timeout: float,
             attendu: "str | None" = None) -> dict:
    """UNE mutation, dans SON arbre : appliquer, mesurer, restaurer.

    Extrait de la boucle pour être appelé par un travailleur comme par le
    chemin à un seul travailleur — LE MÊME CODE. Une seconde
    implémentation « simple » pour le séquentiel divergerait, et c'est
    précisément la divergence que la comparaison cherche à exclure.
    """
    path = root / mutation["file"]
    original = path.read_text(encoding="utf-8")
    path.write_text(original.replace(mutation["old"], mutation["new"], 1),
                    encoding="utf-8")
    try:
        #: LE FICHIER EXÉCUTÉ EST CELUI QUE LA CLÉ NOMME, constaté sur disque.
        if attendu is not None and _sha(path.read_bytes()) != attendu:
            raise CampagneIndeterminee(
                "le fichier muté sur le disque n'est pas celui que la clé "
                "de reprise identifie")
        out = _suite(root, timeout=timeout, scope=mutation.get("scope", "machine"))
    except CampagneIndeterminee as exc:
        #: ON S'ARRÊTE, ET ON NE RANGE RIEN. Cette mutation n'entre dans
        #: `results` ni comme tuée ni comme survivante : on ne sait pas.
        #: Passer à la suivante publierait un « 0 survivante » dont une
        #: ligne n'a jamais été mesurée.
        raise CampagneIndeterminee(
            f"campagne arrêtée sur « {mutation['what']} » "
            f"({canonical(mutation['file'])}) — {exc}. Elle n'est ni tuée "
            f"ni survivante : INDÉTERMINÉE, et rien ne conclut sur les "
            f"autres") from exc
    finally:
        #: LA RESTAURATION D'ABORD, ET ELLE EST VÉRIFIÉE. Une mutation
        #: laissée en place contaminerait TOUTES les suivantes de cet
        #: arbre — elles tomberaient toutes, et le « 0 survivante » obtenu
        #: ainsi ne prouverait rien.
        path.write_text(original, encoding="utf-8")
        if path.read_text(encoding="utf-8") != original:
            raise SystemExit(
                f"RESTAURATION REFUSÉE : {mutation['file']} n'est pas revenu "
                f"à l'identique après « {mutation['what']} ». L'arbre de "
                f"campagne est corrompu — rien n'est écrit, le jeter et "
                f"relancer")
    return {
        "property": mutation["property"],
        "mutation": mutation["what"],
        "file": canonical(mutation["file"]),
        "detected": bool(out["fallen"]),
        "issue": issue_of(out),
        "scope": mutation.get("scope", "machine"),
        # LA LISTE ENTIÈRE. La tronquer faisait annoncer « 13 failed » à
        # côté de six tests nommés : un dossier de preuve qui ne nomme pas
        # ce qui a détecté la mutation.
        "tests_that_fell": out["fallen"],
        "result": out["summary"],
        #: LA DURÉE, MESURÉE. Une campagne qui ralentit doit pouvoir le
        #: dire avec des chiffres, pas avec une impression.
        "secondes": out["secondes"]}


def _repartir(au_programme: list, racines: list, timeout: float,
              depart: float, deja: "dict | None" = None,
              inscrire=None, attendus: "list | None" = None) -> list:
    """Les mutations tirées d'une FILE PARTAGÉE par les travailleurs.

    UNE FILE, PAS UN DÉCOUPAGE A PRIORI. Les durées vont de 9,7 s à
    161,2 s : le lot qui hériterait de la plus longue fixerait seul la
    durée totale, et cinq travailleurs attendraient le sixième. La file
    répartit selon la disponibilité, donc selon le coût réel.

    Rend les résultats DANS L'ORDRE DU CATALOGUE, jamais dans l'ordre
    d'achèvement : l'artefact d'une campagne à six doit être indiscernable
    de celui d'une campagne à un, aux durées près.

    UN TRAVAILLEUR QUI MEURT ARRÊTE TOUS LES AUTRES. Un rapport amputé des
    mutations d'un travailleur mort serait un faux « 0 survivante ».
    """
    #: LES MUTANTS DÉJÀ VALIDÉS NE SONT PAS REJOUÉS : leur résultat vient
    #: du journal, dont la clé a établi l'identité de ce qu'ils ont exécuté.
    deja = deja or {}
    a_faire = queue.Queue()
    for rang, mutation in enumerate(au_programme):
        if rang not in deja:
            a_faire.put((rang, mutation))
    total = len(au_programme) - len(deja)
    resultats = [deja.get(rang) for rang in range(len(au_programme))]
    premiere_panne = []
    recentes = []                       # (issue, fichier) dans l'ordre d'achèvement
    arret = threading.Event()
    faits = itertools.count(1)
    verrou = threading.Lock()

    def travailleur(root: Path) -> None:
        while not arret.is_set():
            try:
                rang, mutation = a_faire.get_nowait()
            except queue.Empty:
                return
            try:
                resultat = _mesurer(mutation, root, timeout,
                                    attendus and attendus[rang])
                #: INSCRIT AVANT D'ÊTRE COMPTÉ : un résultat qui n'a pas
                #: atteint le disque n'existe pas pour une reprise.
                if inscrire is not None:
                    with verrou:
                        inscrire(rang, resultat)
            except BaseException as exc:          # noqa: BLE001
                #: TOUT ARRÊTER, ET GARDER LA PREMIÈRE CAUSE. Les suivantes
                #: seraient des conséquences de l'arrêt, pas des
                #: diagnostics.
                with verrou:
                    premiere_panne.append(exc)
                arret.set()
                return
            resultats[rang] = resultat
            with verrou:
                recentes.append((resultat.get("issue"), resultat["file"]))
                derniers = recentes[-PANNE_ERREURS:]
                if (len(derniers) == PANNE_ERREURS and all(i == "erreur" for i, _ in derniers)
                        and len({f for _, f in derniers}) > 1 and not premiere_panne):
                    premiere_panne.append(CampagneIndeterminee(
                        f"panne d'outillage probable : {PANNE_ERREURS} mutants de suite, dans "
                        f"{len({f for _, f in derniers})} fichiers, n'ont fait tomber que des erreurs "
                        f"({resultat['result']}) — l'arbre ou l'environnement, pas les mutations"))
                    arret.set()
                n = next(faits)
                print(f"  {mutation['property']}  "
                      f"{resultat.get('issue', 'vue' if resultat['detected'] else 'SURVÉCUE'):10} "
                      f"{_suivi(n, total, depart, len(racines))}  "
                      f"{mutation['what']}")

    fils = [threading.Thread(target=travailleur, args=(r,), daemon=True)
            for r in racines]
    for f in fils:
        f.start()
    try:
        _attendre(fils)
    except BaseException:
        arret.set()
        raise
    if premiere_panne:
        raise premiere_panne[0]
    manquants = [au_programme[i]["what"]
                 for i, r in enumerate(resultats) if r is None]
    if manquants:
        #: CEINTURE ET BRETELLES. Si une mutation n'a pas de résultat sans
        #: qu'aucune panne n'ait été signalée, on ne publie pas : on ne sait
        #: pas ce qui s'est passé, et c'est exactement le cas où un « 0
        #: survivante » mentirait.
        raise CampagneIndeterminee(
            f"{len(manquants)} mutation(s) sans résultat et aucune panne "
            f"signalée — la première est « {manquants[0]} ». Rien n'est "
            f"publié")
    return resultats


# ============================================================================
# LA REPRISE EXACTE D'UNE CAMPAGNE INTERROMPUE
#
# Une campagne complète coûte près d'une heure. Interrompue au 400e mutant
# sur 492, elle repartait de zéro. Elle reprend désormais au prochain mutant
# non terminé — et SEULEMENT quand la clé établit que tout ce qui a été
# exécuté est identique : l'arbre complet après application de chaque
# mutant, le catalogue, la commande et la suite, le harnais, la
# configuration et l'environnement. Une seule différence, et la reprise est
# refusée en bloc : aucune réutilisation partielle.
#
# Le journal vit HORS DU DÉPÔT, pour la même raison que le diagnostic — et
# HORS DU RÉPERTOIRE TEMPORAIRE : le garde mémoire qui lance les campagnes
# fixe `TMPDIR` sur un dossier qu'il supprime en sortie, donc un journal
# rangé là disparaîtrait à chaque interruption. Il n'est jamais un
# artefact : l'officiel n'est publié qu'à la fin d'une campagne complète,
# puis le journal est retiré.
# ============================================================================

REPRISE = Path.home() / ".cache" / "openinterests" / "campagne-reprise"

#: LE HARNAIS EXÉCUTÉ, lu octet pour octet.
HARNAIS = Path(__file__).resolve()


def _sha(octets: bytes) -> str:
    return hashlib.sha256(octets).hexdigest()


def _empreinte(valeur) -> str:
    return _sha(json.dumps(valeur, sort_keys=True,
                           ensure_ascii=False).encode("utf-8"))


def _contenu(root: Path) -> dict:
    """Chaque fichier de l'arbre de campagne et son empreinte.

    `.git` n'en est pas : son seul commit porte l'heure de sa création, et
    il ne contient rien d'autre que les fichiers déjà empreints ici.
    """
    return {f.relative_to(root).as_posix(): _sha(f.read_bytes())
            for f in sorted(root.rglob("*"))
            if f.is_file() and f.relative_to(root).parts[0] != ".git"}


def identite(racines: list, au_programme: list, timeout: float,
             echantillon: int, travailleurs: int) -> dict:
    """La clé de reprise, par familles, et celle de chaque mutant."""
    contenu = _contenu(racines[0])
    for numero, root in enumerate(racines[1:], 1):
        if _contenu(root) != contenu:
            raise SystemExit(f"l'arbre {numero} diffère de l'arbre 0 : une "
                             f"campagne sur deux arbres ne mesure rien")
    familles = {
        "arbre": _empreinte(contenu),
        "catalogue": _empreinte(au_programme),
        "commande": _empreinte([[sys.executable, *_commande(scope)] for scope in SCOPES]),
        "harnais": _sha(HARNAIS.read_bytes()),
        "configuration": _empreinte({"timeout": timeout,
                                     "echantillon": echantillon,
                                     "travailleurs": travailleurs}),
        "environnement": _empreinte({**environnement(),
                                     "executable": sys.executable,
                                     "version": sys.version,
                                     "plateforme": platform.platform()}),
    }
    mutants, fichiers = [], []
    for mutation in au_programme:
        texte = (racines[0] / mutation["file"]).read_text(encoding="utf-8")
        mute = _sha(texte.replace(mutation["old"], mutation["new"], 1)
                    .encode("utf-8"))
        fichiers.append(mute)
        mutants.append(_empreinte({"arbre": {**contenu,
                                             mutation["file"]: mute},
                                   "familles": familles}))
    return {"cle": _empreinte(familles), "familles": familles,
            "mutants": mutants, "fichiers_mutes": fichiers}


def journal_de(destination: Path) -> Path:
    """Un journal par destination : un essai ne reprend pas l'officiel."""
    nom = _sha(str(destination.resolve()).encode("utf-8"))[:16]
    return REPRISE / f"{nom}.jsonl"


def reprendre(chemin: Path, ident: dict, au_programme: list):
    """`(déjà validés par rang, motifs de refus)`.

    Un refus rend TOUJOURS un dictionnaire vide : la campagne repart de
    zéro. Une dernière ligne sans fin de ligne est une écriture coupée — ce
    mutant n'est pas terminé, il sera rejoué.
    """
    if not chemin.exists():
        return {}, []
    try:
        lignes = chemin.read_bytes().decode("utf-8").split("\n")[:-1]
        tete = json.loads(lignes[0])
    except (UnicodeDecodeError, ValueError, IndexError):
        return {}, ["en-tête du journal illisible"]
    if not isinstance(tete, dict):
        return {}, ["en-tête du journal illisible"]
    if tete.get("cle") != ident["cle"]:
        vues = tete.get("familles")
        ecarts = [f for f in sorted(ident["familles"])
                  if not isinstance(vues, dict)
                  or vues.get(f) != ident["familles"][f]]
        return {}, [f"entrées différentes : {', '.join(ecarts) or 'clé'}"]
    deja = {}
    for numero, ligne in enumerate(lignes[1:], 2):
        try:
            e = json.loads(ligne)
            rang, r = e["rang"], e["resultat"]
            valide = (type(rang) is int and 0 <= rang < len(au_programme)
                      and rang not in deja
                      and e["cle_mutant"] == ident["mutants"][rang]
                      and r["mutation"] == au_programme[rang]["what"]
                      and r["file"] == canonical(au_programme[rang]["file"]))
        except (ValueError, KeyError, TypeError):
            valide = False
        if not valide:
            return {}, [f"ligne {numero} du journal invalide"]
        #: UNE ERREUR N'EST JAMAIS REPRISE : elle peut venir de l'outil, que la reprise a pu corriger hors de ce que la
        #: clé couvre (une limite du système) — elle est mesurée à nouveau
        if r.get("issue") != "erreur":
            deja[rang] = r
    return deja, []


def _durable(chemin: Path, texte: str) -> None:
    """Écrit, `fsync`, remplace, puis rend l'entrée de répertoire durable."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(".provisoire")
    with open(provisoire, "w", encoding="utf-8") as sortie:
        sortie.write(texte)
        sortie.flush()
        os.fsync(sortie.fileno())
    os.replace(provisoire, chemin)
    repertoire = os.open(str(chemin.parent), os.O_RDONLY)
    try:
        os.fsync(repertoire)
    finally:
        os.close(repertoire)


class Journal:
    """Le journal RÉÉCRIT au démarrage — en-tête et mutants repris —, puis
    complété d'une ligne `fsync`ée par mutant terminé."""

    def __init__(self, chemin: Path, ident: dict, deja: dict):
        self.ident = ident
        lignes = [{"cle": ident["cle"], "familles": ident["familles"]}]
        lignes += [{"rang": rang, "cle_mutant": ident["mutants"][rang],
                    "resultat": r} for rang, r in sorted(deja.items())]
        _durable(chemin, "".join(json.dumps(l, ensure_ascii=False) + "\n"
                                 for l in lignes))
        self._sortie = open(chemin, "a", encoding="utf-8")

    def inscrire(self, rang: int, resultat: dict) -> None:
        self._sortie.write(json.dumps(
            {"rang": rang, "cle_mutant": self.ident["mutants"][rang],
             "resultat": resultat}, ensure_ascii=False) + "\n")
        self._sortie.flush()
        os.fsync(self._sortie.fileno())

    def fermer(self) -> None:
        self._sortie.close()


def representatif(mutations: list, par_portee: int) -> list:
    """UN ÉCHANTILLON COURT ET RÉPARTI (Vincent, 2026-11-22 : « une sélection représentative […] réellement court ») :
    par portée, `par_portee` fichiers mutés pris à pas réguliers sur toute la liste, et la première mutation de
    chacun. Toujours le même, dans l'ordre du catalogue ; il mesure l'outil et sa durée, jamais une campagne."""
    choisis = []
    for scope in SCOPES:
        fichiers = list(dict.fromkeys(m["file"] for m in mutations if m.get("scope", "machine") == scope))
        if not fichiers:
            continue
        pas = len(fichiers) / min(par_portee, len(fichiers))
        retenus = {fichiers[int(i * pas)] for i in range(min(par_portee, len(fichiers)))}
        premiers = {}
        for m in mutations:
            if m.get("scope", "machine") == scope and m["file"] in retenus:
                premiers.setdefault(m["file"], m)
        choisis += premiers.values()
    return sorted(choisis, key=lambda m: next(i for i, x in enumerate(mutations) if x is m))


def projection(resultats: list, catalogue: list, travailleurs: int, socle_secondes: float) -> dict:
    """LA DURÉE DE LA CAMPAGNE COMPLÈTE, TIRÉE DE L'ÉCHANTILLON : par portée, la durée moyenne d'une mutation mesurée
    fois le nombre de mutations du catalogue, sur les travailleurs, plus les socles. Chaque mutation rejoue toute la
    suite de sa portée : la moyenne de l'échantillon vaut pour les autres."""
    par = {}
    for scope in SCOPES:
        vues = [r["secondes"] for r in resultats if r.get("scope", "machine") == scope]
        n = sum(1 for m in catalogue if m.get("scope", "machine") == scope)
        if vues and n:
            par[scope] = {"mutations": n, "secondes_moyennes": round(sum(vues) / len(vues), 1)}
    secondes = socle_secondes + sum(p["mutations"] * p["secondes_moyennes"] for p in par.values()) / travailleurs
    return {"par_portee": par, "travailleurs": travailleurs, "socle_secondes": round(socle_secondes, 1),
            "secondes": round(secondes, 1), "heures": round(secondes / 3600, 2)}


def _socles(racines: list, timeout: float) -> dict:
    """LES SOCLES, CÔTE À CÔTE : chaque arbre vert avant mutation, dans ses deux portées. En série, six arbres
    coûtaient près d'une heure avant la première mutation (dev box, 2026-11-22 : 9 min 30 par arbre) ; le contrôle est
    le même, sa durée celle d'un arbre. Rend le résultat de la portée « machine » de l'arbre 0 et la durée."""
    sorties, pannes = [None] * len(racines), [None] * len(racines)
    depart = time.monotonic()

    def un(numero: int, root: Path) -> None:
        try:
            #: UN SOCLE PAR PORTÉE : la suite d'une mutation du chemin d'ordre est verte avant elle, elle aussi
            vert = _suite(root, timeout=timeout, scope="order_path")
            if vert["fallen"]:
                raise SystemExit(f"l'arbre {numero} n'est pas vert AVANT mutation (chemin d'ordre) : "
                                 f"{vert['fallen']}")
            sorties[numero] = _suite(root, timeout=timeout)
            if sorties[numero]["fallen"]:
                raise SystemExit(
                    f"l'arbre {numero} n'est pas vert AVANT mutation — une "
                    f"campagne sur un rouge ne mesure rien : "
                    f"{sorties[numero]['fallen']}")
        except CampagneIndeterminee as exc:
            #: LE SOCLE, PAS UNE MUTATION. Dire « la mutation n'est ni
            #: tuée ni survivante » ici serait faux d'un mot dans le
            #: fichier même qui sert de diagnostic : aucune mutation
            #: n'a été appliquée.
            pannes[numero] = CampagneIndeterminee(
                f"la suite de RÉFÉRENCE n'a pas pu être mesurée sur "
                f"l'arbre {numero} — {exc}. Aucune mutation n'a été "
                f"appliquée : la campagne n'a rien commencé")
        except BaseException as exc:                     # noqa: BLE001
            pannes[numero] = exc
    fils = [threading.Thread(target=un, args=(n, r), daemon=True) for n, r in enumerate(racines)]
    for f in fils:
        f.start()
    _attendre(fils)
    for panne in pannes:
        if panne is not None:
            raise panne
    return {"clean": sorties[0], "secondes": time.monotonic() - depart}


def run(timeout: float = DELAI_SUITE, echantillon: int = 0,
        travailleurs: int = 1, journal: "Path | None" = None, par_portee: int = 0) -> dict:
    problems = stale_anchors()
    if problems:
        raise SystemExit("ANCRES PÉRIMÉES :\n  " + "\n  ".join(problems))
    if not 1 <= travailleurs <= TRAVAILLEURS_MAX:
        raise SystemExit(
            f"travailleurs = {travailleurs} : le plafond est "
            f"{TRAVAILLEURS_MAX}, et le plancher 1")

    with tempfile.TemporaryDirectory() as tmp:
        racines = [_tree(Path(tmp) / f"t{n}") for n in range(travailleurs)]
        #: L'ÉCHANTILLON : les PREMIÈRES, dans l'ordre — essais comparables ; ou RÉPARTI sur les fichiers des deux
        #: portées (`--per-scope`), pour valider l'outil et chiffrer la campagne complète
        au_programme = (representatif(MUTATIONS, par_portee) if par_portee
                        else MUTATIONS[:echantillon] if echantillon else MUTATIONS)
        #: LA CLÉ AVANT LE SOCLE : la suite de référence peut écrire dans
        #: l'arbre, et c'est l'arbre tel que copié qui est exécuté.
        ident = identite(racines, au_programme, timeout,
                         f"par_portee:{par_portee}" if par_portee else echantillon, travailleurs)
        #: LE SOCLE EST VÉRIFIÉ PAR ARBRE. Un arbre qui ne serait pas vert
        #: invaliderait tout ce que son travailleur mesure, et rien ne le
        #: dirait : ses mutations tomberaient toutes, et elles passeraient
        #: pour détectées.
        socles = _socles(racines, timeout)
        clean = socles["clean"]

        deja, ecrivain = {}, None
        if journal is not None:
            deja, refus = reprendre(journal, ident, au_programme)
            if refus:
                print(f"REPRISE REFUSÉE — {'; '.join(refus)} : campagne "
                      f"complète", file=sys.stderr)
            elif deja:
                print(f"REPRISE : {len(deja)} mutant(s) déjà terminé(s) sur "
                      f"{len(au_programme)}, entrées identiques")
            ecrivain = Journal(journal, ident, deja)
        depart = time.monotonic()
        try:
            results = _repartir(au_programme, racines, timeout, depart,
                                deja, ecrivain and ecrivain.inscrire,
                                ident["fichiers_mutes"])
        finally:
            if ecrivain is not None:
                ecrivain.fermer()

    # ET LE VERDICT PRODUIT EST VÉRIFIÉ AVANT D'ÊTRE RENDU.
    #
    # Le garde de l'incident du 2026-09-06 — un résumé pytest illisible à
    # cause de la couleur — s'applique ICI, sur ce qu'on vient de mesurer,
    # et pas sur l'artefact d'entrée : celui-là est précisément ce qu'on
    # remplace, et l'y opposer laisserait le dépôt coincé avec un chiffre
    # faux qu'on ne pourrait plus corriger. Le contrôle porte donc sur la
    # SORTIE, où il est utile, et `check_anchors()` le refait sur le
    # fichier publié à chaque exécution de la suite. Même fonction dans les
    # deux cas.
    illisibles = _unreadable(results)
    if illisibles:
        raise SystemExit(
            "VERDICT ILLISIBLE dans la campagne qu'on vient de mesurer — "
            "rien n'est écrit :\n  " + "\n  ".join(illisibles))

    survivors = [r for r in results if not r["detected"]]
    return {"generated": datetime.datetime.now(datetime.timezone.utc)
            .strftime("%Y-%m-%dT%H:%M:%SZ"),
            # Le contenu EXACT de ce qui a été muté. Un numéro de commit ne
            # dirait rien : l'artefact est produit avant que la livraison
            # soit committée. Ces empreintes se revérifient à tout moment.
            #
            # SHA-256 COMPLET, PAS UN PRÉFIXE. Le stocker tronqué obligeait
            # à écrire « sha256 » en parlant de 64 bits — une affirmation
            # fausse d'un mot, dans le fichier même qui sert de preuve.
            # L'ENSEMBLE MESURÉ EST DÉRIVÉ DE L'ENSEMBLE MUTÉ, jamais
            # écrit à la main. La liste manuelle a déjà dérivé une fois :
            # `safety.py` est entré dans la campagne avec le lot L2 et
            # n'est pas entré ici, si bien que le test de fraîcheur —
            # qui n'itère que sur les clés PRÉSENTES — ne pouvait rien
            # exiger de ce fichier. Un « 0 survivante » qui ne couvre pas
            # mécaniquement l'un des fichiers mutés n'est pas une preuve
            # pour lui. `test_every_mutated_file_is_a_measured_file` rend
            # désormais l'omission impossible.
            "measured_on": {
                canonical(f): hashlib.sha256(
                    (REPO / f).read_bytes()).hexdigest()
                for f in sorted({m["file"] for m in au_programme})},
            "base_commit": subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=REPO,
                capture_output=True, text=True).stdout.strip(),
            "suites": [c for c in CARRIED if c.startswith("tests/test_")],
            "clean_run": clean["summary"],
            #: CE QUI A PRODUIT CE RAPPORT. Sans ces champs, deux
            #: rapports se comparent sans qu'on sache ce qui les
            #: distingue — et un échantillon se lirait comme une
            #: campagne complète qui aurait perdu des mutations.
            "mode": "séquentiel" if travailleurs == 1
                    else f"{travailleurs} travailleurs",
            "travailleurs": travailleurs,
            "echantillon": (f"{par_portee} fichier(s) par portée" if par_portee else echantillon) or None,
            #: TUÉES, ERREURS, SURVIVANTES — comptées à part ; une erreur n'est pas une preuve de détection
            "issues": {i: sum(1 for r in results if r.get("issue") == i) for i in ("tuée", "erreur", "survivante")},
            #: LA CAMPAGNE COMPLÈTE, CHIFFRÉE DEPUIS CE QUI VIENT D'ÊTRE MESURÉ
            "projection": projection(results, MUTATIONS, travailleurs, socles["secondes"]),
            "environnement": environnement(),
            "mutations": len(results),
            "survivors": len(survivors),
            #: LA DURÉE DE LA CAMPAGNE, À L'HORLOGE MURALE — pas la
            #: somme des durées par mutation.
            #:
            #: Les deux coïncident en séquentiel, et SEULEMENT là. À six
            #: travailleurs, la somme vaut six fois le travail accompli
            #: pendant le même temps : publier cette somme sous le nom
            #: `secondes` ferait annoncer 405 s pour une campagne qui a
            #: duré 77 s, et le « gain » se lirait à l'envers. Trouvé au
            #: checkpoint des vingt, sur cette livraison même.
            #:
            #: `secondes` garde donc son sens d'origine — le temps écoulé —
            #: et la somme du travail est publiée à part, sous son nom.
            "secondes": round(time.monotonic() - depart, 1),
            "secondes_de_travail": round(
                sum(r["secondes"] for r in results), 1),
            #: UNE CAMPAGNE REPRISE LE DIT, et `secondes` ne couvre alors
            #: que sa dernière séance.
            **({"reprise": {"mutants_repris": len(deja)}} if deja else {}),
            "results": results}


def _demonter_proprement(numero, _cadre):
    """UN `SIGTERM` DOIT DÉROULER LES `finally`, pas tuer sur place.

    Le gestionnaire par défaut de Python termine le processus sans
    dépiler : les `finally` qui arrêtent le groupe et restaurent le
    fichier muté ne tourneraient jamais, et la campagne laisserait
    derrière elle un `pytest` vivant sur un arbre muté. `KeyboardInterrupt`
    déroule déjà ; `SIGTERM` doit faire pareil.
    """
    raise KeyboardInterrupt(f"signal {numero} reçu — démontage")


def _armer_le_demontage() -> None:
    """Posé par `main()`, et par tout ce qui lance une suite bornée.

    Une fonction à part, et pas deux lignes dans `main()` : une garantie
    qu'on ne peut pas armer depuis un test est une garantie qu'on ne peut
    pas éprouver.
    """
    signal.signal(signal.SIGTERM, _demonter_proprement)


def main() -> int:
    _armer_le_demontage()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="vérifie seulement que les ancres s'appliquent")
    parser.add_argument("--timeout-seconds", type=float, default=DELAI_SUITE,
                        help="délai maximal d'UNE suite (défaut : "
                             f"{DELAI_SUITE} s). Le dépasser rend la "
                             "campagne INDÉTERMINÉE, jamais un verdict")
    parser.add_argument("--per-scope", type=int, default=0, metavar="N",
                        help="un ESSAI réparti : N fichiers mutés par portée, la première mutation de chacun — "
                             "valide l'outil et chiffre la campagne complète ; il ne publie pas l'officiel")
    parser.add_argument("--sample", type=int, default=0, metavar="N",
                        help="ne mesurer que les N PREMIÈRES mutations du "
                             "catalogue, dans l'ordre. Un essai, jamais "
                             "une campagne : il ne publie pas l'officiel")
    parser.add_argument("--workers", type=int, default=1, metavar="N",
                        help=f"mesurer sur N arbres isolés (1 à "
                             f"{TRAVAILLEURS_MAX}). Le verdict ne change "
                             f"pas : seules les durées changent")
    parser.add_argument("--out", type=Path, default=None, metavar="CHEMIN",
                        help="écrire le rapport LÀ plutôt que dans "
                             "l'artefact officiel")
    args = parser.parse_args()
    if args.sample < 0:
        parser.error("--sample ne prend pas un nombre négatif")

    if args.check:
        problems = check_anchors()
        for line in problems:
            print(line)
        return 1 if problems else 0

    #: UN ESSAI NE PUBLIE JAMAIS L'OFFICIEL, ET IL LE DIT.
    #:
    #: Un échantillon n'est pas une campagne : publier ses vingt lignes à
    #: la place de trois cent treize détruirait la seule mesure complète
    #: qu'on possède, et le fichier ne dirait pas qu'il a rétréci. Le refus
    #: est ici, avant la mesure, pas après — découvrir qu'on ne peut pas
    #: publier après une heure de campagne serait une heure perdue.
    if (args.sample or args.per_scope) and args.out is None:
        print("REFUS : --sample et --per-scope sont des ESSAIS, ils ne publient pas l'artefact "
              "officiel. Nommer une sortie avec --out.", file=sys.stderr)
        return 2
    if args.sample and args.per_scope:
        parser.error("--sample ou --per-scope, pas les deux")
    destination = args.out or ARTEFACT

    journal = journal_de(destination)
    try:
        report = run(timeout=args.timeout_seconds,
                     echantillon=args.sample,
                     travailleurs=args.workers, journal=journal, par_portee=args.per_scope)
    except CampagneIndeterminee as exc:
        #: L'ARTEFACT OFFICIEL N'EST PAS TOUCHÉ, ET SON FORMAT NON PLUS.
        #:
        #: Le schéma publié décrit des campagnes COMPLÈTES : y glisser un
        #: état partiel ferait lire « campagne » à un fragment, et les
        #: tests de fraîcheur — qui n'itèrent que sur les clés présentes —
        #: ne pourraient plus rien exiger. Le diagnostic va donc dans une
        #: sortie TEMPORAIRE, sur un chemin distinct, que rien ne lit.
        DIAGNOSTIC.parent.mkdir(parents=True, exist_ok=True)
        DIAGNOSTIC.write_text(json.dumps(
            {"campagne": "INDÉTERMINÉE", "pourquoi": str(exc),
             "quand": datetime.datetime.now(datetime.timezone.utc)
             .strftime("%Y-%m-%dT%H:%M:%SZ"),
             "artefact_officiel": "intact — non remplacé"},
            ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"\nCAMPAGNE INDÉTERMINÉE — {exc}", file=sys.stderr)
        print(f"diagnostic : {DIAGNOSTIC}", file=sys.stderr)
        print(f"artefact officiel INTACT : {ARTEFACT}", file=sys.stderr)
        print(f"reprise : relancer la même commande repart du premier "
              f"mutant non terminé si aucune entrée n'a changé ({journal})",
              file=sys.stderr)
        return 2

    publier(report, destination)
    #: PUBLIÉ, DONC TERMINÉ : un journal survivant ferait « reprendre » une
    #: campagne qui n'a plus rien à faire.
    journal.unlink(missing_ok=True)
    quoi = (f"mutations (ÉCHANTILLON de {len(MUTATIONS)})" if args.sample
            else "mutations")
    travail = report.get("secondes_de_travail", report["secondes"])
    detail = (f" ({travail} s de travail sur {report['travailleurs']} "
              f"travailleurs)" if report.get("travailleurs", 1) > 1 else "")
    print(f"\n{report['mutations']} {quoi}, "
          f"{report['survivors']} survécue(s) en {report['secondes']} s"
          f"{detail} — {destination}")
    erreurs = (report.get("issues") or {}).get("erreur", 0)
    if erreurs:
        print(f"{erreurs} mutation(s) en ERREUR — rien n'a échoué, des tests ne se sont pas installés : non évaluées, "
              f"à adjuger avant toute conclusion (`issue` dans {destination})")
    return code_de_sortie(report)


def code_de_sortie(report: dict) -> int:
    """0 seulement sans survivante ET sans erreur (revue Codex de 11dcf29c, P2) : une mutation en erreur n'a pas été
    évaluée, une campagne qui en compte ne se termine pas en succès — publiée telle que mesurée, comme les survivantes."""
    return 1 if report["survivors"] or (report.get("issues") or {}).get("erreur", 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
