"""AWS-only entry point. Never accept a browser-selected role or database partition."""
import html
import logging
import os
from functools import lru_cache

import boto3
import httpx
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi.exceptions import RequestValidationError
from fastapi import FastAPI, Depends
from mangum import Mangum
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.staticfiles import StaticFiles

from .api import create_app, bearer
from .auth import InvalidToken
from .cloud_auth import Cognito, COOKIE
from .durable import DurableService, ForecastChange
from .planning import ROOT
from .repository import Conflict
from .service import Error
from .dispatch import COORD
from .intake import Intake, router, PUBLIC, INBOX, SCENARIO


def problem(message, status):
    return JSONResponse({"detail": message}, status_code=status)


def welcome(message="", status=200):
    # Render the public Next export with a server-side, escaped OAuth error.
    markup = (ROOT / "frontend/out/welcome.html").read_text(encoding="utf-8")
    if message:
        alert = '<div class="gate-error" role="alert">'
        markup = markup.replace(alert, alert + html.escape(message), 1)
    return HTMLResponse(markup, status_code=status)


def api_for(service, auth):
    api = create_app(service=service, verifier=auth)

    @api.post("/v1/forecast", openapi_extra={"x-roles": list(COORD)})
    def change(command: ForecastChange, credentials=Depends(bearer)):
        if credentials is None:
            raise HTTPException(401)
        return service.change_forecast(auth.verify(credentials.credentials), command)

    api.include_router(router)
    return api


