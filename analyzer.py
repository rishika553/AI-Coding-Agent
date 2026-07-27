from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Iterable

from utils import RepoAnalysis, RepoSnapshot, read_text

LOGGER = logging.getLogger(__name__)


class RepoAnalyzer:
    def analyze(self, snapshot: RepoSnapshot) -> RepoAnalysis:
        package_json = snapshot.package_json
        dependencies = {
            **package_json.get("dependencies", {}),
            **package_json.get("devDependencies", {}),
        }

        framework = self._detect_framework(dependencies, snapshot.files)
        database = self._detect_database(dependencies, snapshot.files)
        architecture = self._detect_architecture(snapshot)
        api_structure = self._detect_api_structure(snapshot)
        relevant_files = self._detect_relevant_files(snapshot)
        opportunities = self._detect_opportunities(snapshot, api_structure)
        notes = self._collect_notes(snapshot)

        return RepoAnalysis(
            root=snapshot.root,
            framework=framework,
            database=database,
            architecture=architecture,
            api_structure=api_structure,
            relevant_files=relevant_files,
            opportunities=opportunities,
            notes=notes,
        )

    def _detect_framework(self, dependencies: dict[str, str], files: Iterable) -> str:
        if "express" in dependencies:
            return "Express.js"
        if any(getattr(file_info, "path", Path("")).suffix == ".tsx" for file_info in files):
            return "React"
        return "unknown"

    def _detect_database(self, dependencies: dict[str, str], files: Iterable) -> str:
        if "mongoose" in dependencies:
            return "MongoDB via Mongoose"
        if "sequelize" in dependencies:
            return "SQL via Sequelize"
        if "mysql" in dependencies or "pg" in dependencies:
            return "SQL"
        return "unknown"

    def _detect_architecture(self, snapshot: RepoSnapshot) -> str:
        has_routes = any(file_info.path.parent.name == "routes" for file_info in snapshot.files)
        has_models = any(file_info.path.parent.name == "models" for file_info in snapshot.files)
        has_controllers = any(file_info.path.parent.name == "controllers" for file_info in snapshot.files)
        if has_routes and has_models and has_controllers:
            return "Layered Express API with controllers, routes, and models"
        return "file-based application"

    def _detect_api_structure(self, snapshot: RepoSnapshot) -> list[str]:
        routes: list[str] = []
        for file_info in snapshot.files:
            if file_info.path.suffix.lower() not in {".js", ".ts"}:
                continue
            if "route" not in file_info.path.name.lower():
                continue
            text = read_text(file_info.path)
            routes.extend(self._extract_routes(text))
        return routes

    def _extract_routes(self, text: str) -> list[str]:
        routes: list[str] = []
        pattern = re.compile(r"(?:router|app)\.(get|post|put|delete|patch)\(\s*(['\"])(.*?)\2")
        for method, _, route in pattern.findall(text):
            routes.append(f"{method.upper()} {route}")
        return routes

    def _detect_relevant_files(self, snapshot: RepoSnapshot) -> dict[str, list[Path]]:
        buckets: dict[str, list[Path]] = {
            "controllers": [],
            "models": [],
            "routes": [],
            "config": [],
            "entrypoints": [],
            "documentation": [],
        }
        for file_info in snapshot.files:
            parts = {part.lower() for part in file_info.path.parts}
            if "controllers" in parts:
                buckets["controllers"].append(file_info.path)
            if "models" in parts:
                buckets["models"].append(file_info.path)
            if "routes" in parts:
                buckets["routes"].append(file_info.path)
            if "config" in parts:
                buckets["config"].append(file_info.path)
            if file_info.path.name in {"server.js", "app.js", "index.js"}:
                buckets["entrypoints"].append(file_info.path)
            if file_info.path.name.lower() == "readme.md":
                buckets["documentation"].append(file_info.path)
        return buckets

    def _detect_opportunities(self, snapshot: RepoSnapshot, api_structure: list[str]) -> list[str]:
        opportunities: list[str] = []
        all_text = "\n".join(read_text(file_info.path) for file_info in snapshot.files if file_info.kind in {"javascript", "json", "markdown"})
        if "mongoose" in all_text and "tags" not in all_text:
            opportunities.append("Add note tags for better organization")
        if not any("search" in route.lower() for route in api_structure):
            opportunities.append("Add search and filtering support to note listing")
        if "updatedAt" not in all_text:
            opportunities.append("Sort listing endpoints by most recently updated notes")
        return opportunities

    def _collect_notes(self, snapshot: RepoSnapshot) -> list[str]:
        notes: list[str] = []
        if snapshot.readme_text:
            if "easy notes" in snapshot.readme_text.lower():
                notes.append("README documents a notes API and setup instructions.")
        if snapshot.package_json:
            try:
                notes.append(f"package.json name: {snapshot.package_json.get('name', 'unknown')}")
            except json.JSONDecodeError:
                pass
        return notes
