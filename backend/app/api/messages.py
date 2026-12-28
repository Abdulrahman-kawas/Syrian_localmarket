"""Section 10: messages."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Response, status

from app.api.deps import Caller, Db
from app.core.pages import Cursor, Limit, Page
from app.core.rate_limit import spend
from app.schemas.messages import ConversationIn, ConversationOut, MessageIn, MessageOut
from app.services import messages

router = APIRouter(prefix="/conversations", tags=["messages"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ConversationOut)
def post_conversation(data: ConversationIn, user: Caller, db: Db, response: Response) -> Any:
    conversation, new = messages.start(db, user, data)
    if not new:
        response.status_code = status.HTTP_200_OK
    return conversation


@router.get("", response_model=Page[ConversationOut])
def get_conversations(user: Caller, db: Db, limit: Limit = 20, cursor: Cursor = None) -> Any:
    return messages.search(db, user, limit, cursor)


@router.get("/{conversation_id}/messages", response_model=Page[MessageOut])
def get_messages(
    conversation_id: uuid.UUID,
    user: Caller,
    db: Db,
    after: uuid.UUID | None = None,
    limit: Limit = 30,
    cursor: Cursor = None,
) -> Any:
    return messages.read(db, conversation_id, user, after, limit, cursor)


@router.post(
    "/{conversation_id}/messages", status_code=status.HTTP_201_CREATED, response_model=MessageOut
)
def post_message(conversation_id: uuid.UUID, data: MessageIn, user: Caller, db: Db) -> Any:
    spend("message", user.id)
    return messages.send(db, conversation_id, user, data)


@router.post("/{conversation_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def post_read(conversation_id: uuid.UUID, user: Caller, db: Db) -> None:
    messages.mark_read(db, conversation_id, user)
