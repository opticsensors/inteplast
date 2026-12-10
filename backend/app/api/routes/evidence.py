import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from sqlmodel import col, select

from app import icp_checks, measurement_imports
from app.api.deps import CurrentUser, SessionDep
from app.api.routes.parts import get_part_or_404
from app.component_models import ComponentDefinition, qualified, split_code
from app.evidence import (
    drawing_key,
    drawing_mark_status,
    drawing_project_versions,
    drawing_projects_of,
    job_id,
    project_versions,
    queue,
    study_key,
)
from app.file_sources import SourceError, document_check
from app.knowledge_models import (
    CharacteristicAssignment,
    CharacteristicPublic,
    DrawingLocation,
    DrawingMarkStatus,
    DrawingPublic,
    EvidenceDocument,
    EvidenceJob,
    FeatureCharacteristicLink,
    FeatureEvidencePublic,
    JobPublic,
    LocationPublic,
    LocationReview,
    MetrologyCatalog,
    MetrologyFilters,
    PartCharacteristic,
    PartDocument,
    PartEvidencePublic,
    PendingCharacteristic,
)
from app.metrology import catalog, filters, part_features
from app.models import (
    Feature,
    FeatureAsset,
    FeaturePartLink,
    Message,
    Part,
    PartCorrectionText,
    PartPublic,
    StoredFile,
    get_datetime_utc,
)
from app.pilot import is_pilot

router = APIRouter(prefix="/evidence", tags=["evidence"])


@router.get("/metrology/filters", response_model=MetrologyFilters)
def read_metrology_filters(
    session: SessionDep, _current_user: CurrentUser
) -> MetrologyFilters:
    return filters(session)


@router.get("/metrology", response_model=MetrologyCatalog)
def read_metrology(
    session: SessionDep,
    _current_user: CurrentUser,
    q: str = "",
    feature_id: uuid.UUID | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=24, ge=1, le=100),
) -> MetrologyCatalog:
    return catalog(session, q, feature_id, skip, limit)


def public_job(job: EvidenceJob | None, *, include_payload: bool = True) -> JobPublic:
    if not job:
        return JobPublic(state="empty")
    return JobPublic(
        state=job.state,
        message=job.message,
        updated_at=job.updated_at,
        payload=job.payload if include_payload and job.state == "ready" else {},
    )


def characteristic_public(
    item: PartCharacteristic, role: str | None = None
) -> CharacteristicPublic:
    return CharacteristicPublic.model_validate(item, from_attributes=True).model_copy(
        update={"role": role}
    )


@router.get("/parts/{part_id}", response_model=PartEvidencePublic)
def read_part_evidence(
    session: SessionDep,
    _current_user: CurrentUser,
    part_id: uuid.UUID,
    revision: str | None = None,
    snapshot_id: uuid.UUID | None = None,
    cota: str | None = None,
) -> Any:
    part = get_part_or_404(session, part_id)
    from app.part_setup import reference_choices, references

    drawing = references(session, part_id).get("drawing")
    study, revisions = measurement_imports.study(
        session, part, revision, snapshot_id, cota
    )
    texts = select(PartCorrectionText).where(
        PartCorrectionText.part_id == part_id,
        PartCorrectionText.revision == study.payload.get("measurement_revision"),
    )
    if cota:
        entry_ids = [
            entry["id"]
            for entry in study.payload.get("catalog", {}).get("entries", [])
            if cota == entry["id"] or cota in entry["numbers"]
        ]
        texts = texts.where(col(PartCorrectionText.cota).in_([cota, *entry_ids]))
    from app.knowledge_models import PartFile

    ids = (
        select(FeatureAsset.file_id)
        .where(FeatureAsset.part_id == part_id)
        .union(
            select(PartFile.file_id).where(PartFile.part_id == part_id, PartFile.kind == "drawing"),
            select(PartDocument.file_id).where(
                PartDocument.part_id == part_id, PartDocument.kind != "derived"
            )
        )
    )
    documents = session.exec(
        select(StoredFile)
        .where(col(StoredFile.id).in_(ids))
        .order_by(StoredFile.filename)
    ).all()
    return PartEvidencePublic(
        correction_texts=list(session.exec(texts).all()),
        components=[ComponentDefinition.model_validate(c) for c in part.components],
        part=PartPublic.model_validate(part),
        features=part_features(session, [part_id])[part_id],
        documents=[
            EvidenceDocument.model_validate(d, update={"relative_path": d.source_path})
            for d in documents
        ],
        characteristics=[
            characteristic_public(c)
            for c in session.exec(
                select(PartCharacteristic)
                .where(PartCharacteristic.part_id == part_id)
                .order_by(PartCharacteristic.code)
            ).all()
        ],
        study=study,
        measurement_revisions=revisions,
        drawing_file_id=drawing.id if drawing else None,
        drawing_reference_set="drawing" in reference_choices(session, part_id),
        refresh_job=public_job(
            session.get(EvidenceJob, job_id("study", part_id)),
            include_payload=cota is None,
        ),
        import_available=is_pilot(part),
    )


