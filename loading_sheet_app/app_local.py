"""
Tamil Transport Loading Sheet Converter - LOCAL ONLY (PyMuPDF / fitz)
No Claude, no API key, no internet needed.

Run:   streamlit run app_local.py
Needs: pip install pymupdf pandas openpyxl streamlit open-tamil
"""
import os
import re
import tempfile
import hashlib
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from io import BytesIO

try:
    import pymupdf as fitz
except ImportError:
    import fitz
import pandas as pd
import streamlit as st
import database as db

# ─────────────────────────────────────────────────────────────
#  STATION MAPPING
# ─────────────────────────────────────────────────────────────
STATION_NAME_TO_ID = {
    'ஊட்டி': 903,
    'குன்னூர்': 904,
    'கிணத்துக்கடவு': 905,
    'பாலக்காடு': 906,
    'மசினகுடி': 907,
    'கோத்தகிரி': 908,
    'மேட்டுப்பாளையம்': 909,
    'சிறுமுகை': 910,
    'கூடலூர்': 911,
    'அன்னூர்': 912,
    'புளியம்பட்டி': 921,
    'மங்களம்': 913,
    'சுல்தான்பேட்டை': 914,
    'பந்தலூர்': 915,
    'இடிகரை': 916,
    'பெரியநாயக்கன்பாளையம்': 917,
    'காரமடை': 918,
    'சேத்தூர்': 919,
    'செஞ்சேரி': 920,
    'நீலகிரி': 903,
    'பீளமேடு': 2,
    'மருதமலை': 2,
    'கோவை': 2,
}

STATION_MAP = {
    'Cl;o': 'ஊட்டி',
    'ePyfphp': 'நீலகிரி',
    'Fd;Dhh;': 'குன்னூர்',
    'Fd;Dhh': 'குன்னூர்',
    'fhukil': 'காரமடை',
    'ghyf;fh': 'பாலக்காடு',
    'ghyf;fhL': 'பாலக்காடு',
    'gPsnkL': 'பீளமேடு',
    'kUjki': 'மருதமலை',
    'kUjkiy': 'மருதமலை',
    'nfhit': 'கோவை',
    'nfhj;jfp': 'கோத்தகிரி',
    'nfhj;jfphp': 'கோத்தகிரி',
    'nkl;Lg;': 'மேட்டுப்பாளையம்',
    'nkl;Lg;ghisa': 'மேட்டுப்பாளையம்',
    'nkl;Lg;ghisak;': 'மேட்டுப்பாளையம்',
    'TlYhh;': 'கூடலூர்',
}

def decode_station(s):
    if not s or not str(s).strip():
        return ""
    clean = str(s).strip()
    if clean in STATION_MAP:
        return STATION_MAP[clean]
    for k, v in STATION_MAP.items():
        if k in clean:
            return v
    return clean_decode_bamini(clean)

STATION_VARIATIONS = {
    'ஊட்டி': ['ஊட்டி', 'ஊட்டீ', 'உட்டி', 'ஊடி'],
    'குன்னூர்': ['குன்னூர்', 'குன்னுர்', 'கூன்னூர்', 'Fd;Dhh;', 'Fd;Dhh'],
    'கிணத்துக்கடவு': ['கிணத்துக்கடவு', 'கிணத்துகடவு', 'கிணத்துக்கடவூ'],
    'பாலக்காடு': ['பாலக்காடு', 'பாலக்கா', 'பாலக்காட்', 'பாளக்காடு', 'ghyf;fh'],
    'மசினகுடி': ['மசினகுடி', 'மசினாகுடி', 'மாசினகுடி'],
    'கோத்தகிரி': ['கோத்தகி', 'கோத்தகிரி', 'கோதகிரி', 'கோத்தகிரீ'],
    'மேட்டுப்பாளையம்': ['மேட்டுப்', 'மேட்டுப்பாளையம்', 'மேட்டுப்பாளையம', 'மேட்டுபாளையம்', 'nkl;Lg;', 'nkl;Lg;ghisak;'],
    'சிறுமுகை': ['சிறுமுகை', 'சிறுமுகய்', 'சிறூமுகை'],
    'கூடலூர்': ['கூடலூர்', 'கூடலுர்', 'கூடலூர'],
    'அன்னூர்': ['அன்னூர்', 'அன்னுர்', 'அன்னூர'],
    'புளியம்பட்டி': ['புளியம்பட்டி', 'புளியம்ப', 'புளியம்பட்டீ', 'புளியாம்பட்டி', 'g[";irg['],
    'மங்களம்': ['மங்களம்', 'மங்களம', 'மாங்களம்'],
    'சுல்தான்பேட்டை': ['சுல்தான்பேட்டை', 'சுல்தான்பேட்டய்', 'சுல்தானபேட்டை'],
    'பந்தலூர்': ['பந்தலூர்', 'பந்தலுர்', 'பந்தலூர'],
    'இடிகரை': ['இடிகரை', 'இடிகரய்', 'இடிக்கரை'],
    'பெரியநாயக்கன்பாளையம்': ['பெரியநாயக்கன்பாளையம்', 'பெரியநாய', 'பெரியநாயக்கன்பாளையம', 'பெரிய நாயக்கன்பாளையம்'],
    'காரமடை': ['காரமடை', 'காரமடய்', 'காரமடயி', 'fhukil'],
    'சேத்தூர்': ['சேத்தூர்', 'சேத்துர்', 'சேத்தூர'],
    'செஞ்சேரி': ['செஞ்சேரி', 'செஞ்சேரீ', 'செஞ்சேர்'],
}

# Stations not in the dictionary (Coimbatore) get this ID
DEFAULT_STATION_ID = 2

# Coimbatore appears in many forms (Bamini raw text 'nfhit' = கோவை) -> always ID 2
COIMBATORE_NAMES = {
    'கோவை', 'கோயம்புத்தூர்', 'coimbatore', 'cbe', 'nfhit', 'nfha;k;g[j;J}h;',
}


def normalize_tamil_text(text):
    if pd.isna(text) or text == '' or str(text).strip() == 'nan':
        return ''
    text = unicodedata.normalize('NFC', str(text).strip())
    text = re.sub('[​‌‍ ﻿⁠]', '', text)
    text = re.sub(r'\s+', ' ', text)
    text = text.replace('.', '').replace(',', '').replace(':', '')
    return text.strip()


def calculate_similarity(a, b):
    return SequenceMatcher(None, a, b).ratio()


def find_best_station_match(station_name, confidence_threshold=0.85):
    """Returns (station_id, matched_name, score) or (None, None, score)."""
    if not station_name:
        return None, None, 0.0
    norm = normalize_tamil_text(station_name)
    if not norm:
        return None, None, 0.0

    if norm.lower() in COIMBATORE_NAMES or norm in COIMBATORE_NAMES:
        return DEFAULT_STATION_ID, 'Coimbatore', 1.0

    if norm in STATION_NAME_TO_ID:
        return STATION_NAME_TO_ID[norm], norm, 1.0

    for base, variations in STATION_VARIATIONS.items():
        for v in variations:
            if normalize_tamil_text(v) == norm:
                return STATION_NAME_TO_ID[base], v, 1.0

    best_id, best_name, best_score = None, None, 0.0
    for key, sid in STATION_NAME_TO_ID.items():
        score = calculate_similarity(norm, normalize_tamil_text(key))
        if score > best_score:
            best_id, best_name, best_score = sid, key, score
    for base, variations in STATION_VARIATIONS.items():
        for v in variations:
            score = calculate_similarity(norm, normalize_tamil_text(v))
            if score > best_score:
                best_id, best_name, best_score = STATION_NAME_TO_ID[base], f"{base} (via {v})", score

    if best_score >= confidence_threshold:
        return best_id, best_name, best_score
    return None, None, best_score


