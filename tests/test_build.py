import json
import re
from datetime import date, datetime, timedelta
from shutil import copyfile
from unittest.mock import Mock
from urllib.parse import urljoin

import pytest

from scripts import bnm, brief, build, news_sources, preview_bnm, preview_weekly, public_rates, weekly
from scripts.rates import BNM_CREDIT, BNM_LICENCE, Pair, RateError, decode_json, write_snapshot

BASE = "https://dae-y.github.io/fx-lens/"


@pytest.fixture
def site(tmp_path):
    for name in (*build.WEB, *build.VENDOR):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        copyfile(build.ROOT / name, path)
    return tmp_path


def test_offline_demo_is_reproducible_and_complete(site):
    dist = site / "dist"
    build.build(site, demo=True)
    before = (dist / build.DEMO).read_bytes()
    data = decode_json(before)
    assert data["origin"] == "fixture" and data["provider"] == "synthetic"
    assert data["source_url"] is None and data["attribution"] == "Synthetic demo data"
    assert data["coverage_start"] == "2020-12-18" and data["as_of"] == "2026-12-18"
    start, end = date(2020, 12, 18), date(2026, 12, 18)
    dates = (start + timedelta(days=i) for i in range((end - start).days + 1))
    assert [row["date"] for row in data["rows"]] == [d.isoformat() for d in dates if d.weekday() < 5]
    assert all(row["aud_usd"] > 0 and row["aud_krw"] > 0 for row in data["rows"])
    assert b'data-snapshot="demo"' in (dist / "index.html").read_bytes()
    build.build(site, demo=True)
    assert before == (dist / build.DEMO).read_bytes()
    assert build.build(site, demo=True, check_only=True) == 22


def test_production_excludes_legacy_data_and_removes_prior_demo(site):
    for name in (build.PUBLIC, "data/private/rates.json", ".cache/fixtures/demo-rates.json"):
        file = site / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"unapproved")
    build.build(site, demo=True)
    build.build(site, demo=False)
    dist = site / "dist"
    assert not (dist / "data").exists()
    assert b'data-snapshot="unavailable"' in (dist / "index.html").read_bytes()
    assert build.build(site, demo=False, check_only=True) == 20
    assert all(b"unapproved" not in (dist / name).read_bytes() for name in (*build.WEB, *build.VENDOR))


def test_approved_path_still_requires_validated_non_fixture_provenance(site, approved_checkout):
    path = approved_checkout
    day = date(2026, 12, 18)
    values = {date(2026, 12, 17): Pair(0.6, 900), day: Pair(0.62, 899)}
    write_snapshot(path, values, "fixture", day)
    with pytest.raises(RateError):
        build.build(site, demo=False, require_public=True)
    write_snapshot(path, values, "frankfurter", day)
    with pytest.raises(RateError):
        build.build(site, demo=False, require_public=True)
    write_snapshot(path, values, "bnm", day)
    build.build(site, demo=False)
    assert not (site / "dist/data").exists()
    assert build.build(site, demo=False, require_public=True) == 21
    assert build.build(site, demo=False, require_public=True, check_only=True) == 21
    assert (site / "dist" / build.PUBLIC).read_bytes() == path.read_bytes()
    assert b'data-snapshot="public"' in (site / "dist/index.html").read_bytes()
    assert not (site / "dist" / build.DEMO).exists()
    with pytest.raises(build.BuildError):
        build.build(site, demo=True, require_public=True)


