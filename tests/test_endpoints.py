"""
Uçtan Uca Endpoint Testleri (Intent Engine)
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app import app


class ChatbotEndpointTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_welcome(self):
        res = self.client.get("/api/welcome")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("message", data)

    def test_chat_returns_message_and_solutions(self):
        """Kargo sorgusu → mesaj + çözüm butonları döner."""
        res = self.client.post("/api/chat", json={"text": "Kargom ne zaman teslim edilecek?"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("message", data)
        self.assertIn("solutions", data)
        self.assertIsInstance(data["solutions"], list)

    def test_chat_empty_text(self):
        """Boş mesaj → 400 hata."""
        res = self.client.post("/api/chat", json={"text": ""})
        self.assertEqual(res.status_code, 400)

    def test_greeting(self):
        """Selamlaşma → butonsuz yanıt."""
        res = self.client.post("/api/chat", json={"text": "merhaba"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("message", data)
        self.assertEqual(data.get("show_confidence"), False)
        self.assertEqual(len(data.get("solutions", [])), 0)

    def test_solution_selection(self):
        res = self.client.post("/api/solution", json={
            "solution_id": "kargo_takip",
            "solution_label": "Kargo Takip Sorgulama",
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("message", data)

    def test_comment(self):
        res = self.client.post("/api/comment", json={"comment": "Faturamda yanlışlık var"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("message", data)

    def test_unknown_question(self):
        """Kapsam dışı veya cevabı bilinmeyen soru → bilgilendirici fallback mesajı döner."""
        res = self.client.post("/api/chat", json={"text": "Fransa'nın başkenti neresidir?"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("message", data)
        self.assertIn("bilgim yok", data["message"])
        self.assertIn("solutions", data)
        self.assertGreater(len(data["solutions"]), 0)


    def test_category_scores_distribution(self):
        """Güven skoru gösterilen yanıtlarda diğer kategorilerin dağılımı da dönmelidir."""
        res = self.client.post("/api/chat", json={"text": "Kargom nerede kaldı?"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get("show_confidence"))
        self.assertIn("category_scores", data)
        scores = data["category_scores"]
        self.assertIsInstance(scores, list)
        self.assertGreaterEqual(len(scores), 5)
        # Birinci eleman is_top olmalı ve rozetteki güven skoru ile aynı olmalı
        self.assertTrue(scores[0]["is_top"])
        self.assertEqual(round(scores[0]["score"], 1), round(data["confidence"], 1))
        # Diğer kategorilerin is_top değeri False olmalı
        for item in scores[1:]:
            self.assertFalse(item["is_top"])
            self.assertIn("label", item)
            self.assertIn("color", item)
            self.assertIn("score", item)


if __name__ == "__main__":
    unittest.main()
