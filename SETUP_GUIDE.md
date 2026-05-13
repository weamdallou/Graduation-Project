# 🤲 دليل التثبيت والتشغيل الشامل

نظام شات بوت تفاعلي لخدمة طلاب جامعة اليرموك — دعم الطلاب الصم وضعاف السمع.

---

## ✅ المتطلبات قبل البدء

### 1. Python 3.10+
تأكد من تثبيت Python:
```bash
python --version
```

إذا لم يكن مثبتاً:
- اذهب إلى https://www.python.org/downloads/
- اختر إصدار Python 3.10 أو أحدث
- **اختر "Add Python to PATH" أثناء التثبيت**

### 2. Webcam
- نظام التعرف على لغة الإشارة يتطلب كاميرا ويب عاملة

### 3. Microphone (اختياري)
- لاستخدام ميزة الصوت

---

## 📦 خطوات التثبيت

### الخطوة 1️⃣: استنساخ/نسخ المشروع

```bash
# انتقل إلى مجلد المشروع
cd C:\Users\lenovo\sign_lang
```

### الخطوة 2️⃣: إنشاء بيئة افتراضية

```bash
# Windows
python -m venv venv

# تفعيل البيئة الافتراضية
venv\Scripts\activate
```

### الخطوة 3️⃣: تثبيت المكتبات المطلوبة

```bash
# تثبيت المكتبات الأساسية
pip install -r requirements_clean.txt

# أو إذا كنت تستخدم requirements.txt
pip install flask flask-cors numpy opencv-python pandas openpyxl
pip install tensorflow scikit-learn sentence-transformers
pip install groq deep-translator gtts python-dotenv requests
pip install mediapipe SpeechRecognition scipy
```

#### ملاحظات مهمة:
- **TensorFlow قد يستغرق وقتاً طويلاً** (10-30 دقيقة)
- إذا واجهت خطأ في MediaPipe، حاول:
  ```bash
  pip install --upgrade mediapipe
  ```

### الخطوة 4️⃣: إنشاء المجلدات المطلوبة

```bash
# المجلدات الضرورية موجودة بالفعل:
# - data/ (محتوي قاعدة البيانات)
# - models/ (النموذج المدرب)
# - static/ (CSS, JS, الفيديوهات)
# - templates/ (HTML)

# تأكد من وجود هذه المجلدات:
mkdir -p static/generated_videos
mkdir -p static/generated_audio
mkdir -p static/sign_videos/letters
```

### الخطوة 5️⃣: التحقق من البيانات

تأكد من وجود ملفات البيانات الأساسية:

```
✅ data/dataset_submission_ready.xlsx      # قاعدة الأسئلة والأجوبة
✅ data/labels.json                        # قائمة الحروف العربية
✅ data/dataset_config.json                # إعدادات الديتاسيت
✅ models/letter_model.h5                  # نموذج التعرف على الحروف
```

---

## 🚀 تشغيل النظام

### الطريقة 1: التشغيل المباشر

```bash
# تأكد من تفعيل البيئة الافتراضية أولاً
# ثم:
python app.py
```

**سيظهر:**
```
 * Running on http://127.0.0.1:5000
 * Press CTRL+C to quit
```

### الطريقة 2: من VS Code

1. افتح المشروع في VS Code
2. اضغط `F5` أو `Ctrl+Shift+D`
3. اختر "Python" عند الطلب الأول

### الطريقة 3: من PowerShell (Windows)

```powershell
# تفعيل البيئة الافتراضية
venv\Scripts\Activate.ps1

# تشغيل التطبيق
python app.py
```

---

## 🌐 الوصول إلى الواجهة

بعد التشغيل، افتح متصفحك وانتقل إلى:

```
http://localhost:5000
```

ستظهر الواجهة الرئيسية للشات بوت.

---

## 🔧 الإعدادات الإضافية

### ١. تفعيل Groq API (اختياري)

للحصول على إجابات محسّنة باستخدام نموذج Groq LLM:

1. **احصل على مفتاح API:**
   - اذهب إلى https://console.groq.com/
   - سجل حساب مجاني
   - انسخ `GROQ_API_KEY`

2. **ضع المفتاح في متغير البيئة:**

   **خيار أ: ملف `.env`**
   ```bash
   # أنشئ ملف .env في جذر المشروع:
   GROQ_API_KEY=gsk_xxxxxx...
   GROQ_MODEL=llama-3.3-70b-versatile
   ```

   **خيار ب: متغير البيئة (Windows):**
   ```powershell
   $env:GROQ_API_KEY="gsk_xxxxxx..."
   ```

### ٢. تخصيص إعدادات الصوت

في `voice_handler.py`:
```python
# تغيير لغة TTS الافتراضية
DEFAULT_LANGUAGE = 'ar'  # أو 'en'

# تغيير سرعة الكلام
SPEAK_SLOW = False  # غير إلى True للكلام الأبطأ
```