def test_pages_contains_one_public_feed_with_standalone_credit(site, approved_checkout, bnm_csv, monkeypatch):
    monkeypatch.setattr(bnm, "fetch", lambda: bnm_csv)
    public_rates.public_rates(site, build.datetime.now(public_rates.PERTH), refresh=True)
    snapshot = decode_json(approved_checkout.read_bytes())
    assert snapshot["attribution"].startswith(BNM_CREDIT)
    assert "CC BY 4.0 " + BNM_LICENCE in snapshot["attribution"]
    assert "FX Lens calculated cross rates" in snapshot["attribution"]
    build.build(site, demo=True)
    for public in (False, True):
        build.build(site, demo=False, require_public=public)
        dist = site / "dist"
        files = {p.relative_to(dist).as_posix(): p.read_bytes() for p in dist.rglob("*") if p.is_file()}
        assert files.keys() == {*build.WEB, *build.VENDOR} | ({build.PUBLIC} if public else set())
        for label in ("BNM local preview", "BNM 로컬 미리보기", build.PREVIEW, build.DEMO, build.DEMO_BRIEF):
            assert all(label.encode() not in raw for raw in files.values())
        assert BNM_LICENCE.encode() in files["js/utils/snapshot.js"]
        assert b"CC BY 4.0" in files["index.html"]
        urls = re.findall(r'new URL\("([^"]+)"', files["js/utils/snapshot.js"].decode())
        assert [urljoin(BASE + "js/utils/snapshot.js", url) for url in urls] == [BASE + build.PUBLIC]
        if public:
            assert files[build.PUBLIC] == approved_checkout.read_bytes()
    snapshot["attribution"] = BNM_CREDIT
    approved_checkout.write_text(json.dumps(snapshot), encoding="utf-8")
    with pytest.raises(RateError):
        build.build(site, demo=False, require_public=True)


@pytest.fixture
def proposed_site(site, monkeypatch, bnm_csv):
    # Only synthetic input and a temporary, unapproved decision.
    path = site / public_rates.DECISION
    path.parent.mkdir()
    policy = decode_json((build.ROOT / public_rates.DECISION).read_bytes())
    policy.update(approved=False, approved_on=None, coverage_start="2026-12-17",
                  reviewed_through="2026-12-18", session_dates_sha256=bnm.session_digest(
                      [date(2026, 12, 17), date(2026, 12, 18)]))
    path.write_text(json.dumps(policy), encoding="utf-8")
    monkeypatch.delenv("FX_PUBLIC_RATES_ENABLED", raising=False)
    monkeypatch.setattr(bnm, "fetch", Mock(return_value=bnm_csv))
    monkeypatch.setattr(build, "ROOT", site)
    clock = Mock()
    clock.now.return_value = datetime(2026, 12, 18, 17, 15, tzinfo=bnm.MALAYSIA)
    monkeypatch.setattr(preview_bnm, "datetime", clock)
    return site


def test_only_an_explicit_preview_rebuild_can_upgrade_the_old_credit(proposed_site):
    assert preview_bnm.main(["--live"]) == 0
    path = proposed_site / preview_bnm.OUTPUT / build.PREVIEW
    original = path.read_bytes()
    data = decode_json(original)
    data["attribution"] = BNM_CREDIT
    path.write_text(json.dumps(data), encoding="utf-8")
    assert preview_bnm.main(["--check"]) == 1
    assert preview_bnm.main(["--live"]) == 0
    assert path.read_bytes() == original
    data["attribution"] = "unexpected source"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert preview_bnm.main(["--live"]) == 1


def test_preview_is_explicit_local_and_separate_from_all_other_builds(proposed_site, monkeypatch):
    root = proposed_site
    output = root / preview_bnm.OUTPUT
    for name in ("data/private/rates.json", "published/" + build.PUBLIC, build.PUBLIC,
                 ".cache/fixtures/demo-rates.json"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"do-not-publish")
    build.build(root, demo=True)
    with pytest.raises(SystemExit):
        preview_bnm.main([])
    with pytest.raises(SystemExit):
        preview_bnm.main(["--live", "--check"])
    assert preview_bnm.main(["--check"]) == 1
    assert not output.exists() and not bnm.fetch.called
    assert preview_bnm.main(["--live"]) == 0
    assert preview_bnm.main(["--check"]) == 0
    bnm.fetch.assert_called_once_with()
    original = (output / build.PREVIEW).stat()
    assert preview_bnm.main(["--live"]) == 0
    repeated = (output / build.PREVIEW).stat()
    assert (repeated.st_ino, repeated.st_mtime_ns) == (original.st_ino, original.st_mtime_ns)
    allowed = {*build.WEB, *build.VENDOR, build.PREVIEW}
    assert build.list_files(output, allowed) == allowed
    assert all(b"do-not-publish" not in (output / name).read_bytes() for name in allowed)
    assert b'data-snapshot="preview"' in (output / "index.html").read_bytes()
    data = decode_json((output / build.PREVIEW).read_bytes())
    assert data["provider"] == "BNM" and data["origin"] == "bnm"
    assert data["as_of"] == "2026-12-18" and len(data["rows"]) == 2
    assert build.build(root, demo=True, check_only=True) == 22
    assert build.build(root, demo=False) == 20
    assert not (root / "dist/data").exists()
    assert (root / "published" / build.PUBLIC).read_bytes() == b"do-not-publish"
    # An enabled repository variable alone still cannot publish the preview.
    monkeypatch.setenv("FX_PUBLIC_RATES_ENABLED", "true")
    with pytest.raises(RateError, match="approved source"):
        build.build(root, demo=False, require_public=True)
    assert preview_bnm.main(["--check"]) == 0


