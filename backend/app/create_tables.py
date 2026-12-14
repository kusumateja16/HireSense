from app.database import Base, engine
from app.models import User, Resume, Job, Application

print("Creating HireSense database tables...")

Base.metadata.create_all(bind=engine)

print("Tables created successfully!")
