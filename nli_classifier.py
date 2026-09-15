"""
Katman 1: Türkçe Semantik Hipotez & Niyet Sınıflandırıcısı
===========================================================
Sabit CSV veri seti gerektirmez. Her kategori için genişletilmiş
anlamsal hipotez/tanım cümleleri kullanılır.

Model: emrecan/bert-base-turkish-cased-mean-nli-stsb-tr (Türkçe NLI/STS BERT, 768-dim)
Fallback: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
"""

import os
import numpy as np

PRIMARY_MODEL = "emrecan/bert-base-turkish-cased-mean-nli-stsb-tr"
FALLBACK_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# ---------------------------------------------------------------------------
# Kategori → Anlamsal Hipotezler & Tanımlar
# ---------------------------------------------------------------------------
INTENT_HYPOTHESES = {
    "kusurlu_urun": [
        "ürün hasarlı kırık bozuk veya kullanılmış geldi",
        "kutunun içinden parçalar eksik çıktı kutu tam değil",
        "ürün ambalajı açık mühürsüz veya güvenlik bandı yırtık",
        "ürün ikinci el gibi deforme lekeli veya kirli geldi",
        "kozmetik ürün akmış dökülmüş veya kapağı açılmıştı",
        "aldığım ürün arızalı çıktı çalışmıyor ayıplı mal",
        "ürün görseldeki ve açıklamakiyle uyuşmuyor yanıltıcı",
    ],
    "iade_iptal": [
        "ürünün bedeni numarası kalıbı veya rengi uymadı",
        "aldığım ürünü iade etmek veya geri göndermek istiyorum",
        "siparişimi iptal etmek veya ücret iadesi almak istiyorum",
        "ürün tenime veya ayağıma uymadı değişim yapmak istiyorum",
        "farklı model veya doğru beden ile değişim talep ediyorum",
        "vazgeçtim ürünü geri yollamak istiyorum",
    ],
    "kargo_teslimat": [
        "kargom nerede kaldı teslimat ne zaman yapılacak",
        "siparişim gecikti henüz elime ulaşmadı bekliyorum",
        "kargo takip numaram ile kargomun yerini sorgulamak istiyorum",
        "teslimat adresimi güncellemek veya değiştirmek istiyorum",
        "kurye adrese gelmedi kargo şubesinden bilgi almak istiyorum",
    ],
    "odeme_fatura": [
        "faturamda yanlış tutar gözüküyor fatura düzeltme istiyorum",
        "e-faturam e-posta adresime gönderilsin fatura talebi",
        "kredi kartımdan çift çekim yapıldı fazla para çekildi",
        "ödeme hatası oluştu provizyon ve dekont kontrolü",
        "iade tutarım banka hesabıma ne zaman yansıyacak",
    ],
    "hesap_uyelik": [
        "şifremi unuttum hesabıma giriş yapamıyorum şifre sıfırlama",
        "hesap bilgilerimi e-posta adresimi veya telefonumu güncellemek istiyorum",
        "üyeliğimi iptal etmek veya hesabımı silmek istiyorum",
        "doğrulama kodu gelmiyor hesabım kilitlendi askıya alındı",
    ],
    "kampanya_indirim": [
        "indirim kuponum veya promosyon kodum sepetimden düşmüyor",
        "kupon kodumu nasıl kullanırım indirim geçerli mi",
        "aktif kampanyalar özel indirimler ve hediye çekleri",
        "öğrenci indirimi black friday ve sezon fırsatları",
    ],
    "urun_bilgi": [
        "ürünün fiyatı özellikleri stok durumu ve garantisi nedir",
        "ürünün boyutları malzeme içeriği ve kumaş kalitesi",
        "bu ürün orijinal mi garantisi var mı stokta var mı",
    ],
    "genel_sohbet": [
        "merhaba selam günaydın iyi günler iyi akşamlar",
        "teşekkür ederim sağ olun kolay gelsin hoşça kalın",
    ],
}

# ---------------------------------------------------------------------------
# Model ve Hipotez Embedding Önbelleği
# ---------------------------------------------------------------------------
_encoder = None
_hypothesis_cache = {}


def get_encoder():
    """SentenceTransformer Türkçe NLI modelini yükler."""
    global _encoder
    if _encoder is not None:
        return _encoder

    from sentence_transformers import SentenceTransformer

    try:
        print(f"[NLI] Türkçe BERT yükleniyor: {PRIMARY_MODEL}")
        _encoder = SentenceTransformer(PRIMARY_MODEL)
        print("[NLI] Model hazır.")
    except Exception as e1:
        print(f"[NLI] Fallback model deneniyor ({e1})...")
        _encoder = SentenceTransformer(FALLBACK_MODEL)

    return _encoder


