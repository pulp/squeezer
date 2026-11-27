#!/usr/bin/python

# copyright (c) 2026, Pulp Project
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)


DOCUMENTATION = r"""
---
module: git_remote
short_description: Manage Git remotes for Pulp file repositories
description:
  - This performs CRUD operations on file-plugin Git remotes in a Pulp API server instance.
  - Requires Pulp file plugin version 3.104.0 or later.
options:
  git_ref:
    description:
      - A Git ref, such as a branch, tag, or commit SHA.
    type: str
extends_documentation_fragment:
  - pulp.squeezer.pulp.remote
  - pulp.squeezer.pulp.entity_state
  - pulp.squeezer.pulp
author:
  - Pulp Project (@pulp)
"""

EXAMPLES = r"""
- name: Read list of Git remotes from Pulp
  pulp.squeezer.git_remote:
    pulp_url: https://pulp.example.org
    username: admin
    password: password
  register: remote_status
- name: Report Pulp Git remotes
  debug:
    var: remote_status

- name: Create a Git remote
  pulp.squeezer.git_remote:
    pulp_url: https://pulp.example.org
    username: admin
    password: password
    name: new_git_remote
    url: https://example.org/files.git
    git_ref: main
    state: present

- name: Delete a Git remote
  pulp.squeezer.git_remote:
    pulp_url: https://pulp.example.org
    username: admin
    password: password
    name: new_git_remote
    state: absent
"""

RETURN = r"""
  remotes:
    description: List of Git remotes
    type: list
    returned: when no name is given
  remote:
    description: Git remote details
    type: dict
    returned: when name is given
"""


import traceback

from ansible_collections.pulp.squeezer.plugins.module_utils.pulp_glue import PulpRemoteAnsibleModule

try:
    from pulp_glue.file.context import PulpFileGitRemoteContext

    PULP_GLUE_IMPORT_ERR = None
except ImportError:
    PULP_GLUE_IMPORT_ERR = traceback.format_exc()
    PulpFileGitRemoteContext = None


def main():
    with PulpRemoteAnsibleModule(
        context_class=PulpFileGitRemoteContext,
        import_errors=[("pulp-glue", PULP_GLUE_IMPORT_ERR)],
        argument_spec={
            "git_ref": {},
        },
        required_if=[("state", "present", ["name"]), ("state", "absent", ["name"])],
    ) as module:
        natural_key = {"name": module.params["name"]}
        desired_attributes = {
            key: module.params[key]
            for key in ["git_ref"]
            if module.params[key] is not None
        }

        module.process(natural_key, desired_attributes)


if __name__ == "__main__":
    main()
