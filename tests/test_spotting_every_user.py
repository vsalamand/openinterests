"""EVERY USER GETS SPOTTING (epic-spotting-notifications, story 7.4; technical design AD-1, AD-4, AD-10, AD-11; mock-ups of
framing 95-spotting-notifications): each account links its own chat through the product's bot, by a 43-character token
kept as its hash, one use, 15 minutes, bound by the approval service alone before its approver's filter and written
inside the token's own account; its alerts on at linking, off in one tap; each account's alerts to its own chat only;
a refusal shown with Telegram's reason; `checked` open to every account only while the 1h serving switch is on."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone

import pytest

from openinterests.account import files as af
from openinterests.app import notifications_page as npage
from openinterests.app import ui
from openinterests.execution.l4 import service as S
from openinterests.spotting import limits as lm
from openinterests.spotting import link
from openinterests.spotting import live as lv
from openinterests.spotting import run as sr
from openinterests.spotting import send as sd
from openinterests.spotting import store
from openinterests.spotting import texts as tx
from tests.l4_telegram_double import AppelNonDeclare
from tests.test_l4_service import ENV, INCONNU, VINCENT, DoubleAvecLecture, Scene
from tests.test_l4_emission import CHAT as ADMIS, JETON

A = "0x2e50c1d9a4b7e83f02a5d6c4b1e9f7a3c8d06ba7"
B = "0x" + "cd" * 20
T0 = int(datetime(2026, 12, 21, 10, 14, tzinfo=timezone.utc).timestamp() * 1000)
MIN = 60_000
STRANGER_CHAT = 777_001


@pytest.fixture(autouse=True)
def _mainnet(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")


def _folder(root, address):
    d = af.account_root(root, address, "mainnet")
    d.mkdir(parents=True, exist_ok=True)
    return d


def _profile(root, address, doc=None):
    p = _folder(root, address) / "profile.json"
    if doc is not None:
        p.write_text(json.dumps(doc))
    return json.loads(p.read_text()) if p.exists() else {}


# -- the token -------------------------------------------------------------------------------------------------------

def test_each_link_s_token_is_43_characters_kept_as_its_hash_alone_while_it_holds(tmp_path):
    """Adversarial review of 9a11eb6b, 3: a second render (a reload, a second tab) never kills the link the first one
    drew: every unexpired token's hash kept, at most `link.PENDING_MOST`, an expired one dropped at the next issue."""
    d = _folder(tmp_path, A)
    first, second = link.issue(d, T0), link.issue(d, T0 + 1)
    assert len(first) == len(second) == 43 and first != second
    assert all(link.TOKEN.fullmatch(t) for t in (first, second))
    kept = json.loads((d / "spotting" / "link-token.json").read_text())
    assert kept == {"pending": [{"sha256": hashlib.sha256(first.encode()).hexdigest(), "at_ms": T0},
                                {"sha256": hashlib.sha256(second.encode()).hexdigest(), "at_ms": T0 + 1}]}
    assert first not in json.dumps(kept) and second not in json.dumps(kept)
    third = link.issue(d, T0 + 15 * MIN)
    assert [p["at_ms"] for p in json.loads((d / "spotting" / "link-token.json").read_text())["pending"]] == \
        [T0 + 1, T0 + 15 * MIN]
    for i in range(10):
        link.issue(d, T0 + 15 * MIN + i)
    assert len(json.loads((d / "spotting" / "link-token.json").read_text())["pending"]) == link.PENDING_MOST
    link.note_bot(tmp_path, "OpenInterestsBot")
    assert link.url(link.bot(tmp_path), third) == f"https://t.me/OpenInterestsBot?start={third}"


def test_two_renders_within_15_minutes_the_first_link_still_binds_once(tmp_path):
    """Adversarial review of 9a11eb6b, 3: the page drawn twice; the first link binds; the second, then, binds nothing
    (one link per account: every pending token spent at the bind)."""
    link.note_bot(tmp_path, "OpenInterestsBot")
    _folder(tmp_path, B)
    tokens = [re.search(r"start=([A-Za-z0-9_-]{43})", npage.card_of(tmp_path, B, T0 + i * MIN)).group(1)
              for i in range(2)]
    assert tokens[0] != tokens[1]
    assert link.bind(tmp_path, tokens[0], STRANGER_CHAT, T0 + 3 * MIN) == B.lower()
    assert link.bind(tmp_path, tokens[1], STRANGER_CHAT + 1, T0 + 4 * MIN) is None
    assert link.chat(_profile(tmp_path, B)) == STRANGER_CHAT


