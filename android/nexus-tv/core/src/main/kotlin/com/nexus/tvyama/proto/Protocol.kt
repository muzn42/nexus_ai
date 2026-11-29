package com.nexus.tvyama.proto

import org.json.JSONArray
import org.json.JSONObject
import java.util.Base64

/** PC'deki core/tv_protocol.py ile aynı sürüm. */
const val PROTOCOL_VERSION = 1

data class IconRef(val token: String, val key: String)

data class Box(
    val id: Int,
    val x: Float, val y: Float, val w: Float, val h: Float,
    val text: String,
    val speaker: String,
    val isSubtitle: Boolean,
    val lineCount: Int,
    val align: String,
    /** ARGB, opak */
    val bg: Int,
    val fg: Int,
    val blurKey: String?,
    /** 0–100 */
    val opacity: Int,
    val icons: List<IconRef>,
)

sealed class Msg {
    data class Hello(val v: Int, val name: String, val appVersion: String) : Msg()
    class Asset(val key: String, val bytes: ByteArray, val isIcon: Boolean) : Msg()
    data class Frame(val seq: Long, val mode: String, val boxes: List<Box>) : Msg()
    data class Subtitle(val text: String, val source: String) : Msg()
    data class Freeze(val active: Boolean) : Msg()
    data class Ping(val t: Long) : Msg()
}

data class Beacon(val port: Int, val name: String, val v: Int)

private fun rgb(arr: JSONArray?, default: Int): Int {
    if (arr == null || arr.length() < 3) return default
    return (0xFF shl 24) or ((arr.optInt(0) and 0xFF) shl 16) or ((arr.optInt(1) and 0xFF) shl 8) or (arr.optInt(2) and 0xFF)
}

private fun parseBox(o: JSONObject): Box {
    val icons = mutableListOf<IconRef>()
    val ia = o.optJSONArray("icons")
    if (ia != null) {
        for (i in 0 until ia.length()) {
            val io = ia.optJSONObject(i) ?: continue
            icons.add(IconRef(io.optString("token").uppercase(), io.optString("key")))
        }
    }
    val blur = if (o.isNull("blur")) null else o.optString("blur").ifEmpty { null }
    return Box(
        id = o.optInt("id"),
        x = o.optDouble("x", 0.0).toFloat(), y = o.optDouble("y", 0.0).toFloat(),
        w = o.optDouble("w", 0.0).toFloat(), h = o.optDouble("h", 0.0).toFloat(),
        text = o.optString("text"),
        speaker = o.optString("speaker"),
        isSubtitle = o.optBoolean("is_subtitle"),
        lineCount = o.optInt("line_count", 1).coerceAtLeast(1),
        align = o.optString("align", "left"),
        bg = rgb(o.optJSONArray("bg"), 0xFF10141A.toInt()),
        fg = rgb(o.optJSONArray("fg"), 0xFFFFFFFF.toInt()),
        blurKey = blur,
        opacity = o.optInt("opacity", 78).coerceIn(0, 100),
        icons = icons,
    )
}

/** Tek satır JSON → mesaj. Bilinmeyen tür ya da bozuk satır → null (ileri uyumluluk). */
fun parseMessage(line: String): Msg? {
    val o = try { JSONObject(line) } catch (e: Exception) { return null }
    return try {
        when (o.optString("type")) {
            "hello" -> Msg.Hello(o.optInt("v"), o.optString("name"), o.optString("app_version"))
            "icon" -> Msg.Asset(o.getString("key"), Base64.getDecoder().decode(o.getString("png")), true)
            "blur" -> Msg.Asset(o.getString("key"), Base64.getDecoder().decode(o.getString("jpg")), false)
            "frame" -> {
                val arr = o.optJSONArray("boxes") ?: JSONArray()
                Msg.Frame(o.optLong("seq"), o.optString("mode", "full_patch"),
                    (0 until arr.length()).mapNotNull { arr.optJSONObject(it)?.let(::parseBox) })
            }
            "subtitle" -> Msg.Subtitle(o.optString("text"), o.optString("source"))
            "freeze" -> Msg.Freeze(o.optBoolean("active"))
            "ping" -> Msg.Ping(o.optLong("t"))
            else -> null
        }
    } catch (e: Exception) {
        null
    }
}

/** PC'nin UDP beacon'ı → Beacon; NEXUS'a ait değilse null. */
fun parseBeacon(data: ByteArray): Beacon? {
    val o = try { JSONObject(String(data, Charsets.UTF_8)) } catch (e: Exception) { return null }
    if (o.optString("app") != "nexus") return null
    val port = o.optInt("port", 0)
    if (port !in 1..65535) return null
    return Beacon(port, o.optString("name"), o.optInt("v"))
}

/** TV → PC satırları */
fun helloLine(info: Map<String, Any?>): String {
    val o = JSONObject()
    o.put("type", "hello")
    o.put("v", PROTOCOL_VERSION)
    for ((k, v) in info) o.put(k, v)
    return o.toString()
}

fun pongLine(t: Long): String = JSONObject().put("type", "pong").put("t", t).toString()
