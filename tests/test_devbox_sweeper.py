"""The independent sweeper of the ephemeral dev machine deletes exactly what
outlived its lease — and nothing else — in the dev project only.

The Scaleway API is a STRICT double: an undeclared call fails the test, it
never answers something plausible."""
from __future__ import annotations

import importlib.util
import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
DEVBOX = REPO / "scripts" / "devbox"
_spec = importlib.util.spec_from_file_location("sweeper", DEVBOX / "sweeper.py")
sweeper = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sweeper)

NOW = 1_800_000_000
PROJECT = "11111111-2222-3333-4444-555555555555"
ZONE = "fr-par-1"
OLD = "2020-01-01T00:00:00.000000+00:00"
FRESH = "2027-01-15T08:00:00Z"                      # == NOW, untagged


class LectureNonDeclaree(BaseException):
    """Une lecture non déclarée fait ÉCHOUER le test, toujours."""


class StrictScaleway:
    def __init__(self, servers=(), ips=(), volumes=(), snapshots=(), broken=(),
                 instance_snapshots=(), images=()):
        inst, blk = f"/instance/v1/zones/{ZONE}", f"/block/v1alpha1/zones/{ZONE}"
        self.reads = {
            f"{inst}/servers?project={PROJECT}&per_page=100": {"servers": list(servers)},
            f"{inst}/ips?project={PROJECT}&per_page=100": {"ips": list(ips)},
            f"{blk}/volumes?project_id={PROJECT}&page_size=100": {"volumes": list(volumes)},
            f"{blk}/snapshots?project_id={PROJECT}&page_size=100": {"snapshots": list(snapshots)},
            f"{inst}/snapshots?project={PROJECT}&per_page=100": {"snapshots": list(instance_snapshots)},
            f"{inst}/images?project={PROJECT}&per_page=100": {"images": list(images)},
        }
        self.broken = set(broken)
        self.codes = {}        # chemin -> code HTTP rendu par la suppression
        self.absents = set()   # chemin dont une relecture dit « disparu »
        self.writes = []

    def __call__(self, method, path, body=None):
        if method == "GET":
            if path in self.broken:
                raise OSError("HTTP 500")
            if path in self.absents:
                raise HTTP(404)
            if path not in self.reads:
                # PAS une `Exception` : le code de production rattrape
                # `Exception` sur sa relecture, et avalait donc l'erreur de
                # test — la scène passait sans jamais relire.
                raise LectureNonDeclaree(f"undeclared read {path}")
            return self.reads[path]
        self.writes.append((method, path, body))
        if path in self.broken:
            raise OSError("HTTP 500")
        if path in self.codes:
            raise HTTP(self.codes[path])
        return {}


def server(ident, tags=(), created=OLD, state="running"):
    return {"id": ident, "tags": list(tags), "creation_date": created, "state": state}


def run(api):
    return sweeper.sweep_zone(ZONE, PROJECT, call=api, now=NOW)


def test_a_server_past_its_lease_is_terminated_with_its_ip_and_volumes():
    api = StrictScaleway(servers=[server("s1", [f"expires={NOW - 1}"])])
    run(api)
    assert api.writes == [("POST", f"/instance/v1/zones/{ZONE}/servers/s1/action",
                           {"action": "terminate"})]


def test_a_server_within_its_lease_is_left_alone_even_when_old():
    api = StrictScaleway(servers=[server("s1", ["oi-dev", f"expires={NOW + 60}"])])
    assert run(api) == ([], [])
    assert api.writes == []


def test_an_untagged_server_is_a_leak_once_past_the_default_lease():
    old = StrictScaleway(servers=[server("s1", ["other"])])
    run(old)
    assert [w[1] for w in old.writes] == [f"/instance/v1/zones/{ZONE}/servers/s1/action"]
    fresh = StrictScaleway(servers=[server("s2", [], created=FRESH)])
    run(fresh)
    assert fresh.writes == []


def test_an_unreadable_lease_falls_back_to_the_default_lease():
    api = StrictScaleway(servers=[server("s1", ["expires=tomorrow"])])
    run(api)
    assert len(api.writes) == 1


