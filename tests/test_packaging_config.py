"""
Dağıtım config üreticisi: packaging/make_default_config.py (GTA 6 sözlüğü varsayılan, anahtarlar boş).

Çalıştırma: .venv\Scripts\python.exe -m pytest tests/test_packaging_config.py
"""
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "packaging"))

import make_default_config  # noqa: E402


def test_gta6_db_selected_and_keys_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x", REPO, str(tmp_path), "--db", "gta6_ceviri.db"])
    assert make_default_config.main(REPO, str(tmp_path)) == 0
    s = json.load(open(tmp_path / "settings.json", encoding="utf-8"))
    assert s["db_path"] == "data/gta6_ceviri.db"
    assert s["groq_api_key"] == "" and s["gemini_api_key"] == "" and s["evren_api_key"] == ""


def test_without_db_flag_uses_ai_only(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x", REPO, str(tmp_path)])
    assert make_default_config.main(REPO, str(tmp_path)) == 0
    assert json.load(open(tmp_path / "settings.json", encoding="utf-8"))["db_path"] == ""
