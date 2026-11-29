package com.nexus.tvyama.overlay

import android.os.Handler
import android.os.Looper
import com.nexus.tvyama.net.LinkState

/** Servis → ekran durum bilgisi (ana thread'de okunur/yazılır). */
object StateHub {
    data class Status(
        val running: Boolean = false,
        val link: LinkState = LinkState.SEARCHING,
        val pcName: String = "",
        val pcHost: String = "",
        val lastMessageAt: Long = 0L,
        val versionMismatch: Boolean = false,
        val boxCount: Int = 0,
        val error: String = "",
    )

    private val main = Handler(Looper.getMainLooper())
    private val listeners = mutableListOf<(Status) -> Unit>()

    @Volatile var status = Status()
        private set

    fun update(f: (Status) -> Status) {
        main.post {
            status = f(status)
            listeners.toList().forEach { it(status) }
        }
    }

    fun listen(l: (Status) -> Unit) { listeners.add(l); l(status) }
    fun unlisten(l: (Status) -> Unit) { listeners.remove(l) }
}

fun LinkState.turkish(): String = when (this) {
    LinkState.SEARCHING -> "Bilgisayar aranıyor… (bilgisayardaki NEXUS TV'de Ayarlar > TV > 'TV'ye yama gönder' açık mı?)"
    LinkState.CONNECTING -> "Bağlanıyor…"
    LinkState.CONNECTED -> "Bağlı ✓"
    LinkState.REFUSED -> "Bilgisayar bulundu ama bağlanılamadı — bilgisayarın güvenlik duvarında NEXUS TV'ye izin verin " +
        "ve Windows ağ profilinin 'Özel' olduğundan emin olun."
    LinkState.UNREACHABLE -> "Bilgisayara ulaşılamıyor — NEXUS TV açık ve 'TV'ye yama gönder' işaretli mi? IP adresi doğru mu?"
    LinkState.LOST -> "Bağlantı koptu, yeniden deneniyor…"
}
