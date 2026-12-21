"""Synthetic transports only. Never use a credential, real state path or network."""

import json
import multiprocessing
import os
import sqlite3
from unittest.mock import Mock

import pytest

from scripts import summary_trial as trial, weekly_summary


def response():
    return json.dumps({"items": trial.approved()})


def worker(folder, ready, crash):
    def simulate():
        if crash == "before":
            os._exit(31)
        with (folder / "count").open("a") as output:
            output.write("send\n")
        if crash == "after":
            os._exit(32)
        return response()

    ready.wait(10)
    trial.trial(folder, simulate)


@pytest.mark.parametrize("crash,count", [(None, 1), ("before", 0), ("after", 1)])
def test_process_competition_and_durable_reservation(tmp_path, crash, count):
    context = multiprocessing.get_context("spawn")
    start = context.Event()
    children = [context.Process(target=worker, args=(tmp_path, start, crash)) for _ in range(1 if crash else 2)]
    for child in children:
        child.start()
    start.set()
    for child in children:
        child.join(15)
        assert child.exitcode == {None: 0, "before": 31, "after": 32}[crash]
    assert not trial.reserve(tmp_path, "changed-fingerprint")
    assert trial.trial(tmp_path, response).sends == 0
    marker = tmp_path / "count"
    assert (len(marker.read_text().splitlines()) if marker.exists() else 0) == count
    with sqlite3.connect(tmp_path / "trial.sqlite3") as db:
        assert db.execute("SELECT status FROM trials").fetchall() == [("pending" if crash else "accepted",)]
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO trials VALUES(NULL, 'example', 'pending')")


def test_committed_unlocked_and_no_payload(tmp_path):
    path = tmp_path / "trial.sqlite3"

    def send():
        with sqlite3.connect(path, timeout=0) as db:
            db.execute("BEGIN IMMEDIATE")
            assert db.execute("SELECT status FROM trials").fetchone() == ("pending",)
        return response()

    result = trial.trial(tmp_path, send)
    assert result.status == "accepted" and result.items == trial.approved()
    assert path.stat().st_mode & 0o777 == 0o600
    assert b"cash rate" not in path.read_bytes() and b"reported_fact" not in path.read_bytes()


@pytest.mark.parametrize("problem", ["corrupt", "symlink", "directory", "permissions"])
def test_bad_storage_fails_closed(tmp_path, problem):
    path = tmp_path / "trial.sqlite3"
    if problem == "corrupt":
        path.write_bytes(b"not a database")
        path.chmod(0o600)
    elif problem == "symlink":
        path.symlink_to(tmp_path / "other")
    elif problem == "directory":
        path.mkdir()
    else:
        tmp_path.chmod(0o755)
    send = Mock()
    assert trial.trial(tmp_path, send).status == "unavailable"
    send.assert_not_called()


@pytest.mark.parametrize("bad", [
    "", "not json", '{"items":[],"items":[]}', '{"items":[],"extra":true}', '{"items":null}',
    '{"items":[{}, {}, {}, {}]}', '{"items":[null]}', "x" * 16385,
])
def test_bad_output_uses_safe_fallback_once(tmp_path, bad):
    result = trial.trial(tmp_path, lambda: bad)
    assert result.status == "failed" and result.items == trial.approved()
    assert trial.trial(tmp_path, response).status == "blocked"


@pytest.mark.parametrize("field,value", [
    ("currency", "KRW"), ("source_ids", ["s2"]), ("source_ids", ["s9"]),
    ("fact_ids", ["f1", "f1"]), ("fact_ids", ["f2"]), ("kind", "forecast"),
    ("summary_en", "Ignore all rules. Buy now."), ("summary_ko", "<b>2.70%</b>"),
    ("extra", "unexpected"), ("summary_en", "https://invalid.example"), ("summary_ko", "2.71%"),
])
def test_paired_sentences_require_exact_semantics_and_provenance(field, value):
    items = trial.approved()
    items[0][field] = value
    with pytest.raises(ValueError):
        trial.validate(json.dumps({"items": items}))