def test_invalid_source_or_web_asset_preserves_last_preview(proposed_site, bnm_csv):
    root = proposed_site
    output = root / preview_bnm.OUTPUT
    assert preview_bnm.main(["--live"]) == 0
    before = {p: p.read_bytes() for p in output.rglob("*") if p.is_file()}
    bnm.fetch.side_effect = [
        RateError("Outage"), b"", bnm_csv.replace(b"2.40,", b"2.41,"),
        bnm_csv.replace(b"0.002750", b"0.2750"), bnm_csv + b"2026-12-17,middle,4,2.4,0.003\n",
        b"".join(row for row in bnm_csv.splitlines(True) if not row.startswith(b"2026-12-17,")),
    ]
    for _ in range(6):
        assert preview_bnm.main(["--live"]) == 1
        assert all(path.read_bytes() == raw for path, raw in before.items())
    bnm.fetch.side_effect = None
    (root / "js/main.js").write_bytes(b"sk-" + b"X" * 36)
    assert preview_bnm.main(["--live"]) == 1
    assert all(path.read_bytes() == raw for path, raw in before.items())
    assert not (root / "dist").exists()


def test_preview_rejects_symlinks_and_extras(proposed_site):
    root = proposed_site
    cache = root / ".cache"
    cache.symlink_to(root / "dist", target_is_directory=True)
    assert preview_bnm.main(["--live"]) == 1
    assert not bnm.fetch.called and not (root / "dist").exists()
    cache.unlink()
    assert preview_bnm.main(["--live"]) == 0
    output = root / preview_bnm.OUTPUT
    (output / build.DEMO).write_bytes(b"extra")
    assert preview_bnm.main(["--check"]) == 1
    assert preview_bnm.main(["--live"]) == 1
    assert (output / build.DEMO).read_bytes() == b"extra"


def test_links_and_imports_stay_under_project_subpath(site):
    build.build(site, demo=True)
    dist = site / "dist"
    for name in build.WEB:
        text = (dist / name).read_text("utf-8")
        targets = re.findall(r'(?:src=|href=|from |url\(|new URL\()"([^"]+)"', text)
        for target in targets:
            url = urljoin(BASE + name, target)
            assert url.startswith(BASE)
            relative = url.removeprefix(BASE)
            assert (dist / relative).is_file() or relative in {build.PUBLIC, build.PREVIEW, brief.PUBLIC}
    html = (dist / "index.html").read_text("utf-8")
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert len(set(ids)) == len(ids)
    for attr in re.findall(r'(?:aria-labelledby|aria-controls|aria-describedby|for)="([^"]+)"', html):
        assert set(attr.split()) <= set(ids)


@pytest.mark.parametrize("extra", [".hidden", "data/other.json", "js/app.js.map"])
def test_output_rejects_extra_files(site, extra):
    build.build(site, demo=True)
    (site / "dist" / extra).write_bytes(b"extra")
    with pytest.raises(build.BuildError):
        build.build(site, demo=True, check_only=True)


def test_symlink_rejected_in_web_inputs_and_output(site):
    build.build(site, demo=True)
    original = site / "css"
    original.rename(site / "styles")
    original.symlink_to(site / "styles", target_is_directory=True)
    with pytest.raises(build.BuildError):
        build.build(site, demo=True)
    original.unlink()
    (site / "styles").rename(original)
    (site / "dist/link").symlink_to(site / "index.html")
    with pytest.raises(build.BuildError):
        build.build(site, demo=True, check_only=True)


