package com.nexus.tvyama.ui

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.view.KeyEvent
import android.widget.FrameLayout
import android.widget.TextView
import com.nexus.tvyama.overlay.OverlayService
import com.nexus.tvyama.overlay.StateHub
import com.nexus.tvyama.prefs.Prefs

/**
 * Hizalama: katman servisi test desenini (köşe işaretleri + örnek altyazı) çizer.
 * Yön tuşları kaydırır; OK ile "kaydır / boyut" modu değişir; Geri ile çıkılır.
 * Not: TV ayarlarında PS5 girişi için "Tam piksel / Just Scan" seçiliyse hizalama genelde gerekmez.
 */
class CalibrationActivity : Activity() {
    private lateinit var prefs: Prefs
    private lateinit var info: TextView
    private var sizeMode = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)
        info = TextView(this).apply {
            textSize = 18f
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.argb(200, 14, 17, 22))
            setPadding(24, 16, 24, 16)
            gravity = Gravity.CENTER
        }
        setContentView(FrameLayout(this).apply {
            setBackgroundColor(Color.parseColor("#20252D"))
            addView(info, FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT,
                FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.CENTER))
        })
        render()
    }

    override fun onResume() {
        super.onResume()
        if (StateHub.status.running) OverlayService.send(this, OverlayService.ACTION_CALIBRATION_ON)
        else info.text = "Önce ana ekranda 'Başlat'a basın, sonra hizalamaya gelin."
    }

    override fun onPause() {
        if (StateHub.status.running) OverlayService.send(this, OverlayService.ACTION_CALIBRATION_OFF)
        super.onPause()
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        val step = 4f
        val sstep = 0.005f
        when (keyCode) {
            KeyEvent.KEYCODE_DPAD_LEFT -> if (sizeMode) prefs.scaleX -= sstep else prefs.offsetX -= step
            KeyEvent.KEYCODE_DPAD_RIGHT -> if (sizeMode) prefs.scaleX += sstep else prefs.offsetX += step
            KeyEvent.KEYCODE_DPAD_UP -> if (sizeMode) prefs.scaleY += sstep else prefs.offsetY -= step
            KeyEvent.KEYCODE_DPAD_DOWN -> if (sizeMode) prefs.scaleY -= sstep else prefs.offsetY += step
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> sizeMode = !sizeMode
            KeyEvent.KEYCODE_MENU, KeyEvent.KEYCODE_DEL -> prefs.resetCalibration()
            else -> return super.onKeyDown(keyCode, event)
        }
        OverlayService.send(this, OverlayService.ACTION_REDRAW)
        render()
        return true
    }

    private fun render() {
        info.text = "HİZALAMA — mod: ${if (sizeMode) "BOYUT" else "KAYDIR"} (OK ile değiştir)\n" +
            "Yön tuşları: ${if (sizeMode) "genişlik / yükseklik" else "sağa-sola / yukarı-aşağı"} · Menü: sıfırla · Geri: kaydet ve çık\n" +
            "Sarı çerçevenin köşeleri ekranın köşelerine otursun.\n" +
            "Kaydırma: ${prefs.offsetX.toInt()}, ${prefs.offsetY.toInt()} px · Ölçek: ${"%.3f".format(prefs.scaleX)} x ${"%.3f".format(prefs.scaleY)}"
    }
}
