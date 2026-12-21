"""Offline checks against the actual workflow files. No runner credentials or network."""

import ast
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"
DAILY = "15 9 * * 1-5"
WEEKLY = "15 23 * * 0"
PINS = {
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/setup-python": "6d4fd22b20465ccc0f7354476588e8df7c9ca0e0",
    "actions/setup-node": "8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce",
    "actions/configure-pages": "45bfe0192ca1faeb007ade9deae92b16b8254a0d",
    "actions/upload-pages-artifact": "184611a949513b20f61dfa428290541c8711cfdf",
    "actions/deploy-pages": "368f82528645a54fb793d4d04e342629a3f51346",
}


class WorkflowLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(node.value) != len(result):
            raise ValueError("Duplicate workflow key")
        return result


def workflow(name):
    return yaml.load((WORKFLOWS / name).read_text("utf-8"), Loader=WorkflowLoader)


CI = workflow("ci.yml")
REFRESH = workflow("refresh.yml")
JOBS = REFRESH["jobs"]


def commands(job):
    return "\n".join(step.get("run", "") for step in job["steps"])


def test_ci_is_read_only_and_checks_the_two_distributions():
    read = {"contents": "read"}
    assert CI["on"] == {"pull_request": None, "workflow_call": None}
    assert CI["permissions"] == read
    assert list(CI["jobs"]) == ["test"]
    job = CI["jobs"]["test"]
    assert job["permissions"] == read
    assert "environment" not in job
    assert {s["uses"].split("@")[0] for s in job["steps"] if "uses" in s} == {
        "actions/checkout", "actions/setup-python", "actions/setup-node",
    }
    script = commands(job)
    for line in ("python -m pytest -q", "node --test", "python -m scripts.build",
                 "python -m scripts.build --check", "python -m scripts.build --demo",
                 "python -m scripts.build --demo --check"):
        assert line in script.splitlines()
    assert "--fixture tests/fixtures/frankfurter-rba.json" in script and "--dry-run" in script
    assert "python -m scripts.bnm --fixture" in script
    assert 'test "$GITHUB_BASE_REF" = fx-data' in script
    assert 'if [ "$tracked" != data/public/rates.json ]; then' in script
    assert 'test ! -L data/public/brief.json' in script
    assert 'test ! -L data/public/summary.json' in script
    assert script.count("python -m scripts.weekly --fixture") == 2
    assert 'test ! -L data/public/rates.json' in script
    for forbidden in ("secrets.", "github.token", "--live", "--refresh", "git push", "--require-public"):
        assert forbidden not in str(CI)
    assert JOBS["verify"]["uses"] == "./.github/workflows/ci.yml"
    assert JOBS["verify"]["permissions"] == read


def test_only_reviewed_actions_and_bounded_jobs():
    seen = set()
    for config in (CI, REFRESH):
        assert "pull_request_target" not in config["on"]
        for name, job in config["jobs"].items():
            if name == "verify":  # Timeout belongs to the called job.
                continue
            assert job["runs-on"] == "ubuntu-24.04"
            assert 0 < job["timeout-minutes"] <= 15
            assert "continue-on-error" not in job
            for step in job["steps"]:
                assert "continue-on-error" not in step
                if "run" in step:
                    subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
                    continue
                action, sha = step["uses"].split("@")
                assert re.fullmatch("[a-f0-9]{40}", sha)
                assert PINS[action] == sha
                seen.add(action)
                if action == "actions/checkout":
                    assert step["with"]["persist-credentials"] is False
    assert seen == set(PINS)


def test_daily_schedule_and_manual_default():
    events = REFRESH["on"]
    assert set(events) == {"schedule", "push", "workflow_dispatch"}
    assert events["schedule"] == [{"cron": DAILY}, {"cron": WEEKLY}]
    assert events["push"] == {"branches": ["main"]}
    mode = events["workflow_dispatch"]["inputs"]["mode"]
    assert mode["type"] == "choice" and mode["default"] == "dry-run"
    assert mode["options"] == ["dry-run", "refresh", "deploy", "news-check", "news-publish"]
    assert WEEKLY in (ROOT / "AGENTS.md").read_text("utf-8")


