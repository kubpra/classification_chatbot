"""
Birleşik Niyet & Yanıt Motoru (3 Katmanlı Anlam Motoru)
========================================================
Mimari:
  Katman 1: Zero-Shot NLI Semantik Sınıflandırıcı (nli_classifier.py)
            (Sabit veri seti gerektirmez; anlamsal hipotezlerle çalışır)
  Katman 2: Problem Tipi + Aksiyon + Varlık Çıkarıcı (problem_slot_extractor.py)
            (Eksik parça, kullanılmış ürün, beden uyumsuzluğu, ürün adı vb.)
  Katman 3: Anlama Dayalı Dinamik Yanıt Üretici & Çözüm Şablonları
            (Kullanıcının bahsettiği varlıkları yanıta entegre eder)
"""

import json
import os
import random
import re
from datetime import datetime

from nli_classifier import classify_intent_nli, get_intent_meta, format_category_distribution
from problem_slot_extractor import extract_problem_type
from dialog_state_manager import DialogStateMachine, set_dialog_state

# ---------------------------------------------------------------------------
# Veri dosyalarını yükle
# ---------------------------------------------------------------------------
_BASE = os.path.dirname(os.path.abspath(__file__))


def _load_json(filename):
    path = os.path.join(_BASE, "data", filename)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    print(f"[ENGINE WARNING] {filename} bulunamadı.")
    return {}


RESPONSE_POOLS = _load_json("response_pools.json")
SOLUTION_TEMPLATES = _load_json("solution_templates.json")

# ---------------------------------------------------------------------------
# Sosyal Mesaj Filtresi (Selamlaşma / Teşekkür / Veda)
# ---------------------------------------------------------------------------
_GREETINGS = [
    "selam", "merhaba", "günaydın", "gunaydin", "iyi günler", "iyi gunler",
    "iyi akşamlar", "iyi aksamlar", "hey", "selamlar", "naber", "nasılsın",
    "selam canım", "selam canim", "merhabalar", "kolay gelsin",
]

_THANKS = [
    "teşekkür", "tesekkur", "sağol", "sagol", "teşekkürler", "tesekkurler",
    "çok sağolun", "eyvallah", "tamamdır", "harika", "harikasın",
]

_FAREWELLS = [
    "hoşça kal", "hosca kal", "görüşürüz", "gorusuruz", "bay bay",
    "iyi günler dilerim", "iyi çalışmalar", "kendinize iyi bakın",
]


def _is_greeting(text):
    t = text.lower().strip()
    for g in _GREETINGS:
        if t == g or t.startswith(g + " ") or t.startswith(g + "!") or t.startswith(g + ","):
            if len(t.split()) <= 4:
                return True
    return False


def _classify_social(text):
    t = text.lower().strip()
    word_count = len(t.split())

    if _is_greeting(t):
        return "greeting"

    for kw in _THANKS:
        if kw in t and word_count <= 5:
            return "thanks"

    for kw in _FAREWELLS:
        if kw in t and word_count <= 5:
            return "farewell"

    return None


def _get_time_of_day_key(text=None):
    """
    Kullanıcı metninde veya sistem saatinde uygun zaman dilimini (morning/afternoon/evening) belirler.
    """
    if text:
        t = text.lower().strip()
        if "günaydın" in t or "gunaydin" in t:
            return "morning"
        elif "iyi akşamlar" in t or "iyi aksamlar" in t or "iyi geceler" in t:
            return "evening"
        elif "iyi günler" in t or "iyi gunler" in t:
            return "afternoon"

    hour = datetime.now().hour
    if 5 <= hour < 12:
        return "morning"
    elif 12 <= hour < 18:
        return "afternoon"
    else:
        return "evening"


def _pick_response(pool_key, sub_key=None):
    pool = RESPONSE_POOLS.get(pool_key)
    if pool is None:
        return None

    # Eğer selamlaşma havuzu sorgulanıyorsa ve sub_key verilmemişse anlık saate göre belirle
    if pool_key == "greetings" and sub_key is None:
        sub_key = _get_time_of_day_key()

    if sub_key and isinstance(pool, dict):
        items = list(pool.get(sub_key, []))
        if "default" in pool:
            items.extend(pool["default"])
        if not items:
            items = pool.get("default", [])
    elif isinstance(pool, list):
        items = pool
    elif isinstance(pool, dict):
        items = []
        for v in pool.values():
            if isinstance(v, list):
                items.extend(v)
    else:
        return None

    return random.choice(items) if items else None