class Cloud:
    def __init__(self, client, table, auth):
        self.client, self.table, self.auth = client, table, auth
        self.intake = Intake(client, table)
        self.intake_api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
        self.intake_api.include_router(router)

        @self.intake_api.exception_handler(Error)
        async def intake_error(request, exc):
            return JSONResponse(exc.body, status_code=exc.status)

        @self.intake_api.exception_handler(Conflict)
        async def busy(request, exc):
            return problem("Records changed. Refresh and try again.", 409)

        @self.intake_api.exception_handler(RequestValidationError)
        async def invalid(request, exc):
            return problem("Check the form fields, shelter and whole quantities.", 422)

        @self.intake_api.exception_handler(ClientError)
        @self.intake_api.exception_handler(BotoCoreError)
        async def store_error(request, exc):
            return problem("Storage unavailable. Retry the same request.", 503)

        self.web = ROOT / "frontend/out"
        self.assets = StaticFiles(directory=self.web)

    async def dispatch(self, request):
        path, method = request.url.path, request.method
        if method not in {"GET", "HEAD", "POST"}:
            return problem("Method not allowed", 405)
        if method == "POST" and request.headers.get("origin") != self.auth.origin:
            return problem("Same-origin request required", 403)
        if path == "/health" and method == "GET":
            self.client.describe_table(TableName=self.table)
            return JSONResponse({"status": "ok", "storage": "dynamodb"})
        if path == "/auth/login" and method == "GET":
            return self.auth.login()
        if path == "/auth/callback" and method == "GET":
            try:
                return await self.auth.callback_response(request)
            except (InvalidToken, httpx.HTTPError):
                return welcome("Sign-in failed. Check your assigned group or try again.", 401)
        if path == "/auth/logout" and method == "POST":
            return self.auth.logout()
        if path == "/winter-lake.webp" or path == "/places.webp" or path.startswith("/_next/static/"):
            # Only exported public assets. Never expose a directory or the raw index shell.
            if ".." in path or "\\" in path:
                return problem("Not found", 404)
            return self.assets
        if path in ("/request", "/request/") and method == "GET":
            return HTMLResponse((self.web/"request.html").read_text())
        if path in (PUBLIC, SCENARIO) or path == INBOX or path.startswith(INBOX + "/"):
            if path != PUBLIC:
                user = await run_in_threadpool(self.auth.verify, request.cookies.get(COOKIE))
                if user.role not in COORD:
                    return problem("Coordinator access required.", 403)
                request.scope["ws_actor"] = user
            if method == "POST":
                if request.headers.get("content-type", "").split(";")[0] != "application/json":
                    return problem("Use JSON", 415)
                size = request.headers.get("content-length", "")
                if size and (not size.isdigit() or len(size)>5 or int(size)>4096):
                    return problem("Request too large", 413)
            request.scope["intake"] = self.intake
            return self.intake_api
        token = request.cookies.get(COOKIE)
        try:
            if not token:
                raise InvalidToken()
            actor = await run_in_threadpool(self.auth.verify, token)
        except InvalidToken:
            if path in ("/", "/index.html"):
                return welcome()
            return problem("Sign in again.", 401)
        if path in ("/", "/index.html"):
            who = "dispatcher" if actor.role == "coordinator" else actor.user_id
            tags = ('<style>#dispatch .actor{display:none!important}</style>'
                    f'<meta name="ws-actor" content="{html.escape(who, quote=True)}">'
                    f'<meta name="ws-user" content="{html.escape(actor.user_id, quote=True)}">')
            return HTMLResponse((self.web/"index.html").read_text().replace("</head>", tags+"</head>"))
        if path in ("/design", "/design/"):
            return HTMLResponse((self.web/"design.html").read_text())
        if path == "/demo":
            return HTMLResponse((ROOT/"WinterShield-Preview.html").read_text())
        if not (path.startswith("/v1/") or path == "/openapi.json"):
            return problem("Not found", 404)
        if method == "POST" and request.headers.get("content-type", "").split(";")[0] != "application/json":
            return problem("Use JSON", 415)
        if any(key.startswith("x-demo-") for key in request.headers):
            return problem("Demo headers are disabled in the shared workspace", 400)
        item = request.headers.get("x-ws-item", "blanket")
        if item not in ("blanket", "jacket"):
            return problem("Invalid supply item", 422)
        # Do not forward caller-provided Authorization or Cookie headers to the domain API.
        scope = request.scope
        scope["headers"] = [(k,v) for k,v in scope["headers"] if k.lower() not in (b"authorization", b"cookie")]
        scope["headers"].append((b"authorization", b"Bearer "+token.encode("ascii")))
        svc = await run_in_threadpool(DurableService, self.client, self.table, item)
        return api_for(svc, self.auth)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                msg = await receive()
                if msg["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
                await send({"type": "lifespan.startup.complete"})
        sent = False

        async def secure(message):
            nonlocal sent
            if message["type"] == "http.response.start":
                sent = True
                h = MutableHeaders(scope=message)
                h.update({"Cache-Control":"no-store", "Referrer-Policy":"same-origin" if scope["path"] in ("/","/index.html") else "no-referrer",
                          "X-Content-Type-Options":"nosniff", "X-Frame-Options":"DENY",
                          "Strict-Transport-Security":"max-age=31536000",
                          "Content-Security-Policy":"frame-ancestors 'none'; base-uri 'none'; object-src 'none'"})
                if scope["path"].startswith("/_next/static/") and message["status"] == 200:
                    h["Cache-Control"] = "public, max-age=31536000, immutable"
            await send(message)

        try:
            if scope["method"] == "POST" and scope["path"] in (PUBLIC, SCENARIO, INBOX + "/decision", INBOX + "/duty"):
                body = bytearray()
                while True:
                    packet = await receive()
                    if packet["type"] == "http.disconnect":
                        return
                    body.extend(packet.get("body", b""))
                    if len(body) > 4096:
                        await problem("Request too large",413)(scope, receive, secure)
                        return
                    if not packet.get("more_body"):
                        break
                async def buffered():
                    return {"type":"http.request","body":bytes(body),"more_body":False}
                receive = buffered
            app = await self.dispatch(Request(scope, receive))
            await app(scope, receive, secure)
            return
        except HTTPException as exc:
            failure = problem(str(exc.detail), exc.status_code)
        except (ClientError, BotoCoreError) as exc:
            logging.error("Storage unavailable (%s)", type(exc).__name__)
            failure = problem("Storage unavailable. Refresh and check the ledger before retrying.", 503)
        except Conflict:
            failure = problem("Concurrent update. Refresh and retry.", 409)
        except Error as exc:
            failure = JSONResponse(exc.body, exc.status)
        except InvalidToken:
            failure = problem("Sign in again.", 401)
        if not sent:
            await failure(scope, receive, secure)


@lru_cache(maxsize=1)
def runtime():
    env = os.environ
    ddb = boto3.client("dynamodb", region_name=env["AWS_REGION"],
                       config=Config(connect_timeout=2, read_timeout=4,
                                     retries={"mode":"standard", "total_max_attempts":3}))
    auth = Cognito(env["AWS_REGION"], env["WS_POOL"], env["WS_CLIENT"],
                   env["WS_DOMAIN"], env["WS_ORIGIN"])
    return Cloud(ddb, env["WS_TABLE"], auth)


def handler(event, context):
    app = runtime()
    # Only a direct, IAM-authorized Lambda invocation can enter this branch.
    # A Gateway request always has an envelope, even for a matching JSON body.
    if set(event) == {"wintershield_probe"}:
        from .probe import probe
        return probe(app.client, app.table, event["wintershield_probe"])
    return Mangum(app, lifespan="off")(event, context)
