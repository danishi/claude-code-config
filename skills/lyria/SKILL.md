---
name: lyria
description: >
  Generate and edit music files using Google Gemini Lyria (Lyria 4 /
  Lyria 3.5 / Lyria 3 Clip). Lyria 4 is the default: songs of about 45 s to
  5 min at 48 kHz (MP3 / WAV), a timestamped song plan with lyrics,
  instrumental audio references (turn a loop or stem into a full song), and
  multi-turn editing (extend, inpaint a time range, replace or insert sections,
  rewrite or translate lyrics, isolate / remove / add / swap stems, genre
  change). Routes automatically to Lyria 3 Clip for clips, loops, jingles and
  anything under 45 s, and to Lyria 3.5 for image-to-music. Supports custom
  lyrics, duration / BPM / key / instrumental controls, and the Gemini
  Developer API (Vertex AI for Lyria 3.x).
---

# Lyria - AI Music Generation & Editing Skill

Use `scripts/generate.py` to generate or edit music with Google Gemini Lyria.
**Lyria 4 is the default.** The script routes to a Lyria 3 model only for the
things Lyria 4 cannot do.

| Model | ID | Used for | Why this model |
|---|---|---|---|
| **Lyria 4** (default) | `lyria-4` | Full songs, BGM, audio-reference songs, all editing | Best quality, ~45 s to 5 min, 48 kHz, song plan, WAV, multi-turn editing |
| **Lyria 3 Clip** | `lyria-3-clip-preview` | 30 s clips, loops, jingles, sound logos, cheap sketches | Lyria 4 cannot render under ~45 s; $0.04 vs $0.10 |
| **Lyria 3.5** | `lyria-3.5` | Image-to-music (1 to 10 images) | Lyria 4 takes no image input |

### Routing rules (automatic)

Checked in this order:

1. `--model 4|3.5|clip` / `--clip` / `--pro` → that model; otherwise the
   `LYRIA_MODEL` env var
2. `--edit-from` or `--audio` → **Lyria 4** (only Lyria 4 can do these)
3. `--image` given → **Lyria 3.5**, or **Lyria 3 Clip** when a short clip is wanted
4. **Lyria 3 Clip** when either:
   - `--duration` is under 45 (when `--duration` is given, only it decides), or
   - the prompt has short-form words (`ジングル`, `ループ`, `サウンドロゴ`,
     `着信音`, `効果音`, `クリップ`, `15秒の曲`, `jingle`, `loop`,
     `sound logo`, `ringtone`, `sfx`, `20 second track`, ...) **and** no
     long-form words (`2分`, `3 minutes`, `フル`, `一曲`, `full`, `verse`,
     `chorus`, `bridge`)
5. Anything else → **Lyria 4**

The chosen model and the matched word are printed (`-v`) and stored in the
sidecar as `routing_reason`. If a prompt is misrouted, force the model with
`--model`. Invalid combinations stop with an error before any API call (e.g.
`--image` with `--model 4`, `--audio` with `--clip`).

### What each model can do

| Capability | Lyria 4 | Lyria 3.5 | Lyria 3 Clip |
|---|---|---|---|
| Length | ~45 s to ~5 min (default up to ~3 min) | up to ~3 min | fixed ~30 s |
| Output | MP3 48 kHz 192 kbps (default) or WAV 48 kHz 16-bit | MP3 44.1 kHz | MP3 |
| Song plan + lyrics returned as text | ✅ | lyrics | lyrics |
| Image input | ❌ | ✅ up to 10 | ✅ |
| Instrumental audio reference | ✅ one clip, 3 s to ~5 min | ❌ | ❌ |
| Multi-turn editing | ✅ | ❌ single-turn | ❌ single-turn |
| Price (paid tier only, no free tier) | $0.10 per request (each edit turn counts) | $0.08 per song | $0.04 per clip |

---

## Prerequisites

### 1. Install dependencies

```bash
pip install -U google-genai
```

Lyria 4 uses the Interactions API, which needs a recent `google-genai`
(tested with 3.10).

### 2. Configure API credentials (one of the following)

