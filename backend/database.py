import os
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Integer,
    JSON,
    LargeBinary,
    ForeignKey,
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False)
    epoch = Column(Integer, default=0)


class Study(Base):
    __tablename__ = "studies"
    id = Column(String, primary_key=True)
    owner = Column(String, ForeignKey("users.id"), index=True)
    code = Column(String)
    date = Column(String)
    w = Column(Integer)
    h = Column(Integer)
    result = Column(JSON)
    annotation = Column(JSON)
    version = Column(String)

    def public(self):
        return {k: getattr(self, k) for k in ("id", "code", "date", "w", "h", "result")}


class Artifact(Base):
    __tablename__ = "artifacts"
    study = Column(String, ForeignKey("studies.id"), primary_key=True)
    name = Column(String, primary_key=True)
    data = Column(LargeBinary)


def database_url(url: str) -> str:
    """Use psycopg 3 for provider URLs without an explicit driver."""
    if url.startswith(("postgres://", "postgresql://")):
        return "postgresql+psycopg://" + url.split("://", 1)[1]
    return url


engine = create_engine(
    database_url(os.environ.get("DATABASE_URL", "sqlite:///local.db")), pool_pre_ping=True
)
Session = sessionmaker(engine, expire_on_commit=False)


def database():
    with Session() as db:
        yield db
