from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.container import Container
from app.database.repository import ConversationRepository
from app.database.session import get_db, ping
from app.graph.workflow import TravelPlannerGraph
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationSummary,
    HealthResponse,
    NewChatResponse,
)
from app.utils.errors import InvalidRequestError, NotFoundError
from app.utils.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()


# --- dependencies --------------------------------------------------------
def get_graph(request: Request) -> TravelPlannerGraph:
    return request.app.state.graph


def get_container(request: Request) -> Container:
    return request.app.state.container


def get_repo(db: Session = Depends(get_db)) -> ConversationRepository:
    return ConversationRepository(db)


# --- endpoints -----------------------------------------------------------
@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health() -> HealthResponse:
    return HealthResponse(
        version=settings.app_name,
        llm_configured=settings.has_llm,
        flight_api_configured=settings.has_flight_api,
        hotel_api_configured=settings.has_hotel_api,
        database_connected=ping(),
    )


@router.post("/new-chat", response_model=NewChatResponse, tags=["chat"])
async def new_chat(repo: ConversationRepository = Depends(get_repo)) -> NewChatResponse:
    convo = repo.create()
    return NewChatResponse(conversation_id=convo.id, created_at=convo.created_at)


@router.post("/chat", response_model=ChatResponse, tags=["chat"])
async def chat(
    payload: ChatRequest,
    repo: ConversationRepository = Depends(get_repo),
    graph: TravelPlannerGraph = Depends(get_graph),
) -> ChatResponse:
    message = payload.message.strip()
    if not message:
        raise InvalidRequestError("Message must not be empty.")

    convo = repo.get_or_create(payload.conversation_id)
    history = repo.history_as_dicts(convo)
    if not convo.messages:
        repo.set_title(convo, message)
    repo.add_message(convo, "user", message)

    result = await graph.run(
        user_message=message,
        conversation_id=convo.id,
        today=date.today().isoformat(),
        history=history,
    )

    reply = result.get("final_response", "")
    artifacts = {
        "trip_info": result.get("trip_info"),
        "flights": result.get("flights", []),
        "hotels": result.get("hotels", []),
        "itinerary": result.get("itinerary"),
        "budget": result.get("budget"),
        "metadata": result.get("metadata", {}),
    }
    repo.add_message(convo, "assistant", reply, payload=artifacts)

    return ChatResponse(
        conversation_id=convo.id,
        reply=reply,
        trip_info=result.get("trip_info"),
        flights=result.get("flights", []),
        hotels=result.get("hotels", []),
        itinerary=result.get("itinerary"),
        errors=result.get("errors", []),
        metadata=result.get("metadata", {}),
    )


@router.get("/history", response_model=list[ConversationSummary], tags=["history"])
async def list_history(repo: ConversationRepository = Depends(get_repo)) -> list[ConversationSummary]:
    return [
        ConversationSummary(
            id=c.id,
            title=c.title,
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=c.message_count,
        )
        for c in repo.list()
    ]


@router.get("/history/{conversation_id}", response_model=ConversationDetail, tags=["history"])
async def get_history(conversation_id: str, repo: ConversationRepository = Depends(get_repo)) -> ConversationDetail:
    convo = repo.get(conversation_id)
    return ConversationDetail.model_validate(convo)


@router.delete("/history/{conversation_id}", status_code=204, tags=["history"])
async def delete_history(conversation_id: str, repo: ConversationRepository = Depends(get_repo)) -> Response:
    repo.delete(conversation_id)
    return Response(status_code=204)


@router.get("/history/{conversation_id}/pdf", tags=["history"])
async def export_pdf(
    conversation_id: str,
    repo: ConversationRepository = Depends(get_repo),
    container: Container = Depends(get_container),
) -> Response:
    convo = repo.get(conversation_id)
    plan = next((m for m in reversed(convo.messages) if m.role == "assistant"), None)
    if plan is None:
        raise NotFoundError("No plan available to export yet.")
    pdf_bytes = container.pdf.render(convo.title, plan.content)
    if pdf_bytes is None:
        raise InvalidRequestError("PDF generation is unavailable (install fpdf2).")
    headers = {"Content-Disposition": f'attachment; filename="tripmate-{conversation_id[:8]}.pdf"'}
    return Response(content=pdf_bytes, media_type="application/pdf", headers=headers)


__all__ = ["router"]
