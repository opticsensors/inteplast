"""Shared catalogue and piece details; reuse feature membership and CAD sources."""

import re
import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlmodel import Session, col, func, select

from app import crud
from app.api.deps import CurrentUser, SessionDep
from app.api.routes.parts import get_part_or_404
from app.cad_covers import validate_document
from app.component_models import identity_expression, qualified
from app.evidence import job_id
from app.face_colors import FaceColors, face_colors, marked_part
from app.feature_covers import (
    features_public,
    part_cad_cover,
    part_cover_key,
    verified_gray_cover,
)
from app.feature_links import feature_membership
from app.file_sources import SourceError, document_cache_key
from app.knowledge_models import (
    EvidenceJob,
    FeatureCharacteristicLink,
    PartCharacteristic,
    PartDocument,
)
from app.measurement_status import (
    MeasurementStatus,
    corrections_documented,
    measurement_status,
)
from app.models import (
    AssetKind,
    Customer,
    Feature,
    FeaturePartLink,
    FeaturePublic,
    FilePublic,
    Material,
    Part,
    PartPublic,
    StoredFile,
)
from app.part_files import PartFilePublic, primary_files, read_files

router = APIRouter(tags=["catalog"])


class PartCoverPublic(BaseModel):
    face_colors: FaceColors | None = None
    cad: FilePublic | None = None
    cad_cache_key: str | None = None
    image: FilePublic | None = None
    cover_needs_refresh: bool = False


class PartCardPublic(PartPublic, PartCoverPublic):
    has_face_marks: bool = False
    feature_count: int = 0
    characteristic_count: int = 0
    deferred_cover_part_id: uuid.UUID | None = None
    # Catalogue label: detected / pending / none; no label until the piece is read.
    measurement_status: MeasurementStatus | None = None
    # Catalogue label «Documentación de retoques»: correction documents were found.
    corrections_documented: bool = False
    corrections_missing: bool = False


class PartReferencePublic(BaseModel):
    kind: AssetKind
    file: FilePublic


from app.component_models import ComponentDefinition


class PartDetailPublic(BaseModel):
    components: list[ComponentDefinition] = []
    part: PartCardPublic
    features: list[FeaturePublic]
    references: list[PartReferencePublic]
    files: list[PartFilePublic] = []


