"""Country files: validation, and a national ref for every citation the app already uses."""

from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from nis2check.controls import load_catalogue
from nis2check.jurisdictions import (
    JurisdictionError,
    cited_articles,
    get_jurisdiction,
    load_jurisdiction,
    national_unavailable_message,
    offered_countries,
    parse_jurisdiction,
    references_acceptable,
    with_national,
)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "nis2check" / "data" / "jurisdictions"


def test_eu_has_no_overlay_and_unknown_codes_are_ignored():
    catalogue = load_catalogue()
    assert get_jurisdiction("eu") is None
    assert get_jurisdiction(None) is None
    assert get_jurisdiction("de") is None
    assert with_national(catalogue, None) is catalogue
    assert with_national(catalogue, get_jurisdiction("EU")) is catalogue


def test_cited_articles_are_mapped_for_every_country():
    cited = cited_articles()
    assert "Art. 20" in cited
    assert "Art. 21(2)(a)" in cited
    assert "Art. 23" in cited
    assert "Art. 2(1)" not in cited  # that string is built by the scope engine, not stored as a citation
    for code in ("sk", "cz", "hu", "pl"):
        jurisdiction = load_jurisdiction(code)
        missing = cited - set(jurisdiction.article_map)
        assert not missing, f"{code} is missing {sorted(missing)}"
        assert "Art. 2" in jurisdiction.article_map
        assert "Art. 3" in jurisdiction.article_map
        for article, ref in jurisdiction.article_map.items():
            assert ref.source_url, article


def test_unknown_article_key_fails(tmp_path):
    data = yaml.safe_load((DATA / "sk.yaml").read_text(encoding="utf-8"))
    data["article_map"]["Art. 99"] = {
        "ref": "§ 1",
        "title": "Nope",
        "source_url": "https://example.invalid",
        "verified": False,
    }
    with pytest.raises(JurisdictionError, match="unknown article key"):
        parse_jurisdiction(data, "sk")


def test_duplicate_question_id_and_missing_source_fail():
    data = yaml.safe_load((DATA / "cz.yaml").read_text(encoding="utf-8"))
    data["national_extras"].append(dict(data["national_extras"][0]))
    with pytest.raises(JurisdictionError, match="duplicate question id"):
        parse_jurisdiction(data, "cz")

    data = yaml.safe_load((DATA / "cz.yaml").read_text(encoding="utf-8"))
    data["article_map"]["Art. 20"].pop("source_url")
    with pytest.raises(JurisdictionError, match="source_url"):
        parse_jurisdiction(data, "cz")


def test_deadlines_and_sector_authorities_load():
    poland = load_jurisdiction("pl")
    dated = [item for item in poland.deadlines if item.date is not None]
    assert any(item.date.isoformat() == "2027-04-03" for item in dated)
    assert "energy" in poland.sector_authorities
    assert poland.sector_authorities["energy"].authority == "minister właściwy do spraw energii"
    assert any(note.id == "pl-fines" and note.scored is False for note in poland.notices)
    assert all(note.status != "under_review" for note in poland.notices)

    data = yaml.safe_load((DATA / "pl.yaml").read_text(encoding="utf-8"))
    data["sector_authorities"]["not_a_sector"] = {"authority": "X", "csirt": "Y"}
    with pytest.raises(JurisdictionError, match="unknown sector"):
        parse_jurisdiction(data, "pl")


def test_poland_terms_and_clocks_match_the_act():
    poland = load_jurisdiction("pl")
    assert poland.term_for("essential") == "podmiot kluczowy"
    assert poland.term_for("important") == "podmiot ważny"
    assert poland.article("Art. 23").ref.startswith("art. 11")
    assert poland.clocks.early_hours is None
    assert poland.clocks.verified is True
    assert poland.law.reporting_channel_url == ""
    assert all(ref.verified and ref.evidence_quote and ref.checked_against for ref in poland.article_map.values())
    assert all(question.verified and question.evidence_quote and question.checked_against for question in poland.extras)


def test_hungary_terms_and_clocks_match_the_act():
    hungary = load_jurisdiction("hu")
    assert hungary.term_for("essential") == "alapvető szervezet"
    assert hungary.term_for("important") == "fontos szervezet"
    assert hungary.article("Art. 3(1)(a)").ref == "1. § (4) f)"
    assert hungary.clocks.early_hours is None
    assert hungary.clocks.verified is True
    assert all(ref.verified and ref.evidence_quote and ref.checked_against for ref in hungary.article_map.values())


def test_slovakia_keeps_verified_paragraphs_it_confirmed():
    slovakia = load_jurisdiction("sk")
    reporting = slovakia.article("Art. 23")
    assert reporting is not None
    assert reporting.verified is True
    assert reporting.ref.startswith("§ 24")
    assert slovakia.clocks.further_days == 30
    assert slovakia.clocks.verified is True
    hygiene = slovakia.article("Art. 21(2)(g)")
    assert hygiene.ref == "§ 20 ods. 4 písm. i)"
    assert hygiene.verified is True
    assert "no explicit cyber hygiene" in hygiene.note
    governance = slovakia.article("Art. 20")
    assert governance.ref == "§ 20 ods. 4 písm. h)"
    assert "§ 19" not in governance.ref
    czechia = load_jurisdiction("cz")
    assert czechia.law.number.startswith("264/2025")
    assert all(ref.verified and ref.evidence_quote and ref.checked_against for ref in czechia.article_map.values())
    continuity = czechia.article("Art. 21(2)(c)")
    assert continuity.ref == "§ 14 odst. 1 písm. a) bod 13"
    assert "kontinuity činností only" in continuity.note
    reporting_cz = czechia.article("Art. 23")
    assert reporting_cz.ref == "§ 15 a § 16"
    assert reporting_cz.verified is True
    assert czechia.clocks.final_days == 30
    assert czechia.clocks.further_days == 30


