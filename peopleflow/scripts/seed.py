"""Standalone database seed script for PeopleFlow."""

from app.core.database import SessionLocal, engine
from app.models import Base
from app.services.seed_service import DEMO_PASSWORD, seed_database


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        summary = seed_database(db)
        print("PeopleFlow seed completed:", summary)
        print("Default demo password for all accounts:", DEMO_PASSWORD)
    finally:
        db.close()


if __name__ == "__main__":
    main()
