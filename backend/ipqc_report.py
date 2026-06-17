from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from . import database
import pandas as pd
import json
import re

router = APIRouter()

def parse_ipqc_data(db: Session, start_date=None, end_date=None, shift=None, process=None, lenh=None):
    results = db.query(database.IPQCData).all()
    parsed_rows = []
    
    for r in results:
        try:
            data = json.loads(r.raw_data)
            for row in data:
                # Find columns using lowercase/stripped versions for robustness
                row_lower = {str(k).strip().lower(): v for k, v in row.items()}
                
                # Date
                date_val = row_lower.get('date') or row_lower.get('ngày') or row_lower.get('ngày tháng')
                date_str = str(date_val).split(' ')[0].replace('_', '-') if date_val else '1970-01-01'
                
                # Shift
                ca = row_lower.get('ca') or row_lower.get('shift') or 'Unknown'
                
                # Process
                cong_doan = row_lower.get('công đoạn') or row_lower.get('cong doan') or row_lower.get('process') or 'Unknown'
                
                # Lệnh (WO)
                lenh_val = row_lower.get('lệnh') or row_lower.get('lenh') or row_lower.get('lệnh sx') or row_lower.get('lenh sx') or row_lower.get('wo') or row_lower.get('work order') or 'Unknown'
                
                # ID
                sheet_id = row_lower.get('id') or row_lower.get('sheet_id') or 'Unknown'
                
                # Status (Tổng lỗi / Total NG)
                status_val = row_lower.get('status') or row_lower.get('tổng lỗi') or row_lower.get('tong loi') or row_lower.get('total ng') or 0
                try:
                    total_defects = int(status_val)
                except:
                    total_defects = 0
                    
                # Số lượng (Total input / sample size)
                so_luong_val = row_lower.get('số lượng') or row_lower.get('so luong') or row_lower.get('sample size') or 0
                try:
                    total_input = int(so_luong_val)
                except:
                    total_input = 0
                    
                lens_ok = total_input - total_defects if total_input >= total_defects else 0
                # Defect positions (from manual entry and Excel imports)
                raw_positions = row_lower.get('defect_positions')
                defect_positions = dict(raw_positions) if isinstance(raw_positions, dict) else {}
                
                for k, v in row_lower.items():
                    if pd.notna(v) and str(v).strip() != "" and str(v).lower() not in ["ok", "0", "nan", "none", "-", "n/a", "0.0"]:
                        m = re.search(r'^([a-g])\s*[^a-z0-9]?\s*([1-9])$', str(k).strip())
                        if m:
                            pos = f"{m.group(1).upper()}{m.group(2)}"
                            defect_positions[pos] = str(v).strip()

                ignore_keys = {'date', 'ngay', 'ngày', 'ngày tháng', 'ca', 'shift', 'công đoạn', 'cong doan', 'process', 'id', 'sheet_id', 'status', 'tổng lỗi', 'tong loi', 'total ng', 'số lượng', 'so luong', 'sample size', 'ngi kt', 'd n', 'note', 'line', 'm tiu ch', 'status (wait:0, ok:1, ng:2)', 'shot blade', 'shot_blade', 'blade name', 'blade_name', 'time frame', 'time_frame', 'khung giờ', 'khung gio', 'defect_positions', 'rebuyoff', 'lệnh', 'lenh', 'lệnh sx', 'lenh sx', 'wo', 'work order'}
                defects_dict = {}
                for k, v in row.items():
                    k_lower = str(k).lower().strip()
                    if k_lower not in ignore_keys:
                        try:
                            val = float(v)
                            if val > 0:
                                defects_dict[str(k).strip()] = val
                        except:
                            pass

                # Rebuyoff
                rebuyoff = row_lower.get('rebuyoff') or ''
                
                # Diecut fields
                blade_name = row_lower.get('blade name') or row_lower.get('blade_name') or ''
                shot_blade = row_lower.get('shot blade') or row_lower.get('shot_blade') or ''
                
                # Time Frame
                upload_time_str = r.upload_date.strftime("%H:%M:%S") if r.upload_date else ""
                
                # Lấy Entry Time (thời gian nhập thực tế trên hệ thống) làm mốc ưu tiên
                actual_time = upload_time_str
                
                if not actual_time:
                    actual_time = row_lower.get('thời gian') or row_lower.get('time') or row_lower.get('giờ') or row_lower.get('thời gian nhập')
                if not actual_time and date_val and len(str(date_val).split(' ')) > 1:
                    actual_time = str(date_val).split(' ')[1]
                    
                def get_dynamic_tf(t_str):
                    if not t_str: return ''
                    t_str = str(t_str).strip().lower()
                    m = re.search(r'^(\d{1,2})[h:]', t_str)
                    if not m: return ''
                    h = int(m.group(1))
                    if 0 <= h < 3: return 'A (0h-3h)'
                    if 3 <= h < 6: return 'B (3h-6h)'
                    if 6 <= h < 9: return 'C (6h-9h)'
                    if 9 <= h < 12: return 'D (9h-12h)'
                    if 12 <= h < 15: return 'E (12h-15h)'
                    if 15 <= h < 18: return 'F (15h-18h)'
                    if 18 <= h < 21: return 'G (18h-21h)'
                    if 21 <= h < 24: return 'H (21h-24h)'
                    return ''
                    
                dynamic_tf = get_dynamic_tf(actual_time)
                explicit_tf = row_lower.get('time frame') or row_lower.get('time_frame') or row_lower.get('khung giờ') or ''
                time_frame = dynamic_tf if dynamic_tf else explicit_tf

                parsed_rows.append({
                    "date": date_str,
                    "ca": str(ca),
                    "cong_doan": str(cong_doan),
                    "lenh": str(lenh_val),
                    "sheet_id": str(sheet_id),
                    "total_input": total_input,
                    "total_defects": total_defects,
                    "lens_ok": lens_ok,
                    "rebuyoff": str(rebuyoff),
                    "defect_positions": defect_positions,
                    "defects": defects_dict,
                    "blade_name": str(blade_name),
                    "shot_blade": str(shot_blade),
                    "time_frame": str(time_frame),
                    "mvi_person": str(row_lower.get('mvi_person') or row_lower.get('ngi bị kt') or row_lower.get('người bị kiểm tra') or ''),
                    "row_index": len(parsed_rows)
                })
        except Exception as e:
            print("Parse error on IPQCData:", e)
            
    df = pd.DataFrame(parsed_rows)
    if df.empty:
        return df
        
    # Apply filters
    if start_date: df = df[df['date'] >= start_date]
    if end_date: df = df[df['date'] <= end_date]
    if shift: df = df[df['ca'] == shift]
    if process:
        if process == 'MVI check UR,OR':
            df = df[df['cong_doan'].str.lower().str.contains('mvi')]
        else:
            df = df[df['cong_doan'] == process]
    if lenh: df = df[df['lenh'] == lenh]
            
    return df

