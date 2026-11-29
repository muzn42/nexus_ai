"""
NEXUS TV — PC → TV mesaj protokolü (v1) ve saf yardımcılar.

TCP üzerinde satır başına bir UTF-8 JSON. Ayrıntılar:
docs/superpowers/specs/2026-11-29-android-tv-yama-design.md §5.2

Buradaki fonksiyonlar ağ/thread bilmez; core/tv_bridge.py kullanır.
"""
import base64
import hashlib
import json

import numpy as np

PROTOCOL_VERSION = 1

_DEFAULT_BG = (16, 20, 26)
_DEFAULT_FG = (255, 255, 255)


# ------------------------------------------------------------------ geometri
def detect_content_rect(frame_bgr, thresh: int = 16) -> tuple:
    """Chiaki penceresinde PS5 görüntüsünün (16:9) kapladığı alanı (x, y, w, h) döner.

    PS5 akışı her zaman 16:9'dur ve Chiaki en-boy oranını korur; bu yüzden alan geometrik
    olarak hesaplanır (karenin içine sığan en büyük ortalanmış 16:9 dikdörtgen). Piksel
    kontrolü yalnızca o konumlardaki bantların gerçekten karanlık olduğunu doğrular.
      - Kare zaten ~16:9 ise (±%2) tüm kare: oyunun kendi sinematik bantları ya da karanlık
        gökyüzü ASLA bant sayılmaz.
      - Beklenen bant bölgeleri karanlık değilse (Chiaki uzat/yakınlaştır modu) tüm kare.
    """
    if frame_bgr is None or not getattr(frame_bgr, "size", 0):
        return (0, 0, 0, 0)
    h, w = frame_bgr.shape[:2]
    full = (0, 0, int(w), int(h))
    if w * 9 > h * 16:          # pencere 16:9'dan geniş → sağ/sol bant
        cw, ch = int(round(h * 16 / 9)), int(h)
    else:                       # pencere 16:9'dan uzun → üst/alt bant
        cw, ch = int(w), int(round(w * 9 / 16))
    if abs(cw - w) <= 0.02 * w and abs(ch - h) <= 0.02 * h:
        return full
    cx, cy = (w - cw) // 2, (h - ch) // 2
    if cy > 0:
        bars = [frame_bgr[:cy], frame_bgr[cy + ch:]]
    else:
        bars = [frame_bgr[:, :cx], frame_bgr[:, cx + cw:]]
    for bar in bars:
        if bar.size and float(bar.mean()) > thresh:
            return full
    return (int(cx), int(cy), int(cw), int(ch))


def normalize_bbox(bbox: tuple, content_rect: tuple) -> tuple:
    """Kare pikselindeki (x, y, w, h) kutuyu içerik dikdörtgenine göre 0–1 aralığına çevirir."""
    cx, cy, cw, ch = content_rect
    cw = max(1.0, float(cw))
    ch = max(1.0, float(ch))
    bx, by, bw, bh = (float(v) for v in bbox)
    x = min(1.0, max(0.0, (bx - cx) / cw))
    y = min(1.0, max(0.0, (by - cy) / ch))
    x2 = min(1.0, max(0.0, (bx + bw - cx) / cw))
    y2 = min(1.0, max(0.0, (by + bh - cy) / ch))
    return (round(x, 5), round(y, 5), round(max(0.0, x2 - x), 5), round(max(0.0, y2 - y), 5))


# ------------------------------------------------------------------ dokular
def _sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def encode_icon(rgb) -> tuple:
    """Tuş ikonu (RGB uint8) → (sha1, base64 PNG)."""
    import cv2
    ok, buf = cv2.imencode(".png", np.ascontiguousarray(rgb[:, :, ::-1]))
    if not ok:
        raise ValueError("ikon PNG'ye çevrilemedi")
    data = buf.tobytes()
    return _sha1(data), base64.b64encode(data).decode("ascii")


def encode_blur(rgb) -> tuple:
    """Buzlu cam dokusu (RGB uint8) → 1/4 boyutta JPEG q80 → (sha1, base64 JPEG)."""
    import cv2
    h, w = rgb.shape[:2]
    small = cv2.resize(np.ascontiguousarray(rgb[:, :, ::-1]),
                       (max(8, w // 4), max(4, h // 4)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", small, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    if not ok:
        raise ValueError("doku JPEG'e çevrilemedi")
    data = buf.tobytes()
    return _sha1(data), base64.b64encode(data).decode("ascii")


def _valid_rgb(arr) -> bool:
    return arr is not None and getattr(arr, "ndim", 0) == 3 and arr.shape[2] == 3 and arr.size > 0


def _rgb_list(v, default) -> list:
    try:
        return [int(v[0]), int(v[1]), int(v[2])]
    except Exception:
        return list(default)


# ------------------------------------------------------------------ mesajlar
def build_messages(boxes: list, mode: str, content_rect: tuple, seq: int,
                   opacity: int, sent_keys: set) -> list:
    """Kutulardan [icon/blur mesajları..., frame] listesi üretir.

    `sent_keys` bu bağlantıya daha önce gönderilmiş doku anahtarlarıdır; yeni gönderilenler eklenir.
    """
    out_assets = []
    out_boxes = []
    for box in boxes or []:
        if getattr(box, "is_proper_noun", False):
            continue
        text = (getattr(box, "translated_text", "") or "").strip()
        if not text:
            continue
        style = getattr(box, "style", None) or {}
        is_sub = bool(getattr(box, "is_subtitle", False))

        blur_key = None
        blurred = style.get("blurred_rgb")
        if _valid_rgb(blurred):
            try:
                blur_key, b64 = encode_blur(blurred)
                if blur_key not in sent_keys:
                    out_assets.append({"type": "blur", "key": blur_key, "jpg": b64})
                    sent_keys.add(blur_key)
            except Exception:
                blur_key = None

        icon_refs = []
        for ic in getattr(box, "icons", None) or []:
            try:
                rgb = ic.get("rgb")
                if not _valid_rgb(rgb):
                    continue
                key, b64 = encode_icon(rgb)
                if key not in sent_keys:
                    out_assets.append({"type": "icon", "key": key, "png": b64})
                    sent_keys.add(key)
                icon_refs.append({"token": str(ic.get("token", "")).upper(), "key": key})
            except Exception:
                continue

        x, y, w, h = normalize_bbox(box.smoothed_bbox, content_rect)
        out_boxes.append({
            "id": int(box.id),
            "x": x, "y": y, "w": w, "h": h,
            "text": text,
            "speaker": (getattr(box, "speaker", "") or "").strip(),
            "is_subtitle": is_sub,
            "line_count": int(getattr(box, "line_count", 1) or 1),
            "align": "center" if is_sub else str(style.get("align", "left")),
            "bg": _rgb_list(style.get("bg_color"), _DEFAULT_BG),
            "fg": _rgb_list(style.get("fg_color"), _DEFAULT_FG),
            "blur": blur_key,
            "opacity": int(opacity),
            "icons": icon_refs,
        })
    out_assets.append({"type": "frame", "seq": int(seq), "mode": str(mode), "boxes": out_boxes})
    return out_assets


def dumps_line(msg: dict) -> bytes:
    """Mesajı tek satırlık UTF-8 JSON'a çevirir (sonunda tek '\\n')."""
    return json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