# ---------------------------------------------------------------------------
# Katman 3: Dinamik Yanıt Üretici
# ---------------------------------------------------------------------------
def _generate_dynamic_response(text, nli_cat, problem_info):
    """
    Kullanıcının bahsettiği problemi, ürünü, aksiyonu veya detaylı soru tipini
    analiz ederek duruma tam oturan akıllı ve spesifik bir yanıt üretir.
    """
    prob_type = problem_info.get("problem_type")
    entities = problem_info.get("entities", {})
    product = entities.get("product")
    model_code = entities.get("model_code")
    action = problem_info.get("action")
    detail_query = problem_info.get("detail_query", {})
    query_type = detail_query.get("query_type")
    target = detail_query.get("target")

    # ─── 0. Açık Uçlu Soru & Kural Detayları (Knowledge & Rule Queries) ───
    if query_type == "COUPON_EXPIRY":
        if target == "GENC15":
            msg = "GENC15 indirim kuponunuz (%15 İndirim) ay sonuna kadar (30 gün) geçerlidir. Sepet aşamasında İndirim Kodu alanına yazarak kullanabilirsiniz."
        elif target == "DOGUMGUNU20":
            msg = "DOGUMGUNU20 kupon kodunuz (%20 İndirim) doğum günü ayınız boyunca alt limitsiz olarak geçerlidir."
        elif target == "SEPETTE10":
            msg = "SEPETTE10 kampanyası bu hafta sonuna kadar 500 TL üzeri tüm sepetlerde geçerlidir."
        else:
            msg = "Hesabınıza tanımlı özel indirim kuponları 30 gün boyunca geçerlidir. Sepet aşamasında indirim kodu alanına yazarak kullanabilirsiniz."
        return msg, "Kupon Geçerlilik Bilgisi"

    if query_type == "COUPON_USAGE_LIMIT":
        if target == "SEPET_TAMAMLAMA":
            msg = "Sepet tamamlama fırsatından (750 TL üzerine 100 TL indirim) kampanya dönemi boyunca şartı sağlayan her siparişinizde sınırsız kez yararlanabilirsiniz."
        elif target in ["GENC15", "DOGUMGUNU20", "HOSGELDIN"]:
            msg = f"{target} kupon kodu hesabınıza özel tanımlı olup tek seferlik (1 siparişte) kullanılabilir."
        else:
            msg = "İndirim kupon kodları hesap başına tek seferliktir. Sepet tamamlama ve ücretsiz kargo kampanyalarından ise her siparişinizde tekrar tekrar yararlanabilirsiniz."
        return msg, "Kullanım Limiti Bilgisi"

    if query_type == "COUPON_COMBINE":
        msg = "Bir siparişte tek bir indirim kuponu kullanılabilir. Ancak kazandığınız sadakat puanlarını kupon indiriminizle aynı sepette birleştirerek birlikte kullanabilirsiniz."
        return msg, "Kupon Birleştirme Bilgisi"

    if query_type == "COUPON_MIN_BASKET":
        if target in ["GENC15", "DOGUMGUNU20", "KARGO"]:
            msg = f"{target} kampanyasında herhangi bir alt sepet tutarı sınırı bulunmamaktadır, tüm tutarlarda geçerlidir."
        elif target == "SEPETTE10":
            msg = "SEPETTE10 kuponu için minimum sepet tutarı 500 TL'dir."
        elif target == "SEPET_TAMAMLAMA":
            msg = "Sepet tamamlama indirimi 750 TL ve üzeri siparişlerde 100 TL indirim olarak uygulanır."
        else:
            msg = "Kuponlarımızın minimum sepet şartları kupon detayında belirtilmekte olup genel kuponlarımız alt limitsiz veya 500 TL üzeri olarak sunulmaktadır."
        return msg, "Minimum Sepet Bilgisi"

    if query_type == "REFUND_TIME":
        msg = "İade edilen ürün depomuza ulaştığı gün onaylanır ve aynı gün bankanıza aktarılır. Kartınıza yansıması bankanıza bağlı olarak 1-3 iş günü sürer."
        return msg, "Para İadesi Süresi"

    if query_type == "RETURN_SHIPPING_FEE":
        msg = "Anlaşmalı kargo kodumuz ile yapılan tüm iade ve değişim gönderileri tamamen ücretsizdir. Müşterilerimizden kargo ücreti alınmaz."
        return msg, "İade Kargo Ücreti"

    if query_type == "RETURN_DURATION":
        msg = "Ürünü teslim aldığınız tarihten itibaren 14 gün içinde koşulsuz ücretsiz iade veya değişim hakkınız bulunmaktadır."
        return msg, "İade Süresi Bilgisi"

    if query_type == "SHIPPING_TIME_WINDOW":
        msg = "Kurye teslimatları hafta içi ve cumartesi günleri 09:00 - 18:00 saatleri arasında gerçekleştirilmektedir."
        return msg, "Teslimat Saatleri"

    if query_type == "ORIGINAL_WARRANTY":
        msg = "Tüm ürünlerimiz %100 orijinaldir, 24 ay resmi distribütör garantisi ve adınıza düzenlenmiş e-fatura ile gönderilir."
        return msg, "Orijinallik ve Garanti"

    # ─── 1. Problem Durumları ─────────────────────────────────
    item_ref = ""
    if model_code and product:
        item_ref = f"{model_code} model {product}"
    elif model_code:
        item_ref = f"{model_code} model ürününüz"
    elif product:
        item_ref = f"satın aldığınız {product} ürünü"
    else:
        item_ref = "sipariş ettiğiniz ürün"

    # Eksik Parça
    if prob_type == "EKSIK_PARCA":
        msg = f"Yaşadığınız eksik parça durumu için üzgünüz. {item_ref} ile ilgili eksik bileşen bildiriminiz alınmıştır. Kutudan çıkmayan parçayı adresinize ücretsiz kargolayabilir veya ürünü birebir sıfırıyla değiştirebiliriz."
        return msg, "EKSIK_PARCA"

    # Kullanılmış Ürün
    if prob_type == "KULLANILMIS":
        msg = f"Yaşadığınız olumsuz deneyim için çok özür dileriz. {item_ref} ile ilgili bildiriminiz kalite birimimize iletilmiştir. Bu ürünü ücretsiz iade edebilir veya sıfır kapalı kutu ürünle değiştirebilirsiniz."
        return msg, "KULLANILMIS"

    # Kusurlu / Hasarlı
    if prob_type == "KUSURLU_HASARLI" or prob_type == "AKMIS_DOKULMUS":
        msg = f"Yaşadığınız hasar veya arıza sorunu için üzgünüz. {item_ref} için kusurlu ürün kaydınız oluşturulmuştur. Ürünü ücretsiz göndererek birebir yenisiyle değiştirebilir veya ücret iadesi alabilirsiniz."
        return msg, "KUSURLU_HASARLI"

    # Beden Uyumsuzluğu
    if prob_type == "BEDEN_RENK_UYUMSUZ":
        msg = f"{item_ref} için beden/renk uyumsuzluğu talebinizi anladık. Size tam uyan doğru bedeni temin edebilmemiz için ücretsiz değişim başlatabilir veya ürünü iade edebilirsiniz."
        return msg, "BEDEN_RENK_UYUMSUZ"

    # Yanlış Ürün
    if prob_type == "YANLIS_URUN":
        msg = f"Siparişinizde yanlış ürün gönderildiği için özür dileriz. {item_ref} kaydınızı aldık. Yanlış ürünü ücretsiz göndererek asıl siparişinizin acil kargo çıkışını talep edebilirsiniz."
        return msg, "YANLIS_URUN"

    # ─── 2. Genel NLI Kategori Yanıtları ──────────────────────
    if nli_cat == "kargo_teslimat":
        msg = (
            "Kargonuzun teslimat durumu ve transfer aşamalarını kontrol etmek için "
            "aşağıdaki kargo takip sorgulama seçeneğini kullanabilirsiniz."
        )
        return msg, "kargo_teslimat"

    if nli_cat == "odeme_fatura":
        msg = (
            "Ödeme, fatura veya hesap hareketleri ile ilgili talebinizi inceliyorum. "
            "Fatura düzenleme veya ödeme bildiriminiz için aşağıdaki adımları kullanabilirsiniz."
        )
        return msg, "odeme_fatura"

    if nli_cat == "hesap_uyelik":
        msg = (
            "Hesap ve güvenlik işlemlerinizle ilgili size yardımcı olmaktan memnuniyet duyarım. "
            "Şifre sıfırlama veya hesap güncelleme için aşağıdaki seçenekleri değerlendirebilirsiniz."
        )
        return msg, "hesap_uyelik"

    if nli_cat == "kampanya_indirim":
        msg = (
            "Kampanya ve indirim kuponlarıyla ilgili sorunuzu yanıtlayayım. "
            "Kupon doğrulama veya aktif indirimleri görüntülemek için aşağıdaki seçenekleri kullanabilirsiniz."
        )
        return msg, "kampanya_indirim"

    if nli_cat == "urun_bilgi":
        msg = (
            "Merak ettiğiniz ürünün teknik özellikleri, fiyatı veya stok durumu hakkında "
            "detaylı bilgi almak için aşağıdaki seçenekleri seçebilirsiniz."
        )
        return msg, "urun_bilgi"

    if nli_cat == "bilinmeyen":
        msg = (
            "Üzgünüm, bu konuyla ilgili şu an bir bilgim yok. "
            "Size sipariş takibi, kargo teslimatı, iade ve değişim, fatura/ödeme, indirim kuponları veya ürün bilgileri gibi müşteri hizmetleri konularında yardımcı olabilirim."
        )
        return msg, "bilinmeyen"

    # Varsayılan İade / Genel Yanıt
    msg = (
        "Talebinizi aldım. Size en uygun çözüm adımıyla yardımcı olabilmem için "
        "aşağıdaki seçeneklerden birini belirleyebilirsiniz."
    )
    return msg, nli_cat or "iade_iptal"


