package com.nexus.tvyama.overlay

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.PixelFormat
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.Settings
import android.util.Log
import android.view.WindowManager
import com.nexus.tvyama.BuildConfig
import com.nexus.tvyama.net.AssetCache
import com.nexus.tvyama.net.BridgeClient
import com.nexus.tvyama.net.Discovery
import com.nexus.tvyama.net.LinkState
import com.nexus.tvyama.prefs.Prefs
import com.nexus.tvyama.proto.Msg
import java.net.InetSocketAddress
import java.net.Socket

/**
 * Ön plan servisi: PC köprüsüne bağlanır ve tam ekran saydam katmanı (PatchView) yönetir.
 * Katman odak almaz ve dokunulmaz → kumanda tuşları HDMI girişine / TV'ye geçer.
 */
class OverlayService : Service(), BridgeClient.Listener {

    private val main = Handler(Looper.getMainLooper())
    private lateinit var prefs: Prefs
    private val icons = AssetCache<Bitmap>(200)
    private val blurs = AssetCache<Bitmap>(200)
    private var view: PatchView? = null
    private var client: BridgeClient? = null
    private var discovery: Discovery? = null

    private var frame: Msg.Frame? = null
    private var subtitle = ""
    private var freeze = false
    private var pcName = ""

    private val ticker = object : Runnable {
        override fun run() {
            client?.tick(System.currentTimeMillis())
            client?.let { c -> StateHub.update { it.copy(lastMessageAt = c.lastMessageAt) } }
            main.postDelayed(this, 250)
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        prefs = Prefs(this)
        startAsForeground()
        if (!Settings.canDrawOverlays(this)) {
            StateHub.update { it.copy(running = false, error = "Ekranın üstünde gösterme izni yok.") }
            stopSelf()
            return
        }
        addOverlay()
        StateHub.update { it.copy(running = true, error = "") }
        val manual = prefs.manualHost
        when {
            manual.isNotBlank() -> connect(manual, prefs.lastPort)
            prefs.lastHost.isNotBlank() -> connect(prefs.lastHost, prefs.lastPort)
        }
        discovery = Discovery(this) { host, port, name ->
            main.post { onDiscovered(host, port, name) }
        }.also { it.start() }
        main.post(ticker)
        Log.i(TAG, "Servis başladı (sürüm ${BuildConfig.VERSION_NAME})")
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_RECONNECT -> {
                val m = prefs.manualHost
                if (m.isNotBlank()) connect(m, prefs.lastPort)
            }
            ACTION_REDRAW -> view?.invalidate()
            ACTION_CALIBRATION_ON -> view?.calibrationPattern = true
            ACTION_CALIBRATION_OFF -> view?.calibrationPattern = false
        }
        return START_STICKY
    }

    override fun onDestroy() {
        main.removeCallbacksAndMessages(null)
        discovery?.stop()
        client?.close()
        view?.let { v -> try { getSystemService(WindowManager::class.java).removeView(v) } catch (_: Exception) {} }
        view = null
        StateHub.update { it.copy(running = false, boxCount = 0) }
        Log.i(TAG, "Servis durdu")
        super.onDestroy()
    }

    // ------------------------------------------------------------------ kurulum
    private fun startAsForeground() {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CHANNEL, "NEXUS TV katmanı", NotificationManager.IMPORTANCE_LOW))
        val n = Notification.Builder(this, CHANNEL)
            .setContentTitle("NEXUS TV")
            .setContentText("Türkçe yama katmanı açık")
            .setSmallIcon(android.R.drawable.ic_menu_view)
            .build()
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(1, n)
        }
    }

    private fun addOverlay() {
        val wm = getSystemService(WindowManager::class.java)
        val v = PatchView(this, icons, blurs, prefs)
        val lp = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
                WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS or
                WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED,
            PixelFormat.TRANSLUCENT,
        )
        lp.title = "NEXUS TV Yama"
        wm.addView(v, lp)
        view = v
    }

    // ------------------------------------------------------------------ bağlantı
    private fun onDiscovered(host: String, port: Int, name: String) {
        client?.noteBeacon(host)                        // bağlantı hatasını doğru yorumlamak için
        if (prefs.manualHost.isNotBlank()) return       // elle girilen adres öncelikli
        val c = client
        if (c != null && c.host == host && c.port == port && c.state != LinkState.SEARCHING) return
        if (c != null && c.state == LinkState.CONNECTED) return
        pcName = name
        prefs.lastHost = host
        prefs.lastPort = port
        Log.i(TAG, "Bilgisayar bulundu: $name ($host:$port)")
        connect(host, port)
    }

    private fun connect(host: String, port: Int) {
        client?.close()
        val dm = resources.displayMetrics
        val info = mapOf(
            "name" to (Build.MODEL ?: "TV"),
            "app_version" to BuildConfig.VERSION_NAME,
            "screen" to "${dm.widthPixels}x${dm.heightPixels}",
            "android" to Build.VERSION.SDK_INT,
        )
        val c = BridgeClient(
            { System.currentTimeMillis() },
            { h, p -> Socket().apply { connect(InetSocketAddress(h, p), 3000); soTimeout = 0 } },
            this, info,
        )
        client = c
        if (pcName.isNotBlank()) c.noteBeacon(host)      // keşiften geldiysek yayın az önce duyuldu
        StateHub.update { it.copy(pcHost = "$host:$port", pcName = pcName) }
        c.connect(host, port)
    }

    // ------------------------------------------------------------------ BridgeClient.Listener (ana thread)
    override fun onState(state: LinkState, versionMismatch: Boolean) {
        Log.i(TAG, "Durum: $state uyumsuz=$versionMismatch")
        StateHub.update { it.copy(link = state, versionMismatch = versionMismatch) }
    }

    override fun onFrame(frame: Msg.Frame) {
        this.frame = frame
        StateHub.update { it.copy(boxCount = frame.boxes.size) }
        view?.setState(this.frame, subtitle, freeze)
    }

    override fun onSubtitle(text: String) {
        subtitle = text
        view?.setState(frame, subtitle, freeze)
    }

    override fun onFreeze(active: Boolean) {
        freeze = active
        view?.setState(frame, subtitle, freeze)
    }

    override fun onAsset(asset: Msg.Asset) {
        val bmp = BitmapFactory.decodeByteArray(asset.bytes, 0, asset.bytes.size) ?: return
        if (asset.isIcon) icons.put(asset.key, bmp) else blurs.put(asset.key, bmp)
    }

    companion object {
        const val TAG = "NexusTv"
        private const val CHANNEL = "nexus_tv_overlay"
        const val ACTION_RECONNECT = "com.nexus.tvyama.RECONNECT"
        const val ACTION_REDRAW = "com.nexus.tvyama.REDRAW"
        const val ACTION_CALIBRATION_ON = "com.nexus.tvyama.CALIB_ON"
        const val ACTION_CALIBRATION_OFF = "com.nexus.tvyama.CALIB_OFF"

        fun send(ctx: Context, action: String? = null) {
            val i = Intent(ctx, OverlayService::class.java).setAction(action)
            ctx.startForegroundService(i)
        }

        fun stop(ctx: Context) {
            ctx.stopService(Intent(ctx, OverlayService::class.java))
        }
    }
}
