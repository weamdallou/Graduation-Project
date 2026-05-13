"""
Flask app for Arabic sign recognition and university QA chatbot.
"""

import io
import logging
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import cv2
from flask import Flask, Response, jsonify, render_template, request, send_file
from flask_cors import CORS
from gtts import gTTS

try:
    from backend.groq_integration import groq_available
except Exception:

    def groq_available():  # type: ignore[misc]
        return False

from backend.advisory_pipeline import normalize_ui_lang, run_advisory_query
from backend.answer_engine import get_engine_stats
from backend.sign_recognizer import SignRecognizer
from backend.sign_video_generator import generate_video_for_text, get_video_url
from backend.text_utils import detect_language
from backend.translation_service import translate as ts_translate
from backend.translation_service import translation_backend_info

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUDIO_OUTPUT_DIR = os.path.join(BASE_DIR, "static", "generated_audio")
CAPTURE_CONFIDENCE_THRESHOLD = 0.40
os.makedirs(AUDIO_OUTPUT_DIR, exist_ok=True)

app = Flask(__name__)
CORS(app)

recognizer = SignRecognizer()

_video_executor = ThreadPoolExecutor(max_workers=3)
_video_tasks = {}

_camera = None
_camera_lock = threading.Lock()
_state_lock = threading.Lock()
_recognition_state = {
    "letter": "",
    "confidence": 0.0,
    "hand_detected": False,
    "error": "",
}


def is_model_ready() -> bool:
    return recognizer.is_model_ready()


def get_camera() -> cv2.VideoCapture | None:
    global _camera
    with _camera_lock:
        if _camera is None or not _camera.isOpened():
            _camera = cv2.VideoCapture(0)
            if not _camera.isOpened():
                _camera = None
        return _camera


def _translate_text(text: str, source_lang: str, target_lang: str) -> str:
    """متوافق مع الأكواد القديمة — يوجّه إلى translation_service."""
    return ts_translate(text, source_lang, target_lang)


def _merge_voice_audio_urls(result: dict, ui_lang: str) -> dict:
    """يضيف روابط gTTS حسب لغة الواجهة."""
    ul = normalize_ui_lang(ui_lang)
    out = {**result}
    primary = (out.get("answer") or "").strip()
    ar = (out.get("answer_ar") or "").strip()
    en = (out.get("answer_en") or "").strip()
    if ul == "en":
        out["audio_en_url"] = _save_tts_file(primary, "en", "en")
        out["audio_ar_url"] = _save_tts_file(ar, "ar", "ar") if ar else None
    else:
        out["audio_ar_url"] = _save_tts_file(ar or primary, "ar", "ar")
        out["audio_en_url"] = _save_tts_file(en, "en", "en") if en else None
    out["ui_language"] = ul
    return out


def _ui_from_request_json(data: dict) -> str:
    return normalize_ui_lang(str(data.get("ui_language") or data.get("source_lang") or "ar"))


def _conversation_from_request_json(data: dict) -> list[dict] | None:
    c = data.get("conversation")
    return c if isinstance(c, list) else None


def _ui_from_transcript(transcript: str, form_ui: str) -> str:
    """
    لمسار الصوت: إن وُضحت لغة النص المستخرج (عربي/إنجليزي) تُستخدم لغة الإجابة والصوت، وإلا تُستخدم لغة الطلب.
    """
    form = normalize_ui_lang(form_ui)
    dl = detect_language(transcript)
    if dl == "ar":
        return "ar"
    if dl == "en":
        return "en"
    return form


def _save_tts_file(text: str, lang: str, suffix: str) -> str | None:
    if not text.strip():
        return None
    filename = f"{int(time.time())}_{uuid.uuid4().hex[:8]}_{suffix}.mp3"
    abs_path = os.path.join(AUDIO_OUTPUT_DIR, filename)
    try:
        gTTS(text=text, lang=lang, slow=False).save(abs_path)
        return f"/static/generated_audio/{filename}"
    except Exception as exc:
        logger.warning("TTS file generation failed (%s): %s", lang, exc)
        return None


def _video_generator():
    cap = get_camera()
    if cap is None:
        return

    while True:
        ok, frame = cap.read()
        if not ok:
            time.sleep(0.05)
            continue

        frame = cv2.flip(frame, 1)
        pred = recognizer.predict(frame)

        with _state_lock:
            _recognition_state.update(pred)

        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buf.tobytes() + b"\r\n"


@app.route("/")
def index():
    return render_template("index.html", model_ready=is_model_ready())


