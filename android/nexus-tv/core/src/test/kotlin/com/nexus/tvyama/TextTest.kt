package com.nexus.tvyama

import com.nexus.tvyama.draw.Atom
import com.nexus.tvyama.draw.fitText
import com.nexus.tvyama.draw.splitAtoms
import com.nexus.tvyama.draw.startPx
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TextTest {
    // Sabit genişlikli sahte ölçüm: her karakter px*0.5 genişlikte, satır yüksekliği px
    private val measure: (String, Float) -> Float = { s, px -> s.length * px * 0.5f }
    private val lineHeight: (Float) -> Float = { px -> px }

    @Test
    fun splitsButtonTags() {
        assertEquals(listOf(Atom.Icon("R2"), Atom.Text(" ile ateş et")), splitAtoms("[R2] ile ateş et", emptySet()))
        assertEquals(listOf(Atom.Text("[abc] metin")), splitAtoms("[abc] metin", emptySet()))
        assertEquals(listOf(Atom.Text("Bas "), Atom.Icon("BTN2")), splitAtoms("Bas [btn2]", emptySet()))
        // kutuda ikonu olan bilinmeyen jeton da tuş sayılır
        assertEquals(listOf(Atom.Icon("ZZ")), splitAtoms("[ZZ]", setOf("ZZ")))
    }

    @Test
    fun longTextShrinksAndWraps() {
        val text = "Bu çok uzun bir Türkçe altyazı satırı, kutuya sığması için yazı küçülmeli ve satırlara bölünmeli."
        val fit = fitText(text, maxW = 200f, maxH = 40f, minPx = 10f, startPx = 30f, measure = measure, lineHeight = lineHeight)
        assertTrue(fit.px >= 10f)
        val fits = fit.lines.size * fit.px * 1.12f <= 40f + 2f
        assertTrue("sığmalı ya da en küçük boyutta olmalı", fits || fit.px == 10f)
        assertTrue(fit.lines.size > 1)
        assertEquals(text, fit.lines.joinToString(" "))
    }

    @Test
    fun shortTextKeepsStartSize() {
        val fit = fitText("Harita", maxW = 400f, maxH = 60f, minPx = 10f, startPx = 30f, measure = measure, lineHeight = lineHeight)
        assertEquals(30f, fit.px)
        assertEquals(listOf("Harita"), fit.lines)
    }

    @Test
    fun startPxFollowsPython() {
        // Python: clamp(round(rect.h / line_count * 0.78), 11, 46)
        assertEquals(31f, startPx(rectH = 40f, lineCount = 1))
        assertEquals(46f, startPx(rectH = 200f, lineCount = 1))
        assertEquals(11f, startPx(rectH = 10f, lineCount = 2))
    }
}
