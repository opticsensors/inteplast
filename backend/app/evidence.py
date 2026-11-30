"""Cached evidence imports. Source documents remain read-only and authenticated."""

import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlmodel import Session, col, select

from app import sharepoint
from app.core.config import settings
from app.core.db import engine
from app.evidence_converter import STUDY_FOLDERS, STUDY_SUFFIXES
from app.file_sources import (
    SourceError,
    SourceItem,
    content_type,
    document_cache_key,
    document_path,
    drawing_projects,
    item_file,
    local_path,
    stamp,
)
from app.ingestion.drawing_version import FEW_NUMBERED_MARKS, reader_id
from app.knowledge_models import (
    DrawingMarkStatus,
    EvidenceJob,
    PartCharacteristic,
    PartDocument,
    PartFile,
    PartReference,
)
from app.models import Part, StoredFile, get_datetime_utc
from app.previews import preview_lifespan

logger = logging.getLogger(__name__)
LOCK = 3212091801
RECIPE = "piece-evidence-v1"


def job_id(kind: str, target: uuid.UUID) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"inteplast:{kind}:{target}")


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def piece_folders(document: StoredFile) -> list[str]:
    """Folders of the pieces that use this document, where its copies are looked for."""
    current = Session.object_session(document)
    session = current if isinstance(current, Session) else Session(engine)
    try:
        statements = [
            select(PartDocument.part_id).where(PartDocument.file_id == document.id),
            select(PartFile.part_id).where(PartFile.file_id == document.id),
            select(PartReference.part_id).where(PartReference.file_id == document.id),
        ]
        parts = {
            part_id
            for statement in statements
            for part_id in session.exec(statement).all()
        }
        if not parts:
            return []
        folders = session.exec(
            select(Part.folder_path).where(col(Part.id).in_(list(parts)))
        ).all()
        return sorted(folder for folder in folders if folder)
    finally:
        if session is not current:
            session.close()


def drawing_projects_of(document: StoredFile) -> list[SourceItem]:
    try:
        return drawing_projects(document, piece_folders(document))
    except SourceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)


def drawing_project_versions(document: StoredFile) -> list[list[str]]:
    """Path and version of each `.icp` of the drawing.

    Projects of its own folder are only listed. Inherited ones need the content hash of
    the copies of the same size, computed once per version.
    """
    return project_versions(drawing_projects_of(document))


def project_versions(items: list[SourceItem]) -> list[list[str]]:
    return [[item.path, item.version or ""] for item in items]


def drawing_project_snapshot(
    document: StoredFile,
) -> tuple[list[list[str]], list[list[str]]]:
    """Readable files and versions of the drawing's projects, from one single listing.

    A check keyed by the versions must read exactly those projects: two listings could
    see a project arrive or change in between.
    """
    items = drawing_projects_of(document)
    return project_files(items), project_versions(items)


def drawing_project_files(document: StoredFile) -> list[list[str]]:
    """Original name and a readable copy of each project, for the reader process.

    SharePoint files are cached under a name derived from their version, so the name the
    user sees has to travel with the path. Projects inherited from copies in different
    folders can share a name: those carry as many folders in front as needed to tell
    them apart (`REV1/copy/plan.icp`, `REV2/copy/plan.icp`).
    """
    return project_files(drawing_projects_of(document))


def project_files(items: list[SourceItem]) -> list[list[str]]:
    return [
        [name, str(item_file(item))]
        for name, item in zip(
            distinct_names([item.path for item in items]), items, strict=True
        )
    ]


def distinct_names(paths: list[str]) -> list[str]:
    """Shortest trailing part of each path that no other path shares."""
    parts = [PurePosixPath(path).parts for path in paths]
    names = []
    for index, own in enumerate(parts):
        others = [other for position, other in enumerate(parts) if position != index]
        depth = 1
        while depth < len(own) and any(
            other[-depth:] == own[-depth:] for other in others
        ):
            depth += 1
        names.append(PurePosixPath(*own[-depth:]).as_posix())
    return names