@router.get("/summary")
def get_summary(
    start_date: Optional[str] = None, end_date: Optional[str] = None,
    shift: Optional[str] = None, process: Optional[str] = None,
    lenh: Optional[str] = None,
    db: Session = Depends(database.get_db)
):
    df = parse_ipqc_data(db, start_date, end_date, shift, process, lenh)
    if df.empty:
        return {
            "total_input": 0, "total_defects": 0, "pass_count": 0, "yield_rate": 0.0
        }
        
    total_input = int(df['total_input'].sum())
    total_defects = int(df['total_defects'].sum())
    lens_ok = int(df['lens_ok'].sum())
    yield_rate = (lens_ok / total_input * 100) if total_input > 0 else 0.0
    
    return {
        "total_input": total_input,
        "total_defects": total_defects,
        "pass_count": lens_ok,
        "yield_rate": float(round(yield_rate, 2))
    }

@router.get("/yield-trend")
def get_yield_trend(
    start_date: Optional[str] = None, end_date: Optional[str] = None,
    shift: Optional[str] = None, process: Optional[str] = None,
    lenh: Optional[str] = None,
    db: Session = Depends(database.get_db)
):
    df = parse_ipqc_data(db, start_date, end_date, shift, process, lenh)
    if df.empty: return []
    
    def sum_defects(series):
        res = {}
        for d in series:
            if not isinstance(d, dict): continue
            for k, v in d.items():
                try:
                    res[k] = res.get(k, 0) + float(v)
                except: pass
        return res

    daily = df.groupby(['date', 'ca', 'cong_doan']).agg({
        'total_input': 'sum',
        'lens_ok': 'sum',
        'total_defects': 'sum',
        'defects': sum_defects
    }).reset_index()
    
    daily['yield_rate'] = (daily['lens_ok'] / daily['total_input'] * 100).round(2)
    daily = daily.sort_values(['date', 'ca', 'cong_doan'])
    
    # Fill NA and clean types
    daily = daily.fillna(0)
    records = daily.to_dict(orient='records')
    for r in records:
        r['date'] = str(r['date']) + ' - ' + str(r['ca'])
        for k, v in r.items():
            if pd.isna(v): r[k] = 0
            elif isinstance(v, (int, float)): r[k] = float(v) if '.' in str(v) else int(v)
    return records

