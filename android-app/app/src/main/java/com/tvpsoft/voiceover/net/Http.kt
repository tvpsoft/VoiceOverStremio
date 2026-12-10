package com.tvpsoft.voiceover.net

import java.net.HttpURLConnection
import java.net.URL

/** GET returning the body on 200, else null. Never throws. */
interface Http {
    fun get(url: String): String?
}

class UrlHttp(private val timeoutMs: Int = 5000) : Http {
    override fun get(url: String): String? = getBytes(url)?.toString(Charsets.UTF_8)

    fun getBytes(url: String): ByteArray? = try {
        val c = URL(url).openConnection() as HttpURLConnection
        c.connectTimeout = timeoutMs
        c.readTimeout = timeoutMs
        c.setRequestProperty("User-Agent", "VoiceOverStremio-Android")
        try {
            if (c.responseCode == 200) c.inputStream.use { it.readBytes() } else null
        } finally {
            c.disconnect()
        }
    } catch (e: Exception) {
        null
    }
}