@pytest.mark.parametrize("monday", [(2026, 1, 5), (2026, 7, 6)])
def test_cron_conversions_in_perth(monday):
    start = datetime(*monday, tzinfo=timezone.utc)
    for cron, target, days in [(DAILY, (17, 15), [1, 2, 3, 4, 5]), (WEEKLY, (7, 15), [1])]:
        minute, hour, dom, month, dow = cron.split()
        assert dom == month == "*"
        limits = [int(part) for part in dow.split("-")]
        local = [(start + timedelta(days=day - 1, hours=int(hour), minutes=int(minute)))
                 .astimezone(ZoneInfo("Australia/Perth")) for day in range(limits[0], limits[-1] + 1)]
        assert [d.isoweekday() for d in local] == days
        assert all((d.hour, d.minute) == target for d in local)
        assert all(d.utcoffset() == timedelta(hours=8) for d in local)


def gate(job, context):
    """Interpret just the boolean comparisons used here, without executing YAML as code."""
    condition = JOBS[job]["if"].replace("!cancelled()", "active")
    expr = condition.replace("&&", " and ").replace("||", " or ")

    def check(node):
        if isinstance(node, ast.BoolOp):
            combine = all if isinstance(node.op, ast.And) else any
            return combine(check(term) for term in node.values)
        if isinstance(node, ast.Name) and node.id == "active":
            return context["active"]
        assert isinstance(node, ast.Compare) and len(node.ops) == 1
        assert isinstance(node.ops[0], (ast.Eq, ast.NotEq))
        left = context[ast.unparse(node.left)]
        right = ast.literal_eval(node.comparators[0])
        # GitHub string comparisons are case-insensitive. Critical opt-ins are
        # additionally verified in the runner before collecting or uploading.
        return (left.lower() == right.lower()) == isinstance(node.ops[0], ast.Eq)

    return check(ast.parse(expr, mode="eval").body)


def context(event, mode="", **changes):
    return {
        "github.repository": "Dae-Y/fx-lens", "github.ref": "refs/heads/main",
        "github.event_name": event, "github.event.schedule": DAILY if event == "schedule" else "",
        "inputs.mode": mode, "active": True,
        "vars.FX_PUBLIC_RATES_ENABLED": "true", "vars.FX_PAGES_ENABLED": "true",
        "needs.verify.result": "success", "needs.refresh.result": "skipped",
        "needs.refresh.outputs.changed": "", "needs.refresh.outputs.data_sha": "",
        "needs.build.result": "success",
        "vars.FX_WEEKLY_NEWS_ENABLED": "", "needs.news.result": "skipped",
        "needs.news.outputs.candidate": "", "needs.weekly.result": "skipped",
        "needs.weekly.outputs.changed": "", "needs.weekly.outputs.data_sha": "",
    } | changes


@pytest.mark.parametrize("event, mode, write, publish", [
    ("schedule", "", True, True), ("push", "", False, True),
    ("workflow_dispatch", "dry-run", False, False),
    ("workflow_dispatch", "refresh", True, True),
    ("workflow_dispatch", "deploy", False, True),
    ("workflow_dispatch", "", False, False), ("pull_request", "", False, False),
])
def test_route_matrix(event, mode, write, publish):
    ctx = context(event, mode)
    assert gate("refresh", ctx) is write
    if write:
        assert not gate("build", ctx)
        ctx.update({"needs.refresh.result": "success", "needs.refresh.outputs.data_sha": "a" * 40})
        assert not gate("build", ctx)  # Unchanged
        ctx["needs.refresh.outputs.changed"] = "true"
    assert gate("build", ctx) is publish
    assert not gate("build", ctx | {"needs.refresh.result": "failure"})
    assert not gate("build", ctx | {"needs.verify.result": "failure"})
    assert not gate("build", ctx | {"active": False})
    assert not gate("deploy", ctx | {"needs.build.result": "failure"})
    assert not gate("deploy", ctx | {"needs.build.result": "skipped"})


