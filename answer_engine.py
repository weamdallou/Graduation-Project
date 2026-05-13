"""
محرك البحث الدلالي في قاعدة الأسئلة والأجوبة
---
📌 وصف النظام:
   هذه الوحدة جزء من شات بوت أكبر لخدمة الطلاب الصم.
   تُجيب على أسئلة القوانين والأنظمة التعليمية المحفوظة في Excel.

📌 مصدر البيانات:
   data/dataset_submission_ready.xlsx
   يُستكشف هيكله تلقائياً أو يُقرأ من data/dataset_config.json

📌 نموذج التضمين:
   paraphrase-multilingual-MiniLM-L12-v2
   يدعم العربية والإنجليزية ومتعدد اللغات
"""

import json
import logging
import os
import re

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import redis

from .paths import PROJECT_ROOT

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger(__name__)

# ========================
# مسارات الملفات
# ========================
BASE_DIR     = str(PROJECT_ROOT)
EXCEL_PATH   = os.path.join(BASE_DIR, 'data', 'dataset_submission_ready.xlsx')
CONFIG_PATH  = os.path.join(BASE_DIR, 'data', 'dataset_config.json')
CACHE_PATH   = os.path.join(BASE_DIR, 'data', 'embeddings_cache.npy')
CACHE_META   = os.path.join(BASE_DIR, 'data', 'embeddings_meta.json')

# ========================
# إعدادات البحث
# ========================
MODEL_NAME      = 'paraphrase-multilingual-MiniLM-L12-v2'
MIN_SIMILARITY  = 0.35   # الحد الأدنى للتشابه (0.0 - 1.0)
TOP_K           = 3      # عدد النتائج المقترحة عند الحاجة

# هجين FAQ + Groq (عند ضعف التشابه)
HYBRID_CONTEXT_N = int(os.getenv("HYBRID_CONTEXT_N", "5"))
ENABLE_GROQ_FALLBACK = os.getenv("ENABLE_GROQ_FALLBACK", "true").strip().lower() in (
    "1", "true", "yes", "on", "y",
)

# ========================
# إعداد Redis للتخزين المؤقت
# ========================
try:
    redis_client = redis.Redis(host='localhost', port=6379, db=0, socket_timeout=2)
    redis_client.ping()
    REDIS_AVAILABLE = True
    logger.info("✅ Redis connected for caching.")
except Exception:
    redis_client = None
    REDIS_AVAILABLE = False
    logger.info("⚠️ Redis is not available. Running without cache.")

# مرادفات بسيطة لتحسين التضمين (قوانين جامعية)
_UJ_SYNONYMS: dict[str, list[str]] = {
    "التسجيل": ["قيد الطالب", "مواد", "فصول", "خطط"],
    "تسجيل": ["قيد", "مواد"],
    "منحة": ["مساعدة مالية", "إعفاء", "دعم"],
    "الرسوم": ["تسعيرة", "رسوم دراسية"],
    "رسوم": ["تسعيرة", "رسوم دراسية"],
    "انسحاب": ["حذف المادة", "الانسحاب من المقرر"],
    "إجازة": ["تعليق الدراسة", "تأجيل"],
}


def _normalize_query_text(q: str) -> str:
    q = (q or "").strip()
    q = re.sub(r"[\u064B-\u065F\u0670]", "", q)
    q = re.sub(r"\s+", " ", q)
    return q


def _expand_query_with_synonyms(q: str) -> str:
    """يُلحق كلمات مساعدة لتحسين البحث الدلالي دون تغيير السؤال الظاهر للمستخدم."""
    qn = _normalize_query_text(q)
    if not qn:
        return qn
    extra: list[str] = []
    lowered = qn.lower()
    for key, syns in _UJ_SYNONYMS.items():
        if key in qn or key in lowered:
            extra.extend(syns)
    if not extra:
        return qn
    return qn + " " + " ".join(dict.fromkeys(extra))

