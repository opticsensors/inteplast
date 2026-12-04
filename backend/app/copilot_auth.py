"""Delegated Entra access to the read-only Copilot connector."""

from functools import lru_cache
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import col, select

from app.api.deps import SessionDep
from app.core.config import settings
from app.microsoft_models import MicrosoftAccount
from app.models import User

READ_SCOPE = "Catalog.Read"


def tenant_id() -> str | None:
    try:
        return str(UUID(settings.MICROSOFT_TENANT_ID or ""))
    except ValueError:
        return None


@lru_cache(maxsize=4)
def signing_keys(tenant: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(
        f"https://login.microsoftonline.com/{tenant}/discovery/v2.0/keys", timeout=5
    )


def copilot_user(
    session: SessionDep,
    response: Response,
    bearer: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
) -> User:
    unauthorized = HTTPException(
        401,
        "Se requiere un token de acceso de Microsoft Entra.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not bearer:
        raise unauthorized
    tenant = tenant_id()
    if (
        not tenant
        or not settings.COPILOT_API_CLIENT_ID
        or not settings.COPILOT_CONNECTOR_CLIENT_ID
    ):
        raise HTTPException(503, "Falta configurar la conexión de Copilot Studio.")
    try:
        token = bearer.credentials
        kid = jwt.get_unverified_header(token).get("kid")
        if not isinstance(kid, str) or not kid:
            raise jwt.InvalidTokenError("Missing signing key identifier")
        key = signing_keys(tenant).get_signing_key(kid)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            issuer=f"https://login.microsoftonline.com/{tenant}/v2.0",
            audience=str(settings.COPILOT_API_CLIENT_ID),
            options={
                "require": ["exp", "nbf", "iat", "tid", "oid", "ver"],
                "strict_aud": True,
            },
        )
        if claims["ver"] != "2.0" or claims["tid"] != tenant:
            raise jwt.InvalidTokenError("Invalid tenant or token version")
        oid = str(UUID(str(claims["oid"])))
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "No se pudieron consultar las claves de Microsoft.")
    except (jwt.PyJWTError, ValueError):
        raise unauthorized
    scope = claims.get("scp")
    if (
        claims.get("azp") != str(settings.COPILOT_CONNECTOR_CLIENT_ID)
        or not isinstance(scope, str)
        or READ_SCOPE not in scope.split()
    ):
        raise HTTPException(403, "El conector carece del permiso de lectura delegado.")
    user = session.exec(
        select(User)
        .join(MicrosoftAccount, col(MicrosoftAccount.user_id) == User.id)
        .where(MicrosoftAccount.tenant_id == tenant, MicrosoftAccount.object_id == oid)
    ).first()
    if not user or not user.is_active:
        raise HTTPException(
            403,
            "Esta cuenta de Microsoft debe estar vinculada a un usuario activo de INTEPLAST.",
        )
    response.headers["Cache-Control"] = "private, no-store"
    return user
