"""
سكريبت فحص ملف البيانات
يستكشف هيكل Excel تلقائياً ويولّد إعدادات answer_engine
الاستخدام: python inspect_dataset.py
"""

import json
import os
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
EXCEL_PATH = str(_ROOT / "data" / "dataset_submission_ready.xlsx")

def inspect():
    try:
        import openpyxl
    except ImportError:
        print("❌ المكتبة openpyxl غير مثبتة. شغّل: pip install openpyxl")
        return

    if not os.path.exists(EXCEL_PATH):
        print(f"❌ الملف غير موجود: {EXCEL_PATH}")
        return

    print(f"\n📂 فحص الملف: {EXCEL_PATH}")
    print(f"   الحجم: {os.path.getsize(EXCEL_PATH) / 1024:.1f} KB\n")

    wb = openpyxl.load_workbook(EXCEL_PATH, read_only=True, data_only=True)
    print(f"=== أوراق العمل ({len(wb.sheetnames)}) ===")

    config = {}

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        print(f"\n📋 ورقة: [{sheet_name}]")

        # قراءة أول صف (الأعمدة)
        headers = []
        for row in ws.iter_rows(min_row=1, max_row=1, values_only=True):
            headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(row)]
            break

        print(f"   الأعمدة ({len(headers)}): {headers}")

        # عدّ الصفوف
        row_count = sum(1 for _ in ws.iter_rows(min_row=2)) 
        print(f"   الصفوف: ~{row_count}")

        # مثال على أول صفين
        for i, row in enumerate(ws.iter_rows(min_row=2, max_row=3, values_only=True)):
            vals = []
            for v in row:
                s = str(v)[:70] if v else ''
                vals.append(s)
            print(f"   مثال صف {i+2}: {vals}")

        # تخمين أعمدة السؤال والجواب
        q_col = next((h for h in headers if any(
            kw in h.lower() for kw in ['question', 'سؤال', 'query', 'input', 'text']
        )), headers[0] if headers else 'question')

        a_col = next((h for h in headers if any(
            kw in h.lower() for kw in ['answer', 'جواب', 'إجابة', 'response', 'output']
        )), headers[1] if len(headers) > 1 else 'answer')

        config[sheet_name] = {
            'headers': headers,
            'row_count': row_count,
            'guessed_question_col': q_col,
            'guessed_answer_col': a_col
        }
        print(f"   ✅ تخمين: سؤال='{q_col}' | جواب='{a_col}'")

    wb.close()

    # حفظ الإعدادات
    config_path = str(_ROOT / "data" / "dataset_config.json")
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    print(f"\n💾 تم حفظ الإعدادات في: {config_path}")
    print("⚠️  راجع الإعدادات وصحّح أسماء الأعمدة إن لزم")
    return config

if __name__ == '__main__':
    inspect()
