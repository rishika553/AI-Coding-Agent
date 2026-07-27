from __future__ import annotations

import logging
from pathlib import Path

from utils import FileInfo, RepoSnapshot, is_ignored_path, load_json, read_text

LOGGER = logging.getLogger(__name__)


class RepoExplorer:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def explore(self) -> RepoSnapshot:
        LOGGER.info("Exploring repository at %s", self.root)
        files: list[FileInfo] = []
        readme_path: Path | None = None
        package_json_path: Path | None = None

        for path in self._iter_files():
            kind = self._kind_for(path)
            files.append(FileInfo(path=path, size=path.stat().st_size, kind=kind))
            if path.name.lower() == "readme.md" and readme_path is None:
                readme_path = path
            if path.name == "package.json" and package_json_path is None:
                package_json_path = path

        tree_text = self._build_tree(files)
        return RepoSnapshot(
            root=self.root,
            files=files,
            readme_path=readme_path,
            readme_text=read_text(readme_path) if readme_path else "",
            package_json_path=package_json_path,
            package_json=load_json(package_json_path) if package_json_path else {},
            tree_text=tree_text,
        )

    def _iter_files(self) -> list[Path]:
        discovered: list[Path] = []
        for path in sorted(self.root.rglob("*")):
            if path.is_dir() or is_ignored_path(path.relative_to(self.root)):
                continue
            discovered.append(path)
        return discovered

    def _kind_for(self, path: Path) -> str:
        suffix = path.suffix.lower()
        if path.name == "package.json":
            return "package"
        if path.name.lower() == "readme.md":
            return "readme"
        if suffix in {".js", ".mjs", ".cjs"}:
            return "javascript"
        if suffix in {".ts", ".tsx"}:
            return "typescript"
        if suffix in {".json"}:
            return "json"
        if suffix in {".md"}:
            return "markdown"
        return "text"

    def _build_tree(self, files: list[FileInfo]) -> str:
        lines = [self.root.name]
        for file_info in files:
            relative = file_info.path.relative_to(self.root)
            lines.append(f"  - {relative.as_posix()}")
        return "\n".join(lines)

