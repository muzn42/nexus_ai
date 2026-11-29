package com.nexus.tvyama.draw

import kotlin.math.roundToInt

/** PC'deki core/text_filter.BUTTON_TOKENS ile aynı liste. */
val BUTTON_TOKENS = setOf(
    "R1", "R2", "R3", "L1", "L2", "L3", "R", "L",
    "X", "O", "TRIANGLE", "SQUARE", "CIRCLE", "CROSS",
    "OPTIONS", "TOUCHPAD", "SHARE", "CREATE", "PS", "DPAD",
    "LS", "RS",
    "LB", "RB", "LT", "RT", "A", "B", "Y", "MENU", "VIEW",
)
const val GLYPH_TOKEN = "BTN"

sealed class Atom {
    data class Text(val s: String) : Atom()
    data class Icon(val token: String) : Atom()
}

private val TAG_RE = Regex("""\[([A-Za-z0-9_\-]{1,10})]""")

/** patch_overlay._is_button_tag ile aynı kural. */
fun isButtonTag(tok: String, iconTokens: Set<String>): Boolean {
    val up = tok.uppercase()
    return up in iconTokens || up.startsWith(GLYPH_TOKEN) || up in BUTTON_TOKENS
}

/** "[R2] ile ateş et" → [Icon(R2), Text(" ile ateş et")] (patch_overlay._split_atoms). */
fun splitAtoms(text: String, iconTokens: Set<String>): List<Atom> {
    val out = mutableListOf<Atom>()
    var pos = 0
    for (m in TAG_RE.findAll(text)) {
        if (!isButtonTag(m.groupValues[1], iconTokens)) continue
        if (m.range.first > pos) out.add(Atom.Text(text.substring(pos, m.range.first)))
        out.add(Atom.Icon(m.groupValues[1].uppercase()))
        pos = m.range.last + 1
    }
    if (pos < text.length) out.add(Atom.Text(text.substring(pos)))
    return out
}

data class Fit(val px: Float, val lines: List<String>)

/** Python: clamp(round(rect.h / line_count * 0.78), 11, 46) */
fun startPx(rectH: Float, lineCount: Int): Float =
    (rectH / lineCount.coerceAtLeast(1) * 0.78f).roundToInt().coerceIn(11, 46).toFloat()

fun wrapText(text: String, maxW: Float, px: Float, measure: (String, Float) -> Float): List<String> {
    val lines = mutableListOf<String>()
    var cur = ""
    for (w in text.replace("\r", " ").replace("\n", " ").split(" ")) {
        if (w.isEmpty()) continue
        val trial = if (cur.isEmpty()) w else "$cur $w"
        if (measure(trial, px) <= maxW || cur.isEmpty()) cur = trial
        else { lines.add(cur); cur = w }
    }
    if (cur.isNotEmpty()) lines.add(cur)
    return lines.ifEmpty { listOf("") }
}

/**
 * Kutuya sığana kadar yazıyı küçültüp satırlara böler (patch_overlay._fit_font_and_wrap).
 * maxW / maxH: kullanılabilir alan (iç boşluklar düşülmüş).
 */
fun fitText(
    text: String, maxW: Float, maxH: Float, minPx: Float, startPx: Float,
    measure: (String, Float) -> Float, lineHeight: (Float) -> Float,
): Fit {
    var best = Fit(startPx, listOf(text))
    var px = startPx
    while (px >= minPx) {
        val lines = wrapText(text, maxW, px, measure)
        best = Fit(px, lines)
        val totalH = lineHeight(px) * 1.12f * lines.size
        val maxLine = lines.maxOf { measure(it, px) }
        if (totalH <= maxH + 2f && maxLine <= maxW + 2f) break
        px -= 1f
    }
    return best
}
