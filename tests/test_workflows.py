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
WEEKLY = "15 23 * * 0"  # Reserved for later phases. It must not run yet.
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
    assert 'test "$tracked" = data/public/rates.json' in script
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
    assert events["schedule"] == [{"cron": DAILY}]
    assert events["push"] == {"branches": ["main"]}
    mode = events["workflow_dispatch"]["inputs"]["mode"]
    assert mode["type"] == "choice" and mode["default"] == "dry-run"
    assert mode["options"] == ["dry-run", "refresh", "deploy"]
    assert WEEKLY in (ROOT / "AGENTS.md").read_text("utf-8")
    assert WEEKLY not in str(REFRESH)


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
    assert set(JOBS) == {"verify", "refresh", "build", "deploy"}
    lock = REFRESH["concurrency"]
    assert lock["cancel-in-progress"] is False
    assert "inputs.mode == 'dry-run' && github.run_id || 'production'" in lock["group"]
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
    assert build["needs"] == ["verify", "refresh"]
    assert build["permissions"] == {"contents": "read", "pages": "read"}
    assert build["steps"][0]["with"]["ref"] == "${{ github.sha }}"
    assert "needs.refresh.outputs.data_sha || 'refs/heads/fx-data'" in str(build["steps"])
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
