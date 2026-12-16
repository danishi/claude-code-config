# Lyria Prompt Reference (Lyria 4 / Lyria 3.5 / Lyria 3 Clip)

## Prompt Structure

A good music prompt combines:

1. **Genre / style**: the genre or aesthetic
2. **Mood / atmosphere**: the emotional tone
3. **Instruments / arrangement**: what plays and how it is layered
4. **Tempo / rhythm**: BPM and feel (`--bpm` writes it for you)
5. **Key**: optional (`--key "A minor"`)
6. **Vocals**: voice type and timbre, or `instrumental` (`--instrumental`)
7. **Structure**: section tags and timestamps (Lyria 4 follows them best)

The lyric language is the sung language. Describe the sound; do not name
artists or songs (those prompts are blocked).

## Model Choice by Purpose

| Purpose | Model | How to get it |
|---|---|---|
| Full song, BGM for a video, anything 45 s to 5 min | **Lyria 4** | default |
| Studio-quality WAV master | **Lyria 4** | `--wav` |
| Song built from your loop / stem / groove | **Lyria 4** | `--audio clip.wav` |
| Fix or change part of a track you already made | **Lyria 4** | `--edit-from track.json` |
| Loop, jingle, sound logo, 30 s clip | **Lyria 3 Clip** | clip words, `--duration` < 45, or `--clip` |
| Cheap prompt sketch before the real render | **Lyria 3 Clip** | `--clip`, then render with Lyria 4 |
| Music from photos or artwork | **Lyria 3.5** | `--image` (1 to 10) |

---

## Categories

### Lo-fi / Chill

```
Lo-fi hip hop, mellow {instrument}, {mood} atmosphere,
relaxed boom-bap beat, vinyl crackle, warm and cozy
```

```
Lo-fi hip hop, mellow electric piano, rainy night, relaxed beat, vinyl crackle
Chillhop, soft jazzy guitar, late-night study vibe, mellow drums, 75 BPM
Ambient lo-fi, dreamy pads, gentle rain, calm and introspective, instrumental
```

### Electronic / Synthwave / EDM

```
{subgenre}, {synth descriptors}, {tempo}, driving bass, {mood}
```

```
Synthwave, neon arpeggios, 80s drum machine, driving bass, nostalgic, 110 BPM
Future bass, lush supersaw chords, punchy drops, energetic and uplifting
Deep house, four-on-the-floor, warm sub bass, hypnotic groove, late-night club
```

### Cinematic / Orchestral

```
Epic orchestral, {instrument sections}, {dynamics}, {mood}, cinematic film score
```

```
Epic orchestral cinematic, soaring strings, powerful brass, timpani, dramatic and heroic
Tense thriller score, low pulsing strings, percussion hits, suspenseful, building tension
Emotional film score, solo piano with string section, melancholic, slow and intimate
```

### Jazz / Acoustic

```
Jazz trio, walking upright bass, brushed drums, smooth piano, late-night lounge, swing
Bossa nova, nylon guitar, soft shaker, warm and breezy, relaxed tempo
Acoustic folk, fingerpicked guitar, gentle harmonica, warm and nostalgic
```

### Jingle / Loop / Sound Logo (Lyria 3 Clip)

```
Short {genre} jingle, {instruments}, {mood}, catchy hook, loopable
```

```
Upbeat synthwave jingle, bright arpeggio, punchy drums, catchy, short loop
Corporate sound logo, clean piano motif, optimistic, 5-second sound logo
Game level loop, chiptune, energetic 8-bit melody, seamless loop
```

### Image to music (Lyria 3.5)

```
A soundtrack that matches the mood and colors of this image, {genre hint}, instrumental
```

---

## Full Song Structure (Lyria 4)

Lyria 4 writes a timestamped song plan before rendering. Giving it a plan
yourself makes the result predictable and makes later edits easy to target.

