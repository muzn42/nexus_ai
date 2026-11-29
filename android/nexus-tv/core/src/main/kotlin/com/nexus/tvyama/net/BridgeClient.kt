package com.nexus.tvyama.net

import com.nexus.tvyama.proto.Msg
import com.nexus.tvyama.proto.PROTOCOL_VERSION
import com.nexus.tvyama.proto.helloLine
import com.nexus.tvyama.proto.parseMessage
import com.nexus.tvyama.proto.pongLine
import java.io.BufferedReader
import java.io.IOException
import java.io.InputStreamReader
import java.io.OutputStream
import java.net.ConnectException
import java.net.Socket
import java.util.concurrent.ConcurrentLinkedQueue

enum class LinkState { SEARCHING, CONNECTING, CONNECTED, REFUSED, LOST }

/**
 * PC köprüsüne bağlanan istemci.
 *
 * Ağ okuma ayrı thread'de yapılır ama tüm durum geçişleri ve dinleyici çağrıları `tick(now)`
 * içinde, çağıranın thread'inde olur (Android'de ana thread; testte sahte saat).
 *  - Bağlantı koparsa / reddedilirse 2 sn'de bir yeniden dener.
 *  - Kopukken 3 sn sonra ekranı temizler (eski yazı ekranda kalmasın).
 *  - Bağlıyken 7 sn hiç mesaj gelmezse (PC 2 sn'de bir ping atar) bağlantıyı kopmuş sayar.
 */
