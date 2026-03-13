from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from .config import settings
from .database import engine
from .routers import auth, friends, invites, player, stats, users
from .services.poller import start_poller
from .admin.views import create_admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    poller_task = start_poller()
    yield
    poller_task.cancel()


app = FastAPI(title="Spotify Tracker API", lifespan=lifespan)

app.add_middleware(SessionMiddleware, secret_key=settings.JWT_SECRET)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(stats.router)
app.include_router(player.router)
app.include_router(friends.router)
app.include_router(invites.router)

# Admin dashboard
create_admin(app, engine)


@app.get("/health")
async def health():
    return {"status": "ok"}
