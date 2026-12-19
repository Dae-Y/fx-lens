import re
from datetime import date, timedelta
from shutil import copyfile
from urllib.parse import urljoin

import pytest

from scripts import build
from scripts.rates import Pair, RateError, decode_json, write_snapshot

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
    assert build.build(site, demo=True, check_only=True) == 19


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
    assert build.build(site, demo=False, check_only=True) == 18
    assert all(b"unapproved" not in (dist / name).read_bytes() for name in (*build.WEB, *build.VENDOR))


def test_approved_path_still_requires_validated_non_fixture_provenance(site, approved_checkout):
    path = approved_checkout
    day = date(2026, 12, 18)
    values = {date(2026, 12, 17): Pair(0.6, 900), day: Pair(0.62, 899)}
    write_snapshot(path, values, "fixture", day)
    with pytest.raises(RateError):
        build.build(site, demo=False, require_public=True)
    write_snapshot(path, values, "frankfurter", day)
    build.build(site, demo=False)
    assert not (site / "dist/data").exists()
    assert build.build(site, demo=False, require_public=True) == 19
    assert build.build(site, demo=False, require_public=True, check_only=True) == 19
    assert (site / "dist" / build.PUBLIC).read_bytes() == path.read_bytes()
    assert b'data-snapshot="public"' in (site / "dist/index.html").read_bytes()
    assert not (site / "dist" / build.DEMO).exists()
    with pytest.raises(build.BuildError):
        build.build(site, demo=True, require_public=True)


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
            assert (dist / relative).is_file() or relative == build.PUBLIC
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
    write_snapshot(approved_checkout, rates, "frankfurter", last)
    for name in ("data/private/rates.json", build.PUBLIC, "published/data/public/brief.json"):
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"private-canary")
    build.build(site, demo=False, require_public=True)
    dist = site / "dist"
    verified = (dist / build.PUBLIC).read_bytes()
    assert all(b"private-canary" not in f.read_bytes() for f in dist.rglob("*") if f.is_file())
    for incomplete in ({first: rates[first]}, {last: rates[last]}):
        write_snapshot(approved_checkout, incomplete, "frankfurter", last)
        with pytest.raises(RateError):
            build.build(site, demo=False, require_public=True)
        assert (dist / build.PUBLIC).read_bytes() == verified
    approved_checkout.unlink()
    with pytest.raises(RateError):
        build.build(site, demo=False, require_public=True)
    assert (dist / build.PUBLIC).read_bytes() == verified
    write_snapshot(approved_checkout, rates, "frankfurter", last)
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
