import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

engine = create_engine(
    os.environ["DATABASE_URL"],
    pool_pre_ping=True
)
