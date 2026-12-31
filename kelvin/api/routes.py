"""Routes are thin adapters. The service owns data and decision making."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from .dependencies import Service
from .schemas import Decision, InboxReport, Reply, TrialEmail, ValidationProblem

router = APIRouter()
support = APIRouter(tags=["Support inbox"])


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
async def dashboard(request: Request) -> str:
    return request.state.dashboard


@router.get("/healthz", tags=["Operations"])
async def health() -> dict[str, str]:
    """Reachable once the inbox snapshot and dashboard have loaded."""
    return {"status": "ok"}


@support.get("/inbox", response_model=InboxReport)
def get_inbox(service: Service) -> dict:
    """Return the masked messages, ticket evidence and routing decisions."""
    return service.report()


@support.get("/outbox", response_model=list[Reply])
def get_outbox(service: Service) -> list[dict]:
    """List the simulated replies in receipt order."""
    return service.outbox()


@support.post("/trial", response_model=Decision, responses={422: {"model": ValidationProblem}})
@router.post("/trial", response_model=Decision, include_in_schema=False)
def try_email(email: TrialEmail, service: Service) -> dict:
    """Process a single test at snapshot time, without changing the replay."""
    return service.trial(subject=email.subject, body=email.body)


router.include_router(support, prefix="/api")