# ========================
# أسماء الأعمدة الشائعة (للاستكشاف التلقائي)
# ========================
QUESTION_KEYWORDS = ['question', 'سؤال', 'query', 'input', 'text', 'q']
ANSWER_KEYWORDS   = ['answer', 'جواب', 'إجابة', 'response', 'output', 'a']
CATEGORY_KEYWORDS = ['category', 'فئة', 'تصنيف', 'type', 'topic']
SOURCE_KEYWORDS   = ['source', 'مصدر', 'document', 'وثيقة', 'file']


# ================================================================
# دوال مساعدة للاستكشاف التلقائي
# ================================================================

def _guess_column(headers: list[str], keywords: list[str], fallback: str | None = None) -> str | None:
    """
    تخمين اسم العمود من قائمة الأعمدة بناءً على كلمات مفتاحية
    """
    headers_lower = [h.lower() for h in headers]
    for kw in keywords:
        matches = [h for h, hl in zip(headers, headers_lower) if kw in hl]
        if matches:
            return matches[0]
    return fallback


def _load_config() -> dict:
    """
    تحميل إعدادات الأعمدة من dataset_config.json إن وُجد،
    وإلا يُعاد قاموس فارغ
    """
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def _discover_columns(df: pd.DataFrame) -> tuple[str, str, str | None, str | None]:
    """
    اكتشاف أعمدة السؤال والجواب تلقائياً من DataFrame
    يعيد: (عمود_السؤال, عمود_الجواب, عمود_الفئة, عمود_المصدر)
    """
    headers = list(df.columns)

    q_col  = _guess_column(headers, QUESTION_KEYWORDS, headers[0] if headers else 'question')
    a_col  = _guess_column(headers, ANSWER_KEYWORDS,   headers[1] if len(headers) > 1 else 'answer')
    cat_col = _guess_column(headers, CATEGORY_KEYWORDS)
    src_col = _guess_column(headers, SOURCE_KEYWORDS)

    logger.info(f"   اكتشاف الأعمدة → سؤال='{q_col}' | جواب='{a_col}' | فئة='{cat_col}' | مصدر='{src_col}'")
    return q_col, a_col, cat_col, src_col


# ================================================================
# محرك البحث الرئيسي
# ================================================================

