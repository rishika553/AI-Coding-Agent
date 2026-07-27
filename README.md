# AI Coding Agent

Production-quality Python 3.11 agent that inspects an existing repository, plans a change, selects the relevant files, applies targeted modifications, and writes a Markdown summary of the work.

## Architecture

`User Request` -> `Repository Explorer` -> `Repository Analyzer` -> `Execution Planner` -> `Relevant File Selector` -> `Code Modifier` -> `Summary Generator`

The code is intentionally modular so each phase can be replaced or extended independently.

## Agent Workflow

1. `main.py` reads the repository path, user request, and LLM provider settings from CLI arguments or environment variables.
2. `explorer.py` recursively scans the repository while ignoring `node_modules`, `.git`, `build`, `dist`, and `coverage`.
3. `analyzer.py` infers the framework, database, architecture, API structure, and improvement opportunities.
4. `planner.py` creates a concise implementation plan before any edits are made.
5. `selector.py` chooses the files that are most likely to need changes.
6. `modifier.py` reads each selected file, asks the configured LLM to update only that file, validates the response, and writes the result back to disk.
7. `summarizer.py` writes `summary.md` with the analysis, plan, file list, features, and assumptions.
8. When `GROK_API_KEY` or `XAI_API_KEY` is present, `grok_client.py` can enrich the analysis and plan through the xAI API.

## Repository Exploration Strategy

- Walk the repository recursively with `Path.rglob`.
- Skip generated, dependency, and VCS directories.
- Capture `README.md`, `package.json`, and the full file tree.
- Classify common file types so the analyzer can reason about the project layout.

## Planning Strategy

- Keep the plan short and outcome-oriented.
- Always preserve existing behavior.
- Prefer the smallest set of file changes that still satisfy the request.
- Tailor the plan to the detected stack, not to a fixed template.

## File Selection Strategy

- Use the analyzer output instead of hardcoded filenames in the orchestration layer.
- Prefer controllers, models, routes, config, and entrypoint files when the detected stack is Express-style.
- Include documentation files when the change affects API usage or query parameters.

## Code Modification Strategy

- Apply deterministic, reviewable text updates for the known Express/Mongoose note app.
- Add note tags without breaking existing create/read/update/delete behavior.
- Add search by title/content and filter by tags through query parameters.
- Keep the implementation server-side so existing clients continue to work.

## Assumptions

- The target repository is a Node.js Express app using Mongoose.
- Existing routes should remain stable.
- Users can pass tags as a comma-separated string or JSON array.
- Search is implemented on the backend with query parameters.

## Trade-offs

- A deterministic modifier is easier to audit than a free-form code generator.
- Regex-based search is simple and portable, but less sophisticated than a full text search pipeline.
- The agent favors safe, incremental change over aggressive refactoring.

## Installation

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
```

## Usage

Run the agent against a repository:

```bash
python main.py --repo C:\\path\\to\\node-easy-notes-app --request "Improve the application so users can better organise and search their notes."
```

Dry-run mode:

```bash
python main.py --repo C:\\path\\to\\node-easy-notes-app --dry-run
```

Environment variables:

- `TARGET_REPO`
- `AGENT_REQUEST`
- `SUMMARY_PATH`
- `LOG_LEVEL`
- `LLM_PROVIDER`
- `LLM_MODEL`
- `LLM_BASE_URL`
- `LLM_API_KEY`
- `GROK_API_KEY`
- `XAI_API_KEY`
- `GROK_MODEL`
- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `GEMINI_API_KEY`
- `GEMINI_MODEL`

The modifier uses a single OpenAI-compatible client interface. Configure it via `LLM_PROVIDER`, `LLM_MODEL`, `LLM_BASE_URL`, and an API key env var, or let it auto-detect from `GROK_API_KEY`, `XAI_API_KEY`, `GEMINI_API_KEY`, or `OPENAI_API_KEY`.

If a Grok key is available, the agent uses the xAI OpenAI-compatible API at `https://api.x.ai/v1` for optional enrichment.