def test_publication_gates_fail_closed():
    for workflow_data in (CI, REFRESH):
        assert "preview_bnm" not in str(workflow_data)
        assert "bnm-preview" not in str(workflow_data)
    schedule = context("schedule")
    assert not gate("refresh", schedule | {"github.event.schedule": WEEKLY})
    assert gate("verify", context("workflow_dispatch", "dry-run"))
    assert gate("verify", context("push"))
    for override in ({"github.repository": "other/fx-lens"}, {"github.ref": "refs/heads/topic"},
                     {"vars.FX_PUBLIC_RATES_ENABLED": ""}, {"vars.FX_PUBLIC_RATES_ENABLED": "false"}):
        assert not gate("refresh", schedule | override)
        assert not gate("build", context("push") | override)
        assert not gate("deploy", context("push") | override)
    assert gate("deploy", context("push"))
    for value in ("", "false"):
        override = {"vars.FX_PAGES_ENABLED": value}
        assert not gate("build", context("push") | override)
        assert not gate("deploy", context("push") | override)


def test_pages_build_requires_literal_opt_in_before_data_checkout():
    steps = JOBS["build"]["steps"]
    verify = next(s for s in steps if "--check-approval" in s.get("run", ""))
    checkout = next(s for s in steps if s.get("with", {}).get("path") == "published")
    assert steps.index(verify) < steps.index(checkout)
    assert verify["env"]["FX_PAGES_ENABLED"] == "${{ vars.FX_PAGES_ENABLED }}"
    assert gate("build", context("push", **{"vars.FX_PAGES_ENABLED": "TRUE"}))
    # Exercise the actual shell guard without starting the approval CLI.
    script = verify["run"].replace("python3 -m scripts.public_rates --check-approval", "echo passed")
    for value in ("", "false", "1", "TRUE", "True", "true"):
        result = subprocess.run(["bash", "-e", "-c", script], env={"FX_PAGES_ENABLED": value},
                                text=True, capture_output=True)
        assert (result.returncode == 0) == (value == "true")
        assert result.stdout == ("passed\n" if value == "true" else "")


def test_serial_writer_and_exact_state_pages_deployment():
    assert REFRESH["permissions"] == {}
    assert set(JOBS) == {"verify", "refresh", "news", "weekly", "build", "deploy"}
    lock = REFRESH["concurrency"]
    assert lock["cancel-in-progress"] is False
    assert "inputs.mode == 'dry-run'" in lock["group"] and "&& github.run_id || 'production'" in lock["group"]
    assert "inputs.mode == 'news-check'" in lock["group"] and "news-publish" not in lock["group"]
    writer, build, deploy = (JOBS[key] for key in ("refresh", "build", "deploy"))
    assert writer["needs"] == "verify" and writer["environment"] == "fx-rates"
    assert writer["permissions"] == {"contents": "write"}
    assert writer["steps"][0]["with"]["ref"] == "refs/heads/main"
    script = commands(writer)
    assert script.index("--check-approval") < script.index("--refresh") < script.index("git add")
    assert re.findall(r"git add .*", script) == ["git add -- data/public/rates.json"]
    assert "git diff --cached --quiet" in script and "git diff --cached --check" in script
    assert "push origin HEAD:refs/heads/fx-data" in script
    for forbidden in ("--force", "--no-verify", "data/private", "--accept-revision", "secrets."):
        assert forbidden not in str(REFRESH)
    for job in (writer, build):
        assert "git/ref/heads/main" in commands(job)
        assert "git/ref/heads/fx-data" in commands(job)
        data = next(step["with"] for step in job["steps"] if step.get("with", {}).get("path") == "published")
        assert data["sparse-checkout"] == "/data/public/"
    assert build["needs"] == ["verify", "refresh", "news", "weekly"]
    assert build["permissions"] == {"contents": "read", "pages": "read"}
    assert build["steps"][0]["with"]["ref"] == "${{ github.sha }}"
    assert "needs.refresh.outputs.data_sha || needs.weekly.outputs.data_sha || 'refs/heads/fx-data'" in str(build["steps"])
    pages = next(step for step in build["steps"] if step.get("uses", "").startswith("actions/configure-pages@"))
    assert pages["with"]["enablement"] is False
    assert "scripts.build --require-public --check" in commands(build)
    assert "--demo" not in commands(build)
    upload = build["steps"][-1]
    assert upload["uses"].startswith("actions/upload-pages-artifact@")
    assert upload["with"]["path"] == "dist/"
    assert upload["with"]["include-hidden-files"] is False
    assert deploy["needs"] == "build"
    assert deploy["permissions"] == {"pages": "write", "id-token": "write"}
    assert deploy["environment"]["name"] == "github-pages"
    assert len(deploy["steps"]) == 1
    action = deploy["steps"][0]
    assert action["uses"].startswith("actions/deploy-pages@")
    assert action["with"]["artifact_name"] == upload["with"]["name"]
    assert "github.run_attempt" in upload["with"]["name"]


