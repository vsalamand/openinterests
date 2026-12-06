"""THE JOURNEY'S « H4 NOOP PROBE » (`scripts/signer/testnet_journey.py`, gesture 0; framing 65, H4), without a browser
or a network: it signs through the product's signer and sends a noop — never anything else —, only to Hyperliquid
Testnet's exchange, only in the run that `OI_JOURNEY_GO=1` allows; each answer kept verbatim. Its run in a real browser
over Hyperliquid's double: `test_dry_h4_probe_alone` (`OI_JOURNEY_DRY=1`, by hand)."""
from __future__ import annotations

import importlib.util
import io
import json
import re
import urllib.error
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("testnet_journey_probe", REPO / "scripts" / "signer" / "testnet_journey.py")
J = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(J)

SIG = {"r": "0x1", "s": "0x2", "v": 27}


def test_the_exchange_is_testnet_s_written_in_the_script():
    assert J.EXCHANGE == "https://api.hyperliquid-testnet.xyz/exchange"
    assert J.NOOP == {"type": "noop"}


@pytest.mark.parametrize("bad", (
    {"action": {"type": "order", "orders": [], "grouping": "na"}, "nonce": 1, "signature": SIG, "vaultAddress": None,
     "expiresAfter": 2},
    {"action": {"type": "noop", "x": 1}, "nonce": 1, "signature": SIG, "vaultAddress": None, "expiresAfter": 2},
    {"action": {"type": "noop"}, "nonce": 1, "signature": SIG, "vaultAddress": "0x" + "ab" * 20, "expiresAfter": 2},
    {"action": {"type": "noop"}, "nonce": "1", "signature": SIG, "vaultAddress": None, "expiresAfter": 2},
    {"action": {"type": "noop"}, "nonce": 1, "signature": SIG, "vaultAddress": None, "expiresAfter": 2, "more": 1},
    {"action": {"type": "noop"}, "nonce": 1, "signature": SIG, "vaultAddress": None},
))
def test_anything_but_a_noop_is_never_sent(bad, monkeypatch):
    monkeypatch.setattr(J.urllib.request, "urlopen", lambda *a, **k: pytest.fail("sent"))
    with pytest.raises(J.Stop, match="noop and nothing else"):
        J.testnet_exchange(bad)