def test_an_unknown_token_creates_no_file_in_any_account_folder(tmp_path):
    """Adversarial review of 9a11eb6b, 2: an unauthenticated `/start <43 characters>` looks only at the folders holding a
    pending token: no `spotting/` folder, no lock file, no lock taken anywhere else."""
    for who in (A, B):
        _profile(tmp_path, who, {"allocated_usd": "1"})
    before = sorted(str(p) for p in tmp_path.rglob("*"))
    assert link.bind(tmp_path, "A" * 43, STRANGER_CHAT, T0) is None
    assert sorted(str(p) for p in tmp_path.rglob("*")) == before


def test_without_bot_json_the_page_offers_no_link(tmp_path):
    _folder(tmp_path, A)
    html = npage.card_of(tmp_path, A, T0)
    assert "t.me" not in html and '<button type="button" class="abt go" disabled>Connect Telegram</button>' in html
    #: A NAME TELEGRAM NEVER GIVES IS NEVER WRITTEN, NOR READ
    assert not link.note_bot(tmp_path, "x y") and link.bot(tmp_path) is None


# -- the approval service's branch -------------------------------------------------------------------------------------

class Double(DoubleAvecLecture):
    """The strict double, its chat check opened to the chats a test names (`chats`), `getMe` declared; every send kept
    with its chat."""

    def __init__(self, *, chats=(), **kw):
        super().__init__(jeton=JETON, chat=ADMIS, **kw)
        self.chats, self.sent = {ADMIS, *chats}, []

    def _verifie(self, verbe, jeton, chat=None):
        if chat is not None and chat not in self.chats:
            raise AppelNonDeclare(f"{verbe} : chat {chat!r} non déclaré")
        super()._verifie(verbe, jeton, None)

    def send_message(self, jeton, chat, texte, **kw):
        got = super().send_message(jeton, chat, texte, **kw)
        self.sent.append((chat, texte))
        return got

    def get_me(self, jeton):
        self._verifie("get_me", jeton)
        return {"id": 1, "is_bot": True, "username": "OpenInterestsBot"}


def _service(tmp_path, clock, double):
    scene = Scene(tmp_path)
    cfg = scene.config({**ENV, S.MOMENTUM: str(tmp_path / "root")})
    return S.Service(cfg, transport=double,
                     now=lambda: datetime.fromtimestamp(clock["ms"] / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))


def _start(n, text, *, chat=STRANGER_CHAT, kind="private", username="vincent", from_id=None):
    return {"update_id": 900 + n, "message": {"message_id": 50 + n, "text": text, "chat": {"id": chat, "type": kind},
                                              "from": {"id": from_id or chat, "username": username}}}


def test_a_stranger_s_start_binds_the_token_s_account_alone_and_his_scan_reaches_no_verb(tmp_path):
    """Adversarial 1 (AD-11): the token's account alone bound, to the stranger's chat; `/scan` from the same stranger
    ignored, no approval verb reached, nothing sent."""
    root = tmp_path / "root"
    token = link.issue(_folder(root, A), T0)
    _folder(root, B)
    link.issue(_folder(root, B), T0)
    clock, tg = {"ms": T0 + 2 * MIN}, Double(chats=[STRANGER_CHAT])
    service = _service(tmp_path, clock, tg)
    assert service.traiter(_start(1, f"/start {token}"))["verdict"] == "linked"
    assert link.telegram(_profile(root, A)) == {"chat_id": STRANGER_CHAT, "linked_at_ms": T0 + 2 * MIN,
                                                "username": "vincent"}
    assert link.telegram(_profile(root, B)) is None and (_folder(root, B) / "spotting" / "link-token.json").exists()
    assert tg.sent == [(STRANGER_CHAT, tx.linked(A))]
    before = list(tg.appels)
    for text in ("/scan", "/web", f"/scan {token}", "/start", f"/start {token} x"):
        assert service.traiter(_start(2, text, from_id=INCONNU)) is None
    assert tg.appels == before
    #: THE APPROVER'S OWN VERBS UNCHANGED
    assert service.traiter(_start(3, "/scan", chat=ADMIS, from_id=VINCENT))["verdict"] == "scan"


def test_a_token_binds_once_never_after_15_minutes_and_a_refusal_sends_nothing(tmp_path):
    """Adversarial 2 (AD-11): the same token twice, the first binds, the second nothing; a token sent at 15 min 1 s,
    nothing; no message for either refusal; a group chat, nothing."""
    root = tmp_path / "root"
    clock, tg = {"ms": T0 + MIN}, Double(chats=[STRANGER_CHAT, STRANGER_CHAT + 1])
    service = _service(tmp_path, clock, tg)
    token = link.issue(_folder(root, A), T0)
    assert service.traiter(_start(1, f"/start {token}", kind="group")) is None
    assert service.traiter(_start(2, f"/start {token}"))["verdict"] == "linked"
    assert service.traiter(_start(3, f"/start {token}", chat=STRANGER_CHAT + 1)) is None
    assert link.chat(_profile(root, A)) == STRANGER_CHAT and len(tg.sent) == 1
    late = link.issue(_folder(root, B), T0)
    clock["ms"] = T0 + 15 * MIN + 1_000
    assert service.traiter(_start(4, f"/start {late}", chat=STRANGER_CHAT + 1)) is None
    assert link.telegram(_profile(root, B)) is None and len(tg.sent) == 1
    #: A TOKEN NEVER ISSUED
    assert service.traiter(_start(5, "/start " + "A" * 43)) is None and len(tg.sent) == 1
    #: SPENT ONCE LATE TOO: never bound afterwards
    clock["ms"] = T0 + MIN
    assert service.traiter(_start(6, f"/start {late}", chat=STRANGER_CHAT + 1)) is None


