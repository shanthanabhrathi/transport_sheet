import os
import sqlite3
from datetime import datetime
import pandas as pd

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "loading_sheets.db")


def get_connection(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path=DB_PATH):
    """Initializes SQLite database tables and applies any necessary schema migrations."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS loading_sheets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_name TEXT,
                file_hash TEXT,
                vehicle_no TEXT,
                invoice_date TEXT,
                driver_name TEXT,
                total_rows INTEGER,
                total_freight REAL,
                grand_total REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Ensure file_hash column exists if upgrading from an older table schema
        cursor.execute("PRAGMA table_info(loading_sheets)")
        cols = [c[1] for c in cursor.fetchall()]
        if "file_hash" not in cols:
            cursor.execute("ALTER TABLE loading_sheets ADD COLUMN file_hash TEXT")

        # Ensure clean schema for loading_sheet_items (drop obsolete duplicate columns)
        cursor.execute("PRAGMA table_info(loading_sheet_items)")
        item_cols = [c[1] for c in cursor.fetchall()]
        if item_cols:
            old_duplicate_cols = ['Station', 'LR_No', 'Art', 'Frt_Amt', 'Crs', 'Total', 'Single_Letter']
            for old_c in old_duplicate_cols:
                if old_c in item_cols:
                    try:
                        cursor.execute(f'ALTER TABLE loading_sheet_items DROP COLUMN "{old_c}"')
                    except Exception:
                        pass

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_loading_sheets_hash ON loading_sheets (file_hash)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_loading_sheets_veh_date ON loading_sheets (vehicle_no, invoice_date)")
        conn.commit()


def check_duplicate(file_hash=None, vehicle_no=None, invoice_date=None, db_path=DB_PATH):
    """Checks if the exact same PDF (by hash) or loading sheet (by vehicle_no + invoice_date) already exists."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.cursor()

        # 1. Match by exact PDF SHA-256 hash
        if file_hash:
            cursor.execute("""
                SELECT id, vehicle_no, invoice_date, driver_name, total_rows, total_freight, grand_total, file_name, created_at
                FROM loading_sheets
                WHERE file_hash = ?
                ORDER BY id DESC LIMIT 1
            """, (file_hash,))
            row = cursor.fetchone()
            if row:
                return {
                    "id": row[0],
                    "vehicle_no": row[1] if row[1] else "Unknown",
                    "invoice_date": row[2] if row[2] else "Unknown",
                    "driver_name": row[3] if row[3] else "None",
                    "total_rows": row[4],
                    "total_freight": row[5],
                    "grand_total": row[6],
                    "file_name": row[7],
                    "created_at": row[8],
                    "reason": "Exact same PDF file was already uploaded previously."
                }

        # 2. Match by Vehicle Number & Invoice Date
        if vehicle_no and invoice_date:
            cursor.execute("""
                SELECT id, vehicle_no, invoice_date, driver_name, total_rows, total_freight, grand_total, file_name, created_at
                FROM loading_sheets
                WHERE vehicle_no = ? AND invoice_date = ?
                ORDER BY id DESC LIMIT 1
            """, (vehicle_no, invoice_date))
            row = cursor.fetchone()
            if row:
                return {
                    "id": row[0],
                    "vehicle_no": row[1],
                    "invoice_date": row[2],
                    "driver_name": row[3] if row[3] else "None",
                    "total_rows": row[4],
                    "total_freight": row[5],
                    "grand_total": row[6],
                    "file_name": row[7],
                    "created_at": row[8],
                    "reason": f"A loading sheet for Vehicle '{vehicle_no}' on Date '{invoice_date}' is already in the database."
                }

    return None


def check_existing_sheet(vehicle_no, invoice_date, db_path=DB_PATH):
    """Backwards-compatible alias for duplicate checking by vehicle and invoice date."""
    return check_duplicate(vehicle_no=vehicle_no, invoice_date=invoice_date, db_path=db_path)


