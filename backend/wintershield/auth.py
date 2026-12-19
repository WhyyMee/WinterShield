"""Local tokens are for loopback only. A Cognito verifier must be injected separately."""
import secrets
import time
from typing import Protocol
import jwt
from pydantic import TypeAdapter
from .models import Id,Model,Role


class Actor(Model):
    user_id: Id
    role: Role


class InvalidToken(Exception):
    pass


class Verifier(Protocol):
    def verify(self,token:str)->Actor: ...


class DevTokens:
    def __init__(self):
        self._secret=secrets.token_bytes(48)

    def issue(self,actor,ttl=3600):
        now=int(time.time())
        return jwt.encode({"sub":actor.user_id,"role":actor.role,"aud":"wintershield-local",
            "iss":"wintershield-dev","iat":now,"exp":now+ttl},self._secret,algorithm="HS256")

    def verify(self,token):
        try:
            data=jwt.decode(token,self._secret,algorithms=["HS256"],issuer="wintershield-dev",
                audience="wintershield-local",options={"require":["exp","iat","role","sub","iss","aud"]})
            return Actor(user_id=data["sub"],role=data["role"])
        except (jwt.InvalidTokenError,ValueError,TypeError,KeyError) as exc:
            raise InvalidToken from exc


class CognitoVerifier:
    """Adapter only. The injected function must validate signature, expiry, issuer and client."""
    def __init__(self,verified_claims=None):
        self.verified_claims=verified_claims

    def verify(self,token):
        if self.verified_claims is None:
            raise InvalidToken
        try:
            claims=self.verified_claims(token)
            groups=claims["cognito:groups"]
            if claims["token_use"]!="access" or not isinstance(groups,list):
                raise InvalidToken
            roles=set(groups)&{"coordinator","volunteer"}
            if len(roles)!=1:
                raise InvalidToken
            return Actor(user_id=TypeAdapter(Id).validate_python(claims["sub"]),role=roles.pop())
        except (ValueError,TypeError,KeyError,jwt.InvalidTokenError) as exc:
            raise InvalidToken from exc
