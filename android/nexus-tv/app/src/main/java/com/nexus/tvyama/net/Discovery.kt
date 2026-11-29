package com.nexus.tvyama.net

import android.content.Context
import android.net.wifi.WifiManager
import android.util.Log
import com.nexus.tvyama.proto.parseBeacon
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetSocketAddress
import java.net.SocketTimeoutException

/** PC'nin UDP beacon'ını (varsayılan 47821) dinleyip bulunan bilgisayarı bildirir. */
class Discovery(
    private val ctx: Context,
    private val port: Int = 47821,
    private val onFound: (host: String, port: Int, name: String) -> Unit,
) {
    @Volatile private var running = false
    private var thread: Thread? = null
    private var lock: WifiManager.MulticastLock? = null

    fun start() {
        if (running) return
        running = true
        try {
            val wm = ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager?
            lock = wm?.createMulticastLock("nexus-tv")?.apply { setReferenceCounted(false); acquire() }
        } catch (e: Exception) {
            Log.w(TAG, "MulticastLock alınamadı: ${e.message}")
        }
        thread = Thread({ loop() }, "nexus-tv-discovery").apply { isDaemon = true; start() }
    }

    fun stop() {
        running = false
        try { lock?.release() } catch (_: Exception) {}
        lock = null
    }

    private fun loop() {
        val sock = try {
            DatagramSocket(null).apply {
                reuseAddress = true
                broadcast = true
                soTimeout = 1000
                bind(InetSocketAddress(port))
            }
        } catch (e: Exception) {
            Log.e(TAG, "Keşif soketi açılamadı: ${e.message}")
            return
        }
        val buf = ByteArray(2048)
        sock.use {
            while (running) {
                try {
                    val p = DatagramPacket(buf, buf.size)
                    it.receive(p)
                    val b = parseBeacon(p.data.copyOf(p.length)) ?: continue
                    val host = p.address?.hostAddress ?: continue
                    onFound(host, b.port, b.name)
                } catch (_: SocketTimeoutException) {
                } catch (e: Exception) {
                    Log.w(TAG, "Keşif hatası: ${e.message}")
                }
            }
        }
    }

    companion object { const val TAG = "NexusTv" }
}