@app.route("/video_feed")
def video_feed():
    return Response(_video_generator(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/recognition_status")
def recognition_status():
    with _state_lock:
        status = _recognition_state.copy()
    status["model_ready"] = is_model_ready()
    return jsonify(status)


@app.route("/api/capture", methods=["POST"])
def capture_letter():
    with _state_lock:
        letter = _recognition_state.get("letter", "")
        confidence = float(_recognition_state.get("confidence", 0.0))
        hand_detected = bool(_recognition_state.get("hand_detected", False))

    if not hand_detected:
        return jsonify({"success": False, "error": "لا توجد يد أمام الكاميرا"})
    if not letter:
        return jsonify({"success": False, "error": "لم يتم التعرف على حرف"})
    if confidence < CAPTURE_CONFIDENCE_THRESHOLD:
        return jsonify(
            {
                "success": False,
                "error": f"الثقة منخفضة ({confidence:.0%}) — ثبّت يدك",
                "confidence": confidence,
            }
        )
    return jsonify({"success": True, "letter": letter, "confidence": confidence})


@app.route("/api/answer", methods=["POST"])
def get_answer():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()
    top_k = int(data.get("top_k", 1))
    ui = _ui_from_request_json(data)
    if not question:
        return jsonify({"success": False, "error": "السؤال فارغ"})
    result = run_advisory_query(
        question,
        ui,
        top_k=top_k,
        conversation=_conversation_from_request_json(data),
    )
    result["ui_language"] = ui
    return jsonify(result)


@app.route("/api/chatbot", methods=["POST"])
def chatbot_endpoint():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()
    top_k = int(data.get("top_k", 1))
    with_audio = bool(data.get("with_audio", False))
    with_video = bool(data.get("with_video", False))
    ui = _ui_from_request_json(data)

    if not question:
        return jsonify({"success": False, "error": "السؤال فارغ"}), 400

    result = run_advisory_query(
        question,
        ui,
        top_k=top_k,
        conversation=_conversation_from_request_json(data),
    )
    if not result.get("success"):
        return jsonify(result)

    result["ui_language"] = ui
    answer_ar = str(result.get("answer_ar") or result.get("answer", "")).strip()
    tts_text = str(result.get("answer", "")).strip()
    tts_lang = "en" if ui == "en" else "ar"

    if with_audio:
        try:
            tts = gTTS(text=tts_text, lang=tts_lang, slow=False)
            audio_io = io.BytesIO()
            tts.write_to_fp(audio_io)
            audio_io.seek(0)
            import base64

            result["audio_base64"] = base64.b64encode(audio_io.read()).decode("utf-8")
            result["audio_mime"] = "audio/mpeg"
            result["tts_lang"] = tts_lang
        except Exception as exc:
            result["audio_error"] = str(exc)

    if with_video:
        try:
            video_path = generate_video_for_text(answer_ar)
            if video_path:
                result["video_url"] = get_video_url(video_path)
        except Exception as exc:
            result["video_error"] = str(exc)

    return jsonify(result)


@app.route("/api/voice_query", methods=["POST"])
def voice_query():
    """
    نص جاهز من العميل + لغة الواجهة (ui_language) → مسار المستشار + gTTS.
    """
    data = request.get_json(silent=True) or {}
    transcript = str(data.get("text", "")).strip()
    ui = _ui_from_request_json(data)
    if not transcript:
        return jsonify({"success": False, "error": "النص الصوتي فارغ"}), 400

    ui_eff = _ui_from_transcript(transcript, ui)
    result = run_advisory_query(
        transcript,
        ui_eff,
        top_k=1,
        conversation=_conversation_from_request_json(data),
    )
    if not result.get("success"):
        return jsonify(result)

    spoken = _merge_voice_audio_urls(result, ui_eff)
    spoken["query_original"] = transcript
    spoken["transcript"] = transcript
    spoken["ui_language"] = ui_eff
    spoken["transcript_language"] = detect_language(transcript)
    return jsonify(spoken)


@app.route("/api/voice_pipeline", methods=["POST"])
def voice_pipeline():
    """
    مسار متكامل: رفع صوت من المتصفح → تفريغ (Groq Whisper إن وُجد المفتاح، وإلا Whisper المحلي إن وُفّر openai-whisper) → المستشار.
    """
    if "audio" not in request.files or not request.files["audio"]:
        return jsonify({"success": False, "error": "لم يُرفَع ملف صوت"}), 400

    raw = request.files["audio"].read()
    fname = request.files["audio"].filename or "recording.webm"
    ui = normalize_ui_lang(str(request.form.get("ui_language") or request.form.get("source_lang") or "ar"))

    if not raw:
        return jsonify({"success": False, "error": "المقطع الصوتي فارغ"}), 400

    transcript = ""
    stt_engine = "none"
    try:
        from backend.groq_integration import groq_available, transcribe_audio_bytes

        if groq_available():
            transcript = transcribe_audio_bytes(raw, fname)
            stt_engine = "groq_whisper"
    except Exception as exc:
        logger.warning("Groq transcription failed, will try local Whisper if available: %s", exc)

    if not (transcript or "").strip():
        try:
            from backend.whisper_local import transcribe_audio_bytes_local, whisper_local_available

            if whisper_local_available():
                transcript = transcribe_audio_bytes_local(raw, fname)
                stt_engine = "whisper_local"
                logger.info("voice_pipeline: used local Whisper STT")
        except Exception as exc:
            logger.warning("Local Whisper transcription failed: %s", exc)

    if not (transcript or "").strip():
        msg = (
            "تعذّر تحويل الصوت إلى نص: أضف GROQ_API_KEY في .env لتفعيل Groq Whisper، "
            "أو ثبّت openai-whisper للتفريغ المحلي (انظر whisper_local.py)."
        )
        return jsonify({"success": False, "error": msg, "stt_engine": stt_engine}), 503

    ui_eff = _ui_from_transcript(transcript, ui)
    conv = None
    cj = request.form.get("conversation_json")
    if cj:
        try:
            import json

            parsed = json.loads(cj)
            conv = parsed if isinstance(parsed, list) else None
        except Exception:
            conv = None
    result = run_advisory_query(transcript, ui_eff, top_k=1, conversation=conv)
    if not result.get("success"):
        return jsonify({**result, "transcript": transcript, "stt_engine": stt_engine})

    spoken = _merge_voice_audio_urls(result, ui_eff)
    spoken["transcript"] = transcript
    spoken["stt_engine"] = stt_engine
    spoken["ui_language"] = ui_eff
    spoken["transcript_language"] = detect_language(transcript)
    return jsonify(spoken)


@app.route("/api/engine_stats")
def engine_stats():
    return jsonify(get_engine_stats())


@app.route("/api/translate", methods=["POST"])
def api_translate():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    src = str(data.get("source", "auto")).lower().strip()
    tgt = str(data.get("target", "en")).lower().strip()
    if not text:
        return jsonify({"success": False, "error": "النص فارغ"}), 400
    if not tgt:
        return jsonify({"success": False, "error": "target مطلوب"}), 400
    out = ts_translate(text, src, tgt)
    return jsonify({"success": True, "text": out, "source": src, "target": tgt})


@app.route("/api/tts", methods=["POST"])
def text_to_speech():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    lang = str(data.get("lang", "ar")).lower().strip()[:2]
    if lang not in ("ar", "en"):
        lang = "ar"
    if not text:
        return jsonify({"success": False, "error": "النص فارغ"})
    try:
        tts = gTTS(text=text, lang=lang, slow=False)
        audio_io = io.BytesIO()
        tts.write_to_fp(audio_io)
        audio_io.seek(0)
        return send_file(audio_io, mimetype="audio/mpeg", as_attachment=False, download_name="answer.mp3")
    except Exception as exc:
        logger.error("TTS error: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route("/api/sign_video", methods=["POST"])
def sign_video():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    if not text:
        return jsonify({"success": False, "error": "النص فارغ"})
    
    task_id = str(uuid.uuid4())
    _video_tasks[task_id] = {"status": "processing", "video_url": None, "error": None}
    
    def generate_worker():
        try:
            video_path = generate_video_for_text(text)
            if not video_path:
                _video_tasks[task_id] = {"status": "error", "error": "فشل توليد الفيديو"}
            else:
                _video_tasks[task_id] = {"status": "done", "video_url": get_video_url(video_path)}
        except Exception as exc:
            logger.error("Sign video async error: %s", exc)
            _video_tasks[task_id] = {"status": "error", "error": str(exc)}
            
    _video_executor.submit(generate_worker)
    return jsonify({"success": True, "task_id": task_id, "status": "processing"})

@app.route("/api/sign_video/status/<task_id>")
def sign_video_status(task_id):
    if task_id not in _video_tasks:
        return jsonify({"success": False, "status": "error", "error": "المهمة غير موجودة"})
    return jsonify({"success": True, **_video_tasks[task_id]})


@app.route("/api/health")
def health():
    stats = get_engine_stats()
    ga = False
    try:
        ga = groq_available()
    except Exception:
        ga = False
    try:
        from backend.whisper_local import whisper_local_available

        wl = whisper_local_available()
    except Exception:
        wl = False

    return jsonify(
        {
            "status": "ok",
            "module": "sign_lang",
            "version": "1.3.0",
            "sign_model": is_model_ready(),
            "answer_engine": stats.get("ready", False),
            "groq_voice": ga,
            "whisper_local": wl,
            "translation": translation_backend_info(),
            "total_qa": stats.get("total_qa", 0),
            "camera": True,
        }
    )


if __name__ == "__main__":
    print("=" * 55)
    print("  Arabic Sign + QA Chatbot")
    print("=" * 55)
    print(f"  model_ready: {is_model_ready()}")
    print("  http://localhost:5000")
    print("=" * 55)
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True, use_reloader=False)