class CotaSearchResult(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    revision: str
    part: PartPublic


class CatalogPublic(BaseModel):
    features: list[FeaturePublic]
    parts: list[PartCardPublic]
    cotas: list[CotaSearchResult]
    feature_count: int
    part_count: int
    cota_count: int


class PartCoverRequest(BaseModel):
    file_id: uuid.UUID
    file_version: uuid.UUID | None = None
    cad_cache_key: str | None = None
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    image_id: uuid.UUID


def part_references(session: SessionDep, part_id: uuid.UUID) -> dict[str, StoredFile]:
    return primary_files(session, part_id)


def part_card(
    session: SessionDep, part: Part, count: int, *, defer_covers: bool = False
) -> PartCardPublic:
    if defer_covers:
        cad = part_references(session, part.id).get("part")
        cad_key, image, refresh = None, None, False
    else:
        cad, cad_key, image, refresh = part_cad_cover(session, part.id)
    characteristic_count = session.exec(
        select(func.count())
        .select_from(PartCharacteristic)
        .where(PartCharacteristic.part_id == part.id)
    ).one()
    documented = corrections_documented(session, part)
    return PartCardPublic.model_validate(
        part,
        update={
            "feature_count": count,
            "has_face_marks": marked_part(session, part.id),
            "characteristic_count": characteristic_count,
            "cad": FilePublic.model_validate(cad) if cad else None,
            "cad_cache_key": cad_key,
            "cover_needs_refresh": refresh,
            "deferred_cover_part_id": part.id if cad and defer_covers else None,
            "image": FilePublic.model_validate(image) if image else None,
            "measurement_status": measurement_status(session, part),
            "corrections_documented": documented is True,
            "corrections_missing": documented is False,
        },
    )


def catalog_term(session: Session, needle: str) -> tuple[str, str]:
    """An exact piece code takes priority. Explicit cota numbers select only cotas."""
    if not needle:
        return "text", ""
    if session.exec(
        select(Part.id).where(func.lower(Part.code) == needle.lower())
    ).first():
        return "part", needle
    match = re.fullmatch(
        r"(?:(.+):)?(?:cota\s+(?:n\s*)?|n\s*)(\d+(?:\.\d+)*)", needle, re.I
    )
    if match:
        return "cota", qualified("N" + match[2], (match[1] or "").strip())
    if re.fullmatch(r"\d+(?:\.\d+)*", needle):
        code = "N" + needle
        if session.exec(
            select(PartCharacteristic.id)
            .where(PartCharacteristic.code == code)
            .limit(1)
        ).first():
            return "cota", code
    return "text", needle


def catalog_part_filters(
    needle: str, piece: list[Any], feature_id: uuid.UUID | None, *, exact: bool = False
) -> list[Any]:
    conditions = list(piece)
    if feature_id:
        links = feature_membership()
        conditions.append(
            col(Part.id).in_(
                select(links.c.part_id).where(links.c.feature_id == feature_id)
            )
        )
    if exact:
        conditions.append(func.lower(Part.code) == needle.lower())
    elif needle:
        conditions.append(
            or_(
                col(Part.code).icontains(needle, autoescape=True),
                col(Part.name).icontains(needle, autoescape=True),
                col(Part.customer_id).in_(
                    select(Customer.id).where(
                        col(Customer.name).icontains(needle, autoescape=True)
                    )
                ),
                col(Part.material_id).in_(
                    select(Material.id).where(
                        col(Material.name).icontains(needle, autoescape=True)
                    )
                ),
            )
        )
    return conditions


def include_catalog_features(
    kind: str,
    term: str,
    needle: str,
    feature_id: uuid.UUID | None,
    customer_id: uuid.UUID | None,
    material_id: uuid.UUID | None,
) -> bool:
    if term != "text" or kind == "part":
        return False
    return bool(
        needle or feature_id or kind == "feature" or not (customer_id or material_id)
    )


@router.get("/catalog", response_model=CatalogPublic)
def search_catalog(
    session: SessionDep,
    _current_user: CurrentUser,
    q: str = "",
    kind: Literal["all", "part", "feature"] = "all",
    part_id: uuid.UUID | None = None,
    feature_id: uuid.UUID | None = None,
    family_id: uuid.UUID | None = None,
    customer_id: uuid.UUID | None = None,
    material_id: uuid.UUID | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=40, ge=1, le=100),
    defer_covers: bool = False,
) -> CatalogPublic:
    """Pieces, features and cotas that match the search and the filters.

    A piece matches when it meets every piece filter (piece, family, customer). A feature
    matches when it is linked to at least one piece that meets all of them at once.
    Old links with `category` or `tag` are accepted and ignored.
    """
    term, needle = catalog_term(session, q.strip())
    piece = crud.part_conditions(
        part_id=part_id,
        family_id=family_id,
        customer_id=customer_id,
        material_id=material_id,
    )
    features, feature_count = (
        crud.search_features(
            session=session,
            name_contains=needle or None,
            material_id=material_id,
            part_id=part_id,
            family_id=family_id,
            customer_id=customer_id,
            feature_id=feature_id,
            skip=skip,
            limit=limit,
        )
        if include_catalog_features(
            kind, term, needle, feature_id, customer_id, material_id
        )
        else ([], 0)
    )
    links = feature_membership()
    part_filters = catalog_part_filters(needle, piece, feature_id, exact=term == "part")
    parts = (
        session.exec(
            select(Part)
            .where(*part_filters)
            .order_by(Part.code, col(Part.id))
            .offset(skip)
            .limit(limit)
        ).all()
        if kind != "feature" and term != "cota"
        else []
    )
    part_count = (
        session.exec(select(func.count()).select_from(Part).where(*part_filters)).one()
        if kind != "feature" and term != "cota"
        else 0
    )
    counts = (
        dict(
            session.exec(
                select(links.c.part_id, func.count())
                .where(links.c.part_id.in_([p.id for p in parts]))
                .group_by(links.c.part_id)
            ).all()
        )
        if parts
        else {}
    )
    cotas, cota_count = [], 0
    if needle and kind != "feature" and term != "part":
        code = needle
        identity = (
            identity_expression() if ":" in code else col(PartCharacteristic.code)
        )
        cota_filters: list[Any] = [func.lower(identity) == code.lower()]
        if piece:
            cota_filters.append(
                col(PartCharacteristic.part_id).in_(select(Part.id).where(*piece))
            )
        if feature_id:
            cota_filters.append(
                col(PartCharacteristic.id).in_(
                    select(FeatureCharacteristicLink.characteristic_id).where(
                        FeatureCharacteristicLink.feature_id == feature_id
                    )
                )
            )
        cota_count = session.exec(
            select(func.count()).select_from(PartCharacteristic).where(*cota_filters)
        ).one()
        cotas = [
            CotaSearchResult(
                id=c.id,
                code=qualified(c.code, c.component),
                title=c.title,
                revision=c.revision,
                part=PartPublic.model_validate(p),
            )
            for c, p in session.exec(
                select(PartCharacteristic, Part)
                .join(Part, col(PartCharacteristic.part_id) == Part.id)
                .where(*cota_filters)
                .order_by(
                    Part.code,
                    PartCharacteristic.code,
                    PartCharacteristic.revision,
                    col(PartCharacteristic.id),
                )
                .offset(skip)
                .limit(limit)
            ).all()
        ]
    return CatalogPublic(
        features=features_public(session, features, defer_covers=defer_covers),
        parts=[
            part_card(session, p, counts.get(p.id, 0), defer_covers=defer_covers)
            for p in parts
        ],
        cotas=cotas,
        feature_count=feature_count,
        part_count=part_count,
        cota_count=cota_count,
    )


