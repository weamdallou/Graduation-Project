#!/bin/bash
# quickstart.sh - بدء سريع للنظام (Windows + Linux)

echo "🚀 نظام المستشار الجامعي الذكي بلغة الإشارة"
echo "=========================================="
echo ""

# الخطوة 1: التحقق من Python
echo "✓ التحقق من Python..."
python --version > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "❌ Python غير مثبت. اذهب إلى https://www.python.org/downloads/"
    exit 1
fi
echo "✅ Python موجود"
echo ""

# الخطوة 2: التحقق من البيئة الافتراضية
echo "✓ فحص البيئة الافتراضية..."
if [ ! -d "venv" ]; then
    echo "   🔨 إنشاء بيئة افتراضية..."
    python -m venv venv
    echo "✅ تم إنشاء البيئة الافتراضية"
else
    echo "✅ البيئة الافتراضية موجودة"
fi
echo ""

# الخطوة 3: تفعيل البيئة
echo "✓ تفعيل البيئة الافتراضية..."
source venv/Scripts/activate 2>/dev/null || . venv/Scripts/activate 2>/dev/null || venv\\Scripts\\activate.bat 2>/dev/null
echo "✅ تم تفعيل البيئة"
echo ""

# الخطوة 4: التحقق من المكتبات
echo "✓ التحقق من المكتبات المطلوبة..."
pip list | grep -q flask
if [ $? -ne 0 ]; then
    echo "   🔨 تثبيت المكتبات (قد يستغرق 10-15 دقيقة)..."
    pip install -q -r requirements.txt
    echo "✅ تم تثبيت المكتبات"
else
    echo "✅ جميع المكتبات مثبتة"
fi
echo ""

# الخطوة 5: التحقق من البيانات
echo "✓ التحقق من قاعدة البيانات..."
if [ -f "data/dataset_submission_ready.xlsx" ]; then
    echo "✅ قاعدة البيانات موجودة"
else
    echo "❌ قاعدة البيانات غير موجودة: data/dataset_submission_ready.xlsx"
    exit 1
fi
echo ""

# الخطوة 6: التحقق من النموذج
echo "✓ التحقق من نموذج التعرف على الحروف..."
if [ -f "models/letter_model.h5" ]; then
    echo "✅ نموذج الحروف موجود"
else
    echo "⚠️  نموذج الحروف غير موجود. سيتم استخدام نموذج تجريبي."
fi
echo ""

# الخطوة 7: إنشاء المجلدات المطلوبة
echo "✓ إنشاء المجلدات المطلوبة..."
mkdir -p static/generated_videos
mkdir -p static/generated_audio
mkdir -p static/sign_videos/letters
mkdir -p data
mkdir -p models
echo "✅ تم إنشاء جميع المجلدات"
echo ""

# الخطوة 8: تشغيل التطبيق
echo "🎉 جاهز للتشغيل!"
echo ""
echo "🌐 سيتم فتح التطبيق على: http://localhost:5000"
echo "⏹️  لإيقاف التطبيق: اضغط Ctrl+C"
echo ""
echo "=========================================="
echo "🚀 بدء تشغيل خادم Flask..."
echo "=========================================="
echo ""

python app.py