```
Indie pop, jangly guitars, warm bass, female vocals, bright and nostalgic, 118 BPM.

[0:00 - 0:10] Intro: clean guitar riff alone
[0:10 - 0:40] Verse 1: add bass and light drums, intimate vocals
[0:40 - 1:00] Chorus: full band, layered harmonies, big hook
[1:00 - 1:30] Verse 2
[1:30 - 1:50] Chorus
[1:50 - 2:10] Bridge: half-time, synth pad, vocals soft
[2:10 - 2:40] Final Chorus: key change up, gang vocals
[2:40 - 2:55] Outro: guitar riff fades out
```

With your own lyrics (`--lyrics lyrics.txt`):

```
[Verse 1]
city lights fade into the night
chasing shadows out of sight

[Chorus]
we are still alive, dreaming
holding on to the feeling

[Bridge]
slowing down, letting go
```

### Vocal descriptors

- `female vocals, warm timbre` / `male vocals, raspy and powerful`
- `soft whispered vocals` / `choir, layered harmonies` / `male rap verses`
- `instrumental` (no vocals)

---

## Audio Reference Recipes (Lyria 4, `--audio`)

The clip must be **purely instrumental** (no singing, speech or humming),
WAV or MP3, 3 s to ~5 min, one per call.

| Goal | Prompt |
|---|---|
| Style conditioning | `Write a new song inspired by the groove and sound of this clip: {genre}, {vocals}` |
| Build on a loop | `Use this guitar loop as the main riff and build a full rock song around it, male vocals` |
| Keep the timeline | `Keep this exact arrangement and timing; add drums, bass and a female vocal melody on top` |
| Extend a motif | `Develop this 15-second synth motif into a 2-minute synthwave track` |

---

## Edit Recipes (Lyria 4, `--edit-from`)

Target edits with the section names and `M:SS` times in the returned song
plan. Each turn returns a complete track. Say what must stay unchanged.

| Edit | Instruction template |
|---|---|
| Inpaint a range | `Between {M:SS} and {M:SS}, {change}. Keep everything before {M:SS} and after {M:SS} identical.` |
| Replace a section | `In the {nth} {Section}, {change}. Leave the rest of the song unchanged.` |
| Extend the end | `Extend the end of this song by {N} seconds with {what happens}.` |
| Prepend | `Prepend a {N}-second {description} intro.` |
| Insert | `Insert a {N}-second {description} between the {Section} and the {Section}.` |
| Rewrite lyrics | `Rewrite the lyrics of {Section} about {topic}; keep the melody, rhythm and timing.` |
| Translate lyrics | `Translate the {Section} into {language}, keeping the same melody, tempo and arrangement.` |
| Isolate a stem | `Isolate the {vocals / drums / bass / ...}.` |
| Remove a stem | `Remove the {instrument}; keep everything else the same.` |
| Add a stem | `Add a {instrument + role}, e.g. a cello countermelody in the Chorus.` |
| Swap a stem | `Replace the {instrument} with {instrument}, same notes and timing.` |
| Cover / genre change | `Re-arrange this as {genre}, keeping the melody and lyrics.` |

Tips:

- One stem operation per turn. Chain turns for more.
- Prefer windows of several seconds or whole sections. Very short local
  tweaks inside a dense mix are still unreliable.
- Branch: pass an earlier sidecar to `--edit-from` to try a different edit
  from the same version.

---

## Tips

- **Be specific but not contradictory**: genre + mood + instruments + tempo.
- **Sketch cheaply, render once**: try ideas with `--clip` ($0.04), then render
  the final with Lyria 4 ($0.10). Each Lyria 4 edit turn is also $0.10.
- **Tempo and key stabilize the result**: `--bpm 112 --key "A minor"`.
- **Lyrics language = sung language.** Lyric translation is documented for
  English, Spanish, French, Italian, Portuguese and Japanese.
- **Avoid named artists and songs**: describe the sound instead.
