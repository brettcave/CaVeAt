import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/delete-merged-branch.yml"
CALLER = ROOT / ".github/workflows/cleanup-branches.yml"
BRANCH = "feature/fix#1"
SHA = "merged-sha"

GH_STUB = r'''#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
if not args or args[0] != "api":
    print("unexpected gh command", file=sys.stderr)
    sys.exit(2)
endpoint = args[-1]
config = json.loads(Path(os.environ["GH_STUB_CONFIG"]).read_text())
with Path(os.environ["GH_CALL_LOG"]).open("a") as log:
    log.write(json.dumps(args) + "\n")

if "-X" in args and args[args.index("-X") + 1] == "DELETE":
    response = config["delete"]
elif "/branches/" in endpoint:
    response = config["branch"]
elif "/pulls?" in endpoint and "&head=" in endpoint:
    response = config["pulls_head"]
elif "/pulls?" in endpoint and "&base=" in endpoint:
    response = config["pulls_base"]
else:
    print("unexpected API endpoint", file=sys.stderr)
    sys.exit(2)

status = response.get("status", 200)
exit_code = response.get("exit_code", 0 if 200 <= status < 300 else 1)
if exit_code == 0 or response.get("stdout_on_error", True):
    body = response.get("body", "")
    if isinstance(body, str):
        sys.stdout.write(body)
    else:
        sys.stdout.write(json.dumps(body))
if response.get("stderr"):
    print(response["stderr"], file=sys.stderr)
sys.exit(exit_code)
'''


def workflow_on(workflow):
    # PyYAML's YAML 1.1 resolver treats the GitHub Actions key `on` as a boolean.
    return workflow.get("on", workflow.get(True))


@pytest.fixture
def workflow_script():
    workflow = yaml.safe_load(WORKFLOW.read_text())
    return workflow["jobs"]["delete"]["steps"][0]["run"]


@pytest.fixture
def gh_runner(tmp_path, workflow_script):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text(GH_STUB)
    gh.chmod(0o755)
    config_path = tmp_path / "gh-config.json"
    log_path = tmp_path / "gh-calls.jsonl"

    def run(config=None, **inputs):
        full_config = default_config()
        if config:
            full_config.update(config)
        config_path.write_text(json.dumps(full_config))
        env = os.environ.copy()
        env.update(
            {
                "PATH": f"{bindir}{os.pathsep}{env['PATH']}",
                "GH_STUB_CONFIG": str(config_path),
                "GH_CALL_LOG": str(log_path),
                "REPOSITORY": "acme/project",
                "MERGED": "true",
                "HEAD_REPOSITORY": "acme/project",
                "HEAD_BRANCH": BRANCH,
                "HEAD_SHA": SHA,
                "DEFAULT_BRANCH": "main",
            }
        )
        env.update(inputs)
        log_path.write_text("")
        result = subprocess.run(
            ["bash", "-e", "-c", workflow_script],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )
        calls = [json.loads(line) for line in log_path.read_text().splitlines()]
        return result, calls

    return run


def branch_response(**updates):
    response = {
        "name": BRANCH,
        "protected": False,
        "commit": {"sha": SHA},
    }
    response.update(updates)
    return {"status": 200, "body": response}


def default_config():
    return {
        "branch": branch_response(),
        "pulls_head": {"status": 200, "body": []},
        "pulls_base": {"status": 200, "body": []},
        "delete": {"status": 204, "body": ""},
    }


def test_script_is_a_single_inline_bash_step_with_env_only_event_values(workflow_script):
    workflow = yaml.safe_load(WORKFLOW.read_text())
    job = workflow["jobs"]["delete"]
    assert len(job["steps"]) == 1
    step = job["steps"][0]
    assert step["run"].startswith("set -euo pipefail")
    assert "${{" not in step["run"]
    assert "python" not in step["run"]
    assert "printf 'Branch %q:" in step["run"]
    assert step["env"]["GH_TOKEN"] == "${{ github.token }}"
    assert set(step["env"]) == {
        "GH_TOKEN",
        "REPOSITORY",
        "MERGED",
        "HEAD_REPOSITORY",
        "HEAD_BRANCH",
        "HEAD_SHA",
        "DEFAULT_BRANCH",
    }
    assert workflow_on(workflow).get("workflow_call") is None
    assert "inputs" not in workflow_on(workflow)
    assert "secrets" not in workflow_on(workflow)
    assert job["if"] == (
        "github.event.pull_request.merged == true && "
        "github.event.pull_request.head.repo.full_name == github.repository"
    )
    assert job["timeout-minutes"] == 5
    assert job["permissions"] == {"contents": "write", "pull-requests": "read"}
    assert "permissions" not in workflow