@router.get("/timeframe-trend")
def get_timeframe_trend(
    start_date: Optional[str] = None, end_date: Optional[str] = None,
    shift: Optional[str] = None, process: Optional[str] = None,
    lenh: Optional[str] = None,
    db: Session = Depends(database.get_db)
):
    df = parse_ipqc_data(db, start_date, end_date, shift, process, lenh)
    if df.empty: return []
    
    # Fill empty time_frames with 'Unknown'
    df['time_frame'] = df['time_frame'].replace('', 'Unknown')
    
    def sum_defects(series):
        res = {}
        for d in series:
            if not isinstance(d, dict): continue
            for k, v in d.items():
                try:
                    res[k] = res.get(k, 0) + float(v)
                except: pass
        return res

    tf_daily = df.groupby(['date', 'ca', 'time_frame']).agg({
        'total_input': 'sum',
        'lens_ok': 'sum',
        'total_defects': 'sum',
        'defects': sum_defects
    }).reset_index()
    
    tf_daily['yield_rate'] = (tf_daily['lens_ok'] / tf_daily['total_input'] * 100).round(2)
    tf_daily = tf_daily.sort_values(['date', 'ca', 'time_frame'])
    
    tf_daily = tf_daily.fillna(0)
    records = tf_daily.to_dict(orient='records')
    for r in records:
        r['date'] = str(r['date']) + ' - ' + str(r['ca']) + ' - ' + str(r['time_frame'])
        for k, v in r.items():
            if pd.isna(v): r[k] = 0
            elif isinstance(v, (int, float)): r[k] = float(v) if '.' in str(v) else int(v)
    return records

@router.get("/process-stats")
def get_process_stats(
    start_date: Optional[str] = None, end_date: Optional[str] = None,
    shift: Optional[str] = None, lenh: Optional[str] = None,
    db: Session = Depends(database.get_db)
):
    df = parse_ipqc_data(db, start_date, end_date, shift, None, lenh)
    if df.empty: return []
    
    p_stats = df.groupby('cong_doan').agg({'total_input': 'sum', 'total_defects': 'sum'}).reset_index()
    p_stats['defect_rate'] = (p_stats['total_defects'] / p_stats['total_input'] * 100).round(2)
    p_stats = p_stats.fillna(0).sort_values('defect_rate', ascending=False)
    
    return p_stats.to_dict(orient='records')

@router.get("/recent-sheets-trend")
def get_recent_sheets_trend(
    start_date: Optional[str] = None, end_date: Optional[str] = None,
    shift: Optional[str] = None, process: Optional[str] = None,
    lenh: Optional[str] = None,
    db: Session = Depends(database.get_db)
):
    df = parse_ipqc_data(db, start_date, end_date, shift, process, lenh)
    if df.empty: return []
    
    if process and process.lower() == 'demold buyoff':
        df['sheet_id'] = df['sheet_id'].astype(str).str[:13]
        
    def sum_defects(series):
        res = {}
        for d in series:
            if not isinstance(d, dict): continue
            for k, v in d.items():
                try:
                    res[k] = res.get(k, 0) + float(v)
                except: pass
        return res

    sheet_stats = df.groupby(['sheet_id', 'cong_doan', 'mvi_person']).agg({
        'total_input': 'sum',
        'lens_ok': 'sum',
        'total_defects': 'sum',
        'date': 'max',
        'blade_name': 'max',
        'shot_blade': 'max',
        'time_frame': 'max',
        'defects': sum_defects
    }).reset_index()
    
    sheet_stats['yield_rate'] = (sheet_stats['lens_ok'] / sheet_stats['total_input'] * 100).round(2)
    sheet_stats = sheet_stats.sort_values(['date', 'sheet_id', 'cong_doan'], ascending=[False, False, True])
    
    recent_n = sheet_stats.head(30).copy()
    recent_n = recent_n.sort_values(['date', 'sheet_id'])
    
    recent_n = recent_n.fillna(0)
    records = recent_n.to_dict(orient='records')
    for r in records:
        for k, v in r.items():
            if pd.isna(v): r[k] = 0
            elif isinstance(v, (int, float)): r[k] = float(v) if '.' in str(v) else int(v)
    return records

