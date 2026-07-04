from pydantic import BaseModel, ConfigDict
from datetime import datetime

class MessageCreate(BaseModel):
    content: str

class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )

class ChatSessionResponse(BaseModel):
    id: int
    title: str
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )

class ChatSessionCreate(BaseModel):
    title: str = "Новый чат"
    document_id: int