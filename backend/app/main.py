from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.auth import require_owner
from app.auth import router as auth_router
from app.database import engine
from app.enquiries import router as enquiries_router
from app.models import Base

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)  # creates missing tables only
    yield


app = FastAPI(title="RE:SOURCE API", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(enquiries_router, dependencies=[Depends(require_owner)])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    return {"database": "ok"}
