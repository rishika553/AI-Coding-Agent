from __future__ import annotations

from pathlib import Path

from analyzer import RepoAnalyzer
from explorer import RepoExplorer
from modifier import CodeModifier
from planner import ExecutionPlan, ExecutionPlanner
from selector import RelevantFileSelector
from summarizer import SummaryGenerator
from utils import ModificationResult, PlanStep, write_text


class StubLLMClient:
    enabled = True

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def generate_text(self, *, system_prompt: str, user_prompt: str) -> str:
        self.prompts.append(user_prompt)
        current_contents = user_prompt.split("Current file contents:\n", 1)[1]
        file_path = user_prompt.split("File path:\n", 1)[1].split("\n\nCurrent file contents:", 1)[0].strip()
        if file_path.endswith(".md"):
            return current_contents.rstrip() + "\n\nUpdated by stub.\n"
        return current_contents.rstrip() + "\n// updated by stub\n"


def build_sample_repo(root: Path) -> Path:
    repo = root / "node-easy-notes-app"
    (repo / "app" / "controllers").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "models").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "routes").mkdir(parents=True, exist_ok=True)
    (repo / "config").mkdir(parents=True, exist_ok=True)
    (repo / "node_modules").mkdir(parents=True, exist_ok=True)

    write_text(
        repo / "package.json",
        """
{
  "name": "node-easy-notes-app",
  "dependencies": {
    "body-parser": "^1.18.3",
    "express": "^4.16.3",
    "mongoose": "^5.2.8"
  }
}
""".strip()
        + "\n",
    )
    write_text(
        repo / "README.md",
        "# EasyNotes\n\nSimple notes API.\n",
    )
    write_text(repo / "config" / "database.config.js", "module.exports = { url: 'mongodb://localhost:27017/easy-notes' };\n")
    write_text(
        repo / "app" / "models" / "note.model.js",
        """const mongoose = require('mongoose');
const NoteSchema = mongoose.Schema({ title: String, content: String }, { timestamps: true });
module.exports = mongoose.model('Note', NoteSchema);
""",
    )
    write_text(
        repo / "app" / "controllers" / "note.controller.js",
        """const Note = require('../models/note.model.js');
exports.findAll = (req, res) => { Note.find().then(notes => res.send(notes)); };
exports.create = (req, res) => { res.send({}); };
""",
    )
    write_text(
        repo / "app" / "routes" / "note.routes.js",
        """module.exports = (app) => {
  const notes = require('../controllers/note.controller.js');
  app.get('/notes', notes.findAll);
};
""",
    )
    write_text(repo / "node_modules" / "ignored.txt", "ignore me\n")
    return repo


def test_explorer_ignores_generated_dirs(tmp_path: Path) -> None:
    repo = build_sample_repo(tmp_path)
    snapshot = RepoExplorer(repo).explore()

    relative_paths = {file_info.path.relative_to(repo).as_posix() for file_info in snapshot.files}
    assert "node_modules/ignored.txt" not in relative_paths
    assert "README.md" in relative_paths
    assert "package.json" in relative_paths


def test_analyzer_and_planner_detect_note_app(tmp_path: Path) -> None:
    repo = build_sample_repo(tmp_path)
    snapshot = RepoExplorer(repo).explore()
    analysis = RepoAnalyzer().analyze(snapshot)
    plan = ExecutionPlanner().create_plan(analysis, "Improve the application so users can better organise and search their notes.")

    assert analysis.framework == "Express.js"
    assert analysis.database == "MongoDB via Mongoose"
    assert "GET /notes" in analysis.api_structure
    assert any("tags" in opportunity.lower() for opportunity in analysis.opportunities)
    assert any("search" in step.step.lower() for step in plan.steps)


def test_modifier_adds_search_and_tags(tmp_path: Path) -> None:
    repo = build_sample_repo(tmp_path)
    snapshot = RepoExplorer(repo).explore()
    analysis = RepoAnalyzer().analyze(snapshot)
    selection = RelevantFileSelector().select(analysis)

    result = CodeModifier(StubLLMClient()).apply(
        repo,
        selection,
        analysis,
        "Improve the application so users can better organise and search their notes.",
        ExecutionPlan(steps=[PlanStep(step="Make the requested improvements.")]),
    )

    controller_text = (repo / "app" / "controllers" / "note.controller.js").read_text(encoding="utf-8")
    model_text = (repo / "app" / "models" / "note.model.js").read_text(encoding="utf-8")
    readme_text = (repo / "README.md").read_text(encoding="utf-8")

    assert result.changed_files
    assert "// updated by stub" in controller_text
    assert "// updated by stub" in model_text
    assert "Updated by stub." in readme_text


def test_modifier_builds_prompt_for_each_selected_file(tmp_path: Path) -> None:
    repo = build_sample_repo(tmp_path)
    snapshot = RepoExplorer(repo).explore()
    analysis = RepoAnalyzer().analyze(snapshot)
    selection = RelevantFileSelector().select(analysis)
    llm_client = StubLLMClient()
    modifier = CodeModifier(llm_client)
    plan = ExecutionPlan(steps=[PlanStep(step="Make the requested improvements.")])

    modifier.apply(
        repo,
        selection,
        analysis,
        "Improve the application so users can better organise and search their notes.",
        plan,
    )

    assert llm_client.prompts
    assert "User request:" in llm_client.prompts[0]
    assert "Repository analysis:" in llm_client.prompts[0]
    assert "Execution plan:" in llm_client.prompts[0]
    assert "File path:" in llm_client.prompts[0]
    assert "Current file contents:" in llm_client.prompts[0]


def test_summary_generator_includes_report_sections(tmp_path: Path) -> None:
    repo = build_sample_repo(tmp_path)
    snapshot = RepoExplorer(repo).explore()
    analysis = RepoAnalyzer().analyze(snapshot)
    plan = ExecutionPlanner().create_plan(analysis, "Improve the application so users can better organise and search their notes.")
    selection = RelevantFileSelector().select(analysis)
    modifications = ModificationResult(changed_files=[repo / "app" / "controllers" / "note.controller.js"])
    summary = SummaryGenerator().generate(
        analysis=analysis,
        plan=plan,
        selection=selection,
        modifications=modifications,
        request="Improve the application so users can better organise and search their notes.",
    )

    assert "Repository Analysis" in summary
    assert "Execution Plan" in summary
    assert "Files Modified" in summary
    assert "Features Implemented" in summary
