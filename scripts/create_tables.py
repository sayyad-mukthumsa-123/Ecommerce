"""Create the TiDB/MySQL tables defined by the SQLAlchemy models."""

from backend.database import Base, engine


if __name__ == "__main__":
    print("Creating database tables...")
    Base.metadata.create_all(engine)
    print("All tables created successfully.")
