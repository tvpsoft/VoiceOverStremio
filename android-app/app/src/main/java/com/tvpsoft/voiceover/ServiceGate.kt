package com.tvpsoft.voiceover

/**
 * When the foreground service may be started and stopped. Android kills the app if a service
 * started with startForegroundService is stopped before it called startForeground, so a stop
 * that comes too early is deferred until the service is in the foreground.
 */
class ServiceGate {
    private var wanted = false
    private var starting = false
    private var foreground = false

    /** True: the caller must call startForegroundService now. */
    fun start(): Boolean {
        wanted = true
        if (starting || foreground) return false
        starting = true
        return true
    }

    /** True: the service is in the foreground and must stop itself now. */
    fun stop(): Boolean {
        wanted = false
        return foreground
    }

    /** After startForeground. True: a stop came meanwhile, stop now. */
    fun onForeground(): Boolean {
        starting = false
        foreground = true
        return !wanted
    }

    /** The service is gone (stopped, or could not start). */
    fun onGone() {
        starting = false
        foreground = false
    }
}
