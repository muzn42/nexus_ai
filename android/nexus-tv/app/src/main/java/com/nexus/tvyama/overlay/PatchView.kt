package com.nexus.tvyama.overlay

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Typeface
import android.view.View
import com.nexus.tvyama.draw.Atom
import com.nexus.tvyama.draw.GLYPH_TOKEN
import com.nexus.tvyama.draw.fitText
import com.nexus.tvyama.draw.splitAtoms
import com.nexus.tvyama.draw.startPx
import com.nexus.tvyama.net.AssetCache
import com.nexus.tvyama.prefs.Prefs
import com.nexus.tvyama.proto.Box
import com.nexus.tvyama.proto.Msg

/**
 * TV'nin tamamını kaplayan saydam katman: PC'deki ui/qt/patch_overlay.py paintEvent'inin karşılığı.
 * Kutu başına: buzlu cam dokusu → yarı saydam zemin → ince çerçeve → konuşmacı + metin + satır içi tuş ikonu.
 */
class PatchView(
    ctx: Context,
    private val icons: AssetCache<Bitmap>,
    private val blurs: AssetCache<Bitmap>,
    private val prefs: Prefs,
) : View(ctx) {

    private var frame: Msg.Frame? = null
    private var subtitle: String = ""
    private var freeze = false
    var calibrationPattern = false
        set(v) { field = v; invalidate() }

    private val typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
    private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val text = Paint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG).apply { typeface = this@PatchView.typeface }
    private val bmpPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)

    fun setState(frame: Msg.Frame?, subtitle: String?, freeze: Boolean) {
        this.frame = frame
        this.subtitle = subtitle ?: ""
        this.freeze = freeze
        postInvalidateOnAnimation()
    }

    /** Ölçek: PC katmanı ~1920 genişliğe göre ayarlıdır. */
    private val s: Float get() = width / 1920f

    /** Normalize kutu → ekran dikdörtgeni (hizalama uygulanmış). */
    private fun mapRect(b: Box): RectF {
        val w = width.toFloat()
        val h = height.toFloat()
        val sx = prefs.scaleX
        val sy = prefs.scaleY
        fun mx(v: Float) = prefs.offsetX + w / 2f + (v * w - w / 2f) * sx
        fun my(v: Float) = prefs.offsetY + h / 2f + (v * h - h / 2f) * sy
        return RectF(mx(b.x), my(b.y), mx(b.x + b.w), my(b.y + b.h))
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (calibrationPattern) drawCalibration(canvas)
        frame?.boxes?.forEach { drawBox(canvas, it) }
        if (subtitle.isNotBlank()) drawHud(canvas, subtitle)
        if (freeze) drawBanner(canvas, "❄  DONDURULDU — bilgisayarda F7 ile canlı moda dön")
    }

    // ------------------------------------------------------------------ kutu
    private fun drawBox(canvas: Canvas, b: Box) {
        if (b.text.isBlank()) return
        val base = mapRect(b)
        val padX = (if (b.isSubtitle) 5f else 1.5f) * s
        val padY = (if (b.isSubtitle) 2.5f else 1.5f) * s
        val r = RectF(base.left - padX, base.top - padY, base.right + padX, base.bottom + padY)
        if (r.width() <= 4f || r.height() <= 4f) return

        val radius = minOf(8f * s, r.height() * 0.22f)
        val path = Path().apply { addRoundRect(r, radius, radius, Path.Direction.CW) }

        // 1) buzlu cam + bukalemun zemin
        canvas.save()
        canvas.clipPath(path)
        b.blurKey?.let { k -> blurs.get(k)?.let { canvas.drawBitmap(it, null, r, bmpPaint) } }
        val op = if (prefs.opacityOverride in 0..100) prefs.opacityOverride else b.opacity
        fill.style = Paint.Style.FILL
        fill.color = withAlpha(b.bg, (op * 255 / 100f).toInt())
        canvas.drawPath(path, fill)
        canvas.restore()

        val bgLum = lum(b.bg)
        stroke.strokeWidth = 1f * s.coerceAtLeast(1f)
        stroke.color = if (bgLum < 140) Color.argb(24, 255, 255, 255) else Color.argb(28, 0, 0, 0)
        canvas.drawPath(path, stroke)

        // 2) metin
        val display = if (b.speaker.isNotBlank()) "${b.speaker}: ${b.text}" else b.text
        val iconTokens = b.icons.map { it.token }.toSet()
        val iconFor = b.icons.associate { it.token to it.key }
        val measure: (String, Float) -> Float = { ln, px -> measureLine(ln, px, iconTokens, iconFor) }
        val availW = maxOf(24f * s, r.width() - 10f * s)
        val availH = maxOf(14f * s, r.height() - 4f * s)
        val fit = fitText(display, availW, availH, minPx = 10f * s,
            startPx = startPx(r.height(), b.lineCount) * prefs.fontScale,
            measure = measure, lineHeight = { px -> lineHeight(px) })
        text.textSize = fit.px
        val fm = text.fontMetrics
        val lineH = (fm.descent - fm.ascent) * 1.10f
        val totalH = lineH * fit.lines.size
        var y = r.top + maxOf(2f, (r.height() - totalH) / 2f) - fm.ascent

        val fg = b.fg
        val outline = if (lum(fg) > 110) Color.argb(210, 0, 0, 0) else Color.argb(180, 255, 255, 255)
        val isYellow = Color.red(fg) > 190 && Color.green(fg) > 160 && Color.blue(fg) < 110
        val speakerColor = if (isYellow) Color.parseColor("#00E5FF") else Color.parseColor("#FFD84D")
        val center = b.isSubtitle || b.align == "center"
        val prefix = if (b.speaker.isNotBlank()) "${b.speaker}: " else ""

        fit.lines.forEachIndexed { i, ln ->
            val lw = measure(ln, fit.px)
            var x = if (center) r.left + (r.width() - lw) / 2f else r.left + 5f * s
            if (i == 0 && prefix.isNotEmpty() && ln.startsWith(prefix)) {
                drawCrisp(canvas, prefix, x, y, speakerColor, outline)
                x += text.measureText(prefix)
                drawAtoms(canvas, ln.substring(prefix.length), x, y, fit.px, iconTokens, iconFor, fg, outline)
            } else {
                drawAtoms(canvas, ln, x, y, fit.px, iconTokens, iconFor, fg, outline)
            }
            y += lineH
        }
    }

    private fun lineHeight(px: Float): Float {
        text.textSize = px
        val fm = text.fontMetrics
        return fm.descent - fm.ascent
    }

    private fun iconSize(bmp: Bitmap?, px: Float): Pair<Float, Float> {
        val h = lineHeight(px)
        if (bmp == null || bmp.height == 0) return 0f to h
        return maxOf(4f, bmp.width * h / bmp.height) to h
    }

    private fun atomWidth(token: String, px: Float, iconFor: Map<String, String>): Float {
        val bmp = iconFor[token]?.let { icons.get(it) }
        if (bmp != null) return iconSize(bmp, px).first + 2f
        val h = lineHeight(px)
        val label = if (token.startsWith(GLYPH_TOKEN)) "" else token
        text.textSize = px * 0.72f
        val inner = if (label.isNotEmpty()) text.measureText(label) else h * 0.55f
        text.textSize = px
        return inner + h * 0.45f + 2f
    }

    private fun measureLine(ln: String, px: Float, iconTokens: Set<String>, iconFor: Map<String, String>): Float {
        text.textSize = px
        if (!ln.contains('[')) return text.measureText(ln)
        var total = 0f
        for (a in splitAtoms(ln, iconTokens)) {
            total += when (a) {
                is Atom.Text -> { text.textSize = px; text.measureText(a.s) }
                is Atom.Icon -> atomWidth(a.token, px, iconFor)
            }
        }
        text.textSize = px
        return total
    }

    private fun drawAtoms(canvas: Canvas, ln: String, x0: Float, y: Float, px: Float,
                          iconTokens: Set<String>, iconFor: Map<String, String>, fg: Int, outline: Int) {
        var x = x0
        for (a in splitAtoms(ln, iconTokens)) {
            text.textSize = px
            when (a) {
                is Atom.Text -> {
                    drawCrisp(canvas, a.s, x, y, fg, outline)
                    x += text.measureText(a.s)
                }
                is Atom.Icon -> {
                    val w = atomWidth(a.token, px, iconFor)
                    val fm = text.fontMetrics
                    val top = y + fm.ascent
                    val h = fm.descent - fm.ascent
                    val bmp = iconFor[a.token]?.let { icons.get(it) }
                    if (bmp != null) {
                        val (iw, ih) = iconSize(bmp, px)
                        canvas.drawBitmap(bmp, null, RectF(x + 1f, top + (h - ih) / 2f, x + 1f + iw, top + (h - ih) / 2f + ih), bmpPaint)
                    } else {
                        drawPill(canvas, x + 1f, top, w - 2f, h, if (a.token.startsWith(GLYPH_TOKEN)) "" else a.token, px, fg, outline)
                    }
                    x += w
                }
            }
        }
    }

    private fun drawPill(canvas: Canvas, x: Float, top: Float, w: Float, h: Float, label: String, px: Float, fg: Int, outline: Int) {
        val ph = h * 0.82f
        val r = RectF(x, top + (h - ph) / 2f, x + maxOf(ph * 0.6f, w), top + (h - ph) / 2f + ph)
        fill.style = Paint.Style.FILL
        fill.color = withAlpha(outline, 110)
        canvas.drawRoundRect(r, ph * 0.45f, ph * 0.45f, fill)
        stroke.color = withAlpha(fg, 200)
        stroke.strokeWidth = 1.2f
        canvas.drawRoundRect(r, ph * 0.45f, ph * 0.45f, stroke)
        if (label.isNotEmpty()) {
            text.textSize = px * 0.72f
            text.style = Paint.Style.FILL
            text.color = fg
            val tw = text.measureText(label)
            val fm = text.fontMetrics
            canvas.drawText(label, r.centerX() - tw / 2f, r.centerY() - (fm.ascent + fm.descent) / 2f, text)
            text.textSize = px
        }
    }

    /** Kontur + dolgu: her zeminde okunur keskin yazı. */
    private fun drawCrisp(canvas: Canvas, s: String, x: Float, y: Float, color: Int, outline: Int) {
        if (s.isEmpty()) return
        text.style = Paint.Style.STROKE
        text.strokeWidth = maxOf(2f, text.textSize * 0.12f)
        text.strokeJoin = Paint.Join.ROUND
        text.color = outline
        canvas.drawText(s, x, y, text)
        text.style = Paint.Style.FILL
        text.color = color
        canvas.drawText(s, x, y, text)
    }

    // ------------------------------------------------------------------ alt şerit ve rozet
    private fun drawHud(canvas: Canvas, msg: String) {
        val w = width * 0.8f
        val h = height * 0.13f
        val r = RectF((width - w) / 2f, height - h - height * 0.04f, (width + w) / 2f, height - height * 0.04f)
        fill.style = Paint.Style.FILL
        fill.color = Color.argb(170, 10, 12, 16)
        canvas.drawRoundRect(r, 14f * s, 14f * s, fill)
        val measure: (String, Float) -> Float = { ln, px -> text.textSize = px; text.measureText(ln) }
        val fit = fitText(msg, r.width() - 40f * s, r.height() - 16f * s, 12f * s, 40f * s * prefs.fontScale, measure) { lineHeight(it) }
        text.textSize = fit.px
        val fm = text.fontMetrics
        val lineH = (fm.descent - fm.ascent) * 1.1f
        var y = r.top + (r.height() - lineH * fit.lines.size) / 2f - fm.ascent
        for (ln in fit.lines) {
            drawCrisp(canvas, ln, r.left + (r.width() - text.measureText(ln)) / 2f, y, Color.WHITE, Color.argb(210, 0, 0, 0))
            y += lineH
        }
    }

    private fun drawBanner(canvas: Canvas, msg: String) {
        text.textSize = 22f * s
        text.style = Paint.Style.FILL
        val tw = text.measureText(msg) + 56f * s
        val r = RectF((width - tw) / 2f, 28f * s, (width + tw) / 2f, 88f * s)
        fill.style = Paint.Style.FILL
        fill.color = Color.argb(225, 14, 17, 22)
        canvas.drawRoundRect(r, 30f * s, 30f * s, fill)
        stroke.color = Color.parseColor("#4C8DFF")
        stroke.strokeWidth = 2f
        canvas.drawRoundRect(r, 30f * s, 30f * s, stroke)
        text.color = Color.parseColor("#E6EDF3")
        val fm = text.fontMetrics
        canvas.drawText(msg, r.left + 28f * s, r.centerY() - (fm.ascent + fm.descent) / 2f, text)
    }

    private fun drawCalibration(canvas: Canvas) {
        val probe = Box(0, 0f, 0f, 1f, 1f, "", "", false, 1, "left", 0, 0, null, 0, emptyList())
        val r = mapRect(probe)
        stroke.color = Color.parseColor("#FFD84D")
        stroke.strokeWidth = 4f
        canvas.drawRect(r, stroke)
        val m = 60f * s
        fill.style = Paint.Style.FILL
        fill.color = Color.parseColor("#4C8DFF")
        for ((cx, cy) in listOf(r.left to r.top, r.right to r.top, r.left to r.bottom, r.right to r.bottom)) {
            canvas.drawRect(cx - m / 2, cy - 3f, cx + m / 2, cy + 3f, fill)
            canvas.drawRect(cx - 3f, cy - m / 2, cx + 3f, cy + m / 2, fill)
        }
        drawBox(canvas, Box(1, 0.1875f, 0.833f, 0.625f, 0.083f, "Örnek altyazı: Bu işi bu gece bitirmemiz lazım.",
            "Lucia", true, 1, "center", Color.rgb(20, 24, 30), Color.WHITE, null, 85, emptyList()))
    }

    private fun lum(c: Int) = 0.299f * Color.red(c) + 0.587f * Color.green(c) + 0.114f * Color.blue(c)
    private fun withAlpha(c: Int, a: Int) = Color.argb(a.coerceIn(0, 255), Color.red(c), Color.green(c), Color.blue(c))
}
