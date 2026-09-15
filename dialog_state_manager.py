"""
Dinamik Çok Turlu Diyalog & Durum Yöneticisi (Zero-Loop Dialog Manager)
======================================================================
1. Fotoğraf 1 Stili: Doğal, akıcı, tek parça ve kompakt yanıtlar.
2. Slot Reuse: Sipariş numarası, e-posta veya kupon kodu tekrar sorulmaz.
3. Sıfır Çıkmaz Sokak: Her yanıttan sonra ilgili devam adımları sunulur.
4. Gerçek Kupon Doğrulama: Kayıtlı kuponlar denetlenir.
"""

import re

# ---------------------------------------------------------------------------
# Sistemde Kayıtlı Geçerli Kuponlar
# ---------------------------------------------------------------------------
VALID_COUPONS = {
    "DOGUMGUNU20": {"discount": "%20 İndirim", "desc": "Tüm kategorilerde geçerli doğum günü indirimi.", "min_basket": "Alt limitsiz"},
    "GENC15": {"discount": "%15 İndirim", "desc": "Teknoloji ve giyim kategorilerinde öğrenci/genç indirimi.", "min_basket": "Alt limitsiz"},
    "SEPETTE10": {"discount": "%10 İndirim", "desc": "500 TL ve üzeri tüm sepetlerde anında indirim.", "min_basket": "500 TL"},
    "KARGO": {"discount": "Ücretsiz Kargo", "desc": "Tüm siparişlerde koşulsuz ücretsiz teslimat.", "min_basket": "Alt limitsiz"},
    "HOSGELDIN": {"discount": "100 TL İndirim", "desc": "İlk alışverişinize özel hoş geldin indirimi.", "min_basket": "300 TL"},
    "3AL2ODE": {"discount": "3 Al 2 Öde", "desc": "Seçili kozmetik ve giyim ürünlerinde geçerli kampanya.", "min_basket": "3 Adet Ürün"},
}


def check_coupon(code):
    """Kupon kodunun geçerli olup olmadığını kontrol eder."""
    if not code:
        return None
    clean = code.strip().upper()
    return VALID_COUPONS.get(clean)


def is_valid_order_id(text):
    """6-10 haneli sipariş numarası olup olmadığını kontrol eder."""
    clean = text.strip()
    words = clean.split()
    if len(words) > 3:
        return None

    match = re.search(r'\b(\d{6,10})\b', clean)
    if match:
        return match.group(1)

    return None


def is_valid_email(text):
    """Metin içindeki geçerli e-posta adresini ayıklar."""
    match = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text)
    if match:
        return match.group(0)
    return None


def is_valid_coupon_code(text):
    """Kupon kodunu ayıklar."""
    clean = text.strip().upper()
    words = clean.split()
    if len(words) > 2:
        return None
    if re.match(r"^[A-Z0-9\-]{3,12}$", clean):
        return clean
    return None


# ---------------------------------------------------------------------------
# Aksiyon → Resmi Kategori Eşleme Tablosu
# ---------------------------------------------------------------------------
ACTION_CATEGORY_MAP = {
    # 1. Kargo & Teslimat
    "kargo_takip": "kargo_teslimat",
    "kargo_firma_iletisim": "kargo_teslimat",
    "adres_degisikligi": "kargo_teslimat",
    "teslimat_suresi": "kargo_teslimat",
    "kurye_iletisim": "kargo_teslimat",

    # 2. İade ve İptal
    "iade_baslat": "iade_iptal",
    "iade_olustur": "iade_iptal",
    "degisim_talebi": "iade_iptal",
    "degisim_baslat": "iade_iptal",
    "siparis_iptal": "iade_iptal",
    "iade_kosullari": "iade_iptal",
    "iade_tutari": "iade_iptal",

    # 3. Kusurlu / Hasarlı Ürün
    "eksik_parca_talep": "kusurlu_urun",
    "ariza_bildir": "kusurlu_urun",
    "servis_randevu": "kusurlu_urun",
    "sikayet_ilet": "kusurlu_urun",

    # 4. Kampanya ve İndirim
    "ozel_indirimler": "kampanya_indirim",
    "kupon_kullanimi": "kampanya_indirim",
    "kupon_dogrula": "kampanya_indirim",
    "puan_sadakat": "kampanya_indirim",
    "aktif_kampanyalar": "kampanya_indirim",

    # 5. Ürün Bilgisi
    "garanti_sorgula": "urun_bilgi",
    "urun_detay": "urun_bilgi",
    "stok_durumu": "urun_bilgi",

    # 6. Ödeme ve Fatura
    "fatura_duzenleme": "odeme_fatura",
    "odeme_sorunu": "odeme_fatura",
    "taksit_secenekleri": "odeme_fatura",
    "odeme_iade_sorgula": "odeme_fatura",
    "cift_cekim_iptal": "odeme_fatura",
    "cift_cekim": "odeme_fatura",
    "anlasmali_kartlar": "odeme_fatura",

    # 7. Hesap ve Üyelik
    "sifre_sifirlama": "hesap_uyelik",
    "sifre_sifirla": "hesap_uyelik",
    "hesap_guncelleme": "hesap_uyelik",
    "uyelik_yonetimi": "hesap_uyelik",
    "guvenlik_ayarlari": "hesap_uyelik",
}


