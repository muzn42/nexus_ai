package com.nexus.tvyama.prefs

import android.content.Context

/** Kalıcı kullanıcı ayarları (SharedPreferences). */
class Prefs(ctx: Context) {
    private val sp = ctx.getSharedPreferences("nexus_tv", Context.MODE_PRIVATE)

    var manualHost: String
        get() = sp.getString("manual_host", "") ?: ""
        set(v) = sp.edit().putString("manual_host", v.trim()).apply()

    var lastHost: String
        get() = sp.getString("last_host", "") ?: ""
        set(v) = sp.edit().putString("last_host", v).apply()

    var lastPort: Int
        get() = sp.getInt("last_port", 47820)
        set(v) = sp.edit().putInt("last_port", v).apply()

    // Hizalama: piksel kaydırma ve merkez etrafında ölçek
    var offsetX: Float
        get() = sp.getFloat("off_x", 0f)
        set(v) = sp.edit().putFloat("off_x", v).apply()
    var offsetY: Float
        get() = sp.getFloat("off_y", 0f)
        set(v) = sp.edit().putFloat("off_y", v).apply()
    var scaleX: Float
        get() = sp.getFloat("scale_x", 1f)
        set(v) = sp.edit().putFloat("scale_x", v).apply()
    var scaleY: Float
        get() = sp.getFloat("scale_y", 1f)
        set(v) = sp.edit().putFloat("scale_y", v).apply()

    /** Zemin saydamlığı (0–100); -1 = PC'den geleni kullan */
    var opacityOverride: Int
        get() = sp.getInt("opacity", -1)
        set(v) = sp.edit().putInt("opacity", v).apply()

    /** Yazı boyutu çarpanı (0.7–1.5) */
    var fontScale: Float
        get() = sp.getFloat("font_scale", 1f)
        set(v) = sp.edit().putFloat("font_scale", v).apply()

    fun resetCalibration() {
        sp.edit().putFloat("off_x", 0f).putFloat("off_y", 0f)
            .putFloat("scale_x", 1f).putFloat("scale_y", 1f).apply()
    }
}
