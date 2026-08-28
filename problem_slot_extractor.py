"""
Katman 2: Problem Tipi + Aksiyon Çıkarıcı
==========================================
Kullanıcının cümlesinden iki boyutu çıkarır:

1. PROBLEM_TYPE — Ne tür bir sorun?
   (EKSIK_PARCA, KUSURLU_HASARLI, KULLANILMIS, BEDEN_UYUMSUZ, ...)

2. DESIRED_ACTION — Kullanıcı ne istiyor?
   (DEGISIM, IADE, EKSIK_PARCA_GONDERIM, SIKAYET, BILGI)

3. ENTITIES — Hangi varlıklar bahsedildi?
   (ürün adı, model kodu, renk, beden numarası)

Bu çıkarım anlam tabanlıdır — yalnızca sabit anahtar kelime listesine
değil, örüntü eşleştirmelerine ve semantik benzerliğe dayanır.
Sonuçlar Katman 3'te dinamik yanıt üretiminde kullanılır.
"""

import re

# ---------------------------------------------------------------------------
# Problem Tipi Desenleri
# ---------------------------------------------------------------------------
PROBLEM_TYPE_PATTERNS = [
    {
        "type": "EKSIK_PARCA",
        "label": "Eksik Parça",
        "patterns": [
            r"\b(eksik|çıkmadı|cıkmadı|yok|tam değil|tam degil|çıkmamış|içinde yok|kutudan çıkmadı|içindekiler)\b",
            r"\b(vida|tuş|tus|kablo|adaptör|adaptor|şarj aleti|kulakl[ıi]k|pil|uzaktan kumanda|stand|kol|ayak|parça|parca)\b.*\b(eksik|yok|çıkmadı)\b",
        ],
        "exclude": [r"\b(stok|tükendi)\b"],
    },
    {
        "type": "KULLANILMIS",
        "label": "Kullanılmış / Açılmış Ürün",
        "patterns": [
            r"\b(kullanılmış|kullanilmis|kullanılmıştı|ikinci el|2\.el|sıfır değil|sifir degil)\b",
            r"\b(ambalaj|ambalajı|bandı|güvenlik band[ıi]|kapatma|etiket)\b.*(aç[ıi]k|yırtık|sökük|kopuk|açılmış|bozuk)\b",
            r"\b(açılmış|acilmis|açık geldi|aç[ıi]ktı|mühürsüz|muhursuz)\b",
            r"\b(izli|lekeli|kirli|parmak izi|parmak izi|akmış|dökülmüş|döküntü)\b",
        ],
        "exclude": [],
    },
    {
        "type": "KUSURLU_HASARLI",
        "label": "Kusurlu / Hasarlı Ürün",
        "patterns": [
            r"\b(kırık|kirik|hasarlı|hasarli|ezilmiş|ezilmis|ezik|çatlak|catlak|deforme)\b",
            r"\b(çalışmıyor|calısmiyor|arızalı|arizali|bozuk|bozulmuş|yanmış|yanmis)\b",
            r"\b(ayıplı|ayipli|kusurlu|hatal[ıi] ürün|defolu)\b",
        ],
        "exclude": [],
    },
    {
        "type": "BEDEN_RENK_UYUMSUZ",
        "label": "Beden / Renk Uyumsuzluğu",
        "patterns": [
            r"\b(küçük|kucuk|büyük|buyuk|dar|bol|kısa|uzun|uymuyor|uymadı|uymadi|olmadı|olmadi)\b",
            r"\b(beden|beden[im]|numara[m]?|ölçü|olcu|kalıp|kalip|ten[im]e|cilt[im]e|renge|tona)\b.*(uymadı|olmadı|farklı|yanlış)\b",
            r"\b(siyah geldi|mavi geldi|rengi farklı|yanlış renk|renk[i]? uymadı)\b",
        ],
        "exclude": [],
    },
    {
        "type": "YANLIS_URUN",
        "label": "Yanlış / Farklı Ürün",
        "patterns": [
            r"\b(yanlış model|yanlis model|farklı model|farkli model|yanlış ürün|yanlis urun|başka ürün|baska urun|farklı ürün|farkli urun)\b",
            r"\b(başkasının siparişi|baska siparis|karışmış|karismis|bambaşka|uyumlu değil|uyumlu degil|istediğim değil)\b",
            r"\b(sipariş etmedim|siparis etmedim|almadığım|almadim)\b",
        ],
        "exclude": [],
    },
    {
        "type": "AKMIS_DOKULMUS",
        "label": "Akan / Dökülen Ürün",
        "patterns": [
            r"\b(aktı|akmış|akmis|döküldü|dökülmüş|dokulmus|sızdı|sizdi|patladı|patlamış|akıyor|sızıyor)\b",
        ],
        "exclude": [],
    },
]