@router.post("/parts/{part_id}/import", response_model=JobPublic)
def import_part_evidence(
    session: SessionDep, current_user: CurrentUser, part_id: uuid.UUID
) -> Any:
    part = get_part_or_404(session, part_id)
    if not is_pilot(part):
        raise HTTPException(
            status_code=422,
            detail="Esta pieza todavía no tiene un adaptador de mediciones configurado.",
        )
    try:
        key = study_key(part)
    except SourceError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)
    return public_job(
        queue(session, "study", part_id, key, source_user=current_user.id)
    )


@router.get(
    "/features/{feature_id}/parts/{part_id}", response_model=FeatureEvidencePublic
)
def read_feature_evidence(
    session: SessionDep,
    _current_user: CurrentUser,
    feature_id: uuid.UUID,
    part_id: uuid.UUID,
) -> Any:
    if session.get(Feature, feature_id) is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    get_part_or_404(session, part_id)
    rows = session.exec(
        select(PartCharacteristic, FeatureCharacteristicLink.role)
        .join(FeatureCharacteristicLink)
        .where(
            FeatureCharacteristicLink.feature_id == feature_id,
            PartCharacteristic.part_id == part_id,
        )
        .order_by(PartCharacteristic.code)
    ).all()
    job = session.get(EvidenceJob, job_id("study", part_id))
    codes = {qualified(c.code, c.component) for c, _ in rows}
    return FeatureEvidencePublic(
        characteristics=[characteristic_public(c, role) for c, role in rows],
        pending=[
            p.code
            for p in session.exec(
                select(PendingCharacteristic).where(
                    PendingCharacteristic.feature_id == feature_id
                )
            )
        ],
        cases=[
            c
            for c in (
                job.payload.get("cases", {}) if job and job.state == "ready" else {}
            )
            if c in codes
        ],
    )


@router.put(
    "/features/{feature_id}/parts/{part_id}/characteristics",
    response_model=CharacteristicPublic,
)
def assign_characteristic(
    session: SessionDep,
    _current_user: CurrentUser,
    feature_id: uuid.UUID,
    part_id: uuid.UUID,
    body: CharacteristicAssignment,
) -> Any:
    part = get_part_or_404(session, part_id)
    component, number = split_code(body.code)
    if part.components and component not in {c["key"] for c in part.components}:
        raise HTTPException(422, "Selecciona el componente de la cota.")
    if component and not part.components:
        raise HTTPException(422, "Configura primero los componentes de la pieza.")
    # Two features may concurrently select the same previously unseen cota.
    session.exec(select(Part).where(Part.id == part_id).with_for_update()).one()
    if session.get(Feature, feature_id) is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    # Lock the feature to serialize an assignment with unlink/edit operations.
    session.exec(
        select(Feature).where(Feature.id == feature_id).with_for_update()
    ).one()
    characteristic = session.exec(
        select(PartCharacteristic).where(
            PartCharacteristic.part_id == part_id,
            PartCharacteristic.code == number,
            PartCharacteristic.component == component,
            PartCharacteristic.revision == body.revision,
        )
    ).first()
    if characteristic is None:
        characteristic = PartCharacteristic(
            part_id=part_id, code=number, component=component, revision=body.revision
        )
        session.add(characteristic)
        session.flush()
    link = session.get(FeatureCharacteristicLink, (feature_id, characteristic.id))
    if link is None:
        link = FeatureCharacteristicLink(
            feature_id=feature_id, characteristic_id=characteristic.id
        )
    link.role = body.role
    session.add(link)
    if session.get(FeaturePartLink, (feature_id, part_id)) is None:
        session.add(FeaturePartLink(feature_id=feature_id, part_id=part_id))
    pending = session.get(PendingCharacteristic, (feature_id, body.code))
    if pending:
        session.delete(pending)
    session.commit()
    return characteristic_public(characteristic, body.role)


