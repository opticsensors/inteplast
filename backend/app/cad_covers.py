"""Validate a cover against its feature's linked CAD and current original bytes."""

import hashlib
import uuid
from pathlib import Path

from fastapi import HTTPException
from sqlmodel import Session

from app.file_sources import document_cache_key, document_path
from app.core.config import settings
from app.models import Part, AssetKind, Feature, FeatureAsset, FeatureCover3D, StoredFile


def design_steps(session: Session, part: Part):
    """Use the attachments discovered in the piece's active design directory."""
    from app.part_files import read_files
    from app.piece_folders import folder_role

    if not part.folder_path:
        return []
    root = Path(part.folder_path)
    return sorted((
        attachment for attachment in read_files(session, part)
        if attachment.kind == "part" and attachment.path
        and Path(attachment.path).parent.parent == root
        and folder_role(Path(attachment.path).parent.name) == "design"
        and Path(attachment.path).suffix.lower() in {".step", ".stp"}
    ), key=lambda attachment: not attachment.primary)


def validate_cover(session: Session, feature: Feature, cover: FeatureCover3D) -> str:
    asset = session.get(FeatureAsset, cover.asset_id)
    if settings.ASSETS_FOLDER_LAYOUT == "structured":
        part = session.get(Part, cover.part_id)
        files = design_steps(session, part) if part else []
        if not any(f.file.id == cover.file_id for f in files):
            raise HTTPException(409, "Selecciona un STEP de la carpeta de diseño de la pieza.")
    if (
        not asset
        or asset.feature_id != feature.id
        or asset.kind != AssetKind.part
        or asset.part_id != cover.part_id
        or asset.file_id != cover.file_id
    ):
        from app.part_files import primary_files
        from app.models import FeaturePartLink

        primary = primary_files(session, cover.part_id).get("part")
        if (cover.asset_id != cover.file_id or (settings.ASSETS_FOLDER_LAYOUT != "structured" and (not primary or primary.id != cover.file_id))
                or not session.get(FeaturePartLink, (feature.id, cover.part_id))):
            raise HTTPException(409, "El STEP ya no está vinculado a esta pieza del feature.")
    document = session.get(StoredFile, cover.file_id)
    if document is None:
        raise HTTPException(409, "El CAD vinculado ya no existe.")
    source_key = document_cache_key(document)
    validate_document(document, cover.file_version, cover.source_sha256)
    if document_cache_key(document) != source_key:
        raise HTTPException(409, "El CAD ha cambiado mientras se guardaban las caras.")
    if not cover.faces and not has_other_step(session, feature, cover):
        raise HTTPException(422, "Selecciona al menos una superficie para la portada.")
    return source_key


def has_other_step(session: Session, feature: Feature, cover: FeatureCover3D) -> bool:
    from app.part_files import primary_files

    if settings.ASSETS_FOLDER_LAYOUT == "structured":
        part = session.get(Part, cover.part_id)
        return bool(part and any(f.file.id != cover.file_id for f in design_steps(session, part)))
    primary = primary_files(session, cover.part_id).get("part")
    return bool(primary and primary.id != cover.file_id and Path(primary.filename).suffix.lower() in {".step", ".stp"}) or any(
        other.part_id == cover.part_id
        and other.kind == AssetKind.part
        and other.file_id != cover.file_id
        and other.file
        and Path(other.file.filename).suffix.lower() in {".step", ".stp"}
        for other in feature.assets
    )


def validate_document(
    document: StoredFile | None, version: uuid.UUID | None, source_sha256: str
) -> None:
    if not document or Path(document.filename).suffix.lower() not in {".step", ".stp"}:
        raise HTTPException(422, "La portada necesita un archivo STEP de la pieza.")
    if document.size > 50 * 1024 * 1024:
        raise HTTPException(
            422, "La selección de superficies admite STEP de hasta 50 MB."
        )
    if document.version != version:
        raise HTTPException(
            409, "El CAD ha cambiado. Revisa la portada antes de guardarla."
        )
    original = document_path(document)
    digest = hashlib.sha256()
    try:
        with original.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        raise HTTPException(503, "No se puede comprobar el CAD de la portada.")
    # Recheck source availability/version after reading as well.
    document_path(document)
    if digest.hexdigest() != source_sha256:
        raise HTTPException(
            409, "El CAD ha cambiado. Revisa la portada antes de guardarla."
        )
