"""FastAPI dependency bindings for the current application lifespan."""

from typing import Annotated

from fastapi import Depends, Request

from kelvin.service import InboxService


async def get_inbox_service(request: Request) -> InboxService:
    return request.state.inbox_service


Service = Annotated[InboxService, Depends(get_inbox_service)]