@router.delete(
    "/features/{feature_id}/characteristics/{characteristic_id}", response_model=Message
)
def unassign_characteristic(
    session: SessionDep,
    _current_user: CurrentUser,
    feature_id: uuid.UUID,
    characteristic_id: uuid.UUID,
) -> Any:
    link = session.get(FeatureCharacteristicLink, (feature_id, characteristic_id))
    if not link:
        raise HTTPException(status_code=404, detail="Association not found")
    session.delete(link)
    session.commit()
    return Message(message="Cota desvinculada")


def drawing_document(session: SessionDep, file_id: uuid.UUID) -> StoredFile:
    document = session.get(StoredFile, file_id)
    if not document:
        raise HTTPException(status_code=404, detail="File not found")
    if not document.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=422, detail="Selecciona un plano PDF")
    document_check(document)
    return document


def attach_reviews(
    payload: dict[str, Any], reviews: list[LocationPublic]
) -> list[LocationPublic]:
    """Associate reviews only when the geometry gives an unambiguous one-to-one match.

    Exact IDs take priority. A newer review on that ID supersedes its unique predecessor;
    ambiguous or unmatched reviews keep their saved position and remain searchable. This
    changes only the response, never the stored reviews.
    """
    candidates = payload.get("balloons", []) + payload.get("words", [])
    ids = {c["id"] for c in candidates}
    exact = {r.candidate_id for r in reviews if r.candidate_id in ids}

    def centre(box: list[float]) -> tuple[float, float]:
        return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)

    matches: dict[uuid.UUID, list[str]] = {}
    claims: dict[str, int] = {}
    for review in reviews:
        if review.candidate_id in ids:
            continue
        x, y = centre(review.box)
        matches[review.id] = [
            c["id"]
            for c in payload.get("balloons", [])
            if c["page"] == review.page
            for cx, cy in [centre(c["box"])]
            if abs(cx - x) <= (c["box"][2] - c["box"][0]) / 2
            and abs(cy - y) <= (c["box"][3] - c["box"][1]) / 2
        ]
        for candidate_id in matches[review.id]:
            claims[candidate_id] = claims.get(candidate_id, 0) + 1
    attached = []
    for review in reviews:
        near = matches.get(review.id, [])
        if len(near) == 1 and claims[near[0]] == 1:
            if near[0] in exact:
                continue  # explicitly reviewed again on the current index
            review = review.model_copy(update={"candidate_id": near[0]})
        attached.append(review)
    return attached


def saved_drawing(
    document: StoredFile, job: EvidenceJob | None
) -> tuple[EvidenceJob | None, dict[str, Any] | None]:
    if job is None and not icp_checks.check_directory(document.id).is_dir():
        return None, None
    versions = drawing_project_versions(document)
    if job and job.cache_key != drawing_key(document, versions):
        job = None
    return job, icp_checks.cached(document, versions)


def drawing_search_result(document: StoredFile, job: EvidenceJob | None) -> JobPublic:
    current, check = saved_drawing(document, job)
    public = public_job(current)
    if current and public.state != "ready" and current.payload.get("_vector_index"):
        public.payload = current.payload["_vector_index"]
    elif public.state != "ready" and check and check.get("search"):
        if public.state not in {"queued", "processing"}:
            return JobPublic(state="ready", payload=check["search"])
        public.payload = check["search"]
    elif job and current is None:
        public.message = (
            "El plano o su lector han cambiado: prepara de nuevo la búsqueda."
        )
    return public


@router.get("/drawings/{file_id}", response_model=DrawingPublic)
def read_drawing_index(
    session: SessionDep, _current_user: CurrentUser, file_id: uuid.UUID
) -> Any:
    document = drawing_document(session, file_id)
    job = session.get(EvidenceJob, job_id("drawing", file_id))
    public = drawing_search_result(document, job)
    sha = public.payload.get("signature", {}).get("sha256")
    reviews = (
        session.exec(
            select(DrawingLocation).where(
                DrawingLocation.file_id == file_id, DrawingLocation.sha256 == sha
            )
        ).all()
        if sha
        else []
    )
    return DrawingPublic(
        **public.model_dump(),
        reviews=attach_reviews(
            public.payload,
            [LocationPublic.model_validate(r, from_attributes=True) for r in reviews],
        ),
    )