class BridgeClient(
    private val clock: () -> Long,
    private val connector: (String, Int) -> Socket,
    private val listener: Listener,
    private val helloInfo: Map<String, Any?>,
) {
    interface Listener {
        fun onState(state: LinkState, versionMismatch: Boolean)
        fun onFrame(frame: Msg.Frame)
        fun onSubtitle(text: String)
        fun onFreeze(active: Boolean)
        fun onAsset(asset: Msg.Asset)
    }

    private sealed class Ev {
        class Connected(val gen: Int) : Ev()
        class Line(val gen: Int, val msg: Msg) : Ev()
        class Closed(val gen: Int, val refused: Boolean) : Ev()
    }

    var state: LinkState = LinkState.SEARCHING
        private set
    var versionMismatch = false
        private set
    var host: String? = null
        private set
    var port: Int = 0
        private set
    var lastMessageAt = 0L
        private set

    private val events = ConcurrentLinkedQueue<Ev>()
    @Volatile private var gen = 0
    @Volatile private var socket: Socket? = null
    @Volatile private var out: OutputStream? = null
    /** Kopma anı; yeniden bağlanınca null. Yeniden deneme sırasında da sayılmaya devam eder. */
    private var lostAt: Long? = null
    private var everConnected = false
    private var retryAt = Long.MAX_VALUE
    private var hasContent = false
    private var closed = false

    fun connect(host: String, port: Int) {
        this.host = host
        this.port = port
        closed = false
        startConnect()
    }

    fun close() {
        closed = true
        gen++
        try { socket?.close() } catch (_: IOException) {}
        socket = null
        out = null
    }

    private fun setState(s: LinkState) {
        if (s != state) {
            state = s
            listener.onState(s, versionMismatch)
        }
    }

    /** retry=true: yeniden denemede kullanıcıya "koptu/reddedildi" görünmeye devam eder. */
    private fun startConnect(retry: Boolean = false) {
        val h = host ?: return
        val p = port
        val myGen = ++gen
        try { socket?.close() } catch (_: IOException) {}
        if (!retry) setState(LinkState.CONNECTING)
        retryAt = Long.MAX_VALUE
        Thread({ readerLoop(myGen, h, p) }, "nexus-tv-reader").apply { isDaemon = true }.start()
    }

    private fun readerLoop(myGen: Int, h: String, p: Int) {
        val s = try {
            connector(h, p)
        } catch (e: ConnectException) {
            events.add(Ev.Closed(myGen, refused = true)); return
        } catch (e: Exception) {
            events.add(Ev.Closed(myGen, refused = false)); return
        }
        if (myGen != gen) { try { s.close() } catch (_: IOException) {}; return }
        socket = s
        try {
            s.tcpNoDelay = true
            out = s.getOutputStream()
            send(helloLine(helloInfo))
            events.add(Ev.Connected(myGen))
            val r = BufferedReader(InputStreamReader(s.getInputStream(), Charsets.UTF_8), 1 shl 16)
            while (true) {
                val line = r.readLine() ?: break
                val msg = parseMessage(line) ?: continue
                if (msg is Msg.Ping) send(pongLine(msg.t))   // gecikme ölçümü için hemen cevapla
                events.add(Ev.Line(myGen, msg))
            }
        } catch (_: IOException) {
        }
        events.add(Ev.Closed(myGen, refused = false))
    }

    @Synchronized
    private fun send(line: String) {
        try {
            out?.write((line + "\n").toByteArray(Charsets.UTF_8))
            out?.flush()
        } catch (_: IOException) {
        }
    }

    /** Olayları işler, zaman aşımlarını uygular. Düzenli (ör. 250 ms'de bir) çağrılmalı. */
    fun tick(now: Long = clock()) {
        while (true) {
            val ev = events.poll() ?: break
            when (ev) {
                is Ev.Connected -> if (ev.gen == gen) {
                    lastMessageAt = now
                    lostAt = null
                    everConnected = true
                    setState(LinkState.CONNECTED)
                }
                is Ev.Line -> if (ev.gen == gen) handle(ev.msg, now)
                is Ev.Closed -> if (ev.gen == gen && !closed) {
                    if (lostAt == null) lostAt = now
                    retryAt = now + RETRY_MS
                    // Hiç bağlanamadıysak "reddedildi" (güvenlik duvarı ipucu); önceden bağlıydıysak PC kapanmıştır.
                    setState(if (ev.refused && !everConnected) LinkState.REFUSED else LinkState.LOST)
                }
            }
        }
        if (closed) return
        if (state == LinkState.CONNECTED && now - lastMessageAt > SILENCE_MS) {
            try { socket?.close() } catch (_: IOException) {}   // okuyucu Closed olayı üretecek
        }
        val lost = lostAt
        if (lost != null && hasContent && now - lost >= CLEAR_MS) {
            hasContent = false
            listener.onFrame(Msg.Frame(-1, "full_patch", emptyList()))
            listener.onSubtitle("")
            listener.onFreeze(false)
        }
        if ((state == LinkState.LOST || state == LinkState.REFUSED) && now >= retryAt) {
            startConnect(retry = true)
        }
    }

    private fun handle(msg: Msg, now: Long) {
        lastMessageAt = now
        when (msg) {
            is Msg.Hello -> {
                versionMismatch = msg.v != PROTOCOL_VERSION
                listener.onState(state, versionMismatch)
            }
            is Msg.Frame -> { hasContent = true; listener.onFrame(msg) }
            is Msg.Subtitle -> { hasContent = true; listener.onSubtitle(msg.text) }
            is Msg.Freeze -> listener.onFreeze(msg.active)
            is Msg.Asset -> listener.onAsset(msg)
            is Msg.Ping -> {}
        }
    }

    companion object {
        const val RETRY_MS = 2000L
        const val CLEAR_MS = 3000L
        const val SILENCE_MS = 7000L
    }
}

/** En son kullanılanı tutan küçük önbellek (doku/ikon bitmap'leri için). */
class AssetCache<V>(private val max: Int = 200) {
    private val map = object : LinkedHashMap<String, V>(16, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, V>?) = size > max
    }

    @Synchronized fun put(key: String, value: V) { map[key] = value }
    @Synchronized fun get(key: String): V? = map[key]
    @Synchronized fun contains(key: String): Boolean = map.containsKey(key)
    @Synchronized fun size(): Int = map.size
}