# ---------------------------------------------------------------------------
# Aksiyon Desenleri
# ---------------------------------------------------------------------------
ACTION_PATTERNS = [
    {
        "action": "DEGISIM",
        "label": "Değişim",
        "patterns": [
            r"\b(değişim|degisim|değiştirilsin|değiştirmek|degistirmek|değiştir[in]?|yenisiyle değişim|yenisini istiyorum)\b",
            r"\b(ayn[ıi] ürünü|yenisi gelsin|değiştirebilir mi|swap)\b",
        ],
    },
    {
        "action": "IADE",
        "label": "İade",
        "patterns": [
            r"\b(iade|geri gönder|geri gondereyim|geri almak|para iadesi|param[ıi] istiyorum|para ger[ie])\b",
            r"\b(iade etmek|iade edeyim|iade kabul|iade almak|iade[yi] başlat)\b",
        ],
    },
    {
        "action": "EKSIK_PARCA_GONDERIM",
        "label": "Eksik Parça Gönderimi",
        "patterns": [
            r"\b(eksik[i]? gönder|eksik parça gönder|eksiği tamamla|eksik[i]? yolla)\b",
            r"\b(sadece[si]? eksik[i]?|parçay[ıi] gönder)\b",
        ],
    },
    {
        "action": "SIKAYET",
        "label": "Şikayet",
        "patterns": [
            r"\b(şikâyet|şikayet|sikayet|şikayetçiyim|sikayetciyim|üst birime|resmi şikayet)\b",
            r"\b(rezalet|skandal|hayal kırıklığı|hayal kirikligi|mağdurum|magdurum|mahkeme)\b",
        ],
    },
    {
        "action": "BILGI",
        "label": "Bilgi",
        "patterns": [
            r"\b(ne yapmalıyım|ne yapabilirim|ne yapılır|nasıl|nasil|mümkün mü|mumkun mu)\b",
            r"\b(bilgi|soru|açıkla|acikla|anlat|anlamak|öğrenmek|ogretmen)\b",
        ],
    },
]

# ---------------------------------------------------------------------------
# Varlık Çıkarıcı (Entity Extractor)
# ---------------------------------------------------------------------------

# Ürün adı örüntüleri
PRODUCT_PATTERNS = [
    r"\b(klavye|mouse|fare|kulaklık|kulaklık|ekran|monitör|laptop|bilgisayar|telefon|tablet|powerbank|şarj aleti|kablo|hdmi)\b",
    r"\b(oje|ruj|fondöten|kapatıcı|makyaj|parfüm|krem|şampuan|losyon|serum|maskara|göz kalemi)\b",
    r"\b(babet|ayakkabı|sneaker|spor ayakkabı|bot|çizme|sandalet|terlik)\b",
    r"\b(elbise|bluz|gömlek|pantolon|kazak|hoodie|ceket|mont|kaban|yelek|tişört|jean)\b",
    r"\b(çanta|sırt çantası|valiz|bavul|cüzdan|kemer)\b",
    r"\b(kılıf|koruyucu|cam koruyucu|ekran koruyucu|adaptör|dönüştürücü)\b",
]

# Renk örüntüleri
COLOR_PATTERN = r"\b(siyah|beyaz|kırmızı|kirmizi|mavi|lacivert|yeşil|yesil|sarı|sari|pembe|mor|turuncu|gri|kahve|bej|krem|altın|gümüş)\b"