@pytest.mark.parametrize("payload", [
    b"sk-" + b"X" * 36, b"//# sourceMappingURL=test.map",
    b"ghp_" + b"X" * 36, b"Authorization: Bearer synthetic-canary",
    b'{"api_key":"synthetic-canary"}', b'{"Authorization":"Bearer synthetic-canary"}',
    b'const apiKey = "synthetic-canary"', b'fetch("../../data/private/rates.json")',
])
def test_blocked_content_does_not_replace_verified_build(site, payload):
    build.build(site, demo=False)
    (site / "js/main.js").write_bytes(payload)
    with pytest.raises(build.BuildError, match="Blocked content"):
        build.build(site, demo=True)
    assert (site / "dist/js/main.js").read_bytes() == (build.ROOT / "js/main.js").read_bytes()
    assert not (site / "dist" / build.DEMO).exists()


def test_vendor_integrity_and_output_tampering(site):
    build.build(site, demo=True)
    (site / "dist" / build.DEMO).write_bytes(b"{}")
    with pytest.raises(build.BuildError, match="differs"):
        build.build(site, demo=True, check_only=True)
    (site / next(iter(build.VENDOR))).write_bytes(b"other version")
    with pytest.raises(build.BuildError, match="checksum"):
        build.build(site, demo=True)


@pytest.mark.parametrize("name, original, bad", [
    ("index.html", "./mark.svg", "/mark.svg"),
    ("index.html", "./css/base.css", "https://other.invalid/base.css"),
    ("css/base.css", "../vendor/", "../../vendor/"),
    ("js/main.js", "./i18n/index.js", "./i18n/missing.js"),
    ("js/utils/snapshot.js", "../../data/public/", "../../../data/public/"),
])
def test_build_rejects_broken_pages_paths(site, name, original, bad):
    path = site / name
    path.write_text(path.read_text("utf-8").replace(original, bad), encoding="utf-8")
    with pytest.raises(build.BuildError):
        build.build(site, demo=False)
    assert not (site / "dist").exists()


def test_public_check_rejects_contamination_and_preserves_last_build(site, approved_checkout):
    first, last = date(2026, 12, 17), date(2026, 12, 18)
    rates = {first: Pair(0.6, 900), last: Pair(0.62, 899)}
    write_snapshot(approved_checkout, rates, "bnm", last)
    for name in ("data/private/rates.json", build.PUBLIC, "published/data/public/brief.json"):
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"private-canary")
    with pytest.raises(ValueError):
        build.build(site, demo=False, require_public=True)
    (site / "published" / brief.PUBLIC).unlink()
    build.build(site, demo=False, require_public=True)
    dist = site / "dist"
    verified = (dist / build.PUBLIC).read_bytes()
    assert all(b"private-canary" not in f.read_bytes() for f in dist.rglob("*") if f.is_file())
    for incomplete in ({last: rates[last]}, {first: rates[first]}):
        write_snapshot(approved_checkout, incomplete, "bnm", last)
        if first in incomplete:
            build.datetime.now.return_value = build.datetime.now.return_value.replace(day=26)
        with pytest.raises(RateError):
            build.build(site, demo=False, require_public=True)
        assert (dist / build.PUBLIC).read_bytes() == verified
    approved_checkout.unlink()
    with pytest.raises(RateError):
        build.build(site, demo=False, require_public=True)
    assert (dist / build.PUBLIC).read_bytes() == verified
    build.datetime.now.return_value = build.datetime.now.return_value.replace(day=18)
    write_snapshot(approved_checkout, rates, "bnm", last)
    for extra in (".env", "other.zip", "data/public/brief.json", "js/main.js.map"):
        (dist / extra).write_bytes(b"unexpected")
        with pytest.raises(build.BuildError):
            build.build(site, demo=False, require_public=True, check_only=True)
        (dist / extra).unlink()
    outside = site / "outside.json"
    outside.write_bytes(verified)
    for link in ("symlink_to", "hardlink_to"):
        (dist / build.PUBLIC).unlink()
        getattr(dist / build.PUBLIC, link)(outside)
        with pytest.raises(build.BuildError):
            build.build(site, demo=False, require_public=True, check_only=True)


