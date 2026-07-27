from __future__ import annotations

import logging
import re
from pathlib import Path

from llm_client import LLMClient, LLMClientError
from planner import ExecutionPlan
from utils import ModificationResult, RepoAnalysis, SelectionResult, read_text, write_text

LOGGER = logging.getLogger(__name__)


class CodeModifier:
    """Apply one-file-at-a-time LLM edits to a selected set of files."""

    def __init__(self, llm_client: LLMClient, *, max_attempts: int = 2) -> None:
        self.llm_client = llm_client
        self.max_attempts = max(1, max_attempts)

    def apply(
        self,
        repo_root: Path,
        selection: SelectionResult,
        analysis: RepoAnalysis,
        request: str,
        plan: ExecutionPlan,
    ) -> ModificationResult:
        result = ModificationResult()

        if not self.llm_client.enabled:
            LOGGER.warning("No LLM client is configured. Skipping file modifications.")
            return result

        for path in selection.files:
            if not path.exists() or not path.is_file():
                LOGGER.warning("Skipping missing or invalid file: %s", path)
                continue

            current_contents = read_text(path)
            if not current_contents:
                LOGGER.warning("Skipping empty or unreadable file: %s", path)
                continue

            prompt = self.build_prompt(
                request=request,
                analysis=analysis,
                plan=plan,
                file_path=path,
                current_contents=current_contents,
            )

            updated_contents = self.call_llm(
                prompt=prompt,
                current_contents=current_contents,
                file_path=path,
            )
            if updated_contents is None:
                continue

            if self.write_updated_file(path, updated_contents):
                result.changed_files.append(path)
                result.messages.append(f"Updated {path.relative_to(repo_root).as_posix()}")

        return result

    def build_prompt(
        self,
        *,
        request: str,
        analysis: RepoAnalysis,
        plan: ExecutionPlan,
        file_path: Path,
        current_contents: str,
    ) -> str:
        analysis_text = self._format_analysis(analysis)
        plan_text = self._format_plan(plan)
        relative_path = file_path.as_posix()

        return f"""
You are editing a single file in an existing repository.
Return ONLY the complete updated file contents for the file below.
Do not add explanations, markdown fences, or surrounding commentary.
Make the smallest change that satisfies the request.
Preserve existing functionality and formatting.
Do not invent unrelated changes.
Do not modify any other file.

User request:
{request}

Repository analysis:
{analysis_text}

Execution plan:
{plan_text}

File path:
{relative_path}

Current file contents:
{current_contents}
""".strip()

    def call_llm(self, *, prompt: str, current_contents: str, file_path: Path) -> str | None:
        last_error: Exception | None = None

        for attempt in range(1, self.max_attempts + 1):
            try:
                response = self.llm_client.generate_text(
                    system_prompt=(
                        "You are a precise coding assistant. "
                        "Return only the fully updated file contents for the requested file."
                    ),
                    user_prompt=self._attempt_prompt(prompt, attempt, last_error),
                )
                validated = self.validate_response(response, current_contents=current_contents, file_path=file_path)
                if validated is not None:
                    return validated
                last_error = LLMClientError("LLM response failed validation.")
            except LLMClientError as exc:
                LOGGER.warning("LLM attempt %d failed for %s: %s", attempt, file_path, exc)
                last_error = exc

        LOGGER.error("Unable to produce a valid update for %s after %d attempts.", file_path, self.max_attempts)
        return None

    def validate_response(self, response: str, *, current_contents: str, file_path: Path) -> str | None:
        cleaned = self._strip_code_fences(response).strip()
        if not cleaned:
            LOGGER.warning("Empty response for %s", file_path)
            return None

        first_line = next((line.strip() for line in cleaned.splitlines() if line.strip()), "")
        if self._looks_like_explanation(first_line):
            LOGGER.warning("Response for %s appears to include explanatory text.", file_path)
            return None

        normalized_current = current_contents.replace("\r\n", "\n").strip()
        normalized_cleaned = cleaned.replace("\r\n", "\n").strip()
        if not normalized_cleaned:
            return None
        if normalized_cleaned == normalized_current:
            LOGGER.info("No changes required for %s", file_path)
        return cleaned

    def write_updated_file(self, path: Path, content: str) -> bool:
        current_contents = read_text(path)
        normalized_current = current_contents.replace("\r\n", "\n").strip()
        normalized_new = content.replace("\r\n", "\n").strip()
        if normalized_current == normalized_new:
            return False
        write_text(path, content)
        LOGGER.info("Updated %s", path)
        return True

    def _format_analysis(self, analysis: RepoAnalysis) -> str:
        lines = [
            f"Framework: {analysis.framework}",
            f"Database: {analysis.database}",
            f"Architecture: {analysis.architecture}",
        ]
        if analysis.api_structure:
            lines.append("API structure:")
            lines.extend(f"- {route}" for route in analysis.api_structure)
        if analysis.opportunities:
            lines.append("Opportunities:")
            lines.extend(f"- {item}" for item in analysis.opportunities)
        if analysis.notes:
            lines.append("Notes:")
            lines.extend(f"- {item}" for item in analysis.notes)
        if analysis.relevant_files:
            lines.append("Relevant files:")
            for role, files in analysis.relevant_files.items():
                if not files:
                    continue
                lines.append(f"- {role}:")
                lines.extend(f"  - {file_path.as_posix()}" for file_path in files)
        return "\n".join(lines) if lines else "No analysis available."

    def _format_plan(self, plan: ExecutionPlan) -> str:
        if not plan.steps:
            return "No execution plan available."
        return "\n".join(f"{index + 1}. {step.step}" for index, step in enumerate(plan.steps))

    def _attempt_prompt(self, prompt: str, attempt: int, last_error: Exception | None) -> str:
        if attempt == 1 or not last_error:
            return prompt
        return (
            f"{prompt}\n\n"
            f"Validation feedback: The previous response was invalid because {last_error}. "
            "Return only the complete updated file."
        )

    def _strip_code_fences(self, response: str) -> str:
        text = response.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if len(lines) >= 2 and lines[0].startswith("```"):
                if lines[-1].startswith("```"):
                    return "\n".join(lines[1:-1])
                return "\n".join(lines[1:])
        match = re.search(r"```(?:[a-zA-Z0-9_-]+)?\n(.*?)\n```", text, re.DOTALL)
        if match:
            return match.group(1)
        return text

    def _looks_like_explanation(self, first_line: str) -> bool:
        lowered = first_line.lower()
        explanation_prefixes = (
            "here is",
            "here's",
            "updated",
            "below is",
            "explanation",
            "note:",
            "sure,",
        )
        return any(lowered.startswith(prefix) for prefix in explanation_prefixes)