def test_bind_writes_inside_the_token_s_account_while_the_loop_runs_under_the_configured_one(tmp_path):
    """Adversarial 3 (AD-11): `notifications.telegram` and `spotting.on` written in the token's account folder only."""
    root = tmp_path / "root"
    _profile(root, B, {"allocated_usd": "500"})
    _profile(root, A, {"allocated_usd": "10000", "notifications": {"mode": "close", "times": [], "days": ["Mon"]},
                       "spotting": {"limits": [{"at_ms": 1, "day_loss_pct": "2", "trades_per_day": None}]}})
    token = link.issue(_folder(root, A), T0)
    with af.account(B):
        assert link.bind(root, token, STRANGER_CHAT, T0 + MIN) == A
    assert _profile(root, B) == {"allocated_usd": "500"}
    doc = _profile(root, A)
    assert doc["allocated_usd"] == "10000" and doc["notifications"]["mode"] == "close"
    assert doc["notifications"]["telegram"] == {"chat_id": STRANGER_CHAT, "linked_at_ms": T0 + MIN}
    assert doc["spotting"]["on"] is True and doc["spotting"]["limits"][0]["day_loss_pct"] == "2"
    #: THE RECAPS SAVED AFTER, THE CHAT KEPT
    from openinterests.ideas import recaps
    with af.account(A):
        recaps.write(root, {"mode": "close"}, at_ms=T0 + 2 * MIN)
    assert link.chat(_profile(root, A)) == STRANGER_CHAT


def test_the_linking_message_is_the_validated_text(tmp_path):
    assert tx.linked(A) == ("<b>Connected</b> · 0x2e50…6ba7\nWatchlist alerts on · each 1h close\n\n"
                            "🧹 Swept\n💥 Broke and held\n🔄 Funding flipped")
    assert tx.direction_words(tx.linked(A)) == []


def test_the_service_writes_the_bot_s_name_from_get_me_at_its_start(tmp_path):
    clock, tg = {"ms": T0}, Double()
    service = _service(tmp_path, clock, tg)
    assert service.noter_le_bot() == "OpenInterestsBot" and link.bot(tmp_path / "root") == "OpenInterestsBot"
    #: A DOUBLE WITHOUT `getMe`, OR A FAILURE: nothing written, the service goes on
    plain = _service(tmp_path / "b", clock, DoubleAvecLecture(jeton=JETON, chat=ADMIS))
    assert plain.noter_le_bot() is None and link.bot(tmp_path / "b" / "root") is None


def test_the_transport_asks_get_me():
    from openinterests.execution.l4 import telegram_transport as T
    asked = []
    got = T.TransportTelegram(poster=lambda url, payload, timeout: asked.append((url, payload)) or
                              {"ok": True, "result": {"username": "OpenInterestsBot"}}).get_me("1:x")
    assert got == {"username": "OpenInterestsBot"} and asked == [("https://api.telegram.org/bot1:x/getMe", {})]


# -- one way to a chat, on and off -------------------------------------------------------------------------------------

def test_chat_of_is_the_account_s_own_linked_chat_the_operator_s_until_he_links(tmp_path):
    env = {sd.OPERATOR_ENV: A, sd.CHAT_ENV: "4242"}
    _folder(tmp_path, A)
    assert sd.chat_of(tmp_path, A, env, "mainnet") == 4242
    assert sd.chat_of(tmp_path, B, env, "mainnet") is None
    _profile(tmp_path, B, {"notifications": {"telegram": {"chat_id": 99, "linked_at_ms": T0}}})
    _profile(tmp_path, A, {"notifications": {"telegram": {"chat_id": 55, "linked_at_ms": T0}}})
    assert sd.chat_of(tmp_path, B, env, "mainnet") == 99 and sd.chat_of(tmp_path, A, env, "mainnet") == 55