#### Option A: Gemini Developer API (recommended, required for Lyria 4)

Set `GEMINI_API_KEY` (get one at https://aistudio.google.com/apikey).
Lyria has **no free tier**: the key's project needs billing enabled.

```bash
export GEMINI_API_KEY="your-api-key"
```

The script pins API version `v1beta` (recent SDKs default to `v1`, which
returns 404 for Lyria).

#### Option B: Vertex AI API

Set `GOOGLE_CLOUD_PROJECT` and optionally `GOOGLE_CLOUD_LOCATION`, with
Application Default Credentials (`gcloud auth application-default login`).

```bash
export GOOGLE_CLOUD_PROJECT="your-project-id"
export GOOGLE_CLOUD_LOCATION="us-central1"   # optional, defaults to us-central1
```

> **Priority:** If both are set, Vertex AI is used. Lyria 4 is documented only
> for the Gemini Developer API; on Vertex AI the script warns that it is
> unconfirmed. Unset `GOOGLE_CLOUD_PROJECT` to use Lyria 4 through the Gemini API.

### 3. Optional environment variables

| Variable | Default | Description |
|---|---|---|
| `LYRIA_MODEL` | _(auto)_ | Force a model (`4`, `3.5`, `clip`, or a full ID) |
| `AUDIO_OUTPUT_DIR` | `./lyria-music` | Default output directory |
| `LYRIA_NO_SSL_VERIFY` | _(unset)_ | `1` / `true` / `yes` disables SSL verification |

---

## Script: `scripts/generate.py`

### Generate a song (Lyria 4)

```bash
python scripts/generate.py "lofi hip hop, mellow electric piano, rainy night, vinyl crackle" -o track.mp3
```

### Length, tempo, key, instrumental, WAV

Lyria has no API fields for these; the script writes them into the prompt.

```bash
python scripts/generate.py "cinematic trailer, epic brass and taiko, rising tension" \
  --duration 150 --bpm 90 --key "D minor" --instrumental --wav -o trailer.wav
```

### Your own lyrics

```bash
python scripts/generate.py "J-pop ballad, female vocals, warm piano, emotional" \
  --lyrics lyrics.txt -o ballad.mp3
```

`lyrics.txt` uses section tags (`[Verse]`, `[Pre-Chorus]`, `[Chorus]`,
`[Bridge]`, `[Outro]`). The lyric language is the sung language.

### Turn an instrumental clip into a song (audio reference, Lyria 4)

```bash
python scripts/generate.py "Build a full funk song on this drum groove, slap bass, horn stabs, male vocals" \
  --audio drums.wav -o funk.mp3
```

- One WAV or MP3 clip per call, **purely instrumental**, 3 s to ~5 min.
  Singing, speech or humming is rejected (`prohibited_content`).
- Two ways to use it, chosen by the prompt:
  - **Style conditioning:** "a new song inspired by this clip" (about a
    30-second style window is used).
  - **Direct arrangement:** "keep this exact timeline and add ..." (the
    clip's timeline is kept, up to ~5 min).
- Files up to 14 MB are sent inline. Larger files go through the Files API
  (Gemini Developer API only), whose uploads expire after 48 h; edits chained
  from that turn fail after that. Trim or compress the reference (MP3 is
  fine) if you plan to keep editing.

### Edit a track (multi-turn, Lyria 4)

Every Lyria 4 run writes a sidecar `<output>.json` next to the audio, holding
the `interaction_id`, the song plan and lyrics. Pass the sidecar (or the audio
file, or the raw ID) to `--edit-from`; the prompt is the edit instruction.

```bash
# 1. Generate
python scripts/generate.py "indie pop, jangly guitars, female vocals, summer road trip" -o v1.mp3 -v
# 2. Edit (time-range inpaint)
python scripts/generate.py "Between 0:40 and 0:55, replace the synth lead with a soaring electric guitar solo; keep everything before 0:40 and after 0:55 identical" \
  --edit-from v1.json -o v2.mp3
# 3. Edit again from v2 (or branch from v1 by passing v1.json)
python scripts/generate.py "Extend the end of this song by 30 seconds with a final double chorus" \
  --edit-from v2.json -o v3.mp3
```

Edit types (all written as plain instructions; there are no edit parameters):

| Edit | Example instruction |
|---|---|
| Inpaint a time range | `Between 0:40 and 0:55, ... keep everything before and after identical` |
| Replace a section | `In the second Chorus, make the drums half-time and add strings` |
| Extend | `Extend the end of this song by 35 seconds with an outro that fades out` |
| Prepend | `Prepend a 10-second ambient intro` ("replace the intro" edits in place) |
| Insert | `Insert a 16-second percussive breakdown between the second Chorus and the Outro` |
| Rewrite lyrics | `Rewrite the lyrics of Verse 2 about leaving home; keep melody and timing` |
| Translate lyrics | `Translate the Chorus into Spanish, keeping the same melody and tempo` |
| Stems (one per call) | `Isolate the vocals` / `Remove the drums` / `Add a cello line` / `Swap the piano for a Rhodes` |
| Cover / genre change | `Turn this into a slow R&B version, keeping the melody and lyrics` |

Notes:

- Use the section names and `M:SS` times from the returned song plan (printed
  with `-v`, stored in the sidecar `text`) to target edits.
- Each edit turn returns one complete stereo track and is billed ($0.10).
  Chain turns for several stem operations.
- Interactions are stored server-side for 55 days (paid tier). Edits from
  older IDs fail.
- `--duration` / `--bpm` / `--key` / `--instrumental` are ignored while
  editing (with a warning): write the change into the instruction.
  `--lyrics` is still appended, e.g. for "use these lyrics in Verse 2".
- `--edit-from` with a `.json` / audio path that has no sidecar stops with an
  error instead of sending the path as an ID.
- Lyria 3.5 / Clip tracks cannot be edited. Regenerate them, or render the
  piece with Lyria 4.
- Lyric translation is documented for English, Spanish, French, Italian,
  Portuguese and Japanese.

### Short clip / loop / jingle (routes to Lyria 3 Clip)

```bash
python scripts/generate.py "upbeat synthwave jingle, bright arpeggio, punchy drums" -o jingle.mp3
python scripts/generate.py "chiptune level BGM" --duration 30 -o level.mp3
```

### Image to music (routes to Lyria 3.5)

```bash
python scripts/generate.py "a soundtrack that matches the mood of these photos" \
  --image beach.jpg --image sunset.jpg -o beach.mp3
```

### Other options

```bash
python scripts/generate.py "jazz trio, walking bass" --json -o jazz.mp3      # JSON result
python scripts/generate.py "ambient pad" --no-ssl-verify -o ambient.mp3      # corporate proxy
python scripts/generate.py "pop song" --model 3.5 -o cheaper.mp3            # force a model
```

### Full options

```
usage: generate.py [-h] [-o OUTPUT] [--model MODEL | --clip | --pro]
                   [--audio AUDIO] [--image PATH] [--edit-from ID|JSON]
                   [--lyrics FILE] [--duration SEC] [--bpm BPM] [--key KEY]
                   [--instrumental] [--wav] [--no-sidecar] [--json] [-v]
                   [--timeout SEC] [--no-ssl-verify]
                   prompt

  prompt               Music description, or the edit instruction with --edit-from
  -o, --output PATH    Output path (.wav requests WAV; a mismatched extension is corrected)

model selection (default: automatic, Lyria 4 first):
  --model MODEL        Force a model: 4 | 3.5 | clip | full model ID
  --clip               Force Lyria 3 Clip
  --pro                Force Lyria 4 (kept for compatibility)

inputs:
  --audio AUDIO        Instrumental audio reference, WAV/MP3 (Lyria 4)
  --image PATH         Image prompt, repeatable up to 10 (Lyria 3.5 / Clip)
  --edit-from ID|JSON  Edit a previous Lyria 4 track: sidecar .json, audio file, or interaction ID
  --lyrics FILE        Text file with your own lyrics

prompt controls (written into the prompt):
  --duration SEC       Target length in seconds (<45 routes to Clip)
  --bpm BPM            Tempo
  --key KEY            Musical key, e.g. "A minor"
  --instrumental       No vocals

output:
  --wav                WAV output, 48 kHz 16-bit (Lyria 4 only)
  --no-sidecar         Do not write the <output>.json sidecar
  --json               Print the result as JSON
  -v, --verbose        Show progress and the song plan
  --timeout SEC        Client timeout in seconds (default 600)
  --no-ssl-verify      Disable SSL certificate verification
```

---

## Output

- The audio file and, unless `--no-sidecar`, a sidecar `<output>.json`.
  `-o x.wav` requests WAV (Lyria 4). If the returned format still differs from
  the `-o` extension (e.g. Lyria 3 returns MP3), the extension is corrected
  with a warning, so the file name always matches its contents.

```json
{
  "path": "v1.mp3",
  "text": "[0:00 - 0:12] Intro ... [Verse 1] ... lyrics ...",
  "metadata": {
    "model": "lyria-4",
    "routing_reason": "default (full songs, best quality)",
    "prompt": "...",
    "mime_type": "audio/mpeg",
    "interaction_id": "…",
    "parent_interaction_id": null,
    "root_interaction_id": "…"
  }
}
```

- Generation can take a few minutes; the client timeout defaults to 600 s.
  Lyria 4 does not stream audio incrementally. Automatic SDK retries are
  turned off, because a retried request can be billed twice.
- On failure, `--json` still returns the `interaction_id` and any text the
  model sent, to help with debugging.
- Results are not deterministic (no seed). Every track carries an inaudible
  SynthID watermark; Lyria 4 files also carry C2PA provenance metadata. Keep
  it when distributing.

---

## Prompting Tips

Combine: **genre / style**, **mood**, **instruments / arrangement**,
**tempo / feel**, **vocals** (or `instrumental`), and for Lyria 4 a
**structure** with timestamps:

```
[0:00 - 0:10] Intro: soft lo-fi beat with vinyl crackle
[0:10 - 0:40] Verse: mellow Rhodes chords, female vocals, intimate
[0:40 - 1:05] Chorus: full drums, warm bass, layered harmonies
```

- Describe the sound, not an artist or a song. Prompts naming certain artists
  or songs are blocked.
- Write lyrics in the language you want sung.
- Lyria 4 still struggles with tiny local tweaks inside a dense mix,
  fine mixing changes and complex time-signature shifts. Give it wider
  windows and broader instructions.

See `references/prompts.md` for genre templates, edit recipes and model-choice
examples.

---

## Limitations

- Lyria 4: no images, no system instructions, no seed / temperature /
  negative prompt, one audio reference per call, instrumental uploads only
  (no vocal uploads on the API).
- Lyria 3.5 / 3 Clip: single-turn; no audio reference.
- No free tier for any Lyria model. Lyria 4 Tier 1 limits: 150 RPM, 500 RPD.
- `lyria-realtime-exp` (Live Music API) was shut down on 2026-12-15 and is not
  supported.

---

## Error Handling

| Error | Solution |
|---|---|
| `google-genai package not installed` / no `interactions` attribute | `pip install -U google-genai` |
| `No API credentials found` | Set `GEMINI_API_KEY` or `GOOGLE_CLOUD_PROJECT` |
| `Blocked (prohibited_content)` | The audio reference has vocals / speech / humming, or the prompt asks for a real voice. Use a purely instrumental clip |
| `Blocked (recitation)` | Too close to existing music or lyrics. Rephrase, use original lyrics |
| `Content blocked by safety filters` | Rephrase; avoid artist and song names |
| `rate / spend limit` (429) | Wait and retry; check billing (no free tier) |
| `Model not found` (404) | Lyria needs `v1beta` (the script sets it); Lyria 4 may be unavailable on Vertex AI |
| `has no interaction_id` | `--edit-from` points at a Lyria 3.x track; only Lyria 4 tracks can be edited |
| `Lyria 4 takes no image input` | Drop `--image`, or use `--model 3.5` / `--clip` |
| `SSL: CERTIFICATE_VERIFY_FAILED` | `--no-ssl-verify` or `LYRIA_NO_SSL_VERIFY=1` |
