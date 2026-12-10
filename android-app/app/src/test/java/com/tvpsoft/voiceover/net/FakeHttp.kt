package com.tvpsoft.voiceover.net

/** Http backed by a map of exact URLs; records what was asked. */
class FakeHttp(private val pages: Map<String, String>) : Http {
    val asked = mutableListOf<String>()
    override fun get(url: String): String? { asked.add(url); return pages[url] }
}

fun fixture(name: String): String =
    FakeHttp::class.java.classLoader!!.getResource(name)!!.readText()
