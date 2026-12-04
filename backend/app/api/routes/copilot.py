import json
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.api.deps import get_current_active_superuser
from app.assistant.config import get_settings
from app.assistant.knowledge import GLOSSARY
from app.assistant.schemas import Source, StrictModel
from app.assistant.tools import (
    FeatureRead,
    KnowledgeSearch,
    KnowledgeTools,
    PartRead,
    Search,
    definitions,
)
from app.copilot_auth import READ_SCOPE, copilot_user, tenant_id
from app.core.config import settings
from app.models import User

router = APIRouter(prefix="/copilot", tags=["copilot"])
Reader = Annotated[User, Depends(copilot_user)]


class Reading(BaseModel):
    datos: str
    fuentes: list[Source]


def reading(name: str, args: StrictModel, user: User) -> Reading:
    # Copilot orchestrates the reads; search the processed text without a second model.
    tools = KnowledgeTools(
        user.id, get_settings().model_copy(update={"semantic_enabled": False})
    )
    result = tools.run(name, args.model_dump(mode="json", exclude_none=True))
    if name == "search_knowledge":
        result["glosario"] = GLOSSARY
    return Reading(
        datos=json.dumps(result, ensure_ascii=False, separators=(",", ":")),
        fuentes=[
            Source(label=s.label, url=settings.FRONTEND_HOST.rstrip("/") + s.url)
            for s in tools.sources.values()
        ],
    )


@router.get("/search_catalog")
def search_catalog(args: Annotated[Search, Query()], user: Reader) -> Reading:
    return reading("search_catalog", args, user)


@router.get("/read_feature")
def read_feature(args: Annotated[FeatureRead, Query()], user: Reader) -> Reading:
    return reading("read_feature", args, user)


@router.get("/read_part")
def read_part(args: Annotated[PartRead, Query()], user: Reader) -> Reading:
    return reading("read_part", args, user)


@router.get("/search_knowledge")
def search_knowledge(
    args: Annotated[KnowledgeSearch, Query()], user: Reader
) -> Reading:
    return reading("search_knowledge", args, user)


class ConnectorConfiguration(BaseModel):
    missing: list[str]
    client_id: str | None = None
    scope: str | None = None
    specification: dict[str, Any] | None = None


@router.get("/configuration", dependencies=[Depends(get_current_active_superuser)])
def connector_configuration() -> ConnectorConfiguration:
    """Public configuration for the administrator to import into Copilot Studio."""
    tenant = tenant_id()
    audience = settings.COPILOT_API_CLIENT_ID
    client = settings.COPILOT_CONNECTOR_CLIENT_ID
    origin = settings.COPILOT_API_ORIGIN
    missing = [
        key
        for key, value in {
            "MICROSOFT_TENANT_ID": tenant,
            "COPILOT_API_CLIENT_ID": audience,
            "COPILOT_CONNECTOR_CLIENT_ID": client,
            "COPILOT_API_ORIGIN": origin,
        }.items()
        if not value
    ]
    if missing:
        return ConnectorConfiguration(missing=missing)
    scope = f"api://{audience}/{READ_SCOPE}"
    authority = f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0"
    paths = {}
    for tool in definitions():
        function = tool["function"]
        params = function["parameters"]
        name = function["name"]
        paths[f"/{name}"] = {
            "get": {
                "operationId": name,
                "summary": {
                    "search_catalog": "Buscar piezas, features y cotas",
                    "read_feature": "Consultar un feature y sus piezas vinculadas",
                    "read_part": "Consultar una pieza, sus mediciones y sus correcciones",
                    "search_knowledge": "Consultar el glosario, las advertencias y las lecciones",
                }[name],
                "description": function["description"],
                "parameters": [
                    {
                        "in": "query",
                        "name": field,
                        "required": field in params["required"],
                        **{k: v for k, v in schema.items() if v is not None},
                    }
                    for field, schema in params["properties"].items()
                ],
                "responses": {
                    "200": {
                        "description": "Datos procesados y enlaces a las fichas.",
                        "schema": {"$ref": "#/definitions/Lectura"},
                    }
                },
            }
        }
    spec = {
        "swagger": "2.0",
        "info": {"title": "Consultas INTEPLAST", "version": "2.0"},
        "host": urlsplit(str(origin)).netloc,
        "basePath": settings.API_V1_STR + router.prefix,
        "schemes": ["https"],
        "produces": ["application/json"],
        "securityDefinitions": {
            "Entra": {
                "type": "oauth2",
                "flow": "accessCode",
                "authorizationUrl": authority + "/authorize",
                "tokenUrl": authority + "/token",
                "scopes": {scope: "Consultar el catálogo de INTEPLAST"},
            }
        },
        "security": [{"Entra": [scope]}],
        "paths": paths,
        "definitions": {
            "Lectura": {
                "type": "object",
                "properties": {
                    "datos": {
                        "type": "string",
                        "description": "Resultado JSON con los datos, su alcance y la paginación cuando corresponda.",
                    },
                    "fuentes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "label": {"type": "string"},
                                "url": {"type": "string"},
                            },
                        },
                    },
                },
            }
        },
    }
    return ConnectorConfiguration(
        missing=[], client_id=str(client), scope=scope, specification=spec
    )