# ─────────────────────────────────────────────────────────────
#  LOCAL PDF PARSER (fitz only)
# ─────────────────────────────────────────────────────────────
# (column name, x position where the column STARTS, in PDF points)
# Change these numbers if your PDF layout is different.
LOCAL_COLUMNS_LANDSCAPE = [
    ("SNO", 0), ("Station_ID", 80), ("Station", 140), ("Consignee", 300),
    ("LR_No", 480), ("Art", 535), ("Frt_Amt", 575), ("Crs", 625),
    ("Total", 665), ("Paid", 710), ("GST", 760),
]

LOCAL_COLUMNS_PORTRAIT = [
    ("SNO", 0), ("Station", 50), ("Consignee", 102),
    ("LR_No", 255), ("Single_Letter", 310), ("Art", 325),
    ("Frt_Amt", 355), ("Crs", 412), ("Paid", 470), ("GST", 535),
]

ROW_TOLERANCE = 8  # words whose y differs by less than this are in the same row


def _read_words_fitz(pdf_path):
    """STEP 1 - fitz reads every word with its position: (x, y_middle, text, page)."""
    doc = fitz.open(pdf_path)
    words = []
    for page_no, page in enumerate(doc):
        for w in page.get_text("words"):  # (x0, y0, x1, y1, text, block, line, word_no)
            if str(w[4]).strip():
                words.append((w[0], (w[1] + w[3]) / 2, str(w[4]), page_no))
    doc.close()
    return words


def _drop_shifted_copy(words):
    """Some PDFs contain the whole table twice (second copy shifted sideways).
    Detect the common sideways shift and remove the shifted copy."""
    index = {}
    for x, y, t, pg in words:
        index.setdefault((t, round(y), pg), []).append(x)
    shifts = Counter()
    for xs in index.values():
        for a in xs:
            for b in xs:
                if b > a + 5:
                    shifts[round(b - a)] += 1
    if not shifts:
        return words
    dx, count = shifts.most_common(1)[0]
    if count < 0.4 * len(words):  # no clear duplicate layer
        return words
    kept = []
    for x, y, t, pg in words:
        if any(abs(b - (x + dx)) <= 1.5 for b in index[(t, round(y), pg)]):
            continue  # a twin sits dx to the right -> this is the copy
        kept.append((x, y, t, pg))
    return kept


def extract_table_from_pdf_direct(pdf_path):
    """PDF -> raw DataFrame using only fitz. Same-y words = one row,
    x position decides the column."""
    doc = fitz.open(pdf_path)
    page_width = doc[0].rect.width if len(doc) > 0 else 612
    doc.close()

    active_columns = LOCAL_COLUMNS_PORTRAIT if page_width < 700 else LOCAL_COLUMNS_LANDSCAPE

    def col_of(x):
        name = active_columns[0][0]
        for col, start in active_columns:
            if x >= start:
                name = col
        return name

    words = _drop_shifted_copy(_read_words_fitz(pdf_path))

    # STEP 2 - group words into rows by y
    rows = []
    for pg in sorted({w[3] for w in words}):
        page_words = sorted([w for w in words if w[3] == pg], key=lambda w: w[1])
        current, last_y = [], None
        for x, y, t, _ in page_words:
            if last_y is not None and abs(y - last_y) > ROW_TOLERANCE:
                rows.append(current)
                current = []
            current.append((x, t))
            last_y = y
        if current:
            rows.append(current)

    # STEP 3 - x position decides the column
    records = []
    for row in rows:
        rec = {name: "" for name, _ in active_columns}
        for x, t in sorted(row, key=lambda item: item[0]):
            col = col_of(x)
            rec[col] = (rec[col] + " " + t).strip()
        records.append(rec)

    df = pd.DataFrame(records, columns=[n for n, _ in active_columns])
    df = df[df["SNO"].str.fullmatch(r"\d+")].reset_index(drop=True)  # header rows disappear

    # Station: prefer the numeric Station ID printed in the PDF, else the Tamil name
    if "Station_ID" in df.columns:
        df["Station"] = [sid if str(sid).strip().isdigit() else name
                         for sid, name in zip(df["Station_ID"], df["Station"])]
    if "Single_Letter" not in df.columns:
        df["Single_Letter"] = ""
    for c in ["Art", "Frt_Amt", "Crs", "Total", "Paid", "GST"]:
        if c not in df.columns:
            df[c] = ""

    return df[["SNO", "Station", "Consignee", "LR_No", "Single_Letter",
               "Art", "Frt_Amt", "Crs", "Total", "Paid", "GST"]]


# ─────────────────────────────────────────────────────────────
#  CLEANING STEPS
# ─────────────────────────────────────────────────────────────
def fix_sno_column(df):
    """Make SNO a clean 1, 2, 3 ... sequence."""
    if 'SNO' not in df.columns:
        df.insert(0, 'SNO', range(1, len(df) + 1))
        return df
    sno = pd.to_numeric(df['SNO'], errors='coerce')
    valid = not sno.isna().any()
    if valid:
        ints = sno.astype(int).tolist()
        valid = all(ints[i] == ints[i - 1] + 1 for i in range(1, len(ints)))
    df['SNO'] = sno.astype(int) if valid else list(range(1, len(df) + 1))
    return df


def fill_empty_station_names(df):
    """Empty Station cell -> copy the station from the row above."""
    if 'Station' not in df.columns:
        return df
    last_station = ""
    col = df.columns.get_loc('Station')
    for i in range(len(df)):
        raw = df.iloc[i]['Station']
        cur = str(raw).strip()
        if not cur or cur in ('nan', 'None'):
            if last_station:
                df.iloc[i, col] = last_station
        else:
            last_station = cur
    return df


def add_station_id_column(df):
    """Maps Station to numeric Station_ID and removes the Tamil Station name column."""
    if 'Station' not in df.columns:
        return df
    station_ids = df['Station'].map(STATION_NAME_TO_ID).fillna(DEFAULT_STATION_ID).astype(int)
    pos = df.columns.get_loc('Station')
    df.insert(pos, 'Station_ID', station_ids)
    df = df.drop(columns=['Station'])
    return df


def add_total_column(df):
    """Computes Total = Frt_Amt + Crs (or Frt_Amt if no Crs)."""
    if 'Total' in df.columns:
        df = df.drop(columns=['Total'])
    if 'Frt_Amt' in df.columns:
        frt = pd.to_numeric(df['Frt_Amt'], errors='coerce').fillna(0)
        crs = pd.to_numeric(df['Crs'], errors='coerce').fillna(0) if 'Crs' in df.columns else 0
        total = frt + crs
        pos = df.columns.get_loc('Crs') + 1 if 'Crs' in df.columns else df.columns.get_loc('Frt_Amt') + 1
        df.insert(pos, 'Total', total)
    return df


def merge_lr_columns(df):
    """Merge LR_No + Single_Letter into one value like '7255 Z'."""
    if 'LR_No' not in df.columns:
        return df
    if 'Single_Letter' not in df.columns:
        df['Single_Letter'] = ''
    df['LR_No'] = df['LR_No'].astype(object)
    col = df.columns.get_loc('LR_No')

    for i in range(len(df)):
        lr = str(df.iloc[i]['LR_No']).strip()
        letter = str(df.iloc[i]['Single_Letter']).strip()
        lr = '' if lr == 'nan' else lr
        letter = '' if letter == 'nan' else letter

        stuck = re.match(r'^(\d+)\s*([A-Za-z])$', lr)  # "7255Z" -> 7255 + Z
        if stuck:
            lr = stuck.group(1)
            if not letter:
                letter = stuck.group(2).upper()

        df.iloc[i, col] = f"{lr} {letter}".strip()

    return df.drop('Single_Letter', axis=1)