def test_checked_opens_to_every_account_only_while_the_1h_switch_is_on(tmp_path):
    lm.note_followed(tmp_path, A)
    assert lv.checked(tmp_path, A) and not lv.checked(tmp_path, B)
    lm.note_followed(tmp_path, A, every=True)
    assert lv.checked(tmp_path, A) and lv.checked(tmp_path, B) and not lv.checked(tmp_path, None)
    #: THE COUNTERS JOB WRITES THE FOLLOWED ACCOUNT, NEVER THE RUN'S CHOICE
    lm.note_followed(tmp_path, A)
    assert lv.checked(tmp_path, B)
    lm.note_followed(tmp_path, A, every=False)
    assert not lv.checked(tmp_path, B)
    assert not lv.every_account(tmp_path, {})
    assert lv.every_account(tmp_path, {"OI_MARKETS_WS_1H_SERVE": "on"})
    (tmp_path / "markets-ws").mkdir()
    (tmp_path / "markets-ws" / "serve-off-1h.json").write_text("{}")
    assert not lv.every_account(tmp_path, {"OI_MARKETS_WS_1H_SERVE": "on"})


class Strict:
    """A Telegram double that answers each declared chat and fails on any other (AD-10's test)."""

    def __init__(self, chats, refuse=None):
        self.chats, self.calls, self.refuse = set(chats), [], dict(refuse or {})

    def __call__(self, token, payload, *, timeout=None):
        assert payload["chat_id"] in self.chats, f"a call to an undeclared chat {payload['chat_id']}"
        self.calls.append(payload)
        if payload["chat_id"] in self.refuse:
            raise sd.Refused(403, self.refuse[payload["chat_id"]])
        return {"message_id": len(self.calls)}


def _run(tmp_path, *, every, watch, chats, tg, profiles=(), at=None):
    from tests import test_spotting_run as tr
    for address, doc in profiles:
        _profile(tmp_path, address, doc)

    def alerts(address):
        doc = lm.profile_doc(af.account_root(tmp_path, address, "mainnet"))
        return link.on(doc, followed=address == tr.OP), link.since(doc)
    x, _, clock = tr._inputs(tmp_path, at=at or tr.CLOSE + 5 * MIN, watch=watch, tg=tg)
    x.accounts = lambda: list(watch)
    x.every = lambda: every
    x.alerts = alerts
    x.chat = lambda a: sd.chat_of(tmp_path, a, {sd.CHAT_ENV: str(tr.CHAT)}, "mainnet")
    x.candles = lambda coin: tr._bars()
    return sr.run(tmp_path, x, net="mainnet", base=tr.BASE), clock


def _linked(chat, at=0, on=True):
    return {"notifications": {"telegram": {"chat_id": chat, "linked_at_ms": at}}, "spotting": {"on": on, "on_at_ms": at}}


def test_each_account_s_alerts_reach_its_own_chat_only(tmp_path):
    """AD-10, SP-REQ-53: A and B linked, both watching SOL, A also ETH: A's chat gets SOL and ETH, B's SOL only; no call
    for A to B's chat (the double fails on an undeclared one)."""
    from tests import test_spotting_run as tr
    tg = Strict([11, 22])
    line, _ = _run(tmp_path, every=True, watch={tr.OP: [], A: ["SOL", "ETH"], B: ["SOL"]}, chats=None, tg=tg,
                   profiles=[(A, _linked(11)), (B, _linked(22))])
    by = {c["chat_id"]: c["text"] for c in tg.calls}
    assert set(by) == {11, 22} and len(tg.calls) == 2
    assert "<b>SOL</b>" in by[11] and "<b>ETH</b>" in by[11]
    assert "<b>SOL</b>" in by[22] and "ETH" not in by[22]
    assert set(line["coins"]) == {"SOL", "ETH"}


def test_switch_off_the_run_reads_the_operator_s_watchlist_alone_and_sends_others_nothing(tmp_path):
    """AD-4: while the 1h switch is off, `checked` stays the followed account's: B's ETH is not read, B is sent nothing
    (never a partial alert list read as quiet)."""
    from tests import test_spotting_run as tr
    tg = Strict([tr.CHAT, 22])
    line, _ = _run(tmp_path, every=False, watch={tr.OP: ["SOL"], B: ["SOL", "ETH"]}, chats=None, tg=tg,
                   profiles=[(B, _linked(22))])
    assert line["coins"] == ["SOL"] and [c["chat_id"] for c in tg.calls] == [tr.CHAT]
    assert not (af.account_root(tmp_path, B, "mainnet") / "spotting").exists()


def test_off_sends_nothing_and_no_chat_sends_nothing_nor_logs(tmp_path):
    """SP-REQ-51, SP-REQ-54, SP-REQ-75: B off, C with no chat: both watchlists read (their Home marks hold), neither
    sent nor logged."""
    from tests import test_spotting_run as tr
    C = "0x" + "ee" * 20
    tg = Strict([22])
    line, _ = _run(tmp_path, every=True, watch={tr.OP: [], B: ["SOL"], C: ["ETH"]}, chats=None, tg=tg,
                   profiles=[(B, _linked(22, on=False)), (C, {"allocated_usd": "1"})])
    assert tg.calls == [] and set(line["coins"]) == {"SOL", "ETH"}
    for who in (B, C):
        assert not (af.account_root(tmp_path, who, "mainnet") / "spotting").exists()
    assert lv.checked(tmp_path, C)


