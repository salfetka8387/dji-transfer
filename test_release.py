"""Offline tests for multilingual release notes and immutable publication."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts import publish_release, release_notes

TAG = "v0.1.42"
SHA = "2" * 40


class NotesTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old = {}
        self.new = {}
        for name, title, bullet in [
            ("CHANGELOG.md", "Faster restore", "Restore a day"),
            ("CHANGELOG.ru.md", "Быстрое восстановление", "Восстановите день"),
            ("CHANGELOG.zh-CN.md", "加快还原速度", "还原一天的素材"),
        ]:
            self.old[name] = "# Log\n\n## Earlier\n\n- Previous entry\n\n## History\n\nOlder builds\n"
            self.new[name] = (f"# Log\n\n## 2026-12-28 · {title} <!-- release: faster-restore -->\n\n"
                              f"- {bullet} `DJI`\n\n" + self.old[name].split("\n\n", 1)[1])
            (self.root / name).write_text(self.new[name], encoding="utf-8")

    def test_initial_translation_and_later_releases(self):
        result = release_notes.latest(self.root, {"CHANGELOG.md": self.old["CHANGELOG.md"]})
        self.assertEqual(result, release_notes.latest(self.root, self.old))
        self.assertEqual(len(result), 3)
        with self.assertRaises(ValueError):
            release_notes.latest(self.root, self.new)

    def test_latest_only_with_pinned_links_and_shared_install(self):
        notes = release_notes.render(TAG, SHA, self.root)
        self.assertNotIn("Previous entry", notes)
        self.assertNotIn("<!--", notes)
        self.assertEqual(notes.count("install --version " + TAG), 1)
        self.assertIn(f"/commit/{SHA}", notes)
        for name in self.new:
            self.assertIn(f"/blob/{SHA}/{name}", notes)
            self.assertIn(f"/blob/{SHA}/{name.replace('CHANGELOG', 'README')}", notes)
            self.assertIn(self.new[name].split("\n\n")[2], notes)
        for tag, sha in [("v1.2.3\nbad", SHA), (TAG, "main")]:
            with self.assertRaises(ValueError):
                release_notes.render(tag, sha, self.root)

    def test_missing_stale_untranslated_or_misaligned_entries_block_each_language(self):
        for name, text in self.new.items():
            path = self.root / name
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                release_notes.latest(self.root, self.old)
            bullet = text.split("\n\n")[2]
            for invalid in (
                self.old[name].replace("Previous entry", "Changed history"),
                text.replace(bullet, ""),
                text.replace(bullet, "- TODO"),
                text.replace(bullet, "- 123 `DJI`"),
                text.replace(bullet, bullet + "\n" + bullet),
                text.replace("faster-restore", "wrong-key"),
                text.replace("`DJI`", "`other`"),
                text.replace("12-28", "12-27"),
                text.replace("## Earlier", "## Earlier <!-- release: faster-restore -->"),
                text.replace("Previous entry", bullet[2:]),
                text.replace("Previous entry", "Rewritten prior entry"),
            ):
                with self.subTest(name=name, invalid=invalid):
                    path.write_text(invalid, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        release_notes.latest(self.root, self.old)
            path.write_text(text, encoding="utf-8")

    def test_copying_a_bullet_between_languages_is_rejected_even_with_a_latin_product_name(self):
        for name in ("CHANGELOG.md", "CHANGELOG.ru.md"):
            text = self.new[name]
            bullet = text.split("\n\n")[2]
            (self.root / name).write_text(text.replace(bullet, "- Сверка в Telegram `DJI`"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "translation"):
            release_notes.latest(self.root, self.old)

    def test_editing_a_published_entry_in_place_is_not_a_release(self):
        for name, text in self.new.items():
            (self.root / name).write_text(text.replace("`DJI`", "`New`"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "prepend"):
            release_notes.latest(self.root, self.new)


class PublishTests(TestCase):
    def setUp(self):
        self.notes = "English\nРусский\n简体中文"
        self.ref = {"ref": "refs/tags/" + TAG, "object": {"type": "commit", "sha": SHA}}
        self.release = dict(tag_name=TAG, draft=False, prerelease=False,
                            body=self.notes.replace("\n", "\r\n") + "\n", html_url="test-url")
        for name in ("api", "subprocess", "render"):
            mock = patch.object(publish_release, name)
            self.addCleanup(mock.stop)
            setattr(self, name, mock.start())
        self.render.return_value = self.notes

    def test_creation_pins_the_commit_checks_the_body_and_ignores_longer_prefixes(self):
        self.api.side_effect = [[{"ref": self.ref["ref"] + "0"}], self.ref, self.release]
        self.assertEqual(publish_release.publish(TAG, SHA), "test-url")
        self.subprocess.run.assert_called_once_with(
            ["gh", "release", "create", TAG, "--target", SHA, "--title",
             f"DJI Transfer · {TAG}", "--notes-file", "-"],
            input=self.notes, encoding="utf-8", check=True)
        self.assertEqual([call.args[0] for call in self.api.call_args_list],
                         [f"git/matching-refs/tags/{TAG}", f"git/ref/tags/{TAG}", f"releases/tags/{TAG}"])

    def test_retry_only_verifies_no_tag_or_release_is_overwritten(self):
        self.api.side_effect = [[self.ref], self.ref, self.release]
        self.assertEqual(publish_release.publish(TAG, SHA), "test-url")
        self.subprocess.run.assert_not_called()
        for change in ({"type": "tag"}, {"sha": "3" * 40}):
            self.api.side_effect = [[self.ref], {"object": {**self.ref["object"], **change}}]
            with self.assertRaises(ValueError):
                publish_release.publish(TAG, SHA)
        self.subprocess.run.assert_not_called()

    def test_bad_release_fails_both_creation_and_retry(self):
        for existing in ([], [self.ref]):
            for change in ({"body": "English"}, {"body": None}, {"draft": True},
                           {"prerelease": True}, {"tag_name": "v0.1.1"}):
                self.api.side_effect = [existing, self.ref, {**self.release, **change}]
                with self.subTest(change=change), self.assertRaises(ValueError):
                    publish_release.publish(TAG, SHA)
