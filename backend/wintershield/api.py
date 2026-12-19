"""Phase 3 application. The legacy contract preview is a separate, read-only app."""
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import models as m
from . import dispatch as d
from .auth import DevTokens, InvalidToken, Verifier
from .repository import InMemoryRepository, Conflict
from .service import Service, Error, authorize
from .planning_api import mount

bearer=HTTPBearer(auto_error=False,scheme_name="AccessToken",bearerFormat="JWT")


def create_app(local_keys=None,*,service:Service|None=None,verifier:Verifier|None=None,stage_seconds:float=2.0):
    if local_keys is not None:
        if service is not None or verifier is not None:
            raise ValueError("The old preview cannot access a live repository")
        from .preview import create_app as preview
        return preview(local_keys)
    service=service or Service(InMemoryRepository())
    verifier=verifier or DevTokens()
    api=FastAPI(title="WinterShield inventory",version="0.3.0",description=(
        "Fictional data. Planning only. No validated medical or emergency use. "
        "Use the expected entity version, or zero on creation. Identical retries retain their UUID. "
        "Compare first, then preview and approve separately. Forecast and map endpoints remain unavailable."))

    @api.exception_handler(Error)
    async def on_error(request,exc):
        return JSONResponse(status_code=exc.status,content=exc.body)

    @api.exception_handler(Conflict)
    async def on_conflict(request,exc):
        return JSONResponse(status_code=409,content={"detail":"Refresh snapshot and retry","current":None})

    def identity(credentials:Annotated[HTTPAuthorizationCredentials|None,Security(bearer)]):
        try:
            if credentials is None:
                raise InvalidToken
            return verifier.verify(credentials.credentials)
        except InvalidToken as exc:
            raise HTTPException(401,"Missing or invalid bearer token",headers={"WWW-Authenticate":"Bearer"}) from exc

    @api.get("/health",response_model=d.Health)
    def health():
        return {"phase":"ledger","writes_enabled":True}

    def options(roles,model,target=None,stub=False):
        extra={"x-roles":list(roles)}
        if target:
            extra["x-version-target"]=target
        responses={401:{"model":m.Problem},403:{"model":d.Failure},404:{"model":d.Failure},409:{"model":d.Failure}}
        if stub:
            responses[501]={"model":m.Problem}
        return dict(response_model=model,responses=responses,openapi_extra=extra)

    def write(path,roles,command,target,stub=False):
        def submit(payload:command,actor=Depends(identity)):
            authorize(actor,roles)
            if path=="zones/review" and hasattr(service,"review"):
                return service.review(actor,payload)
            if stub:
                raise HTTPException(501,"Operation unavailable in Phase 2")
            return service.execute(actor,path,payload)
        api.post("/v1/"+path,operation_id=path.replace("/","_").replace("-","_"),
            summary=path.replace("/"," · ").replace("-"," "),**options(roles,d.Result,target,stub))(submit)

    for path,spec in d.COMMANDS.items():
        if "/" in path:
            write(path,*spec)
    mount(api,service,identity,options,stage_seconds)
    write("zones/review",d.COORD,m.ReviewPriority,"zone",True)
    write("zones/vulnerability",d.COORD,m.SetVulnerability,"zone",True)

    @api.get("/v1/board",**options(d.COORD,m.Board,stub=True))
    def board(actor=Depends(identity)):
        authorize(actor,d.COORD)
        if hasattr(service,"board"):
            return service.board(actor)
        raise HTTPException(501,"Map and forecast unavailable in Phase 2")

    def listing(resource,model):
        def read(actor=Depends(identity)):
            return service.read(actor,resource)
        api.get("/v1/"+resource,operation_id="list_"+resource,summary=resource.capitalize(),
            **options(d.READS[resource],model))(read)

    for name,model in [("stock",list[m.Stock]),("requests",list[d.DemandView]),("tasks",d.TaskList),
                       ("ledger",list[d.Entry]),("reconcile",d.Report)]:
        listing(name,model)

    @api.get("/v1/tasks/{task_id}",**options(d.BOTH,d.Load))
    def task(task_id:m.Id,actor=Depends(identity)):
        return service.read(actor,"task",task_id)

    @api.get("/v1/plans/{plan_id}",**options(d.COORD,d.Dispatch))
    def plan(plan_id:m.Id,actor=Depends(identity)):
        return service.read(actor,"plans",plan_id)

    @api.get("/v1/events/{request_id}",**options(d.COORD,list[d.Entry]))
    def events(request_id:UUID,actor=Depends(identity)):
        return service.read(actor,"events",request_id)

    return api


app=create_app()

if __name__=="__main__":
    from scripts.seed_demo import serve
    serve()
