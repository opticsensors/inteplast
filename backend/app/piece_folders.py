"""Read the prepared piece layout by folder function, for disk and Graph alike."""

import re
import unicodedata
from pathlib import PurePosixPath

from app import sharepoint
from app.file_sources import local_path
from app.source_types import SourceError, SourceItem


def folder_role(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name.casefold())
    words = re.sub(r"^\d+[\W_]+", "", folded)
    words = re.sub(
        r"[\W_]+", " ", "".join(c for c in words if not unicodedata.combining(c))
    ).strip()
    if re.fullmatch(r"2d (?:y |i |and )?3d(?: (?:pieza|peca|part))?", words):
        return "design"
    if words in {"metrologia", "metrology"}:
        return "metrology"
    if words in {"molde", "3d molde", "mold", "mould"}:
        return "mold"
    if words in {"pieza real stl", "stl peca real", "stl pieza real", "escaneos"}:
        return "scan"
    if re.fullmatch(r"retoques? (?:de )?molde|mold corrections?", words):
        return "corrections"
    return words


def children(folder: str) -> list[SourceItem]:
    if sharepoint.enabled():
        return sharepoint.children(folder)
    return [
        SourceItem(
            path="/".join(filter(None, (folder, p.name))), local=p, directory=p.is_dir()
        )
        for p in sorted(local_path(folder, directory=True).iterdir())
        if not p.is_symlink() and not p.name.startswith((".", "~$"))
    ]


def _visible_children(path: str) -> list[SourceItem] | None:
    """Skip a sibling that is no longer visible to the user of this catalogue."""
    try:
        return children(path)
    except (FileNotFoundError, PermissionError):
        return None
    except SourceError as error:
        if error.status_code in (404, 409):
            return None
        raise


def _is_redirect(entries: list[SourceItem]) -> bool:
    return (
        len(entries) == 1
        and not entries[0].directory
        and entries[0].name.casefold() == "readme.txt"
    )


def piece_location(folder: str) -> tuple[str, list[str]]:
    """Resolve Feature/Code and its README-only references to one data folder."""
    parts = PurePosixPath(folder).parts
    if len(parts) != 2:
        raise SourceError(
            "unavailable",
            "Selecciona la carpeta de código de pieza dentro de un feature.",
            422,
        )
    selected, code = parts
    features = [selected]
    sources = [] if _is_redirect(children(folder)) else [folder]
    for feature in children(""):
        if not feature.directory or feature.name == selected:
            continue
        for entry in _visible_children(feature.path) or ():
            if not entry.directory or entry.name != code:
                continue
            contents = _visible_children(entry.path)
            if contents is not None:
                features.append(feature.name)
                if not _is_redirect(contents):
                    sources.append(entry.path)
    if len(sources) != 1:
        raise SourceError(
            "unavailable",
            f"No se identifica una única carpeta de datos accesible para la pieza {code}.",
            422,
        )
    return sources[0], features


def report_path(relative: str, intern_roots: set[str]) -> bool:
    parts = PurePosixPath(relative.casefold()).parts
    if len(parts) < 2 or folder_role(parts[0]) != "metrology":
        return False
    if parts[0] not in intern_roots:
        return len(parts) == 2
    return (
        len(parts) >= 3
        and parts[1] == "interns"
        and not any(
            support_folder(s) or s in {"customer", "customers", "revisiones anteriores"} for s in parts[2:-1]
        )
    )


def support_folder(name: str) -> bool:
    return name.casefold().startswith(("support", "suport", "soporte"))


def measurement_files(folder: str) -> list[SourceItem]:
    """Choose Interns even if empty. Never descend into a customer delivery."""
    files: list[SourceItem] = []
    visited = 0
    for section in children(folder):
        role = folder_role(section.name)
        if not section.directory or role not in {"metrology", "corrections"}:
            continue
        entries = children(section.path)
        intern_roots = set()
        if role == "corrections":
            pending = entries
        else:
            interns = [
                e for e in entries if e.directory and e.name.casefold() == "interns"
            ]
            # Keep the directory marker so an empty Interns is distinguishable.
            files.extend(interns)
            if interns:
                intern_roots.add(section.name.casefold())
            pending = (
                list(interns) if interns else [e for e in entries if not e.directory]
            )
            pending.extend(e for e in entries if e.directory and support_folder(e.name))
        while pending:
            entry = pending.pop()
            visited += 1
            if visited > 20000:
                raise SourceError(
                    "unavailable", "Selecciona la carpeta concreta de la pieza.", 422
                )
            if entry.directory:
                if entry.name.casefold() not in {"customer", "customers", "revisiones anteriores"}:
                    pending.extend(children(entry.path))
            elif role == "corrections":
                if entry.suffix in {".xls", ".xlsm", ".xlsx", ".pptx", ".pdf"}:
                    files.append(entry)
            else:
                relative = entry.relative_to(folder)
                if entry.suffix == ".csv" or (
                    entry.suffix in {".xls", ".xlsm", ".xlsx"}
                    and report_path(relative, intern_roots)
                ):
                    files.append(entry)
    return files
