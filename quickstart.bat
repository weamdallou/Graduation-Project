@echo off
REM quickstart.bat - بدء سريع للنظام (Windows)
chcp 65001 > nul
cls

echo.
echo 🚀 نظام المستشار الجامعي الذكي بلغة الإشارة
echo ==========================================
echo.

REM الخطوة 1: التحقق من Python
echo ✓ التحقق من Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python غير مثبت. اذهب إلى https://www.python.org/downloads/
    pause
    exit /b 1
)
echo ✅ Python موجود
echo.

REM الخطوة 2: التحقق من البيئة الافتراضية
echo ✓ فحص البيئة الافتراضية...
if not exist "venv\" (
    echo    🔨 إنشاء بيئة افتراضية...
    python -m venv venv
    echo ✅ تم إنشاء البيئة الافتراضية
) else (
    echo ✅ البيئة الافتراضية موجودة
)
echo.

REM الخطوة 3: تفعيل البيئة
echo ✓ تفعيل البيئة الافتراضية...
call venv\Scripts\activate.bat
echo ✅ تم تفعيل البيئة
echo.

REM الخطوة 4: التحقق من المكتبات
echo ✓ التحقق من المكتبات المطلوبة...
pip list | find "Flask" >nul
if errorlevel 1 (
    echo    🔨 تثبيت المكتبات (قد يستغرق 10-15 دقيقة)...
    pip install -q -r requirements.txt
    echo ✅ تم تثبيت المكتبات
) else (
    echo ✅ جميع المكتبات مثبتة
)
echo.

REM الخطوة 5: التحقق من قاعدة البيانات
echo ✓ التحقق من قاعدة البيانات...
if exist "data\dataset_submission_ready.xlsx" (
    echo ✅ قاعدة البيانات موجودة
) else (
    echo ❌ قاعدة البيانات غير موجودة: data\dataset_submission_ready.xlsx
    pause
    exit /b 1
)
echo.

REM الخطوة 6: التحقق من النموذج
echo ✓ التحقق من نموذج التعرف على الحروف...
if exist "models\letter_model.h5" (
    echo ✅ نموذج الحروف موجود
) else (
    echo ⚠️  نموذج الحروف غير موجود. سيتم استخدام نموذج تجريبي.
)
echo.

REM الخطوة 7: إنشاء المجلدات المطلوبة
echo ✓ إنشاء المجلدات المطلوبة...
if not exist "static\generated_videos\" mkdir static\generated_videos
if not exist "static\generated_audio\" mkdir static\generated_audio
if not exist "static\sign_videos\letters\" mkdir static\sign_videos\letters
if not exist "data\" mkdir data
if not exist "models\" mkdir models
echo ✅ تم إنشاء جميع المجلدات
echo.

REM الخطوة 8: تشغيل التطبيق
echo 🎉 جاهز للتشغيل!
echo.
echo 🌐 سيتم فتح التطبيق على: http://localhost:5000
echo ⏹️  لإيقاف التطبيق: اضغط Ctrl+C
echo.
echo ==========================================
echo 🚀 بدء تشغيل خادم Flask...
echo ==========================================
echo.

python app.py

pause
