# 🔧 دليل استكشاف الأخطاء والمشاكل

---

## 🎥 مشاكل الكاميرا

### المشكلة: "Camera not found" أو الكاميرا لا تعمل

**الأسباب المحتملة:**
1. الكاميرا غير متصلة أو معطلة
2. محرك الكاميرا غير صحيح في OpenCV
3. عدم توفر صلاحيات الوصول

**الحلول:**

```bash
# 1. تحقق من أن الكاميرا تعمل (Windows)
python -c "import cv2; cap = cv2.VideoCapture(0); print('كاميرا موجودة' if cap.isOpened() else 'كاميرا غير موجودة'); cap.release()"

# 2. حدّث opencv-python
pip install --upgrade opencv-python

# 3. حاول محرك مختلف (إذا كانت لديك كاميرات متعددة)
# اضبط في app.py:
# cap = cv2.VideoCapture(1)  # بدلاً من 0
```

**صلاحيات Windows:**
1. اذهب إلى Settings → Privacy & Security → Camera
2. تأكد من أن "App permissions" مفعلة
3. أضف Python إلى قائمة التطبيقات المسموحة

---

## 🧠 مشاكل نموذج الحروف

### المشكلة: "No module named 'tensorflow'" أو خطأ في تحميل النموذج

**الحل:**

```bash
# 1. تثبيت TensorFlow بشكل صحيح
pip install --upgrade tensorflow

# 2. إذا واجهت مشكلة في الإصدار:
pip install tensorflow==2.13.0

# 3. اختبر التثبيت:
python -c "import tensorflow as tf; print(f'TensorFlow {tf.__version__} مثبت')"

# 4. إذا استمرت المشكلة، حاول إعادة تثبيت Keras:
pip install --upgrade keras
```

### المشكلة: "letter_model.h5 not found"

**الحل:**

```bash
# 1. تحقق من وجود الملف:
ls -la models/

# 2. إذا لم يكن موجوداً، قم بتدريب النموذج:
python train_letter_model.py

# 3. أو استخدم نموذج تجريبي:
python create_dummy_model.py
```

### المشكلة: "نموذج بطيء جداً"

**الحلول:**
1. استخدم GPU بدلاً من CPU:
   ```bash
   # تحقق من استخدام GPU:
   python -c "import tensorflow as tf; print(tf.config.list_physical_devices('GPU'))"
   ```

2. قلل حجم الإدخال (في sign_recognizer.py):
   ```python
   INPUT_SIZE = (224, 224)  # بدلاً من (256, 256)
   ```

---

## 🎤 مشاكل الصوت

### المشكلة: "No microphone found" أو الميكروفون لا يعمل

**الحل:**

```bash
# 1. تحقق من الميكروفون:
python -c "import speech_recognition as sr; m = sr.Microphone(); print('ميكروفون موجود')"

# 2. إذا فشل، تحقق من إعدادات الصوت في Windows:
# Settings → Privacy & Security → Microphone

# 3. حاول الميكروفون الافتراضي:
python -c "import pyaudio; p = pyaudio.PyAudio(); print(f'الأجهزة المتاحة: {[p.get_device_info_by_index(i)[\"name\"] for i in range(p.get_device_count())]}')"
```

### المشكلة: "الترجمة الصوتية بطيئة"

**الحلول:**
1. استخدم Groq API (أسرع):
   ```bash
   # ضع GROQ_API_KEY في .env
   GROQ_API_KEY=your_key
   ```

2. اختبر الاتصال:
   ```bash
   python -c "from groq_integration import transcribe_audio_bytes; print('Groq متصل')"
   ```

---

## 🌐 مشاكل الترجمة

### المشكلة: "ترجمة بطيئة جداً" أو "خطأ في الترجمة"

**الحلول:**

