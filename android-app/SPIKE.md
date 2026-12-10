# Spike results (Task 1, VoiceOver_Test emulator, Android 16, Stremio 2.3.2)

- Google TTS has vi-VN: `isLanguageAvailable(vi-VN) = 1` (LANG_COUNTRY_AVAILABLE).
- Stremio pauses its film when another app's activity comes to the front. The voice-over app
  must never bring an activity forward while the user watches: all work runs in the
  foreground service.
- Stremio's player holds audio focus through Media3's `AudioFocusManager`
  (usage MEDIA, content MOVIE). Media3 lowers its volume on `LOSS_TRANSIENT_CAN_DUCK` and
  pauses only for speech content, so a transient duck request should duck the film.
- A focus request from a plain background app is refused (`requestAudioFocus -> 0`):
  Android only grants focus to the foreground app or a foreground service. The Speaker must
  request focus from inside `VoiceOverService` (type mediaPlayback).
- Checked with the real service (Task 6/8): the request is granted from `VoiceOverService`,
  and `dumpsys audio` lists Stremio's player (uid 10214) under "ducked players" while a cue
  plays. Seeking with Stremio's seek bar publishes a new PlaybackState; the engine jumped from
  cue 509 back to cue 404.
