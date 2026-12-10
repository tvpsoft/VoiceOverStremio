package com.tvpsoft.voiceover.speech

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaMetadataRetriever
import android.media.MediaPlayer
import android.os.Bundle
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.util.Log
import com.tvpsoft.voiceover.core.Cue
import java.io.File
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Vietnamese speech: synthesizes cues to files ahead of time (so their length is known) and
 * plays them, holding transient "may duck" audio focus so Android lowers the film meanwhile.
 * Focus is only granted to a foreground app or service: use from VoiceOverService.
 */
class Speaker(
    context: Context,
    private val duckWithFocus: Boolean = true,
    private val voicePref: () -> String? = { null },
) {
    data class Prepared(val cueIndex: Int, val file: File, val durationS: Double)

    private val am = context.getSystemService(AudioManager::class.java)
    private val dir = File(context.cacheDir, "tts").apply { mkdirs(); listFiles()?.forEach { it.delete() } }
    private val attrs = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()
    private val focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
        .setAudioAttributes(attrs).build()
    private val pending = ConcurrentHashMap<String, CompletableDeferred<Boolean>>()
    private val synthLock = Mutex()
    private val vi = Locale("vi", "VN")
    private var player: MediaPlayer? = null
    private var playingFile: File? = null

    @Volatile var ready = false
        private set

    private val tts: TextToSpeech = TextToSpeech(context.applicationContext) { status ->
        ready = status == TextToSpeech.SUCCESS && setVietnamese()
        Log.i(TAG, "tts ready=$ready")
    }

    init {
        tts.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(id: String?) {}
            override fun onDone(id: String?) { id?.let { pending.remove(it)?.complete(true) } }
            @Deprecated("Deprecated in Java")
            override fun onError(id: String?) { id?.let { pending.remove(it)?.complete(false) } }
            override fun onError(id: String?, code: Int) { id?.let { pending.remove(it)?.complete(false) } }
            // A flush (e.g. the "Thử giọng" button) stops queued synthesis: fail it now, not after 15 s.
            override fun onStop(id: String?, interrupted: Boolean) { id?.let { pending.remove(it)?.complete(false) } }
        })
    }

    private fun setVietnamese(): Boolean =
        tts.setLanguage(vi) >= TextToSpeech.LANG_AVAILABLE

    /** Vietnamese voices of the engine, installed ones only. */
    fun vietnameseVoices(): List<VoiceInfo> = try {
        tts.voices.orEmpty()
            .filter { it.locale.language == "vi" && TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED !in it.features }
            .map { VoiceInfo(it.name, it.isNetworkConnectionRequired) }
    } catch (e: Exception) { emptyList() }

    /** The chosen voice if the engine still has it, else the default Vietnamese voice. */
    private fun applyVoice() {
        val name = voicePref()
        val v = name?.let { n -> try { tts.voices?.firstOrNull { it.name == n } } catch (e: Exception) { null } }
        if (v == null || tts.setVoice(v) != TextToSpeech.SUCCESS) setVietnamese()
    }

    /** True when a Vietnamese voice is installed. */
    fun hasVietnamese(): Boolean = tts.isLanguageAvailable(vi) >= TextToSpeech.LANG_AVAILABLE

    /** Synthesizes the cue at the given speech rate; null on failure or timeout. */
    suspend fun prepare(cue: Cue, rate: Float): Prepared? = synthLock.withLock {
        if (!ready) return null
        val id = "c${cue.index}-${System.nanoTime()}"
        val file = File(dir, "$id.wav")
        val done = CompletableDeferred<Boolean>()
        pending[id] = done
        var kept = false
        try {
        applyVoice()
        tts.setSpeechRate(rate)
        if (tts.synthesizeToFile(cue.text, Bundle(), file, id) != TextToSpeech.SUCCESS) return null
        val ok = withTimeoutOrNull(15_000) { done.await() } ?: false
        if (!ok || !file.exists()) return null
        val ms = try {
            val r = MediaMetadataRetriever() // not AutoCloseable before API 29
            try {
                r.setDataSource(file.path)
                r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()
            } finally {
                r.release()
            }
        } catch (e: Exception) { null }
        if (ms == null || ms <= 0) return null
        kept = true
        Prepared(cue.index, file, ms / 1000.0)
        } finally {
            // Failed, timed out or cancelled by a seek: forget the request and its file.
            pending.remove(id)
            if (!kept) file.delete()
        }
    }

    /** Plays a prepared cue now (stopping any cue still playing). */
    fun play(p: Prepared) {
        stopAll()
        Log.d(TAG, "speak cue ${p.cueIndex} (${"%.1f".format(p.durationS)} s)")
        if (duckWithFocus) {
            val r = am.requestAudioFocus(focus)
            if (r != AudioManager.AUDIOFOCUS_REQUEST_GRANTED) Log.w(TAG, "audio focus refused ($r)")
        }
        val mp = MediaPlayer()
        player = mp
        playingFile = p.file
        try {
            mp.setAudioAttributes(attrs)
            mp.setDataSource(p.file.path)
            mp.setOnCompletionListener { finish(it, p.file) }
            mp.prepare()
            mp.start()
        } catch (e: Exception) {
            Log.w(TAG, "play failed: $e")
            finish(mp, p.file)
        }
    }

    private fun finish(mp: MediaPlayer, file: File) {
        mp.release()
        file.delete()
        if (player === mp) {
            player = null
            playingFile = null
            if (duckWithFocus) am.abandonAudioFocusRequest(focus)
        }
    }

    /** Stops speech at once and gives the film its volume back. */
    fun stopAll() {
        player?.let { mp -> try { mp.stop() } catch (_: Exception) {}; mp.release() }
        if (player != null && duckWithFocus) am.abandonAudioFocusRequest(focus)
        player = null
        playingFile?.delete()
        playingFile = null
    }

    /** Drops a prepared file that will not be played. */
    fun discard(p: Prepared) { p.file.delete() }

    /** Speaks a sample sentence right away (the "Thử giọng" button). */
    fun sample(text: String, rate: Float) {
        applyVoice()
        tts.setSpeechRate(rate)
        tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "sample")
    }

    fun shutdown() { stopAll(); tts.shutdown() }

    companion object { const val TAG = "VoiceOver" }
}
