# Changelog

Notable changes are grouped by Git tag. Dates are the dates of the tagged
commits.

## [Unreleased]

### Added

- Added the `madison` command for searching package indexes and optional
  index-based version checks with `check --use-madison`.
- Added upstream patch comparison using DEP-3 `Origin` references, including
  warnings for backports and line-level differences.

### Changed

- Improved DEP-3 validation of multiline fields and misplaced headers.
- Updated documentation, dependencies, and CI actions.

### Fixed

- Handle missing Launchpad bug task attributes.
- Check bug targeting using task links when target resource attributes are missing.
- Ignore GitLab mail trailers when comparing upstream patch hunks.

### Removed

- Removed the Launchpad login command and authenticated login support.

## [1.1] - 2026-05-14

### Added

- Added checks for Ubuntu Cloud Archive uploads and Ubuntu Pro/ESM package
  versions.
- Added trailing whitespace checks for changelog entries.
- Added a `check-all` development command and functional tests.
- Added Launchpad login support and snap permissions for browser and password
  manager access.

### Changed

- Display a summary after checks and avoid connecting to Launchpad when listing
  plugins.

## [1.0] - 2026-04-25

### Added

- Added support for generating a debdiff from Git repository history.
- Added ARM64 snap builds and included Git in the snap.

### Changed

- Reduced publishing-history API requests.
- Added lint checks and migrated the test configuration to tox v4.

## [0.1.1] - 2026-03-17

- Updated package version metadata and the PyPI publishing workflow.

## [0.1] - 2026-03-17

Initial tagged release. It includes:

- Checks for changelog entries, patch DEP-3 headers, upload queues, publishing
  history, maintainer updates, and SRU bug templates.
- File, URL, and standard-input support, with console and JSON feedback.
- Plugin discovery and selection, parallel plugin execution, and Launchpad
  integration.
- Snap packaging, documentation, and PyPI publishing infrastructure.

[Unreleased]: https://github.com/canonical/sru-lint/compare/v1.1...HEAD
[1.1]: https://github.com/canonical/sru-lint/compare/v1.0...v1.1
[1.0]: https://github.com/canonical/sru-lint/compare/v0.1.1...v1.0
[0.1.1]: https://github.com/canonical/sru-lint/compare/v0.1...v0.1.1
[0.1]: https://github.com/canonical/sru-lint/releases/tag/v0.1
