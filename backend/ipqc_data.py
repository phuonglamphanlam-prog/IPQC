from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from typing import List
from . import database
import pandas as pd
import io
import json
import os
from pydantic import BaseModel
from typing import Dict, Any

router = APIRouter()

@router.post("/upload")
async def upload_excel_files(files: List[UploadFile] = File(...), db: Session = Depends(database.get_db)):
    print(f"[IPQC DEBUG] Received {len(files)} files for IPQC upload.")
    total_records = 0
    processed_files = []
    
    for file in files:
        if not file.filename.lower().endswith(('.xlsx', '.xlsm')):
            continue
            
        try:
            # Remove old data for this file
            db.query(database.IPQCData).filter(database.IPQCData.filename == file.filename).delete()
            db.commit()

            contents = await file.read()
            try:
                # Try reading specifically the "Data SE Jump" sheet
                df = pd.read_excel(io.BytesIO(contents), sheet_name="Data SE Jump", header=1, engine="openpyxl")
            except ValueError:
                # Fallback to the first sheet if "Data SE Jump" is not found
                df = pd.read_excel(io.BytesIO(contents), header=1, engine="openpyxl")
            
            df = df.fillna("")
            raw_records = df.to_dict(orient="records")
            json_data = json.dumps(raw_records, default=str)
            
            record = database.IPQCData(
                filename=file.filename,
                raw_data=json_data
            )
            db.add(record)
            db.commit()
            
            total_records += len(raw_records)
            processed_files.append(file.filename)
        except Exception as e:
            db.rollback()
            print(f"Error processing IPQC Excel {file.filename}: {e}")
            continue

    return {"message": f"Successfully processed {len(processed_files)} Excel files with {total_records} total rows."}

@router.get("/")
def get_ipqc_data(db: Session = Depends(database.get_db)):
    results = db.query(database.IPQCData).order_by(database.IPQCData.upload_date.desc()).all()
    all_data = []
    for r in results:
        try:
            parsed = json.loads(r.raw_data)
            for row in parsed:
                row['_source_file'] = r.filename
                row['_upload_date'] = r.upload_date.strftime("%Y-%m-%d %H:%M:%S") if r.upload_date else ""
            all_data.extend(parsed)
        except:
            pass
    return all_data

@router.get("/files")
def get_imported_files(db: Session = Depends(database.get_db)):
    results = db.query(database.IPQCData).order_by(database.IPQCData.upload_date.desc()).all()
    files_info = []
    for r in results:
        try:
            data = json.loads(r.raw_data)
            row_count = len(data)
        except:
            row_count = 0
            
        files_info.append({
            "filename": r.filename,
            "record_count": row_count,
            "upload_date": r.upload_date.strftime("%Y-%m-%d %H:%M:%S") if r.upload_date else ""
        })
        
    return files_info

@router.delete("/files")
def delete_all_files(db: Session = Depends(database.get_db)):
    deleted_count = db.query(database.IPQCData).delete()
    db.commit()
    return {"message": f"Deleted all {deleted_count} IPQC files."}

@router.delete("/files/{filename}")
def delete_file(filename: str, db: Session = Depends(database.get_db)):
    deleted_count = db.query(database.IPQCData).filter(
        database.IPQCData.filename == filename
    ).delete(synchronize_session=False)
    db.commit()
    return {"message": f"Deleted file {filename}."}

class ManualEntryModel(BaseModel):
    date: str
    shift: str
    time_frame: str = ""
    process: str
    sheet_id: str
    inspector: str
    mvi_person: str = ""
    shot_blade: str = ""
    blade_name: str = ""
    rebuyoff: str = ""
    note: str = ""
    total_input: int
    defects: Dict[str, int]
    defect_positions: Dict[str, str]

@router.post("/manual")
def add_manual_entry(entry: ManualEntryModel, db: Session = Depends(database.get_db)):
    total_defects = sum(v for k, v in entry.defects.items() if k not in ["L\u1ed7i c\u1ed1 \u0111\u1ecbnh", "L\u1ed7i kh\u00f4ng c\u1ed1 \u0111\u1ecbnh"])
    
    # Construct raw data matching Excel output
    record_dict = {
        "Date": entry.date,
        "Ca": entry.shift,
        "Time frame": entry.time_frame,
        "C\u00f4ng \u0111o\u1ea1n": entry.process,
        "ID": entry.sheet_id,
        "Ngi KT": entry.inspector,
        "Ngi b\u1ecb KT": entry.mvi_person,
        "S\u1ed1 l\u01b0\u1ee3ng": entry.total_input,
        "T\u1ed5ng l\u1ed7i": total_defects,
        "Shot blade": entry.shot_blade,
        "Blade Name": entry.blade_name,
        "Rebuyoff": entry.rebuyoff,
        "Note": entry.note,
        "defect_positions": entry.defect_positions
    }
    # Add individual defects
    for k, v in entry.defects.items():
        record_dict[k] = v
        
    json_data = json.dumps([record_dict], default=str)
    
    db_record = database.IPQCData(
        filename=f"Manual_Entry_{entry.sheet_id}",
        raw_data=json_data
    )
    db.add(db_record)
    db.commit()
    
    # --- Auto Backup to Excel ---
    try:
        flat_record = record_dict.copy()
        flat_record['defect_positions'] = str(flat_record.get('defect_positions', ''))
        df_new = pd.DataFrame([flat_record])
        
        backup_file = "IPQC_Backup.xlsx"
        if os.path.exists(backup_file):
            df_existing = pd.read_excel(backup_file)
            df_combined = pd.concat([df_existing, df_new], ignore_index=True)
            df_combined.to_excel(backup_file, index=False)
        else:
            df_new.to_excel(backup_file, index=False)
    except Exception as e:
        print("Error saving to Excel backup:", e)
    # ----------------------------
    
    return {"message": "Data saved successfully"}