def drawing_key(document: StoredFile, projects: list[list[str]] | None = None) -> str:
    # The reader identity (index version, own model and thresholds) is part of the key: improving
    # the reader invalidates cached drawing indexes without touching the study imports.
    # So are the `.icp` projects of the drawing's folder: adding, removing or changing one
    # asks for a new index. A drawing without them keeps the key it had before.
    if projects is None:
        projects = drawing_project_versions(document)
    return digest(
        [
            RECIPE,
            document_cache_key(document),
            reader_id(),
            *([projects] if projects else []),
        ]
    )


def study_key(part: Part) -> str:
    folder = part.folder_path or ""
    if sharepoint.enabled():
        manifest = [
            (item.relative_to(folder), item.version or "")
            for item in sharepoint.walk(
                folder, too_wide="Selecciona la carpeta concreta de la pieza."
            )
            if item.suffix in STUDY_SUFFIXES
        ]
    else:
        root = local_path(folder, directory=True)
        manifest = [
            (p.relative_to(root).as_posix(), stamp(p))
            for p in root.rglob("*")
            if p.is_file() and p.suffix.lower() in STUDY_SUFFIXES
        ]
    return digest([RECIPE, part.folder_path, sorted(manifest)])


def drawing_mark_status(job: EvidenceJob) -> DrawingMarkStatus:
    """Summarise the current search index without sending its OCR payload to the grid."""
    if job.state in {"queued", "processing"}:
        return "pending"
    data = job.payload
    if job.state != "ready" or not data.get("pages"):
        return "unavailable"
    marks = data.get("balloons", [])
    if any(mark.get("method") == "icp" for mark in marks):
        return "icp_marks"
    # A series of circles with readable numbers distinguishes balloons from coloured
    # dimension highlights. Use the thresholds measured on the original drawings.
    rings = [mark for mark in marks if mark.get("circle")]
    read = sum(bool(mark.get("candidates")) for mark in rings)
    if len(rings) >= 20 and read >= 0.4 * len(rings):
        return "balloons"
    if any(mark.get("method") == "numbered" for mark in marks):
        return "numbered"
    if not data.get("signature", {}).get("lector"):
        return "unavailable"
    if rings or FEW_NUMBERED_MARKS in data.get("notices", []):
        return "inconclusive"
    return "none"


def queue(
    session: Session,
    kind: str,
    target: uuid.UUID,
    key: str,
    *,
    requested_by: uuid.UUID | None = None,
    source_user: uuid.UUID | None = None,
    full_ocr: bool = False,
) -> EvidenceJob:
    # Serialize creation/update for this identity, including concurrent requests.
    session.execute(
        text("SELECT pg_advisory_xact_lock(:key)"),
        {"key": job_id(kind, target).int % (2**63 - 1)},
    )
    job = session.get(EvidenceJob, job_id(kind, target), populate_existing=True)
    if job is None:
        job = EvidenceJob(
            id=job_id(kind, target),
            kind=kind,
            cache_key=key,
            part_id=target if kind == "study" else None,
            file_id=target if kind == "drawing" else None,
        )
    elif job.cache_key == key:
        if (
            kind == "drawing"
            and full_ocr
            and job.state == "ready"
            and job.payload.get("signature", {}).get("search_mode") == "vector_numbers"
        ):
            job.payload = {"_vector_index": job.payload}
        elif job.state not in {"error", "empty"}:
            return job
    elif kind == "drawing":
        job.payload = {}
    job.cache_key, job.state, job.message = key, "queued", None
    if requested_by is not None:
        job.payload = {**job.payload, "_refresh_requested_by": str(requested_by)}
    if (source_user or requested_by) is not None:
        # Whose SharePoint permissions the worker uses to read the originals.
        job.payload = {**job.payload, "_source_user": str(source_user or requested_by)}
    job.updated_at = get_datetime_utc()
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def register_document(session: Session, part: Part, relative: str) -> StoredFile:
    from app.api.routes.files import existing_reference, reference_metadata
    from app.models import LocalFileReference

    metadata = reference_metadata(
        LocalFileReference(path=f"{part.folder_path}/{relative}")
    )
    stored = existing_reference(session, metadata)
    if stored is None:
        stored = StoredFile(**metadata)
        session.add(stored)
        session.flush()
    if session.get(PartDocument, (part.id, stored.id)) is None:
        session.add(PartDocument(part_id=part.id, file_id=stored.id))
    return stored