@router.get("/filters")
def get_filters(db: Session = Depends(database.get_db)):
    df = parse_ipqc_data(db)
    base_procs = ["Demold", "Demold buyoff", "Diecut_1", "Diecut_2", "MVI check UR,OR"]
    if df.empty: return {"dates": [], "shifts": [], "processes": base_procs, "lenhs": []}
    
    procs = [str(x) for x in df['cong_doan'].unique().tolist() if x]
    
    has_mvi = any('mvi' in p.lower() for p in procs)
    procs = [p for p in procs if 'mvi' not in p.lower()]
    if has_mvi:
        procs.append("MVI check UR,OR")
        
    for bp in base_procs:
        if bp not in procs: procs.append(bp)
        
    return {
        "dates": sorted([str(x) for x in df['date'].unique().tolist() if x], reverse=True),
        "shifts": sorted([str(x) for x in df['ca'].unique().tolist() if x]),
        "processes": sorted(procs),
        "lenhs": sorted([str(x) for x in df.get('lenh', pd.Series([])).unique().tolist() if x and str(x).lower() != 'unknown'])
    }

@router.get("/replica-trend")
def get_replica_trend(
    start_date: Optional[str] = None, end_date: Optional[str] = None,
    shift: Optional[str] = None, process: Optional[str] = None,
    lenh: Optional[str] = None,
    db: Session = Depends(database.get_db)
):
    df = parse_ipqc_data(db, start_date, end_date, shift, process, lenh)
    if df.empty:
        return []
        
    def extract_replica(row):
        proc = str(row.get('cong_doan', '')).strip().lower()
        if 'diecut' in proc:
            return str(row.get('blade_name', ''))
        sheet = str(row.get('sheet_id', ''))
        if proc == 'demold':
            return sheet[5:9] if len(sheet) >= 9 else sheet
        return sheet[:13] if len(sheet) >= 13 else sheet

    def extract_shot(row):
        proc = str(row.get('cong_doan', '')).strip().lower()
        if 'diecut' in proc:
            return str(row.get('shot_blade', ''))
        sheet = str(row.get('sheet_id', ''))
        return sheet[-3:] if len(sheet) >= 3 else sheet

    def extract_rebuyoff(row):
        proc = str(row.get('cong_doan', '')).strip().lower()
        if 'diecut' in proc:
            return str(row.get('shot_blade', ''))
        return str(row.get('rebuyoff', ''))

    df['replica'] = df.apply(extract_replica, axis=1)
    df['shot'] = df.apply(extract_shot, axis=1)
    df['rebuyoff_val'] = df.apply(extract_rebuyoff, axis=1)
    
    def combine_positions(series):
        res = {}
        for d in series:
            if not isinstance(d, dict): continue
            for k, v in d.items():
                try:
                    res[str(k)] = res.get(str(k), 0) + 1
                except: pass
        return res

    def combine_defects(series):
        res = {}
        for d in series:
            if not isinstance(d, dict): continue
            for k, v in d.items():
                try:
                    res[str(k)] = res.get(str(k), 0) + int(v)
                except: pass
        return res

    def combine_fixed_positions(series):
        res = set()
        for d in series:
            if not isinstance(d, dict): continue
            for k, v in d.items():
                if "cố định" in str(v).lower():
                    res.add(str(k))
        return list(res)

    df['fixed_positions_source'] = df['defect_positions']

    grouped = df.groupby(['replica', 'shot']).agg({
        'total_input': 'sum',
        'total_defects': 'sum',
        'date': 'max',
        'rebuyoff_val': 'max',
        'defect_positions': combine_positions,
        'fixed_positions_source': combine_fixed_positions,
        'defects': combine_defects,
        'row_index': 'max'
    }).reset_index()
    grouped = grouped.rename(columns={'rebuyoff_val': 'rebuyoff', 'fixed_positions_source': 'fixed_defect_positions'})
    
    grouped['yield_lot'] = grouped.apply(
        lambda x: round(x['total_defects'] / x['total_input'] * 100, 2) if x['total_input'] > 0 else 0,
        axis=1
    )
    
    grouped = grouped.sort_values(['replica', 'shot'])
    grouped = grouped.fillna('')
    return grouped.to_dict(orient='records')

