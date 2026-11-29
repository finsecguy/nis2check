"""Web: country selection, national questions, dual citations, clocks and deadlines."""

import re
from contextlib import contextmanager

import pytest

pytest.importorskip("flask")

from nis2check.web import create_app  # noqa: E402

PASSWORD = "CorrectHorse12"
SETUP_TOKEN = "test-setup-token"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("NIS2CHECK_SETUP_TOKEN", SETUP_TOKEN)
    app = create_app(data_dir=tmp_path / "data", start_scheduler=False)
    app.config.update(WTF_CSRF_ENABLED=False, TESTING=True)
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def _admin(client):
    client.post("/setup", data=dict(
        org_name="Acme", name="Admin", email="admin@acme.sk", password=PASSWORD, password2=PASSWORD,
        token=SETUP_TOKEN,
    ))


def _country(client, code):
    return client.post("/organisation", data={"name": "Acme", "country": code, "frameworks": "nis2"})


def test_country_change_adds_the_national_domain(client):
    _admin(client)
    before = client.get("/assessment").data.decode()
    assert "National requirements" not in before
    saved = _country(client, "sk")
    assert saved.status_code == 302
    page = client.get("/assessment").data.decode()
    assert "National requirements (SK)" in page
    assert "sk-reg-01" in client.get("/assessment/NAT-SK").data.decode()


def test_report_shows_dual_citation_and_unverified_marker(client):
    _admin(client)
    _country(client, "cz")
    html = client.get("/report/view").data.decode()
    assert "Assessed against:" in html
    assert "264/2025" in html
    assert "NIS2 Art. 21(2)(a)" in html
    assert "unverified" not in html.lower()
    _country(client, "hu")
    hungary = client.get("/report/view").data.decode()
    assert "alapvető szervezet" in hungary or "Act LXIX of 2024" in hungary
    assert "unverified" not in hungary.lower()


def test_incident_page_names_the_national_authority(client):
    _admin(client)
    _country(client, "sk")
    created = client.post("/incidents/new", data={
        "title": "Outage", "detected_at": "2026-04-01T08:00", "summary": "Link down",
        "time_is_utc": "1",
    })
    page = client.get(created.headers["Location"]).data.decode()
    assert "Národný bezpečnostný úrad" in page
    assert "SK-CERT" in page
    assert "https://jiskb.nbu.gov.sk/" in page
    exported = client.post("/incidents/1/reports", data={
        "stage": "early_warning", "time_is_utc": "1",
        "submitted_at": "2026-04-01T09:00",
        "suspected_unlawful": "unknown", "cross_border": "no",
    })
    assert exported.status_code == 302
    markdown = client.get("/incidents/1/reports/1.md").data.decode()
    assert "Národný bezpečnostný úrad" in markdown
    assert "https://jiskb.nbu.gov.sk/" in markdown


def test_polish_dashboard_shows_the_april_2027_deadline(client):
    _admin(client)
    _country(client, "pl")
    page = client.get("/").data.decode()
    assert "3 Apr 2027" in page
    assert "National requirements (PL)" in client.get("/assessment").data.decode()


def test_hungarian_report_says_the_auditor_must_do_the_audit(client):
    _admin(client)
    _country(client, "hu")
    client.post("/language", data={"language": "en"})
    html = client.get("/report/view").data.decode()
    assert "Assessed against:" in html
    assert "SZTFH" in html
    assert "preparation material only" in html
    assert "An auditor registered with SZTFH must perform the cybersecurity audit." in html
    assert "unverified" not in html.lower()
    assert "National requirements (HU)" in client.get("/assessment").data.decode()


def _country_select(page: str) -> str:
    match = re.search(r'<select id="country".*?</select>', page, re.S)
    assert match, "country picker is missing"
    return match.group(0)


@contextmanager
def _fail_country(monkeypatch, code):
    from nis2check import jurisdictions as jur

    real = jur.references_acceptable

    def wrapped(jurisdiction, experimental=None):
        if jurisdiction.code == code:
            return False
        return real(jurisdiction, experimental)

    monkeypatch.setattr(jur, "references_acceptable", wrapped)
    jur._references_ok.cache_clear()
    try:
        yield
    finally:
        jur._references_ok.cache_clear()


def test_picker_lists_and_accepts_only_countries_that_pass(client, monkeypatch):
    _admin(client)
    with _fail_country(monkeypatch, "hu"):
        page = client.get("/organisation").data.decode()
        picker = _country_select(page)
        assert 'value="eu"' in picker
        assert 'value="sk"' in picker
        assert 'value="cz"' in picker
        assert 'value="pl"' in picker
        assert 'value="hu"' not in picker
        saved = _country(client, "sk")
        assert saved.status_code == 302
        rejected = _country(client, "hu")
        assert rejected.status_code == 302
        again = client.get("/organisation").data.decode()
        assert "Choose a country from the list." in again
        picker = _country_select(again)
        assert 'value="sk" selected' in picker
        assert "National requirements (HU)" not in client.get("/assessment").data.decode()
        assert "National requirements (SK)" in client.get("/assessment").data.decode()