def test_a_stopped_server_is_deleted_since_terminate_refuses_it():
    api = StrictScaleway(servers=[server("s1", [f"expires={NOW - 1}"], state="stopped")])
    run(api)
    assert api.writes == [("DELETE", f"/instance/v1/zones/{ZONE}/servers/s1", None)]


def test_orphans_are_deleted_and_attached_objects_are_kept():
    api = StrictScaleway(
        ips=[{"id": "ip-free", "server": None}, {"id": "ip-used", "server": {"id": "s"}}],
        volumes=[{"id": "v-free", "status": "available", "references": []},
                 {"id": "v-used", "status": "in_use", "references": [{"id": "r"}]}],
        snapshots=[{"id": "snap"}])
    run(api)
    assert [(m, p.rsplit("/", 2)[-2:]) for m, p, _ in api.writes] == [
        ("DELETE", ["ips", "ip-free"]),
        ("DELETE", ["volumes", "v-free"]),
        ("DELETE", ["snapshots", "snap"]),
    ]


def test_one_failed_deletion_never_spares_the_others_and_is_reported(monkeypatch):
    inst = f"/instance/v1/zones/{ZONE}"
    api = StrictScaleway(servers=[server("s1", [f"expires={NOW - 1}"])],
                         ips=[{"id": "ip-free"}],
                         broken={f"{inst}/servers/s1/action",
                                 f"{inst}/servers/s1"})   # relecture en panne
    actions, failed = run(api)
    assert len(api.writes) == 2 and failed == [("server", "s1")]

    monkeypatch.setenv("SCW_PROJECT_ID", PROJECT)
    monkeypatch.setenv("SCW_SECRET_KEY", "not-a-key")
    monkeypatch.setenv("ZONES", ZONE)
    monkeypatch.setattr(sweeper, "sweep_zone", lambda z, p: (actions, failed))
    assert sweeper.main() == 1


@pytest.mark.parametrize("missing", ["SCW_PROJECT_ID", "SCW_SECRET_KEY"])
def test_the_sweeper_refuses_to_run_without_its_project_or_key(monkeypatch, missing):
    monkeypatch.setenv("SCW_PROJECT_ID", PROJECT)
    monkeypatch.setenv("SCW_SECRET_KEY", "not-a-key")
    monkeypatch.delenv(missing)
    monkeypatch.setattr(sweeper, "sweep_zone",
                        lambda *a: pytest.fail("swept without its project or key"))
    assert sweeper.main() == 2


@pytest.mark.parametrize("script", ["oi-dev.sh", "provision.sh"])
def test_the_devbox_shell_scripts_parse(script):
    assert subprocess.run(["bash", "-n", str(DEVBOX / script)]).returncode == 0


# ============================================================================
# THE MAC-SIDE COMMAND, AGAINST A STRICT FAKE `scw`
# ============================================================================

FAKE_SCW = r"""#!/bin/sh
# Strict double of the Scaleway CLI: an undeclared call fails loudly.
echo "$*" >> "$OI_FAKE_LOG"
case "$*" in
  "-p oi-dev instance server terminate srv-1 zone=fr-par-1 with-ip=true with-block=true") exit 0 ;;
  "-p oi-dev instance server get srv-1 zone=fr-par-1") [ -n "$FAKE_STUCK" ] || exit 1 ;;
  "-p oi-dev jobs definition list -o json") echo "${FAKE_JOBS:-[]}" ;;
  "-p oi-dev jobs run list job-definition-id=job-1 order-by=created_at_desc -o json")
    echo "[{\"state\": \"$FAKE_RUN\"}]" ;;
  "-p oi-dev config get default-project-id") echo proj-dev ;;
  "-p oi-dev config get secret-key") echo not-a-key ;;
  "-p oi-dev jobs definition create name=oi-dev-sweeper project-id=proj-dev "*) echo '{"id": "job-1"}' ;;
  "-p oi-dev jobs definition start job-1") echo '{}' ;;
  "-p oi-dev jobs definition update job-1 cpu-limit=100 "*) [ -z "$FAKE_UPDATE_FAILS" ] || exit 1 ;;
  "-p oi-dev instance server-type list zone=fr-par-1 -o json")
    echo '[{"name":"PRO2-S","hourly_price":{"currency_code":"EUR","units":0,"nanos":223380000}}]' ;;
  "-p oi-dev instance server list zone=fr-par-1 -o json"|\
  "-p oi-dev instance ip list zone=fr-par-1 -o json"|\
  "-p oi-dev block volume list zone=fr-par-1 -o json"|\
  "-p oi-dev block snapshot list zone=fr-par-1 -o json"|\
  "-p oi-dev instance snapshot list zone=fr-par-1 -o json"|\
  "-p oi-dev instance image list zone=fr-par-1 -o json") echo '[]' ;;
  *) echo "UNDECLARED scw call: $*" >&2; exit 99 ;;
esac
"""


