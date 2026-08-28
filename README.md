# Müşteri Hizmetleri AI Chatbot

Türkçe müşteri destek mesajlarını gerçek zamanlı olarak sınıflandıran, konuşma durumunu yöneten ve aksiyona dönüştüren Flask tabanlı bir sohbet botu. Türkçe BERT tabanlı semantik NLI sınıflandırma kullanmaktadır.

---

## Mimari

Sistem üç katmanlı bir NLP pipeline ile çalışır:

```
Kullanıcı mesajı
       |
       v
[ Sosyal Filtre ]           -- Selamlaşma, teşekkür, veda tespiti
       |
       v
[ Dialog State Machine ]    -- Sipariş no / kupon / e-posta bekleme durumları
       |
       v
[ Katman 2: Varlık Çıkarımı ]  -- Ürün adı, model, beden, renk, anahtar kelimeler
       |
       v
[ Katman 1: Türkçe NLI BERT ]  -- Semantik intent sınıflandırma (9 kategori)
       |
       v
[ Katman 3: Yanıt Üretici ]    -- Dinamik mesaj + çözüm butonları
       |
       v
[ Aksiyon Yürütücü ]        -- Sipariş sorgu, iade kodu, kupon doğrulama...
```

---

## Proje Yapısı

```text
chatbot_model/
├── app.py                         # Flask backend ve API rotaları
├── intent_engine.py               # Üç katmanlı pipeline orkestrasyonu
├── nli_classifier.py              # Türkçe BERT NLI sınıflandırıcı (Katman 1)
├── problem_slot_extractor.py      # Varlık ve problem tipi çıkarımı (Katman 2)
├── dialog_state_manager.py        # Konuşma durum makinesi ve aksiyon yürütücü
├── requirements.txt               # Python bağımlılıkları
├── .gitignore
├── data/
│   ├── solution_templates.json    # Intent -> çözüm butonu şablonları
│   └── response_pools.json        # Dinamik yanıt havuzları
├── models/
│   └── nli_cache/                 # BERT model ağırlıkları (yerel önbellek)
├── static/
│   ├── style.css                  # Arayüz stilleri
│   └── script.js                  # İstemci tarafı etkileşimler
├── templates/
│   └── index.html                 # HTML arayüz şablonu
└── tests/
    ├── test_domain_cases.py       # 21 domain senaryosu (çok turlu akış dahil)
    └── test_endpoints.py          # 7 Flask endpoint testi
```

---

## Intent Kategorileri

| Kategori | Açıklama |
|---|---|
| `kusurlu_urun` | Hasarlı, eksik parçalı veya ayıplı ürün bildirimi |
| `iade_iptal` | İade, değişim ve sipariş iptali |
| `kargo_teslimat` | Kargo takip, teslimat adresi ve kurye iletişimi |
| `yanlis_urun` | Yanlış veya farklı ürün gönderim şikayeti |
| `beden_uyumsuzlugu` | Beden, numara veya renk uyumsuzluğu |
| `sikayet_ariza` | Teknik arıza, garanti ve resmi şikayet |
| `odeme_fatura` | Ödeme sorunu, fatura düzenleme ve taksit bilgisi |
| `kampanya_indirim` | Kupon doğrulama, puan bakiyesi ve kampanya sorgulama |
| `hesap_guvenlik` | Şifre sıfırlama ve hesap güvenlik ayarları |
| `urun_bilgi` | Stok, fiyat ve ürün özellikleri sorgusu |
| `bilinmeyen` | Kapsam dışı soru — kibar yönlendirme yanıtı |

---

## Konuşma Durumu Yönetimi

`DialogStateMachine`, konuşmanın hangi bilgiyi beklediğini takip eder:

| Durum | Beklenen Girdi |
|---|---|
| `AWAITING_ORDER_ID` | 6 haneli sipariş numarası |
| `AWAITING_COUPON_CODE` | Kupon kodu (SEPETTE10, HOSGELDIN...) |
| `AWAITING_EMAIL` | Kayıtlı e-posta adresi |
| `IDLE` | Herhangi bir yeni mesaj |

Slot reuse aktiftir: sipariş numarası bir kez girildiğinde aynı konuşma boyunca tekrar sorulmaz.

---

## Kurulum ve Çalıştırma

### 1. Gereksinimleri Yükle

```bash
pip install -r requirements.txt
```

### 2. Uygulamayı Başlat

```bash
python app.py
```

Tarayıcıdan `http://127.0.0.1:5000` adresine gidin.

İlk çalıştırmada BERT model ağırlıkları Hugging Face üzerinden indirilir ve `models/nli_cache/` klasörüne önbelleğe alınır. Sonraki çalıştırmalarda yükleme yerel önbellekten yapılır.

### 3. Testleri Çalıştır

```bash
# Tüm domain senaryoları (21 test)
python tests/test_domain_cases.py

# Flask endpoint testleri (7 test)
python -m unittest tests/test_endpoints.py
```

---

## API Rotaları

| Metot | Rota | Açıklama |
|---|---|---|
| GET | `/` | Sohbet arayüzü |
| GET | `/api/welcome` | Saate göre karşılama mesajı |
| POST | `/api/chat` | Kullanıcı mesajını işle |
| POST | `/api/solution` | Çözüm butonu tıklamasını işle |
| POST | `/api/comment` | Ek yorum gönder |
| POST | `/api/reset` | Konuşmayı sıfırla |

---

## Lisans

Bu proje [MIT](LICENSE) lisansı altında sunulmaktadır.
