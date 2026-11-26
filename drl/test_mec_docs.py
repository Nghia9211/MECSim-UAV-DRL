import unittest

from scripts import md_links


class MarkdownLinkPolicyTest(unittest.TestCase):
    def test_archived_paths_are_explicit(self):
        self.assertTrue(md_links.is_history("docs/history/v1/OLD.md"))
        self.assertTrue(md_links.is_history("docs/upstream/MECSim-original.md"))
        self.assertTrue(md_links.is_history("docs/CLEANUP_20261030.md"))
        self.assertFalse(md_links.is_history("docs/v2/MODEL.md"))

    def test_active_docs_are_self_contained(self):
        self.assertEqual([], md_links.link_issues("active"))

    def test_history_is_reported_not_silently_treated_as_active(self):
        issues = md_links.link_issues("history")
        self.assertTrue(issues)
        self.assertTrue(all(md_links.is_history(issue["file"]) for issue in issues))


if __name__ == "__main__":
    unittest.main()