def test_caller_runs_on_main_closed_pull_requests_without_inputs():
    caller = yaml.safe_load(CALLER.read_text())
    trigger = workflow_on(caller)["pull_request"]
    assert trigger["branches"] == ["main"]
    assert trigger["types"] == ["closed"]
    job = caller["jobs"]["delete-merged-branch"]
    assert job["if"] == "github.event.pull_request.merged == true"
    assert job["uses"] == "./.github/workflows/delete-merged-branch.yml"
    assert "with" not in job
    assert caller["permissions"] == {}
    assert job["permissions"] == {"contents": "write", "pull-requests": "read"}


def test_nonmerged_pull_request_is_ignored_without_api_calls(gh_runner):
    result, calls = gh_runner(MERGED="false")
    assert result.returncode == 0
    assert "not merged" in result.stdout
    assert calls == []


def test_fork_head_is_ignored_without_api_calls(gh_runner):
    result, calls = gh_runner(HEAD_REPOSITORY="contributor/project")
    assert result.returncode == 0
    assert "another repository" in result.stdout
    assert calls == []


def test_default_branch_is_ignored_without_api_calls(gh_runner):
    result, calls = gh_runner(HEAD_BRANCH="main")
    assert result.returncode == 0
    assert "default branch" in result.stdout
    assert calls == []


@pytest.mark.parametrize("stdout_on_error", [True, False])
def test_already_absent_branch_is_success_only_for_known_branch_not_found(gh_runner, stdout_on_error):
    result, calls = gh_runner(
        {
            "branch": {
                "status": 404,
                "body": {"message": "Branch not found"},
                "stderr": "gh: Branch not found (HTTP 404)",
                "stdout_on_error": stdout_on_error,
            }
        }
    )
    assert result.returncode == 0
    assert "already deleted" in result.stdout
    assert len(calls) == 1
    assert calls[0][-1] == "repos/acme/project/branches/feature%2Ffix%231"


def test_generic_not_found_api_error_is_not_treated_as_absence(gh_runner):
    result, calls = gh_runner(
        {
            "branch": {
                "status": 404,
                "body": {"message": "Not Found"},
                "stderr": "gh: Not Found (HTTP 404)",
            }
        }
    )
    assert result.returncode != 0
    assert "Branch lookup failed" in result.stderr
    assert len(calls) == 1


@pytest.mark.parametrize("branch_body", [{"name": "replacement"}, {}, {"name": 42}])
def test_branch_name_mismatch_means_branch_was_renamed_or_deleted(gh_runner, branch_body):
    result, calls = gh_runner({"branch": {"status": 200, "body": branch_body}})
    assert result.returncode == 0
    assert "renamed or deleted" in result.stdout
    assert len(calls) == 1


def test_protected_branch_is_not_deleted(gh_runner):
    result, calls = gh_runner({"branch": branch_response(protected=True)})
    assert result.returncode == 0
    assert "protected" in result.stdout
    assert len(calls) == 1
    assert all("DELETE" not in call for call in calls)


def test_malformed_protection_status_fails_without_delete(gh_runner):
    result, calls = gh_runner({"branch": branch_response(protected="false")})
    assert result.returncode != 0
    assert "protection status" in result.stderr
    assert len(calls) == 1
    assert all("DELETE" not in call for call in calls)


def test_branch_moved_since_merge_is_not_deleted(gh_runner):
    result, calls = gh_runner({"branch": branch_response(commit={"sha": "newer-sha"})})
    assert result.returncode == 0
    assert "moved after the merge" in result.stdout
    assert len(calls) == 1


def test_open_head_pull_request_prevents_deletion_and_branch_query_is_encoded(gh_runner):
    pull = {"head": {"ref": BRANCH}, "base": {"ref": "main"}}
    result, calls = gh_runner({"pulls_head": {"status": 200, "body": [pull]}})
    assert result.returncode == 0
    assert "head of an open pull request" in result.stdout
    assert len(calls) == 2
    assert "head=acme%3Afeature%2Ffix%231" in calls[1][-1]
    assert "--paginate" not in calls[1]
    assert "per_page=1" in calls[1][-1]


def test_open_base_pull_request_prevents_deletion(gh_runner):
    pull = {"head": {"ref": "other"}, "base": {"ref": BRANCH}}
    result, calls = gh_runner({"pulls_base": {"status": 200, "body": [pull]}})
    assert result.returncode == 0
    assert "base of an open pull request" in result.stdout
    assert len(calls) == 3
    assert "head=acme%3Afeature%2Ffix%231" in calls[1][-1]
    assert "base=feature%2Ffix%231" in calls[2][-1]
    assert "per_page=1" in calls[1][-1]
    assert "per_page=1" in calls[2][-1]


