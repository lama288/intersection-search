from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
from rapidfuzz import fuzz
from pathlib import Path
import re

app = FastAPI(title="Intersection Search API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- قراءة ملف الإكسل من نفس مجلد المشروع ----
BASE_DIR = Path(__file__).resolve().parent
EXCEL_PATH = BASE_DIR / "intersection.xlsx"
df = pd.read_excel(EXCEL_PATH)

# تنظيف أسماء الأعمدة من المسافات
df.columns = [str(c).strip() for c in df.columns]

# اختيار الأعمدة تلقائيًا:
# text_col = عمود التقاطع (مثلاً: "شارع كذا / شارع كذا")
# id_col   = عمود رقم التقاطع (ID)
def pick_columns(df: pd.DataFrame):
    cols = list(df.columns)

    # حاول نلقط عمود الـ ID من الاسم
    id_col = None
    for c in cols:
        name = str(c).lower()
        if any(k in name for k in ["id", "رقم", "كود", "معرف", "اي دي", "آي دي"]):
            id_col = c
            break

    # إذا ما لقيناه، نختار أول عمود رقمي أغلبه أرقام
    if id_col is None:
        for c in cols:
            if pd.to_numeric(df[c], errors="coerce").notna().mean() > 0.8:
                id_col = c
                break

    # نختار عمود النص (التقاطع) كأول عمود غير رقمي وليس id_col
    text_col = None
    for c in cols:
        if c == id_col:
            continue
        if pd.to_numeric(df[c], errors="coerce").notna().mean() < 0.2:
            text_col = c
            break

    return text_col, id_col

TEXT_COL, ID_COL = pick_columns(df)

# تأكيد
if TEXT_COL is None or ID_COL is None:
    raise ValueError(f"تعذر تحديد الأعمدة تلقائيًا. الأعمدة الموجودة: {list(df.columns)}")

# توحيد عربي بسيط لتحسين التطابق
def normalize_ar(s: str) -> str:
    if s is None:
        return ""
    t = str(s).strip().lower()
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    t = t.replace("ى", "ي").replace("ة", "ه")
    t = t.replace("\\", "/").replace("|", "/").replace("×", "/")
    t = re.sub(r"\s+", " ", t)
    return t

@app.get("/health")
def health():
    return {"status": "ok", "text_col": TEXT_COL, "id_col": ID_COL}

@app.get("/search")
def search(text: str):
    query = normalize_ar(text)

    best_score = -1
    best_row = None

    for _, row in df.iterrows():
        candidate = normalize_ar(row[TEXT_COL])
        score = fuzz.partial_ratio(query, candidate)

        if score > best_score:
            best_score = score
            best_row = row

    if best_row is None or best_score < 55:
        return {"error": "لم يتم العثور على تقاطع مناسب"}

    return {
        "intersection_text": str(best_row[TEXT_COL]),
        "intersection_id": str(best_row[ID_COL]),
        "confidence": f"{best_score}%"
    }