def transform_paid_column(df):
    """Keep Paid as printed in the PDF (e.g. AC, 600.00, 480.00, or blank)."""
    if 'Paid' not in df.columns:
        return df
    df['Paid'] = df['Paid'].fillna('').astype(str).str.strip()
    df['Paid'] = df['Paid'].replace({'nan': '', 'None': '', 'NAN': ''})
    return df


BAMINI_CHARMAP = {
    "வு10": "வூ",
    "பு10": "பூ",
    "யு10": "யூ",
    "nfs": "கௌ",
    "Nfh": "கோ",
    "nfh": "கொ",
    "nqs": "ஙௌ",
    "Nqh": "ஙோ",
    "nqh": "ஙொ",
    "nrs": "சௌ",
    "Nrh": "சோ",
    "nrh": "சொ",
    "n[s": "ஜௌ",
    "N[h": "ஜோ",
    "n[h": "ஜொ",
    "nQs": "ஞௌ",
    "NQh": "ஞோ",
    "nQh": "ஞொ",
    "nls": "டௌ",
    "Nlh": "டோ",
    "nlh": "டொ",
    "nzs": "ணௌ",
    "Nzh": "ணோ",
    "nzh": "ணொ",
    "njs": "தௌ",
    "Njh": "தோ",
    "njh": "தொ",
    "nes": "நௌ",
    "Neh": "நோ",
    "neh": "நொ",
    "nds": "னௌ",
    "Ndh": "னோ",
    "ndh": "னொ",
    "ngs": "பௌ",
    "Ngh": "போ",
    "ngh": "பொ",
    "nks": "மௌ",
    "Nkh": "மோ",
    "nkh": "மொ",
    "nas": "யௌ",
    "Nah": "யோ",
    "nah": "யொ",
    "nus": "ரௌ",
    "Nuh": "ரோ",
    "nuh": "ரொ",
    "nys": "லௌ",
    "Nyh": "லோ",
    "nyh": "லொ",
    "nss": "ளௌ",
    "Nsh": "ளோ",
    "nsh": "ளொ",
    "ntt": "வௌ",
    "Nth": "வோ",
    "nth": "வொ",
    "noo": "ழௌ",
    "Noh": "ழோ",
    "noh": "ழொ",
    "nws": "றௌ",
    "Nwh": "றோ",
    "nwh": "றொ",
    "n``": "ஹௌ",
    "N`h": "ஹோ",
    "n`h": "ஹொ",
    "n\\s": "ஷௌ",
    "N\\h": "ஷோ",
    "n\\h": "ஷொ",
    "n]s": "ஸௌ",
    "N]h": "ஸோ",
    "n]h": "ஸொ",
    "G\\+": "பூ",
    "A\\+": "யூ",
    "sp": "ளி",
    "hp": "ரி",
    "hP": "ரீ",
    "uP": "ரீ",
    "u;": "ர்",
    "h;": "ர்",
    "\\+": "10",
    "fh": "கா",
    "fp": "கி",
    "fP": "கீ",
    "nf": "கெ",
    "Nf": "கே",
    "if": "கை",
    "f;": "க்",
    "qh": "ஙா",
    "qp": "ஙி",
    "qP": "ஙீ",
    "nq": "ஙெ",
    "Nq": "ஙே",
    "iq": "ஙை",
    "q;": "ங்",
    "rh": "சா",
    "rp": "சி",
    "rP": "சீ",
    "nr": "செ",
    "Nr": "சே",
    "ir": "சை",
    "r;": "ச்",
    "[h": "ஜா",
    "[p": "ஜி",
    "[P": "ஜீ",
    "[{": "ஜு",
    "[_": "ஜூ",
    "n[": "ஜெ",
    "N[": "ஜே",
    "i[": "ஜை",
    "[;": "ஜ்",
    "Qh": "ஞா",
    "Qp": "ஞி",
    "QP": "ஞீ",
    "nQ": "ஞெ",
    "NQ": "ஞே",
    "iQ": "ஞை",
    "Q;": "ஞ்",
    "lp": "டி",
    "lP": "டீ",
    "lh": "டா",
    "\\^": "டூ",
    "nl": "டெ",
    "Nl": "டே",
    "il": "டை",
    "l;": "ட்",
    "zh": "ணா",
    "zp": "ணி",
    "zP": "ணீ",
    "Zh": "ணூ",
    "Z}": "ணூ",
    "nz": "ணெ",
    "Nz": "ணே",
    "iz": "ணை",
    "z;": "ண்",
    "jh": "தா",
    "jp": "தி",
    "jP": "தீ",
    "Jh": "தூ",
    "J}": "தூ",
    "nj": "தெ",
    "Nj": "தே",
    "ij": "தை",
    "j;": "த்",
    "eh": "நா",
    "ep": "நி",
    "eP": "நீ",
    "E}": "நூ",
    "Eh": "நூ",
    "ne": "நெ",
    "Ne": "நே",
    "ie": "நை",
    "e;": "ந்",
    "dh": "னா",
    "dp": "னி",
    "dP": "னீ",
    "D}": "னூ",
    "Dh": "னூ",
    "nd": "னெ",
    "Nd": "னே",
    "id": "னை",
    "d;": "ன்",
    "gh": "பா",
    "gp": "பி",
    "gP": "பீ",
    "ng": "பெ",
    "Ng": "பே",
    "ig": "பை",
    "g;": "ப்",
    "kh": "மா",
    "kp": "மி",
    "kP": "மீ",
    "nk": "மெ",
    "Nk": "மே",
    "ik": "மை",
    "k;": "ம்",
    "ah": "யா",
    "ap": "யி",
    "aP": "யீ",
    "A+": "யூ",
    "na": "யெ",
    "Na": "யே",
    "ia": "யை",
    "a;": "ய்",
    "uh": "ரா",
    "up": "ரி",
    "nu": "ரெ",
    "Nu": "ரே",
    "iu": "ரை",
    "yh": "லா",
    "yp": "லி",
    "yP": "லீ",
    "Yh": "லூ",
    "Y}": "லூ",
    "ny": "லெ",
    "Ny": "லே",
    "iy": "லை",
    "y;": "ல்",
    "sh": "ளா",
    "sP": "ளீ",
    "Sh": "ளூ",
    "ns": "ளெ",
    "Ns": "ளே",
    "is": "ளை",
    "s;": "ள்",
    "th": "வா",
    "tp": "வி",
    "tP": "வீ",
    "nt": "வெ",
    "Nt": "வே",
    "it": "வை",
    "t;": "வ்",
    "oh": "ழா",
    "op": "ழி",
    "oP": "ழீ",
    "\\*": "ழூ",
    "no": "ழெ",
    "No": "ழே",
    "io": "ழை",
    "o;": "ழ்",
    "wh": "றா",
    "wp": "றி",
    "wP": "றீ",
    "Wh": "றூ",
    "W}": "றூ",
    "nw": "றெ",
    "Nw": "றே",
    "iw": "றை",
    "w;": "ற்",
    "`h": "ஹா",
    "`p": "ஹி",
    "`P": "ஹீ",
    "n`": "ஹெ",
    "N`": "ஹே",
    "i`": "ஹை",
    "`;": "ஹ்",
    "\\h": "ஷா",
    "\\p": "ஷி",
    "\\P": "ஷீ",
    "n\\": "ஷெ",
    "N\\": "ஷே",
    "i\\": "ஷை",
    "\\;": "ஷ்",
    "]h": "ஸா",
    "]p": "ஸி",
    "]P": "ஸீ",
    "n]": "ஸெ",
    "N]": "ஸே",
    "i]": "ஸை",
    "];": "ஸ்",
    "xs": "ஔ",
    "H": "ர்",
    "F": "கு",
    "$": "கூ",
    "f": "க",
    "q": "ங",
    "R": "சு",
    "#": "சூ",
    "r": "ச",
    "[": "ஜ",
    "Q": "ஞ",
    "b": "டி",
    "B": "டீ",
    "L": "டு",
    "l": "ட",
    "Z": "ணு",
    "z": "ண",
    "J": "து",
    "j": "த",
    "E": "நு",
    "e": "ந",
    "D": "னு",
    "d": "ன",
    "G": "பு",
    "g": "ப",
    "K": "மு",
    "%": "மூ",
    "k": "ம",
    "A": "யு",
    "a": "ய",
    "U": "ரு",
    "&": "ரூ",
    "u": "ர",
    "Y": "லு",
    "y": "ல",
    "S": "ளு",
    "s": "ள",
    "t": "வ",
    "O": "ழு",
    "o": "ழ",
    "W": "று",
    "w": "ற",
    "`": "ஹ",
    "\\": "ஷ",
    "]": "ஸ",
    "m": "அ",
    "M": "ஆ",
    "<": "ஈ",
    "c": "உ",
    "C": "ஊ",
    "v": "எ",
    "V": "ஏ",
    "I": "ஐ",
    "x": "ஒ",
    "X": "ஓ",
    "/": "ஃ",
    "=": "ஸ்ரீ",
    "T": "வு",
    "–": "-",
    ",": "இ",
    ">": ","
}

