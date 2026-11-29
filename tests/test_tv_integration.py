"""
TV köprüsünün PC hattına bağlanması: ayarlar, controller yönlendirmesi, pipeline içerik dikdörtgeni.

Çalıştırma: .venv\\Scripts\\python.exe -m pytest tests/test_tv_integration.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.box_tracker import TrackedBox  # noqa: E402
from core.config_manager import DEFAULT_SETTINGS, SettingsManager  # noqa: E402

_app = QApplication.instance() or QApplication([])


class FakeBridge:
    def __init__(self):
        self.boxes, self.subs, self.freezes = [], [], []

    def publish_boxes(self, boxes, mode, content_rect, opacity):
        self.boxes.append((list(boxes), mode, tuple(content_rect), opacity))

    def publish_subtitle(self, text, source):
        self.subs.append(text)

    def publish_freeze(self, active):
        self.freezes.append(active)

    def stop(self):
        pass


def _box(i=1):
    bb = (100, 600, 400, 40)
    return TrackedBox(id=i, original_text="Hello", bbox=bb, smoothed_bbox=bb, translated_text="Merhaba")


@pytest.fixture
def ctl(monkeypatch):
    monkeypatch.setattr(SettingsManager, "save", staticmethod(lambda s: None))
    from ui.qt.controller import Controller
    c = Controller()
    c.settings["tv_pc_overlay"] = True
    c.tv_bridge = FakeBridge()
    yield c
    c.tv_bridge = None
    if c.patch_overlay:
        c.patch_overlay.close()


def test_defaults_present():
    assert DEFAULT_SETTINGS["tv_bridge_enabled"] is False
    assert DEFAULT_SETTINGS["tv_bridge_port"] == 47820
    assert DEFAULT_SETTINGS["tv_pc_overlay"] is True


def test_bridge_disabled_by_default(monkeypatch):
    monkeypatch.setattr(SettingsManager, "save", staticmethod(lambda s: None))
    monkeypatch.setattr(SettingsManager, "load", staticmethod(lambda: {**DEFAULT_SETTINGS, "db_path": ""}))
    from ui.qt.controller import Controller
    assert Controller().tv_bridge is None


def test_boxes_forwarded_with_content_rect(ctl):
    p = ctl._ensure_pipeline()
    p.content_rect = (0, 60, 1280, 600)
    ctl._on_boxes_ready([_box()], (0, 0), (1280, 720))
    boxes, mode, rect, opacity = ctl.tv_bridge.boxes[-1]
    assert rect == (0, 60, 1280, 600) and len(boxes) == 1
    assert opacity == ctl.settings["chameleon_opacity"]


def test_full_frame_used_without_content_rect(ctl):
    ctl._on_boxes_ready([_box()], (0, 0), (1280, 720))
    assert ctl.tv_bridge.boxes[-1][2] == (0, 0, 1280, 720)


def test_pc_overlay_off_still_forwards(ctl):
    ctl.settings["tv_pc_overlay"] = False
    ctl._on_boxes_ready([_box()], (0, 0), (1280, 720))
    assert ctl.patch_overlay is None
    assert len(ctl.tv_bridge.boxes) == 1


def test_mode_change_sends_empty_frame(ctl):
    ctl._on_boxes_ready([_box()], (0, 0), (1280, 720))
    ctl.set_patch_mode("subtitle_only")
    assert ctl.tv_bridge.boxes[-1][0] == []
    ctl._on_boxes_ready([_box()], (0, 0), (1280, 720))
    ctl.pause()
    assert ctl.tv_bridge.boxes[-1][0] == []
    ctl._on_boxes_ready([_box()], (0, 0), (1280, 720))
    ctl.stop()
    assert ctl.tv_bridge.boxes[-1][0] == []


def test_subtitle_text_only_forwarded_in_hud_modes(ctl):
    ctl.settings["patch_mode"] = "full_patch"
    ctl.text_ready.emit("Tam yamada HUD yok", "db")
    assert "Tam yamada HUD yok" not in ctl.tv_bridge.subs
    ctl.settings["patch_mode"] = "hybrid"
    ctl.text_ready.emit("Hibritte alt şerit", "db")
    assert ctl.tv_bridge.subs[-1] == "Hibritte alt şerit"


def test_freeze_forwarded(ctl):
    ctl.freeze_changed.emit(True)
    assert ctl.tv_bridge.freezes[-1] is True


def test_pipeline_content_rect_throttled():
    from core.pipeline import TranslationPipeline
    p = TranslationPipeline(ocr_engine=None, translation_engine=None, settings={}, callbacks={})
    img = np.zeros((840, 1280, 3), np.uint8)
    img[60:780] = 120
    p._maybe_update_content_rect(img, now=100.0)
    assert p.content_rect == (0, 60, 1280, 720)
    img2 = np.full((840, 1280, 3), 120, np.uint8)        # aynı boyut, bant yok (uzat modu)
    p._maybe_update_content_rect(img2, now=101.0)      # 2 sn dolmadı → değişmez
    assert p.content_rect == (0, 60, 1280, 720)
    p._maybe_update_content_rect(img2, now=102.5)
    assert p.content_rect == (0, 0, 1280, 840)


def test_content_rect_recomputed_when_frame_size_changes():
    from core.pipeline import TranslationPipeline
    p = TranslationPipeline(ocr_engine=None, translation_engine=None, settings={}, callbacks={})
    img = np.zeros((840, 1280, 3), np.uint8)
    img[60:780] = 120
    p._maybe_update_content_rect(img, now=100.0)
    assert p.content_rect == (0, 60, 1280, 720)
    p._maybe_update_content_rect(np.full((720, 1280, 3), 120, np.uint8), now=100.5)  # boyut değişti
    assert p.content_rect == (0, 0, 1280, 720)


def test_rect_not_fitting_frame_falls_back_to_full(ctl):
    p = ctl._ensure_pipeline()
    p.content_rect = (0, 60, 1280, 720)       # eski (büyük) pencereden kalma
    ctl._on_boxes_ready([_box()], (0, 0), (1280, 720))
    assert ctl.tv_bridge.boxes[-1][2] == (0, 0, 1280, 720)


def test_late_boxes_in_subtitle_only_not_sent(ctl):
    ctl.settings["patch_mode"] = "subtitle_only"
    ctl._on_boxes_ready([_box()], (0, 0), (1280, 720))   # mod değiştikten sonra gelen geç dünya kutuları
    assert ctl.tv_bridge.boxes[-1][0] == []


def test_late_boxes_while_paused_not_sent(ctl):
    p = ctl._ensure_pipeline()
    p.pause()
    ctl._on_boxes_ready([_box()], (0, 0), (1280, 720))
    assert ctl.tv_bridge.boxes[-1][0] == []