def _build_hypothesis_cache():
    """Hipotez cümlelerinin embedding'lerini bir kez hesaplar."""
    global _hypothesis_cache
    if _hypothesis_cache:
        return _hypothesis_cache

    encoder = get_encoder()
    for cat, hypotheses in INTENT_HYPOTHESES.items():
        embs = encoder.encode(hypotheses, normalize_embeddings=True, show_progress_bar=False)
        _hypothesis_cache[cat] = embs

    return _hypothesis_cache


# ---------------------------------------------------------------------------
# Sınıflandırıcı Fonksiyon
# ---------------------------------------------------------------------------
def classify_intent_nli(text):
    """
    Kullanıcı metnini Türkçe BERT semantik hipotez eşleştirmesi ile sınıflandırır.

    Returns:
        (category, confidence_pct, scores_dict)
    """
    encoder = get_encoder()
    cache = _build_hypothesis_cache()

    query_emb = encoder.encode([text], normalize_embeddings=True, show_progress_bar=False)[0]

    category_scores = {}
    for cat, hyp_embs in cache.items():
        # Kullanıcı cümlesi ile kategorinin hipotezleri arasındaki kosinüs benzerlikleri
        sims = np.dot(hyp_embs, query_emb)
        # En iyi eşleşen ilk 2 hipotezin ortalaması
        top_sims = sorted(sims, reverse=True)[:2]
        category_scores[cat] = float(np.mean(top_sims))

    sorted_cats = sorted(category_scores.items(), key=lambda x: x[1], reverse=True)
    top_cat, top_sim = sorted_cats[0]

    # Kalibre edilmiş güven skoru (0-100)
    confidence = round(min(99.0, max(40.0, (top_sim ** 1.1) * 115)), 1)
    scores_dict = {c: round(s * 100, 1) for c, s in sorted_cats}

    # Eşik değeri altındaysa veya müşteri hizmetleri kapsamı dışındaysa bilinmeyen olarak işaretle
    if top_sim < 0.32:
        return "bilinmeyen", confidence, scores_dict

    return top_cat, confidence, scores_dict


# ---------------------------------------------------------------------------
# Kategori Meta Bilgisi
# ---------------------------------------------------------------------------
INTENT_META = {
    "kusurlu_urun": {"label": "Kusurlu / Hasarlı Ürün", "color": "#e11d48"},
    "iade_iptal": {"label": "İade ve İptal", "color": "#059669"},
    "kargo_teslimat": {"label": "Kargo ve Teslimat", "color": "#0d9488"},
    "odeme_fatura": {"label": "Ödeme ve Fatura", "color": "#d97706"},
    "hesap_uyelik": {"label": "Hesap ve Üyelik", "color": "#2563eb"},
    "kampanya_indirim": {"label": "Kampanya ve İndirim", "color": "#ea580c"},
    "urun_bilgi": {"label": "Ürün Bilgisi", "color": "#64748b"},
    "genel_sohbet": {"label": "Genel Sohbet", "color": "#6b7280"},
    "bilinmeyen": {"label": "Müşteri Hizmetleri", "color": "#64748b"},
}


def get_intent_meta(category):
    return INTENT_META.get(category, {"label": "Destek", "color": "#64748b"})


def format_category_distribution(selected_cat, confidence, raw_scores=None):
    """
    Kategori güven skorları dağılımını arayüz için hazırlar.
    Seçilen kategorinin skoru `confidence` ile tam uyumludur (is_top: True).
    Diğer kategoriler BERT benzerlik skorlarına göre kalibre edilip yüksekten
    düşüğe sıralanmış liste olarak döndürülür.
    """
    distribution = []
    # Dağılımda yalnızca operasyonel iş alanları (domain kategorileri) yer alır;
    # 'genel_sohbet' ve 'bilinmeyen' hariç tutulur.
    main_cats = [c for c in INTENT_META.keys() if c not in ("bilinmeyen", "genel_sohbet")]

    top_raw = 65.0
    if raw_scores and isinstance(raw_scores, dict):
        sim_values = [v for k, v in raw_scores.items() if k in main_cats]
        if sim_values:
            top_raw = max(sim_values)

    conf_val = float(confidence) if confidence is not None else 85.0

    for cat in main_cats:
        meta = INTENT_META.get(cat, {"label": cat, "color": "#64748b"})
        if cat == selected_cat:
            score = round(conf_val, 1)
            is_top = True
        else:
            if raw_scores and cat in raw_scores:
                raw_val = float(raw_scores[cat])
                ratio = max(0.0, raw_val / max(top_raw, 1.0))
                calibrated = round(min(conf_val - 2.0, max(1.5, ratio * (conf_val * 0.55 + 8.0))), 1)
                score = calibrated
            else:
                score = round(max(3.0, (conf_val * 0.15)), 1)
            is_top = False

        distribution.append({
            "category": cat,
            "label": meta["label"],
            "color": meta["color"],
            "score": score,
            "is_top": is_top,
        })

    # is_top kategorisi en başta, diğerleri skora göre azalan sıralanır
    distribution.sort(key=lambda x: (not x["is_top"], -x["score"]))
    return distribution
