"""
Müşteri Hizmetleri AI Chatbot - Backend
=======================================
BERT semantik sınıflandırma, diyalog durum yönetimi ve dinamik yanıt
havuzunu birleştiren Flask backend.
"""

import os
import uuid
from datetime import datetime

from flask import Flask, render_template, request, jsonify, session
from intent_engine import process_message, process_solution_click

# ---------------------------------------------------------------------------
# App Kurulumu
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = os.urandom(32)
app.config["SESSION_TYPE"] = "filesystem"


def _get_conversation():
    """Session'dan konuşma nesnesini alır veya oluşturur."""
    if "conversation" not in session:
        session["conversation"] = {
            "id": str(uuid.uuid4()),
            "messages": [],
            "state": "IDLE",
            "pending_action": None,
            "slots": {},
        }
    conv = session["conversation"]
    # Geriye uyumluluk: eski session'larda state/slots yoksa ekle
    if "state" not in conv:
        conv["state"] = "IDLE"
    if "pending_action" not in conv:
        conv["pending_action"] = None
    if "slots" not in conv:
        conv["slots"] = {}
    return conv


# ---------------------------------------------------------------------------
# API Rotaları
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    _get_conversation()
    return render_template("index.html")


@app.route("/api/welcome", methods=["GET"])
def welcome():
    from intent_engine import _pick_response, _get_time_of_day_key
    msg = _pick_response("greetings", _get_time_of_day_key()) or "İyi günler! Müşteri hizmetlerine hoş geldiniz, nasıl yardımcı olabilirim?"
    return jsonify({"message": msg})


def _unknown_fallback():
    return {
        "message": (
            "Üzgünüm, bu konuyla ilgili şu an bir bilgim yok. "
            "Size sipariş takibi, kargo teslimatı, iade ve değişim, fatura/ödeme, indirim kuponları veya ürün bilgileri gibi müşteri hizmetleri konularında yardımcı olabilirim."
        ),
        "intent_label": "Müşteri Hizmetleri",
        "intent_color": "#64748b",
        "confidence": 50.0,
        "show_confidence": False,
        "solutions": [
            {"id": "kargo_takip", "label": "Kargo Takibi", "desc": "Siparişinizin güncel teslimat durumunu sorgulayın."},
            {"id": "iade_baslat", "label": "İade ve Değişim", "desc": "Ücretsiz iade veya değişim süreci başlatın."},
            {"id": "ozel_indirimler", "label": "Kampanya & Kuponlar", "desc": "Aktif indirim ve avantajlı fırsatları inceleyin."},
        ],
    }


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json() or {}
    text = data.get("text", "").strip()

    if not text:
        return jsonify({"error": "Mesaj boş olamaz."}), 400

    conv = _get_conversation()

    # Birleşik motor ile analiz ve yanıt üret
    try:
        result = process_message(text, conv)
    except Exception as e:
        app.logger.error(f"Chat processing error: {e}", exc_info=True)
        result = _unknown_fallback()

    # Geçmişe ekle
    conv["messages"].append({
        "role": "user",
        "text": text,
        "time": datetime.now().isoformat(),
    })
    conv["messages"].append({
        "role": "assistant",
        "text": result["message"],
        "intent": result.get("intent_label"),
        "time": datetime.now().isoformat(),
    })

    session["conversation"] = conv
    session.modified = True

    return jsonify(result)


@app.route("/api/solution", methods=["POST"])
def solution():
    data = request.get_json() or {}
    solution_id = data.get("solution_id", "")
    solution_label = data.get("solution_label", "")

    conv = _get_conversation()

    # Çözüm buton tıklamasını işle
    try:
        result = process_solution_click(solution_id, solution_label, conv)
    except Exception as e:
        app.logger.error(f"Solution processing error: {e}", exc_info=True)
        result = _unknown_fallback()

    if result.get("show_confidence") and "category_scores" not in result:
        from nli_classifier import format_category_distribution
        result["category_scores"] = format_category_distribution(
            "kargo_teslimat", result.get("confidence", 99.0)
        )

    conv["messages"].append({
        "role": "assistant",
        "text": result["message"],
        "time": datetime.now().isoformat(),
    })

    session["conversation"] = conv
    session.modified = True

    return jsonify(result)


@app.route("/api/comment", methods=["POST"])
def comment():
    data = request.get_json() or {}
    comment_text = data.get("comment", "").strip()

    if not comment_text:
        return jsonify({"error": "Açıklama boş olamaz."}), 400

    conv = _get_conversation()

    # Ek yorumu da aynı motor ile işle
    try:
        result = process_message(comment_text, conv)
    except Exception as e:
        app.logger.error(f"Comment processing error: {e}", exc_info=True)
        result = _unknown_fallback()

    conv["messages"].append({
        "role": "user",
        "text": f"Ek Not: {comment_text}",
        "time": datetime.now().isoformat(),
    })
    conv["messages"].append({
        "role": "assistant",
        "text": result["message"],
        "time": datetime.now().isoformat(),
    })

    session["conversation"] = conv
    session.modified = True

    return jsonify(result)


@app.route("/api/reset", methods=["POST"])
def reset():
    session["conversation"] = {
        "id": str(uuid.uuid4()),
        "messages": [],
        "state": "IDLE",
        "pending_action": None,
        "slots": {},
    }
    session.modified = True
    from intent_engine import _pick_response, _get_time_of_day_key
    msg = _pick_response("greetings", _get_time_of_day_key()) or "İyi günler! Müşteri hizmetlerine hoş geldiniz, nasıl yardımcı olabilirim?"
    return jsonify({"message": msg})


if __name__ == "__main__":
    from nli_classifier import get_encoder, _build_hypothesis_cache
    print("[INFO] AI Modeli yükleniyor...")
    _build_hypothesis_cache()
    print("[INFO] AI Modeli hazır! Flask sunucusu başlatılıyor...")
    app.run(debug=True, port=5000)
