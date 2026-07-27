from __future__ import annotations

EXPLORATION_PROMPT = """Scan the repository recursively, ignoring node_modules, .git, build, dist, and coverage.
Identify README, package metadata, controllers, models, routes, configuration, and database files."""

ANALYSIS_PROMPT = """Determine the framework, database, architecture, API structure, and the files that matter most for the requested change."""

PLANNING_PROMPT = """Produce a concise implementation plan that preserves existing behavior and targets the smallest useful set of files."""

SELECTION_PROMPT = """Choose the files to modify based on the repository analysis rather than hardcoded filenames."""

MODIFICATION_PROMPT = """Apply maintainable changes that satisfy the user request while keeping the app production-ready."""

SUMMARY_PROMPT = """Summarize repository analysis, plan, modified files, implemented features, and assumptions in Markdown."""

