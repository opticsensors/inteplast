import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from pydantic import HttpUrl
from sqlmodel import Session

from app.core.config import settings
from app.knowledge_models import FeatureCharacteristicLink, PartCharacteristic
from app.microsoft_models import MicrosoftAccount
from tests.utils.feature import create_random_feature, create_random_part
from tests.utils.user import create_random_user

API = f"{settings.API_V1_STR}/copilot"


@pytest.fixture
def connection(db: Session, monkeypatch: pytest.MonkeyPatch) -> Any:
    tenant, audience, connector = (uuid.uuid4() for _ in range(3))
    monkeypatch.setattr(settings, "MICROSOFT_TENANT_ID", str(tenant))
    monkeypatch.setattr(settings, "COPILOT_API_CLIENT_ID", audience)
    monkeypatch.setattr(settings, "COPILOT_CONNECTOR_CLIENT_ID", connector)
    monkeypatch.setattr(
        settings, "COPILOT_API_ORIGIN", HttpUrl("https://inteplast.example.org")
    )
    user = create_random_user(db)
    oid = str(uuid.uuid4())
    db.add(
        MicrosoftAccount(
            user_id=user.id,
            object_id=oid,
            tenant_id=str(tenant),
            username=user.email,
            token_cache="unused",
        )
    )
    db.commit()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwks = {
        "keys": [
            {
                **jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True),
                "kid": "test-key",
                "alg": "RS256",
                "use": "sig",
            }
        ]
    }
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda self: jwks)
    now = datetime.now(timezone.utc)

    def authorize(**changes: Any) -> dict[str, str]:
        claims = {
            "iss": f"https://login.microsoftonline.com/{tenant}/v2.0",
            "tid": str(tenant),
            "azp": str(connector),
            "aud": str(audience),
            "scp": "Catalog.Read",
            "oid": oid,
            "ver": "2.0",
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(minutes=5),
            **changes,
        }
        token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test-key"})
        return {"Authorization": f"Bearer {token}"}

    return authorize, user


def test_one_connection_reads_multiple_parts_and_a_shared_feature(
    client: TestClient,
    db: Session,
    connection: Any,
    superuser_token_headers: dict[str, str],
) -> None:
    authorize, _ = connection
    headers = authorize()
    feature = create_random_feature(db)
    parts = [create_random_part(db), create_random_part(db)]
    for part in parts:
        cota = PartCharacteristic(
            part_id=part.id, code="N170", title="Cota de prueba", revision="06"
        )
        db.add(cota)
        db.flush()
        db.add(
            FeatureCharacteristicLink(feature_id=feature.id, characteristic_id=cota.id)
        )
    db.commit()
    spec_response = client.get(f"{API}/configuration", headers=superuser_token_headers)
    spec = spec_response.json()["specification"]
    assert spec["host"] == "inteplast.example.org"
    assert spec["securityDefinitions"]["Entra"]["flow"] == "accessCode"
    assert all(list(path) == ["get"] for path in spec["paths"].values())
    search = client.get(
        f"{API}/search_catalog", params={"query": feature.name}, headers=headers
    )
    assert search.status_code == 200
    assert str(feature.id) in [
        f["id"] for f in json.loads(search.json()["datos"])["features"]
    ]
    detail = client.get(
        f"{API}/read_feature", params={"feature_id": str(feature.id)}, headers=headers
    )
    assert detail.status_code == 200
    assert {p["code"] for p in json.loads(detail.json()["datos"])["parts"]} == {
        p.code for p in parts
    }
    for part in parts:
        result = client.get(
            f"{API}/read_part",
            params={"part": part.code, "characteristic": "N170"},
            headers=headers,
        )
        assert result.status_code == 200
        data = json.loads(result.json()["datos"])
        assert data["part"] == part.code
        assert data["characteristics"][0]["features"][0]["id"] == str(feature.id)
        assert any(str(part.id) in source["url"] for source in result.json()["fuentes"])
    knowledge = client.get(
        f"{API}/search_knowledge", params={"query": feature.name}, headers=headers
    )
    assert knowledge.status_code == 200
    assert client.get(f"{API}/configuration", headers=headers).status_code == 403
    assert (
        client.put(
            f"{settings.API_V1_STR}/parts/{parts[0].id}",
            json={"name": "other"},
            headers=headers,
        ).status_code
        == 403
    )


def test_catalog_read_delegated_scope(client: TestClient, connection: Any) -> None:
    authorize, _ = connection
    path = f"{API}/search_catalog"
    for scope, expected_status in [("", 403), ("Catalog.Read", 200)]:
        response = client.get(
            path, params={"query": "demo"}, headers=authorize(scp=scope)
        )
        print(
            f"GET {response.request.url.raw_path.decode()}"
            f" | scp={scope!r} | HTTP {response.status_code}"
        )
        assert response.status_code == expected_status
        if expected_status == 403:
            print(response.text)
            assert response.json() == {
                "detail": "El conector carece del permiso de lectura delegado."
            }


def test_connector_enforces_identity_and_read_permission(
    client: TestClient,
    db: Session,
    connection: Any,
    normal_user_token_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authorize, user = connection
    url = f"{API}/search_catalog"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=normal_user_token_headers).status_code == 401
    for changes, status in [
        ({"iss": "https://example.org"}, 401),
        ({"tid": str(uuid.uuid4())}, 401),
        ({"aud": "https://graph.microsoft.com"}, 401),
        ({"exp": 1}, 401),
        ({"scp": "", "roles": ["Catalog.Read"]}, 403),
        ({"azp": str(uuid.uuid4())}, 403),
        ({"oid": str(uuid.uuid4())}, 403),
    ]:
        assert client.get(url, headers=authorize(**changes)).status_code == status
    user.is_active = False
    db.add(user)
    db.commit()
    assert client.get(url, headers=authorize()).status_code == 403
    other_user = create_random_user(db)
    other_oid = str(uuid.uuid4())
    db.add(
        MicrosoftAccount(
            user_id=other_user.id,
            object_id=other_oid,
            tenant_id=str(settings.MICROSOFT_TENANT_ID),
            username=other_user.email,
            token_cache="unused",
        )
    )
    db.commit()
    assert client.get(url, headers=authorize(oid=other_oid)).status_code == 200
    monkeypatch.setattr(settings, "COPILOT_API_CLIENT_ID", None)
    assert client.get(url, headers=authorize()).status_code == 503
    assert (
        client.get(
            f"{API}/configuration", headers=normal_user_token_headers
        ).status_code
        == 403
    )
