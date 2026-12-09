from app.core.config import settings
from app.db.session import SessionLocal
from app.services.demo import reset_demo_data


def main() -> None:
    if not settings.DEMO_MODE:
        raise SystemExit("DEMO_MODE is not true, refusing to reset.")
    db = SessionLocal()
    try:
        reset_demo_data(db)
        print("Demo data reset.")
    finally:
        db.close()


if __name__ == "__main__":
    main()