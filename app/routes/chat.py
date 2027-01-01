# from fastapi import APIRouter, Depends, HTTPException, status
# from sqlalchemy.orm import Session
# from uuid import UUID
# from app.database import get_db
# from app.middleware.auth import get_current_user
# from app.models.user import User
# from app.models.subject import Subject
# from app.models.grade import Grade
# from app.schemas.chat import (
#     CreateSessionRequest,
#     SendMessageRequest,
#     RegenerateResponseRequest,
#     ChatSessionResponse,
#     ChatSessionWithMessages,
#     SendMessageResponse,
#     RegenerateResponseResponse,
#     ChatMessageResponse
# )
# from app.services.chat_service import ChatService

# router = APIRouter(prefix="/chat", tags=["Chat"])

# @router.post("/sessions", response_model=ChatSessionResponse)
# async def create_session(
#     request: CreateSessionRequest,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     """Create a new chat session with subject and grade"""
    
#     # Verify subject exists
#     subject = db.query(Subject).filter(Subject.id == request.subject_id).first()
#     if not subject:
#         raise HTTPException(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             detail="Invalid subject_id"
#         )
    
#     # Verify grade exists
#     grade = db.query(Grade).filter(Grade.id == request.grade_id).first()
#     if not grade:
#         raise HTTPException(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             detail="Invalid grade_id"
#         )
    
#     return ChatService.create_session(db, current_user, request.subject_id, request.grade_id)

# @router.get("/sessions", response_model=list[ChatSessionResponse])
# async def get_sessions(
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     """Get all user's chat sessions"""
#     return ChatService.get_user_sessions(db, current_user)

# @router.get("/sessions/{session_id}", response_model=ChatSessionWithMessages)
# async def get_session(
#     session_id: UUID,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     """Get a specific session with all Q&A pairs"""
#     return ChatService.get_session_with_messages(db, session_id, current_user)

# @router.post("/message", response_model=SendMessageResponse)
# async def send_message(
#     request: SendMessageRequest,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     """Send a prompt and get AI response (stores as one Q&A row)"""
#     return await ChatService.send_message(
#         db, 
#         request.session_id, 
#         request.prompt, 
#         current_user,
#         request.file_ids
#     )

# @router.post("/message/regenerate", response_model=RegenerateResponseResponse)
# async def regenerate_response(
#     request: RegenerateResponseRequest,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     """Regenerate a response for an existing prompt"""
#     return await ChatService.regenerate_response(
#         db,
#         request.message_id,
#         current_user
#     )

# @router.delete("/sessions/{session_id}")
# async def delete_session(
#     session_id: UUID,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     """Delete a chat session"""
#     return ChatService.delete_session(db, session_id, current_user)
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID

from app.database import get_db
from app.middleware.auth import get_current_user
from app.models.user import User
from app.models.subject import Subject
from app.models.grade import Grade

from app.schemas.chat import (
    CreateSessionRequest,
    SendMessageRequest,
    RegenerateResponseRequest,
    ChatSessionResponse,
    ChatSessionWithMessages,
    SendMessageResponse,
    RegenerateResponseResponse
)

from app.services.chat_service import ChatService


router = APIRouter(prefix="/chat", tags=["Chat"])


# -------------------------
# Create Session
# -------------------------
@router.post("/sessions", response_model=ChatSessionResponse)
async def create_session(
    request: CreateSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    subject = db.query(Subject).filter(Subject.id == request.subject_id).first()
    if not subject:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid subject_id"
        )

    grade = db.query(Grade).filter(Grade.id == request.grade_id).first()
    if not grade:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid grade_id"
        )

    return ChatService.create_session(
        db,
        current_user,
        request.subject_id,
        request.grade_id
    )


# -------------------------
# Get Sessions
# -------------------------
@router.get("/sessions", response_model=list[ChatSessionResponse])
async def get_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return ChatService.get_user_sessions(db, current_user)


# -------------------------
# Get Single Session
# -------------------------
@router.get("/sessions/{session_id}", response_model=ChatSessionWithMessages)
async def get_session(
    session_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return ChatService.get_session_with_messages(db, session_id, current_user)


# -------------------------
# Send Message
# -------------------------
@router.post("/message", response_model=SendMessageResponse)
async def send_message(
    request: SendMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        file_ids = request.file_ids or []

        return await ChatService.send_message(
            db,
            request.session_id,
            request.prompt,
            current_user,
            file_ids
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# -------------------------
# Regenerate Response
# -------------------------
@router.post("/message/regenerate", response_model=RegenerateResponseResponse)
async def regenerate_response(
    request: RegenerateResponseRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await ChatService.regenerate_response(
        db,
        request.message_id,
        current_user
    )


# -------------------------
# Delete Session
# -------------------------
@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return ChatService.delete_session(db, session_id, current_user)

# Optional lesson downloads; existing chat/RAG routing remains unchanged.
@router.get("/messages/{message_id}/download/{file_format}")
async def download_lesson(
    message_id: UUID,
    file_format: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.models.chat_messages import ChatMessage
    from app.models.chat_sessions import ChatSession
    from app.services.learning_download import requested_format, export_existing_answer
    from fastapi.responses import Response

    if file_format not in ("pdf", "docx"):
        raise HTTPException(status_code=404, detail="Unsupported download type")
    message = db.query(ChatMessage).join(ChatSession, ChatMessage.session_id == ChatSession.id).filter(
        ChatMessage.id == message_id, ChatSession.user_id == current_user.id
    ).first()
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    if requested_format(message.prompt) != file_format:
        raise HTTPException(status_code=400, detail="No matching download request for this message")
    content = await export_existing_answer(file_format, message.prompt, message.response)
    mimetype = "application/pdf" if file_format == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return Response(content=content, media_type=mimetype, headers={
        "Content-Disposition": f'attachment; filename="steamx_learning_notes.{file_format}"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"
    })