def decode_bamini(text):
    """Converts legacy Bamini-font ASCII text to modern Tamil Unicode UTF-8.
    100 percent standalone pure-Python decoder - ZERO external library dependencies required!"""
    if not text or not isinstance(text, str):
        return text

    s = text.strip()

    # 1. Pre-clean known whole-word, prefix, and font ligatures
    s = s.replace('iA', 'ஹை ')
    s = s.replace('ngf;', 'பேக்')
    s = s.replace('Ml;nlh', 'ஆட்டோ')
    s = s.replace('et;fhh;', 'நவகார்')
    s = s.replace('fhpk;', 'கரீம்')
    s = s.replace('!;nghh;!; \\', 'ஸ்போர்ட்ஸ்')
    s = s.replace('!;nghh;!;', 'ஸ்போர்ட்ஸ்')
    s = s.replace('!;nlhh;', 'ஸ்டோர்ஸ்')
    s = s.replace('!;nl', 'ஸ்டோர்')
    s = s.replace('!;ngh;', 'ஸ்போர்ட்ஸ்')
    s = s.replace('!;n', 'ஸ்டோர்')
    s = s.replace("onuo';", 'டிரேடிங்')
    s = s.replace("khh;bfl;o';", 'மார்க்கெட்டிங்')
    s = s.replace("khh;f;bfl;o';", 'மார்க்கெட்டிங்')
    s = s.replace('ouhd;!;kprd;', 'டிரான்ஸ்மிஷன்')
    s = s.replace('ouhf;lh;', 'டிராக்டர்')
    s = s.replace('khUtp', 'மாருதி')
    s = s.replace('ma;adh;', 'அய்யனார்')
    s = s.replace('jdk;', 'தனம்')
    s = s.replace('ghyh#p', 'பாலாஜி')
    s = s.replace('fpshj;', 'கிளாத்')
    s = s.replace('Vb#d;rp', 'ஏஜென்சி')
    s = s.replace('b#d;rp', 'ஜென்சி')
    s = s.replace('b#rpkh', 'ஜெசிமா')
    s = s.replace('bkl;uhy#p', 'மெட்ராலஜி')
    s = s.replace('bkl;hpf;', 'மெட்ரிக்')
    s = s.replace('bkl;ly;', 'மெட்டல்')
    s = s.replace('Ng;gh;', 'பேப்பர்')
    s = s.replace('khh;f;bfl;', 'மார்க்கெட்')
    s = s.replace('Ahh;Lnth;', 'ஹார்ட்வேர்')
    s = s.replace('vz;lh;gpiur!;', 'என்டர்பிரைசஸ்')
    s = s.replace("k';fs", 'மங்கள')
    s = s.replace('epa[', 'நியூ ')
    s = s.replace('g{i', 'பூஜா')
    s = s.replace('g{', 'பூ')
    s = s.replace('g[', 'பு')
    s = s.replace('t[', 'வு')
    s = s.replace('a[', 'யு')
    s = s.replace('f;a{', 'க்யூ')
    s = s.replace('Ul;!;', 'ரூட்ஸ்')
    s = s.replace('l;o', 'ட்டி')
    s = s.replace("j';f", 'தங்க')
    s = s.replace("'; ", 'ங் ')
    s = s.replace("';", 'ங்')
    s = s.replace('";', 'ஞ்')
    s = s.replace('$', 'ஸ்ரீ ')
    s = s.replace(r'\;', 'ஷ்')
    s = s.replace('!;', 'ஸ்')
    s = s.replace('! ', 'ஸ் ')
    s = re.sub(r'!([a-zA-Z])', r'ஸ்\1', s)
    s = s.replace('!', 'ஸ்')
    s = s.replace('#p', 'ஜி')
    s = s.replace('#;', 'ஜ்')
    s = s.replace('#', 'ஜ')
    s = s.replace('_', 'மூ')
    s = s.replace('bgy;l;', 'பெல்ட்')
    s = s.replace('blf;', 'டெக்')
    s = s.replace('brsnl', 'செண்டே')
    s = s.replace('brd;lh;', 'சென்டர்')
    s = s.replace('brd;l', 'சென்டர்')
    s = s.replace('kAh', 'மயூரா ')
    s = s.replace('fphpnar', 'கிரியேஷன்ஸ்')
    s = s.replace('gpl;', 'பிட்')
    s = s.replace('gh;hk;', 'பாரம்')
    s = s.replace('ilhpay;', 'டயல்')
    s = s.replace('*;rpd;', 'ஆர்சின்')
    s = s.replace('nf rp', 'கே சி')

    # Convert ottrai kombu 'b' before consonant -> 'n' (standard bamini kombu)
    s = re.sub(r'b([fqrleegkaytowsdu])', r'n\1', s)

    # 2. Standalone pure-Python Bamini translation (no open-tamil required!)
    for k, v in BAMINI_CHARMAP.items():
        if k in s:
            s = s.replace(k, v)

    # 3. Post-cleanups for spelling consistency
    s = s.replace('பே;பர்', 'பேப்பர்')
    s = s.replace('ராஜ;', 'ராஜ்')
    s = s.replace('ஸ்ரீ  ', 'ஸ்ரீ ')
    s = s.replace('\\', '').strip()
    return s


