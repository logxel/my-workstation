#!/usr/bin/env python3
"""Verify shell_config deploys user-level Cargo defaults without env overrides."""

import tomllib
import unittest
from pathlib import Path

import yaml
from jinja2 import Environment


ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "ansible/roles/shell_config/tasks/main.yml"
ZSHRC_TEMPLATE = ROOT / "ansible/roles/shell_config/templates/zshrc.j2"
CARGO_TEMPLATE = ROOT / "ansible/roles/shell_config/templates/cargo-config.toml.j2"


class CargoConfigMigrationTest(unittest.TestCase):
    def render_cargo_config(self, home="/home/tester"):
        return Environment().from_string(CARGO_TEMPLATE.read_text()).render(
            local_home=home,
            ansible_managed="Ansible managed",
        )

    def test_user_cargo_config_sets_central_target_dir_and_dependency_debug_policy(self):
        config = tomllib.loads(self.render_cargo_config())

        self.assertEqual(
            config["build"]["target-dir"],
            "/home/tester/.cache/cargo-target",
        )
        self.assertIs(
            config["profile"]["dev"]["package"]["*"]["debug"],
            False,
        )

    def test_zshrc_no_longer_exports_cargo_target_dir(self):
        rendered = Environment().from_string(ZSHRC_TEMPLATE.read_text()).render(
            oh_my_zsh_theme="robbyrussell",
            oh_my_zsh_plugins=["git"],
            dotfiles_editor_command="code --wait",
        )

        self.assertNotIn("CARGO_TARGET_DIR", rendered)
        self.assertIn('export BUN_INSTALL="$HOME/.bun"', rendered)
        self.assertIn('export GOCACHE="$HOME/.cache/go-build"', rendered)

    def test_shell_config_deploys_managed_cargo_config(self):
        tasks = yaml.safe_load(TASKS.read_text())

        cargo_dir = next(
            task for task in tasks
            if task.get("name") == "Ensure ~/.cargo exists"
        )
        self.assertEqual(cargo_dir["ansible.builtin.file"]["path"], "{{ local_home }}/.cargo")
        self.assertEqual(cargo_dir["ansible.builtin.file"]["state"], "directory")
        self.assertIn("shell-config", cargo_dir["tags"])

        cargo_config = next(
            task for task in tasks
            if task.get("name") == "Deploy the managed ~/.cargo/config.toml"
        )
        template = cargo_config["ansible.builtin.template"]
        self.assertEqual(template["src"], "cargo-config.toml.j2")
        self.assertEqual(template["dest"], "{{ local_home }}/.cargo/config.toml")
        self.assertEqual(template["mode"], "0644")
        self.assertTrue(template["force"])
        self.assertIn("shell-config", cargo_config["tags"])


if __name__ == "__main__":
    unittest.main()