```bash
# 1. تحقق من الاتصال بالإنترنت

# 2. امسح ذاكرة التخزين المؤقت للترجمة:
python -c "from translation_service import _CACHE; _CACHE.clear(); print('تم مسح الذاكرة المؤقت')"

# 3. اختبر الترجمة يدوياً:
python -c "from translation_service import translate; print(translate('مرحبا', 'ar', 'en'))"

# 4. إذا فشلت، حاول تثبيت deep_translator مرة أخرى:
pip install --upgrade deep-translator
```

---

## 🔊 مشاكل الصوت الخارج (TTS)

### المشكلة: "لا يوجد صوت" أو "خطأ في gTTS"

**الحلول:**

```bash
# 1. تحقق من تثبيت gTTS:
pip install --upgrade gtts

# 2. اختبر TTS يدوياً:
python -c "from gtts import gTTS; g = gTTS('مرحبا', lang='ar'); g.save('test.mp3'); print('تم حفظ test.mp3')"

# 3. تأكد من توفر مساحة في مجلد generated_audio:
ls -la static/generated_audio/

# 4. حذف الملفات القديمة:
rm -rf static/generated_audio/*
```

### المشكلة: "الصوت متقطع أو بجودة سيئة"

**الحل:**
في app.py، غيّر سرعة الكلام:
```python
tts = gTTS(text=text, lang=lang, slow=True)  # slow=True للكلام البطيء
```

---

## 🌍 مشاكل اللغة والترجمة

### المشكلة: "الترجمة تعطي نتائج خاطئة"

**الحلول:**

```bash
# 1. اختبر اكتشاف اللغة:
python -c "from text_utils import detect_language; print(detect_language('مرحبا'))"

# 2. جرّب ترجمة يدوية:
python -c "from translation_service import translate; print(translate('السلام عليكم', 'ar', 'en'))"

# 3. تحقق من أن الترجمة تستخدم Google Translator:
# (يتطلب اتصال إنترنت)

# 4. إذا كانت الترجمة بطيئة:
# ضع GROQ_API_KEY أو استخدم ollama
```

---

## 🤖 مشاكل Groq API (اختياري)

### المشكلة: "Groq API key غير صحيح"

**الحلول:**

```bash
# 1. تحقق من المفتاح:
python -c "from groq_integration import groq_available; print('Groq متاح' if groq_available() else 'Groq غير متاح')"

# 2. تحقق من ملف .env:
cat .env | grep GROQ_API_KEY

# 3. تحقق من متغير البيئة:
echo $GROQ_API_KEY  # Linux/Mac
echo %GROQ_API_KEY%  # Windows

# 4. اختبر الاتصال:
python -c "from groq_integration import _client; print('متصل' if _client() else 'غير متصل')"
```

### المشكلة: "استجابة Groq بطيئة"

**الحل:**
Groq سريع جداً عادة. إذا كان بطيئاً، قد تكون المشكلة في:
1. الاتصال بالإنترنت
2. حد معدل API (rate limit)
3. الحمل على السرفر

---

## 🗄️ مشاكل قاعدة البيانات

### المشكلة: "Excel file not found" أو "خطأ في قراءة البيانات"

**الحلول:**

```bash
# 1. تحقق من وجود الملف:
ls -la data/dataset_submission_ready.xlsx

# 2. اختبر قراءة Excel:
python -c "import pandas as pd; df = pd.read_excel('data/dataset_submission_ready.xlsx'); print(f'{len(df)} صفوف')"

# 3. إذا كان الملف تالفاً:
# حاول فتحه في Excel وحفظه مرة أخرى

# 4. تحقق من أسماء الأعمدة:
python -c "import pandas as pd; df = pd.read_excel('data/dataset_submission_ready.xlsx', sheet_name='qa'); print(df.columns.tolist())"
```

### المشكلة: "التضمينات (embeddings) بطيئة"

**الحلول:**

```bash
# 1. حذف ذاكرة التخزين المؤقت القديمة:
rm -f data/embeddings_cache.npy data/embeddings_meta.json

# 2. إعادة حساب التضمينات:
python -c "from answer_engine import get_engine; e = get_engine(); print('تم حساب التضمينات')"

# 3. استخدم نموذج تضمين أخف:
# في answer_engine.py:
# MODEL_NAME = 'all-MiniLM-L6-v2'  # أسرع وأخف
```