class _Answer(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_a_noop_goes_to_testnet_s_exchange_its_answer_kept_verbatim(monkeypatch):
    seen = []

    def urlopen(req, timeout):
        seen.append((req.full_url, req.get_method(), json.loads(req.data)))
        return _Answer(b'{"status":"ok","response":{"type":"default"}}')
    monkeypatch.setattr(J.urllib.request, "urlopen", urlopen)
    payload = J.noop_payload(5, 6, SIG)
    got = J.testnet_exchange(payload)
    assert got == {"http": 200, "body": '{"status":"ok","response":{"type":"default"}}'}
    assert seen == [(J.EXCHANGE, "POST", {"action": {"type": "noop"}, "nonce": 5, "signature": SIG,
                                          "vaultAddress": None, "expiresAfter": 6})]

    def refused(req, timeout):
        raise urllib.error.HTTPError(J.EXCHANGE, 422, "x", {}, io.BytesIO(b"Failed to deserialize the JSON body"))
    monkeypatch.setattr(J.urllib.request, "urlopen", refused)
    assert J.testnet_exchange(payload) == {"http": 422, "body": "Failed to deserialize the JSON body"}

    def down(req, timeout):
        raise OSError("unreachable")
    monkeypatch.setattr(J.urllib.request, "urlopen", down)
    got = J.testnet_exchange(payload)
    assert got["http"] is None and "unreachable" in got["error"]


def test_the_three_answers_judged_only_against_what_hyperliquid_documents():
    ok = json.dumps(J.DOCUMENTED_OK)
    err = '{"status":"err","response":"anything"}'
    a = lambda case, body, http=200: {"case": case, "http": http, "body": body}  # noqa: E731
    assert J.probe_problems([a("fresh nonce", ok), a("same nonce again", err), a("expired", err)]) == []
    got = J.probe_problems([a("fresh nonce", err), a("same nonce again", ok), a("expired", ok)])
    assert [g.split(":")[0] for g in got] == ["fresh nonce", "same nonce again", "expired"]
    assert "unanswered" in J.probe_problems([{"case": "expired", "http": None, "body": None, "error": "x"}])[0]


def test_the_real_run_sends_nothing_without_the_go():
    (mark,) = [m for m in J.test_testnet_journey.pytestmark if m.name == "skipif"]
    if not (J.APP and J.GO) or J.DRY:
        assert mark.args[0] is True
    assert "send=testnet_exchange" in (REPO / "scripts" / "signer" / "testnet_journey.py").read_text()


# -- the gesture, its page and its signer doubled -------------------------------------------------------------------

class _Route:
    def __init__(self):
        self.given = None

    def fulfill(self, status, content_type, body, headers):
        self.given = (status, json.loads(body), headers)


class _Page:
    """The asset page as the probe asks it: « Testnet price » shown or not; the product's signer by message — its fetch
    of the action answered by the route the probe set (the browser's), its checks of that action, its signature."""

    def __init__(self, ctx, testnet=True, refuse=None, throw=None):
        self.ctx, self.testnet, self.refuse, self.throw, self.signed = ctx, testnet, refuse, throw, []

    def evaluate(self, js, arg=None):
        if js == J.SHOWN:
            return {"testnet": self.testnet}
        if js == J.SIGNER_ORIGIN:
            return "https://signer.example"
        assert js == J.ASK_SIGNER and arg["id"].startswith("oj-")
        if arg["type"] == "address":
            return {"result": "0x" + "a9" * 20}
        assert arg["type"] == "sign" and arg["shown"] == ["noop"]
        if self.throw is not None and len(self.signed) == self.throw:
            raise RuntimeError("Execution context was destroyed")
        url = f"https://testnet.example/api/orders/prepared?id={arg['prep']}"
        (handler,) = [h for pattern, h in self.ctx.routes if pattern.fullmatch(url)]
        route = _Route()
        handler(route)
        status, p, headers = route.given
        assert status == 200 and headers["Access-Control-Allow-Origin"] == "https://signer.example"
        assert p["action"] == {"type": "noop"} and p["isMainnet"] is False and p["account"] == arg["account"]
        assert p["agent"] == "0x" + "a9" * 20
        if self.refuse is not None and len(self.signed) == self.refuse:
            return {"error": "expiresAfter out of bounds"}
        self.signed.append(p)
        return {"result": dict(SIG, r=hex(len(self.signed)))}


class _Ctx:
    def __init__(self):
        self.routes = []

    def route(self, pattern, handler):
        assert isinstance(pattern, re.Pattern)
        self.routes.append((pattern, handler))

    def unroute(self, pattern, handler):
        self.routes.remove((pattern, handler))


def _journey(page_kw=None, send=True, evidence=None, tmp=None):
    ctx = _Ctx()
    j = J.Journey.__new__(J.Journey)
    j.evidence = evidence or (tmp / "h4.jsonl" if tmp else None)
    j.ctx, j.origin, j.account, j.results, j.log = ctx, "https://testnet.example", J.D2.lower(), [], lambda *a: None
    j.page = _Page(ctx, **(page_kw or {}))
    j.sent = []
    j.send = (lambda payload: j.sent.append(payload) or {"http": 200, "body": json.dumps(
        J.DOCUMENTED_OK if len(j.sent) == 1 else {"status": "err", "response": "observed"})}) if send else None
    return j


def test_the_probe_signs_three_noops_and_sends_them_in_order(monkeypatch, tmp_path):
    now = [1_800_000_000_000]
    monkeypatch.setattr(J, "_ms", lambda: now[0])
    monkeypatch.setattr(J.time, "sleep", lambda s: now.__setitem__(0, now[0] + int(s * 1000)))
    j = _journey(tmp=tmp_path)
    r = j.h4_probe()
    assert r["verdict"] == "PASS", r["problems"]
    assert [p["action"] for p in j.sent] == [{"type": "noop"}] * 3
    assert j.sent[0] == j.sent[1] and j.sent[2]["nonce"] > j.sent[0]["nonce"]
    assert j.sent[2]["expiresAfter"] + J.PAST_BY_MS <= r["probe"][2]["sent_at_ms"]
    assert [a["case"] for a in r["probe"]] == ["fresh nonce", "same nonce again", "expired"]
    assert r["probe"][1]["body"] == '{"status": "err", "response": "observed"}'          # verbatim
    assert j.ctx.routes == []                                   # the one URL answered by the browser, then let go
    assert len(j.page.signed) == 2                              # the same signed noop sent twice, never signed again


def test_a_signature_refused_sends_nothing_after_it(monkeypatch, tmp_path):
    j = _journey({"refuse": 0}, tmp=tmp_path)
    r = j.h4_probe()
    assert j.sent == [] and r["verdict"] == "FAIL" and "the signer refused" in r["problems"][0]


def test_not_testnet_no_noop_and_without_an_exchange_the_probe_is_skipped(tmp_path):
    j = _journey({"testnet": False}, tmp=tmp_path)
    with pytest.raises(J.Stop, match="Testnet"):
        j.h4_probe()
    assert j.sent == [] and j.page.signed == []
    j = _journey(send=False, tmp=tmp_path)
    assert j.h4_probe()["verdict"] == "SKIPPED" and j.page.signed == []
    j = _journey()                                              # no evidence file given: skipped, nothing signed
    assert j.h4_probe()["verdict"] == "SKIPPED" and j.page.signed == [] and j.sent == []


def test_answers_already_received_survive_a_later_failure(monkeypatch, tmp_path):
    """Codex adversarial review of f5c3f957: the expired case's signature failing (the tab navigated) after two sends
    dropped both answers from the report — they are kept, verbatim, with the failure said."""
    j = _journey({"throw": 1}, tmp=tmp_path)
    r = j.h4_probe()
    assert len(j.sent) == 2 and [a["case"] for a in r["probe"]] == ["fresh nonce", "same nonce again"]
    assert r["probe"][0]["body"] == json.dumps(J.DOCUMENTED_OK) and r["verdict"] == "FAIL"
    assert any("Execution context was destroyed" in x for x in r["problems"]) and j.ctx.routes == []


def test_each_answer_is_on_disk_the_moment_it_is_received(tmp_path):
    """Codex adversarial review of fe922860: a failure of the journey AFTER the probe (outside it, before any report)
    lost its answers — each is appended to its own file as it arrives, before anything else runs."""
    kept = tmp_path / "h4.jsonl"
    j = _journey({"throw": 1}, evidence=kept)
    plain = j.send

    def send(payload):
        got = plain(payload)
        on_disk = kept.read_text().splitlines() if kept.exists() else []
        assert len(on_disk) == len(j.sent) - 1                             # the previous answer already on disk
        return got
    j.send = send
    j.h4_probe()
    lines = [json.loads(x) for x in kept.read_text().splitlines()]
    assert [x["case"] for x in lines] == ["fresh nonce", "same nonce again"]
    assert lines[0]["body"] == json.dumps(J.DOCUMENTED_OK) and lines[0]["http"] == 200
    assert lines[0]["agent"] == "0x" + "a9" * 20 and lines[0]["account"] == J.D2.lower()


def test_no_noop_sent_when_its_evidence_cannot_be_kept(tmp_path, monkeypatch):
    """Codex adversarial review of 2555b7bd: storage failing only after a send left that answer in memory alone — the
    file is opened before anything is signed or sent (unavailable: nothing sent); a write failing after an answer stops
    the run there, the answers received in the report."""
    j = _journey(evidence=Path("/dev/null/h4.jsonl"))
    with pytest.raises(J.Stop, match="unavailable"):
        j.h4_probe()
    assert j.sent == [] and j.page.signed == []
    j = _journey(tmp=tmp_path)
    monkeypatch.setattr(J.os, "fsync", lambda fd: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(J.Stop, match="not written"):
        j.h4_probe()
    assert len(j.sent) == 1 and j.results[-1]["probe"][0]["case"] == "fresh nonce"


def test_a_body_cut_short_or_not_utf8_is_kept_as_received(monkeypatch):
    """Codex adversarial review of 95814c71: the status read first, every byte received kept — cut short, its part and
    the cut said; not UTF-8, its bytes in base64."""
    import http.client

    class Cut(_Answer):
        def read(self, *a):
            raise http.client.IncompleteRead(b'{"status":"er', 20)
    monkeypatch.setattr(J.urllib.request, "urlopen", lambda req, timeout: Cut(b""))
    got = J.testnet_exchange(J.noop_payload(5, 6, SIG))
    assert got["http"] == 200 and got["body"] == '{"status":"er' and "IncompleteRead" in got["error"]
    assert "not read whole" in J.probe_problems([dict(got, case="expired")])[0]
    monkeypatch.setattr(J.urllib.request, "urlopen", lambda req, timeout: _Answer(b"\xff\xfe"))
    got = J.testnet_exchange(J.noop_payload(5, 6, SIG))
    assert got == {"http": 200, "body": None, "body_base64": "//4="}
