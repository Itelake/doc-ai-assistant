from fastapi import FastAPI
from app.routers import auth, documents, chat

app = FastAPI(
    title="Doc AI Assistant",
    description="AI-powered document assistant with RAG",
    version="0.1.0",
)

app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(chat.router)