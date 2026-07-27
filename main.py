from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

from analyzer import RepoAnalyzer
from explorer import RepoExplorer
from grok_client import GrokClient
from llm_client import build_llm_client
from modifier import CodeModifier
from planner import ExecutionPlanner
from selector import RelevantFileSelector
from summarizer import SummaryGenerator
from utils import configure_logging


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Production-quality AI coding agent for repository updates.")
    parser.add_argument("--repo", default=os.getenv("TARGET_REPO", "."), help="Path to the repository to inspect.")
    parser.add_argument(
        "--request",
        default=os.getenv("AGENT_REQUEST", "Improve the application so users can better organise and search their notes."),
        help="User request to satisfy.",
    )
    parser.add_argument(
        "--summary-path",
        default=os.getenv("SUMMARY_PATH", "summary.md"),
        help="Path where the Markdown summary is written.",
    )
    parser.add_argument(
        "--grok-model",
        default=os.getenv("GROK_MODEL", "grok-4.5"),
        help="xAI model to use when GROK_API_KEY or XAI_API_KEY is present.",
    )
    parser.add_argument(
        "--llm-provider",
        default=os.getenv("LLM_PROVIDER", "auto"),
        help="Provider for the file-editing LLM client. Defaults to auto-detect from environment.",
    )
    parser.add_argument(
        "--llm-model",
        default=os.getenv("LLM_MODEL", ""),
        help="Override the model used by the file-editing LLM client.",
    )
    parser.add_argument(
        "--llm-base-url",
        default=os.getenv("LLM_BASE_URL", ""),
        help="Override the base URL for the file-editing LLM client.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Analyze and plan without modifying files.")
    return parser


def run() -> int:
    parser = build_parser()
    args = parser.parse_args()
    configure_logging()
    logger = logging.getLogger("ai_coding_agent")

    repo_root = Path(args.repo).resolve()
    if not repo_root.exists():
        logger.error("Repository path does not exist: %s", repo_root)
        return 1

    explorer = RepoExplorer(repo_root)
    snapshot = explorer.explore()
    analyzer = RepoAnalyzer()
    analysis = analyzer.analyze(snapshot)
    grok_client = GrokClient(model=args.grok_model)

    if grok_client.enabled:
        insight = grok_client.analyze_repository(
            request_text=args.request,
            repository_overview=snapshot.tree_text,
            analysis_summary="\n".join(
                [
                    f"Framework: {analysis.framework}",
                    f"Database: {analysis.database}",
                    f"Architecture: {analysis.architecture}",
                    "Opportunities:",
                    *[f"- {item}" for item in analysis.opportunities or ["none detected"]],
                ]
            ),
        )
        analysis.opportunities = _merge_unique(analysis.opportunities, insight.opportunities)
        analysis.notes = _merge_unique(analysis.notes, insight.notes)
    else:
        insight = None

    plan = ExecutionPlanner().create_plan(analysis, args.request, grok_insight=insight)
    selection = RelevantFileSelector().select(analysis)
    llm_client = build_llm_client(
        provider=args.llm_provider,
        model=args.llm_model or None,
        base_url=args.llm_base_url or None,
    )

    logger.info("Plan:")
    for item in plan.as_bullets():
        logger.info("- %s", item)

    modifier = CodeModifier(llm_client)
    modifications = modifier.apply(repo_root, selection, analysis, args.request, plan) if not args.dry_run else None

    if modifications is None:
        from utils import ModificationResult

        modifications = ModificationResult()

    summary_generator = SummaryGenerator()
    summary = summary_generator.generate(
        analysis=analysis,
        plan=plan,
        selection=selection,
        modifications=modifications,
        request=args.request,
    )
    summary_generator.save(args.summary_path, summary)

    logger.info("Summary written to %s", Path(args.summary_path).resolve())
    if modifications.changed_files:
        logger.info("Modified %d file(s).", len(modifications.changed_files))
    else:
        logger.info("No file changes were needed or dry-run mode was used.")

    return 0


def _merge_unique(existing: list[str], additions: list[str]) -> list[str]:
    merged = list(existing)
    for item in additions:
        if item not in merged:
            merged.append(item)
    return merged


if __name__ == "__main__":
    raise SystemExit(run())