def clean_decode_bamini(s):
    if not s or not str(s).strip():
        return ""
    s = str(s).strip()

    REPLACEMENTS = [
        ("mg;nghnyh kUe;jfk;", "அப்போலோ மருந்தகம்"),
        ("n# n# v!; Ml;nlh b", "ஜே ஜே எஸ் ஆட்டோ"),
        ("n# n# v!; Ml;nlh", "ஜே ஜே எஸ் ஆட்டோ"),
        ("n#hf;uh#; fk;bgdp", "ஜோக்ராஜ் கம்பெனி"),
        ("gthzp onulh;!;", "பவானி டிரேடர்ஸ்"),
        ("V.vk;.Ahh;Lnth;", "ஏ.எம்.ஹார்டுவேர்"),
        ("V.vk;.AhhL; nth;", "ஏ.எம்.ஹார்டுவேர்"),
        ("Xnkhfh nAhg;!;", "ஒமோகா ஹோம்ஸ்"),
        ("bre;jpy; Fkhh;", "செந்தில் குமார்"),
        ("khUjp g{#h !;nlhh;", "மாருதி பூஜா ஸ்டோர்"),
        ("nkhfd; !;oy;", "மோகன் ஸ்டீல்"),
        ("vd; nf v!; hpg;gd;", "என் கே எஸ் ரிப்பன்"),
        ("$ kfhtPh; vyf;l;hpf;fy;", "ஸ்ரீ மகாவீர் எலக்ட்ரிக்கல்"),
        ("lah; bkf;", "டயர் மெக்"),
        ("b# V vk; \\hg;gp'; g#", "ஜே ஏ எம் ஷாப்பிங் பஜ"),
        ("b# V vk; \\hg;gp\\'; g#", "ஜே ஏ எம் ஷாப்பிங் பஜ"),
        ("o#pl;ly; ,e;jpah", "டிஜிட்டல் இந்தியா"),
        ("etpd;", "நவீன்"),
        ("$ ghpksk; Vb#d;rp", "ஸ்ரீ பரிமளம் ஏஜென்சி"),
        ("b#a; rghp!; vyf;l;uhd", "ஜெய் சப்ரிஸ் எலக்ட்ரான"),
        ("Xhpaz;l; vz;lh;gpiur!;", "ஓரியண்ட் என்டர்பிரைசஸ்"),
        ("fphp gpurhj;", "கிரி பிரசாத்"),
        ("V gp v!; gpsh!;of;", "ஏ பி எஸ் பிளாஸ்டிக்"),
        ("V Mh; gpsh!;of;", "ஏ ஆர் பிளாஸ்டிக்"),
        ("I vk; I gpsh!;of;", "ஐ எம் ஐ பிளாஸ்டிக்"),
        ("$ yhtz;lh; blf;!;", "ஸ்ரீ லாவண்டர் டெக்ஸ்"),
        ("jdbyl;Rkp ngg;hpf;!;", "தனலெட்சுமி பேப்ரிக்ஸ்"),
        ("uj;njhh; nAz;l;Yhk;", "ரத்தோர் ஹேண்ட்லூம்"),
        ("kpjpyh", "மிதிலா"),
        ("tre;jk; !;nlhh;!;", "வசந்தம் ஸ்டோர்ஸ்"),
        ("Ahd!;o onulh;!;", "ஹானஸ்டி டிரேடர்ஸ்"),
        ("v!; nf Rfe;jhyah", "எஸ் கே சுகந்தாலயா"),
        ("gp xd; Ml;nlh !;ngh;", "பி ஒன் ஆட்டோ ஸ்பேர்"),
        ("rf;jp rg;isah;!;", "சக்தி சப்ளையர்ஸ்"),
        ("I!;th;ah ghh;kh", "ஐஸ்வர்யா பார்மா"),
        ("byl;Rkp vz;lh;gpiur!;", "லெட்சுமி என்டர்பிரைசஸ்"),
        ("mjph;!;lh vz;lh;gpiur", "அதிர்ஸ்டா என்டர்பிரைச"),
        ("$ #Kzh nkhl;lhh;", "ஸ்ரீ ஜமுனா மோட்டார்"),
        ("Ahp#hd; gpy;lh;!;", "ஹரிஜன் பில்டர்ஸ்"),
        ("tp#ah gjpg;gfk;", "விஜயா பதிப்பகம்"),
        ("mUz;", "அருண்"),
        ("uh#h ngd;rp", "ராஜா பேன்சி"),
        ("ghgh bgapd;l;", "பாபா பெயின்ட்"),
        ("= kPdhl;rp Ml;nlh V", "ஸ்ரீ மீனாட்சி ஆட்டோ ஏ"),
        ("mord; bgapz;l;!;", "அடிசன் பெயிண்ட்ஸ்"),
        ("n#nfhth ep!;rp oird;", "ஜேகோவா நிஸ்சி டிசைன்"),
        ("bfs\\pf; V#d;rp", "கௌஷிக் ஏஜன்சி"),
        ("epa[d;#; ,\\\";dpahp'; xh;f;!", "நியூஞ் இன்ஜினியரிங் ஒர்க்ஸ்"),
        ("epa[d;#; ,\\\";dpahp\\'; xh;f;!", "நியூஞ் இன்ஜினியரிங் ஒர்க்ஸ்"),
        ("epa[d;#;", "நியூஞ் இன்ஜினியரிங் ஒர்க்ஸ்"),
        ("nfhit ghh;krp", "கோவை பார்மசி"),
        ("mhpAe;j; Ml;nlh bkh", "அரிஹந்த் ஆட்டோ மொ"),
        ("v!; khh;bfl;o';", "எஸ் மார்கெட்டிங்"),
        ("lh/ng mf;r!;", "டாஃபே அக்சஸ்"),
        ("ruz;ah", "சரண்யா"),
        ("rf;uth;jp Jfps; khspif", "சக்ரவர்த்தி துகில் மாளிகை"),
        ("gunk\\;tuh V#d;rp", "பரமேஷ்வரா ஏஜன்சி"),
        ("mhpAz;l; ngg;hpf;!;", "அரிஹன்ட் பேப்ரிக்ஸ்"),
        ("$ #Kdh nkhl;lhh;!;", "ஸ்ரீ ஜமுனா மோட்டார்ஸ்"),
        ("yp';nf!;th;", "லிங்கேஸ்வர்"),
        ("$ fnz\\; Ml;nlh !", "ஸ்ரீ கணேஷ் ஆட்டோ ஸ்"),
        ("n# vk; V", "ஜே எம் ஏ"),
        ("$ Jiu rp';", "ஸ்ரீ துரை சிங்"),
        ("jpt;ah", "திவ்யா"),
        ("v!; #; Ml;nlh bkhig", "எஸ் ஜே ஆட்டோ மொபை"),
        ("g{k;Fo Vb#d;rp", "பூம்குடி ஏஜென்சி"),
        ("b#a; khUjp Ml;nlh !", "ஜெய் மாருதி ஆட்டோ ஸ்"),
        ("yp';nf\\;th; Ml;nlh bk", "லிங்கேஷ்வர் ஆட்டோ மெ"),
        ("$ Xk; rf;jp Ml;nlh", "ஸ்ரீ ஓம் சக்தி ஆட்டோ"),
        ("b#a; Ml;nlh bkhigy", "ஜெய் ஆட்டோ மொபைல்"),
        ("khpah b#duy;", "மரியா ஜெனரல்"),
        ("rFe;jyh kzp", "சகுந்தலா மணி"),
        ("l;uay; ghh;k; gpu!;", "ட்ரயல் பார்ம் பிரஸ்"),
        ("$ uhfnte;jpuh onulh", "ஸ்ரீ ராகவேந்திரா டிரேடா"),
        ("$ bry;yk; nkhl;lhh;", "ஸ்ரீ செல்லம் மோட்டார்"),
        ("V nf onulh;!;", "ஏ கே டிரேடர்ஸ்"),
        ("Ng;gh; Ml;nlh !;ngh;!", "சூப்பர் ஆட்டோ ஸ்பேர்ஸ்"),
        ("vk; v!; Mh; Ml;nlh g", "எம் எஸ் ஆர் ஆட்டோ ட"),
        ("MWKfk;", "ஆறுமுகம்"),
    ]

    for k, v in REPLACEMENTS:
        if k in s:
            s = s.replace(k, v)

    DIRECT_MAPS = [
        ("!;nlhh;", "ஸ்டோர்ஸ்"),
        ("!;nlh", "ஸ்டோர்"),
        ("!;nl", "ஸ்டோர்"),
        (r"\hg;gp';", "ஷாப்பிங்"),
        (r"\hg;gp;", "ஷாப்பிங்"),
        (r"\hg;gp", "ஷாப்பிங்"),
        (r"\hg;", "ஷாப்"),
        ("g#hh;", "பஜார்"),
        ("g#h;", "பஜார்"),
        ("g#", "பஜார்"),
        ("uhay;", "ராயல்"),
        ("bts;spa';fphp", "வெள்ளியங்கிரி"),
        ("bts;sp", "வெள்ளி"),
        ("ntsh';fd;dp", "வேளாங்கண்ணி"),
        ("mg;iyd;!;", "அப்ளையன்ஸ்"),
        (",z;l!;l;hp!;", "இண்டஸ்ட்ரீஸ்"),
        ("Uge;jh", "ரூபன்தா"),
        ("#Pty;yhp", "ஜுவல்லரி"),
        ("#Pty;yh;", "ஜுவல்லரி"),
        ("Vb#d;rp", "ஏஜென்சி"),
        ("Ml;nlh bk", "ஆட்டோ மொ"),
        ("Ml;nlh bkh", "ஆட்டோ மொ"),
        ("Ml;nlh bkhigy", "ஆட்டோ மொபைல்"),
        ("Ml;nlh", "ஆட்டோ"),
        ("onulh;!;", "டிரேடர்ஸ்"),
        ("onulh;", "டிரேடர்"),
        ("onulh", "டிரேடர்"),
        ("ghyh#p", "பாலாஜி"),
        ("mUs;", "அருள்"),
        ("nயுhல்", "ஹோல்சேல்"),
        ("ஒh", "ஒர்க்ஸ்"),
        ("புட்வொ;", "புட்வேர்"),
        ("குக்வொ;", "குக்வேர்"),
        ("வொ;ல்டு", "வேர்ல்டு"),
        ("வொல்டு", "வேர்ல்டு"),
        ("மொ;சரைஸ்", "மெர்சரைஸ்"),
        ("மொ;சரை", "மெர்சரைஸ்"),
        ("ராம்ராஐ;", "ராம்ராஜ்"),
        ("நிய{ ரொஸ்", "நியூ ரோஸ்"),
        ("ஏடிஜன்ஸ்Pஸ்", "ஏஜென்சீஸ்"),
        ("ஏடிஜன்ஸ்p", "ஏஜென்சி"),
        ("பஜhர்", "பஜார்"),
        ("சென்டர்;ரல்", "சென்ட்ரல்"),
        ("பென்சி", "ஃபேன்சி"),
        ("விர்p", "விற்பனை"),
        ("எலக்ட்ரொ", "எலக்ட்ரோ"),
        ("ஆட்டெ", "ஆட்டோ"),
        ("ஜPவல்", "ஜுவல்"),
        ("ஜPவன்", "ஜீவன்"),
        ("யார்; கிராபிக்ஸ்", "ஆர் கிராபிக்ஸ்"),
        ("யுச் ஆர்", "எச் ஆர்"),
        ("ஸ்ரீ ங்கர்", "ஸ்ரீ சங்கர்"),
    ]

    for k, v in DIRECT_MAPS:
        s = s.replace(k, v)

    # Direct replacements for common English-looking abbreviations and font artifacts
    s = s.replace('v!;', 'எஸ்')
    s = s.replace('vk;', 'எம்')
    s = s.replace('ak;', 'எம்')
    s = s.replace('vd;', 'என்')
    s = s.replace('rp ', 'சி ')
    s = s.replace('gp ', 'பி ')
    s = s.replace('nf ', 'கே ')
    s = s.replace('Mh;', 'ஆர்')
    s = s.replace('$', 'ஸ்ரீ ')
    s = s.replace("பி';", 'பிங்')
    s = s.replace("பி'", 'பிங்')

    # Word boundary initials
    s = re.sub(r'\bn#\s*', 'ஜே ', s)
    s = re.sub(r'\bb#a;\s*', 'ஜெய் ', s)
    s = re.sub(r'\bb#\s*', 'ஜே ', s)
    s = re.sub(r'\bV\b', 'ஏ', s)
    s = re.sub(r'\bI\b', 'ஐ', s)
    s = re.sub(r'\bஜே\s+h\b', 'ஜோ', s)

    # Decode standard bamini
    s = decode_bamini(s)

    # Post-cleanups for retroflex 'ழ' that should be 'டி'
    s = re.sub(r'ழப்பொ', 'டிப்போ', s)
    s = re.sub(r'பிளாஸ்ழக்', 'பிளாஸ்டிக்', s)
    s = re.sub(r'ழரெடர்[ஸ்]?', 'டிரேடர்ஸ்', s)
    s = re.sub(r'ழரெடா', 'டிரேடர்', s)
    s = re.sub(r'ழரெழஷனல்', 'டிரேடிஷனல்', s)
    s = re.sub(r'ஸ்டுழயொ', 'ஸ்டுடியோ', s)
    s = re.sub(r'பூம்கொழ', 'பூங்கொடி', s)
    s = re.sub(r'\bழ\s*எஸ்\b', 'டி எஸ்', s)
    s = re.sub(r'\bஎஸ்\s*ழ\s*ராவ்\b', 'எஸ் டி ராவ்', s)
    s = re.sub(r'\bழ\b', 'டி', s)

    # Deduplicate redundant pullis and semicolons
    s = s.replace('ஸ்்', 'ஸ்').replace('ர்்', 'ர்')
    s = re.sub(r'\s*;\s*', ' ', s)
    s = re.sub(r'\s+', ' ', s)

    s = ensure_pure_tamil_consignee(s)
    return s.strip()


