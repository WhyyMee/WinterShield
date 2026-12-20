"""Cognito authorization code flow with PKCE and short-lived, host-only HTTPS cookies."""
import base64
import hashlib
import re
import secrets
import time
from urllib.parse import urlencode

import httpx
import jwt
from starlette.responses import RedirectResponse

from .auth import Actor, InvalidToken

COOKIE = "__Host-ws"
FLOW = "__Host-ws-login"


class Coordinator(Actor):
    # Retain the pool sub for immutable audit IDs. Only verified Cognito
    # access-token claims supply the username used to select a duty roster.
    username: str


class Cognito:
    def __init__(self, region, pool, client_id, domain, origin):
        self.issuer = f"https://cognito-idp.{region}.amazonaws.com/{pool}"
        self.keys = jwt.PyJWKClient(self.issuer + "/.well-known/jwks.json", timeout=4)
        self.client_id, self.domain, self.origin = client_id, domain, origin
        self.callback = origin + "/auth/callback"

    def claims(self, token):
        try:
            if not token or len(token) > 4096 or jwt.get_unverified_header(token)["alg"] != "RS256":
                raise InvalidToken()
            public = self.keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, public, algorithms=["RS256"], issuer=self.issuer,
                                options={"require": ["exp", "iat", "iss", "sub", "client_id",
                                                     "token_use", "username", "cognito:groups"],
                                         "verify_aud": False})
            if claims["client_id"] != self.client_id or claims["token_use"] != "access":
                raise InvalidToken()
            if "aud" in claims and claims["aud"] != self.origin:
                raise InvalidToken()
            if "openid" not in claims.get("scope", "").split():
                raise InvalidToken()
            return claims
        except (jwt.PyJWTError, KeyError, TypeError, AttributeError, ValueError) as exc:
            raise InvalidToken() from exc

    def verify(self, token):
        c = self.claims(token)
        groups = c["cognito:groups"]
        if not isinstance(groups, list) or len(groups) != 1:
            raise InvalidToken()
        # This user pool is admin-only, case-sensitive, without aliases. A username
        # is the unique roster identifier. A coordinator's audit ID is the pool sub.
        if groups == ["volunteer"] and re.fullmatch(r"V(0[1-9]|1[0-5])", c["username"]):
            return Actor(role="volunteer", user_id=c["username"])
        if groups == ["coordinator"] and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", c["sub"]):
            return Coordinator(role="coordinator", user_id=c["sub"], username=c["username"])
        raise InvalidToken()

    def login(self):
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        args = dict(client_id=self.client_id, response_type="code", state=state,
                    redirect_uri=self.callback, scope="openid", code_challenge_method="S256",
                    code_challenge=challenge)
        response = RedirectResponse(self.domain + "/oauth2/authorize?" + urlencode(args), 303)
        response.set_cookie(FLOW, state + "." + verifier, secure=True, httponly=True,
                            samesite="lax", max_age=600)
        return response

    async def callback_response(self, request):
        state, _, verifier = request.cookies.get(FLOW, "").partition(".")
        got = request.query_params.get("state", "")
        code = request.query_params.get("code")
        if not code or not verifier or not secrets.compare_digest(state.encode(), got.encode()) or not state:
            raise InvalidToken()
        async with httpx.AsyncClient(timeout=6) as client:
            result = await client.post(self.domain + "/oauth2/token", data=dict(
                grant_type="authorization_code", code=code, client_id=self.client_id,
                redirect_uri=self.callback, code_verifier=verifier))
        if result.status_code != 200:
            raise InvalidToken()
        token = result.json().get("access_token")
        self.verify(token)
        response = RedirectResponse(self.origin + "/", 303)
        response.delete_cookie(FLOW, secure=True, httponly=True)
        response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="lax",
                            max_age=max(1, min(3600, int(self.claims(token)["exp"] - time.time()))))
        return response

    def logout(self):
        args = urlencode(dict(client_id=self.client_id, logout_uri=self.origin + "/"))
        response = RedirectResponse(self.domain + "/logout?" + args, 303)
        for name in [FLOW, COOKIE]:
            response.delete_cookie(name, secure=True, httponly=True)
        return response
