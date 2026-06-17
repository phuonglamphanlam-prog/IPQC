import sqlite3
import pandas as pd
import json

conn = sqlite3.connect('D:\\Lâm\\IPQC\\ipqc.db')
c = conn.cursor()
c.execute("SELECT raw_data FROM ipqc_results WHERE filename LIKE 'Manual_Entry_%'")
rows = c.fetchall()

all_records = []
for r in rows:
    try:
        data = json.loads(r[0])
        # Format defect_positions as string if it exists
        for item in data:
            if 'defect_positions' in item:
                item['defect_positions'] = str(item['defect_positions'])
        all_records.extend(data)
    except Exception as e:
        pass

if all_records:
    df = pd.DataFrame(all_records)
    df.to_excel('D:\\Lâm\\IPQC\\IPQC_Backup.xlsx', index=False)
    print(f"Created IPQC_Backup.xlsx with {len(all_records)} records")
else:
    print("No manual entries found")

conn.close()
