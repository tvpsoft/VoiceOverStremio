package com.tvpsoft.voiceover

import android.content.Context
import android.os.SystemClock
import android.util.Log
import com.tvpsoft.voiceover.core.PlaybackSnapshot
import com.tvpsoft.voiceover.core.guessMedia
import com.tvpsoft.voiceover.net.Cinemeta
import com.tvpsoft.voiceover.net.StremioServer
import com.tvpsoft.voiceover.net.Subtitles
import com.tvpsoft.voiceover.net.UrlHttp
import com.tvpsoft.voiceover.speech.Speaker
import com.tvpsoft.voiceover.speech.SpeakerVoice
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.withContext

/** The app's single engine and speaker, shared by the watcher, the service and the screen. Main thread only. */
object Hub {
    private const val TAG = "VoiceOver"
    private lateinit var app: Context
    lateinit var settings: Settings
        private set
    lateinit var speaker: Speaker
        private set
    private lateinit var engine: Engine

    var status: String = ""
        private set
    private val listeners = mutableListOf<(String) -> Unit>()

    fun init(context: Context) {
        if (::app.isInitialized) return
        app = context.applicationContext
        settings = Settings(app)
        speaker = Speaker(app)
        val http = UrlHttp()
        val server = StremioServer(http)
        val cinemeta = Cinemeta(http)
        val subs = Subtitles(http) { url -> http.getBytes(url) }
        engine = Engine(
            scope = CoroutineScope(SupervisorJob() + Dispatchers.Main),
            identify = { title, subtitle ->
                withContext(Dispatchers.IO) {
                    val file = server.currentFile(title)
                    val id = file?.let(::guessMedia)?.let(cinemeta::lookup)
                        ?: cinemeta.lookupByTitle(title, subtitle)
                    Log.i(TAG, "identify '$title' / '$subtitle': file=$file id=$id")
                    id?.let { Engine.Ident(it, if (':' in it) "series" else "movie", file, title) }
                }
            },
            subtitles = { ident ->
                withContext(Dispatchers.IO) {
                    val best = subs.best(ident.stremioId, ident.kind, ident.filename)
                    Log.i(TAG, "subtitles for ${ident.stremioId}: ${best?.first?.releaseName} (${best?.second?.size ?: 0} cues)")
                    best?.second
                }
            },
            voice = SpeakerVoice(speaker, { settings.rate }),
            notify = ::setStatus,
            now = { SystemClock.elapsedRealtime() },
        )
    }

    fun setStatus(text: String) {
        status = text
        Log.i(TAG, "status: $text")
        listeners.toList().forEach { it(text) }
    }

    fun addListener(l: (String) -> Unit) { listeners.add(l) }
    fun removeListener(l: (String) -> Unit) { listeners.remove(l) }

    fun onPlayback(title: String, subtitle: String?, snap: PlaybackSnapshot) {
        if (settings.enabled) engine.onPlayback(title, subtitle, snap)
    }

    var muted: Boolean
        get() = engine.muted
        set(v) { engine.muted = v }

    fun stop() {
        engine.stop()
        setStatus("Đang chờ Stremio phát phim")
    }
}