def test_national_domain_is_appended_once():
    catalogue = load_catalogue()
    slovakia = get_jurisdiction("sk")
    extended = with_national(catalogue, slovakia)
    assert extended.domain("NAT-SK").title == "National requirements (SK)"
    assert extended.question_ids[: len(catalogue.question_ids)] == catalogue.question_ids
    assert "sk-reg-01" in extended.question_ids
    again = with_national(extended, slovakia)
    assert again is extended


def test_a_country_is_offered_only_when_verified_or_experimentally_blocked(monkeypatch):
    monkeypatch.delenv("NIS2_EXPERIMENTAL_COUNTRIES", raising=False)
    for code in ("sk", "cz", "hu", "pl"):
        offered = get_jurisdiction(code)
        assert offered is not None
        assert references_acceptable(offered)
        assert all(
            ref.verified is True and ref.evidence_quote and ref.checked_against
            for ref in offered.article_map.values()
        )
        assert all(
            question.verified is True and question.evidence_quote and question.checked_against
            for question in offered.extras
        )
        assert all(
            item.verified is True and item.evidence_quote and item.checked_against
            for item in offered.deadlines
        )

    data = yaml.safe_load((DATA / "sk.yaml").read_text(encoding="utf-8"))
    data["article_map"]["Art. 20"]["verified"] = False
    data["article_map"]["Art. 20"]["status"] = "blocked"
    blocked = parse_jurisdiction(data, "sk")
    assert references_acceptable(blocked) is False
    monkeypatch.setenv("NIS2_EXPERIMENTAL_COUNTRIES", "sk")
    assert references_acceptable(blocked) is True
    assert blocked.article("Art. 20").verified is not True

    data["article_map"]["Art. 20"]["status"] = ""
    unverified = parse_jurisdiction(data, "sk")
    assert references_acceptable(unverified) is False


def test_verified_citation_needs_a_quote_and_the_text_it_was_read_in_at_load():
    data = yaml.safe_load((DATA / "sk.yaml").read_text(encoding="utf-8"))
    data["article_map"]["Art. 20"]["checked_against"] = ""
    with pytest.raises(JurisdictionError, match="checked_against"):
        parse_jurisdiction(data, "sk")

    data = yaml.safe_load((DATA / "sk.yaml").read_text(encoding="utf-8"))
    data["national_extras"][0]["evidence_quote"] = ""
    with pytest.raises(JurisdictionError, match="evidence_quote"):
        parse_jurisdiction(data, "sk")

    data = yaml.safe_load((DATA / "sk.yaml").read_text(encoding="utf-8"))
    data["article_map"]["Art. 20"]["verified"] = False
    data["article_map"]["Art. 20"]["evidence_quote"] = ""
    data["article_map"]["Art. 20"]["checked_against"] = ""
    loaded = parse_jurisdiction(data, "sk")
    assert loaded.article("Art. 20").verified is False
    assert references_acceptable(loaded) is False


def test_references_acceptable_requires_checked_against():
    slovakia = load_jurisdiction("sk")
    article = slovakia.article_map["Art. 20"]
    slovakia.article_map["Art. 20"] = replace(article, checked_against="")
    assert references_acceptable(slovakia) is False

    fresh = load_jurisdiction("sk")
    question = fresh.extras[0]
    extras = (replace(question, checked_against=""),) + fresh.extras[1:]
    assert references_acceptable(replace(fresh, extras=extras)) is False

    fresh = load_jurisdiction("sk")
    deadline = fresh.deadlines[0]
    deadlines = (replace(deadline, checked_against=""),) + fresh.deadlines[1:]
    assert references_acceptable(replace(fresh, deadlines=deadlines)) is False

    fresh = load_jurisdiction("sk")
    assert fresh.clocks.source_url
    clocks = replace(fresh.clocks, checked_against="")
    assert references_acceptable(replace(fresh, clocks=clocks)) is False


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


def test_a_failing_country_is_not_offered(monkeypatch):
    with _fail_country(monkeypatch, "hu"):
        assert get_jurisdiction("hu") is None
        assert national_unavailable_message("hu") == "The national section for Hungary is unavailable."
        assert national_unavailable_message("hu", "en") == "The national section for Hungary is unavailable."
        assert national_unavailable_message("hu", "sk") == "Vnútroštátna časť pre Maďarsko nie je k dispozícii."
        assert national_unavailable_message("hu", "cs") == "Vnitrostátní část pro Maďarsko není k dispozici."
        assert national_unavailable_message("hu", "hu") == "Magyarország nemzeti szakasza nem érhető el."
        assert national_unavailable_message("hu", "pl") == "Sekcja krajowa (Węgry) jest niedostępna."
        assert "hu" not in offered_countries()
        assert offered_countries() == ("eu", "sk", "cz", "pl")
        assert get_jurisdiction("sk") is not None
        assert national_unavailable_message("sk") == ""
        assert national_unavailable_message("eu") == ""


def test_reference_check_is_cached_per_country(monkeypatch):
    from nis2check import jurisdictions as jur

    calls = {"n": 0}
    real = jur.references_acceptable

    def wrapped(jurisdiction, experimental=None):
        calls["n"] += 1
        return real(jurisdiction, experimental)

    monkeypatch.setattr(jur, "references_acceptable", wrapped)
    jur._references_ok.cache_clear()
    try:
        assert get_jurisdiction("cz") is not None
        assert get_jurisdiction("cz") is not None
        assert calls["n"] == 1
    finally:
        jur._references_ok.cache_clear()
