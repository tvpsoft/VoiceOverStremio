package com.tvpsoft.voiceover.core

/** The player's last reported state (MediaSession PlaybackState), times in ms of elapsedRealtime. */
data class PlaybackSnapshot(val playing: Boolean, val positionMs: Long, val updateTimeMs: Long, val speed: Float)

/** Media position in seconds at nowElapsedMs, extrapolated only while playing. */
fun PlaybackSnapshot.positionAt(nowElapsedMs: Long): Double {
    val base = positionMs / 1000.0
    if (!playing) return base
    return base + (nowElapsedMs - updateTimeMs).coerceAtLeast(0) / 1000.0 * effectiveSpeed
}

/** Some players report speed 0 while playing; treat anything not positive as normal speed. */
val PlaybackSnapshot.effectiveSpeed: Double get() = if (speed > 0f) speed.toDouble() else 1.0
