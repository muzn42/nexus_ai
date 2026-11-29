"""
NEXUS TV — demo yayıncı: köprüyü başlatır ve 3 sn'de bir örnek yamalar yayınlar
(buzlu camlı altyazı, [R2] ikonlu buton, menü satırı). Emülatör/TV denemesi için.

Kullanım: python tools/tv_bridge_demo.py [--port 47820]
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from core.box_tracker import TrackedBox  # noqa: E402
from core.tv_bridge import TvBridge  # noqa: E402

W, H = 1920, 1080
SATIRLAR = [
    ("Lucia", "Bu işi bu gece bitirmemiz lazım, yoksa her şey suya düşer."),
    ("Jason", "Sakin ol. Plan aynı, sadece biraz daha dikkatli olacağız."),
    ("", "Şoförü bul ve onu güvenli eve götür."),
]


def _ikon():
    img = np.full((40, 52, 3), 30, np.uint8)
    cv2.rectangle(img, (2, 4), (50, 36), (240, 240, 240), -1)
    cv2.putText(img, "R2", (8, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (20, 20, 20), 2)
    return img


def _blur(w, h, renk):
    rng = np.random.RandomState(w)
    img = (rng.rand(h // 4, w // 4, 3) * 60 + np.array(renk)).clip(0, 255).astype(np.uint8)
    return cv2.resize(cv2.GaussianBlur(img, (9, 9), 0), (w, h))


def _kutular(i):
    sp, metin = SATIRLAR[i % len(SATIRLAR)]
    sub_bb = (360, 900, 1200, 90)
    sub = TrackedBox(id=1, original_text="sub", bbox=sub_bb, smoothed_bbox=sub_bb, is_subtitle=True,
                     line_count=2, translated_text=metin, speaker=sp,
                     style={"bg_color": (20, 24, 30), "fg_color": (255, 255, 255),
                            "blurred_rgb": _blur(1200, 90, (40, 50, 60))})
    btn_bb = (1500, 80, 360, 50)
    btn = TrackedBox(id=2, original_text="[R2] Fire", bbox=btn_bb, smoothed_bbox=btn_bb,
                     translated_text="[R2] Ateş et", icons=[{"token": "R2", "rgb": _ikon()}],
                     style={"bg_color": (10, 10, 10), "fg_color": (255, 210, 80), "align": "left"})
    menu_bb = (80, 200, 420, 48)
    menu = TrackedBox(id=3, original_text="Map", bbox=menu_bb, smoothed_bbox=menu_bb,
                      translated_text="Harita", style={"bg_color": (30, 60, 120), "align": "left"})
    return [sub, btn, menu]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=47820)
    a = ap.parse_args()
    b = TvBridge(port=a.port, name="NEXUS-DEMO")
    b.start()
    print(f"Demo köprü çalışıyor: TCP {b.port}, beacon UDP {b.port + 1}. Ctrl+C ile çık.")
    i = 0
    try:
        while True:
            b.publish_boxes(_kutular(i), "full_patch", (0, 0, W, H), 85)
            print(time.strftime("%H:%M:%S"), "yayın", i, "bağlı TV:",
                  [c["name"] or c["addr"] for c in b.clients()])
            i += 1
            time.sleep(3)
    except KeyboardInterrupt:
        pass
    finally:
        b.stop()


if __name__ == "__main__":
    main()