### ٣. ضبط حساسية التعرف على لغة الإشارة

في `app.py`:
```python
CAPTURE_CONFIDENCE_THRESHOLD = 0.40  # اجعله أعلى للدقة الأكثر
```

---

## 🎮 كيفية الاستخدام

### 1️⃣ لغة الإشارة العربية

**الخطوات:**
1. اختر "عربي" من زر التبديل في الزاوية العلوية
2. اسمح بالوصول للكاميرا عند الطلب
3. ادّ إشارات الحروف العربية أمام الكاميرا
4. اضغط `Enter` لالتقاط كل حرف
5. اضغط `Space` لإنهاء الكلمة الحالية
6. اضغط `Escape` لمسح الجملة كاملة
7. اضغط زر "🔍 إرسال" أو اضغط `Enter` عندما تكون الجملة كاملة

**الإنهاء التلقائي:**
- إذا توقفت عن الإشارة لمدة 5 ثوانٍ، تنتهي الكلمة تلقائياً

### 2️⃣ الصوت (Web Speech API)

**الخطوات:**
1. اختر اللغة من الزر العلوي (عربي أو English)
2. اضغط زر الميكروفون 🎤
3. تحدث بسؤالك
4. الكلام يُحول تلقائياً إلى نص

### 3️⃣ النص العادي

**الخطوات:**
1. اكتب سؤالك في صندوق النص
2. اختر اللغة (عربي أو English)
3. اضغط "إرسال"

### 4️⃣ الحصول على الإجابة

**الإخراج المتاح:**
- 📝 **النص**: الإجابة في الدردشة
- 🔊 **الصوت**: اضغط على زر السماع
- 🎬 **الفيديو**: اضغط على زر الفيديو لمشاهدة الإجابة بلغة الإشارة

---

## 🐛 استكشاف الأخطاء

### المشكلة: "الكاميرا لا تعمل"

**الحل:**
1. تحقق من أن الكاميرا متصلة وتعمل
2. تحقق من صلاحيات الوصول:
   - Windows: Settings → Privacy & Security → Camera
3. حاول تحديث `opencv-python`:
   ```bash
   pip install --upgrade opencv-python
   ```

### المشكلة: "خطأ في تحميل النموذج"

**الحل:**
1. تأكد من وجود `models/letter_model.h5`
2. حاول حذف cache:
   ```bash
   rmdir /s __pycache__
   ```
3. أعد تثبيت TensorFlow:
   ```bash
   pip install --upgrade tensorflow
   ```

### المشكلة: "لا يمكن الوصول إلى المتصفح"

**الحل:**
1. تأكد من تشغيل الخادم:
   ```bash
   python app.py
   ```
2. جرب الرابط: `http://localhost:5000`
3. جرب `http://127.0.0.1:5000` إذا لم ينجح

### المشكلة: "الصوت لا يعمل"

**الحل:**
1. تحقق من الميكروفون:
   ```bash
   python -c "import speech_recognition; sr = speech_recognition.Recognizer(); print('Mic OK')"
   ```
2. جرب من متصفح آخر
3. تحقق من صلاحيات الميكروفون

---

## 📊 معلومات مهمة

### المميزات المفعلة:
✅ التعرف على لغة الإشارة العربية (28 حرف)
✅ تحويل النص إلى كلام (gTTS)
✅ البحث الدلالي في قاعدة المعرفة (3000+ سؤال)
✅ دعم ثنائي اللغة (عربي/English)
✅ الترجمة التلقائية (AR ↔ EN)
✅ توليد فيديوهات لغة الإشارة
✅ Groq LLM (اختياري)

### القيود:
⚠️ النموذج يتطلب GPU للأداء الأفضل (CPU مقبول لكن أبطأ)
⚠️ فيديوهات الحروف المسجلة مسبقاً تحتاج يدوياً (توليد نصي متاح)
⚠️ الترجمة تتطلب اتصال إنترنت

---

## 📞 الدعم والتطوير المستقبلي

### ملفات مهمة:
- `app.py` — خادم Flask الرئيسي
- `advisory_pipeline.py` — خط أنابيب معالجة الاستفسارات
- `rag_engine.py` — محرك RAG الهجين
- `sign_recognizer.py` — التعرف على لغة الإشارة
- `groq_integration.py` — تكامل Groq API
- `translation_service.py` — خدمة الترجمة

### للمساهمة:
1. انسخ المشروع
2. أنشئ فرع جديد: `git checkout -b feature/your-feature`
3. اضغط التحديثات: `git push origin feature/your-feature`
4. أنشئ Pull Request

---

## 🎓 جامعة اليرموك

**المشروع مخصص لدعم الطلاب الصم وضعاف السمع في جامعة اليرموك.**

آخر تحديث: 2024