def test_an_event_whose_window_closed_before_the_link_is_never_logged(tmp_path):
    """`link.since`: an account linked after the close's window, its catch-up is no fate of its (no « dropped late »)."""
    from decimal import Decimal as D
    from tests import test_spotting_run as tr
    tg = Strict([22])
    first, _ = _run(tmp_path, every=True, watch={tr.OP: [], B: ["SOL"]}, chats=None, tg=tg,
                    profiles=[(B, {"allocated_usd": "1"})])
    assert first["events"] == 1 and tg.calls == []
    more = tr._bars() + [{"t": tr.CLOSE, "o": D(100), "h": D(101), "l": D(99), "c": D(100), "v": D(1)}]
    _profile(tmp_path, B, _linked(22, at=tr.CLOSE + 16 * MIN))
    x, _, _ = tr._inputs(tmp_path, at=tr.CLOSE + tr.H + 5 * MIN, watch={tr.OP: [], B: ["SOL"]}, tg=tg)
    x.accounts, x.every, x.candles = (lambda: [tr.OP, B]), (lambda: True), (lambda coin: more)
    x.alerts = lambda a: (link.on(lm.profile_doc(af.account_root(tmp_path, a, "mainnet"))),
                          link.since(lm.profile_doc(af.account_root(tmp_path, a, "mainnet"))))
    x.chat = lambda a: sd.chat_of(tmp_path, a, {}, "mainnet")
    second = sr.run(tmp_path, x, net="mainnet", base=tr.BASE)
    assert second["dropped"] == [] and tg.calls == []
    assert not (af.account_root(tmp_path, B, "mainnet") / "spotting" / "log-2026-12.jsonl").exists()


def test_a_refusal_keeps_telegram_s_reason_and_the_page_shows_it_with_reconnect(tmp_path):
    """SP-REQ-17: a 403 « Forbidden: bot was blocked by the user » at 09:02: « Refused 09:02 UTC », « Telegram: bot
    blocked », « Reconnect », a new link."""
    from tests import test_spotting_run as tr
    tg = Strict([22], refuse={22: "Forbidden: bot was blocked by the user"})
    line, _ = _run(tmp_path, every=True, watch={tr.OP: [], B: ["SOL"]}, chats=None, tg=tg,
                   profiles=[(B, _linked(22))])
    assert line["refused"] == [{"coin": "SOL", "kind": "reclaim", "reason": "403"}]
    folder = af.account_root(tmp_path, B, "mainnet")
    [refused] = [x for x in store._lines(folder / "spotting" / "log-2026-12.jsonl") if x["fate"] == "refused"]
    assert refused["description"] == "Forbidden: bot was blocked by the user"
    link.note_bot(tmp_path, "OpenInterestsBot")
    html = npage.card_of(tmp_path, B, refused["t_ms"] + MIN)
    t = datetime.fromtimestamp(refused["t_ms"] / 1000, timezone.utc).strftime("%H:%M")
    assert f'<b class="neg">Refused {t} UTC</b><small>Telegram: bot blocked</small>' in html
    assert re.search(r'<a class="abt" href="https://t\.me/OpenInterestsBot\?start=[A-Za-z0-9_-]{43}"[^>]*>Reconnect</a>',
                     html)
    assert link.reason_words("Bad Request: chat not found") == "chat not found"
    assert link.reason_words("Bad Request: something") == "refused"


# -- the page, the menu, the switch ------------------------------------------------------------------------------------

