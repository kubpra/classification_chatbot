"""
3 Katmanlı Anlam Motoru — Kapsamlı Alan & Çok Turlu Diyalog Testleri
====================================================================
1. Zero-Shot NLI & Problem Tipi Çıkarım Testleri (Sıfır veri setiyle anlama)
2. Varlık Çıkarımı & Dinamik Yanıt Doğrulama (Klavye123, yedek tuş, oje vb.)
3. Çok Turlu Döngüsüz Sonuçlandırma Testleri (Eksik parça, iade, değişim)
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app import app

client = app.test_client()

TEST_CASES = [
    {
        "label": "Eksik Parça 1: Klavye içindekiler eksik geldi",
        "input": "klavye siparişimin içindekiler eksik geldi",
        "expected_keywords": ["Eksik", "Parça", "Kusurlu"],
        "must_have_solutions": ["Eksik Parça Gönderimi Talep Et", "Birebir Yenisiyle Değişim"],
    },
    {
        "label": "Eksik Parça 2: Model kodlu spesifik eksik",
        "input": "klavye123 modelinde yedek tuşlar eksik",
        "expected_keywords": ["Eksik", "Parça", "Kusurlu"],
        "must_have_solutions": ["Eksik Parça Gönderimi Talep Et"],
    },
    {
        "label": "Kullanılmış Ürün: Oje kullanılmış geldi",
        "input": "geçen bi oje almıştım kullanılmış geldi",
        "expected_keywords": ["Kullanılmış", "Açılmış", "Kusurlu", "Hasarlı"],
        "must_have_solutions": ["Kapalı Kutu Sıfır Ürünle Değiştir", "Anında İade ve Ücret İadesi"],
    },
    {
        "label": "Beden Uyumsuzluğu: Babet küçük geldi",
        "input": "babetlerim küçük geldi",
        "expected_keywords": ["Beden", "Renk", "İade", "Değişim"],
        "must_have_solutions": ["Doğru Beden / Numara ile Değiştir", "İade Talebi Oluştur"],
    },
    {
        "label": "Kozmetik Ten Uyumu: Kapatıcı rengi uymadı",
        "input": "aldığım kapatıcının rengi tenime uymadı değişim yapılabiliyor mu",
        "expected_keywords": ["Beden", "Renk", "İade", "Değişim"],
        "must_have_solutions": ["Doğru Beden / Numara ile Değiştir", "İade Talebi Oluştur"],
    },
    {
        "label": "Yanlış Ürün: Telefon kılıfı farklı model",
        "input": "telefon kılıfı yanlış model gönderildi telefonumla uyumlu değil",
        "expected_keywords": ["Yanlış", "Farklı", "İade", "Değişim"],
        "must_have_solutions": ["Doğru Siparişi Talep Et", "Hemen İade Et"],
    },
    {
        "label": "Kargo Takip: Paket nerede kaldı",
        "input": "kargom nerede kaldı acaba çok bekliyorum",
        "expected_keywords": ["Kargo", "Teslimat"],
        "must_have_solutions": ["Kargo Takip Sorgulama"],
    },
    {
        "label": "Kampanya: Kupon sepete yansımıyor",
        "input": "indirim kuponum sepetimden düşmüyor neden olabilir",
        "expected_keywords": ["Kampanya", "İndirim", "Kupon"],
        "must_have_solutions": ["Aktif Kampanyalar", "Kupon Kodu Kullanımı"],
    },
    {
        "label": "Fatura: Yanlış tutar",
        "input": "faturamda yanlış tutar gözüküyor düzeltir misiniz",
        "expected_keywords": ["Ödeme", "Fatura"],
        "must_have_solutions": ["Fatura Düzenleme"],
    },
    {
        "label": "Hesap: Şifre sıfırlama",
        "input": "şifremi unuttum hesabıma giriş yapamıyorum",
        "expected_keywords": ["Hesap", "Üyelik", "Şifre"],
        "must_have_solutions": ["Şifre Sıfırlama"],
    },
    {
        "label": "Sosyal: Merhaba selamlaşma",
        "input": "merhaba",
        "expected_keywords": ["Genel", "Sohbet"],
        "must_have_solutions": [],
    },
]

print("=" * 70)
print("  1. 3 KATMANLI ANLAM MOTORU — ALAN SENARYOSU TESTLERİ")
print("=" * 70)

passed = 0
failed = 0

for test in TEST_CASES:
    client.post("/api/reset")
    res = client.post("/api/chat", json={"text": test["input"]}).get_json()
    intent = res.get("intent_label", "")
    confidence = res.get("confidence")
    solutions = [s["label"] for s in res.get("solutions", [])]
    message = res.get("message", "")[:90].encode("ascii", errors="replace").decode("ascii")

    # Kategori anahtar kelime eşleşmesi
    intent_match = any(kw.lower() in intent.lower() for kw in test["expected_keywords"])

    # Beklenen çözümler
    if test["must_have_solutions"]:
        solution_match = any(s in solutions for s in test["must_have_solutions"])
    else:
        solution_match = len(solutions) == 0

    ok = intent_match and solution_match
    status = "[OK]" if ok else "[FAIL]"
    if ok:
        passed += 1
    else:
        failed += 1

    print(f"\n{status} {test['label']}")
    print(f"   Girdi: '{test['input']}'")
    print(f"   Niyet: {intent} | Güven: %{confidence}")
    print(f"   Mesaj: {message}...")
    print(f"   Çözümler: {solutions}")

print("\n" + "=" * 70)
print("  2. ÇOK TURLU AKIŞ TESTİ: EKSİK PARÇA TALEP & DÖNGÜSÜZ SONUÇ")
print("=" * 70)

client.post("/api/reset")

# Tur 1: Eksik parça bildirimi
r1 = client.post("/api/chat", json={"text": "klavye123 modelinde yedek tuşlar eksik"}).get_json()
print("\n[Tur 1 - Kullanıcı]: klavye123 modelinde yedek tuşlar eksik")
print(f"[Tur 1 - Bot]: {r1.get('message')[:100].encode('ascii', errors='replace').decode('ascii')}...")
print(f"[Tur 1 - Niyet]: {r1.get('intent_label')}")

# Tur 2: Eksik Parça Gönderimi Talep Et butonuna bas
r2 = client.post("/api/solution", json={"solution_id": "eksik_parca_talep", "solution_label": "Eksik Parça Gönderimi Talep Et"}).get_json()
print("\n[Tur 2 - Kullanıcı]: (Butona Tıkladı: Eksik Parça Gönderimi Talep Et)")
print(f"[Tur 2 - Bot]: {r2.get('message')}")

# Tur 3: Sipariş No Gir
r3 = client.post("/api/chat", json={"text": "981245"}).get_json()
print("\n[Tur 3 - Kullanıcı]: 981245")
safe_r3 = r3.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Tur 3 - Bot]: {safe_r3}")
print(f"[Tur 3 - Niyet]: {r3.get('intent_label')}")

flow_ok = "981245" in r3.get("message", "") and ("eksik parça" in r3.get("message", "").lower() or "ücretsiz" in r3.get("message", "").lower())
if flow_ok:
    print("\n[OK] Eksik parça tedarik kaydı başarıyla oluşturuldu, döngü olmadan sonuca bağlandı!")
    passed += 1
else:
    print("\n[FAIL] Eksik parça akışı sonuçlandırılamadı!")
    failed += 1

print("\n" + "=" * 70)
print("  3. SLOT REUSE & DÖNGÜSÜZ KURYE İLETİŞİM TESTİ")
print("=" * 70)

client.post("/api/reset")

# Adım 1: Kullanıcı sipariş numarasını girer
k1 = client.post("/api/chat", json={"text": "8520000"}).get_json()
print("\n[Adım 1 - Kullanıcı]: 8520000")
print(f"[Adım 1 - Bot]: {k1.get('message')[:80].encode('ascii', errors='replace').decode('ascii')}...")
print(f"[Adım 1 - Çözümler]: {[s['label'] for s in k1.get('solutions', [])]}")

# Adım 2: Kullanıcı 'Kuryeyi Doğrudan Ara' butonuna basar
k2 = client.post("/api/solution", json={"solution_id": "kargo_firma_iletisim", "solution_label": "Kuryeyi Doğrudan Ara"}).get_json()
print("\n[Adım 2 - Kullanıcı]: (Butona Tıkladı: Kuryeyi Doğrudan Ara)")
safe_k2 = k2.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Adım 2 - Bot]: {safe_k2}")

# Doğrulama: Bot TEKRAR sipariş numarası sormadan DOĞRUDAN kurye telefonunu ve 8520000 siparişini getirmeli!
courier_loop_broken = "8520000" in k2.get("message", "") and "0850 222 06 06" in k2.get("message", "") and "Ahmet B." in k2.get("message", "")
if courier_loop_broken:
    print("\n[OK] Slot Reuse devrede: Sipariş no tekrar sorulmadı, doğrudan kurye iletişim bilgisi verildi ve döngü kırıldı!")
    passed += 1
else:
    print("\n[FAIL] Kurye iletişiminde döngüye girildi veya bilgi verilmedi!")
    failed += 1

print("\n" + "=" * 70)
print("  4. KAMPANYA & KİŞİYE ÖZEL FIRSATLAR / PUAN TESTİ")
print("=" * 70)

client.post("/api/reset")

# 1. Özel İndirimler Butonuna Bas
p1 = client.post("/api/solution", json={"solution_id": "ozel_indirimler", "solution_label": "Özel İndirimler"}).get_json()
print("\n[Kampanya 1 - Buton]: Özel İndirimler")
safe_p1 = p1.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Kampanya 1 - Bot]: {safe_p1}")
ozel_ok = "DOGUMGUNU20" in p1.get("message", "") and "GENC15" in p1.get("message", "")
if ozel_ok:
    print("[OK] Kişiye özel fırsatlar zengin içerikle dolduruldu!")
    passed += 1
else:
    print("[FAIL] Kişiye özel fırsatlar boş veya eksik!")
    failed += 1

# 2. Puan ve Sadakat Programı Butonuna Bas
p2 = client.post("/api/solution", json={"solution_id": "puan_sadakat", "solution_label": "Puan ve Sadakat Programı"}).get_json()
print("\n[Kampanya 2 - Buton]: Puan ve Sadakat Programı")
safe_p2 = p2.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Kampanya 2 - Bot]: {safe_p2}")
puan_ok = "1.450 Puan" in p2.get("message", "") and "Gold" in p2.get("message", "")
if puan_ok:
    print("[OK] Puan ve sadakat programı zengin içerikle dolduruldu!")
    passed += 1
else:
    print("[FAIL] Puan sadakat programı boş veya eksik!")
    failed += 1

# 3. Ürün Detayları ve Stok Durumu Butonuna Bas
p3 = client.post("/api/solution", json={"solution_id": "stok_sorgula", "solution_label": "Stok Durumu Sorgula"}).get_json()
print("\n[Ürün Bilgi 3 - Buton]: Stok Durumu Sorgula")
safe_p3 = p3.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Ürün Bilgi 3 - Bot]: {safe_p3}")
stok_ok = "stokta mevcuttur" in p3.get("message", "").lower()
if stok_ok:
    print("[OK] Stok durumu bilgisi zengin içerikle dolduruldu!")
    passed += 1
else:
    print("[FAIL] Stok durumu bilgisi boş veya eksik!")
    failed += 1

print("\n" + "=" * 70)
print("  5. GERÇEK KUPON DOĞRULAMA (GEÇERLİ VS GEÇERSİZ)")
print("=" * 70)

client.post("/api/reset")

# 1. Kupon Kodu Kullanımı Butonuna Bas
client.post("/api/solution", json={"solution_id": "kupon_kullanimi", "solution_label": "Kupon Kodu Kullanımı"})

# 2. Geçersiz / Uydurma Kupon Gir (yaz5678)
c1 = client.post("/api/chat", json={"text": "yaz5678"}).get_json()
print("\n[Kupon 1 - Kullanıcı]: yaz5678 (Geçersiz Kod)")
safe_c1 = c1.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Kupon 1 - Bot]: {safe_c1}")
invalid_ok = "bulunamadı" in c1.get("message", "").lower() or "geçersiz" in c1.get("intent_label", "").lower()
if invalid_ok:
    print("[OK] Geçersiz kupon kodu başarıyla reddedildi ve uydurma tanımlama engellendi!")
    passed += 1
else:
    print("[FAIL] Geçersiz kupon kodu hatalı kabul edildi!")
    failed += 1

# 3. Geçerli Kupon Gir (SEPETTE10)
client.post("/api/solution", json={"solution_id": "kupon_kullanimi", "solution_label": "Kupon Kodu Kullanımı"})
c2 = client.post("/api/chat", json={"text": "SEPETTE10"}).get_json()
print("\n[Kupon 2 - Kullanıcı]: SEPETTE10 (Geçerli Kod)")
safe_c2 = c2.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Kupon 2 - Bot]: {safe_c2}")
valid_ok = "geçerlidir" in c2.get("message", "").lower() and "500 TL" in c2.get("message", "")
if valid_ok:
    print("[OK] Geçerli kupon kodu başarıyla doğrulandı ve şartları açıklandı!")
    passed += 1
else:
    print("[FAIL] Geçerli kupon kodu doğrulanamadı!")
    failed += 1

print("\n" + "=" * 70)
print("  6. AÇIK UÇ & KURAL / DETAY SORULARI (KNOWLEDGE QUERIES)")
print("=" * 70)

# 1. GENC15 Geçerlilik Tarihi
q1 = client.post("/api/chat", json={"text": "genc15 kuponunun geçerlilik tarihi ne zaman"}).get_json()
print("\n[Detay 1 - Kullanıcı]: genc15 kuponunun geçerlilik tarihi ne zaman")
safe_q1 = q1.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Detay 1 - Bot]: {safe_q1}")
q1_ok = "GENC15" in q1.get("message", "") and ("30 gün" in q1.get("message", "") or "ay sonuna kadar" in q1.get("message", ""))
if q1_ok:
    print("[OK] Kupon geçerlilik süresi başarıyla spesifik olarak açıklandı!")
    passed += 1
else:
    print("[FAIL] Kupon geçerlilik süresi doğru açıklanamadı!")
    failed += 1

# 2. Sepet Tamamlama Kullanım Limiti
q2 = client.post("/api/chat", json={"text": "sepet tamamlama fırsatından kaç kez yararlanabilirim"}).get_json()
print("\n[Detay 2 - Kullanıcı]: sepet tamamlama fırsatından kaç kez yararlanabilirim")
safe_q2 = q2.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Detay 2 - Bot]: {safe_q2}")
q2_ok = "sınırsız" in q2.get("message", "").lower() or "her siparişinizde" in q2.get("message", "").lower() or "750 tl" in q2.get("message", "").lower()
if q2_ok:
    print("[OK] Sepet tamamlama kullanım sınırı başarıyla açıklandı!")
    passed += 1
else:
    print("[FAIL] Sepet tamamlama sınırı doğru açıklanamadı!")
    failed += 1

# 3. İade Ücreti & Süresi
q3 = client.post("/api/chat", json={"text": "iade param ne zaman hesaba yatar"}).get_json()
print("\n[Detay 3 - Kullanıcı]: iade param ne zaman hesaba yatar")
safe_q3 = q3.get('message', '').encode('ascii', errors='replace').decode('ascii')
print(f"[Detay 3 - Bot]: {safe_q3}")
q3_ok = "1-3 iş günü" in q3.get("message", "") or "aynı gün" in q3.get("message", "")
if q3_ok:
    print("[OK] Para iadesi süresi başarıyla açıklandı!")
    passed += 1
else:
    print("[FAIL] Para iadesi süresi doğru açıklanamadı!")
    failed += 1

print(f"\n{'=' * 70}")
print(f"  Toplam Test Sonucu: {passed} geçti, {failed} başarısız")
print(f"{'=' * 70}")