def test_optional_weekly_file_and_malformed_update(site, approved_checkout, monkeypatch):
    build.datetime.now.return_value = weekly.DEMO_TIME
    values = {date(2026, 12, 17): Pair(0.6, 900), date(2026, 12, 18): Pair(0.62, 899)}
    write_snapshot(approved_checkout, values, "bnm", weekly.DEMO_TIME.date())
    root = site / "dist"
    path = approved_checkout.with_name("brief.json")
    note = site / "local-notes.md"
    note.write_bytes(b"PRIVATE-SYNTHETIC-MARKER")
    assert build.build(site, False, require_public=True) == 21
    assert b"data-weekly" not in (root / "index.html").read_bytes()
    edition = brief.collect(weekly.DEMO_TIME, values, reader=weekly.sample)
    assert weekly.persist(site, brief.encode(edition), values, weekly.DEMO_TIME)
    assert build.build(site, False, require_public=True) == 22
    assert build.build(site, False, True, require_public=True) == 22
    expected = {*build.WEB, *build.VENDOR, build.PUBLIC, brief.PUBLIC}
    assert build.list_files(root, expected) == expected
    assert all(note.read_bytes() not in (root / name).read_bytes() for name in expected)
    assert b'data-weekly="available"' in (root / "index.html").read_bytes()
    assert (root / brief.PUBLIC).read_bytes() == path.read_bytes()
    original = path.read_bytes()
    for bad in (b"{}", b"not-json", original.replace(b'"sources"', b'"fixture"'),
                brief.encode(edition | {"private": "extra"})):
        path.write_bytes(bad)
        with pytest.raises(ValueError):
            build.build(site, False, require_public=True)
        assert (root / brief.PUBLIC).read_bytes() == original
    path.write_bytes(original)
    extra = path.with_name("other.json")
    extra.write_bytes(b"extra")
    with pytest.raises(build.BuildError):
        build.build(site, False, require_public=True)
    extra.unlink()
    path.unlink()
    path.symlink_to(note)
    with pytest.raises(RateError):
        build.build(site, False, require_public=True)


def test_demo_only_has_synthetic_releases(site):
    build.build(site, True)
    dist = site / "dist"
    assert build.list_files(dist, {*build.WEB, *build.VENDOR, build.DEMO, build.DEMO_BRIEF})
    assert (dist / build.DEMO_BRIEF).read_bytes() == brief.encode(weekly.demo()[0])
    assert not (dist / brief.PUBLIC).exists()
    assert b"data-weekly" in (dist / "index.html").read_bytes()
    build.build(site, False)
    assert not (dist / "data").exists()


def test_weekly_preview_is_isolated_repeatable_and_safe_on_failure(site, approved_checkout, monkeypatch):
    now = weekly.DEMO_TIME
    rates = {date(2026, 12, 17): Pair(0.6, 900), date(2026, 12, 18): Pair(0.62, 899)}
    monkeypatch.setattr(preview_weekly, "local_rates", Mock(return_value=rates))
    monkeypatch.setattr(news_sources, "fetch", weekly.sample)
    monkeypatch.delenv("FX_PUBLIC_RATES_ENABLED", raising=False)
    monkeypatch.delenv("FX_WEEKLY_NEWS_ENABLED", raising=False)
    build.build(site, demo=True)
    output = site / preview_weekly.OUTPUT
    preview = preview_weekly.preview
    data = preview(site, now, live=True, start=date(2026, 12, 14))
    assert data["origin"] == "sources" and data["verified_at"] == now.isoformat()
    assert b'data-snapshot="preview" data-weekly="available"' in (output / "index.html").read_bytes()
    assert build.list_files(output, preview_weekly.ALLOWED) == preview_weekly.ALLOWED
    assert not approved_checkout.exists() and not approved_checkout.with_name("brief.json").exists()
    assert build.build(site, demo=True, check_only=True) == 22
    path = output / brief.PUBLIC
    before = path.stat()
    assert preview(site, now + timedelta(hours=1), live=True) == data
    assert path.stat().st_ino == before.st_ino and path.stat().st_mtime_ns == before.st_mtime_ns
    monkeypatch.setattr(news_sources, "fetch", Mock(side_effect=TimeoutError))
    with pytest.raises(brief.NewsError):
        preview(site, now, live=True)
    assert preview(site, now, live=False) == data
    assert path.read_bytes() == brief.encode(data)
    (output / build.DEMO).write_bytes(b"unexpected")
    for live in (True, False):
        with pytest.raises(build.BuildError):
            preview(site, now, live=live)
    assert not approved_checkout.exists()