def test_the_operator_whose_alerts_reach_the_s1_chat_is_connected_never_asked_to_connect(tmp_path):
    """The operator, his alerts already sent to the S1 chat (`OI_TG_CHAT_AGENT`): his card reads « Connected », never
    « Connect Telegram », his switch is live, his alerts unchanged; Reconnect after a refusal replaces that chat. The
    spotting jobs, which hold the chat, write only that it is in use (`followed.json`, `"s1": true`), never the chat;
    another account, or the operator once he links his own chat, as before."""
    from openinterests.app import web_decide as W  # noqa: F401
    from tests.test_momentum_profile import _desk
    env = {sd.OPERATOR_ENV: A, sd.CHAT_ENV: "4242"}
    link.note_bot(tmp_path, "OpenInterestsBot")
    _folder(tmp_path, A), _folder(tmp_path, B)
    assert sd.uses_s1(tmp_path, A, env, "mainnet") and not sd.uses_s1(tmp_path, B, env, "mainnet")
    assert not sd.uses_s1(tmp_path, A, {sd.OPERATOR_ENV: A}, "mainnet")
    lm.note_followed(tmp_path, A, s1=True)
    assert "4242" not in (tmp_path / lm.FOLLOWED).read_text()
    html = npage.card_of(tmp_path, A, T0)
    assert '<span class="e q">Connected</span>' in html and "Connect Telegram" not in html and "t.me" not in html
    assert " disabled" not in html and 'aria-checked="true">' in html
    assert not (_folder(tmp_path, A) / "spotting" / "link-token.json").exists()
    assert "Connect Telegram" in npage.card_of(tmp_path, B, T0)
    #: THE RUN AND THE COUNTERS JOB KEEP THE FLAG; THE RUN'S `every` KEEPS IT TOO
    lm.note_followed(tmp_path, A)
    lm.note_followed(tmp_path, A, every=True)
    assert lm.s1(tmp_path) and lm.every(tmp_path)
    #: HIS SWITCH: Off written in his own Profile, the run then sends him nothing
    desk = _desk(tmp_path)
    with af.serving(A):
        assert desk.set_alerts({"on": False}) == (200, {"ok": True, "on": False})
    with af.serving(B):
        assert desk.set_alerts({"on": False})[0] == 409
    doc = _profile(tmp_path, A)
    assert link.on(doc, followed=True) is False and sd.chat_of(tmp_path, A, env, "mainnet") == 4242
    #: A REFUSAL ON THE S1 CHAT: Reconnect, a new link; bound, his own chat replaces it and the flag goes
    _profile(tmp_path, A, {"spotting": {"on": True, "on_at_ms": T0}})
    store.log(_folder(tmp_path, A), {"t_ms": T0 + MIN, "event_id": "e", "fate": "refused", "coin": "SOL",
                                     "kind": "reclaim", "description": "Forbidden: bot was blocked by the user"})
    html = npage.card_of(tmp_path, A, T0 + 2 * MIN)
    token = re.search(r'href="https://t\.me/OpenInterestsBot\?start=([A-Za-z0-9_-]{43})"[^>]*>Reconnect<', html).group(1)
    assert "Telegram: bot blocked" in html
    assert link.bind(tmp_path, token, STRANGER_CHAT, T0 + 3 * MIN) == A
    assert sd.chat_of(tmp_path, A, env, "mainnet") == STRANGER_CHAT and not sd.uses_s1(tmp_path, A, env, "mainnet")
    #: ANOTHER OPERATOR NAMED: the flag is the followed account's only
    lm.note_followed(tmp_path, B, s1=True)
    assert "Connect Telegram" not in npage.card_of(tmp_path, B, T0) and lm.followed(tmp_path) == B.lower()
    lm.note_followed(tmp_path, B, s1=False)
    assert not lm.s1(tmp_path) and "Connect Telegram" in npage.card_of(tmp_path, B, T0)


def test_the_spotting_jobs_write_whether_the_s1_chat_is_in_use(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "machine"))
    import spotting_counters
    _folder(tmp_path, A)
    env = {"OI_NETWORK": "mainnet", "OI_MOMENTUM_DIR": str(tmp_path), sd.OPERATOR_ENV: A, sd.TOKEN_ENV: "1:x",
           sd.CHAT_ENV: "4242"}
    reads = lambda root, n, clock, sleep: (None, None, lambda: {"weight": 0, "waited_s": 0})  # noqa: E731
    spotting_counters.main(env, clock=lambda: T0 / 1000, sleep=lambda s: None, call=Strict([]), reads=reads)
    assert lm.s1(tmp_path) and lm.followed(tmp_path) == A.lower()
    spotting_counters.main({k: v for k, v in env.items() if k != sd.CHAT_ENV}, clock=lambda: T0 / 1000,
                           sleep=lambda s: None, call=Strict([]), reads=reads)
    assert not lm.s1(tmp_path)


def test_the_card_s_states_as_drawn(tmp_path):
    link.note_bot(tmp_path, "OpenInterestsBot")
    d = _folder(tmp_path, B)
    html = npage.card_of(tmp_path, B, T0)
    assert re.search(r'<a class="abt go" href="https://t\.me/OpenInterestsBot\?start=[A-Za-z0-9_-]{43}"', html)
    assert html.count(" disabled") == 2 and "Last alert" not in html and 'class="arow off"' in html and 'aria-checked="false"' in html
    _profile(tmp_path, B, {"notifications": {"telegram": {"chat_id": 22, "linked_at_ms": T0, "username": "vincent"}},
                           "spotting": {"on": True, "on_at_ms": T0}})
    html = npage.card_of(tmp_path, B, T0 + MIN)
    assert ">Connected</span>" in html and "@" not in html and "t.me" not in html and " disabled" not in html
    assert 'aria-checked="true">' in html and "Last alert" not in html
    store.log(d, {"t_ms": T0 + 48 * MIN, "event_id": "e", "fate": "sent", "coin": "SOL", "kind": "reclaim"})
    html = npage.card_of(tmp_path, B, T0 + 60 * MIN)
    assert '<span class="e">11:02 UTC</span>' in html
    assert '<span class="e">21 Dec, 11:02 UTC</span>' in npage.card_of(tmp_path, B, T0 + 24 * 60 * MIN)
    _profile(tmp_path, B, {"notifications": {"telegram": {"chat_id": 22, "linked_at_ms": T0}},
                           "spotting": {"on": False}})
    html = npage.card_of(tmp_path, B, T0 + 60 * MIN)
    assert ">Connected</span>" in html and 'aria-checked="false">' in html
    assert "Last alert" not in html and 'data-sheet="nfirst"' in html