@pytest.fixture
def mac(tmp_path, monkeypatch):
    bin_dir, state = tmp_path / "bin", tmp_path / "state"
    bin_dir.mkdir()
    state.mkdir()
    fake = bin_dir / "scw"
    fake.write_text(FAKE_SCW)
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    monkeypatch.setenv("OI_DEV_STATE", str(state))
    monkeypatch.setenv("OI_DEV_SETTLE", "0")
    monkeypatch.setenv("OI_FAKE_LOG", str(tmp_path / "scw.log"))
    monkeypatch.setenv("OI_DEV_POLL", "0")
    monkeypatch.setenv("OI_DEV_TRIES", "3")
    monkeypatch.setenv("FAKE_JOBS", '[{"name": "oi-dev-sweeper", "id": "job-1"}]')
    monkeypatch.setenv("FAKE_RUN", "succeeded")
    for var in ("FAKE_STUCK", "FAKE_UPDATE_FAILS"):
        monkeypatch.delenv(var, raising=False)
    return state


def oi_dev(*args):
    return subprocess.run(["bash", str(DEVBOX / "oi-dev.sh"), *args],
                          capture_output=True, text=True, timeout=60)


def test_the_session_cost_reads_the_api_price_object(mac):
    """The API serves the hourly price as money (units + nanos), not a
    float: 62 minutes are two started hours at 0.22338 + 0.005 EUR."""
    # the API's own shape: five fractional digits, which Python 3.9 refuses
    (mac / "created").write_text("2026-09-17T07:27:44.41975Z\n")
    (mac / "deleted").write_text("2026-09-17T08:29:44Z\n")
    done = subprocess.run(["bash", str(DEVBOX / "oi-dev.sh"), "cost"],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "lifetime 62 min, billed 2 h, cost 0.462 EUR" in done.stdout


def test_the_guard_s_own_down_is_not_killed_by_itself(mac, tmp_path):
    """On macOS `caffeinate` keeps the ORIGINAL pid for the command it runs,
    so the recorded guard pid is the very process that becomes `down` at the
    lease. Killing it would end `down` before its inventory."""
    (mac / "id").write_text("srv-1\n")
    done = subprocess.run(
        ["sh", "-c", 'echo $$ > "$OI_DEV_STATE/guard"; exec bash "$0" down',
         str(DEVBOX / "oi-dev.sh")], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert "project empty" in done.stdout
    assert (mac / "deleted").read_text().strip()


@pytest.mark.parametrize("jobs, run, why", [
    ("[]", "succeeded", "no sweeper"),
    ('[{"name": "oi-dev-sweeper", "id": "job-1"}]', "failed", "passage du balayeur 'failed'"),
])
def test_no_machine_is_created_while_the_sweeper_is_not_healthy(
        mac, tmp_path, monkeypatch, jobs, run, why):
    """The independent stop is what remains when the Mac sleeps: a missing
    or failing sweeper must be seen BEFORE a machine exists, not after."""
    monkeypatch.setenv("FAKE_JOBS", jobs)
    monkeypatch.setenv("FAKE_RUN", run)
    done = oi_dev("up", "30")
    assert done.returncode != 0 and why in done.stderr, done.stderr
    assert "server create" not in (tmp_path / "scw.log").read_text()


def test_down_gives_up_explicitly_on_a_server_that_never_disappears(mac, monkeypatch):
    (mac / "id").write_text("srv-1\n")
    monkeypatch.setenv("FAKE_STUCK", "1")
    done = oi_dev("down")
    assert done.returncode != 0
    assert "srv-1 still exists after 0 s" in done.stderr
    assert not (mac / "deleted").exists()


@pytest.mark.parametrize("run, ok", [("succeeded", True), ("failed", False)])
def test_the_sweeper_is_deployed_only_once_its_first_run_succeeds(mac, monkeypatch, run, ok):
    monkeypatch.setenv("FAKE_JOBS", "[]")
    monkeypatch.setenv("FAKE_RUN", run)
    done = oi_dev("sweeper-deploy")
    assert (done.returncode == 0) is ok, done.stderr
    assert ("ran once" in done.stdout) is ok
    assert ok or "first run failed" in done.stderr


INST = f"/instance/v1/zones/{ZONE}"


@pytest.mark.parametrize("broken, raises, failed", [
    ((), False, []),
    ({f"{INST}/snapshots/isnap"}, False, [("instance-snapshot", "isnap")]),
    ({f"{INST}/snapshots?project={PROJECT}&per_page=100"}, True, None),
])
def test_a_classic_instance_snapshot_is_swept_and_a_failure_stays_visible(broken, raises, failed):
    """`inventory` counts classic instance snapshots, so the sweeper must
    delete them too. A failed deletion is reported; a listing that cannot be
    read fails the pass instead of passing for an empty project."""
    api = StrictScaleway(instance_snapshots=[{"id": "isnap"}], broken=broken)
    if raises:
        with pytest.raises(OSError):
            run(api)
        assert api.writes == []
        return
    actions, errors = run(api)
    assert actions == [("instance-snapshot", "isnap")] and errors == failed
    assert api.writes == [("DELETE", f"{INST}/snapshots/isnap", None)]


@pytest.mark.parametrize("fails, run, ok, why", [
    ("", "succeeded", True, ""),
    ("1", "succeeded", False, ""),
    ("", "failed", False, "first run failed"),
])
def test_a_deployed_sweeper_is_updated_in_place_never_duplicated(
        mac, tmp_path, monkeypatch, fails, run, ok, why):
    """A fix to sweeper.py must reach the job already running: the existing
    definition is updated, no second job is created, and a failed update or
    a failed run after it is still a refusal."""
    monkeypatch.setenv("FAKE_UPDATE_FAILS", fails)
    monkeypatch.setenv("FAKE_RUN", run)
    done = oi_dev("sweeper-deploy")
    calls = (tmp_path / "scw.log").read_text()
    assert (done.returncode == 0) is ok, done.stderr
    assert why in done.stderr
    assert "jobs definition update job-1" in calls
    assert "jobs definition create" not in calls
    assert ("definition start" in calls) is (not fails)
    assert ("job-1 updated" in done.stdout) is ok


# ============================================================================
# UNE SESSION DE PLUSIEURS CAMPAGNES — ce que le balayeur doit distinguer
# ============================================================================
#
# La machine n'est plus détruite après chaque campagne : le balayeur doit
# donc distinguer une session VIVANTE (verrou et battement valides) d'une
# session ORPHELINE (propriétaire disparu), sans jamais laisser l'expiration
# absolue se prolonger.

def _session(ident, expires, campagne=None, battement=None, created=OLD):
    tags = ["oi-dev", f"expires={expires}"]
    if campagne:
        tags.append(f"campagne={campagne}")
    if battement is not None:
        tags.append(f"heartbeat={battement}")
    return server(ident, tags=tags, created=created)


def test_une_campagne_au_battement_valide_n_est_pas_supprimee():
    """PREUVE 8. Verrou posé, battement frais, bail non échu : la machine
    travaille — la supprimer perdrait une campagne en cours."""
    vivante = _session("srv-1", NOW + 600, campagne="c2", battement=NOW - 60)
    actions, _ = run(StrictScaleway(servers=[vivante]))
    assert actions == []


@pytest.mark.parametrize("battement,pourquoi", [
    (NOW - sweeper.ORPHELIN - 1, "battement figé"),
    ("illisible", "battement illisible"),
])
def test_une_session_orpheline_est_supprimee_par_le_balayeur(battement,
                                                             pourquoi):
    """PREUVE 7. Le propriétaire a disparu au milieu d'une campagne : la
    session ne survit pas jusqu'à son bail, elle est supprimée."""
    orpheline = _session("srv-1", NOW + 3600, campagne="c2",
                         battement=battement)
    api = StrictScaleway(servers=[orpheline])
    actions, errors = run(api)
    assert actions == [("server", "srv-1")] and errors == [], pourquoi
    assert api.writes[0][1].endswith("/servers/srv-1/action")


def test_un_bail_echu_l_emporte_sur_un_battement_frais():
    """L'expiration absolue ne se prolonge jamais en silence : un battement
    frais ne rachète pas un bail dépassé."""
    finie = _session("srv-1", NOW - 1, campagne="c2", battement=NOW)
    actions, _ = run(StrictScaleway(servers=[finie]))
    assert actions == [("server", "srv-1")]


def test_une_session_sans_campagne_vit_jusqu_a_son_bail():
    """Entre deux campagnes, la machine n'a ni verrou ni battement : elle
    reste jusqu'à son bail, et pas une minute de plus."""
    entre_deux = _session("srv-2", NOW + 600)
    assert run(StrictScaleway(servers=[entre_deux]))[0] == []


def test_volume_ip_snapshot_et_image_residuels_sont_detectes():
    """PREUVE 9. Une session réutilisée laisse plus de traces qu'une
    machine détruite aussitôt : chaque objet facturable orphelin est
    supprimé, l'image comprise."""
    api = StrictScaleway(
        ips=[{"id": "ip-1", "server": None}],
        volumes=[{"id": "vol-1", "status": "available", "references": []}],
        snapshots=[{"id": "snap-1"}], instance_snapshots=[{"id": "isnap-1"}],
        images=[{"id": "img-1"}])
    actions, errors = run(api)
    assert errors == []
    assert set(actions) == {("ip", "ip-1"), ("volume", "vol-1"),
                            ("snapshot", "snap-1"),
                            ("instance-snapshot", "isnap-1"),
                            ("image", "img-1")}
    assert (f"{INST}/images/img-1") in [chemin for _m, chemin, _b in api.writes]


# --- une ressource déjà disparue n'est pas un échec du passage (2026-09-18) ---
#
# Un passage marqué `failed` n'est pas un rapport : c'est un verrou. Le garde
# de `up` refuse toute machine tant que le dernier passage n'a pas réussi —
# donc une ressource supprimée entre l'inventaire et la suppression, la
# course la PLUS banale du balayeur, interdisait la session suivante.

class HTTP(OSError):
    def __init__(self, code):
        super().__init__(f"HTTP Error {code}")
        self.code = code


def test_une_ressource_disparue_entre_l_inventaire_et_la_suppression_reussit():
    inst = f"/instance/v1/zones/{ZONE}"
    api = StrictScaleway(servers=[server("s1", [f"expires={NOW - 1}"])],
                         ips=[{"id": "ip-free"}])
    api.codes = {f"{inst}/servers/s1/action": 404}
    actions, failed = run(api)
    assert failed == [] and len(api.writes) == 2


def test_un_refus_dont_la_ressource_existe_toujours_reste_un_echec():
    inst = f"/instance/v1/zones/{ZONE}"
    api = StrictScaleway(servers=[server("s1", [f"expires={NOW - 1}"])])
    api.codes = {f"{inst}/servers/s1/action": 400}
    api.reads[f"{inst}/servers/s1"] = {"server": server("s1")}
    assert run(api)[1] == [("server", "s1")]


def test_un_refus_sur_une_ressource_devenue_absente_atteint_l_objectif():
    """Le but est « plus rien de facturé », pas « l'appel a rendu 200 » : un
    code inconnu se tranche par une VÉRIFICATION, jamais par optimisme."""
    blk = f"/block/v1alpha1/zones/{ZONE}"
    api = StrictScaleway(volumes=[{"id": "v1", "status": "available",
                                   "references": []}])
    api.codes = {f"{blk}/volumes/v1": 400}
    api.absents = {f"{blk}/volumes/v1"}
    assert run(api)[1] == []
