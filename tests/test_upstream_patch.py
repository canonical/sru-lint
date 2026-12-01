"""
Tests for upstream patch comparison functionality.
"""

import unittest

from sru_lint.common.debian.upstream_patch import (
    UpstreamReference,
    compare_patch_content,
    compare_patch_content_detailed,
    extract_patch_hunks,
)


class TestUpstreamReference(unittest.TestCase):
    """Test parsing of upstream references from Origin tags."""

    def test_backport_detection(self):
        """Backport keyword should be detected."""
        ref = UpstreamReference.from_origin_tag("backport from upstream")
        self.assertTrue(ref.is_backport)

    def test_github_url_extraction(self):
        """GitHub URLs should be extracted."""
        origin = "https://github.com/owner/repo/commit/abc123def456"
        ref = UpstreamReference.from_origin_tag(origin)
        self.assertEqual(ref.url, "https://github.com/owner/repo/commit/abc123def456")
        self.assertEqual(ref.commit, "abc123def456")

    def test_github_url_with_backport(self):
        """GitHub URL with backport keyword should work."""
        origin = "backport of https://github.com/owner/repo/commit/abc123"
        ref = UpstreamReference.from_origin_tag(origin)
        self.assertTrue(ref.is_backport)
        self.assertEqual(ref.url, "https://github.com/owner/repo/commit/abc123")

    def test_commit_hash_extraction(self):
        """Commit hashes should be extracted."""
        origin = "upstream commit abc123def456abc123def456abc123def456abc123de"
        ref = UpstreamReference.from_origin_tag(origin)
        self.assertIsNotNone(ref.commit)

    def test_empty_origin(self):
        """Empty origin should be handled."""
        ref = UpstreamReference.from_origin_tag("")
        self.assertFalse(ref.is_backport)
        self.assertIsNone(ref.url)
        self.assertIsNone(ref.commit)

    def test_no_url_in_origin(self):
        """Origin without URL should still parse."""
        ref = UpstreamReference.from_origin_tag("some upstream reference")
        self.assertIsNone(ref.url)
        self.assertFalse(ref.is_backport)


class TestPatchHunkExtraction(unittest.TestCase):
    """Test extraction of hunks from patches."""

    def test_extract_hunks_simple(self):
        """Simple hunk extraction should work."""
        patch = """Description: Fix something
Origin: upstream
---
 file.c | 2 ++
 1 file changed, 2 insertions(+)

--- a/file.c
+++ b/file.c
@@ -1,3 +1,5 @@
 line 1
+added line
 line 2
"""
        hunks = extract_patch_hunks(patch)
        self.assertTrue(any(line.startswith("@@") for line in hunks))

    def test_extract_hunks_no_header(self):
        """Patches without DEP-3 header should still work."""
        patch = """--- a/file.c
+++ b/file.c
@@ -1,3 +1,4 @@
 line 1
+added line
 line 2
"""
        hunks = extract_patch_hunks(patch)
        self.assertTrue(any(line.startswith("@@") for line in hunks))

    def test_extract_hunks_multiple(self):
        """Multiple hunks should be extracted."""
        patch = """--- a/file1.c
+++ b/file1.c
@@ -1,3 +1,4 @@
 line 1
+added
 line 2

--- a/file2.c
+++ b/file2.c
@@ -5,3 +5,4 @@
 line 5
+added
 line 6
"""
        hunks = extract_patch_hunks(patch)
        hunk_starts = [line for line in hunks if line.startswith("@@")]
        self.assertEqual(len(hunk_starts), 2)