ENGLISH_WORD_MAP = {
    'TRADERS': 'டிரேடர்ஸ்', 'TRADER': 'டிரேடர்',
    'STORES': 'ஸ்டோர்ஸ்', 'STORE': 'ஸ்டோர்',
    'AGENCY': 'ஏஜென்சி', 'AGENCIES': 'ஏஜென்சீஸ்',
    'AUTO': 'ஆட்டோ', 'AUTOS': 'ஆட்டோஸ்',
    'MOTORS': 'மோட்டார்ஸ்', 'MOTOR': 'மோட்டார்',
    'ENTERPRISES': 'என்டர்பிரைசஸ்', 'ENTERPRISE': 'என்டர்பிரைஸ்',
    'PHARMA': 'பார்மா', 'PHARMACY': 'பார்மசி',
    'MEDICAL': 'மெடிக்கல்', 'MEDICALS': 'மெடிக்கல்ஸ்',
    'PLASTIC': 'பிளாஸ்டிக்', 'PLASTICS': 'பிளாஸ்டிக்ஸ்',
    'TEXTILE': 'டெக்ஸ்டைல்', 'TEXTILES': 'டெக்ஸ்டைல்ஸ்',
    'COTTON': 'காட்டன்', 'SILK': 'சில்க்', 'SILKS': 'சில்க்ஸ்',
    'STEEL': 'ஸ்டீல்', 'STEELS': 'ஸ்டீல்ஸ்',
    'ELECTRICAL': 'எலக்ட்ரிக்கல்', 'ELECTRICALS': 'எலக்ட்ரிக்கல்ஸ்',
    'ELECTRONICS': 'எலக்ட்ரானிக்ஸ்', 'ELECTRONIC': 'எலக்ட்ரானிக்',
    'HARDWARE': 'ஹார்டுவேர்', 'HARDWARES': 'ஹார்டுவேர்ஸ்',
    'INDUSTRIES': 'இண்டஸ்ட்ரீஸ்', 'INDUSTRY': 'இண்டஸ்ட்ரி',
    'MARKETING': 'மார்க்கெட்டிங்',
    'DEPOT': 'டிப்போ', 'BOOK': 'புக்', 'BOOKS': 'புக்ஸ்',
    'FANCY': 'ஃபேன்சி', 'CHEMICALS': 'கெமிக்கல்ஸ்',
    'METRIC': 'மெட்ரிக்', 'METAL': 'மெட்டல்',
    'METALS': 'மெட்டல்ஸ்', 'ROYAL': 'ராயல்',
    'MODERN': 'மாடர்ன்', 'CENTRAL': 'சென்ட்ரல்',
}

