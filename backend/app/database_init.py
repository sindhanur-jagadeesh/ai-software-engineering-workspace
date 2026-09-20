from app.database import Base, engine
from app.models import Project


def create_tables():
    Base.metadata.create_all(bind=engine)