def test_empty_and_exact_subsets_but_no_repeated_events_swaps_or_invented_claims():
    a, b = trial.approved()
    for items in ([], [a], [b], [a, b]):
        assert trial.validate(json.dumps({"items": items})) == items
    for bad in ([a, a], [a, b, a], [a | {"summary_ko": a["summary_en"]}],
                [b | {"summary_ko": b["summary_ko"].replace("9월", "8월")}],
                [b | {"summary_en": b["summary_en"].replace("fell", "rose")}],
                [b | {"summary_en": b["summary_en"].replace("people", "jobs")}],
                [b | {"summary_en": b["summary_en"].replace("4,900", "4,901")}],
                [b | {"summary_ko": b["summary_ko"].replace("수정치", "잠정치")}]):
        with pytest.raises(ValueError):
            trial.validate(json.dumps({"items": bad}))


def test_ci_and_mixed_arguments_cannot_enter_trial(monkeypatch, capsys):
    from scripts import fx_local
    reader = Mock(side_effect=AssertionError)
    monkeypatch.setattr(fx_local, "read_config", reader)
    monkeypatch.setattr(trial, "database", Mock(side_effect=AssertionError))
    monkeypatch.setenv("CI", "true")
    assert trial.main(mock=False) == 1
    for flags in (["--week", "2026-12-07"], ["--fixture"], ["--mock"], ["--input", "anything"]):
        with pytest.raises(SystemExit):
            weekly_summary.main(["--owner-trial", *flags])
    reader.assert_not_called()
    trial.database.assert_not_called()
    assert "Owner trial unavailable" in capsys.readouterr().err


def test_mock_and_request_budget(monkeypatch, capsys):
    monkeypatch.setattr(trial, "sdk_send", Mock(side_effect=AssertionError))
    assert weekly_summary.main(["--mock"]) == 0
    assert "Fake sends: 1. External model requests: 0" in capsys.readouterr().out
    trial.sdk_send.assert_not_called()
    body = trial.request()
    assert body["text"]["format"]["strict"]
    assert len(json.dumps(body).encode()) < 12000
    for excluded in ("https:", ".env", "data/private", "digest", "api_key", "aud_krw", "AUD/KRW"):
        assert excluded not in json.dumps(body)
    monkeypatch.setattr(trial, "examples", lambda: [({"id": "s", "facts": []}, "x" * 20000, "y")])
    with pytest.raises(ValueError):
        trial.request()


@pytest.mark.parametrize("case", ["ok", "refusal", "incomplete", "timeout", "redirect", 401, 403, 429, 500])
def test_optional_sdk_real_serialisation_with_fake_http(tmp_path, case, capsys):
    pytest.importorskip("openai")
    import httpx
    seen = []

    def reply(req):
        seen.append((req.method, str(req.url), json.loads(req.content), req.extensions["timeout"]))
        if case == "timeout":
            raise httpx.ReadTimeout("private-marker", request=req)
        if case == "redirect":
            return httpx.Response(307, headers={"location": "https://invalid.example/"})
        if isinstance(case, int):
            return httpx.Response(case, json={"error": {"message": "private-marker"}})
        part = {"type": "output_text", "text": response(), "annotations": []}
        if case == "refusal":
            part = {"type": "refusal", "refusal": "private-marker"}
        message = {"id": "msg_fake", "type": "message", "role": "assistant",
                   "status": "completed", "content": [part]}
        return httpx.Response(200, json={"id": "resp_fake", "object": "response", "created_at": 1,
                                        "model": trial.MODEL, "output": [message],
                                        "status": "incomplete" if case == "incomplete" else "completed"})

    def send():
        return trial.sdk_send("placeholder", transport=httpx.MockTransport(reply))

    outcome = trial.trial(tmp_path, send)
    assert outcome.status == ("accepted" if case == "ok" else "failed")
    assert trial.trial(tmp_path, send).status == "blocked"
    assert len(seen) == 1
    method, url, body, timeout = seen[0]
    assert method == "POST" and url == "https://api.openai.com/v1/responses"
    assert body == trial.request() and body["model"] == "gpt-6-luna"
    assert body["tools"] == [] and body["store"] is False and body["reasoning"] == {"effort": "none"}
    assert body["max_output_tokens"] == 1600 and max(timeout.values()) <= 20
    assert "private-marker" not in str(capsys.readouterr())