# ---------------------------------------------------------------------------
# ANA FONKSİYON: process_message
# ---------------------------------------------------------------------------
def process_message(text, conversation):
    """
    Kullanıcı mesajını 3 katmanlı mimariyle işler:
      1. Sosyal Filtre
      2. Dialog State Machine (Sipariş no / kupon / e-posta bekleme)
      3. Katman 2: Problem Tipi & Varlık Çıkarımı
      4. Katman 1: Zero-Shot NLI Sınıflandırma
      5. Katman 3: Dinamik Yanıt & Çözüm Butonları Üretimi
    """
    if "state" not in conversation:
        conversation["state"] = "IDLE"
    if "pending_action" not in conversation:
        conversation["pending_action"] = None
    if "slots" not in conversation:
        conversation["slots"] = {}

    history = conversation.get("messages", [])

    # ─── 1. Sosyal Filtre ─────────────────────────────────────
    social = _classify_social(text)

    if social == "greeting":
        if len(history) > 1:
            msg = "Tekrar merhaba! Size nasıl yardımcı olabilirim? Yaşadığınız durumu veya merak ettiğiniz konuyu dinliyorum."
        else:
            time_key = _get_time_of_day_key(text)
            msg = _pick_response("greetings", time_key) or "Merhaba! Size nasıl yardımcı olabilirim?"
        return {
            "message": msg,
            "intent_label": "Genel Sohbet",
            "show_confidence": False,
            "solutions": [],
        }

    if social == "thanks":
        msg = _pick_response("thanks_responses") or "Rica ederim, yardımcı olabildiysem ne mutlu!"
        return {
            "message": msg,
            "show_confidence": False,
            "solutions": [
                {"id": "ozel_indirimler", "label": "Günün İndirimlerini Gör", "desc": "Hesabınıza tanımlı fırsatları keşfedin."},
                {"id": "kargo_takip", "label": "Sipariş Takibi", "desc": "Kargo durumunuzu kontrol edin."},
            ],
        }

    if social == "farewell":
        msg = _pick_response("farewells") or "İyi günler dilerim, hoşça kalın!"
        return {
            "message": msg,
            "show_confidence": False,
            "solutions": [
                {"id": "kargo_takip", "label": "Kargo Takip", "desc": "Siparişinizi inceleyin."},
                {"id": "ozel_indirimler", "label": "Günün İndirimleri", "desc": "Fırsatları keşfedin."},
            ],
        }

    # ─── 2. Diyalog Durumu Kontrolü ──────────────────────────
    state_result = DialogStateMachine.process_turn(text, conversation)
    if state_result.get("handled"):
        if state_result.get("show_confidence") and "category_scores" not in state_result:
            state_result["category_scores"] = format_category_distribution("kargo_teslimat", state_result.get("confidence", 99.0))
        return state_result

    # ─── 3. Katman 2: Problem Tipi & Varlık Çıkarımı ──────────
    problem_info = extract_problem_type(text)

    # ─── 4. Katman 1: Zero-Shot NLI Sınıflandırma ────────────
    nli_cat, confidence, _scores = classify_intent_nli(text)

    # Eğer problem_type veya detail_query tespit edildiyse ama NLI bilinmeyen döndüyse kategori ata
    if nli_cat in [None, "bilinmeyen"]:
        if problem_info.get("problem_type") in ["EKSIK_PARCA", "KULLANILMIS", "KUSURLU_HASARLI", "AKMIS_DOKULMUS"]:
            nli_cat = "kusurlu_urun"
            confidence = 85.0
        elif problem_info.get("problem_type") in ["BEDEN_RENK_UYUMSUZ", "YANLIS_URUN"]:
            nli_cat = "iade_iptal"
            confidence = 85.0
        elif problem_info.get("detail_query", {}).get("query_type"):
            nli_cat = "kampanya_indirim" if "COUPON" in problem_info["detail_query"]["query_type"] else "iade_iptal"
            confidence = 95.0

    # ─── 5. Katman 3: Dinamik Yanıt & Şablon Eşleme ──────────
    dynamic_msg, template_key = _generate_dynamic_response(text, nli_cat, problem_info)

    # Detay / Kural sorusu varsa özel butonlar ve yüksek güven ata
    detail_query = problem_info.get("detail_query", {})
    query_type = detail_query.get("query_type")
    show_confidence = True
    selected_cat = nli_cat

    if query_type in ["COUPON_EXPIRY", "COUPON_USAGE_LIMIT", "COUPON_COMBINE", "COUPON_MIN_BASKET"]:
        confidence = 96.5
        show_confidence = True
        selected_cat = "kampanya_indirim"
        solutions = [
            {"id": "kupon_kullanimi", "label": "Kupon Kodunu Doğrula", "desc": "Kuponunuzu kontrol edin."},
            {"id": "ozel_indirimler", "label": "Kişiye Özel Fırsatlar", "desc": "Hesabınıza tanımlı indirimleri görün."},
            {"id": "aktif_kampanyalar", "label": "Aktif Kampanyaları Gör", "desc": "Tüm indirimleri listeleyin."},
        ]
    elif query_type in ["REFUND_TIME", "RETURN_SHIPPING_FEE", "RETURN_DURATION"]:
        confidence = 96.0
        show_confidence = True
        selected_cat = "iade_iptal"
        solutions = [
            {"id": "iade_baslat", "label": "İade Kargo Kodu Al", "desc": "Ücretsiz iade kodu oluşturun."},
            {"id": "iade_kosullari", "label": "İade Koşullarını İncele", "desc": "Tüm iade kurallarını görüntüleyin."},
        ]
    elif query_type == "SHIPPING_TIME_WINDOW":
        confidence = 95.0
        show_confidence = True
        selected_cat = "kargo_teslimat"
        solutions = [
            {"id": "kargo_takip", "label": "Kargo Takip Sorgula", "desc": "Paket durumunu kontrol edin."},
            {"id": "kargo_firma_iletisim", "label": "Kuryeyi Doğrudan Ara", "desc": "Dağıtım kuryesine ulaşın."},
        ]
    elif query_type == "ORIGINAL_WARRANTY":
        confidence = 95.0
        show_confidence = True
        selected_cat = "urun_bilgi"
        solutions = [
            {"id": "urun_detay", "label": "Ürün Özelliklerini İncele", "desc": "Teknik detayları görün."},
            {"id": "garanti_sorgula", "label": "Garanti Süresini Sorgula", "desc": "Cihaz garanti durumunu öğrenin."},
        ]
    elif nli_cat == "bilinmeyen":
        confidence = confidence
        show_confidence = False
        selected_cat = "bilinmeyen"
        solutions = [
            {"id": "kargo_takip", "label": "Kargo Takibi", "desc": "Siparişinizin güncel teslimat durumunu sorgulayın."},
            {"id": "iade_baslat", "label": "İade ve Değişim", "desc": "Ücretsiz iade veya değişim süreci başlatın."},
            {"id": "ozel_indirimler", "label": "Kampanya & Kuponlar", "desc": "Aktif indirim ve avantajlı fırsatları inceleyin."},
        ]
    else:
        # Standart şablon butonları
        template = SOLUTION_TEMPLATES.get(template_key) or SOLUTION_TEMPLATES.get(nli_cat) or {}
        solutions = template.get("solutions", [])
        show_confidence = True
        selected_cat = nli_cat

    # Güven rozeti ve dağılım için HER ZAMAN resmi kategori adı kullanılır
    meta = get_intent_meta(selected_cat)
    intent_label = meta.get("label", "Müşteri Hizmetleri")
    intent_color = meta.get("color", "#64748b")

    category_scores = []
    if show_confidence:
        category_scores = format_category_distribution(selected_cat, confidence, _scores)

    return {
        "message": dynamic_msg,
        "intent_label": intent_label,
        "intent_color": intent_color,
        "confidence": confidence,
        "show_confidence": show_confidence,
        "solutions": solutions,
        "category_scores": category_scores,
    }