# ---------------------------------------------------------------------------
# Aksiyon Sonuçlandırıcı Gövdesi
# ---------------------------------------------------------------------------
def _execute_action_body(action_id, session_conv):
    slots = session_conv.get("slots", {})
    order_id = slots.get("order_id", "8520000")
    email = slots.get("email", "musteri@ornek.com")
    coupon = slots.get("coupon_code", "SEPETTE10")

    # 1. Kargo & Teslimat Aksiyonları
    if action_id == "kargo_takip":
        return {
            "message": f"{order_id} numaralı siparişiniz kargo dağıtım merkezindedir. Bugün 18:00'e kadar adresinize teslim edilmesi planlanmaktadır.",
            "intent_label": "Kargo Takip",
            "intent_color": "#0d9488",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "kargo_firma_iletisim", "label": "Kuryeyi Doğrudan Ara", "desc": "Dağıtım kuryesinin telefonuna ulaşın."},
                {"id": "adres_degisikligi", "label": "Komşuma / Güvenliğe Bırak", "desc": "Paket için teslimat notu iletin."},
                {"id": "teslimat_suresi", "label": "Teslimat Süresi Detayları", "desc": "Tahmini varış saatlerini görün."},
            ],
        }

    elif action_id == "kargo_firma_iletisim":
        return {
            "message": f"{order_id} siparişinizin dağıtım kuryesi Ahmet B. (Aras Kargo Merkez Şube). İrtibat numarası: `0850 222 06 06` (Dahili: `4412`). Kuryeniz bölgenizde dağıtımdadır, doğrudan arayabilirsiniz.",
            "intent_label": "Kurye İletişim",
            "intent_color": "#0d9488",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "adres_degisikligi", "label": "Komşuma / Güvenliğe Bırak", "desc": "Paket için teslimat notu ekleyin."},
                {"id": "kargo_takip", "label": "Kargo Takip Durumuna Dön", "desc": "Genel kargo takibini görüntüleyin."},
            ],
        }

    elif action_id == "adres_degisikligi":
        return {
            "message": f"{order_id} numaralı siparişiniz için 'adreste bulunamadığı takdirde bina güvenliğine/komşuya teslim edilsin' notunuz kurye sistemine iletilmiştir.",
            "intent_label": "Teslimat Notu Eklendi",
            "intent_color": "#0d9488",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "kargo_firma_iletisim", "label": "Kuryeyi Doğrudan Ara", "desc": "Kurye irtibat numarasını görüntüleyin."},
                {"id": "kargo_takip", "label": "Kargo Durumuna Geri Dön", "desc": "Teslimat aşamasını inceleyin."},
            ],
        }

    elif action_id == "teslimat_suresi":
        return {
            "message": f"{order_id} numaralı siparişinizin tahmini teslimat süresi 1 iş günüdür. Kurye dağıtım rotasına göre paketiniz bugün teslim edilecektir.",
            "intent_label": "Teslimat Süresi",
            "intent_color": "#0d9488",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "kargo_firma_iletisim", "label": "Kuryeyi Doğrudan Ara", "desc": "Kurye ile iletişime geçin."},
                {"id": "adres_degisikligi", "label": "Komşuma / Güvenliğe Bırak", "desc": "Teslimat notu ekleyin."},
            ],
        }

    # 2. İade, Değişim & Sipariş İptali Aksiyonları
    elif action_id == "eksik_parca_talep":
        return {
            "message": f"{order_id} numaralı siparişiniz için eksik parça tedarik kaydı açılmıştır. Eksik parça 24 saat içinde hazırlanıp adresinize ücretsiz kargolanacaktır.",
            "intent_label": "Eksik Parça Talebi Alındı",
            "intent_color": "#059669",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "iade_baslat", "label": "Vazgeçip Ürünü İade Et", "desc": "Parça beklemek yerine ürünü iade edin."},
                {"id": "sikayet_ilet", "label": "Müşteri Temsilcisine Not İlet", "desc": "Özel notunuzu yetkiliye iletin."},
            ],
        }

    elif action_id in ["iade_baslat", "iade_olustur"]:
        return {
            "message": f"{order_id} siparişiniz için ücretsiz iade kargo kodunuz: `98421094`. Paketinizi Yurtiçi, MNG veya Aras Kargo şubelerine teslim edebilirsiniz. Ücret iadesi ürün depoya ulaştığı gün bankanıza aktarılır.",
            "intent_label": "İade Talebi Oluşturuldu",
            "intent_color": "#059669",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "iade_tutari", "label": "İade Tutarını Öğren", "desc": "Geri ödenecek toplam tutarı görüntüleyin."},
                {"id": "degisim_talebi", "label": "İade Yerine Değişim İste", "desc": "Ürünü yenisiyle değiştirmek için tıklayın."},
                {"id": "iade_kosullari", "label": "İade Koşullarını İncele", "desc": "Tüm kurallara göz atın."},
            ],
        }

    elif action_id in ["degisim_talebi", "degisim_baslat"]:
        return {
            "message": f"{order_id} siparişiniz için ücretsiz değişim kargo kodunuz: `98421094`. Mevcut ürün depomuza ulaştığı gün yeni ürününüzün kargo çıkışı sağlanacaktır.",
            "intent_label": "Değişim Süreci Başlatıldı",
            "intent_color": "#059669",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "iade_baslat", "label": "Değişim Yerine İade Et", "desc": "Ücret iadesi talebine dönüştürün."},
                {"id": "iade_kosullari", "label": "Değişim Koşullarını İncele", "desc": "Süreç kurallarını görün."},
            ],
        }

    elif action_id == "siparis_iptal":
        return {
            "message": f"{order_id} numaralı siparişinizin iptal işlemi tamamlanmıştır. Ödenen tutar gün içinde bankanıza iade talimatı olarak iletilmiştir.",
            "intent_label": "Sipariş İptal Edildi",
            "intent_color": "#e11d48",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "iade_tutari", "label": "İade Tutarını Görüntüle", "desc": "Hesabınıza aktarılacak tutarı kontrol edin."},
                {"id": "ozel_indirimler", "label": "Yeni Alışveriş İçin İndirimler", "desc": "Hesabınıza tanımlı indirimleri keşfedin."},
            ],
        }

    elif action_id == "iade_kosullari":
        return {
            "message": "Ürünlerinizi teslim aldığınız tarihten itibaren 14 gün içinde koşulsuz ücretsiz iade veya değişim yapabilirsiniz. İade edilecek ürünün orijinal ambalajında ve eksiksiz olması gereklidir.",
            "intent_label": "İade Koşulları",
            "intent_color": "#059669",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "iade_baslat", "label": "Hemen İade Başlat", "desc": "Ücretsiz iade kargo kodu oluşturun."},
                {"id": "degisim_talebi", "label": "Ürün Değişimi Talep Et", "desc": "Birebir değişim süreci başlatın."},
            ],
        }

    # 3. Arıza, Garanti & Servis Aksiyonları
    elif action_id == "ariza_bildir":
        return {
            "message": f"{order_id} siparişiniz için teknik inceleme kaydı açılmıştır. Ücretsiz yetkili servis gönderim kodunuz: `98421094`. Ürün servise ulaştıktan sonra 2 iş günü içinde teknik rapor sunulur.",
            "intent_label": "Arıza Kaydı Açıldı",
            "intent_color": "#e11d48",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "servis_randevu", "label": "Yerinde Servis Randevusu Al", "desc": "Adresinize teknisyen yönlendirilmesini talep edin."},
                {"id": "garanti_sorgula", "label": "Garanti Süresini Kontrol Et", "desc": "Cihaz garanti durumunu öğrenin."},
            ],
        }

    elif action_id == "servis_randevu":
        return {
            "message": f"{order_id} siparişiniz için yarın 10:00 - 14:00 saatleri arasına yerinde teknik servis randevusu oluşturuldu. Teknisyenimiz randevu öncesi sizi telefonla arayacaktır.",
            "intent_label": "Servis Randevusu Onaylandı",
            "intent_color": "#e11d48",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "garanti_sorgula", "label": "Garanti Süresini Gör", "desc": "Cihaz garanti süresini öğrenin."},
                {"id": "sikayet_ilet", "label": "Öncelikli Destek Notu Bırak", "desc": "Temsilciye acil not iletin."},
            ],
        }

    elif action_id == "garanti_sorgula":
        return {
            "message": f"{order_id} siparişinize ait 24 ay resmi distribütör garantisi aktiftir. Kalan garanti süreniz 18 aydır.",
            "intent_label": "Garanti Bilgisi",
            "intent_color": "#0d9488",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "ariza_bildir", "label": "Arıza Kaydı Aç", "desc": "Ücretsiz servis kodu oluşturun."},
                {"id": "servis_randevu", "label": "Yerinde Servis Talep Et", "desc": "Teknisyen randevusu alın."},
            ],
        }

    elif action_id == "sikayet_ilet":
        return {
            "message": f"{order_id} numaralı siparişinizle ilgili #ŞK-849102 numaralı resmi şikayet kaydı oluşturulmuştur. Müşteri deneyimi yöneticimiz gün içinde telefonla sizinle iletişime geçecektir.",
            "intent_label": "Şikayet Kaydı Açıldı",
            "intent_color": "#e11d48",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "iade_baslat", "label": "İade Süreci Başlat", "desc": "Ürünü iade etmek isterseniz kod alın."},
                {"id": "ozel_indirimler", "label": "Müşteri Memnuniyet Kuponları", "desc": "Hesabınıza tanımlı indirimleri görün."},
            ],
        }

    # 4. Kampanya & Kişiye Özel Fırsatlar
    elif action_id == "ozel_indirimler":
        return {
            "message": "Hesabınıza özel %20 Doğum Günü indirimi (`DOGUMGUNU20`) ve %15 Genç/Öğrenci indirimi (`GENC15`) tanımlıdır. Sepetinizde dilediğiniz zaman uygulayabilirsiniz.",
            "intent_label": "Kişiye Özel Fırsatlar",
            "intent_color": "#ea580c",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "kupon_kullanimi", "label": "Kupon Kodunu Doğrula", "desc": "Kuponunuzun geçerlilik durumunu kontrol edin."},
                {"id": "puan_sadakat", "label": "Sadakat Puanlarımı Gör", "desc": "Biriken puan bakiyenizi öğrenin."},
                {"id": "aktif_kampanyalar", "label": "Genel Kampanyaları İncele", "desc": "Tüm geçerli indirimleri listeleyin."},
            ],
        }

    elif action_id == "puan_sadakat":
        return {
            "message": "Sadakat programında `1.450 Puan` (145,00 TL nakit karşılığı) bakiyeniz bulunmaktadır. Gold üye avantajıyla ödeme adımında sepet tutarından anında düşebilirsiniz.",
            "intent_label": "Puan & Sadakat Durumu",
            "intent_color": "#ea580c",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "ozel_indirimler", "label": "Özel İndirim Kuponlarımı Gör", "desc": "Kişiye özel tanımlı kodları görüntüleyin."},
                {"id": "aktif_kampanyalar", "label": "Aktif Kampanyaları Gör", "desc": "Genel indirimleri inceleyin."},
            ],
        }

    elif action_id == "aktif_kampanyalar":
        return {
            "message": "Aktif kampanyalar: 500 TL üzeri %10 indirim (`SEPETTE10`), tüm siparişlerde Ücretsiz Kargo (`KARGO`) ve ilk alışverişe 100 TL hediye (`HOSGELDIN`).",
            "intent_label": "Aktif Kampanyalar",
            "intent_color": "#ea580c",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "kupon_kullanimi", "label": "Kupon Kodu Doğrula", "desc": "Kuponunuzu kontrol edin."},
                {"id": "ozel_indirimler", "label": "Kişiye Özel Fırsatlar", "desc": "Hesabınıza özel indirimleri keşfedin."},
            ],
        }

    elif action_id in ["kupon_kullanimi", "kupon_dogrula"]:
        coupon_upper = coupon.strip().upper() if coupon else ""
        coupon_info = check_coupon(coupon_upper)

        if coupon_info:
            return {
                "message": f"{coupon_upper} kupon kodu sistemimizde geçerlidir ({coupon_info['discount']}). {coupon_info['desc']} Sepet veya ödeme sayfasında İndirim Kodu alanına yazarak kullanabilirsiniz.",
                "intent_label": "Kupon Kodu Geçerli",
                "intent_color": "#059669",
                "confidence": 99.0,
                "show_confidence": True,
                "solutions": [
                    {"id": "ozel_indirimler", "label": "Diğer Özel Fırsatları Gör", "desc": "Hesabınıza tanımlı diğer kodları listeleyin."},
                    {"id": "aktif_kampanyalar", "label": "Genel Kampanyaları Gör", "desc": "Tüm aktif indirimleri inceleyin."},
                ],
            }
        else:
            return {
                "message": f"{coupon_upper} kodlu kupon sistemimizde bulunamadı veya süresi dolmuştur. Lütfen kodu doğru yazdığınızdan emin olunuz veya hesabınıza tanımlı geçerli fırsatları inceleyiniz.",
                "intent_label": "Geçersiz Kupon Kodu",
                "intent_color": "#e11d48",
                "confidence": 99.0,
                "show_confidence": True,
                "solutions": [
                    {"id": "ozel_indirimler", "label": "Geçerli Özel İndirimleri Gör", "desc": "Hesabınıza tanımlı kodları görüntüleyin."},
                    {"id": "aktif_kampanyalar", "label": "Aktif Kampanyaları Gör", "desc": "Genel indirimleri listeleyin."},
                ],
            }

    # 5. Ürün Bilgisi Aksiyonları
    elif action_id == "urun_detay":
        return {
            "message": "İncelediğiniz ürünün teknik özellikleri, boyutları ve malzeme içeriği günceldir. Merak ettiğiniz ürün veya model kodunu yazarak anında sorgulayabilirsiniz.",
            "intent_label": "Ürün Detayları",
            "intent_color": "#64748b",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "stok_sorgula", "label": "Stok Durumu Sorgula", "desc": "Depo stok durumunu öğrenin."},
                {"id": "fiyat_bilgisi", "label": "Fiyat ve Taksit Seçenekleri", "desc": "Ödeme ve vade planlarını inceleyin."},
                {"id": "urun_karsilastirma", "label": "Ürün Karşılaştırma", "desc": "Modeller arası farkları listeleyin."},
            ],
        }

    elif action_id == "stok_sorgula":
        return {
            "message": "İncelediğiniz ürün merkez depomuzda stokta mevcuttur. Saat 16:00'ya kadar verilen siparişlerde aynı gün kargoya teslim edilmektedir.",
            "intent_label": "Stok Bilgisi",
            "intent_color": "#64748b",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "fiyat_bilgisi", "label": "Fiyat ve Kampanyaları Gör", "desc": "Ürüne özel indirimleri kontrol edin."},
                {"id": "urun_detay", "label": "Ürün Özelliklerini İncele", "desc": "Teknik detaylara göz atın."},
            ],
        }

    elif action_id == "fiyat_bilgisi":
        return {
            "message": "Ürünlerimizde en iyi fiyat garantisi ve peşin fiyatına taksit imkanı sunulmaktadır. Kampanya kuponlarıyla sepette ek indirim kazanabilirsiniz.",
            "intent_label": "Fiyat Bilgisi",
            "intent_color": "#64748b",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "taksit_bilgi", "label": "Taksit Seçenekleri", "desc": "Kredi kartı taksit planlarını görün."},
                {"id": "ozel_indirimler", "label": "Kişiye Özel İndirimler", "desc": "Kullanabileceğiniz kuponları listeleyin."},
            ],
        }

    elif action_id == "urun_karsilastirma":
        return {
            "message": "Kararsız kaldığınız modelleri, beden veya renk seçeneklerini yazarak aralarındaki farkları ve teknik detayları kolayca karşılaştırabilirsiniz.",
            "intent_label": "Ürün Karşılaştırma",
            "intent_color": "#64748b",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "urun_detay", "label": "Ürün Özelliklerini İncele", "desc": "Teknik detaylara göz atın."},
                {"id": "stok_sorgula", "label": "Stok Durumunu Sorgula", "desc": "Depo stoklarını kontrol edin."},
            ],
        }

    # 6. Ödeme, Fatura & Taksit Aksiyonları
    elif action_id == "fatura_duzenleme":
        return {
            "message": f"{order_id} numaralı siparişinize ait güncel e-faturanız 15 dakika içinde kayıtlı e-posta adresinize iletilecektir.",
            "intent_label": "Fatura Talebi Alındı",
            "intent_color": "#d97706",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "odeme_sorunu", "label": "Ödeme İnceleme Kaydı", "desc": "Hatalı çekim veya ekstre kontrolü."},
                {"id": "taksit_bilgi", "label": "Taksit Seçenekleri", "desc": "Ödeme planlarını inceleyin."},
            ],
        }

    elif action_id == "odeme_sorunu":
        return {
            "message": f"{order_id} siparişinize ait ödeme inceleme kaydı oluşturulmuştur. Finans birimimiz banka provizyonunu inceleyerek 1 saat içinde SMS ile bilgi verecektir.",
            "intent_label": "Ödeme İnceleme Kaydı",
            "intent_color": "#d97706",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "fatura_duzenleme", "label": "Fatura Talebi Oluştur", "desc": "E-faturanızı tekrar talep edin."},
                {"id": "iade_tutari", "label": "İade Tutarını Sorgula", "desc": "Hesaba aktarılacak tutarı görün."},
            ],
        }

    elif action_id == "taksit_bilgi":
        return {
            "message": "Tüm anlaşmalı kredi kartlarına peşin fiyatına **3 taksit**, 1.000 TL ve üzeri alışverişlerde **6 taksit** imkanı sunulmaktadır. Hangi bankaların anlaşmalı olduğunu görmek için aşağıdaki seçeneği kullanabilirsiniz.",
            "intent_label": "Taksit Seçenekleri",
            "intent_color": "#d97706",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "anlasmali_kartlar", "label": "Anlaşmalı Kredi Kartları", "desc": "Taksit uygulanan banka ve kartların tam listesi."},
                {"id": "fiyat_bilgisi", "label": "Fiyat ve Kampanyaları Gör", "desc": "Ürüne özel indirimleri inceleyin."},
                {"id": "ozel_indirimler", "label": "Kişiye Özel İndirimler", "desc": "Kullanabileceğiniz kuponları görün."},
            ],
        }

    elif action_id == "anlasmali_kartlar":
        return {
            "message": "Taksit imkanı sunan anlaşmalı banka ve kredi kartlarımız:\n• **Ziraat Bankası** — Bankkart (3-6 taksit)\n• **Garanti BBVA** — Bonus Card (3-6 taksit)\n• **İş Bankası** — Maximum Card (3-6 taksit)\n• **Yapı Kredi** — World Card (3-6 taksit)\n• **Akbank** — Axess (3-6 taksit)\n• **Halkbank** — Paraf (3 taksit)\n• **QNB Finansbank** — CardFinans (3-6 taksit)\n• **TEB** — TEB Kredi Kartı (3 taksit)\nTüm kartlarda taksit **peşin fiyatına** uygulanır, faiz eklenmez.",
            "intent_label": "Anlaşmalı Kredi Kartları",
            "intent_color": "#d97706",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "taksit_bilgi", "label": "Taksit Detaylarına Dön", "desc": "Taksit adedi ve tutarlarını görün."},
                {"id": "odeme_sorunu", "label": "Ödeme Sorunu Bildir", "desc": "Hatalı çekim veya provizyon problemi bildirin."},
            ],
        }

    elif action_id == "iade_tutari":
        return {
            "message": f"{order_id} siparişiniz için hesaplanan geri ödeme tutarı: `849,90 TL`'dir. İade onaylandığında tutar kesintisiz olarak kartınıza yansıtılır.",
            "intent_label": "İade Tutarı Bilgisi",
            "intent_color": "#d97706",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "iade_baslat", "label": "İade Kargo Kodunu Gör", "desc": "Ücretsiz kargo iade kodunu alın."},
                {"id": "iade_kosullari", "label": "İade Koşullarını İncele", "desc": "Süreç kurallarına göz atın."},
            ],
        }

    # 7. Hesap & Güvenlik Aksiyonları
    elif action_id in ["sifre_sifirlama", "sifre_sifirla"]:
        return {
            "message": f"{email} adresinize güvenli şifre sıfırlama bağlantısı iletilmiştir. Gelen kutunuzdaki bağlantıya tıklayarak yeni şifrenizi belirleyebilirsiniz.",
            "intent_label": "Şifre Sıfırlama İletildi",
            "intent_color": "#2563eb",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "hesap_guncelleme", "label": "Hesap Bilgilerini Güncelle", "desc": "Adres ve iletişim bilgilerinizi düzenleyin."},
                {"id": "guvenlik_ayarlari", "label": "Güvenlik Ayarlarını Gör", "desc": "İki adımlı doğrulamayı kontrol edin."},
            ],
        }

    elif action_id == "hesap_guncelleme":
        return {
            "message": f"{email} hesabınıza ait profil ve adres güncelleme bağlantısı SMS ve e-posta ile iletilmiştir.",
            "intent_label": "Hesap Güncelleme",
            "intent_color": "#2563eb",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "guvenlik_ayarlari", "label": "Güvenlik Ayarlarını İncele", "desc": "Giriş ve şifre güvenliği."},
                {"id": "uyelik_yonetimi", "label": "Üyelik & Abonelik Yönetimi", "desc": "E-bülten ve SMS izinleri."},
            ],
        }

    elif action_id == "uyelik_yonetimi":
        return {
            "message": "E-bülten, SMS izinlerinizi ve kayıtlı teslimat adreslerinizi Hesabım > Ayarlar bölümünden kolayca güncelleyebilirsiniz.",
            "intent_label": "Üyelik Yönetimi",
            "intent_color": "#2563eb",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "guvenlik_ayarlari", "label": "Güvenlik Ayarlarını İncele", "desc": "İki adımlı doğrulama ayarları."},
                {"id": "hesap_guncelleme", "label": "Profil Bilgilerini Güncelle", "desc": "İletişim ve teslimat adresleri."},
            ],
        }

    elif action_id == "guvenlik_ayarlari":
        return {
            "message": "Hesabınızda İki Adımlı Doğrulama (2FA) aktiftir. Yeni cihaz girişlerinde kayıtlı telefonunuza SMS doğrulama kodu gönderilmektedir.",
            "intent_label": "Güvenlik Ayarları",
            "intent_color": "#2563eb",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "sifre_sifirlama", "label": "Şifremi Sıfırla", "desc": "Yeni şifre bağlantısı talep edin."},
                {"id": "hesap_guncelleme", "label": "Hesap Bilgilerini Güncelle", "desc": "Kayıtlı telefon ve e-postayı düzenleyin."},
            ],
        }


    elif action_id in ["cift_cekim_iptal", "cift_cekim"]:
        return {
            "message": f"{order_id} siparişinize ait çift çekim şikayetiniz finans birimine iletilmiştir. Provizyon iptal kaydı #FN-{order_id[-4:] if len(order_id) >= 4 else '0001'} numarasıyla açılmıştır. Bankanız fazla çekilen tutarı 1-3 iş günü içinde hesabınıza iade edecektir.",
            "intent_label": "Çift Çekim İptal Kaydı",
            "intent_color": "#d97706",
            "confidence": 99.0,
            "show_confidence": True,
            "solutions": [
                {"id": "iade_tutari", "label": "İade Tutarını Sorgula", "desc": "Hesaba aktarılacak tutarı görün."},
                {"id": "fatura_duzenleme", "label": "Fatura Talebi Oluştur", "desc": "E-faturanızı tekrar talep edin."},
            ],
        }

    return {
        "message": f"'{action_id}' talebiniz sistemimize aktarılmıştır. Size yardımcı olabileceğimiz başka bir konu var mı?",
        "intent_label": "İşlem Tamamlandı",
        "intent_color": "#0d9488",
        "confidence": 95.0,
        "show_confidence": False,
        "solutions": [
            {"id": "kargo_takip", "label": "Kargo Durumu Sorgula", "desc": "Siparişinizi takip edin."},
            {"id": "ozel_indirimler", "label": "Özel Fırsatları İncele", "desc": "Tanımlı indirimlerinizi görün."},
        ],
    }


