package com.nexus.tvyama

import com.nexus.tvyama.proto.Msg
import com.nexus.tvyama.proto.parseBeacon
import com.nexus.tvyama.proto.parseMessage
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ProtocolTest {
    // PC tarafındaki core/tv_protocol.dumps_line çıktısıyla aynı biçim
    private val frameLine = """{"type":"frame","seq":7,"mode":"full_patch","boxes":[{"id":1,"x":0.125,"y":0.125,"w":0.25,"h":0.125,"text":"Şoförü çağır","speaker":"Lucia","is_subtitle":true,"line_count":2,"align":"center","bg":[16,20,26],"fg":[255,255,255],"blur":"abc","opacity":78,"icons":[{"token":"R2","key":"k1"}]}]}"""

    @Test
    fun parsesFrameWithTurkish() {
        val m = parseMessage(frameLine) as Msg.Frame
        assertEquals(7L, m.seq)
        assertEquals("full_patch", m.mode)
        val b = m.boxes.single()
        assertEquals(0.125f, b.x)
        assertEquals("Şoförü çağır", b.text)
        assertEquals("Lucia", b.speaker)
        assertTrue(b.isSubtitle)
        assertEquals(2, b.lineCount)
        assertEquals(0xFF10141A.toInt(), b.bg)
        assertEquals(0xFFFFFFFF.toInt(), b.fg)
        assertEquals("abc", b.blurKey)
        assertEquals(78, b.opacity)
        assertEquals("R2", b.icons.single().token)
        assertEquals("k1", b.icons.single().key)
    }

    @Test
    fun nullBlurIsNull() {
        val m = parseMessage(frameLine.replace("\"blur\":\"abc\"", "\"blur\":null")) as Msg.Frame
        assertNull(m.boxes.single().blurKey)
    }

    @Test
    fun decodesAssets() {
        val icon = parseMessage("""{"type":"icon","key":"k","png":"AQID"}""") as Msg.Asset
        assertTrue(icon.isIcon)
        assertArrayEquals(byteArrayOf(1, 2, 3), icon.bytes)
        val blur = parseMessage("""{"type":"blur","key":"b","jpg":"AQID"}""") as Msg.Asset
        assertTrue(!blur.isIcon)
    }

    @Test
    fun otherTypes() {
        assertEquals(Msg.Hello(1, "PC", "2.0"), parseMessage("""{"type":"hello","v":1,"name":"PC","app_version":"2.0"}"""))
        assertEquals(Msg.Subtitle("Alt yazı", "db"), parseMessage("""{"type":"subtitle","text":"Alt yazı","source":"db"}"""))
        assertEquals(Msg.Freeze(true), parseMessage("""{"type":"freeze","active":true}"""))
        assertEquals(Msg.Ping(123L), parseMessage("""{"type":"ping","t":123}"""))
    }

    @Test
    fun unknownTypeIsNull() {
        assertNull(parseMessage("""{"type":"gelecekte","x":1}"""))
        assertNull(parseMessage("bozuk json"))
    }

    @Test
    fun unknownFieldsIgnored() {
        val m = parseMessage(frameLine.replace("\"seq\":7", "\"seq\":7,\"yeni_alan\":[1,2]")) as Msg.Frame
        assertEquals(1, m.boxes.size)
    }

    @Test
    fun parsesBeacon() {
        val b = parseBeacon("""{"app":"nexus","v":1,"port":47820,"name":"OYUN-PC"}""".toByteArray())!!
        assertEquals(47820, b.port)
        assertEquals("OYUN-PC", b.name)
        assertNull(parseBeacon("""{"app":"baska","port":1}""".toByteArray()))
    }
}