# ---------------------------------------------------------------------------
# Çözüm Buton Tıklaması (Zero-Loop Slot Reuse)
# ---------------------------------------------------------------------------
def process_solution_click(solution_id, solution_label, conversation):
    """
    Kullanıcı bir çözüm butonuna tıkladığında çağrılır.
    Slot Reuse: Eğer gerekli bilgi (sipariş no, e-posta, kupon) zaten mevcutsa
    tekrar sormadan DOĞRUDAN işlemi sonuçlandırır!
    """
    from dialog_state_manager import execute_action

    if "state" not in conversation:
        conversation["state"] = "IDLE"
    if "pending_action" not in conversation:
        conversation["pending_action"] = None
    if "slots" not in conversation:
        conversation["slots"] = {}

    status = set_dialog_state(solution_id, conversation)

    # Slot zaten varsa veya girdi gerektirmiyorsa doğrudan çalıştır
    if status == "READY_TO_EXECUTE":
        return execute_action(solution_id, conversation)

    # Girdi gerekiyorsa kullanıcıdan iste
    if solution_id == "eksik_parca_talep":
        return {
            "message": "Eksik parça gönderimini adresinize ücretsiz yapabilmemiz için lütfen 6 haneli sipariş numaranızı paylaşır mısınız?"
        }
    elif solution_id in ["iade_baslat", "iade_olustur", "degisim_talebi", "degisim_baslat"]:
        return {
            "message": "İade veya değişim kargo kodunuzu oluşturabilmemiz için lütfen 6 haneli sipariş numaranızı iletiniz."
        }
    elif solution_id in ["kargo_takip", "teslimat_suresi", "kargo_firma_iletisim", "adres_degisikligi"]:
        return {
            "message": "Kargonuzun güncel durumunu sorgulamak için lütfen 6 haneli sipariş numaranızı paylaşınız."
        }
    elif solution_id in ["ariza_bildir", "sikayet_ilet", "garanti_sorgula"]:
        return {
            "message": "Kayıt açabilmemiz için lütfen ilgili 6 haneli sipariş numaranızı iletiniz."
        }
    elif solution_id in ["fatura_duzenleme", "odeme_sorunu", "iade_tutari"]:
        return {
            "message": "Fatura ve ödeme işleminiz için lütfen 6 haneli sipariş numaranızı paylaşınız."
        }
    elif solution_id in ["sifre_sifirlama", "sifre_sifirla", "hesap_guncelleme"]:
        return {
            "message": "Şifre sıfırlama bağlantısını iletebilmemiz için kayıtlı e-posta adresinizi yazınız."
        }
    elif solution_id in ["kupon_kullanimi", "kupon_dogrula"]:
        return {
            "message": "Kontrol edebilmemiz için lütfen kupon kodunuzu iletiniz."
        }
    else:
        state = conversation.get("state", "IDLE")
        if state == "AWAITING_ORDER_ID":
            return {"message": f"'{solution_label}' işlemi için lütfen 6 haneli sipariş numaranızı iletiniz."}
        else:
            return {"message": f"'{solution_label}' talebiniz işleme alınmıştır. Yardımcı olabileceğim başka bir konu var mı?"}