@router.get("/parts/{part_id}/detail", response_model=PartDetailPublic)
def read_part_detail(
    session: SessionDep, _current_user: CurrentUser, part_id: uuid.UUID
) -> PartDetailPublic:
    part = get_part_or_404(session, part_id)
    features, count = crud.search_features(
        session=session, part_id=part_id, limit=10000
    )
    return PartDetailPublic(
        components=part.components,
        part=part_card(session, part, count),
        files=read_files(session, part),
        features=features_public(session, features),
        references=[
            PartReferencePublic(
                kind=AssetKind(kind), file=FilePublic.model_validate(file)
            )
            for kind, file in part_references(session, part.id).items()
        ],
    )


@router.get("/parts/{part_id}/cover", response_model=PartCoverPublic)
def read_part_cover(
    session: SessionDep, _current_user: CurrentUser, part_id: uuid.UUID
) -> PartCoverPublic:
    get_part_or_404(session, part_id)
    return part_cover_metadata(session, part_id)


def part_cover_metadata(
    session: SessionDep, part_id: uuid.UUID, *, report_error: bool = True
) -> PartCoverPublic:
    cad = part_references(session, part_id).get("part")
    if not cad:
        return PartCoverPublic()
    try:
        source_key = document_cache_key(cad)
    except HTTPException as error:
        if report_error or error.status_code not in {404, 409, 503}:
            raise
        return PartCoverPublic()
    gray = session.get(EvidenceJob, job_id("part-cover", part_id))
    _, cad_key, image, refresh = verified_gray_cover(session, cad, gray, source_key)
    return PartCoverPublic(
        face_colors=face_colors(session, part_id, cad, source_key, gray),
        cad=FilePublic.model_validate(cad),
        cad_cache_key=cad_key,
        image=FilePublic.model_validate(image) if image else None,
        cover_needs_refresh=refresh,
    )