def test_alerts_off_then_on_never_hide_a_refusal_nor_its_reconnect(tmp_path):
    """The last alert counted since the last switch: off then on hid « Refused » and « Reconnect » while the bot was still
    blocked. A refusal stands until an alert leaves or the chat is linked again; one sent still counts since the switch."""
    link.note_bot(tmp_path, "OpenInterestsBot")
    d = _folder(tmp_path, B)
    chat = {"notifications": {"telegram": {"chat_id": 22, "linked_at_ms": T0}}}
    said = lambda on, at, now: (_profile(tmp_path, B, {**chat, "spotting": {"on": on, "on_at_ms": at}}),       # noqa: E731
                                npage.card_of(tmp_path, B, now))[1]
    store.log(d, {"t_ms": T0 + MIN, "event_id": "e", "fate": "sent", "coin": "SOL", "kind": "reclaim"})
    assert "Last alert" not in said(True, T0 + 2 * MIN, T0 + 3 * MIN)
    store.log(d, {"t_ms": T0 + 4 * MIN, "event_id": "f", "fate": "refused", "coin": "SOL", "kind": "reclaim",
                  "description": "Forbidden: bot was blocked by the user"})
    for on in (False, True):
        html = said(on, T0 + 5 * MIN, T0 + 6 * MIN)
        assert ">Reconnect</a>" in html and "Telegram: bot blocked" in html, on
    #: ONE SENT SINCE: nothing refused any more; LINKED AGAIN: the former chat's refusal is over
    store.log(d, {"t_ms": T0 + 7 * MIN, "event_id": "g", "fate": "sent", "coin": "SOL", "kind": "reclaim"})
    assert "Reconnect" not in said(True, T0 + 8 * MIN, T0 + 9 * MIN)
    store.log(d, {"t_ms": T0 + 10 * MIN, "event_id": "h", "fate": "refused", "coin": "SOL", "kind": "reclaim"})
    chat["notifications"]["telegram"]["linked_at_ms"] = T0 + 11 * MIN
    assert "Reconnect" not in said(True, T0 + 11 * MIN, T0 + 12 * MIN)


def test_every_account_s_page_its_card_alone_the_operator_s_with_its_recaps(tmp_path, monkeypatch):
    from openinterests.account import request
    monkeypatch.setattr(request, "no_trader", lambda: True)
    (tmp_path / "operator.json").write_text(json.dumps({"address": A}))
    _folder(tmp_path, A), _folder(tmp_path, B)
    with af.serving(B):
        other = npage.for_session(tmp_path, now_ms=T0)
    with af.serving(A):
        mine = npage.for_session(tmp_path, now_ms=T0)
    with af.serving(None):
        assert npage.for_session(tmp_path, now_ms=T0) is None
    assert 'id="nfal"' in other and "Opportunity recaps" not in other and 'id="nfstate"' not in other
    assert mine.index('id="nfal"') < mine.index("Opportunity recaps")
    assert 'aria-label="Back to Settings"' in other and 'data-title="Sent first"><p>1. Event types you traded most</p>' in other
    assert "Orders and alerts" not in other and "Orders and alerts" not in mine


def test_the_account_menu_shows_notifications_above_settings_for_every_account():
    with ui.account(B, 3):
        page = ui.shell("Markets", "Markets", "", network="Testnet")
    menu = re.search(r'<template id="oiacct" data-title="Account">(.*?)</template>', page).group(1)
    assert menu.index('<a class="srow anot" href="profile/notifications/"><span>Notifications</span>') \
        < menu.index('class="srow aset"')


def test_settings_shows_its_notifications_row_to_every_account(tmp_path):
    from openinterests.app import profile_page
    html = profile_page.account_settings(tmp_path, address=B)
    assert '<a class="arow" href="profile/notifications/"><span class="k">Notifications</span>' in html


