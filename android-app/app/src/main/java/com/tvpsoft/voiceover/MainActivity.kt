package com.tvpsoft.voiceover

import android.app.Activity
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.os.Bundle
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.util.Log
import android.widget.Button
import java.util.Locale

/** Temporary spike screen: one button that speaks Vietnamese while holding duck focus. */
class MainActivity : Activity() {
    private var tts: TextToSpeech? = null
    private val vi = Locale("vi", "VN")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val am = getSystemService(AudioManager::class.java)
        val attrs = AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE)
            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()
        val focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
            .setAudioAttributes(attrs).build()
        tts = TextToSpeech(this) { status ->
            val t = tts ?: return@TextToSpeech
            Log.i(TAG, "tts init $status, vi available=${t.isLanguageAvailable(vi)}")
            t.language = vi
            t.setAudioAttributes(attrs)
            t.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                override fun onStart(id: String?) {}
                override fun onDone(id: String?) { am.abandonAudioFocusRequest(focus); Log.i(TAG, "spoken") }
                @Deprecated("Deprecated in Java")
                override fun onError(id: String?) { am.abandonAudioFocusRequest(focus) }
            })
        }
        val button = Button(this).apply { text = getString(R.string.try_voice) }
        button.setOnClickListener {
            val r = am.requestAudioFocus(focus)
            Log.i(TAG, "focus request -> $r")
            tts?.speak(getString(R.string.sample_sentence), TextToSpeech.QUEUE_FLUSH, null, "try")
        }
        setContentView(button)
        // Spike: `am start -e delay 8000` speaks after a delay, so Stremio can be brought back first.
        intent.getStringExtra("delay")?.toLongOrNull()?.let { d ->
            button.postDelayed({ button.performClick() }, d)
        }
    }

    override fun onDestroy() { tts?.shutdown(); super.onDestroy() }

    companion object { const val TAG = "VoiceOver" }
}
