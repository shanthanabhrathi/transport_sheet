"""Step-by-step test WITHOUT the web screen:
      python run_local.py your.pdf [DriverName]
Reads the PDF with fitz, prints the table and saves VehicleNumber_InvoiceDate.csv / .xlsx."""
import sys
import app_local as conv

pdf = sys.argv[1]
driver = sys.argv[2] if len(sys.argv) > 2 else ""

vehicle_no, date_str, base_name = conv.extract_pdf_metadata(pdf)
print(f"Vehicle: {vehicle_no} | Date: {date_str} | Base filename: {base_name}")

raw = conv.extract_table_from_pdf_direct(pdf)
print("---- STEP 1: raw table from fitz ----")
print(raw.to_string(index=False))

df = conv.process_dataframe(raw)
if driver:
    df.insert(1, "Driver_Name", driver)
print("\n---- STEP 2: after cleaning ----")
print(df.to_string(index=False))
print("\nrows:", len(df), "| freight:", df["Frt_Amt"].sum(),
      "| grand total:", df["Total"].sum(), "| stations:", df["Station"].nunique())

csv_out = f"{base_name}.csv"
xlsx_out = f"{base_name}.xlsx"
df.to_excel(xlsx_out, index=False, engine="openpyxl")
df.to_csv(csv_out, index=False, encoding="utf-8-sig")
df.to_excel("output.xlsx", index=False, engine="openpyxl")
df.to_csv("output.csv", index=False, encoding="utf-8-sig")
print(f"Saved: {csv_out} and {xlsx_out} (also updated output.csv / output.xlsx)")
