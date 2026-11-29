package com.nexus.tvyama

import com.nexus.tvyama.net.AssetCache
import com.nexus.tvyama.net.BridgeClient
import com.nexus.tvyama.net.LinkState
import com.nexus.tvyama.proto.Msg
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.ServerSocket
import java.net.Socket
import java.util.concurrent.CopyOnWriteArrayList

class BridgeClientTest {
    private class Rec : BridgeClient.Listener {
        val states = CopyOnWriteArrayList<LinkState>()
        val frames = CopyOnWriteArrayList<Msg.Frame>()
        val subs = CopyOnWriteArrayList<String>()
        var mismatch = false
        override fun onState(state: LinkState, versionMismatch: Boolean) { states.add(state); mismatch = versionMismatch }
        override fun onFrame(frame: Msg.Frame) { frames.add(frame) }
        override fun onSubtitle(text: String) { subs.add(text) }
        override fun onFreeze(active: Boolean) {}
        override fun onAsset(asset: Msg.Asset) {}
    }

    private val frame = """{"type":"frame","seq":1,"mode":"full_patch","boxes":[{"id":1,"x":0.1,"y":0.1,"w":0.2,"h":0.1,"text":"Merhaba","speaker":"","is_subtitle":false,"line_count":1,"align":"left","bg":[0,0,0],"fg":[255,255,255],"blur":null,"opacity":78,"icons":[]}]}"""

    /** İstemci bağlanınca verilen satırları yollayan, sonra (istenirse) kapatan tek seferlik sunucu. */
    private fun serve(lines: List<String>, closeAfter: Boolean, received: MutableList<String>? = null): ServerSocket {
        val ss = ServerSocket(0)
        Thread {
            ss.accept().use { s ->
                if (closeAfter) ss.close()   // PC kapandı: yeniden bağlanma reddedilsin
                val out = s.getOutputStream()
                for (l in lines) out.write((l + "\n").toByteArray(Charsets.UTF_8))
                out.flush()
                if (received != null) {
                    val r = BufferedReader(InputStreamReader(s.getInputStream(), Charsets.UTF_8))
                    s.soTimeout = 1500
                    try { while (true) { val l = r.readLine() ?: break; received.add(l) } } catch (_: Exception) {}
                } else if (!closeAfter) {
                    Thread.sleep(3000)
                }
            }
        }.apply { isDaemon = true }.start()
        return ss
    }

    private fun waitUntil(ms: Long = 2000, cond: () -> Boolean) {
        val end = System.currentTimeMillis() + ms
        while (System.currentTimeMillis() < end && !cond()) Thread.sleep(20)
    }

    @Test
    fun staleStateClearsAfter3s() {
        var now = 0L
        var connects = 0
        val ss = serve(listOf("""{"type":"hello","v":1,"name":"PC"}""", frame), closeAfter = true)
        val rec = Rec()
        val c = BridgeClient({ now }, { h, p -> connects++; Socket(h, p) }, rec, mapOf("name" to "Test"))
        c.connect("127.0.0.1", ss.localPort)
        waitUntil { c.tick(now); rec.states.contains(LinkState.LOST) }
        assertEquals(1, rec.frames.size)
        assertEquals("Merhaba", rec.frames[0].boxes[0].text)
        now += 2900; c.tick(now)
        assertEquals(1, rec.frames.size)                       // henüz silinmedi
        now += 200; c.tick(now)
        assertEquals(2, rec.frames.size)
        assertTrue(rec.frames.last().boxes.isEmpty())           // ekran temizlendi
        assertEquals("", rec.subs.last())
        assertEquals(LinkState.LOST, c.state)
        waitUntil { connects >= 2 }
        assertTrue(connects >= 2)                              // 2 sn sonra yeniden denendi (ayrı thread)
        c.close()
        ss.close()
    }

