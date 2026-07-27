from __future__ import annotations

from pathlib import Path

from utils import RepoAnalysis, SelectionResult


class RelevantFileSelector:
    def select(self, analysis: RepoAnalysis) -> SelectionResult:
        selected: list[Path] = []
        reasons: dict[Path, str] = {}

        for role in ("models", "controllers", "routes", "config", "entrypoints", "documentation"):
            for path in analysis.relevant_files.get(role, []):
                if path not in selected:
                    selected.append(path)
                    reasons[path] = f"Identified as a {role[:-1] if role.endswith('s') else role} file."

        for path in analysis.relevant_files.get("entrypoints", []):
            if path not in selected:
                selected.append(path)
                reasons[path] = "Application bootstrap entrypoint."

        return SelectionResult(files=selected, reasons=reasons)
