from __future__ import annotations
import os
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any

from google.oauth2.service_account import Credentials
import gspread
from gspread_dataframe import set_with_dataframe

def export_csv(rows: List[Dict[str, Any]], output_dir: str = "output") -> str:
    os.makedirs(output_dir, exist_ok=True)
    df = pd.DataFrame(rows)
    path = os.path.join(output_dir, f"leads_{datetime.utcnow().date().isoformat()}.csv")
    df.to_csv(path, index=False)
    return path

def export_google_sheets(rows: List[Dict[str, Any]], sheet_id: str, tab_name: str = "SDR_Leads_Today") -> None:
    creds = Credentials.from_service_account_file("gcp_service_account.json", scopes=[
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ])
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(sheet_id)
    try:
        ws = sh.worksheet(tab_name)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=tab_name, rows=1000, cols=20)

    df = pd.DataFrame(rows)
    ws.clear()
    set_with_dataframe(ws, df)
