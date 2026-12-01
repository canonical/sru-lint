import unittest
from types import SimpleNamespace
from unittest.mock import patch

from sru_lint.common.launchpad_helper import LaunchpadHelper


class TestBugTargeting(unittest.TestCase):
    def setUp(self):
        self.helper = LaunchpadHelper()

    def test_series_target_does_not_require_target_resource(self):
        task = SimpleNamespace(
            target_link="https://api.launchpad.net/devel/ubuntu/jammy/+source/gnome-shell",
            bug_target_name="gnome-shell (Ubuntu Jammy)",
            target=SimpleNamespace(),
        )
        with patch.object(self.helper, "get_bug", return_value=SimpleNamespace(bug_tasks=[task])):
            self.assertTrue(self.helper.is_bug_targeted(2174851, "gnome-shell", "jammy"))

    def test_only_exact_ubuntu_package_and_series_match(self):
        links = [
            "https://api.launchpad.net/devel/ubuntu/+source/gnome-shell",
            "https://api.launchpad.net/devel/ubuntu/noble/+source/gnome-shell",
            "https://api.launchpad.net/devel/ubuntu/jammy/+source/other-package",
            "https://api.launchpad.net/devel/other/jammy/+source/gnome-shell",
            "https://api.launchpad.net/devel/ubuntu/jammy-extra/+source/gnome-shell",
        ]
        tasks = [SimpleNamespace(target_link=link) for link in links]
        with patch.object(self.helper, "get_bug", return_value=SimpleNamespace(bug_tasks=tasks)):
            self.assertFalse(self.helper.is_bug_targeted(2174851, "gnome-shell", "jammy"))

    def test_missing_target_link_does_not_report_untargeted(self):
        task = SimpleNamespace(bug_target_name="gnome-shell (Ubuntu Jammy)")
        with patch.object(self.helper, "get_bug", return_value=SimpleNamespace(bug_tasks=[task])):
            with self.assertRaises(AttributeError):
                self.helper.is_bug_targeted(2174851, "gnome-shell", "jammy")