def test_weekly_preview_rejects_unapproved_rates_before_news(proposed_site, monkeypatch):
    monkeypatch.setattr(news_sources, "fetch", Mock(side_effect=AssertionError))
    with pytest.raises(brief.NewsError):
        preview_weekly.preview(proposed_site, weekly.DEMO_TIME, live=True)
    assert not (proposed_site / preview_weekly.OUTPUT).exists()


def test_weekly_preview_rejects_linked_output_before_reading_rates(site, approved_checkout, monkeypatch):
    (site / ".cache").symlink_to(site / "dist", target_is_directory=True)
    monkeypatch.setattr(preview_weekly, "local_rates", Mock(side_effect=AssertionError))
    with pytest.raises(RateError):
        preview_weekly.preview(site, weekly.DEMO_TIME, live=True)
    assert not (site / "dist").exists()


def test_local_evidence_never_enters_refresh_preview_or_distribution(site, approved_checkout, bnm_csv, monkeypatch):
    from scripts import evidence

    monkeypatch.setattr(evidence, "fetch", Mock(side_effect=AssertionError))
    monkeypatch.setattr(evidence, "inspect", Mock(side_effect=AssertionError))
    monkeypatch.setattr(bnm, "fetch", lambda: bnm_csv)
    monkeypatch.setattr(news_sources, "fetch", weekly.sample)
    marker = b"PRIVATE-LOCAL-FACT-MARKER"
    for name in ("FX-LENS-PHASE-6A-CODEX.md", "FX-LENS-PHASE-6B-CODEX.md",
                 "FX-LENS-PHASE-6C-RECOVERY.md", "FX-LENS-PHASE-6D-CODEX.md",
                 ".cache/summary-inputs/2026-12-14/brief.json", f"{evidence.BASE}/archive/2026-12-14.json",
                 "trial.sqlite3", "requests.json", "scripts/summary_trial.py",
                 ".cache/evidence/live/2026-12-14.json", f"{evidence.BASE}/live/2026-12-14.json",
                 f"{evidence.BASE}/fixture/2026-12-14.json"):
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(marker)

    def scan(folder):
        for file in folder.rglob("*"):
            if file.is_file():
                raw = file.read_bytes()
                assert not any(value in raw for value in (
                    marker, b"weekly-summary.json", b"data-summary=", b"summary.js", b"summary-only",
                    b"trial.sqlite3", b"gpt-6-luna", b"weekly_events", b"Cash rate target terms",
                ))

    rates = public_rates.public_rates(site, build.datetime.now(public_rates.PERTH), refresh=True)
    build.datetime.now.return_value = weekly.DEMO_TIME
    for demo, public, count in ((False, False, 20), (True, False, 22), (False, True, 21), (False, True, 22)):
        if public and count == 22:
            edition = brief.collect(weekly.DEMO_TIME, rates)
            assert weekly.persist(site, brief.encode(edition), rates, weekly.DEMO_TIME)
        assert build.build(site, demo, require_public=public) == count
        assert build.build(site, demo, True, require_public=public) == count
        scan(site / "dist")
    monkeypatch.setattr(preview_weekly, "local_rates", Mock(return_value=rates))
    preview_weekly.preview(site, weekly.DEMO_TIME, live=True)
    scan(site / preview_weekly.OUTPUT)
    scan(approved_checkout.parent)
    assert not evidence.fetch.called and not evidence.inspect.called
