from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import database
import json
import datetime
import os
import pandas as pd
from pydantic import BaseModel
from typing import Dict, Any, Optional

router = APIRouter()

class OBAEntryModel(BaseModel):
    lot_id: str
    inspector: str
    process: str
    quantity_lot: int
    inspection_level: str
    aql_standard: str
    qty_check: int
    defect_qty: int
    defect_name: str = ""
    max_allowed: int
    reject_limit: int
    result: str
    note: str
    inspection_date: str = ""
    customer: str = ""
    delivery_date: str = ""

@router.post("/save")
def add_oba_entry(entry: OBAEntryModel, db: Session = Depends(database.get_db)):
    json_data = json.dumps(entry.dict(), default=str)
    
    parsed_date = datetime.datetime.now()
    if entry.inspection_date:
        try:
            parsed_date = datetime.datetime.strptime(entry.inspection_date, "%Y-%m-%d")
        except:
            pass

    db_record = database.OBAData(
        lot_id=entry.lot_id,
        inspector=entry.inspector,
        inspection_date=parsed_date,
        raw_data=json_data
    )
    db.add(db_record)
    db.commit()

    # --- Auto Backup to Excel ---
    try:
        df_new = pd.DataFrame([entry.dict()])
        backup_file = "OBA_Backup.xlsx"
        if os.path.exists(backup_file):
            df_existing = pd.read_excel(backup_file)
            df_combined = pd.concat([df_existing, df_new], ignore_index=True)
            df_combined.to_excel(backup_file, index=False)
        else:
            df_new.to_excel(backup_file, index=False)
    except Exception as e:
        print("Error saving to Excel backup:", e)
    # ----------------------------

    return {"message": "OBA Data saved successfully"}

@router.get("/history")
def get_oba_history(start_date: Optional[str] = None, end_date: Optional[str] = None, db: Session = Depends(database.get_db)):
    query = db.query(database.OBAData)
    
    if start_date:
        try:
            sd = datetime.datetime.strptime(start_date, "%Y-%m-%d")
            query = query.filter(database.OBAData.inspection_date >= sd)
        except Exception as e:
            print("Error parsing start_date:", e)
            
    if end_date:
        try:
            ed = datetime.datetime.strptime(end_date, "%Y-%m-%d")
            ed = ed.replace(hour=23, minute=59, second=59)
            query = query.filter(database.OBAData.inspection_date <= ed)
        except Exception as e:
            print("Error parsing end_date:", e)

    results = query.order_by(database.OBAData.id.desc()).all()
    all_data = []
    for r in results:
        try:
            parsed = json.loads(r.raw_data)
            parsed['_inspection_date'] = r.inspection_date.strftime("%Y-%m-%d %H:%M:%S") if r.inspection_date else ""
            all_data.append(parsed)
        except:
            pass
    return all_data
