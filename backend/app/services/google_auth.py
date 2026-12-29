"""Secure Google ID token (OIDC) verification using PyJWT + Google JWKS."""

import json
import time
import urllib.request

import jwt
from jwt.algorithms import RSAAlgorithm

GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")

_jwks_cache: dict = {"keys": None, "fetched_at": 0.0}
_JWKS_CACHE_TTL_SECONDS = 3600


class GoogleTokenError(ValueError):
    """Raised when a Google ID token cannot be verified safely."""


def _fetch_google_jwks(force_refresh: bool = False) -> dict:
    """Fetch and cache Google's public OAuth2 signing keys (JWKS)."""
    now = time.time()
    if (
        not force_refresh
        and _jwks_cache["keys"] is not None
        and (now - _jwks_cache["fetched_at"]) < _JWKS_CACHE_TTL_SECONDS
    ):
        return _jwks_cache["keys"]

    req = urllib.request.Request(
        GOOGLE_JWKS_URL,
        headers={"User-Agent": "CivicFixAI-Kuppam/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise GoogleTokenError("Unable to reach Google authentication servers to verify token.") from exc

    if not isinstance(data, dict) or not data.get("keys"):
        raise GoogleTokenError("Invalid JWKS response received from Google.")

    _jwks_cache["keys"] = data
    _jwks_cache["fetched_at"] = now
    return data


def _find_jwk_by_kid(jwks: dict, kid: str) -> dict | None:
    for key in jwks.get("keys", []):
        if key.get("kid") == kid and key.get("kty") == "RSA":
            return key
    return None


def verify_google_id_token(id_token: str, expected_client_id: str) -> dict:
    """Verify a Google ID token's signature, issuer, audience, expiry, and email verification."""
    if not expected_client_id:
        raise GoogleTokenError("Google Sign-In is not configured on the server.")
    if not id_token or not isinstance(id_token, str):
        raise GoogleTokenError("Google ID token is required.")

    try:
        header = jwt.get_unverified_header(id_token)
    except jwt.PyJWTError as exc:
        raise GoogleTokenError("Malformed Google ID token header.") from exc

    kid = header.get("kid")
    alg = header.get("alg")
    if alg != "RS256" or not kid:
        raise GoogleTokenError("Unsupported Google ID token algorithm or missing key ID.")

    jwks = _fetch_google_jwks(force_refresh=False)
    jwk = _find_jwk_by_kid(jwks, kid)
    if jwk is None:
        jwks = _fetch_google_jwks(force_refresh=True)
        jwk = _find_jwk_by_kid(jwks, kid)
    if jwk is None:
        raise GoogleTokenError("Signing key for Google ID token was not found.")

    try:
        public_key = RSAAlgorithm.from_jwk(json.dumps(jwk))
        claims = jwt.decode(
            id_token,
            key=public_key,
            algorithms=["RS256"],
            audience=expected_client_id,
            issuer=GOOGLE_ISSUERS,
            options={"require": ["exp", "iat", "sub", "aud", "iss", "email"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise GoogleTokenError("Google Sign-In token has expired. Please try again.") from exc
    except jwt.InvalidAudienceError as exc:
        raise GoogleTokenError("Google Sign-In token audience mismatch.") from exc
    except jwt.InvalidIssuerError as exc:
        raise GoogleTokenError("Google Sign-In token issuer is invalid.") from exc
    except jwt.PyJWTError as exc:
        raise GoogleTokenError("Google ID token verification failed.") from exc

    if claims.get("email_verified") is not True:
        raise GoogleTokenError("Google account email address is not verified.")

    sub = str(claims.get("sub") or "").strip()
    email = str(claims.get("email") or "").strip().lower()
    if not sub or not email:
        raise GoogleTokenError("Google ID token is missing required identity claims.")

    return {
        "sub": sub,
        "email": email,
        "name": str(claims.get("name") or email.split("@")[0]).strip()[:120],
        "email_verified": True,
    }
