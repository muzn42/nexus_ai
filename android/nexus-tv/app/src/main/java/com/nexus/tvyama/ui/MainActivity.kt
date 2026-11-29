package com.nexus.tvyama.ui

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.nexus.tvyama.BuildConfig
import com.nexus.tvyama.overlay.OverlayService
import com.nexus.tvyama.overlay.StateHub
import com.nexus.tvyama.overlay.turkish
import com.nexus.tvyama.prefs.Prefs
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Ana ekran: durum, başlat/durdur, elle IP, hizalama, saydamlık ve yazı boyutu. Kumandayla kullanılır. */
class MainActivity : Activity() {

    private lateinit var prefs: Prefs
    private lateinit var statusView: TextView
    private lateinit var startBtn: Button
    private lateinit var ipEdit: EditText
    private lateinit var tuneView: TextView
    private val listener: (StateHub.Status) -> Unit = { render(it) }
    private val fmt = SimpleDateFormat("HH:mm:ss", Locale("tr"))

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)
        val pad = (resources.displayMetrics.widthPixels * 0.04f).toInt()

        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad / 2, pad, pad / 2)
            setBackgroundColor(Color.parseColor("#0E1116"))
        }
        col.addView(TextView(this).apply {
            text = "NEXUS TV"
            textSize = 34f
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(Color.parseColor("#4C8DFF"))
        })
        col.addView(note("PS5 görüntüsünün üstüne Türkçe çeviriyi çizer. Bilgisayarda NEXUS TV ve Chiaki açık olmalı."))

        statusView = TextView(this).apply {
            textSize = 18f
            setTextColor(Color.WHITE)
            setPadding(0, pad / 3, 0, pad / 3)
        }
        col.addView(statusView)

        val row1 = row()
        startBtn = button("Başlat") { toggleService() }
        row1.addView(startBtn)
        row1.addView(button("Hizala") { startActivity(Intent(this, CalibrationActivity::class.java)) })
        row1.addView(button("İzni kontrol et") { ensurePermission(force = true) })
        col.addView(row1)

        col.addView(note("Bilgisayar otomatik bulunamazsa IP adresini yazın (boş = otomatik bul):"))
        val row2 = row()
        ipEdit = EditText(this).apply {
            setText(prefs.manualHost)
            hint = "örn. 192.168.1.20"
            inputType = InputType.TYPE_CLASS_TEXT
            setTextColor(Color.WHITE)
            setHintTextColor(Color.GRAY)
            minWidth = (resources.displayMetrics.widthPixels * 0.3f).toInt()
        }
        row2.addView(ipEdit)
        row2.addView(button("Kaydet") {
            prefs.manualHost = ipEdit.text.toString()
            if (StateHub.status.running) OverlayService.send(this, OverlayService.ACTION_RECONNECT)
            render(StateHub.status)
        })
        col.addView(row2)

        tuneView = TextView(this).apply { textSize = 16f; setTextColor(Color.LTGRAY) }
        col.addView(tuneView)
        val row3 = row()
        row3.addView(button("Zemin −") { stepOpacity(-10) })
        row3.addView(button("Zemin +") { stepOpacity(+10) })
        row3.addView(button("Yazı −") { stepFont(-0.1f) })
        row3.addView(button("Yazı +") { stepFont(+0.1f) })
        col.addView(row3)

        col.addView(note("İpucu: TV'nin görüntü ayarlarında PS5 girişi için 'Ekran boyutu: Tam piksel / Just Scan' seçin; " +
            "böylece yazılar oyundaki yerine tam oturur. Başlattıktan sonra PS5'in HDMI girişine geçin."))

        setContentView(ScrollView(this).apply {
            setBackgroundColor(Color.parseColor("#0E1116"))
            isFillViewport = true
            addView(col)
        })
        startBtn.requestFocus()
    }

    override fun onResume() {
        super.onResume()
        StateHub.listen(listener)
        ensurePermission(force = false)
    }

    override fun onPause() {
        StateHub.unlisten(listener)
        super.onPause()
    }

    // ------------------------------------------------------------------ eylemler
    private fun toggleService() {
        if (StateHub.status.running) {
            OverlayService.stop(this)
        } else {
            if (!ensurePermission(force = true)) return
            OverlayService.send(this)
        }
        startBtn.postDelayed({ render(StateHub.status) }, 300)
    }

    /** İzin yoksa önce sistem ekranını açmayı dener; yoksa bilgisayardaki sihirbazı tarif eder. */
    private fun ensurePermission(force: Boolean): Boolean {
        if (Settings.canDrawOverlays(this)) return true
        if (force) {
            try {
                startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
            } catch (e: ActivityNotFoundException) {
                statusView.text = "Ekranın üstünde gösterme izni yok ve bu TV izin ekranını göstermiyor.\n" +
                    "Bilgisayardaki NEXUS TV > Ayarlar > TV > 'TV'ye Kur' adımını çalıştırın (izni o verir)."
            }
        }
        render(StateHub.status)
        return false
    }

    private fun stepOpacity(d: Int) {
        val cur = if (prefs.opacityOverride in 0..100) prefs.opacityOverride else 80
        prefs.opacityOverride = (cur + d).coerceIn(0, 100)
        redraw()
    }

    private fun stepFont(d: Float) {
        prefs.fontScale = ((prefs.fontScale + d) * 10).toInt().coerceIn(7, 15) / 10f
        redraw()
    }

    private fun redraw() {
        if (StateHub.status.running) OverlayService.send(this, OverlayService.ACTION_REDRAW)
        render(StateHub.status)
    }

    // ------------------------------------------------------------------ görünüm
    private fun render(s: StateHub.Status) {
        val perm = Settings.canDrawOverlays(this)
        val dm = resources.displayMetrics
        val sb = StringBuilder()
        sb.append(if (s.running) "Katman: AÇIK\n" else "Katman: kapalı\n")
        if (s.running) {
            sb.append("Bağlantı: ").append(s.link.turkish()).append('\n')
            if (s.pcHost.isNotBlank()) sb.append("Bilgisayar: ").append(s.pcName.ifBlank { "?" }).append(" (").append(s.pcHost).append(")\n")
            if (s.lastMessageAt > 0) sb.append("Son mesaj: ").append(fmt.format(Date(s.lastMessageAt))).append(" · ekrandaki yazı: ").append(s.boxCount).append('\n')
            if (s.versionMismatch) sb.append("! Bilgisayardaki NEXUS TV ile sürüm uyuşmuyor, ikisini de güncelleyin.\n")
        }
        if (s.error.isNotBlank()) sb.append("! ").append(s.error).append('\n')
        sb.append("İzin (ekranın üstünde gösterme): ").append(if (perm) "var ✓" else "YOK").append('\n')
        sb.append("Ekran: ${dm.widthPixels}x${dm.heightPixels} · Sürüm ${BuildConfig.VERSION_NAME}")
        statusView.text = sb.toString()
        startBtn.text = if (s.running) "Durdur" else "Başlat"
        val op = if (prefs.opacityOverride in 0..100) "%${prefs.opacityOverride}" else "bilgisayardaki ayar"
        tuneView.text = "Zemin saydamlığı: $op · Yazı boyutu: x${"%.1f".format(prefs.fontScale)}"
    }

    private fun row() = LinearLayout(this).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        setPadding(0, 8, 0, 8)
    }

    private fun button(label: String, onClick: (View) -> Unit) = Button(this).apply {
        text = label
        isAllCaps = false
        textSize = 16f
        setOnClickListener(onClick)
    }

    private fun note(t: String) = TextView(this).apply {
        text = t
        textSize = 14f
        setTextColor(Color.parseColor("#9AA4B2"))
        setPadding(0, 10, 0, 4)
    }
}
