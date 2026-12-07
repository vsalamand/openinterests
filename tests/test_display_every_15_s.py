"""THE DISPLAY REFRESHED EVERY 15 s (Vincent, 2026-11-21: « Pour l'affichage, retiens un rafraîchissement toutes les 15
secondes plutôt que toutes les 3 secondes, sans requêtes qui s'accumulent. L'app n'a pas besoin d'un affichage en temps
réel. Conserve les lectures fraîches nécessaires aux gestes de trading, ainsi que le traitement des refus « Busy » et la
reprise du chargement. Vérifie que l'expiration des prix affichés reste cohérente avec cette cadence. »)

- the pages ask the desk to keep the display warm every 15 s, one ask at a time; the desk reads at most once in that
  time; a signed position's view is read again every 15 s, one at a time;
- a display read serves again for one cycle; a price the desk read, shown at once, lives two cycles unless the stream
  confirms it — never withdrawn before the stream had a whole cycle;
- a gesture never reads the display's cache (`test_asset_page_warm.test_a_press_still_reads_afresh`); « Busy » and the
  loading's resumption unchanged (`test_view_room_over_warm.py`)."""
from __future__ import annotations

import re


from openinterests.app import asset_page, ui
from openinterests.execution.l4 import service as S
from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

EVERY = 15_000


def test_the_cadence_and_the_prices_life_agree():
    assert S.DISPLAY_EVERY_MS == EVERY and S.TESTNET_FRESH_MS == EVERY
    #: THE DESK'S PACE A LITTLE SHORT OF THE PAGES': each page's ask refreshes, never one in two
    assert EVERY - 2_000 <= S.WARM_MS < EVERY
    #: A PRICE SERVED AT THE END OF ITS CYCLE STILL HAS A WHOLE CYCLE BEFORE IT IS WITHDRAWN; the stale bound beyond both
    assert ui.SEED_MS >= S.TESTNET_FRESH_MS + EVERY and S.DISPLAY_STALE_MS >= ui.SEED_MS
    #: THE SAME LIFE WHEREVER IT IS WRITTEN: the page's script and the page's own guard
    assert f"SEED_MS={ui.SEED_MS}," in ui.LIVE_JS and f"+{ui.SEED_MS}-(N.now-N.at)" in ui.SEED_GUARD


def test_the_pages_ask_every_15_s_one_at_a_time():
    warm = ui.LIVE_JS.split("THE PRICES KEPT WARM")[1].split("})();")[0]
    assert f"setInterval(ask,{EVERY})" in warm and "if(busy||" in warm and "busy=false;" in warm
    #: A SIGNED POSITION'S VIEW, ONE AT A TIME (`POLL`), every 15 s
    assert re.search(r"view\(\)\.then\(end,end\);\},(\d+)\);", asset_page.SCRIPT).group(1) == str(EVERY)


def test_an_account_s_state_read_for_a_page_stays_five_seconds_fresh():
    """The 15 s are the markets' display: an account's position or orders read for its page serve again 5 s only — a
    position just filled never waits a whole cycle beside a « filled » panel (`test_prepared_entry_wait_page`)."""
    assert S.ACCOUNT_FRESH_MS == 5_000 < S.TESTNET_FRESH_MS
