package com.tvpsoft.voiceover

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings as SystemSettings
import android.speech.tts.TextToSpeech
import android.view.View
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.SeekBar
import android.widget.Spinner
import android.widget.Switch
import android.widget.TextView
import androidx.core.app.NotificationManagerCompat
import com.tvpsoft.voiceover.speech.voiceChoices

/** The one screen: setup (access, voice), on/off, speech rate, try the voice. */
class MainActivity : Activity() {
    private lateinit var status: TextView
    private val onStatus: (String) -> Unit = { runOnUiThread { refresh() } }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Hub.init(this)
        setContentView(R.layout.activity_main)
        status = findViewById(R.id.status)
        val settings = Hub.settings

        findViewById<Switch>(R.id.enabled).apply {
            isChecked = settings.enabled
            setOnCheckedChangeListener { _, on ->
                settings.enabled = on
                if (!on) { Hub.stop(); VoiceOverService.stop(this@MainActivity) }
            }
        }
        findViewById<Button>(R.id.grant).setOnClickListener {
            startActivity(Intent(SystemSettings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        }
        findViewById<Button>(R.id.installVoice).setOnClickListener {
            startActivity(Intent(TextToSpeech.Engine.ACTION_INSTALL_TTS_DATA))
        }
        val label = findViewById<TextView>(R.id.rateLabel)
        findViewById<SeekBar>(R.id.rate).apply {
            progress = ((settings.rate - 0.8f) / 0.05f).toInt()
            label.text = getString(R.string.rate_label, settings.rate)
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(bar: SeekBar, p: Int, fromUser: Boolean) {
                    settings.rate = 0.8f + p * 0.05f
                    label.text = getString(R.string.rate_label, settings.rate)
                }
                override fun onStartTrackingTouch(bar: SeekBar) {}
                override fun onStopTrackingTouch(bar: SeekBar) {}
            })
        }
        val voiceSpinner = findViewById<Spinner>(R.id.voice)
        fun fillVoices() {
            val choices = voiceChoices(Hub.speaker.vietnameseVoices())
            voiceSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, choices.map { it.label })
            voiceSpinner.setSelection(choices.indexOfFirst { it.name == settings.voice }.coerceAtLeast(0), false)
            voiceSpinner.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                override fun onItemSelected(parent: AdapterView<*>?, view: View?, pos: Int, id: Long) {
                    val name = choices[pos].name
                    if (name == settings.voice) return
                    settings.voice = name
                    Hub.speaker.sample(getString(R.string.sample_sentence), settings.rate)
                }
                override fun onNothingSelected(parent: AdapterView<*>?) {}
            }
        }
        fillVoices()
        // The TTS engine lists its voices only after it has started.
        voiceSpinner.postDelayed({ fillVoices() }, 1500)
        findViewById<Button>(R.id.tryVoice).setOnClickListener {
            Hub.speaker.sample(getString(R.string.sample_sentence), settings.rate)
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)
        }
    }

    override fun onResume() {
        super.onResume()
        Hub.addListener(onStatus)
        refresh()
        // The TTS engine reports its voices only after it has started.
        status.postDelayed({ refresh() }, 1500)
    }

    override fun onPause() {
        Hub.removeListener(onStatus)
        super.onPause()
    }

    private fun refresh() {
        val granted = packageName in NotificationManagerCompat.getEnabledListenerPackages(this)
        val voice = !Hub.speaker.ready || Hub.speaker.hasVietnamese()
        val show = { id: Int, on: Boolean -> findViewById<View>(id).visibility = if (on) View.VISIBLE else View.GONE }
        show(R.id.grant, !granted)
        show(R.id.grantHint, !granted)
        show(R.id.installVoice, !voice)
        status.text = when {
            !granted -> getString(R.string.grant_hint)
            !voice -> getString(R.string.no_voice)
            else -> Hub.status.ifEmpty { getString(R.string.waiting) }
        }
    }
}