def test_unchanged_unprotected_branch_without_open_prs_is_deleted(gh_runner):
    result, calls = gh_runner()
    assert result.returncode == 0
    assert "was deleted" in result.stdout
    assert len(calls) == 4
    assert calls[0][-1] == "repos/acme/project/branches/feature%2Ffix%231"
    assert "head=acme%3Afeature%2Ffix%231" in calls[1][-1]
    assert "base=feature%2Ffix%231" in calls[2][-1]
    assert "per_page=1" in calls[1][-1]
    assert "per_page=1" in calls[2][-1]
    assert calls[3][1:3] == ["-X", "DELETE"]
    assert calls[3][-1] == "repos/acme/project/git/refs/heads/feature%2Ffix%231"
    assert all("--include" not in call and "--paginate" not in call for call in calls)


def test_shell_metacharacters_in_branch_are_data_and_logged_escaped(gh_runner, tmp_path):
    marker = tmp_path / "branch-injected"
    branch = f'feat/a$(touch${{IFS}}{marker})"#%&x'
    result, calls = gh_runner(
        {"branch": branch_response(name=branch)},
        HEAD_BRANCH=branch,
    )
    assert result.returncode == 0
    assert not marker.exists()
    assert branch not in result.stdout
    assert len(calls) == 4
    encoded_prefix = "feat%2Fa%24%28touch%24%7BIFS%7D"
    assert calls[0][-1].startswith(f"repos/acme/project/branches/{encoded_prefix}")
    assert "%29%22%23%25%26x" in calls[0][-1]
    assert calls[1][-1].endswith(f"head=acme%3A{calls[0][-1].split('/branches/', 1)[1]}&per_page=1")
    assert calls[3][-1] == calls[0][-1].replace("/branches/", "/git/refs/heads/")


def test_branch_lookup_api_error_with_json_stdout_and_stderr_fails(gh_runner):
    result, calls = gh_runner(
        {
            "branch": {
                "status": 500,
                "body": {"message": "Internal Server Error"},
                "stderr": "gh: HTTP 500",
            }
        }
    )
    assert result.returncode != 0
    assert "Branch lookup failed" in result.stderr
    assert "gh: HTTP 500" in result.stderr
    assert len(calls) == 1


@pytest.mark.parametrize("lookup", ["pulls_head", "pulls_base"])
def test_open_pull_request_api_error_with_json_stdout_fails(gh_runner, lookup):
    config = {
        lookup: {
            "status": 403,
            "body": {"message": "Resource not accessible by integration"},
            "stderr": "gh: HTTP 403",
        }
    }
    result, calls = gh_runner(config)
    assert result.returncode != 0
    assert "Open pull request" in result.stderr
    assert "lookup failed" in result.stderr
    assert "gh: HTTP 403" in result.stderr
    assert len(calls) == (2 if lookup == "pulls_head" else 3)
    assert all("DELETE" not in call for call in calls)


def test_unexpected_open_pull_request_response_is_not_treated_as_empty(gh_runner):
    result, calls = gh_runner({"pulls_head": {"status": 200, "body": {"message": "unexpected"}}})
    assert result.returncode != 0
    assert "invalid response" in result.stderr
    assert len(calls) == 2
    assert all("DELETE" not in call for call in calls)


def test_delete_api_error_with_json_stdout_and_stderr_fails(gh_runner):
    result, calls = gh_runner(
        {
            "delete": {
                "status": 403,
                "body": {"message": "Forbidden"},
                "stderr": "gh: HTTP 403",
            }
        }
    )
    assert result.returncode != 0
    assert "Branch deletion failed" in result.stderr
    assert "gh: HTTP 403" in result.stderr
    assert len(calls) == 4


@pytest.mark.parametrize("stdout_on_error", [True, False])
def test_branch_deleted_between_lookup_and_delete_is_success(gh_runner, stdout_on_error):
    result, calls = gh_runner(
        {
            "delete": {
                "status": 422,
                "body": {"message": "Reference does not exist"},
                "stderr": "gh: Reference does not exist (HTTP 422)",
                "stdout_on_error": stdout_on_error,
            }
        }
    )
    assert result.returncode == 0
    assert "already deleted" in result.stdout
    assert len(calls) == 4


def test_delete_404_is_not_accepted_as_already_deleted(gh_runner):
    result, calls = gh_runner(
        {
            "delete": {
                "status": 404,
                "body": {"message": "Reference does not exist"},
                "stderr": "gh: Reference does not exist (HTTP 404)",
            }
        }
    )
    assert result.returncode != 0
    assert "Branch deletion failed" in result.stderr
    assert len(calls) == 4