@pytest.mark.parametrize("enabled", ["", "false", "true"])
@pytest.mark.parametrize("event, mode", [("schedule", ""), ("workflow_dispatch", "news-publish")])
def test_weekly_routes_are_isolated_and_opt_in(enabled, event, mode):
    flags = {"vars.FX_WEEKLY_NEWS_ENABLED": enabled}
    ctx = context(event, mode, **flags)
    if event == "schedule":
        ctx["github.event.schedule"] = WEEKLY
    assert gate("verify", ctx) == (event == "workflow_dispatch" or enabled == "true")
    assert gate("news", ctx) == (enabled == "true")
    assert not gate("refresh", ctx) and not gate("weekly", ctx) and not gate("build", ctx)
    assert not gate("weekly", ctx | {"needs.news.result": "success"})
    ctx.update({"needs.news.result": "success", "needs.news.outputs.candidate": "example"})
    assert gate("weekly", ctx) == (enabled == "true")
    assert not gate("weekly", ctx | {"needs.news.result": "failure"})
    ctx.update({"needs.weekly.result": "success", "needs.weekly.outputs.data_sha": "a" * 40})
    assert not gate("build", ctx)
    ctx["needs.weekly.outputs.changed"] = "true"
    assert gate("build", ctx) == (enabled == "true")
    for change in ({"needs.news.result": "failure"}, {"needs.weekly.result": "skipped"},
                   {"needs.weekly.result": "failure"}, {"needs.weekly.outputs.data_sha": ""},
                   {"needs.refresh.result": "success"}, {"needs.verify.result": "failure"},
                   {"vars.FX_PAGES_ENABLED": "false"}, {"active": False}):
        assert not gate("build", ctx | change)
    if event == "schedule":
        wrong_trigger = ({"github.event.schedule": DAILY}, {"github.event.schedule": "0 1 * * *"})
    else:
        wrong_trigger = ({"inputs.mode": "dry-run"}, {"inputs.mode": "refresh"}, {"github.event_name": "push"})
    for change in ({"github.repository": "fork/fx-lens"}, {"github.ref": "refs/heads/other"}, *wrong_trigger,
                   {"vars.FX_PUBLIC_RATES_ENABLED": ""}, {"vars.FX_PUBLIC_RATES_ENABLED": "false"}):
        assert all(not gate(job, ctx | change) for job in ("news", "weekly", "build"))
    for event, mode in (("workflow_dispatch", "dry-run"), ("workflow_dispatch", "refresh"),
                        ("workflow_dispatch", "deploy"), ("push", ""), ("pull_request", ""), ("schedule", "")):
        other = context(event, mode, **flags)
        assert not gate("news", other) and not gate("weekly", other)
        if gate("refresh", other):
            other.update({"needs.refresh.result": "success", "needs.refresh.outputs.changed": "true",
                          "needs.refresh.outputs.data_sha": "b" * 40})
            assert gate("build", other)
    check = context("workflow_dispatch", "news-check", **flags) | {
        "needs.news.result": "success", "needs.news.outputs.candidate": "example"}
    assert gate("news", check) == (enabled == "true")
    assert not any(gate(job, check) for job in ("refresh", "weekly", "build"))


