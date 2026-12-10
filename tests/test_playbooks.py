import json
import os
import sys

import ansible_runner
import pytest
from packaging.version import Version
from pulp_glue.common import __version__ as pulp_glue_version

TEST_NAMES = [name[:-5] for name in os.listdir("tests/playbooks") if name.endswith(".yaml")]

IGNORED_WARNINGS = []

# Recorded with pulp-glue 0.41, which adds "repository_version": null to these
# distribution requests; older pulp-glue cannot replay them, only run them live.
NEEDS_GLUE_0_41_TO_REPLAY = {"file_distribution", "rpm_distribution"}


def skip_unreplayable(test_name):
    if test_name in NEEDS_GLUE_0_41_TO_REPLAY and Version(pulp_glue_version) < Version("0.41"):
        pytest.skip(f"The {test_name} cassettes need pulp-glue>=0.41 to replay.")


# Clean environment from anything that could cause encoding problems
if sys.version_info[0] == 2:
    for envvar in os.environ:
        try:
            os.environ[envvar] = os.environ[envvar].decode("utf-8").encode("ascii", "ignore")
        except UnicodeError:
            os.environ.pop(envvar)


def run_playbook_vcr(tmp_path, test_name, extra_vars=None, record=False, check_mode=False):
    if extra_vars is None:
        extra_vars = {}
    limit = None
    if record:
        # Cassettes that are to be overwritten must be deleted first
        record_mode = "once"
        extra_vars["recording"] = True
    else:
        # Never reach out to the internet
        record_mode = "none"
        # Only run the tests (skip fixtures)
        limit = "tests"

    # Dump recording parameters to json-file and pass its name by environment
    test_params = {
        "test_name": test_name,
        "serial": 0,
        "record_mode": record_mode,
        "check_mode": check_mode,
    }
    params_file = tmp_path / f"test_params_{test_name}.json"
    params_file.write_text(json.dumps(test_params))
    os.environ["PAM_TEST_VCR_PARAMS_FILE"] = str(params_file)
    return run_playbook(
        tmp_path, test_name, extra_vars=extra_vars, limit=limit, check_mode=check_mode
    )


def run_playbook(tmp_path, test_name, extra_vars=None, limit=None, check_mode=False):
    # Assemble parameters for playbook call
    playbook = test_name + ".yaml"
    os.environ["XDG_CACHE_HOME"] = str(tmp_path / "cache")
    os.environ["ANSIBLE_CONFIG"] = os.path.join(os.getcwd(), "ansible.cfg")
    os.environ["ANSIBLE_LOCAL_TEMP"] = str(tmp_path / "local_tmp")
    os.environ["ANSIBLE_REMOTE_TEMP"] = str(tmp_path / "remote_tmp")
    kwargs = {}
    kwargs["playbook"] = os.path.join(os.getcwd(), "tests", "playbooks", playbook)
    kwargs["inventory"] = os.path.join(os.getcwd(), "tests", "inventory", "hosts")
    kwargs["verbosity"] = 4
    if extra_vars:
        kwargs["extravars"] = extra_vars
    if limit:
        kwargs["limit"] = limit
    if check_mode:
        kwargs["cmdline"] = "--check"
    return ansible_runner.run(**kwargs)


@pytest.mark.parametrize("test_name", TEST_NAMES)
def test_playbook(tmp_path, test_name, vcrmode, pulp_container_log):
    if vcrmode == "live":
        run = run_playbook(tmp_path, test_name)
    else:
        record = vcrmode == "record"
        if not record:
            skip_unreplayable(test_name)
        run = run_playbook_vcr(tmp_path, test_name, record=record)
    assert run.rc == 0

    for event in run.events:
        event_warnings = [
            warning
            for warning in event.get("event_data", {}).get("res", {}).get("warnings", [])
            if warning not in IGNORED_WARNINGS
        ]
        assert [] == event_warnings, str(event_warnings)


@pytest.mark.parametrize("test_name", TEST_NAMES)
def test_check_mode(tmp_path, test_name, vcrmode):
    assert vcrmode == "replay", "Check-mode tests only work in replay."
    if test_name == "repair":
        pytest.skip("Repair does not allow check_mode operationt.")
    skip_unreplayable(test_name)
    run = run_playbook_vcr(tmp_path, test_name, check_mode=True)
    assert run.rc == 0