def execute_action(action_id, session_conv):
    """
    Aksiyon gövdesini çalıştırır ve dönen yanıtın intent_label değerini
    HER ZAMAN standart resmi müşteri hizmetleri kategori adına dönüştürür.
    """
    res = _execute_action_body(action_id, session_conv)
    category = ACTION_CATEGORY_MAP.get(action_id, "kargo_teslimat")
    from nli_classifier import get_intent_meta, format_category_distribution
    meta = get_intent_meta(category)

    res["intent_label"] = meta["label"]
    res["intent_color"] = meta["color"]
    res["intent_category"] = category
    res["category_scores"] = format_category_distribution(category, res.get("confidence", 99.0))
    return res



# ---------------------------------------------------------------------------
# Konuşma Durum Makinesi
# ---------------------------------------------------------------------------
class DialogStateMachine:
    @staticmethod
    def process_turn(text, session_conv):
        state = session_conv.get("state", "IDLE")
        pending_action = session_conv.get("pending_action")

        if state == "AWAITING_ORDER_ID":
            order_num = is_valid_order_id(text)
            if order_num:
                session_conv["slots"]["order_id"] = order_num
                session_conv["state"] = "IDLE"
                action_to_run = pending_action or "kargo_takip"
                session_conv["pending_action"] = None
                result = execute_action(action_to_run, session_conv)
                result["handled"] = True
                return result
            else:
                session_conv["state"] = "IDLE"
                session_conv["pending_action"] = None
                return {"handled": False}

        if state == "AWAITING_COUPON_CODE":
            code = is_valid_coupon_code(text)
            if code:
                session_conv["slots"]["coupon_code"] = code
                session_conv["state"] = "IDLE"
                session_conv["pending_action"] = None
                result = execute_action("kupon_kullanimi", session_conv)
                result["handled"] = True
                return result
            else:
                session_conv["state"] = "IDLE"
                session_conv["pending_action"] = None
                return {"handled": False}

        if state == "AWAITING_EMAIL":
            email = is_valid_email(text)
            if email:
                session_conv["slots"]["email"] = email
                session_conv["state"] = "IDLE"
                session_conv["pending_action"] = None
                result = execute_action("sifre_sifirlama", session_conv)
                result["handled"] = True
                return result
            else:
                session_conv["state"] = "IDLE"
                session_conv["pending_action"] = None
                return {"handled": False}

        if state == "IDLE":
            standalone_order = is_valid_order_id(text)
            if standalone_order:
                session_conv["slots"]["order_id"] = standalone_order
                result = execute_action("kargo_takip", session_conv)
                result["handled"] = True
                return result

            clean_coupon = text.strip().upper()
            if clean_coupon in VALID_COUPONS:
                session_conv["slots"]["coupon_code"] = clean_coupon
                result = execute_action("kupon_kullanimi", session_conv)
                result["handled"] = True
                return result

            standalone_email = is_valid_email(text)
            if standalone_email:
                session_conv["slots"]["email"] = standalone_email
                result = execute_action("sifre_sifirlama", session_conv)
                result["handled"] = True
                return result

            # ─── Keyword Follow-up Yönlendirme ─────────────────────────────
            t = text.lower().strip()

            # Gold / Premium üyelik soruları
            if any(kw in t for kw in ["gold", "gold üye", "premium üye", "gold statü", "gold olmak", "gold üyelik"]):
                return {
                    "handled": True,
                    "message": "Gold üyelik bilgileri için lütfen uygulamasımızdaki Hesabım > Sadakat Programı bölümünü ziyaret edin. Mevcut puan ve üyelik seviyenizi buradan takip edebilirsiniz.",
                    "intent_label": "Sadakat Programı",
                    "intent_color": "#ea580c",
                    "confidence": 99.0,
                    "show_confidence": False,
                    "solutions": [
                        {"id": "puan_sadakat", "label": "Puan Bakiyemi Gör", "desc": "Biriken puanlar ve nakit karşılığını öğrenin."},
                        {"id": "aktif_kampanyalar", "label": "Aktif Kampanyalar", "desc": "Geçerli indirimlere göz atın."},
                    ],
                }

            # Anlaşmalı kredi kartı soruları
            if any(kw in t for kw in ["anlaşmalı kart", "anlaşmalı kredi", "hangi kart", "hangi banka", "taksit kart", "taksitli kart"]):
                result = execute_action("anlasmali_kartlar", session_conv)
                result["handled"] = True
                return result

            # Çift çekim
            if any(kw in t for kw in ["çift çekim", "cift cekim", "çift çekti", "iki kere çekti", "2 kere çekildi", "fazla çekildi"]):
                result = execute_action("cift_cekim_iptal", session_conv)
                result["handled"] = True
                return result

            # Kod hatalı / geçersiz kargo/değişim kodu
            if any(kw in t for kw in ["kod hatalı", "kod hatali", "kod gelmiyor", "kod çalışmıyor", "kod geçersiz", "kod yanlış", "kodu kullanamıyorum"]):
                return {
                    "handled": True,
                    "message": "Üzgünüm, kargo/değişim kodunuzda bir sorun oluşmuş olabilir. Yeni bir kod üretebilmemiz için 6 haneli sipariş numaranızı iletmeniz yeterli. Kargo şubesi de aynı kodla ürünü kabul etmiyorsa lütfen 6 haneli sipariş numaranızı paylaşın, anında yeni kod oluşturalım.",
                    "intent_label": "Kod Sorunu",
                    "intent_color": "#e11d48",
                    "confidence": 99.0,
                    "show_confidence": False,
                    "solutions": [
                        {"id": "iade_baslat", "label": "Yeni İade Kodu Al", "desc": "Güncel ücretsiz iade kargo kodu oluşturun."},
                        {"id": "degisim_talebi", "label": "Yeni Değişim Kodu Al", "desc": "Değişim kargo kodunu yenileyin."},
                        {"id": "sikayet_ilet", "label": "Temsilciye İlet", "desc": "Sorunuzu yetkili müşteri temsilcisine aktarın."},
                    ],
                }

        return {"handled": False}