# Beden / numara örüntüleri
SIZE_PATTERN = r"\b(XS|S|M|L|XL|XXL|3XL|[3-4][0-9]|[1-9][0-9] beden|\b(küçük|büyük|orta)\b)\b"

# Model / sipariş kodu örüntüleri
MODEL_CODE_PATTERN = r"\b([A-Za-z]{1,6}[0-9]{2,8}|[0-9]{6,12})\b"


def extract_entities(text):
    """Kullanıcının metninden ürün, renk, beden ve model kodunu çıkarır."""
    entities = {
        "product": None,
        "color": None,
        "size": None,
        "model_code": None,
        "raw_problem": None,  # Kullanıcının kendi ifadesi
    }

    t = text.lower()

    # Ürün
    for pattern in PRODUCT_PATTERNS:
        m = re.search(pattern, t, re.IGNORECASE)
        if m:
            entities["product"] = m.group(0)
            break

    # Renk
    m = re.search(COLOR_PATTERN, t, re.IGNORECASE)
    if m:
        entities["color"] = m.group(0)

    # Beden / numara
    m = re.search(SIZE_PATTERN, t, re.IGNORECASE)
    if m:
        entities["size"] = m.group(0)

    # Model kodu (sayı/harf karışımı — "klavye123", "SIP-849102" vb.)
    m = re.search(MODEL_CODE_PATTERN, text)
    if m:
        candidate = m.group(0)
        # Çok kısa ve saf sayı değilse model kodu say
        if len(candidate) >= 4 and not candidate.isdigit():
            entities["model_code"] = candidate

    # Ham problem ifadesi (ilk 60 karakter)
    entities["raw_problem"] = text[:60].strip()

    return entities


# ---------------------------------------------------------------------------
# Soru & Detay Sorgulama Desenleri (Knowledge & Rule Queries)
# ---------------------------------------------------------------------------
DETAIL_QUERY_PATTERNS = [
    {
        "query_type": "COUPON_EXPIRY",
        "label": "Kupon Geçerlilik Süresi",
        "patterns": [
            r"\b(geçerlilik|gecerlilik|süresi|suresi|tarihi|tarihinde|ne zamana kadar|son gün|son gun|bitiş|bitis|vadesi|geçerli mi)\b",
            r"\b(ne zaman biter|ne zaman bitiyor|kaç gün geçerli|kac gun gecerli)\b",
        ],
    },
    {
        "query_type": "COUPON_USAGE_LIMIT",
        "label": "Kullanım Limiti",
        "patterns": [
            r"\b(kaç kez|kac kez|kaç defa|kac defa|kaç kere|kac kere|kaç defalık|tek kullanımlık|birden fazla|tekrar|sınır|limit)\b",
            r"\b(yararlanabilirim|kullanabilir miyim|kullanılır mı|hakkım var)\b.*\b(kaç|kac|sınır|limit|defa|kere|kez)\b",
        ],
    },
    {
        "query_type": "COUPON_COMBINE",
        "label": "Kupon / Puan Birleştirme",
        "patterns": [
            r"\b(birleştir|birlestir|birleşir mi|birlestirebilir|aynı anda|2 kupon|iki kupon|birlikte)\b",
            r"\b(puan.*kupon|kupon.*puan)\b",
        ],
    },
    {
        "query_type": "COUPON_MIN_BASKET",
        "label": "Minimum Sepet Şartı",
        "patterns": [
            r"\b(alt limit|alt limit[i]?|minimum sepet|en az kaç|alt sınır|şartı var mı|sepet tutarı)\b",
        ],
    },
    {
        "query_type": "REFUND_TIME",
        "label": "Para İadesi Süresi",
        "patterns": [
            r"\b(para[m]?|ücret|ucret|iade tutarı|tutar[ıi])\b.*\b(ne zaman|kaç gün|kac gun|hesaba|kartıma|karta|yatar|geçer|aktarılır)\b",
            r"\b(ne zaman yatar|kaç günde yatar|iade süresi para)\b",
        ],
    },
    {
        "query_type": "RETURN_SHIPPING_FEE",
        "label": "İade Kargo Ücreti",
        "patterns": [
            r"\b(kargo ücretli mi|kargo parası|ücret ödüyor muyum|kargo ücreti var mı|ücretsiz mi kargo)\b",
            r"\b(iade kargo|iade gönderimi)\b.*\b(ücret|ucret|bedava|ücretsiz|kargo parası)\b",
        ],
    },
    {
        "query_type": "RETURN_DURATION",
        "label": "İade Süresi",
        "patterns": [
            r"\b(iade süresi|iade hakkı|kaç gün içinde|14 gün|cayma süresi|iade zamanı)\b",
        ],
    },
    {
        "query_type": "SHIPPING_TIME_WINDOW",
        "label": "Teslimat Saatleri",
        "patterns": [
            r"\b(saat kaçta|saat kacta|dağıtım saati|teslimat saati|ne zaman gelir|kurye ne zaman)\b",
        ],
    },
    {
        "query_type": "ORIGINAL_WARRANTY",
        "label": "Orijinallik ve Garanti",
        "patterns": [
            r"\b(orijinal mi|orjinal mi|garantili mi|garanti süresi|fatura var mı|distribütör)\b",
        ],
    },
]


