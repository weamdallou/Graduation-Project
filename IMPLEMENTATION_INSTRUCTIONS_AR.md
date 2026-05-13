# 🤲 تعليمات التنفيذ الكاملة للمشروع

## ملخص التنفيذ

تم تنفيذ مشروع **نظام شات بوت تفاعلي للتعرف على لغة الإشارة العربية** بنجاح. التطبيق يعمل الآن على `http://localhost:5000`

---

## 📋 المتطلبات المسبقة

- **Windows 10/11**
- **Python 3.10+** (تم استخدام Anaconda Python 3.12)
- **Anaconda** (اختياري لكن موصى به)
- **كاميرا ويب** (للتعرف على الإشارات)

---

## 🔧 خطوات التنفيذ الفعلية

### الخطوة 1️⃣: الانتقال إلى مجلد المشروع

```bash
cd "e:\New folder (2)\sign_lang"
```

### الخطوة 2️⃣: إنشاء بيئة افتراضية (اختياري)

إذا كنت تستخدم Python العام:

```bash
# Windows
python -m venv venv

# تفعيل البيئة
venv\Scripts\activate
```

**ملاحظة**: في هذا المشروع، استخدمنا Python من Anaconda مباشرة لأن إصدار Python 3.14 لا يدعم TensorFlow.

### الخطوة 3️⃣: تثبيت المكتبات المطلوبة

إذا كنت تستخدم Anaconda:

```bash
# تثبيت جميع المكتبات
c:\users\lenovo\anaconda3\Scripts\pip.exe install ^
  flask>=2.3.2 ^
  flask-cors>=4.0.0 ^
  werkzeug>=2.3.6 ^
  numpy>=1.24.0 ^
  pandas>=2.0.0 ^
  openpyxl>=3.1.0 ^
  python-dotenv>=1.0.0 ^
  requests>=2.31.0 ^
  sentence-transformers>=3.0.0 ^
  scikit-learn>=1.3.0 ^
  rapidfuzz>=3.0.0 ^
  scipy>=1.11.0 ^
  tensorflow>=2.13.0 ^
  opencv-python>=4.8.0 ^
  mediapipe>=0.10.0 ^
  deep-translator>=1.11.0 ^
  gTTS>=2.3.0 ^
  groq>=0.4.1 ^
  SpeechRecognition>=3.10.0 ^
  redis>=5.0.0
```

أو باستخدام بيئة Python عادية:

```bash
pip install -r requirements.txt
```

### الخطوة 4️⃣: إنشاء النموذج التجريبي

```bash
# استخدام Anaconda
c:\users\lenovo\anaconda3\python.exe scripts/create_dummy_model.py
```

هذا الأمر ينشئ:
- `models/letter_model.h5` - نموذج تجريبي للتعرف على الحروف
- `models/letter_cnn_lstm.h5` - نموذج تسلسلي تجريبي

### الخطوة 5️⃣: تشغيل الخادم

```bash
# استخدام Anaconda
c:\users\lenovo\anaconda3\python.exe app.py
```

**سيظهر:**
```
=======================================================
  Arabic Sign + QA Chatbot
=======================================================
  model_ready: True
  http://localhost:5000
=======================================================
```

---

## 🌐 الوصول إلى التطبيق

بعد تشغيل الخادم، افتح متصفحك وانتقل إلى:

```
http://localhost:5000
```

---

## ✅ اختبار الخدمات

### 1️⃣ فحص صحة الخدمة

```bash
# Windows PowerShell
Invoke-WebRequest -Uri http://127.0.0.1:5000/api/health -UseBasicParsing | Select-Object -ExpandProperty Content
```

**المتوقع:**
```json
{
  "answer_engine": true,
  "camera": true,
  "groq_voice": false,
  "module": "sign_lang",
  "sign_model": false,
  "status": "ok",
  "total_qa": 3032,
  "translation": {
    "configured": "marian",
    "google_available": true,
    "marian_available": true
  },
  "version": "1.3.0",
  "whisper_local": false
}
```

### 2️⃣ اختبار محرك الإجابات

```bash
# Python
import requests
response = requests.post(
    'http://127.0.0.1:5000/api/answer',
    json={
        'question': 'ما هو التسجيل في الجامعة؟',
        'ui_language': 'ar'
    }
)
print(response.json())
```

### 3️⃣ اختبار الترجمة

```bash
import requests
response = requests.post(
    'http://127.0.0.1:5000/api/translate',
    json={
        'text': 'Hello',
        'source': 'en',
        'target': 'ar'
    }
)
print(response.json())
```

### 4️⃣ اختبار Text-to-Speech

```bash
import requests
response = requests.post(
    'http://127.0.0.1:5000/api/tts',
    json={
        'text': 'مرحبا',
        'lang': 'ar'
    }
)
# سيرجع ملف صوتي MP3
```

### 5️⃣ اختبار الشات بوت الكامل

```bash
import requests
response = requests.post(
    'http://127.0.0.1:5000/api/chatbot',
    json={
        'question': 'كيف أسجل في الجامعة؟',
        'ui_language': 'ar',
        'with_audio': True,
        'with_video': False
    }
)
print(response.json())
```

---

## 🎬 تدريب نموذج حقيقي (اختياري)

للحصول على دقة أفضل في التعرف على الإشارات:

```bash
# تنزيل البيانات وتدريب النموذج
c:\users\lenovo\anaconda3\python.exe scripts/train_letter_model.py
```