def set_dialog_state(solution_id, session_conv):
    if "slots" not in session_conv:
        session_conv["slots"] = {}

    no_input_actions = {
        "iade_kosullari", "taksit_bilgi", "aktif_kampanyalar", "puan_sadakat",
        "ozel_indirimler", "urun_detay", "stok_sorgula", "fiyat_bilgisi",
        "urun_karsilastirma", "uyelik_yonetimi", "guvenlik_ayarlari",
        "anlasmali_kartlar",
    }

    order_actions = {
        "kargo_takip", "teslimat_suresi", "adres_degisikligi", "kargo_firma_iletisim",
        "iade_baslat", "siparis_iptal", "degisim_talebi", "eksik_parca_talep",
        "ariza_bildir", "garanti_sorgula", "sikayet_ilet", "servis_randevu",
        "fatura_duzenleme", "odeme_sorunu", "iade_tutari",
        "degisim_baslat", "iade_olustur", "teslimat_hizlandir", "cift_cekim_iptal",
    }

    coupon_actions = {"kupon_kullanimi", "kupon_dogrula"}
    email_actions = {"sifre_sifirlama", "sifre_sifirla", "hesap_guncelleme"}

    session_conv["pending_action"] = solution_id

    if solution_id in no_input_actions:
        session_conv["state"] = "IDLE"
        return "READY_TO_EXECUTE"

    if solution_id in order_actions:
        if session_conv["slots"].get("order_id"):
            session_conv["state"] = "IDLE"
            return "READY_TO_EXECUTE"
        else:
            session_conv["state"] = "AWAITING_ORDER_ID"
            return "NEEDS_INPUT"

    elif solution_id in coupon_actions:
        session_conv["state"] = "AWAITING_COUPON_CODE"
        return "NEEDS_INPUT"

    elif solution_id in email_actions:
        if session_conv["slots"].get("email"):
            session_conv["state"] = "IDLE"
            return "READY_TO_EXECUTE"
        else:
            session_conv["state"] = "AWAITING_EMAIL"
            return "NEEDS_INPUT"

    else:
        session_conv["state"] = "IDLE"
        session_conv["pending_action"] = None
        return "READY_TO_EXECUTE"
