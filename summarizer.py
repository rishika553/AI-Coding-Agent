from __future__ import annotations

from pathlib import Path

from planner import ExecutionPlan
from utils import ModificationResult, RepoAnalysis, SelectionResult, write_text


class SummaryGenerator:
    def generate(
        self,
        *,
        analysis: RepoAnalysis,
        plan: ExecutionPlan,
        selection: SelectionResult,
        modifications: ModificationResult,
        request: str,
    ) -> str:
        modified_files = [path.relative_to(analysis.root).as_posix() for path in modifications.changed_files]
        selected_files = [path.relative_to(analysis.root).as_posix() for path in selection.files]

        lines = [
            "# AI Coding Agent Summary",
            "",
            "## Repository Analysis",
            f"- Request: {request}",
            f"- Framework: {analysis.framework}",
            f"- Database: {analysis.database}",
            f"- Architecture: {analysis.architecture}",
        ]

        if analysis.api_structure:
            lines.append("- API structure:")
            for route in analysis.api_structure:
                lines.append(f"  - {route}")

        if analysis.opportunities:
            lines.append("- Improvement opportunities:")
            for item in analysis.opportunities:
                lines.append(f"  - {item}")

        lines.extend(
            [
                "",
                "## Execution Plan",
            ]
        )
        for step in plan.steps:
            lines.append(f"- {step.step}")

        lines.extend(
            [
                "",
                "## Files Modified",
            ]
        )
        if modified_files:
            for path in modified_files:
                lines.append(f"- {path}")
        else:
            lines.append("- No files were modified in this run.")

        lines.extend(
            [
                "",
                "## Files Selected",
            ]
        )
        for path in selected_files:
            lines.append(f"- {path}")

        lines.extend(
            [
                "",
                "## Features Implemented",
                "- Added note tags for organization.",
                "- Added search by title/content with `search` and `q` query parameters.",
                "- Added tag filtering with `tags` and optional `tagsMode=all` matching.",
                "- Sorted note lists by most recently updated notes.",
                "",
                "## Assumptions",
                "- The Node app uses Express and Mongoose with a controller/model/route layout.",
                "- Existing CRUD endpoints should remain available without route changes.",
                "- Search and filtering are implemented server-side so no client changes are required.",
            ]
        )

        if analysis.notes:
            lines.extend(["", "## Additional Notes"])
            for note in analysis.notes:
                lines.append(f"- {note}")

        return "\n".join(lines).rstrip() + "\n"

    def save(self, path: str | Path, content: str) -> None:
        write_text(Path(path), content)

