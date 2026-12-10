package com.tvpsoft.voiceover

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.util.Log

/** Foreground service while a film plays: keeps the app allowed to duck the film, shows status. */
class VoiceOverService : Service() {
    private val onStatus: (String) -> Unit = { update() }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        Hub.init(this)
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CHANNEL, getString(R.string.channel_name), NotificationManager.IMPORTANCE_LOW))
        Hub.addListener(onStatus)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_TOGGLE) Hub.muted = !Hub.muted
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(ID, build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)
            } else {
                startForeground(ID, build())
            }
        } catch (e: Exception) {
            Log.w("VoiceOver", "cannot run in foreground: $e")
            stopSelf()
            return START_NOT_STICKY
        }
        instance = this
        if (gate.onForeground()) stopSelf()
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        Hub.removeListener(onStatus)
        if (instance === this) instance = null
        gate.onGone()
        super.onDestroy()
    }

    private fun update() = getSystemService(NotificationManager::class.java).notify(ID, build())

    private fun build(): Notification {
        val toggle = PendingIntent.getService(this, 1, Intent(this, VoiceOverService::class.java).setAction(ACTION_TOGGLE),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val open = PendingIntent.getActivity(this, 2, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val label = getString(if (Hub.muted) R.string.resume else R.string.pause)
        return Notification.Builder(this, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle(getString(R.string.app_name))
            .setContentText(Hub.status.ifEmpty { getString(R.string.waiting) })
            .setContentIntent(open)
            .setOngoing(true)
            .addAction(Notification.Action.Builder(null, label, toggle).build())
            .build()
    }

    companion object {
        private const val CHANNEL = "voiceover"
        private const val ID = 1
        private const val ACTION_TOGGLE = "com.tvpsoft.voiceover.TOGGLE"
        private val gate = ServiceGate()
        private var instance: VoiceOverService? = null

        fun start(context: Context) {
            if (!gate.start()) return
            try {
                context.startForegroundService(Intent(context, VoiceOverService::class.java))
            } catch (e: Exception) {
                gate.onGone()
                Log.w("VoiceOver", "cannot start service: $e")
            }
        }

        /** Never stopService before startForeground ran: the gate defers it to onStartCommand. */
        @Suppress("UNUSED_PARAMETER")
        fun stop(context: Context) {
            if (gate.stop()) instance?.stopSelf()
        }
    }
}
