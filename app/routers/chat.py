from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models import User, Document, ChatSession, Message
from app.schemas import (
    ChatSessionCreate, ChatSessionResponse,
    MessageCreate, MessageResponse,
)
from app.services import get_current_user
from app.services.rag_service import search_similar_chunks, build_context
from app.services.chat_service import generate_answer

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/sessions", response_model=ChatSessionResponse, status_code=201)
async def create_session(
    data: ChatSessionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    document = await db.scalar(
        select(Document).where(Document.id == data.document_id, Document.user_id == current_user.id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    session = ChatSession(user_id=current_user.id, document_id=data.document_id, title=data.title)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.scalars(
        select(ChatSession).where(ChatSession.user_id == current_user.id).order_by(ChatSession.created_at.desc())
    )
    return result.all()


@router.post("/sessions/{session_id}/messages", response_model=MessageResponse, status_code=201)
async def send_message(
    session_id: int,
    data: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = await db.scalar(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Chat session not found")

    # сохраняем сообщение юзера
    user_message = Message(session_id=session.id, role="user", content=data.content)
    db.add(user_message)
    await db.commit()

    # достаём историю переписки для контекста разговора
    history_result = await db.scalars(
        select(Message).where(Message.session_id == session.id).order_by(Message.created_at)
    )
    history = [{"role": m.role, "content": m.content} for m in history_result.all()[:-1]]  # без последнего (он же вопрос)

    # ищем релевантные чанки документа
    chunks = await search_similar_chunks(db, session.document_id, data.content)
    context = build_context(chunks)

    # генерируем ответ через Claude
    answer_text = generate_answer(context, data.content, history)

    # сохраняем ответ ассистента
    assistant_message = Message(session_id=session.id, role="assistant", content=answer_text)
    db.add(assistant_message)
    await db.commit()
    await db.refresh(assistant_message)

    return assistant_message


@router.get("/sessions/{session_id}/messages", response_model=list[MessageResponse])
async def get_messages(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = await db.scalar(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Chat session not found")

    result = await db.scalars(
        select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
    )
    return result.all()