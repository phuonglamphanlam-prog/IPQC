import sqlalchemy
from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
import datetime

# --- DATABASE CONFIG ---
DB_URL = os.getenv("DB_URL")
LC_URL = os.getenv("LC_URL", "sqlite:///./ipqc.db")

engine = create_engine(LC_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- SQL MODELS ---
class IPQCData(Base):
    __tablename__ = "ipqc_results"
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, index=True)
    upload_date = Column(DateTime, default=datetime.datetime.now)
    raw_data = Column(String) # Store JSON string of the xlsm content

class OBAData(Base):
    __tablename__ = "oba_results"
    id = Column(Integer, primary_key=True, index=True)
    lot_id = Column(String, index=True)
    inspector = Column(String)
    inspection_date = Column(DateTime, default=datetime.datetime.now)
    raw_data = Column(String) # Store JSON string of the form data