@router.post("/drawings/{file_id}/index", response_model=JobPublic)
def index_drawing(
    session: SessionDep,
    current_user: CurrentUser,
    file_id: uuid.UUID,
    full_ocr: bool = False,
) -> Any:
    document = drawing_document(session, file_id)
    items = drawing_projects_of(document)
    key = drawing_key(document, project_versions(items))
    job = session.get(EvidenceJob, job_id("drawing", file_id))
    if (
        job
        and job.cache_key == key
        and (
            job.state in {"queued", "processing"}
            or (
                job.state == "ready"
                and (
                    not full_ocr
                    or job.payload.get("signature", {}).get("search_mode")
                    != "vector_numbers"
                )
            )
        )
    ):
        return public_job(job)
    if items:
        try:
            state, check = icp_checks.prepare(document, items)
        except icp_checks.VerificationError:
            check = None
        else:
            if state == "busy":
                raise HTTPException(
                    429,
                    "La verificación del ICP está ocupada. Vuelve a intentarlo.",
                    headers={"Retry-After": "3"},
                )
        if check and check.get("search"):
            return JobPublic(state="ready", payload=check["search"])
    return public_job(
        queue(
            session,
            "drawing",
            file_id,
            key,
            source_user=current_user.id,
            full_ocr=full_ocr,
        )
    )


@router.post(
    "/drawings/{file_id}/marks",
    response_model=DrawingMarkStatus,
    include_in_schema=False,
)
@router.get("/drawings/{file_id}/marks", response_model=DrawingMarkStatus)
def read_drawing_marks(
    session: SessionDep, _current_user: CurrentUser, file_id: uuid.UUID
) -> DrawingMarkStatus:
    """Read the saved result for the current PDF and projects."""
    document = drawing_document(session, file_id)
    job, check = saved_drawing(
        document, session.get(EvidenceJob, job_id("drawing", file_id))
    )
    if check and check.get("verified"):
        return "verified_icp"
    if job is None or job.state == "empty":
        return "not_analyzed"
    return drawing_mark_status(job)


@router.put("/drawings/{file_id}/review", response_model=LocationPublic)
def review_drawing_location(
    session: SessionDep,
    current_user: CurrentUser,
    file_id: uuid.UUID,
    body: LocationReview,
) -> Any:
    document = drawing_document(session, file_id)
    # A verified ICP can be reviewed before there is any OCR job to lock.
    session.refresh(document, with_for_update=True)
    job = session.exec(
        select(EvidenceJob)
        .where(EvidenceJob.id == job_id("drawing", file_id))
        .with_for_update()
    ).first()
    result = drawing_search_result(document, job)
    if result.payload.get("signature", {}).get("sha256") != body.sha256:
        raise HTTPException(
            status_code=409,
            detail="El plano ha cambiado. Recarga su índice antes de revisar.",
        )
    candidate = next(
        (
            c
            for c in result.payload.get("balloons", [])
            + result.payload.get("words", [])
            if c["id"] == body.candidate_id
        ),
        None,
    )
    if not candidate:
        raise HTTPException(
            status_code=422, detail="Ubicación no encontrada en este plano"
        )
    review = session.exec(
        select(DrawingLocation).where(
            DrawingLocation.file_id == file_id,
            DrawingLocation.sha256 == body.sha256,
            DrawingLocation.candidate_id == body.candidate_id,
        )
    ).first()
    if review is None:
        review = DrawingLocation(
            file_id=file_id,
            sha256=body.sha256,
            candidate_id=body.candidate_id,
            label=body.label,
            page=candidate["page"],
            box=candidate["box"],
        )
    review.label, review.reviewed_by, review.reviewed_at = (
        body.label,
        current_user.id,
        get_datetime_utc(),
    )
    session.add(review)
    session.commit()
    session.refresh(review)
    return LocationPublic.model_validate(review, from_attributes=True)