def _saved_org(app):
    from nis2check.web.services import organisation

    org = organisation(app.extensions["nis2_db"]())
    return org.name, org.country_code


# Banner text for a saved Hungary whose citations no longer pass, in each UI language.
HU_UNAVAILABLE = {
    "en": "The national section for Hungary is unavailable.",
    "sk": "Vnútroštátna časť pre Maďarsko nie je k dispozícii.",
    "cs": "Vnitrostátní část pro Maďarsko není k dispozici.",
    "hu": "Magyarország nemzeti szakasza nem érhető el.",
    "pl": "Sekcja krajowa (Węgry) jest niedostępna.",
}


def test_rename_keeps_a_saved_country_that_is_no_longer_offered(client, app, monkeypatch):
    """The picker used to fall back to EU, so a later save wiped the stored country."""
    _admin(client)
    assert _country(client, "hu").status_code == 302
    client.post("/language", data={"language": "en"})
    with _fail_country(monkeypatch, "hu"):
        page = client.get("/organisation").data.decode()
        picker = _country_select(page)
        assert 'value="hu" selected' in picker
        assert 'value="eu" selected' not in picker
        selected = re.search(r'<option value="([^"]+)" selected>', picker).group(1)
        assert selected == "hu"

        renamed = client.post("/organisation", data={
            "name": "Renamed", "country": selected, "frameworks": "nis2",
        })
        assert renamed.status_code == 302
        assert _saved_org(app) == ("Renamed", "hu")
        kept = client.get("/organisation").data.decode()
        assert HU_UNAVAILABLE["en"] in kept
        assert 'value="hu" selected' in _country_select(kept)

        for lang, message in HU_UNAVAILABLE.items():
            assert client.post("/language", data={"language": lang}).status_code == 302
            for path in ("/organisation", "/report/view"):
                body = client.get(path).data.decode()
                assert message in body, path
                for other in HU_UNAVAILABLE.values():
                    if other != message:
                        assert other not in body, path
        client.post("/language", data={"language": "en"})

        with _fail_country(monkeypatch, "pl"):
            offered = _country_select(client.get("/organisation").data.decode())
            assert 'value="pl"' not in offered
            assert 'value="hu" selected' in offered
            rejected = client.post("/organisation", data={
                "name": "Renamed", "country": "pl", "frameworks": "nis2",
            })
            assert rejected.status_code == 302
            refused = client.get("/organisation").data.decode()
            assert "Choose a country from the list." in refused
            assert _saved_org(app) == ("Renamed", "hu")
            assert HU_UNAVAILABLE["en"] in refused

        switched = client.post("/organisation", data={
            "name": "Renamed", "country": "eu", "frameworks": "nis2",
        })
        assert switched.status_code == 302
        assert _saved_org(app) == ("Renamed", "eu")
        after = client.get("/organisation").data.decode()
        assert "Choose a country from the list." not in after
        for message in HU_UNAVAILABLE.values():
            assert message not in after
        picker = _country_select(after)
        assert 'value="eu" selected' in picker
        assert 'value="hu"' not in picker


def test_unavailable_saved_country_shows_a_banner(client, monkeypatch):
    _admin(client)
    assert _country(client, "pl").status_code == 302
    created = client.post("/incidents/new", data={
        "title": "Outage", "detected_at": "2026-04-01T08:00", "summary": "Link down",
        "time_is_utc": "1",
    })
    incident = created.headers["Location"]
    message = "The national section for Poland is unavailable."
    # The UI language follows Poland unless the user picks one. Pin English so
    # this check stays on the English sentence; the rename test covers the rest.
    client.post("/language", data={"language": "en"})
    with _fail_country(monkeypatch, "pl"):
        # Organisation (settings), report, incident list and detail, and the
        # dashboard, which is the page that lists national deadlines.
        for path in ("/organisation", "/report", "/report/view", "/incidents", incident, "/"):
            page = client.get(path).data.decode()
            assert message in page, path
        assert "3 Apr 2027" not in client.get("/").data.decode()
        picker = _country_select(client.get("/organisation").data.decode())
        assert 'value="pl" selected' in picker
        assert 'value="eu" selected' not in picker


def test_scope_wizard_shows_the_national_term(client):
    _admin(client)
    _country(client, "pl")
    page = client.post("/scope", data={
        "subsector_id": "electricity",
        "employees": "300",
        "annual_turnover_eur": "60000000",
        "balance_sheet_eur": "50000000",
    }).data.decode()
    assert "Essential entity / podmiot kluczowy" in page