class TestPatchComparison(unittest.TestCase):
    """Test comparing patches."""

    def test_gitlab_mail_trailer_is_not_a_removed_patch_line(self):
        local = """--- a/file.c
+++ b/file.c
@@ -1 +1 @@
-old
+new
"""
        upstream = local + "-- \nGitLab\n"

        self.assertEqual(compare_patch_content(local, upstream), (True, []))

        matches, differences = compare_patch_content_detailed(
            local.replace("+new", "+backported"), upstream
        )
        self.assertFalse(matches)
        self.assertTrue(any("'+backported'" in d.message for d in differences))
        self.assertFalse(any("GitLab" in d.message or "'-- '" in d.message for d in differences))

    def test_identical_patches(self):
        """Identical patches should match."""
        patch1 = """--- a/file.c
+++ b/file.c
@@ -1,3 +1,4 @@
 line 1
+added
 line 2
"""
        patch2 = patch1
        matches, diffs = compare_patch_content(patch1, patch2)
        self.assertTrue(matches)
        self.assertEqual(len(diffs), 0)

    def test_different_patches(self):
        """Different patches should not match."""
        patch1 = """--- a/file.c
+++ b/file.c
@@ -1,3 +1,4 @@
 line 1
+added line 1
 line 2
"""
        patch2 = """--- a/file.c
+++ b/file.c
@@ -1,3 +1,4 @@
 line 1
+added line 2
 line 2
"""
        matches, diffs = compare_patch_content(patch1, patch2)
        self.assertFalse(matches)
        self.assertTrue(any("content differs" in d.lower() for d in diffs))

    def test_changed_line_reports_both_snippets_and_local_line(self):
        local = """--- a/file.c
+++ b/file.c
@@ -1 +1 @@
-old
+new-local
"""
        upstream = """--- a/file.c
+++ b/file.c
@@ -1 +1 @@
-old
+new-upstream
"""
        matches, differences = compare_patch_content_detailed(local, upstream)

        self.assertFalse(matches)
        changed_line = next(d for d in differences if d.message.startswith("Changed line:"))
        self.assertIn("'+new-local'", changed_line.message)
        self.assertIn("'+new-upstream'", changed_line.message)
        self.assertEqual(changed_line.local_line, 5)

    def test_changed_line_is_reported_with_operation(self):
        local = """--- a/file.c
+++ b/file.c
@@ -1 +1,2 @@
 context
+local addition
"""
        upstream = """--- a/file.c
+++ b/file.c
@@ -1 +1,2 @@
 context
+upstream addition
"""
        _, differences = compare_patch_content_detailed(local, upstream)

        messages = [difference.message for difference in differences]
        self.assertIn(
            "Changed line: local '+local addition'; upstream '+upstream addition'", messages
        )

    def test_upstream_only_line_is_reported_as_missing_locally(self):
        local = """--- a/file.c
+++ b/file.c
@@ -1 +1,2 @@
 context
+shared
"""
        upstream = """--- a/file.c
+++ b/file.c
@@ -1 +1,3 @@
 context
+shared
+upstream-only
"""
        _, differences = compare_patch_content_detailed(local, upstream)

        missing = next(d for d in differences if "upstream-only" in d.message)
        self.assertIn("missing locally", missing.message)
        self.assertIsNone(missing.local_line)

    def test_added_and_removed_lines_with_same_text_are_different(self):
        local = """--- a/file.c
+++ b/file.c
@@ -0,0 +1 @@
+same text
"""
        upstream = """--- a/file.c
+++ b/file.c
@@ -1,1 +0,0 @@
-same text
"""
        matches, differences = compare_patch_content_detailed(local, upstream)

        self.assertFalse(matches)
        changed_line = next(d for d in differences if d.message.startswith("Changed line:"))
        self.assertIn("'+same text'", changed_line.message)
        self.assertIn("'-same text'", changed_line.message)

    def test_local_only_line_is_reported_as_added(self):
        local = """--- a/file.c
+++ b/file.c
@@ -1 +1,3 @@
 context
+shared
+local-only
"""
        upstream = """--- a/file.c
+++ b/file.c
@@ -1 +1,2 @@
 context
+shared
"""
        _, differences = compare_patch_content_detailed(local, upstream)

        local_only = next(d for d in differences if "local-only" in d.message)
        self.assertIn("added locally", local_only.message)
        self.assertEqual(local_only.local_line, 6)

    def test_context_only_differences(self):
        """Patches differing only in context should match."""
        # Same content changes but different context lines
        patch1 = """--- a/file.c
+++ b/file.c
@@ -1,3 +1,4 @@
 context 1
+added
 context 2
"""
        patch2 = """--- a/file.c
+++ b/file.c
@@ -5,3 +5,4 @@
 different context 1
+added
 different context 2
"""
        matches, diffs = compare_patch_content(patch1, patch2)
        # Both have the same added line, so should match in terms of content
        self.assertTrue(matches)

    def test_line_number_only_differences(self):
        """Patches differing only in line numbers should match."""
        patch1 = """--- a/file.c
+++ b/file.c
@@ -1,3 +1,4 @@
 same
+change
 same
"""
        patch2 = """--- a/file.c
+++ b/file.c
@@ -10,3 +10,4 @@
 same
+change
 same
"""
        matches, diffs = compare_patch_content(patch1, patch2)
        self.assertTrue(matches)


if __name__ == "__main__":
    unittest.main()
