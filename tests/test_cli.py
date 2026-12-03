import configparser
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import git_blame_denial as denial


SCRIPT = Path(denial.__file__).resolve()


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.home = self.root / "home"
        self.home.mkdir()
        self.env = os.environ.copy()
        self.env.update(
            HOME=str(self.home),
            USERPROFILE=str(self.home),
            GIT_CONFIG_GLOBAL=str(self.home / "gitconfig"),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_TERMINAL_PROMPT="0",
            GIT_OPTIONAL_LOCKS="0",
        )
        self.env.pop("GIT_CONFIG", None)
        self.env.pop("GIT_DIR", None)
        self.env.pop("GIT_WORK_TREE", None)
        self.run_git("init", "--quiet")
        self.run_git("config", "user.name", "Current Developer")
        self.run_git("config", "user.email", "me@example.com")
        self.run_git("config", "core.autocrlf", "false")
        self.file = self.repo / "file with spaces.txt"
        self.file.write_bytes(b"first line\n")
        self.commit("First Author", "me@example.com")
        with self.file.open("ab") as file:
            file.write(b"second line\n")
        self.commit("Another Developer", "other@example.com")
        with self.file.open("ab") as file:
            file.write(b"third line\n")
        self.commit("Current Developer", "elsewhere@example.com")

    def run_git(self, *args, env=None, check=True):
        return subprocess.run(
            ["git", *args], cwd=self.repo, env=env or self.env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=check,
        )

    def commit(self, name, email):
        self.run_git("add", "--", self.file.name)
        env = self.env.copy()
        env.update(
            GIT_AUTHOR_NAME=name,
            GIT_AUTHOR_EMAIL=email,
            GIT_COMMITTER_NAME=name,
            GIT_COMMITTER_EMAIL=email,
        )
        self.run_git("commit", "--quiet", "-m", "It seemed fine", env=env)

    def cli(self, *args, cwd=None, env=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=cwd or self.repo, env=env or self.env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

    def test_multiple_authors_match_by_name_or_email(self):
        original = denial.parse_blame(
            self.run_git("blame", "--line-porcelain", "--", self.file.name).stdout
        )
        result = self.cli(self.file.name, "--alias", "Definitely Not Me")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 3)
        self.assertIn(b"Definitely Not Me", lines[0])
        self.assertIn(b"Another Developer", lines[1])
        self.assertIn(b"Definitely Not Me", lines[2])
        for i, line in enumerate(lines):
            self.assertTrue(line.startswith(original[i].commit))
            self.assertIn(f" {i + 1}) ".encode(), line)
            self.assertTrue(line.endswith(original[i].source.rstrip(b"\n")))
        self.assertEqual([x.author for x in original],
                         ["First Author", "Another Developer", "Current Developer"])
        self.assertEqual(original[0].email, "me@example.com")

    def test_parse_blame_multiple_lines_from_same_commit(self):
        self.file.write_bytes(b"one\ntwo\nthree\n")
        self.commit("Same Author", "same@example.com")
        commit = self.run_git("rev-parse", "HEAD").stdout.strip()

        lines = denial.parse_blame(
            self.run_git("blame", "--line-porcelain", "--", self.file.name).stdout
        )
        self.assertEqual([line.commit for line in lines], [commit] * 3)
        self.assertEqual([line.author for line in lines], ["Same Author"] * 3)
        self.assertEqual([line.email for line in lines], ["same@example.com"] * 3)
        self.assertEqual([line.line for line in lines], [1, 2, 3])
        self.assertEqual([line.original_line for line in lines], [1, 2, 3])
        self.assertGreater(lines[0].timestamp, 0)
        self.assertRegex(lines[0].timezone, r"^[+-]\d{4}$")
        self.assertEqual([line.timestamp for line in lines], [lines[0].timestamp] * 3)
        self.assertEqual([line.timezone for line in lines], [lines[0].timezone] * 3)
        self.assertEqual([line.source for line in lines], [b"one\n", b"two\n", b"three\n"])

    def test_parse_blame_uncommitted_changes(self):
        with self.file.open("ab") as file:
            file.write(b"uncommitted line\n")

        lines = denial.parse_blame(
            self.run_git("blame", "--line-porcelain", "--", self.file.name).stdout
        )
        self.assertEqual(len(lines), 4)
        self.assertTrue(all(line.commit != b"0" * len(line.commit) for line in lines[:3]))
        self.assertEqual(lines[3].commit, b"0" * len(lines[3].commit))
        self.assertEqual(lines[3].author, "Not Committed Yet")
        self.assertEqual(lines[3].line, 4)
        self.assertEqual(lines[3].source, b"uncommitted line\n")

    def test_parse_blame_preserves_crlf_source_lines(self):
        self.file.write_bytes(b"one\r\ntwo\r\n")
        self.commit("CRLF Author", "crlf@example.com")

        lines = denial.parse_blame(
            self.run_git("blame", "--line-porcelain", "--", self.file.name).stdout
        )
        self.assertEqual([line.author for line in lines], ["CRLF Author"] * 2)
        self.assertEqual([line.source for line in lines], [b"one\r\n", b"two\r\n"])

    def test_parse_blame_non_ascii_author(self):
        self.file.write_bytes(b"international\n")
        self.commit("Jos\u00e9 \u674e", "author@example.com")

        lines = denial.parse_blame(
            self.run_git("blame", "--line-porcelain", "--", self.file.name).stdout
        )
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].author, "Jos\u00e9 \u674e")
        self.assertEqual(lines[0].email, "author@example.com")
        self.assertEqual(lines[0].source, b"international\n")

    def test_configured_identity_and_preferred_alias(self):
        (self.home / ".git-blame-denial.ini").write_text(
            "[identity]\nname = nobody\nemails = OTHER@example.com, old@example.com\n"
            "[aliases]\npreferred = The Ghost\nrotate = false\n",
            encoding="utf-8",
        )
        result = self.cli(self.file.name)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertIn(b"First Author", lines[0])
        self.assertIn(b"The Ghost", lines[1])
        self.assertIn(b"Current Developer", lines[2])
        overridden = self.cli(self.file.name, "--alias", "Custom")
        self.assertIn(b"Custom", overridden.stdout.splitlines()[1])

    def test_truth_is_exact_git_output(self):
        expected = self.run_git("blame", "--", self.file.name).stdout
        result = self.cli(self.file.name, "--truth")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected)
        result = self.cli(self.file.name, "--truth", "--support", "--denial", "3", "--report")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected)

    def test_denial_levels_and_support(self):
        for level in (1, 2, 3):
            with self.subTest(level=level):
                result = self.cli(self.file.name, "--alias", "Nope", "--denial", str(level))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(b"Nope", result.stdout)
                self.assertIn(b"WARNING: You are the primary suspect.", result.stdout)
                self.assertEqual(b"Explanation:" in result.stdout, level >= 2)
                self.assertEqual(b"The evidence has entered the room." in result.stdout, level == 3)
                self.assertEqual(
                    any(message.encode() in result.stdout for message in denial.SUPPORT_MESSAGES),
                    level == 3,
                )
        result = self.cli(self.file.name, "--support")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(any(message.encode() in result.stdout for message in denial.SUPPORT_MESSAGES))
        self.assertNotIn(b"Explanation:", result.stdout)
        invalid = self.cli(self.file.name, "--denial", "4")
        self.assertNotEqual(invalid.returncode, 0)
        self.assertFalse(invalid.stdout)

    def test_report_and_warning_threshold(self):
        result = self.cli(self.file.name, "--report")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"Total lines analyzed: 3", result.stdout)
        self.assertIn(b"Lines attributed to you: 2", result.stdout)
        self.assertIn(b"Responsibility: 66.7%", result.stdout)
        self.assertIn(b"Verdict: Unfortunately, the evidence is overwhelming.", result.stdout)
        self.assertIn(b"WARNING: You are the primary suspect.", result.stdout)

        with self.file.open("ab") as file:
            file.write(b"fourth line\n")
        self.commit("Another Developer", "other@example.com")
        result = self.cli(self.file.name, "--report")
        self.assertIn(b"Responsibility: 50.0%", result.stdout)
        self.assertNotIn(b"WARNING:", result.stdout)

    def test_no_matching_author_or_empty_file(self):
        (self.home / ".git-blame-denial.ini").write_text(
            "[identity]\nname = nobody\nemails = nobody@example.com\n", encoding="utf-8"
        )
        result = self.cli(self.file.name, "--support", "--denial", "3", "--report")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"Lines attributed to you: 0", result.stdout)
        self.assertIn(b"Responsibility: 0.0%", result.stdout)
        self.assertNotIn(b"WARNING:", result.stdout)
        self.assertNotIn(b"Explanation:", result.stdout)
        self.assertFalse(any(message.encode() in result.stdout for message in denial.SUPPORT_MESSAGES))

        self.file.write_bytes(b"")
        self.commit("Current Developer", "me@example.com")
        porcelain = self.run_git("blame", "--line-porcelain", "--", self.file.name).stdout
        self.assertEqual(porcelain, b"")
        self.assertEqual(denial.parse_blame(porcelain), [])
        result = self.cli(self.file.name, "--report")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"Total lines analyzed: 0", result.stdout)
        self.assertIn(b"Responsibility: 0.0%", result.stdout)
        self.assertNotIn(b"WARNING:", result.stdout)

    def test_humor_does_not_hide_git_errors_or_change_git_data(self):
        before_head = self.run_git("rev-parse", "HEAD").stdout
        before_config = (self.repo / ".git" / "config").read_bytes()
        before_index = (self.repo / ".git" / "index").read_bytes()
        before_file = self.file.read_bytes()
        before_blame = self.run_git("blame", "--", self.file.name).stdout
        result = self.cli(self.file.name, "--support", "--denial", "3", "--report")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before_head, self.run_git("rev-parse", "HEAD").stdout)
        self.assertEqual(before_config, (self.repo / ".git" / "config").read_bytes())
        self.assertEqual(before_index, (self.repo / ".git" / "index").read_bytes())
        self.assertEqual(before_file, self.file.read_bytes())
        self.assertEqual(before_blame, self.run_git("blame", "--", self.file.name).stdout)
        result = self.cli("not here.txt", "--support", "--denial", "3", "--report")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)
        self.assertIn(b"not here.txt", result.stderr)

    def test_missing_file_reports_git_error(self):
        result = self.cli("not here.txt")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)
        self.assertIn(b"not here.txt", result.stderr)

    def test_git_failure_is_not_faked(self):
        result = self.cli(self.file.name, cwd=self.home)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)
        self.assertIn(b"fatal", result.stderr.lower())

    def test_does_not_change_repository_or_file(self):
        before_head = self.run_git("rev-parse", "HEAD").stdout
        before_config = (self.repo / ".git" / "config").read_bytes()
        before_index = (self.repo / ".git" / "index").read_bytes()
        before_file = self.file.read_bytes()
        result = self.cli(self.file.name, "--alias", "Nope")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before_head, self.run_git("rev-parse", "HEAD").stdout)
        self.assertEqual(before_config, (self.repo / ".git" / "config").read_bytes())
        self.assertEqual(before_index, (self.repo / ".git" / "index").read_bytes())
        self.assertEqual(before_file, self.file.read_bytes())

    def test_source_control_characters_are_preserved(self):
        self.file.write_bytes(b"carriage\rreturn and vertical\vtab\n")
        self.commit("Current Developer", "me@example.com")
        result = self.cli(self.file.name, "--alias", "Nope")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.endswith(b"carriage\rreturn and vertical\vtab\n"))


class AliasTests(unittest.TestCase):
    def test_rotation_and_preference(self):
        config = configparser.ConfigParser()
        config.read_string("[aliases]\npreferred = Custom\nrotate = false\n")
        args = mock.Mock(alias=None, random=False)
        self.assertEqual(denial.select_alias(config, args), "Custom")
        args.random = True
        with mock.patch.object(denial.random, "choice", return_value="Some Idiot") as choice:
            self.assertEqual(denial.select_alias(config, args), "Some Idiot")
            self.assertIn("Custom", choice.call_args.args[0])

    def test_malformed_porcelain_is_rejected(self):
        with self.assertRaises(ValueError):
            denial.parse_blame(b"not porcelain\n")

    def test_support_chooses_a_random_message(self):
        line = mock.Mock(author="Current Developer", email="me@example.com")
        with mock.patch.object(denial.random, "choice", return_value="Encouragement") as choice:
            output = denial.extras([line], "current developer", set(), True, 1, False)
        choice.assert_called_once_with(denial.SUPPORT_MESSAGES)
        self.assertIn("Encouragement", output)


if __name__ == "__main__":
    unittest.main()