def test_the_switch_writes_the_request_s_own_account_and_refuses_without_a_chat(tmp_path):
    from openinterests.app import web_decide as W
    from tests.test_momentum_profile import _desk
    desk = _desk(tmp_path)
    root = desk.service._momentum
    with af.serving(B):
        assert desk.set_alerts({"on": False})[0] == 409
        _profile(root, B, _linked(22, at=T0))
        assert desk.set_alerts({"on": "no"})[0] == 400
        code, got = desk.set_alerts({"on": False})
    assert code == 200 and got == {"ok": True, "on": False}
    assert _profile(root, B)["spotting"]["on"] is False and W.ALERTS_PATH == npage.ALERTS_PATH


def _counters_scene(tmp_path):
    """A, the operator, without a limit; B linked to chat 22, 2 % a day, losing 2.15 % by 11:00 (`LOSING`)."""
    import sys
    from decimal import Decimal as D
    from pathlib import Path
    from tests.test_spotting_counters import DAY, H as HH, Info
    from tests.test_spotting_quiet import LOSING
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "machine"))
    import spotting_counters
    _profile(tmp_path, A, {"allocated_usd": "10000"})
    _profile(tmp_path, B, {**_linked(22, at=DAY - HH), "allocated_usd": "10000",
                           "allocated_history": [{"at_ms": DAY - 30 * HH, "usd": "10000"}],
                           "spotting": {"on": True, "on_at_ms": DAY - HH,
                                        "limits": [{"at_ms": DAY - HH, "day_loss_pct": "2", "trades_per_day": None}]}})
    info = Info(**LOSING)
    reads = lambda root, n, clock, sleep: (info, lambda c, s: D("100000"), lambda: {"weight": 0, "waited_s": 0})  # noqa
    env = {"OI_NETWORK": "mainnet", "OI_MOMENTUM_DIR": str(tmp_path), sd.OPERATOR_ENV: A, sd.TOKEN_ENV: "123:abc",
           sd.CHAT_ENV: "4242"}
    return spotting_counters, env, reads, DAY, HH


def test_switch_off_the_counters_job_reads_and_notifies_the_followed_account_alone(tmp_path):
    """AD-4, guarantee 5 (adversarial review of 9a11eb6b, 1): while the 1h switch is off, the counters job reads the
    accounts `live.checked` reads, the followed one alone: B, linked, its limit reached, is never read nor told « No
    alerts until 00:00 UTC » for alerts it does not receive."""
    from openinterests.spotting import counters as ct
    job, env, reads, DAY, HH = _counters_scene(tmp_path)
    lm.note_followed(tmp_path, A, every=False)
    tg = Strict([])
    assert job.main(env, clock=lambda: (DAY + 11 * HH) / 1000, sleep=lambda s: None, call=tg, reads=reads) == 0
    assert tg.calls == [] and ct.lines(af.account_root(tmp_path, B, "mainnet"), "2026-12-17") == []
    runs = store._lines(tmp_path / "spotting" / "counters-runs-2026-12-17.jsonl")
    assert [r["address"] for r in runs] == [A]


def test_a_second_account_s_limit_reached_sends_its_notice_to_its_own_chat_and_nothing_for_the_operator(tmp_path):
    """SP-REQ-61, SP-REQ-76, AD-14: the switch on, the counters job reads every account with a limit; B's 2 % reached at
    11:00: its quiet notice to its own chat, its banner on its pages; the operator, without a limit, read nothing, sent
    nothing."""
    from openinterests.app import limits_view
    from openinterests.spotting import counters as ct
    spotting_counters, env, reads, DAY, HH = _counters_scene(tmp_path)
    lm.note_followed(tmp_path, A, every=True)
    tg = Strict([22])
    assert spotting_counters.main(env, clock=lambda: (DAY + 11 * HH) / 1000, sleep=lambda s: None, call=tg,
                                  reads=reads) == 0
    assert [c["chat_id"] for c in tg.calls] == [22] and "No alerts until 00:00 UTC" in tg.calls[0]["text"]
    assert ct.lines(af.account_root(tmp_path, A, "mainnet"), "2026-12-17") == []
    assert "No alerts until 00:00 UTC" in limits_view.for_page(tmp_path, B, DAY + 12 * HH, notifications=True)
    assert limits_view.for_page(tmp_path, A, DAY + 12 * HH, notifications=True) == ""
    runs = store._lines(tmp_path / "spotting" / "counters-runs-2026-12-17.jsonl")
    assert [(r["address"], r.get("skipped"), r.get("notice")) for r in runs] == [(A, "no limit", None),
                                                                                (B, None, "notice")]
    #: B'S ALERTS OFF: its notice never leaves
    _profile(tmp_path, B, {**_profile(tmp_path, B), "spotting": {**_profile(tmp_path, B)["spotting"], "on": False}})
    for p in (af.account_root(tmp_path, B, "mainnet") / "spotting").glob("log-*.jsonl"):
        p.unlink()
    tg2 = Strict([])
    spotting_counters.main(env, clock=lambda: (DAY + 11 * HH + 300) / 1000, sleep=lambda s: None, call=tg2, reads=reads)
    assert tg2.calls == []