def publish_study(
    session: Session, part: Part, data: dict[str, Any], directory: Path
) -> dict[str, Any]:
    originals: dict[str, str] = {}
    images: dict[str, str] = {}

    def original(relative: str) -> str:
        if relative not in originals:
            originals[relative] = str(register_document(session, part, relative).id)
        return originals[relative]

    def image(relative: str) -> str:
        if relative not in images:
            path = (directory / relative).resolve()
            if not path.is_relative_to(directory.resolve()):
                raise ValueError("Invalid derivative path")
            content_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            fid = uuid.uuid5(
                uuid.NAMESPACE_URL, f"inteplast:evidence-image:{content_hash}"
            )
            stored = session.get(StoredFile, fid)
            if stored is None:
                stored = StoredFile(
                    id=fid,
                    filename=path.name,
                    content_type=content_type(path.name),
                    size=path.stat().st_size,
                )
                session.add(stored)
                session.flush()
                settings.uploads_path.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, settings.uploads_path / str(fid))
            if session.get(PartDocument, (part.id, fid)) is None:
                session.add(PartDocument(part_id=part.id, file_id=fid, kind="derived"))
                session.flush()
            images[relative] = str(fid)
        return images[relative]

    def convert(value: Any) -> Any:
        if isinstance(value, list):
            return [convert(v) for v in value]
        if isinstance(value, dict):
            if "path" in value and "url" in value:
                return {
                    "path": value["path"],
                    "locator": value.get("locator", ""),
                    "file_id": original(value["path"]),
                }
            return {k: convert(v) for k, v in value.items()}
        if isinstance(value, str) and value.startswith("assets/"):
            return image(value)
        if isinstance(value, str) and value.startswith("file:"):
            return None
        return value

    result: dict[str, Any] = convert(data)
    for entry in result["catalog"]["entries"]:
        for code in entry["numbers"]:
            characteristic = session.exec(
                select(PartCharacteristic).where(
                    PartCharacteristic.part_id == part.id,
                    PartCharacteristic.code == code,
                    PartCharacteristic.component == "",
                    PartCharacteristic.revision == "06",
                )
            ).first()
            if characteristic is None:
                characteristic = PartCharacteristic(
                    part_id=part.id, code=code, revision="06"
                )
            characteristic.title = entry["title"][:255]
            session.add(characteristic)
    result["measurement_revision"] = "06"
    result["adapter"] = "3212 / CSV CMM + DR(100%) + planes 1 y 2"
    result["source_files"] = sorted(originals)
    return result