ENGLISH_LETTER_MAP = {
    'A': 'ஏ', 'B': 'பி', 'C': 'சி', 'D': 'டி', 'E': 'இ',
    'F': 'எஃப்', 'G': 'ஜி', 'H': 'எச்', 'I': 'ஐ', 'J': 'ஜே',
    'K': 'கே', 'L': 'எல்', 'M': 'எம்', 'N': 'என்', 'O': 'ஓ',
    'P': 'பி', 'Q': 'கியூ', 'R': 'ஆர்', 'S': 'எஸ்', 'T': 'டி',
    'U': 'யு', 'V': 'வி', 'W': 'டபிள்யூ', 'X': 'எக்ஸ்', 'Y': 'ஒய்', 'Z': 'இசட்'
}

def ensure_pure_tamil_consignee(text):
    """Guarantees ZERO English characters or typewriter symbols remain in consignee names."""
    if not text:
        return ""
    s = str(text)
    s = s.replace('ஸ்pஸ்', 'சிஸ்').replace('pஸ்', 'சிஸ்')

    tokens = s.split()
    cleaned_tokens = []
    for token in tokens:
        clean_tok = token.strip(".,-;:!?")
        upper = clean_tok.upper()
        if upper in ENGLISH_WORD_MAP:
            cleaned_tokens.append(ENGLISH_WORD_MAP[upper])
        elif upper in ENGLISH_LETTER_MAP:
            cleaned_tokens.append(ENGLISH_LETTER_MAP[upper])
        elif re.fullmatch(r'[A-Za-z]+', clean_tok):
            letters = [ENGLISH_LETTER_MAP.get(ch.upper(), "") for ch in clean_tok]
            cleaned_tokens.append(" ".join(letters))
        else:
            token = re.sub(r'([A-Za-z])', lambda m: ENGLISH_LETTER_MAP.get(m.group(1).upper(), ""), token)
            token = re.sub(r'[;!#\\\'\$\{\}\[\]\^~_`><]', '', token)
            cleaned_tokens.append(token)
    res = " ".join(cleaned_tokens)
    res = re.sub(r'\s+', ' ', res)
    return res.strip()


def process_dataframe(df):
    """STEP 4 - all cleaning steps, in order."""
    df = fix_sno_column(df)
    if 'Station' in df.columns:
        df['Station'] = df['Station'].apply(decode_station)
    df = fill_empty_station_names(df)
    df = add_station_id_column(df)
    df = merge_lr_columns(df)
    if 'Consignee' in df.columns:
        df['Consignee'] = df['Consignee'].apply(clean_decode_bamini)
    for col in ["Art", "Frt_Amt", "Crs", "GST"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = transform_paid_column(df)

    # Rename & reorder columns to match the PDF table layout:
    # SNO, Station_ID, Consignee, LR No., Art., Frt.Amt., Crs., Paid, GST
    df = df.rename(columns={
        'LR_No': 'LR No.',
        'Art': 'Art.',
        'Frt_Amt': 'Frt.Amt.',
        'Crs': 'Crs.',
    })
    if 'Total' in df.columns:
        df = df.drop(columns=['Total'])

    desired_order = ['SNO', 'Station_ID', 'Consignee', 'LR No.', 'Art.', 'Frt.Amt.', 'Crs.', 'Paid', 'GST']
    existing_cols = [c for c in desired_order if c in df.columns]
    other_cols = [c for c in df.columns if c not in desired_order and c != 'Station']
    return df[existing_cols + other_cols]


def extract_pdf_metadata(pdf_path):
    """Extracts Vehicle Number and Invoice Date from PDF header to generate filename.
    Format: 'TN 59 BP 1269_23-11-2026'"""
    try:
        doc = fitz.open(pdf_path)
        words = doc[0].get_text("words")
        doc.close()
        text = " ".join(w[4] for w in sorted(words, key=lambda w: (w[1], w[0])))
    except Exception:
        text = ""

    veh_match = re.search(r'\b([A-Z]{2}\s*\d{1,2}\s*[A-Z]{1,3}\s*\d{4})\b', text)
    vehicle_no = ""
    if veh_match:
        vehicle_no = re.sub(r'\s+', ' ', veh_match.group(1).strip()).upper()

    date_match = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})', text)
    date_str = ""
    if date_match:
        raw_date = date_match.group(1).replace('/', '-')
        parts = raw_date.split('-')
        if len(parts) == 3:
            day, month, year = parts
            if len(year) == 2:
                year = "20" + year
            try:
                date_str = f"{int(day):02d}-{int(month):02d}-{year}"
            except ValueError:
                date_str = raw_date

    if vehicle_no and date_str:
        base_name = f"{vehicle_no}_{date_str}"
    elif vehicle_no:
        base_name = vehicle_no
    elif date_str:
        base_name = f"loading_sheet_{date_str}"
    else:
        base_name = "loading_sheet"

    return vehicle_no, date_str, base_name


def convert_pdf_local(pdf_path):
    """PDF -> finished table."""
    return process_dataframe(extract_table_from_pdf_direct(pdf_path))