@router.put("/parts/{part_id}/cover", response_model=FilePublic)
def save_part_cover(
    session: SessionDep,
    _current_user: CurrentUser,
    part_id: uuid.UUID,
    body: PartCoverRequest,
) -> FilePublic:
    part = session.exec(
        select(Part).where(Part.id == part_id).with_for_update()
    ).first()
    if part is None:
        raise HTTPException(404, "Part not found")
    cad = part_references(session, part_id).get("part")
    if cad is None or cad.id != body.file_id:
        raise HTTPException(409, "El CAD de la pieza ha cambiado.")
    source_key = document_cache_key(cad)
    cad_key = part_cover_key(source_key)
    if body.cad_cache_key is not None and body.cad_cache_key != cad_key:
        raise HTTPException(409, "El CAD ha cambiado. Vuelve a preparar su portada.")
    try:
        validate_document(cad, body.file_version, body.source_sha256)
    except SourceError as error:
        raise HTTPException(error.status_code, error.message)
    if document_cache_key(cad) != source_key:
        raise HTTPException(409, "El CAD ha cambiado mientras se preparaba su portada.")
    image = session.get(StoredFile, body.image_id)
    if not image or image.content_type != "image/png" or image.source != "upload":
        raise HTTPException(422, "La portada debe ser una imagen PNG.")
    cover = session.get(EvidenceJob, job_id("part-cover", part_id))
    if not cover:
        cover = EvidenceJob(
            id=job_id("part-cover", part_id),
            kind="part-cover",
            part_id=part_id,
            cache_key=cad_key,
        )
    cover.file_id = cad.id
    cover.cache_key = cad_key
    cover.state = "ready"
    cover.payload = {
        "image_id": str(image.id),
        "source_sha256": body.source_sha256,
        "source_key": source_key,
    }
    session.add(cover)
    if not session.get(PartDocument, (part_id, image.id)):
        session.add(PartDocument(part_id=part_id, file_id=image.id, kind="derived"))
    session.commit()
    return FilePublic.model_validate(image)


class FaceImageRequest(PartCoverRequest):
    render_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    geometry_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    feature_id: uuid.UUID | None = None