def merge_drawing_marks(
    vector: list[dict[str, Any]], full: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Keep the stable vector IDs when full-page OCR finds the same numbered label."""
    locations: dict[tuple[int, str], list[list[float]]] = {}
    for mark in vector:
        for candidate in mark["candidates"]:
            locations.setdefault((mark["page"], candidate["label"]), []).append(
                mark["box"]
            )
    merged = vector.copy()
    for mark in full:
        x0, y0, x1, y1 = mark["box"]
        if mark.get("method") == "numbered" and any(
            max(x0, left) <= min(x1, right) and max(y0, top) <= min(y1, bottom)
            for candidate in mark["candidates"]
            for left, top, right, bottom in locations.get(
                (mark["page"], candidate["label"]), []
            )
        ):
            continue
        merged.append(mark)
    return merged


def process_next(stop: threading.Event) -> bool:
    with Session(engine) as session:
        job = session.exec(
            select(EvidenceJob)
            .where(col(EvidenceJob.state).in_(["queued", "processing"]))
            .order_by(col(EvidenceJob.updated_at))
        ).first()
        if job is None:
            return False
        identity, key = job.id, job.cache_key
        source_user = job.payload.get("_source_user")
        job.state, job.message = "processing", None
        session.add(job)
        session.commit()
        origin = sharepoint.active_folder.set(sharepoint.catalog_root(session))
        token = sharepoint.acting_user.set(
            uuid.UUID(source_user) if source_user else None
        )
        staging: Path | None = None
        try:
            part = session.get(Part, job.part_id) if job.part_id else None
            document = session.get(StoredFile, job.file_id) if job.file_id else None
            source: Path | None = None
            projects: list[list[str]] = []
            if document:
                source = document_path(document)
                if job.kind == "drawing":
                    projects = drawing_project_files(document)
            elif part and sharepoint.enabled():
                # The reader expects a folder: copy only the formats it reads.
                staging = Path(tempfile.mkdtemp(prefix="inteplast-sharepoint-"))
                source = sharepoint.stage(
                    part.folder_path or "", STUDY_FOLDERS, STUDY_SUFFIXES, staging
                )
            elif part:
                source = local_path(part.folder_path or "", directory=True)
            if source is None:
                raise ValueError("Missing source")
            with tempfile.TemporaryDirectory(prefix="inteplast-evidence-") as temporary:
                destination = Path(temporary)
                env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
                with tempfile.TemporaryFile() as log:
                    process = subprocess.Popen(
                        [
                            sys.executable,
                            "-m",
                            "app.evidence_converter",
                            "drawing-full"
                            if job.kind == "drawing" and "_vector_index" in job.payload
                            else job.kind,
                            str(source),
                            temporary,
                            *([json.dumps(projects)] if projects else []),
                        ],
                        stdout=log,
                        stderr=log,
                        env=env,
                    )
                    started = time.monotonic()
                    try:
                        while process.poll() is None:
                            if stop.wait(0.25):
                                raise InterruptedError()
                            if time.monotonic() - started > 1800:
                                raise TimeoutError("Evidence import timed out")
                    finally:
                        if process.poll() is None:
                            process.kill()
                            process.wait()
                    if process.returncode:
                        log.seek(0)
                        logger.error(
                            "Evidence converter: %s",
                            log.read().decode(errors="replace")[-5000:],
                        )
                        raise ValueError("Evidence reader failed")
                data = json.loads(
                    (destination / "result.json").read_text(encoding="utf-8")
                )
                session.expire_all()
                active = session.exec(
                    select(EvidenceJob)
                    .where(EvidenceJob.id == identity)
                    .with_for_update()
                ).first()
                if active is None or active.cache_key != key:
                    return True
                if document:
                    session.refresh(document)
                    document_path(document)  # Reject changed external bytes.
                    if drawing_key(document) != key:
                        raise ValueError("Drawing changed")
                    data.pop("source", None)
                    for page in data["pages"]:
                        page.pop("image", None)
                    if previous := active.payload.get("_vector_index"):
                        data["balloons"] = merge_drawing_marks(
                            previous["balloons"], data["balloons"]
                        )
                elif part:
                    session.refresh(part)
                    if study_key(part) != key:
                        raise ValueError("Sources changed during import")
                    data = publish_study(session, part, data, destination)
                    if active.payload.get("_refresh_requested_by"):
                        from app.measurement_imports import save_refreshed_study

                        save_refreshed_study(
                            session,
                            part,
                            data,
                            key,
                            uuid.UUID(active.payload["_refresh_requested_by"]),
                        )
                active.payload, active.state = data, "ready"
                active.updated_at = get_datetime_utc()
                session.add(active)
                session.commit()
        except InterruptedError:
            session.rollback()
        except Exception:
            logger.exception("Evidence processing failed: %s", identity)
            session.rollback()
            active = session.get(EvidenceJob, identity)
            if active and active.cache_key == key:
                active.state = "error"
                active.message = "No se ha podido preparar la evidencia. Comprueba los originales y vuelve a intentarlo."
                session.add(active)
                session.commit()
        finally:
            sharepoint.active_folder.reset(origin)
            sharepoint.acting_user.reset(token)
            if staging is not None:
                shutil.rmtree(staging, ignore_errors=True)
    return True


def worker(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            with Session(engine) as session:
                if session.execute(
                    text("SELECT pg_try_advisory_lock(:key)"), {"key": LOCK}
                ).scalar():
                    try:
                        process_next(stop)
                    finally:
                        session.execute(
                            text("SELECT pg_advisory_unlock(:key)"), {"key": LOCK}
                        )
        except Exception:
            logger.exception("Evidence worker iteration failed")
        stop.wait(2)


@asynccontextmanager
async def evidence_lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    stop = threading.Event()
    thread = None
    if settings.EVIDENCE_WORKER_ENABLED:
        thread = threading.Thread(target=worker, args=(stop,), daemon=True)
        thread.start()
    try:
        async with preview_lifespan(app):
            yield
    finally:
        stop.set()
        if thread:
            thread.join(timeout=5)
