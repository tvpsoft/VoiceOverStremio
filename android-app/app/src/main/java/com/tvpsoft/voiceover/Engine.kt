package com.tvpsoft.voiceover

import com.tvpsoft.voiceover.core.Cue
import com.tvpsoft.voiceover.core.PlaybackSnapshot
import com.tvpsoft.voiceover.core.Planner
import com.tvpsoft.voiceover.core.effectiveSpeed
import com.tvpsoft.voiceover.core.positionAt
import com.tvpsoft.voiceover.core.slotFor
import kotlin.math.abs
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/**
 * Follows the player and speaks each subtitle cue at its time. All calls happen on one thread
 * (the scope's dispatcher); identify and subtitles do their own I/O off it.
 */
class Engine(
    private val scope: CoroutineScope,
    private val identify: suspend (title: String, subtitle: String?) -> Ident?,
    private val subtitles: suspend (Ident) -> List<Cue>?,
    private val voice: Voice,
    private val notify: (String) -> Unit,
    private val now: () -> Long,
    private val maxLagS: Double = 2.0,
    private val ahead: Int = 3,
) {
    data class Ident(val stremioId: String, val kind: String, val filename: String?, val title: String)

    interface Voice {
        /** Prepares the cue to fit `slot` seconds; returns its length in seconds, or null. */
        suspend fun prepare(cue: Cue, slot: Double): Double?
        fun play(cueIndex: Int)
        fun stopAll()
        fun discard(cueIndex: Int) {}
    }

    private var key: Pair<String, String?>? = null
    /** Films with no subtitles found, and when to look again (sooner when the network was down). */
    private val failed = HashMap<Pair<String, String?>, Long>()
    private var snap: PlaybackSnapshot? = null
    private var cues: List<Cue> = emptyList()
    private var planner: Planner? = null
    private val ready = HashMap<Int, Double>()
    private val unready = HashSet<Int>()
    private var voiceFreeAt = 0.0
    private var generation = 0
    private var loadJob: Job? = null
    private var prepJob: Job? = null
    private var loop: Job? = null

    /** Muted by the user from the notification: the film plays on, nothing is spoken. */
    var muted = false
        set(value) { field = value; if (value) voice.stopAll() }

    fun onPlayback(title: String, subtitle: String?, s: PlaybackSnapshot) {
        val k = title to subtitle?.takeIf { it.isNotBlank() }
        if (k != key || (planner == null && loadJob?.isActive != true && retryDue(k))) { switchTo(k, s); return }
        val prev = snap
        snap = s
        if (!s.playing) { voice.stopAll(); voiceFreeAt = 0.0; return }
        if (planner == null) return
        val t = now()
        val actual = s.positionAt(t)
        if (prev == null || !prev.playing) { resetTo(actual); return }
        if (abs(actual - prev.positionAt(t)) > SEEK_S) { voice.stopAll(); resetTo(actual) }
    }

    fun stop() {
        loadJob?.cancel(); prepJob?.cancel(); loop?.cancel()
        loop = null
        voice.stopAll()
        key = null; snap = null; planner = null; cues = emptyList()
        failed.clear()
        clearPrepared()
    }

    private fun retryDue(k: Pair<String, String?>): Boolean = failed[k]?.let { now() >= it } ?: false

    private fun switchTo(k: Pair<String, String?>, s: PlaybackSnapshot) {
        loadJob?.cancel()
        voice.stopAll()
        key = k; snap = s; planner = null; cues = emptyList()
        clearPrepared()
        if (k in failed && !retryDue(k)) return
        failed.remove(k)
        loadJob = scope.launch {
            // A lookup that throws must never take the app down: treat it as "not found",
            // or as "offline" for an I/O error, which is retried sooner.
            var offline = false
            val guard: (Exception) -> Nothing? = { e -> if (e is java.io.IOException) offline = true; null }
            val id = try { identify(k.first, k.second) } catch (e: CancellationException) { throw e } catch (e: Exception) { guard(e) }
            val found = try { id?.let { subtitles(it) } } catch (e: CancellationException) { throw e } catch (e: Exception) { guard(e) }
            if (key != k) return@launch
            if (id == null || found.isNullOrEmpty()) {
                failed[k] = now() + if (offline) OFFLINE_RETRY_MS else RETRY_MS
                notify(if (offline) "Chưa có mạng để tìm phụ đề cho ${k.first}, sẽ thử lại sau"
                       else "Không tìm thấy phụ đề tiếng Việt cho ${k.first}")
                return@launch
            }
            cues = found
            planner = Planner(found, maxLagS)
            notify("Đang thuyết minh: ${id.title}")
            snap?.let { resetTo(it.positionAt(now())) }
            ensureLoop()
        }
    }

    private fun clearPrepared() {
        generation++
        prepJob?.cancel()
        ready.keys.forEach(voice::discard)
        ready.clear(); unready.clear()
        voiceFreeAt = 0.0
    }

    private fun resetTo(t: Double) {
        clearPrepared()
        planner?.reset(t)
    }

    private fun ensureLoop() {
        if (loop?.isActive == true) return
        loop = scope.launch {
            while (isActive) {
                delay(TICK_MS)
                step()
            }
        }
    }

    private fun step() {
        val s = snap ?: return
        val p = planner ?: return
        if (!s.playing || muted) return
        val t = s.positionAt(now())
        prepareAhead(p)
        for (d in p.tick(t, voiceFreeAt) { ready[it] }) {
            val len = ready.remove(d.cueIndex)
            if (d.play && len != null) {
                voice.play(d.cueIndex)
                voiceFreeAt = t + len * s.effectiveSpeed // clip length is real time; the film runs at its speed
            } else if (len != null) {
                voice.discard(d.cueIndex)
            }
        }
    }

    private fun prepareAhead(p: Planner) {
        // Clips that finished after their cue was skipped will never play.
        val first = p.upcoming(1).firstOrNull()?.index ?: Int.MAX_VALUE
        ready.keys.filter { it < first }.forEach { ready.remove(it); voice.discard(it) }
        if (prepJob?.isActive == true) return
        val todo = p.upcoming(ahead).filter { it.index !in ready && it.index !in unready }
        if (todo.isEmpty()) return
        val gen = generation
        val all = cues
        prepJob = scope.launch {
            for (c in todo) {
                val len = voice.prepare(c, slotFor(all, c.index))
                if (gen != generation) { if (len != null) voice.discard(c.index); return@launch }
                if (len != null) ready[c.index] = len else unready.add(c.index)
            }
        }
    }

    companion object {
        const val TICK_MS = 100L
        const val SEEK_S = 1.5
        const val RETRY_MS = 10 * 60_000L
        const val OFFLINE_RETRY_MS = 60_000L
    }
}