# ─────────────────────────────────────────────────────────────
#  STREAMLIT SCREEN
# ─────────────────────────────────────────────────────────────
def main():
    st.set_page_config(page_title="Loading Sheet Converter", page_icon="🚚", layout="wide")
    st.title("🚚 Tamil Transport Loading Sheet Converter")
    st.caption("PDF → clean table → Excel / CSV / SQLite Database   |   Local mode: fitz only, no API, no internet")

    db.init_db()

    with st.sidebar:
        st.header("⚙️ Settings")
        driver_name = st.text_input("Driver Name", placeholder="Example: Murugan")
        auto_save_db = st.checkbox("💾 Auto-save to Database", value=True, help="Automatically save extracted data to SQLite database.")
        st.markdown("---")
        st.subheader("📍 Station ID reference")
        st.dataframe(pd.DataFrame(STATION_NAME_TO_ID.items(), columns=["Station", "ID"]),
                     height=300, hide_index=True, use_container_width=True)

    tab_upload, tab_history = st.tabs(["🚚 Upload & Convert", "🗄️ Database Records & History"])

    with tab_upload:
        uploaded = st.file_uploader("Upload loading sheet PDF", type=["pdf"])
        if uploaded is None:
            st.info("👆 Upload a PDF to start.")
        else:
            pdf_bytes = uploaded.read()
            file_hash = hashlib.sha256(pdf_bytes).hexdigest()

            # 1. Duplicate Check: Identical file content (SHA-256 Hash)
            dup_by_hash = db.check_duplicate(file_hash=file_hash)
            if dup_by_hash:
                st.error(
                    f"❌ **Duplicate PDF Error!**\n\n"
                    f"This exact PDF file (**{uploaded.name}**) has already been uploaded previously!\n\n"
                    f"• **Existing Record ID:** #{dup_by_hash['id']}\n"
                    f"• **Vehicle No:** {dup_by_hash['vehicle_no']}\n"
                    f"• **Invoice Date:** {dup_by_hash['invoice_date']}\n"
                    f"• **Driver:** {dup_by_hash['driver_name']}\n"
                    f"• **Originally Saved As:** `{dup_by_hash['file_name']}`\n"
                    f"• **Uploaded On:** {dup_by_hash['created_at']}\n\n"
                    f"⛔ *Uploading duplicate loading sheets is blocked. Please check the 'Database Records & History' tab to view or export this sheet.*"
                )
            else:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                    tmp.write(pdf_bytes)
                    pdf_path = tmp.name

                df = None
                vehicle_no, date_str, base_name = "", "", "loading_sheet"
                dup_by_meta = None
                try:
                    vehicle_no, date_str, base_name = extract_pdf_metadata(pdf_path)

                    # 2. Duplicate Check: Same Vehicle Number & Invoice Date
                    if vehicle_no and date_str:
                        dup_by_meta = db.check_duplicate(vehicle_no=vehicle_no, invoice_date=date_str)

                    if dup_by_meta:
                        st.error(
                            f"❌ **Duplicate PDF Error!**\n\n"
                            f"A loading sheet for Vehicle **{vehicle_no}** on Date **{date_str}** already exists in the database!\n\n"
                            f"• **Existing Record ID:** #{dup_by_meta['id']}\n"
                            f"• **Driver:** {dup_by_meta['driver_name']}\n"
                            f"• **Originally Saved As:** `{dup_by_meta['file_name']}`\n"
                            f"• **Uploaded On:** {dup_by_meta['created_at']}\n\n"
                            f"⛔ *Uploading duplicate loading sheets is blocked. Please check the 'Database Records & History' tab to view or export this sheet.*"
                        )
                    else:
                        with st.spinner("Reading the PDF..."):
                            df = convert_pdf_local(pdf_path)
                except Exception as e:
                    st.error(f"Could not read this PDF: {e}")
                finally:
                    if os.path.exists(pdf_path):
                        os.remove(pdf_path)

                if df is not None and not dup_by_meta:
                    if len(df) == 0:
                        st.error("No table rows found. This may be a scanned (image) PDF - "
                                 "fitz can only read PDFs that contain real text.")
                    else:
                        if driver_name:
                            df.insert(1, "Driver_Name", driver_name)

                        # Save CSV directly to disk with format: VehicleNumber_InvoiceDate.csv
                        csv_filename = f"{base_name}.csv"
                        xlsx_filename = f"{base_name}.xlsx"
                        try:
                            df.to_csv(csv_filename, index=False, encoding="utf-8-sig")
                        except Exception:
                            pass

                        # Save to database (first-time upload)
                        new_id = db.save_loading_sheet(
                            df=df,
                            vehicle_no=vehicle_no,
                            invoice_date=date_str,
                            driver_name=driver_name,
                            file_name=csv_filename,
                            file_hash=file_hash
                        )

                        st.success(f"✅ **PDF uploaded & saved successfully!** (Database Record ID: **#{new_id}**) | File: **{csv_filename}**")

                        # Display detected Vehicle Number and Invoice Date
                        info_col1, info_col2, info_col3 = st.columns(3)
                        info_col1.info(f"🚛 **Vehicle No:** {vehicle_no if vehicle_no else 'Not detected'}")
                        info_col2.info(f"📅 **Invoice Date:** {date_str if date_str else 'Not detected'}")
                        info_col3.info(f"💾 **File Name:** `{csv_filename}`")

                        m1, m2, m3, m4, m5 = st.columns(5)
                        total_art = int(pd.to_numeric(df.get('Art.', df.get('Art', 0)), errors='coerce').fillna(0).sum())
                        total_frt = float(pd.to_numeric(df.get('Frt.Amt.', df.get('Frt_Amt', 0)), errors='coerce').fillna(0).sum())
                        total_crs = float(pd.to_numeric(df.get('Crs.', df.get('Crs', 0)), errors='coerce').fillna(0).sum())
                        paid_numeric = float(pd.to_numeric(df.get('Paid', 0), errors='coerce').fillna(0).sum())
                        if 'Total' in df.columns:
                            grand_total = float(pd.to_numeric(df['Total'], errors='coerce').fillna(0).sum())
                        else:
                            grand_total = total_frt + total_crs

                        m1.metric("Items (Art)", total_art)
                        m2.metric("Total Freight", f"₹{total_frt:,.2f}")
                        m3.metric("Total Crs", f"₹{total_crs:,.2f}")
                        m4.metric("Total Paid", f"₹{paid_numeric:,.2f}")
                        m5.metric("Grand Total", f"₹{grand_total:,.2f}")

                        st.subheader("📋 Extracted data")
                        st.dataframe(df, use_container_width=True, hide_index=True)

                        buf = BytesIO()
                        df.to_excel(buf, index=False, engine="openpyxl")
                        c1, c2 = st.columns(2)
                        c1.download_button("📥 Download Excel (.xlsx)", buf.getvalue(), xlsx_filename,
                                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                           use_container_width=True)
                        c2.download_button("📥 Download CSV (.csv)", df.to_csv(index=False).encode("utf-8-sig"),
                                           csv_filename, "text/csv", use_container_width=True)

    with tab_history:
        st.subheader("🗄️ Saved Loading Sheets History")
        stats = db.get_db_stats()
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Total Saved Sheets", stats["total_sheets"])
        s2.metric("Total Items / Rows", stats["total_rows"])
        s3.metric("Total Freight", f"₹{stats['total_freight']:,.2f}")
        s4.metric("Grand Total Amount", f"₹{stats['grand_total']:,.2f}")

        st.markdown("---")
        search_query = st.text_input("🔍 Search records (by Vehicle No, Driver, Date, or File Name):", placeholder="e.g. TN 59 or 20-11-2026")

        history_df = db.get_all_sheets(search_query if search_query else None)
        if len(history_df) == 0:
            st.info("No records found in database.")
        else:
            st.dataframe(history_df, use_container_width=True, hide_index=True)

            st.markdown("### 🔍 View Sheet Details / Export")
            sheet_options = {
                f"ID #{row['id']} | {row['vehicle_no']} | Date: {row['invoice_date']} | Driver: {row['driver_name']} | ₹{row['grand_total']}": row['id']
                for _, row in history_df.iterrows()
            }
            selected_label = st.selectbox("Select a Loading Sheet to view full table:", list(sheet_options.keys()))
            selected_id = sheet_options[selected_label]

            items_df = db.get_sheet_items(selected_id)
            if items_df is not None and len(items_df) > 0:
                st.write(f"Showing **{len(items_df)} items** for record ID **#{selected_id}**:")
                st.dataframe(items_df, use_container_width=True, hide_index=True)

                # Export options for selected historical record
                hist_row = history_df[history_df["id"] == selected_id].iloc[0]
                hist_base = f"{hist_row['vehicle_no']}_{hist_row['invoice_date']}" if hist_row['vehicle_no'] else f"sheet_{selected_id}"

                hbuf = BytesIO()
                items_df.to_excel(hbuf, index=False, engine="openpyxl")
                hc1, hc2, hc3 = st.columns([1, 1, 1])
                hc1.download_button("📥 Export Excel (.xlsx)", hbuf.getvalue(), f"{hist_base}.xlsx",
                                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                    key=f"dl_xlsx_{selected_id}", use_container_width=True)
                hc2.download_button("📥 Export CSV (.csv)", items_df.to_csv(index=False).encode("utf-8-sig"),
                                    f"{hist_base}.csv", "text/csv",
                                    key=f"dl_csv_{selected_id}", use_container_width=True)
                if hc3.button("🗑️ Delete this Record", key=f"del_{selected_id}", type="secondary", use_container_width=True):
                    db.delete_sheet(selected_id)
                    st.warning(f"Deleted record ID #{selected_id} from database.")
                    st.rerun()


if __name__ == "__main__":
    if hasattr(st, "runtime") and hasattr(st.runtime, "exists") and st.runtime.exists():
        main()
    else:
        import sys
        from streamlit.web import cli as stcli
        sys.argv = ["streamlit", "run", os.path.abspath(__file__), "--browser.gatherUsageStats", "false"]
        sys.exit(stcli.main())
