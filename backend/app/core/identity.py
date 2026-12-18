from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError, PyJWKClient

from app.core.config import settings

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Identity:
    """Verified identity from exactly one configured OIDC realm."""

    subject: str
    issuer: str
    realm: str


@lru_cache(maxsize=2)
def _jwks_client(url: str) -> PyJWKClient:
    # PyJWT caches signing keys; URLs are trusted deployment configuration,
    # never values supplied by a token or request.
    return PyJWKClient(url, cache_jwk_set=True, lifespan=300)


def _verify_realm_token(token: str, realm: str) -> Identity:
    if realm == "patient":
        issuer = settings.patient_oidc_issuer
        audience = settings.patient_oidc_audience
        jwks_url = settings.patient_oidc_jwks_url
    elif realm == "workforce":
        issuer = settings.workforce_oidc_issuer
        audience = settings.workforce_oidc_audience
        jwks_url = settings.workforce_oidc_jwks_url
    else:
        raise ValueError("Unsupported identity realm")

    if not issuer or not audience or not jwks_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{realm.title()} identity provider is not configured",
        )

    try:
        signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject.strip():
            raise InvalidTokenError("Missing subject")
        return Identity(subject=subject, issuer=issuer, realm=realm)
    except (InvalidTokenError, jwt.PyJWKClientError, jwt.PyJWKSetError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _require_realm(realm: str):
    def dependency(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    ) -> Identity:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Bearer authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return _verify_realm_token(credentials.credentials, realm)

    return dependency


require_patient_identity = _require_realm("patient")
require_workforce_identity = _require_realm("workforce")