class AnswerEngine:
    """
    محرك البحث الدلالي في قاعدة الأسئلة والأجوبة.

    الاستخدام:
        engine = AnswerEngine()
        result = engine.search("ما هي شروط القبول؟")
        print(result['answer'])

    يمكن دمجه كوحدة ضمن الشات بوت الرئيسي:
        from sign_lang.answer_engine import AnswerEngine
        engine = AnswerEngine()
    """

    def __init__(self):
        self.model       = None   # نموذج التضمين
        self.df          = None   # DataFrame للأسئلة والأجوبة
        self.embeddings  = None   # مصفوفة تضمينات الأسئلة
        self.q_col       = None   # اسم عمود السؤال
        self.a_col       = None   # اسم عمود الجواب
        self.cat_col     = None   # اسم عمود الفئة
        self.src_col     = None   # اسم عمود المصدر
        self.sheet_name  = None   # اسم الورقة المستخدمة
        self.ready       = False  # هل المحرك جاهز؟

        self._initialize()

    # ------------------------------------------------------------------
    def _initialize(self):
        """تهيئة المحرك: تحميل النموذج والبيانات والتضمينات"""
        try:
            # 1. تحميل نموذج التضمين
            logger.info("🔄 تحميل نموذج التضمين...")
            self.model = SentenceTransformer(MODEL_NAME)
            logger.info(f"✅ النموذج جاهز: {MODEL_NAME}")

            # 2. تحميل البيانات من Excel
            logger.info("📂 تحميل قاعدة البيانات من Excel...")
            if not self._load_data():
                return

            # 3. حساب/تحميل التضمينات
            logger.info("⚡ تجهيز التضمينات...")
            self._load_or_compute_embeddings()

            self.ready = True
            logger.info(f"✅ المحرك جاهز: {len(self.df)} سؤال محمّل من ورقة '{self.sheet_name}'")

        except Exception as e:
            logger.error(f"❌ خطأ في تهيئة المحرك: {e}", exc_info=True)

    # ------------------------------------------------------------------
    def _load_data(self) -> bool:
        """
        تحميل البيانات من Excel مع اكتشاف الأعمدة تلقائياً.
        يجرّب جميع الأوراق ويختار الأنسب (التي تحتوي أسئلة وأجوبة).
        """
        if not os.path.exists(EXCEL_PATH):
            logger.error(f"❌ ملف البيانات غير موجود: {EXCEL_PATH}")
            return False

        # قراءة إعدادات الأعمدة المحفوظة (إن وُجدت)
        saved_config = _load_config()

        try:
            xl = pd.ExcelFile(EXCEL_PATH, engine='openpyxl')
            logger.info(f"   الأوراق المتاحة: {xl.sheet_names}")

            best_df, best_sheet = None, None
            best_score = 0

            for sheet in xl.sheet_names:
                try:
                    df_tmp = xl.parse(sheet)
                    if df_tmp.empty or len(df_tmp.columns) < 2:
                        continue

                    # تنظيف أسماء الأعمدة
                    df_tmp.columns = [str(c).strip() for c in df_tmp.columns]

                    # تقييم مدى ملاءمة الورقة
                    q, a, _, _ = _discover_columns(df_tmp)
                    score = len(df_tmp.dropna(subset=[q, a]))

                    logger.info(f"   ورقة '{sheet}': {score} صف صالح")

                    # استخدام الإعدادات المحفوظة للأولوية
                    if sheet in saved_config:
                        score += 10000  # ترجيح الورقة المُعدّة مسبقاً

                    if score > best_score:
                        best_score = score
                        best_df    = df_tmp
                        best_sheet = sheet

                except Exception as e:
                    logger.warning(f"⚠️  تخطي الورقة '{sheet}': {e}")

            if best_df is None:
                logger.error("❌ لا توجد ورقة صالحة في الملف")
                return False

            self.sheet_name = best_sheet

            # تطبيق الإعدادات المحفوظة أو الاكتشاف التلقائي
            if best_sheet in saved_config:
                cfg = saved_config[best_sheet]
                self.q_col   = cfg.get('question_col')   or _guess_column(list(best_df.columns), QUESTION_KEYWORDS)
                self.a_col   = cfg.get('answer_col')     or _guess_column(list(best_df.columns), ANSWER_KEYWORDS)
                self.cat_col = cfg.get('category_col')
                self.src_col = cfg.get('source_col')
            else:
                self.q_col, self.a_col, self.cat_col, self.src_col = _discover_columns(best_df)

            # تصفية الصفوف الفارغة
            self.df = best_df.dropna(subset=[self.q_col, self.a_col]).reset_index(drop=True)

            # تحويل الأعمدة لنص
            self.df[self.q_col] = self.df[self.q_col].astype(str).str.strip()
            self.df[self.a_col] = self.df[self.a_col].astype(str).str.strip()

            logger.info(f"✅ تم تحميل {len(self.df)} سؤال من ورقة '{self.sheet_name}'")
            logger.info(f"   الأعمدة: سؤال='{self.q_col}' | جواب='{self.a_col}'")
            return True

        except Exception as e:
            logger.error(f"❌ خطأ في قراءة Excel: {e}", exc_info=True)
            return False

    # ------------------------------------------------------------------
    def _load_or_compute_embeddings(self):
        """
        تحميل التضمينات من الكاش إن كانت محدّثة،
        وإلا إعادة الحساب وحفظها للمرة القادمة
        """
        # فحص صلاحية الكاش
        if os.path.exists(CACHE_PATH) and os.path.exists(CACHE_META):
            try:
                with open(CACHE_META, 'r', encoding='utf-8') as f:
                    meta = json.load(f)
                if (meta.get('row_count') == len(self.df)
                        and meta.get('sheet') == self.sheet_name
                        and meta.get('q_col') == self.q_col):
                    cached = np.load(CACHE_PATH, allow_pickle=False)
                    if cached.shape[0] == len(self.df):
                        self.embeddings = cached
                        logger.info(f"⚡ تضمينات محمّلة من الكاش ({len(self.df)} سؤال)")
                        return
            except Exception:
                pass  # إن فشل الكاش نُعيد الحساب

        # حساب التضمينات
        logger.info(f"🧠 حساب تضمينات {len(self.df)} سؤال...")
        questions = self.df[self.q_col].tolist()
        self.embeddings = self.model.encode(
            questions,
            batch_size=128,
            show_progress_bar=True,
            normalize_embeddings=True
        )

        # حفظ الكاش
        np.save(CACHE_PATH, self.embeddings)
        with open(CACHE_META, 'w', encoding='utf-8') as f:
            json.dump({
                'row_count': len(self.df),
                'sheet': self.sheet_name,
                'q_col': self.q_col,
                'a_col': self.a_col,
                'model': MODEL_NAME
            }, f, ensure_ascii=False)
        logger.info("💾 تم حفظ التضمينات في الكاش")

    # ------------------------------------------------------------------
    def _query_similarities(self, raw_q: str, query_en_aux: str | None = None) -> np.ndarray:
        """
        تشابه جيب التمام مع أسئلة القاعدة. إن وُجد query_en_aux (سؤال إنجليزي أصلي)
        يُدمج مع التشابه العربي بأقصى قيمة لكل صف — يقلل أخطاء الاسترجاع عند واجهة English.
        """
        expanded = _expand_query_with_synonyms(raw_q)
        q_emb = self.model.encode([expanded], normalize_embeddings=True)
        sims = cosine_similarity(q_emb, self.embeddings)[0]
        aux = (query_en_aux or "").strip()
        if aux:
            en_clean = _normalize_query_text(aux)
            if en_clean:
                qe = self.model.encode([en_clean], normalize_embeddings=True)
                sims_en = cosine_similarity(qe, self.embeddings)[0]
                sims = np.maximum(sims, sims_en)
        return sims

    # ------------------------------------------------------------------
    def retrieve_contexts(
        self, query: str, k: int = 5, query_en_aux: str | None = None
    ) -> tuple[list[dict], float, int, str]:
        """
        استرجاع أفضل k سياقات (سؤال/جواب) للاستخدام مع Groq RAG.
        يعيد: (قائمة السياقات، أفضل تشابه، مؤشر الصف الأقرب، نص السياق مجمّع).
        query_en_aux: السؤال كما كتبه المستخدم بالإنجليزية (عند ui_language=en) لتحسين التطابق.
        """
        if not self.ready:
            return [], 0.0, -1, ""
        if not query or not query.strip():
            return [], 0.0, -1, ""

        raw_q = query.strip()
        sims = self._query_similarities(raw_q, query_en_aux)
        best_idx = int(np.argmax(sims))
        best_sim = float(sims[best_idx])
        order = np.argsort(sims)[::-1][:k]

        rows: list[dict] = []
        parts: list[str] = []
        for idx in order:
            rq = str(self.df.iloc[idx][self.q_col])
            ra = str(self.df.iloc[idx][self.a_col])
            rows.append(
                {
                    "question": rq,
                    "answer": ra,
                    "similarity": float(sims[idx]),
                }
            )
            parts.append(f"س: {rq}\nج: {ra}")
        block = "\n---\n".join(parts)
        return rows, best_sim, best_idx, block

    # ------------------------------------------------------------------
    def search(self, query: str, top_k: int = 1, query_en_aux: str | None = None) -> dict:
        """
        البحث عن أفضل إجابة للسؤال.

        المدخل:
            query  : نص السؤال (عادةً العربي بعد التحضير للاسترجاع)
            top_k  : عدد النتائج المطلوبة (الافتراضي 1)
            query_en_aux: السؤال الأصلي بالإنجليزية عند واجهة English — يُدمج في التشابه الدلالي

        المخرج: قاموس يحتوي على:
            success          : هل وُجدت إجابة؟
            answer           : نص الإجابة
            matched_question : السؤال الأقرب في القاعدة
            similarity       : درجة التشابه (0-1)
            category         : الفئة/التصنيف
            source           : المصدر
            query            : السؤال الأصلي
            error            : رسالة الخطأ (إن فشل)
        """
        # التحقق من جاهزية المحرك
        if not self.ready:
            return {
                'success': False,
                'error'  : 'المحرك غير جاهز — تحقق من ملف البيانات والمكتبات',
                'answer' : '', 'similarity': 0.0, 'query': query
            }

        if not query or not query.strip():
            return {
                'success': False,
                'error'  : 'السؤال فارغ',
                'answer' : '', 'similarity': 0.0, 'query': query
            }
            
        raw_q = query.strip()
        aux_key = (query_en_aux or "").strip()
        # Check Redis Cache
        cache_key = f"qa_cache:{raw_q}|{aux_key}" if aux_key else f"qa_cache:{raw_q}"
        if REDIS_AVAILABLE:
            try:
                cached = redis_client.get(cache_key)
                if cached:
                    logger.info("⚡ Returning answer from Redis cache")
                    return json.loads(cached.decode('utf-8'))
            except Exception as e:
                logger.warning(f"⚠️ Redis cache read error: {e}")

        try:
            expanded = _expand_query_with_synonyms(raw_q)

            sims = self._query_similarities(raw_q, query_en_aux)
            best_idx = int(np.argmax(sims))
            best_sim = float(sims[best_idx])

            top_idx_ranked = np.argsort(sims)[::-1][: max(HYBRID_CONTEXT_N, top_k)]

            contexts_parts: list[str] = []
            for idx in top_idx_ranked[:HYBRID_CONTEXT_N]:
                rq = self.df.iloc[idx][self.q_col]
                ra = self.df.iloc[idx][self.a_col]
                contexts_parts.append(f"س: {rq}\nج: {ra}")
            contexts_block = "\n---\n".join(contexts_parts)

            # أفضل مطابقة في قاعدة الـ FAQ
            if best_sim >= MIN_SIMILARITY:
                row = self.df.iloc[best_idx]
                result = {
                    'success'          : True,
                    'answer'           : str(row[self.a_col]),
                    'matched_question' : str(row[self.q_col]),
                    'similarity'       : best_sim,
                    'query'            : query,
                    'category'         : str(row[self.cat_col]) if self.cat_col and self.cat_col in row.index else '',
                    'source'           : str(row[self.src_col]) if self.src_col and self.src_col in row.index else '',
                    'sheet'            : self.sheet_name,
                    'answer_mode'      : 'faq',
                }
            else:
                # محاولة الإجابة الحرة عبر Groq باستخدام أفضل السياقات المسترجعة
                result = None
                if ENABLE_GROQ_FALLBACK:
                    try:
                        from .groq_integration import generate_advisory_answer, groq_available

                        if groq_available():
                            llm_answer = generate_advisory_answer(expanded, contexts_block, best_sim)
                            if llm_answer:
                                row_fallback = self.df.iloc[best_idx]
                                result = {
                                    'success'          : True,
                                    'answer'           : llm_answer,
                                    'matched_question' : str(row_fallback[self.q_col]),
                                    'similarity'       : best_sim,
                                    'query'            : query,
                                    'category'         : (
                                        str(row_fallback[self.cat_col])
                                        if self.cat_col and self.cat_col in row_fallback.index
                                        else ''
                                    ),
                                    'source'           : (
                                        str(row_fallback[self.src_col])
                                        if self.src_col and self.src_col in row_fallback.index
                                        else ''
                                    ),
                                    'sheet'            : self.sheet_name,
                                    'answer_mode'      : 'llm_augmented',
                                }
                    except Exception as ge:
                        logger.warning("⚠️ فشل مسار Groq الهجين: %s", ge)

                if result is None:
                    return {
                        'success'   : False,
                        'error'     : f'لم أجد إجابة كافية (أقرب تشابه: {best_sim:.0%})',
                        'answer'    : '',
                        'similarity': best_sim,
                        'query'     : query
                    }

            # إضافة أفضل K نتائج إن طُلب
            if top_k > 1:
                sel = top_idx_ranked[:top_k]
                rows_out = []
                for i, idx in enumerate(sel):
                    sim_i = float(sims[idx])
                    if result.get('answer_mode') == 'faq' and sim_i < MIN_SIMILARITY:
                        continue
                    rows_out.append({
                        'rank'      : len(rows_out) + 1,
                        'question'  : str(self.df.iloc[idx][self.q_col]),
                        'answer'    : str(self.df.iloc[idx][self.a_col]),
                        'similarity': sim_i
                    })
                result['top_results'] = rows_out

            # Save to Redis Cache (expire in 24 hours)
            if REDIS_AVAILABLE and result.get('success'):
                try:
                    redis_client.setex(cache_key, 86400, json.dumps(result))
                except Exception as e:
                    logger.warning(f"⚠️ Redis cache write error: {e}")

            return result

        except Exception as e:
            logger.error(f"❌ خطأ في البحث: {e}", exc_info=True)
            return {
                'success': False,
                'error'  : f'خطأ داخلي: {str(e)}',
                'answer' : '', 'similarity': 0.0, 'query': query
            }

    # ------------------------------------------------------------------
    def get_stats(self) -> dict:
        """
        إحصاءات المحرك — مفيدة للشات بوت الرئيسي لعرض معلومات المصدر
        """
        if not self.ready:
            return {'ready': False}
        return {
            'ready'       : True,
            'total_qa'    : len(self.df),
            'sheet'       : self.sheet_name,
            'q_col'       : self.q_col,
            'a_col'       : self.a_col,
            'model'       : MODEL_NAME,
            'min_similarity': MIN_SIMILARITY,
            'categories'  : (
                self.df[self.cat_col].dropna().unique().tolist()
                if self.cat_col and self.cat_col in self.df.columns else []
            )
        }


