"""
Utilities for comparing patches against upstream versions.

This module provides functionality to extract upstream references from DEP-3
headers and compare local patches against their upstream counterparts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from sru_lint.common.logging import get_logger

logger = get_logger("upstream_patch")

_HUNK_HEADER_PATTERN = re.compile(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")


@dataclass
class UpstreamReference:
    """Represents an upstream patch reference from a DEP-3 Origin tag."""

    url: str | None = None
    commit: str | None = None
    is_backport: bool = False
    raw_value: str = ""

    @classmethod
    def from_origin_tag(cls, origin_value: str) -> UpstreamReference:
        """
        Parse an Origin tag value to extract upstream reference information.

        Args:
            origin_value: The value of the Origin field from DEP-3 header

        Returns:
            UpstreamReference object with parsed information
        """
        ref = cls(raw_value=origin_value)

        if not origin_value:
            return ref

        # Check if this is explicitly marked as a backport
        origin_lower = origin_value.lower()
        ref.is_backport = "backport" in origin_lower

        # Look for URLs (commonly github.com with /commit/)
        url_pattern = r"https?://[^\s]+"
        url_matches = re.findall(url_pattern, origin_value)
        if url_matches:
            ref.url = url_matches[0]
            # Extract commit hash from GitHub URLs
            if ref.url and "github.com" in ref.url and "/commit/" in ref.url:
                commit_match = re.search(r"/commit/([a-f0-9]+)", ref.url)
                if commit_match:
                    ref.commit = commit_match.group(1)

        # Look for commit hashes (SHA-1 or SHA-256 format)
        # Git hashes are typically 40 chars (SHA-1) or 64 chars (SHA-256)
        hash_pattern = r"\b([a-f0-9]{40}|[a-f0-9]{64})\b"
        hash_matches = re.findall(hash_pattern, origin_value)
        if hash_matches and not ref.commit:
            ref.commit = hash_matches[0]

        # Also check for short commit hashes (7+ chars)
        if not ref.commit:
            short_hash_pattern = r"\bcommit\s+([a-f0-9]{7,})\b"
            short_matches = re.findall(short_hash_pattern, origin_value)
            if short_matches:
                ref.commit = short_matches[0]

        return ref


@dataclass(frozen=True)
class PatchDifference:
    """A specific difference between a local patch and its upstream version."""

    message: str
    local_line: int | None = None


def extract_patch_hunks(patch_content: str) -> list[str]:
    """
    Extract the actual diff hunks from a patch, excluding the DEP-3 header.

    Args:
        patch_content: The full patch file content

    Returns:
        List of hunk content lines (starting from the first @@)
    """
    lines = patch_content.split("\n")
    hunks = []
    in_header = True

    for line in lines:
        if in_header:
            # Header ends at the --- separator or at a hunk start
            if line.startswith("---"):
                in_header = False
                continue
            if line.startswith("@@"):
                in_header = False
                hunks.append(line)
                continue
        else:
            hunks.append(line)

    return hunks


def compare_patch_content(local_patch: str, upstream_patch: str) -> tuple[bool, list[str]]:
    """
    Compare patches and return human-readable difference messages.

    See :func:`compare_patch_content_detailed` for line-level difference locations.
    """
    matches, differences = compare_patch_content_detailed(local_patch, upstream_patch)
    return matches, [difference.message for difference in differences]


def compare_patch_content_detailed(
    local_patch: str, upstream_patch: str
) -> tuple[bool, list[PatchDifference]]:
    """
    Compare local patch against upstream and identify individual changed lines.

    Checks if there are substantive differences beyond context lines
    and line numbers.

    Args:
        local_patch: The local/backported patch content
        upstream_patch: The upstream patch content

    Returns:
        Tuple of (matches_upstream, differences) where:
        - matches_upstream: True if patches are substantively identical
        - differences: Summary and specific differences. ``local_line`` is the
          1-based line number in ``local_patch`` when a local line is involved.
    """
    local_hunks = extract_patch_hunks(local_patch)
    upstream_hunks = extract_patch_hunks(upstream_patch)

    if not local_hunks or not upstream_hunks:
        return False, [PatchDifference("Could not extract hunks from one or both patches")]

    local_changes = _extract_changed_lines(local_patch)
    upstream_changes = _extract_changed_lines(upstream_patch)
    differences = [
        PatchDifference("Patch content differs from upstream (not just line numbers/context)")
    ]

    matcher = SequenceMatcher(
        a=[change.content for change in local_changes],
        b=[change.content for change in upstream_changes],
        autojunk=False,
    )
    for operation, local_start, local_end, upstream_start, upstream_end in matcher.get_opcodes():
        local_group = local_changes[local_start:local_end]
        upstream_group = upstream_changes[upstream_start:upstream_end]

        if operation == "equal":
            continue

        paired_count = min(len(local_group), len(upstream_group))
        for index in range(paired_count):
            local_change = local_group[index]
            upstream_change = upstream_group[index]
            differences.append(
                PatchDifference(
                    f"Changed line: local {local_change.content!r}; "
                    f"upstream {upstream_change.content!r}",
                    local_line=local_change.line_number,
                )
            )

        for local_change in local_group[paired_count:]:
            if local_change.content.startswith("+"):
                message = f"Line added locally but absent upstream: {local_change.content!r}"
            else:
                message = f"Line removed locally but not upstream: {local_change.content!r}"
            differences.append(PatchDifference(message, local_line=local_change.line_number))

        for upstream_change in upstream_group[paired_count:]:
            if upstream_change.content.startswith("+"):
                message = f"Upstream line missing locally: {upstream_change.content!r}"
            else:
                message = f"Upstream removal missing locally: {upstream_change.content!r}"
            differences.append(PatchDifference(message))

    if len(differences) == 1:
        return True, []
    return False, differences


@dataclass(frozen=True)
class _PatchLine:
    content: str
    line_number: int


def _extract_changed_lines(patch_content: str) -> list[_PatchLine]:
    """Extract added and removed hunk lines, preserving their order and locations."""
    changes = []
    old_remaining = new_remaining = 0

    for line_number, line in enumerate(patch_content.splitlines(), start=1):
        hunk_match = _HUNK_HEADER_PATTERN.match(line)
        if hunk_match:
            old_remaining = int(hunk_match.group(1)) if hunk_match.group(1) else 1
            new_remaining = int(hunk_match.group(2)) if hunk_match.group(2) else 1
            continue

        if old_remaining == 0 and new_remaining == 0:
            continue

        if line.startswith(" "):
            old_remaining -= 1
            new_remaining -= 1
        elif line.startswith("-"):
            changes.append(_PatchLine(line, line_number))
            old_remaining -= 1
        elif line.startswith("+"):
            changes.append(_PatchLine(line, line_number))
            new_remaining -= 1
        else:
            continue

        old_remaining = max(old_remaining, 0)
        new_remaining = max(new_remaining, 0)

    return changes