def extract_detail_query(text):
    """Metinden soru tipini ve hedef kupon/kampanyayı çıkarır."""
    t = text.lower()
    
    # 1. Kupon veya kampanya adı tespiti
    detected_target = None
    if "genc15" in t or "genç15" in t or "öğrenci" in t or "ogrenci" in t:
        detected_target = "GENC15"
    elif "dogumgunu" in t or "doğum günü" in t or "dogumgunu20" in t:
        detected_target = "DOGUMGUNU20"
    elif "sepette10" in t or "sepet indirimi" in t:
        detected_target = "SEPETTE10"
    elif "sepet tamamlama" in t:
        detected_target = "SEPET_TAMAMLAMA"
    elif "vip kargo" in t or "kargo kuponu" in t:
        detected_target = "KARGO"
    elif "hosgeldin" in t or "hoş geldin" in t:
        detected_target = "HOSGELDIN"
    elif "3al2ode" in t or "3 al 2 öde" in t:
        detected_target = "3AL2ODE"

    # 2. Soru türü tespiti
    detected_query = None
    detected_label = None

    for config in DETAIL_QUERY_PATTERNS:
        for pattern in config["patterns"]:
            if re.search(pattern, t, re.IGNORECASE):
                detected_query = config["query_type"]
                detected_label = config["label"]
                break
        if detected_query:
            break

    return {
        "query_type": detected_query,
        "query_label": detected_label,
        "target": detected_target,
    }


def extract_problem_type(text):
    """
    Metinden problem tipini, istenen aksiyonu ve detay soru türünü çıkarır.
    """
    t = text.lower()

    # Problem tipi tespiti
    best_problem = None
    best_problem_label = None
    best_score = 0

    for config in PROBLEM_TYPE_PATTERNS:
        excluded = any(re.search(p, t) for p in config.get("exclude", []))
        if excluded:
            continue

        score = 0
        for pattern in config["patterns"]:
            if re.search(pattern, t, re.IGNORECASE):
                score += 1

        if score > best_score:
            best_score = score
            best_problem = config["type"]
            best_problem_label = config["label"]

    # Aksiyon tespiti
    detected_action = None
    detected_action_label = None

    for config in ACTION_PATTERNS:
        for pattern in config["patterns"]:
            if re.search(pattern, t, re.IGNORECASE):
                detected_action = config["action"]
                detected_action_label = config["label"]
                break
        if detected_action:
            break

    # Varlık çıkarımı
    entities = extract_entities(text)

    # Detay / Kural sorusu çıkarımı
    detail_query = extract_detail_query(text)

    return {
        "problem_type": best_problem if best_score > 0 else None,
        "problem_label": best_problem_label if best_score > 0 else None,
        "action": detected_action,
        "action_label": detected_action_label,
        "entities": entities,
        "problem_score": best_score,
        "detail_query": detail_query,
    }