    @Test
    fun discoveredButRefusedState() {
        // PC'nin yayın sinyali duyuldu ama bağlantı kurulamıyor (güvenlik duvarı paketi sessizce düşürür → zaman aşımı)
        val rec = Rec()
        val c = BridgeClient({ 0L }, { _, _ -> throw SocketTimeoutException("connect timed out") }, rec, emptyMap())
        c.noteBeacon("192.168.1.10", 0L)
        c.connect("192.168.1.10", 47820)
        waitUntil { c.tick(0L); c.state == LinkState.REFUSED }
        assertEquals(LinkState.REFUSED, c.state)
        c.close()
    }

    @Test
    fun savedHostWithoutBeaconIsUnreachable() {
        // Kayıtlı adres, yayın yok, PC köprüsü kapalı (bağlantı reddedildi) → "ulaşılamıyor", güvenlik duvarı DEĞİL
        val rec = Rec()
        val c = BridgeClient({ 0L }, { _, _ -> throw ConnectException("Connection refused") }, rec, emptyMap())
        c.connect("192.168.1.10", 47820)
        waitUntil { c.tick(0L); c.state == LinkState.UNREACHABLE }
        assertEquals(LinkState.UNREACHABLE, c.state)
        c.close()
    }

    @Test
    fun silentDropClearsWithinAbout5s() {
        // PC uykuya geçti / Wi-Fi gitti: bağlantı kapanmıyor, sadece mesaj gelmiyor
        var now = 0L
        val ss = serve(listOf("""{"type":"hello","v":1,"name":"PC"}""", frame), closeAfter = false)
        val rec = Rec()
        val c = BridgeClient({ now }, { h, p -> Socket(h, p) }, rec, emptyMap())
        c.connect("127.0.0.1", ss.localPort)
        waitUntil { c.tick(now); rec.frames.size == 1 }
        assertEquals(1, rec.frames.size)
        now = c.lastMessageAt + 4000; c.tick(now)
        assertEquals(1, rec.frames.size)                       // 4 sn: henüz kopmuş sayılmaz
        now = c.lastMessageAt + 4700
        waitUntil { c.tick(now); rec.frames.size == 2 }
        assertTrue(rec.frames.last().boxes.isEmpty())          // ~4.7 sn'de temizlendi (eskiden ~10 sn)
        c.close()
        ss.close()
    }

    @Test
    fun repliesPongAndHello() {
        val got = CopyOnWriteArrayList<String>()
        val ss = serve(listOf("""{"type":"hello","v":1,"name":"PC"}""", """{"type":"ping","t":555}"""), closeAfter = false, received = got)
        val rec = Rec()
        val c = BridgeClient({ 0L }, { h, p -> Socket(h, p) }, rec, mapOf("name" to "SalonTV", "screen" to "1920x1080"))
        c.connect("127.0.0.1", ss.localPort)
        waitUntil { c.tick(0L); got.size >= 2 }
        val hello = JSONObject(got.first { it.contains("\"hello\"") })
        assertEquals(1, hello.getInt("v"))
        assertEquals("SalonTV", hello.getString("name"))
        val pong = JSONObject(got.first { it.contains("\"pong\"") })
        assertEquals(555L, pong.getLong("t"))
        c.close()
        ss.close()
    }

    @Test
    fun protocolMismatchWarns() {
        val ss = serve(listOf("""{"type":"hello","v":2,"name":"YeniPC"}"""), closeAfter = false)
        val rec = Rec()
        val c = BridgeClient({ 0L }, { h, p -> Socket(h, p) }, rec, emptyMap())
        c.connect("127.0.0.1", ss.localPort)
        waitUntil { c.tick(0L); rec.mismatch }
        assertTrue(rec.mismatch)
        assertEquals(LinkState.CONNECTED, c.state)
        c.close()
        ss.close()
    }

    @Test
    fun evictsLeastRecentlyUsed() {
        val cache = AssetCache<String>(2)
        cache.put("a", "A"); cache.put("b", "B")
        cache.get("a")
        cache.put("c", "C")
        assertNull(cache.get("b"))
        assertEquals("A", cache.get("a"))
        assertEquals("C", cache.get("c"))
    }
}