# ================================================================
# Singleton للاستخدام المباشر من app.py أو الشات بوت الرئيسي
# ================================================================
_engine_instance: AnswerEngine | None = None

def get_engine() -> AnswerEngine:
    """الحصول على نسخة واحدة مشتركة من المحرك (Singleton)"""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = AnswerEngine()
    return _engine_instance


def retrieve_for_rag(
    query_ar: str, k: int = 5, query_en_aux: str | None = None
) -> tuple[list[dict], float, int, str]:
    """واجهة مختصرة لاسترجاع السياق لـ RAG خارج الكلاس."""
    return get_engine().retrieve_contexts(query_ar, k, query_en_aux=query_en_aux)


def search_answer(query: str, top_k: int = 1, query_en_aux: str | None = None) -> dict:
    """
    دالة مُختصرة للاستخدام من app.py أو الشات بوت الرئيسي

    مثال:
        from answer_engine import search_answer
        result = search_answer("ما هي متطلبات التسجيل؟")
        if result['success']:
            print(result['answer'])
    """
    return get_engine().search(query, top_k=top_k, query_en_aux=query_en_aux)


def get_engine_stats() -> dict:
    """إحصاءات المحرك — للشات بوت الرئيسي"""
    return get_engine().get_stats()


# ================================================================
# اختبار مباشر
# ================================================================
if __name__ == '__main__':
    print("=" * 60)
    print("  🔍 اختبار محرك البحث الدلالي")
    print("=" * 60)

    engine = AnswerEngine()

    if not engine.ready:
        print("\n❌ المحرك غير جاهز. تحقق من ملف البيانات.")
        exit(1)

    stats = engine.get_stats()
    print(f"\n📊 الإحصاءات:")
    print(f"   إجمالي الأسئلة: {stats['total_qa']}")
    print(f"   الورقة المستخدمة: {stats['sheet']}")
    print(f"   أعمدة الفئات: {stats.get('categories', [])[:5]}")

    print("\n💬 أدخل سؤالاً (أو 'خروج' للإنهاء):")
    while True:
        q = input("\n❓ سؤالك: ").strip()
        if q in ('خروج', 'exit', 'quit', ''):
            break
        result = engine.search(q)
        if result['success']:
            print(f"✅ إجابة (تشابه {result['similarity']:.0%}):")
            print(f"   {result['answer']}")
            print(f"   📁 الفئة: {result.get('category', 'غير محدد')}")
        else:
            print(f"❌ {result['error']}")