def test_weekly_handoff_never_interpolates_feed_text_into_shell():
    fetch, writer = JOBS["news"], JOBS["weekly"]
    assert fetch["needs"] == "verify" and writer["needs"] == ["verify", "news"]
    assert fetch["permissions"] == {"contents": "read"} and "environment" not in fetch
    assert writer["permissions"] == {"contents": "write"} and writer["environment"] == "fx-rates"
    assert "github.token" not in str(fetch) and "git add" not in commands(fetch)
    assert "scripts.weekly --candidate" in commands(fetch) and "--candidate" not in commands(writer)
    assert writer["steps"][-1] == JOBS["refresh"]["steps"][-1]
    assert writer["steps"][-1]["env"]["BASE_SHA"] == "${{ steps.data.outputs.commit }}"
    for job in (fetch, writer):
        assert job["steps"][0]["with"]["ref"] == "refs/heads/main"
        assert 'test "$FX_WEEKLY_NEWS_ENABLED" = true' in commands(job)
        assert 'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"' in commands(job)
        assert "scripts.public_rates --check-approval" in commands(job)
        assert "${{" not in commands(job)
    step = next(step for step in writer["steps"] if "--persist" in step.get("run", ""))
    assert step["env"]["NEWS_CANDIDATE"] == "${{ needs.news.outputs.candidate }}"
    assert step["env"]["FETCH_BASE"] == "${{ needs.news.outputs.base_sha }}"
    assert 'test "$(git -C published rev-parse HEAD)" = "$FETCH_BASE"' in step["run"]
    assert re.findall(r"git add .*", commands(writer)) == [
        "git add -- data/public/brief.json", "git add -- data/public/summary.json",
    ]
    assert "scripts.build --require-public" in step["run"]
    assert commands(writer).index("--persist") < commands(writer).index("git add")


@pytest.mark.parametrize("job,filename,other", [
    ("refresh", "rates.json", "brief.json"), ("weekly", "brief.json", "rates.json"),
])
def test_real_review_step_only_commits_its_file_and_skips_repeats(tmp_path, job, filename, other):
    # Exercise the YAML from a throwaway checkout. No remote or push step.
    data = tmp_path / "data/public"
    data.mkdir(parents=True)
    env = {"GITHUB_WORKSPACE": str(ROOT), "PATH": "/usr/bin:/bin", "HOME": str(tmp_path)}
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True, env=env).strip()

    git("init", "-q")
    (data / other).write_bytes(b"other\n")
    git("add", "--", "data/public/" + other)
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "seed")
    (data / filename).write_bytes(b"changed\n")
    script = next(step["run"] for step in JOBS[job]["steps"] if "git add --" in step.get("run", ""))
    for _ in range(2):
        subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, check=True, env=env, capture_output=True)
        assert git("rev-list", "--count", "HEAD") == "2"
        assert git("diff", "--name-only", "HEAD^", "HEAD") == "data/public/" + filename
        assert (data / other).read_bytes() == b"other\n"
    tree = next(step["run"] for step in JOBS[job]["steps"] if "git ls-tree" in step.get("run", ""))
    subprocess.run(["bash", "-e", "-c", tree], cwd=tmp_path, check=True, env=env)
    if job == "weekly":
        summary = data / "summary.json"
        summary.write_bytes(b"new summary\n")
        for _ in range(2):
            subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, check=True, env=env, capture_output=True)
            assert git("rev-list", "--count", "HEAD") == "3"
            assert git("diff", "--name-only", "HEAD^", "HEAD") == "data/public/summary.json"
            subprocess.run(["bash", "-e", "-c", tree], cwd=tmp_path, check=True, env=env)
        summary.unlink()
        (data / filename).write_bytes(b"new week\n")
        subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, check=True, env=env, capture_output=True)
        assert git("diff", "--name-only", "HEAD^", "HEAD").splitlines() == [
            "data/public/brief.json", "data/public/summary.json",
        ]
    (data / "unapproved.json").write_text("extra")
    git("add", "--", "data/public/unapproved.json")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "extra")
    assert subprocess.run(["bash", "-e", "-c", tree], cwd=tmp_path, env=env).returncode != 0
