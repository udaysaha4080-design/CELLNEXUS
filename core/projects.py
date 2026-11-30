"""Research-project persistence and structured reporting for CELLNEXUS.

Projects are stored as plain JSON (one file per project) so they remain
readable and reproducible without a database. No fake data is created:
``data_origin`` is carried verbatim on inputs and analyses and is written
into generated reports exactly as recorded -- synthetic data is therefore
never relabelled as experimental data.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

try:
    from core.versions import get_versions
except ImportError:  # pragma: no cover - direct / namespace-package import
    from .versions import get_versions

__all__ = [
    "Project",
    "save_project",
    "load_project",
    "list_projects",
    "generate_report",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass
class Project:
    name: str
    description: str = ""
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)
    # Each input: {path, kind, description, data_origin}
    inputs: list = field(default_factory=list)
    # Each analysis: {module, method, parameters, timestamp,
    #                results_summary, output_files, data_origin}
    analyses: list = field(default_factory=list)
    notes: str = ""

    def __post_init__(self):
        if not self.name or not str(self.name).strip():
            raise ValueError("Project name must not be empty.")
        self.name = str(self.name).strip()

    # -- serialisation -------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "inputs": list(self.inputs),
            "analyses": list(self.analyses),
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        if not isinstance(data, dict):
            raise ValueError("Project data must be a JSON object.")
        if not data.get("name") or not str(data["name"]).strip():
            raise ValueError("Project name must not be empty.")
        return cls(
            name=str(data["name"]).strip(),
            description=str(data.get("description", "") or ""),
            created_at=str(data.get("created_at") or _now_iso()),
            updated_at=str(data.get("updated_at") or _now_iso()),
            inputs=list(data.get("inputs") or []),
            analyses=list(data.get("analyses") or []),
            notes=str(data.get("notes", "") or ""),
        )

    # -- mutation -------------------------------------------------------
    def touch(self) -> None:
        self.updated_at = _now_iso()

    def add_input(self, path, kind: str = "", description: str = "",
                  data_origin: str = "unspecified") -> dict:
        """Record an input-data reference. ``data_origin`` is stored verbatim
        (e.g. ``"experimental"``, ``"synthetic"``, ``"unspecified"``)."""
        entry = {
            "path": str(path),
            "kind": str(kind or ""),
            "description": str(description or ""),
            "data_origin": str(data_origin or "unspecified"),
        }
        self.inputs.append(entry)
        self.touch()
        return entry

    def add_analysis(self, module: str, method: str, parameters=None,
                     results_summary=None, output_files=None,
                     data_origin: str = "unspecified",
                     timestamp: str | None = None) -> dict:
        """Record one analysis. ``data_origin`` is stored verbatim."""
        entry = {
            "module": str(module or ""),
            "method": str(method or ""),
            "parameters": dict(parameters or {}),
            "timestamp": timestamp or _now_iso(),
            "results_summary": dict(results_summary or {}),
            "output_files": list(output_files or []),
            "data_origin": str(data_origin or "unspecified"),
        }
        self.analyses.append(entry)
        self.touch()
        return entry


def save_project(project: Project, path) -> Path:
    """Save *project* as JSON, creating parent directories.

    Raises ValueError if the project name is empty.
    Returns the resolved Path written to.
    """
    if not isinstance(project, Project):
        raise TypeError("save_project expects a Project instance.")
    if not project.name or not str(project.name).strip():
        raise ValueError("Project name must not be empty.")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    project.touch()
    with path.open("w", encoding="utf-8") as fh:
        json.dump(project.to_dict(), fh, indent=2, ensure_ascii=False)
    return path


def load_project(path) -> Project:
    """Load a Project from a JSON file. Raises ValueError on bad data."""
    path = Path(path)
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid project file {path}: {exc}") from exc
    except OSError as exc:
        raise ValueError(f"Cannot read project file {path}: {exc}") from exc
    return Project.from_dict(data)


def list_projects(directory) -> list:
    """List projects in *directory* as (name, path, updated_at) tuples,
    newest first. Corrupt / non-project files are ignored gracefully.
    Missing directory returns an empty list.
    """
    directory = Path(directory)
    if not directory.is_dir():
        return []
    found = []
    for path in sorted(directory.glob("*.json")):
        try:
            project = load_project(path)
        except Exception:
            continue
        found.append((project.name, str(path), project.updated_at))
    found.sort(key=lambda item: item[2], reverse=True)
    return found


def generate_report(project: Project, output_path) -> str:
    """Write a structured Markdown report for *project*.

    Sections: 1 Project information, 2 Input data description,
    3 Analysis method, 4 Parameters, 5 Results, 6 Figures,
    7 Limitations, 8 Software information. ``data_origin`` values are
    reproduced verbatim, so synthetic data is never called experimental.
    Returns the output path as a string.
    """
    if not isinstance(project, Project):
        raise TypeError("generate_report expects a Project instance.")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    versions = get_versions()

    lines: list[str] = []
    lines.append(f"# CELLNEXUS Report — {project.name}")
    lines.append("")
    lines.append("## 1. Project information")
    lines.append("")
    lines.append(f"- **Name:** {project.name}")
    lines.append(f"- **Description:** {project.description or '(none)'}")
    lines.append(f"- **Created:** {project.created_at}")
    lines.append(f"- **Last updated:** {project.updated_at}")
    if project.notes:
        lines.append(f"- **Notes:** {project.notes}")
    lines.append("")

    lines.append("## 2. Input data description")
    lines.append("")
    if not project.inputs:
        lines.append("No input data recorded.")
    else:
        for i, inp in enumerate(project.inputs, 1):
            lines.append(f"### Input {i}")
            lines.append("")
            lines.append(f"- **Path:** {inp.get('path', '')}")
            lines.append(f"- **Kind:** {inp.get('kind', '')}")
            lines.append(f"- **Description:** {inp.get('description', '')}")
            # Verbatim data_origin -- never relabel synthetic as experimental.
            lines.append(f"- **Data origin:** {inp.get('data_origin', 'unspecified')}")
            lines.append("")
    lines.append("")

    lines.append("## 3. Analysis method")
    lines.append("")
    if not project.analyses:
        lines.append("No analyses recorded.")
    else:
        for i, analysis in enumerate(project.analyses, 1):
            lines.append(f"### Analysis {i}: {analysis.get('module', '')} — "
                         f"{analysis.get('method', '')}")
            lines.append("")
            lines.append(f"- **Timestamp:** {analysis.get('timestamp', '')}")
            lines.append(f"- **Data origin:** {analysis.get('data_origin', 'unspecified')}")
            lines.append("")
    lines.append("")

    lines.append("## 4. Parameters")
    lines.append("")
    if not project.analyses:
        lines.append("No parameters recorded.")
    else:
        for i, analysis in enumerate(project.analyses, 1):
            params = analysis.get("parameters") or {}
            lines.append(f"### Analysis {i} parameters")
            lines.append("")
            if not params:
                lines.append("No parameters recorded.")
            else:
                for key in sorted(params):
                    lines.append(f"- **{key}:** {params[key]}")
            lines.append("")
    lines.append("")

    lines.append("## 5. Results")
    lines.append("")
    if not project.analyses:
        lines.append("No results recorded.")
    else:
        for i, analysis in enumerate(project.analyses, 1):
            summary = analysis.get("results_summary") or {}
            lines.append(f"### Analysis {i} results "
                         f"({analysis.get('module', '')} — {analysis.get('method', '')})")
            lines.append("")
            lines.append(f"- **Data origin:** {analysis.get('data_origin', 'unspecified')}")
            if not summary:
                lines.append("- No results summary recorded.")
            else:
                for key in sorted(summary):
                    lines.append(f"- **{key}:** {summary[key]}")
            lines.append("")
    lines.append("")

    lines.append("## 6. Figures")
    lines.append("")
    figures = []
    for analysis in project.analyses:
        figures.extend(analysis.get("output_files") or [])
    if not figures:
        lines.append("No figures / output files recorded.")
    else:
        for fig in figures:
            lines.append(f"- {fig}")
    lines.append("")

    lines.append("## 7. Limitations")
    lines.append("")
    lines.append("- CELLNEXUS is a computational analysis framework; it does not "
                 "replace laboratory experiments.")
    lines.append("- Results depend on sample preparation, experimental design, "
                 "and reagent specificity; poor inputs cannot be corrected by "
                 "computation alone.")
    lines.append("- Object-level measurements are reported as object-level "
                 "measurements unless segmentation has been verified to "
                 "represent individual cells.")
    lines.append("- Clusters in single-cell analysis are not automatically "
                 "validated cell types, and curve fits do not prove a "
                 "biological mechanism.")
    lines.append("- Synthetic or demonstration data, where recorded as such in "
                 "the data origin above, must not be presented as experimental data.")
    lines.append("")

    lines.append("## 8. Software information")
    lines.append("")
    lines.append(f"- **CELLNEXUS version:** {versions.get('cellnexus', 'unknown')}")
    for key in sorted(versions):
        if key == "cellnexus":
            continue
        lines.append(f"- **{key}:** {versions[key]}")
    lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")
    return str(output_path)
