from __future__ import annotations

from dataclasses import dataclass, field

from grok_client import GrokInsight
from utils import PlanStep, RepoAnalysis


@dataclass(slots=True)
class ExecutionPlan:
    steps: list[PlanStep] = field(default_factory=list)

    def as_bullets(self) -> list[str]:
        return [step.step for step in self.steps]


class ExecutionPlanner:
    def create_plan(
        self,
        analysis: RepoAnalysis,
        request: str,
        *,
        grok_insight: GrokInsight | None = None,
    ) -> ExecutionPlan:
        steps = [
            PlanStep(step="Inspect the Express/Mongoose note API and confirm the update points."),
            PlanStep(step="Extend the note schema to persist optional tags for organization."),
            PlanStep(step="Update create and update handlers to accept normalized tag input."),
            PlanStep(step="Add search and tag filtering to the note listing endpoint."),
            PlanStep(step="Refresh documentation and preserve existing CRUD behavior."),
        ]

        if "search" in request.lower() and "tag" in request.lower():
            steps[1] = PlanStep(step="Add tags to notes so they can be grouped and filtered.")

        if grok_insight and grok_insight.plan_steps:
            for index, step in enumerate(grok_insight.plan_steps[: len(steps)]):
                steps[index] = PlanStep(step=step)
            for step in grok_insight.plan_steps[len(steps) :]:
                steps.append(PlanStep(step=step))
        return ExecutionPlan(steps=steps)
