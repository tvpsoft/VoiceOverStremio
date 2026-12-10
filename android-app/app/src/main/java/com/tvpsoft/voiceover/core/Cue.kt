package com.tvpsoft.voiceover.core

/** One subtitle line; times in seconds. */
data class Cue(val index: Int, val start: Double, val end: Double, val text: String)