@router.put("/parts/{part_id}/face-image", response_model=FilePublic)
def save_face_image(
    session: SessionDep,
    _current_user: CurrentUser,
    part_id: uuid.UUID,
    body: FaceImageRequest,
) -> FilePublic:
    part = session.exec(
        select(Part).where(Part.id == part_id).with_for_update()
    ).first()
    if not part:
        raise HTTPException(404, "Part not found")
    cad = primary_files(session, part_id).get("part")
    if not cad or cad.id != body.file_id:
        raise HTTPException(409, "El CAD principal ha cambiado.")
    source_key = document_cache_key(cad)
    gray = session.get(EvidenceJob, job_id("part-cover", part_id))
    colors = face_colors(session, part_id, cad, source_key, gray)
    if not colors or colors.key != body.render_key:
        raise HTTPException(409, "Las caras marcadas han cambiado.")
    if body.feature_id and not any(
        layer.feature_id == body.feature_id
        and layer.selection.source_sha256 == body.source_sha256
        and layer.selection.geometry_key == body.geometry_key
        for layer in colors.layers
    ):
        raise HTTPException(409, "La selección ya no corresponde a este CAD.")
    validate_document(cad, body.file_version, body.source_sha256)
    if document_cache_key(cad) != source_key:
        raise HTTPException(409, "El CAD ha cambiado durante la captura.")
    image = session.get(StoredFile, body.image_id)
    if not image or image.content_type != "image/png" or image.source != "upload":
        raise HTTPException(422, "La portada debe ser una imagen PNG.")
    identity = job_id("face-colors", part_id)
    job = session.get(EvidenceJob, identity) or EvidenceJob(
        id=identity, kind="face-colors", part_id=part_id
    )
    images = dict(job.payload.get("images", {})) if job.cache_key == colors.key else {}
    images[str(body.feature_id or "part")] = str(image.id)
    job.file_id, job.cache_key, job.state = cad.id, colors.key, "ready"
    job.payload = {
        "source_key": source_key,
        "source_sha256": body.source_sha256,
        "geometry_key": body.geometry_key,
        "images": images,
    }
    session.add(job)
    # Bind pre-colour annotations to a version only after the renderer has verified
    # their bytes and topology. Re-read under lock in case a user just edited one.
    for link in session.exec(
        select(FeaturePartLink)
        .where(FeaturePartLink.part_id == part_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ):
        selection = link.cover_3d or {}
        if (
            selection.get("faces")
            and selection.get("file_id") == str(cad.id)
            and selection.get("source_sha256") == body.source_sha256
            and selection.get("geometry_key") == body.geometry_key
            and not selection.get("source_key")
        ):
            link.cover_3d = {
                **selection,
                "source_key": source_key,
                "primary_at_selection": True,
            }
            session.add(link)
    if not session.get(PartDocument, (part_id, image.id)):
        session.add(PartDocument(part_id=part_id, file_id=image.id, kind="derived"))
    session.commit()
    return FilePublic.model_validate(image)


# The graph loads every result at once; past this many nodes it says so and stops.
GRAPH_LIMIT = 500
NodeKind = Literal["part", "feature", "family", "customer"]
GroupKind = Literal["family", "customer"]


class GraphNode(BaseModel):
    id: str
    kind: NodeKind
    ref_id: uuid.UUID
    label: str
    # Pieces only: their optional name and the saved CAD capture, never a new capture.
    name: str | None = None
    image: FilePublic | None = None
    deferred_cover_part_id: uuid.UUID | None = None


class GraphLink(BaseModel):
    source: str
    target: str
    kind: Literal["feature", "family", "customer"]


class CatalogGraph(BaseModel):
    nodes: list[GraphNode]
    links: list[GraphLink]
    total: int
    truncated: bool


@router.get("/catalog/graph", response_model=CatalogGraph)
def read_catalog_graph(
    session: SessionDep,
    _current_user: CurrentUser,
    q: str = "",
    kind: Literal["all", "part", "feature"] = "all",
    part_id: uuid.UUID | None = None,
    feature_id: uuid.UUID | None = None,
    family_id: uuid.UUID | None = None,
    customer_id: uuid.UUID | None = None,
    material_id: uuid.UUID | None = None,
    limit: int = Query(default=GRAPH_LIMIT, ge=1, le=GRAPH_LIMIT),
    defer_covers: bool = False,
) -> CatalogGraph:
    """What the list shows with the same search and filters, as nodes and links.

    Every result at once, without pages. Families and customers of the shown pieces come
    as nodes too. Past `limit` nodes the answer is cut and says so with the real total,
    so that a part is never presented as the whole.
    """
    term, needle = catalog_term(session, q.strip())
    piece = crud.part_conditions(
        part_id=part_id,
        family_id=family_id,
        customer_id=customer_id,
        material_id=material_id,
    )
    parts = (
        list(
            session.exec(
                select(Part)
                .where(
                    *catalog_part_filters(
                        needle, piece, feature_id, exact=term == "part"
                    )
                )
                .order_by(Part.code, col(Part.id))
            ).all()
        )
        if kind != "feature" and term != "cota"
        else []
    )
    features = (
        list(
            session.exec(
                select(Feature)
                .where(
                    *crud.feature_conditions(
                        name_contains=needle or None,
                        material_id=material_id,
                        part_id=part_id,
                        family_id=family_id,
                        customer_id=customer_id,
                        feature_id=feature_id,
                    )
                )
                .order_by(Feature.name, col(Feature.id))
            ).all()
        )
        if include_catalog_features(
            kind, term, needle, feature_id, customer_id, material_id
        )
        else []
    )
    candidates: list[tuple[NodeKind, Any]] = [
        *(("part", part) for part in parts),
        *(("feature", feature) for feature in features),
    ]
    seen: set[str] = set()
    groups: tuple[GroupKind, ...] = ("family", "customer")
    for relation in groups:
        for part in parts:
            value = getattr(part, relation)
            if value is not None and f"{relation}:{value.id}" not in seen:
                seen.add(f"{relation}:{value.id}")
                candidates.append((relation, value))
    shown = candidates[:limit]
    shown_parts = [item.id for group, item in shown if group == "part"]
    saved_covers = (
        set(
            session.exec(
                select(EvidenceJob.part_id)
                .where(
                    col(EvidenceJob.part_id).in_(shown_parts),
                    col(EvidenceJob.kind).in_(("part-cover", "face-colors")),
                    EvidenceJob.state == "ready",
                )
                .distinct()
            ).all()
        )
        if defer_covers and shown_parts
        else set()
    )
    nodes: list[GraphNode] = []
    for group, item in shown:
        if group == "part":
            image = None
            if not defer_covers:
                cover = part_cover_metadata(session, item.id, report_error=False)
                colored = (
                    cover.face_colors.images.get("part") if cover.face_colors else None
                )
                image = colored or cover.image
            nodes.append(
                GraphNode(
                    id=f"part:{item.id}",
                    kind="part",
                    ref_id=item.id,
                    label=item.code,
                    name=item.name,
                    image=image,
                    deferred_cover_part_id=item.id if item.id in saved_covers else None,
                )
            )
        else:
            nodes.append(
                GraphNode(
                    id=f"{group}:{item.id}",
                    kind=group,
                    ref_id=item.id,
                    label=item.name,
                )
            )
    present = {node.id for node in nodes}
    links: list[GraphLink] = []
    shown_features = [item.id for group, item in shown if group == "feature"]
    if shown_parts and shown_features:
        membership = feature_membership()
        for linked_part, linked_feature in session.exec(
            select(membership.c.part_id, membership.c.feature_id)
            .where(
                membership.c.part_id.in_(shown_parts),
                membership.c.feature_id.in_(shown_features),
            )
            .distinct()
        ).all():
            links.append(
                GraphLink(
                    source=f"part:{linked_part}",
                    target=f"feature:{linked_feature}",
                    kind="feature",
                )
            )
    for group, item in shown:
        if group != "part":
            continue
        for relation in groups:
            target = getattr(item, f"{relation}_id")
            if target and f"{relation}:{target}" in present:
                links.append(
                    GraphLink(
                        source=f"part:{item.id}",
                        target=f"{relation}:{target}",
                        kind=relation,
                    )
                )
    links.sort(key=lambda link: (link.source, link.target))
    return CatalogGraph(
        nodes=nodes,
        links=links,
        total=len(candidates),
        truncated=len(candidates) > len(shown),
    )


class DrawingCard(BaseModel):
    file: FilePublic
    name: str
    primary: bool
    part: PartPublic
    # From «Organizar por componentes», when the drawing is assigned there.
    component: str | None = None
    revision: str | None = None


class DrawingsPublic(BaseModel):
    data: list[DrawingCard]
    count: int


def component_of(part: Part, path: str | None) -> tuple[str | None, str | None]:
    """Component name and revision assigned to this drawing, if any."""
    for component in part.components or []:
        for assigned in component.get("files", []):
            if path and f"{part.folder_path}/{assigned.get('path')}" == path:
                return component.get("name") or None, assigned.get("revision") or None
    return None, None


@router.get("/catalog/drawings", response_model=DrawingsPublic)
def read_catalog_drawings(
    session: SessionDep,
    _current_user: CurrentUser,
    q: str = "",
    part_id: uuid.UUID | None = None,
    feature_id: uuid.UUID | None = None,
    family_id: uuid.UUID | None = None,
    customer_id: uuid.UUID | None = None,
    material_id: uuid.UUID | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=40, ge=1, le=100),
) -> DrawingsPublic:
    """Every drawing of the loaded pieces, not only the principal one.

    The drawings of a piece are the ones its page shows (`read_files`): its managed file
    list or, for pieces without one, its references and the files attached to features.
    Pieces follow the catalogue's piece criterion (piece, family, customer and feature);
    the text matches the file name or the piece's code or name.
    """
    piece = crud.part_conditions(
        part_id=part_id,
        family_id=family_id,
        customer_id=customer_id,
        material_id=material_id,
    )
    parts = session.exec(
        select(Part)
        .where(*catalog_part_filters("", piece, feature_id))
        .order_by(col(Part.code), col(Part.id))
    ).all()
    needle = " ".join(q.split()).casefold()
    cards: list[DrawingCard] = []
    for part in parts:
        seen: set[uuid.UUID] = set()
        drawings = [
            item for item in read_files(session, part) if item.kind == "drawing"
        ]
        # The principal first, then the page's order.
        for item in sorted(drawings, key=lambda item: not item.primary):
            if item.file.id in seen:
                continue
            seen.add(item.file.id)
            texts = (item.file.filename, item.name, part.code, part.name or "")
            if needle and not any(needle in text.casefold() for text in texts):
                continue
            component, revision = component_of(part, item.path)
            cards.append(
                DrawingCard(
                    file=item.file,
                    name=item.name,
                    primary=item.primary,
                    part=PartPublic.model_validate(part),
                    component=component,
                    revision=revision,
                )
            )
    return DrawingsPublic(data=cards[skip : skip + limit], count=len(cards))
