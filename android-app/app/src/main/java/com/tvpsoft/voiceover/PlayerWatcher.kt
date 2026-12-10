package com.tvpsoft.voiceover

import android.content.ComponentName
import android.media.MediaMetadata
import android.media.session.MediaController
import android.media.session.MediaSessionManager
import android.media.session.PlaybackState
import android.service.notification.NotificationListenerService
import android.util.Log
import com.tvpsoft.voiceover.core.PlaybackSnapshot

/**
 * Notification access lets the app read other apps' media sessions. Follows Stremio's player
 * (or another playing session) and forwards its state to the Hub.
 */
class PlayerWatcher : NotificationListenerService() {
    private var msm: MediaSessionManager? = null
    private var current: MediaController? = null

    private val sessionsChanged = MediaSessionManager.OnActiveSessionsChangedListener { list -> pick(list.orEmpty()) }

    private val callback = object : MediaController.Callback() {
        override fun onPlaybackStateChanged(state: PlaybackState?) = forward()
        override fun onMetadataChanged(metadata: MediaMetadata?) = forward()
        override fun onSessionDestroyed() { detach(); Hub.stop(); VoiceOverService.stop(this@PlayerWatcher) }
    }

    override fun onListenerConnected() {
        Hub.init(this)
        val m = getSystemService(MediaSessionManager::class.java)
        msm = m
        val me = ComponentName(this, PlayerWatcher::class.java)
        m.addOnActiveSessionsChangedListener(sessionsChanged, me)
        pick(m.getActiveSessions(me))
    }

    override fun onListenerDisconnected() {
        msm?.removeOnActiveSessionsChangedListener(sessionsChanged)
        detach()
        Hub.stop()
        VoiceOverService.stop(this)
    }

    private fun pick(list: List<MediaController>) {
        val playing = { c: MediaController -> c.playbackState?.state == PlaybackState.STATE_PLAYING }
        val choice = list.firstOrNull { it.packageName == STREMIO }
            ?: list.firstOrNull(playing)
        if (choice?.sessionToken == current?.sessionToken) return
        detach()
        if (choice == null) { Hub.stop(); VoiceOverService.stop(this); return }
        Log.i(TAG, "following ${choice.packageName}")
        current = choice
        choice.registerCallback(callback)
        forward()
    }

    private fun detach() {
        current?.unregisterCallback(callback)
        current = null
    }

    private fun forward() {
        val c = current ?: return
        val state = c.playbackState ?: return
        val md = c.metadata
        val title = md?.description?.title?.toString()
            ?: md?.getString(MediaMetadata.METADATA_KEY_TITLE) ?: return
        val subtitle = md?.description?.subtitle?.toString()
        val playing = state.state == PlaybackState.STATE_PLAYING
        if (playing && Hub.settings.enabled) VoiceOverService.start(this)
        Hub.onPlayback(title, subtitle,
            PlaybackSnapshot(playing, state.position, state.lastPositionUpdateTime, state.playbackSpeed))
    }

    companion object {
        const val STREMIO = "com.stremio.one"
        private const val TAG = "VoiceOver"
    }
}