---

## 🎨 مشاكل الواجهة الأمامية

### المشكلة: "الواجهة لا تحمل" أو "CSS/JS لا يعمل"

**الحلول:**

```bash
# 1. تحقق من أن الخادم يعمل:
# افتح: http://localhost:5000

# 2. امسح cache المتصفح:
# Ctrl+Shift+Delete (Windows)
# Cmd+Shift+Delete (Mac)

# 3. حاول متصفح مختلف (Chrome/Firefox/Edge)

# 4. افتح console المتصفح (F12) وتحقق من الأخطاء
```

### المشكلة: "الاتجاه (RTL/LTR) خاطئ"

**الحل:**
في templates/index.html، تحقق من:
```html
<html lang="ar" dir="rtl">  <!-- للعربية -->
<html lang="en" dir="ltr">  <!-- للإنجليزية -->
```

---

## 🔌 مشاكل الخادم

### المشكلة: "Cannot connect to localhost:5000"

**الحلول:**

```bash
# 1. تحقق من أن الخادم يعمل:
python app.py

# 2. جرّب رابط مختلف:
# http://127.0.0.1:5000
# http://localhost:5000

# 3. تحقق من منفذ مختلف (إذا كان 5000 قيد الاستخدام):
# في app.py:
# app.run(host='localhost', port=8080)

# 4. اقتل أي عملية تستخدم المنفذ:
# Windows: netstat -ano | findstr :5000
# Linux: lsof -i :5000
```

### المشكلة: "Port 5000 is already in use"

**الحل:**

```bash
# Windows:
netstat -ano | findstr :5000
taskkill /PID <PID> /F

# Linux/Mac:
lsof -i :5000
kill -9 <PID>

# أو غيّر المنفذ في app.py:
app.run(port=8080)
```

---

## 📝 سجلات الأخطاء (Logging)

### كيفية مراجعة السجلات

```bash
# 1. السجلات تظهر في Terminal:
python app.py 2>&1 | tee app.log

# 2. ابحث عن الأخطاء:
grep "ERROR" app.log

# 3. ابحث عن تحذيرات:
grep "WARNING" app.log
```

---

## 🚨 الأخطاء الشائعة

| الخطأ | السبب | الحل |
|-------|--------|------|
| `ModuleNotFoundError: No module named 'flask'` | Flask غير مثبت | `pip install flask` |
| `PermissionError: [Errno 13]` | صلاحيات ناقصة | شغّل كمسؤول |
| `SSL: CERTIFICATE_VERIFY_FAILED` | شهادة SSL | قد تكون مشكلة في الترجمة/الإنترنت |
| `MemoryError` | ذاكرة غير كافية | أغلق البرامج الأخرى |
| `RecursionError` | حلقة لا نهائية | تحقق من rag_engine.py |

---

## 💡 نصائح للتصحيح السريع

1. **ابدأ بـ restart:**
   ```bash
   # أيقف الخادم (Ctrl+C)
   # فعّل البيئة مرة أخرى
   venv\Scripts\activate
   # شغّل التطبيق
   python app.py
   ```

2. **امسح caches:**
   ```bash
   rm -rf __pycache__
   rm -rf data/embeddings_*.npy
   ```

3. **استخدم debug mode:**
   ```python
   # في app.py:
   app.run(debug=True)
   ```

4. **راقب السجلات:**
   ```bash
   python app.py 2>&1 | grep -E "ERROR|WARNING"
   ```

---

## 📞 للمساعدة الإضافية

إذا لم ينجح أي من الحلول أعلاه:

1. تحقق من README.md و SETUP_GUIDE.md
2. تحقق من IMPLEMENTATION_STATUS.md
3. اتصل بفريق التطوير

---

**جامعة اليرموك — دعم الطلاب الصم وضعاف السمع** 🤲

آخر تحديث: 9 مايو 2024
