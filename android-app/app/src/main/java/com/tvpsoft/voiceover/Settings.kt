package com.tvpsoft.voiceover

import android.content.Context

/** User settings: voice-over on/off and the base speech rate (0.8–1.3). */
class Settings(context: Context) {
    private val prefs = context.getSharedPreferences("voiceover", Context.MODE_PRIVATE)
    var enabled: Boolean
        get() = prefs.getBoolean("enabled", true)
        set(v) = prefs.edit().putBoolean("enabled", v).apply()
    /** Engine voice name; null means the default Vietnamese voice. */
    var voice: String?
        get() = prefs.getString("voice", null)
        set(v) = prefs.edit().putString("voice", v).apply()
    var rate: Float
        get() = prefs.getFloat("rate", 1.0f)
        set(v) = prefs.edit().putFloat("rate", v.coerceIn(0.8f, 1.3f)).apply()
}