@router.get("/sheet/{sheet_id}")
def get_sheet_details(sheet_id: str, db: Session = Depends(database.get_db)):
    results = db.query(database.IPQCData).order_by(database.IPQCData.upload_date.desc()).all()
    
    ignore_keys = {'date', 'ngay', 'ngày', 'ngày tháng', 'ca', 'shift', 'công đoạn', 'cong doan', 'process', 'id', 'sheet_id', 'status', 'tổng lỗi', 'tong loi', 'total ng', 'số lượng', 'so luong', 'sample size', 'ngi kt', 'd n', 'note', 'line', 'm tiu ch', 'status (wait:0, ok:1, ng:2)', 'shot blade', 'shot_blade', 'blade name', 'blade_name', 'time frame', 'time_frame', 'khung giờ', 'khung gio', 'lệnh', 'lenh', 'lệnh sx', 'lenh sx', 'wo', 'work order'}
    
    matched_items = []
    for r in results:
        try:
            data_list = json.loads(r.raw_data)
            for item in data_list:
                item_id = item.get('ID') or item.get('id') or item.get('Sheet_ID')
                if str(item_id).strip() == sheet_id.strip():
                    matched_items.append(item)
        except Exception:
            continue
            
    if not matched_items:
        raise HTTPException(status_code=404, detail="Sheet ID not found")
        
    base_item = matched_items[0]
    is_mvi = False
    for item in matched_items:
        proc = str(item.get('Công đoạn') or item.get('công đoạn') or item.get('cong doan') or item.get('process') or '').lower()
        if 'mvi' in proc:
            is_mvi = True
            break
            
    combined_defect_positions = {}
    
    for item in matched_items:
        proc = str(item.get('Công đoạn') or item.get('công đoạn') or item.get('cong doan') or item.get('process') or '').lower()
        prefix = ''
        if is_mvi:
            if 'ur' in proc: prefix = 'ur-'
            elif 'or' in proc: prefix = 'or-'
            
        dp = item.get('defect_positions', {})
        for k, v in dp.items():
            combined_defect_positions[k] = prefix + v if prefix else v
            
    return {
        "sheet_id": base_item.get('ID') or base_item.get('id') or base_item.get('Sheet_ID'),
        "date": base_item.get('Date') or base_item.get('ngày') or base_item.get('ngay') or '1970-01-01',
        "shift": base_item.get('Ca') or base_item.get('shift') or 'Unknown',
        "time_frame": base_item.get('Time frame') or base_item.get('time_frame') or base_item.get('khung giờ') or '',
        "inspector": base_item.get('Ngi KT') or base_item.get('người kiểm tra') or base_item.get('ngi kt') or '',
        "shot_blade": base_item.get('Shot blade') or base_item.get('shot blade') or base_item.get('shot_blade') or '',
        "blade_name": base_item.get('Blade Name') or base_item.get('blade name') or base_item.get('blade_name') or '',
        "process": "MVI check UR,OR" if is_mvi else (base_item.get('Công đoạn') or base_item.get('công đoạn') or base_item.get('cong doan') or base_item.get('process') or 'Unknown'),
        "rebuyoff": base_item.get('Rebuyoff') or base_item.get('rebuyoff') or '',
        "defect_positions": combined_defect_positions,
        "mvi_person": base_item.get('mvi_person') or base_item.get('Ngi bị KT') or base_item.get('Người bị kiểm tra') or '',
        "note": base_item.get('Note') or base_item.get('note') or ''
    }