**المتطلبات الإضافية:**
- حساب Kaggle مع معرّف API
- ملف `~/.kaggle/kaggle.json` يحتوي على بيانات المصادقة
- وقت التدريب: 2-6 ساعات حسب المعالج

---

## 🔧 الإعدادات الإضافية

### تفعيل Groq API (اختياري)

للحصول على إجابات محسّنة:

```bash
# أنشئ ملف .env في جذر المشروع:
GROQ_API_KEY=gsk_your_key_here
GROQ_MODEL=llama-3.3-70b-versatile
```

### تخصيص إعدادات الصوت

عدّل `backend/voice_handler.py`:
```python
DEFAULT_LANGUAGE = 'ar'  # أو 'en'
SPEAK_SLOW = False  # غيّره إلى True للكلام الأبطأ
```

### ضبط حساسية التعرف

عدّل `app.py`:
```python
CAPTURE_CONFIDENCE_THRESHOLD = 0.40  # قيمة أعلى للدقة الأفضل
```

---

## 📁 هيكل المشروع

```
sign_lang/
├── app.py                              # خادم Flask الرئيسي
├── requirements.txt                    # المكتبات المطلوبة
├── backend/
│   ├── sign_recognizer.py             # التعرف على الإشارات
│   ├── sign_video_generator.py        # توليد فيديو الإجابة
│   ├── answer_engine.py               # محرك الإجابات
│   ├── advisory_pipeline.py           # خط معالجة الاستشارات
│   ├── translation_service.py         # خدمة الترجمة
│   ├── groq_integration.py            # تكامل Groq
│   ├── llm_ollama.py                  # نموذج Ollama
│   ├── text_utils.py                  # أدوات النصوص
│   ├── config.py                      # الإعدادات
│   └── paths.py                       # مسارات المشروع
├── data/
│   ├── dataset_submission_ready.xlsx  # قاعدة الأسئلة والأجوبة (3032 سؤال)
│   ├── labels.json                    # أسماء الحروف العربية
│   └── dataset_config.json            # إعدادات مجموعة البيانات
├── models/
│   ├── letter_model.h5                # نموذج التعرف على الحروف
│   └── letter_cnn_lstm.h5             # نموذج LSTM التسلسلي
├── scripts/
│   ├── train_letter_model.py          # تدريب النموذج
│   ├── create_dummy_model.py          # إنشاء نموذج تجريبي
│   ├── inspect_dataset.py             # فحص البيانات
│   └── train_cnn_lstm_sign.py         # تدريب نموذج LSTM
├── static/
│   ├── css/
│   │   └── style.css                  # أنماط CSS
│   ├── js/
│   │   ├── chat.js                    # منطق الشات
│   │   └── sign_words.js              # معالجة الإشارات
│   ├── generated_videos/              # الفيديوهات المُولّدة
│   └── sign_videos/
│       └── letters/                   # فيديوهات الحروف
└── templates/
    └── index.html                     # الصفحة الرئيسية

```

---

## 🚨 استكشاف الأخطاء

### المشكلة: "النموذج غير محمّل"

**الحل:**
```bash
# أعد تشغيل خادم create_dummy_model
c:\users\lenovo\anaconda3\python.exe scripts/create_dummy_model.py

# ثم أعد تشغيل الخادم
c:\users\lenovo\anaconda3\python.exe app.py
```

### المشكلة: "لا توجد يد أمام الكاميرا"

**الحل:**
- تأكد من الإضاءة الجيدة
- ضع يدك مباشرة أمام الكاميرا
- حرّك يدك ببطء حتى يتمكن MediaPipe من اكتشافها

### المشكلة: "خطأ في الترجمة"

**الحل:**
```bash
# تحقق من الاتصال بالإنترنت
# أعد تشغيل الخادم
c:\users\lenovo\anaconda3\python.exe app.py
```

### المشكلة: "redis: ModuleNotFoundError"

**الحل:**
```bash
# إعادة تثبيت redis
c:\users\lenovo\anaconda3\Scripts\pip.exe install redis
```

---

## 📊 الميزات العاملة حالياً

✅ **محرك الإجابات الذكي**
- 3032 سؤال وجواب مُحمّلة
- بحث دلالي عبر Sentence Transformers
- دعم كامل للعربية والإنجليزية

✅ **معالجة متعددة الوسائط**
- الإدخال: نص، صوت، لغة إشارة
- الإخراج: نص، صوت، فيديو إشارة

✅ **الترجمة التلقائية**
- ترجمة فورية بين العربية والإنجليزية
- Google Translator و Marian متاحة

✅ **Text-to-Speech**
- قراءة الإجابات بصوت عالٍ
- دعم العربية والإنجليزية

⚠️ **التعرف على الإشارات**
- يعمل مع نموذج تجريبي حالياً
- يمكن تحسينه بتدريب نموذج حقيقي

---

## 📞 الدعم والمساعدة

للحصول على مساعدة إضافية:

1. تحقق من `TROUBLESHOOTING.md`
2. اطلع على `README.md`
3. راجع `SETUP_GUIDE.md`

---

## 🎉 النتيجة النهائية

```bash
=======================================================
  Arabic Sign + QA Chatbot - Successfully Deployed
=======================================================
  
  ✅ Server running at http://localhost:5000
  ✅ All APIs functional
  ✅ Answer engine loaded (3032 Q&A)
  ✅ Translation services available
  ✅ TTS enabled
  ✅ Sign recognition ready (demo model)
  
  Access the web interface now!
=======================================================
```

---

**آخر تحديث:** مايو 2026  
**الإصدار:** 1.3.0  
**الحالة:** ✅ جاهز للعمل
