"""
TV protokolü testleri: core/tv_protocol (normalize, içerik dikdörtgeni, doku kodlama, mesaj üretimi).

Çalıştırma: .venv\\Scripts\\python.exe -m pytest tests/test_tv_protocol.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from core.box_tracker import TrackedBox  # noqa: E402
from core.tv_protocol import (  # noqa: E402
    PROTOCOL_VERSION,
    build_messages,
    detect_content_rect,
    dumps_line,
    normalize_bbox,
)


def _box(i=1, text="Merhaba", bbox=(100, 600, 400, 40), **kw):
    b = TrackedBox(id=i, original_text="Hello", bbox=bbox, smoothed_bbox=bbox,
                   translated_text=text, **kw)
    return b


def _frame(w=1280, h=720, top=0, bottom=0, left=0, right=0, gray=120):
    img = np.zeros((h, w, 3), np.uint8)
    img[top:h - bottom, left:w - right] = gray
    return img


def _close(a, b, tol=2):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_protocol_version():
    assert PROTOCOL_VERSION == 1


def test_normalize_inside_content_rect():
    assert normalize_bbox((160, 90, 320, 90), (0, 0, 1280, 720)) == (0.125, 0.125, 0.25, 0.125)
    assert normalize_bbox((0, 60, 1280, 600), (0, 60, 1280, 600)) == (0.0, 0.0, 1.0, 1.0)
    x, y, w, h = normalize_bbox((1200, 700, 200, 100), (0, 0, 1280, 720))
    assert 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0
    assert x + w <= 1.0 + 1e-9 and y + h <= 1.0 + 1e-9


def test_content_rect_detects_letterbox():
    # Chiaki penceresi 16:9'dan uzun → üst/alt siyah bant, içerik 1280x720
    r = detect_content_rect(_frame(w=1280, h=840, top=60, bottom=60))
    assert _close(r, (0, 60, 1280, 720)), r


def test_content_rect_follows_letterbox_change():
    # pencere genişledi (pillarbox), sonra tekrar 16:9 oldu
    r1 = detect_content_rect(_frame(w=1600, h=720, left=160, right=160))
    assert _close(r1, (160, 0, 1280, 720)), r1
    r2 = detect_content_rect(_frame())
    assert _close(r2, (0, 0, 1280, 720)), r2


def test_content_rect_dark_scene_falls_back_to_full():
    assert detect_content_rect(np.zeros((720, 1280, 3), np.uint8)) == (0, 0, 1280, 720)


def test_in_game_letterbox_is_not_chiaki_bars():
    # 16:9 karede oyunun kendi sinematik bantları (92 px) → içerik yine tüm kare
    r = detect_content_rect(_frame(top=92, bottom=92))
    assert r == (0, 0, 1280, 720), r


def test_dark_top_region_is_not_a_bar():
    # gece sahnesi: üst 200 satır siyah gökyüzü → tüm kare
    img = _frame()
    img[:200] = 0
    assert detect_content_rect(img) == (0, 0, 1280, 720)


def test_dark_scene_in_letterboxed_window_keeps_geometry():
    # 16:9 olmayan pencerede sahne de karanlıksa geometrik 16:9 alan kullanılır
    r = detect_content_rect(np.zeros((840, 1280, 3), np.uint8))
    assert _close(r, (0, 60, 1280, 720)), r


def test_stretched_window_without_bars_uses_full_frame():
    # Chiaki "uzat/yakınlaştır" modunda bant yok → tüm kare
    r = detect_content_rect(_frame(w=1280, h=840))
    assert r == (0, 0, 1280, 840), r


def test_build_messages_skips_proper_nouns_and_empty():
    boxes = [_box(1), _box(2, is_proper_noun=True), _box(3, text="")]
    msgs = build_messages(boxes, "full_patch", (0, 0, 1280, 720), seq=1, opacity=78, sent_keys=set())
    frame = msgs[-1]
    assert frame["type"] == "frame" and frame["seq"] == 1 and frame["mode"] == "full_patch"
    assert [b["id"] for b in frame["boxes"]] == [1]
    b = frame["boxes"][0]
    for key in ("x", "y", "w", "h", "text", "speaker", "is_subtitle", "line_count",
                "align", "bg", "fg", "blur", "opacity", "icons"):
        assert key in b
    assert b["opacity"] == 78 and b["text"] == "Merhaba"


def test_subtitle_box_is_centered():
    msgs = build_messages([_box(is_subtitle=True, style={"align": "left"})], "full_patch",
                          (0, 0, 1280, 720), 1, 78, set())
    assert msgs[-1]["boxes"][0]["align"] == "center"


def test_assets_sent_once():
    blur = np.full((40, 400, 3), 90, np.uint8)
    sent = set()
    m1 = build_messages([_box(style={"blurred_rgb": blur})], "full_patch", (0, 0, 1280, 720), 1, 78, sent)
    m2 = build_messages([_box(style={"blurred_rgb": blur})], "full_patch", (0, 0, 1280, 720), 2, 78, sent)
    assert [m["type"] for m in m1].count("blur") == 1
    assert [m["type"] for m in m2].count("blur") == 0
    k1 = m1[-1]["boxes"][0]["blur"]
    assert k1 and k1 == m2[-1]["boxes"][0]["blur"]
    assert m1[0]["key"] == k1 and m1[0]["jpg"]


def test_icons_reference_keys():
    rgb = np.random.RandomState(1).randint(0, 255, (10, 10, 3)).astype(np.uint8)
    msgs = build_messages([_box(icons=[{"token": "R2", "rgb": rgb}])], "full_patch",
                          (0, 0, 1280, 720), 1, 78, set())
    icon_msgs = [m for m in msgs if m["type"] == "icon"]
    assert len(icon_msgs) == 1 and icon_msgs[0]["png"]
    assert msgs[-1]["boxes"][0]["icons"] == [{"token": "R2", "key": icon_msgs[0]["key"]}]


def test_turkish_utf8_roundtrip():
    line = dumps_line({"type": "subtitle", "text": "Şoförü çağır, İğne", "source": ""})
    assert line.endswith(b"\n") and line.count(b"\n") == 1
    assert json.loads(line.decode("utf-8"))["text"] == "Şoförü çağır, İğne"


def test_text_with_newline_stays_single_line():
    line = dumps_line({"type": "subtitle", "text": "iki\nsatır"})
    assert line.count(b"\n") == 1
    assert json.loads(line)["text"] == "iki\nsatır"
