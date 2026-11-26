# 🚚 Tamil Transport Loading Sheet Converter

An automated, local-only Python & Streamlit application that converts legacy Tamil transport loading sheet PDFs into structured Excel (.xlsx), CSV, and SQLite database records.

---

## 🌟 Key Features

* **100% Local & Offline**: Extracts text directly using PyMuPDF (`fitz`) — no internet, Claude API, or external cloud services required.
* **Legacy Bamini Font Decoding**: High-accuracy custom font decoding pipeline that translates legacy Tamil typewriter font text into clean, modern Unicode (UTF-8).
* **Automated Data Cleaning**:
  * Accurate station code mapping (`Station_ID`) and forward-filling for blank rows.
  * Consignee name normalization (removes typewriter noise and English artifacts).
  * Robust column splitting preventing numeric overlap.
  * Correct Grand Total arithmetic (`Total Freight + Total Crs`).
* **Interactive Web Dashboard**:
  * Built with Streamlit for previewing tables, summary metric cards, and single-click Excel/CSV export.
  * Historical records view with search and duplicate detection.

---

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Application
```bash
streamlit run app_local.py
```
*Or on Windows, simply double-click **`run.bat`**.*

Open your browser at **http://localhost:8501**.