def save_loading_sheet(df, vehicle_no, invoice_date, driver_name, file_name, file_hash="", replace_existing=False, db_path=DB_PATH):
    """Saves sheet summary and detailed items into SQLite."""
    init_db(db_path)
    total_rows = len(df)
    total_freight = float(pd.to_numeric(df.get("Frt.Amt.", df.get("Frt_Amt", 0)), errors="coerce").fillna(0).sum())
    total_crs = float(pd.to_numeric(df.get("Crs.", df.get("Crs", 0)), errors="coerce").fillna(0).sum())
    if "Total" in df.columns:
        grand_total = float(pd.to_numeric(df["Total"], errors="coerce").fillna(0).sum())
    else:
        grand_total = total_freight + total_crs

    existing = check_duplicate(file_hash=file_hash, vehicle_no=vehicle_no, invoice_date=invoice_date, db_path=db_path)
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        if existing and replace_existing:
            old_id = existing["id"]
            cursor.execute("DELETE FROM loading_sheet_items WHERE sheet_id = ?", (old_id,))
            cursor.execute("DELETE FROM loading_sheets WHERE id = ?", (old_id,))

        cursor.execute("""
            INSERT INTO loading_sheets 
            (file_name, file_hash, vehicle_no, invoice_date, driver_name, total_rows, total_freight, grand_total, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            file_name,
            file_hash,
            vehicle_no,
            invoice_date,
            driver_name,
            total_rows,
            total_freight,
            grand_total,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        sheet_id = cursor.lastrowid

        # Insert detailed item rows
        items_df = df.copy()
        items_df.insert(0, "sheet_id", sheet_id)
        items_df.columns = [str(c).strip() for c in items_df.columns]

        # Ensure only clean columns are stored
        desired_order = ['sheet_id', 'SNO', 'Station_ID', 'Consignee', 'LR No.', 'Art.', 'Frt.Amt.', 'Crs.', 'Paid', 'GST']
        cols_to_save = [c for c in desired_order if c in items_df.columns]
        items_df = items_df[cols_to_save]

        # Dynamically add any missing columns in loading_sheet_items table
        cursor.execute("PRAGMA table_info(loading_sheet_items)")
        existing_cols = {col[1] for col in cursor.fetchall()}
        if existing_cols:
            for col in items_df.columns:
                if col not in existing_cols:
                    cursor.execute(f'ALTER TABLE loading_sheet_items ADD COLUMN "{col}" TEXT')

        items_df.to_sql("loading_sheet_items", conn, if_exists="append", index=False)

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_items_sheet_id ON loading_sheet_items (sheet_id)")
        conn.commit()

    return sheet_id


def get_all_sheets(search_text=None, db_path=DB_PATH):
    """Retrieves all loading sheet records, optionally filtered by vehicle number or driver."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        query = """
            SELECT id, vehicle_no, invoice_date, driver_name, total_rows, total_freight, grand_total, file_name, created_at
            FROM loading_sheets
        """
        params = []
        if search_text:
            query += " WHERE vehicle_no LIKE ? OR driver_name LIKE ? OR invoice_date LIKE ? OR file_name LIKE ?"
            term = f"%{search_text.strip()}%"
            params.extend([term, term, term, term])
        query += " ORDER BY id DESC"

        df = pd.read_sql_query(query, conn, params=params)
    return df


def get_sheet_items(sheet_id, db_path=DB_PATH):
    """Retrieves items for a specific sheet_id in clean PDF column order."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        df = pd.read_sql_query("SELECT * FROM loading_sheet_items WHERE sheet_id = ?", conn, params=[sheet_id])

    # Reconcile any old column names if reading historical data
    if "Station_ID" not in df.columns and "Station" in df.columns:
        df["Station_ID"] = df["Station"]
    if "LR No." not in df.columns and "LR_No" in df.columns:
        df["LR No."] = df["LR_No"]
    if "Art." not in df.columns and "Art" in df.columns:
        df["Art."] = df["Art"]
    if "Frt.Amt." not in df.columns and "Frt_Amt" in df.columns:
        df["Frt.Amt."] = df["Frt_Amt"]
    if "Crs." not in df.columns and "Crs" in df.columns:
        df["Crs."] = df["Crs"]

    desired_order = ['SNO', 'Station_ID', 'Consignee', 'LR No.', 'Art.', 'Frt.Amt.', 'Crs.', 'Paid', 'GST']
    final_cols = [c for c in desired_order if c in df.columns]
    return df[final_cols]


def delete_sheet(sheet_id, db_path=DB_PATH):
    """Deletes a loading sheet and its items."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM loading_sheet_items WHERE sheet_id = ?", (sheet_id,))
        cursor.execute("DELETE FROM loading_sheets WHERE id = ?", (sheet_id,))
        conn.commit()


def get_db_stats(db_path=DB_PATH):
    """Returns basic summary statistics of the database."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*), COALESCE(SUM(total_rows), 0), COALESCE(SUM(total_freight), 0), COALESCE(SUM(grand_total), 0) FROM loading_sheets")
        count, rows, freight, grand = cursor.fetchone()
        return {
            "total_sheets": count,
            "total_rows": rows,
            "total_freight": freight,
            "grand_total": grand
        }
