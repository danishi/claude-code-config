#!/usr/bin/env python3
"""
Lyria - AI Music Generation using Google Gemini (Lyria 4 / Lyria 3.5 / Lyria 3 Clip).

Lyria 4 is the default. The script routes to a Lyria 3 model only where that
model does something Lyria 4 cannot:

  - Lyria 4      (lyria-4)              : default. Songs of ~45 s to ~5 min,
                                          48 kHz MP3/WAV, song plan + lyrics,
                                          instrumental audio reference, and
                                          multi-turn editing (extend, inpaint,
                                          insert, lyrics edit, stems, ...).
  - Lyria 3 Clip (lyria-3-clip-preview) : 30-second clips, loops, jingles,
                                          sound logos, cheap sketches
                                          (Lyria 4 cannot go below ~45 s).
  - Lyria 3.5    (lyria-3.5)            : image-to-music (up to 10 images;
                                          Lyria 4 takes no image input).

Lyria 4 runs on the Interactions API (client.interactions.create), which keeps
each turn server-side so later edits can chain from it with
previous_interaction_id. Lyria 3.x runs on generateContent (single-turn).

Usage:
    python generate.py "lofi hip hop, mellow piano, rainy night" -o track.mp3
    python generate.py "upbeat synthwave jingle, 80s" --clip -o jingle.mp3
    python generate.py "dreamy soundtrack for this photo" --image photo.jpg
    python generate.py "funk song built on this groove" --audio loop.wav
    python generate.py "Extend the end by 30 seconds" --edit-from track.json

Environment Variables:
    Gemini Developer API:
        GEMINI_API_KEY - API key from https://aistudio.google.com/apikey

    Vertex AI API:
        GOOGLE_CLOUD_PROJECT  - GCP project ID
        GOOGLE_CLOUD_LOCATION - GCP region (default: us-central1)

    Common:
        LYRIA_MODEL         - Force a specific model ID (overrides routing)
        AUDIO_OUTPUT_DIR    - Default output directory (default: ./lyria-music)
        LYRIA_NO_SSL_VERIFY - 1/true/yes to disable SSL verification
"""

import argparse
import base64
import json
import mimetypes
import os
import re
import ssl
import sys
import warnings
from datetime import datetime
from pathlib import Path

try:
    from google import genai
    from google.genai import types
except ImportError:
    print("Error: google-genai package not installed.", file=sys.stderr)
    print("Install with: pip install -U google-genai", file=sys.stderr)
    sys.exit(1)

MODEL_4 = "lyria-4"
MODEL_35 = "lyria-3.5"
MODEL_CLIP = "lyria-3-clip-preview"

MODEL_ALIASES = {
    "4": MODEL_4,
    "lyria-4": MODEL_4,
    "3.5": MODEL_35,
    "lyria-3.5": MODEL_35,
    "clip": MODEL_CLIP,
    "lyria-3-clip-preview": MODEL_CLIP,
}

# Lyria 4 renders ~45 s to ~5 min; anything shorter goes to the 30 s Clip model.
LYRIA4_MIN_SECONDS = 45
LYRIA4_MAX_SECONDS = 300
MAX_IMAGES = 10
# Audio references above this size go through the Files API instead of inline
# data (Files API URIs expire after 48 h, which breaks later edit chains).
# Base64 inflates inline data by 4/3, so stay well under a ~20 MB request.
INLINE_AUDIO_LIMIT_BYTES = 14 * 1024 * 1024
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}

# Short-form intent -> Lyria 3 Clip. Deliberately narrow: a false hit turns a
# full song into a 30 s clip. ASCII terms match on word boundaries; Japanese
# terms are written as regexes with guards ("グループ" is not "ループ").
_CLIP_PATTERNS = [
    r"ジングル", r"サウンドロゴ", r"着信音", r"効果音", r"スニペット", r"短尺",
    r"クリップ", r"(?<!グ)ループ",
    r"\bjingles?\b", r"\bsound[- ]logos?\b", r"\bringtones?\b", r"\bstingers?\b",
    r"\bsfx\b", r"\bsound effects?\b", r"\bsnippets?\b", r"\bloopable\b",
    r"\b(?:seamless|short|game|bgm) loops?\b", r"\bloops?\b",
    r"\bshort clips?\b", r"\bmusic clips?\b",
    # "15秒の曲", "30秒のジングル" (not "2分30秒" / "130秒")
    r"(?<![\d分.])(?:[1-9]|[1-3]\d|4[0-4])\s*秒(?:の|で|くらい|程度|ほど)?\s*"
    r"(?:曲|BGM|ＢＧＭ|音楽|楽曲|トラック|クリップ|ループ|ジングル|尺)",
    # "15-second jingle", "30 second track"
    r"\b(?:[1-9]|[1-3]\d|4[0-4])[- ]?(?:seconds?|secs?|s)\b(?:[- ]long)?\s+"
    r"(?:clip|loop|jingle|track|song|bgm|music|piece|sting|stinger|intro music)",
]
_CLIP_RE = re.compile("|".join(_CLIP_PATTERNS), re.IGNORECASE)

# Long-form intent wins over clip words ("loop-based house track, 4 minutes").
_LONG_PATTERNS = [
    r"\d+(?:\.\d+)?\s*分", r"\b\d+(?:\.\d+)?[- ]?(?:minutes?|mins?)\b",
    r"フル", r"長尺", r"一曲", r"1曲", r"\bfull\b", r"\bcomplete song\b",
    r"\bverses?\b", r"\bchorus\b", r"\bbridge\b",
]
_LONG_RE = re.compile("|".join(_LONG_PATTERNS), re.IGNORECASE)

_ssl_verification_disabled = False


# --------------------------------------------------------------------------- #
# Client
# --------------------------------------------------------------------------- #
def disable_ssl_verification() -> None:
    """Disable SSL certificate verification globally (corporate proxies etc.)."""
    global _ssl_verification_disabled
    if _ssl_verification_disabled:
        return

    ssl._create_default_https_context = ssl._create_unverified_context
    warnings.filterwarnings("ignore", message=".*certificate verify failed.*")
    warnings.filterwarnings("ignore", message=".*Unverified HTTPS.*")

    try:
        import urllib3

        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    except ImportError:
        pass

    # google-genai uses httpx internally: default new clients to verify=False.
    try:
        import httpx

        _original_client_init = httpx.Client.__init__

        def _patched_client_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            kwargs.setdefault("verify", False)
            _original_client_init(self, *args, **kwargs)

        httpx.Client.__init__ = _patched_client_init  # type: ignore[method-assign]

        _original_async_init = httpx.AsyncClient.__init__

        def _patched_async_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            kwargs.setdefault("verify", False)
            _original_async_init(self, *args, **kwargs)

        httpx.AsyncClient.__init__ = _patched_async_init  # type: ignore[method-assign]
    except ImportError:
        pass

    _ssl_verification_disabled = True


def create_client(no_ssl_verify: bool = False, timeout_s: int = 600) -> tuple[genai.Client, str]:
    """Create a GenAI client. Returns (client, platform).

    Priority:
        1. Vertex AI (if GOOGLE_CLOUD_PROJECT is set)
        2. Gemini Developer API (if GEMINI_API_KEY is set)

    Lyria models need the v1beta API on the Gemini Developer API (recent SDKs
    default to v1, which returns 404 for Lyria). Generation can take minutes,
    so the client timeout is generous.
    """
    if no_ssl_verify or os.environ.get("LYRIA_NO_SSL_VERIFY", "").lower() in (
        "1",
        "true",
        "yes",
    ):
        disable_ssl_verification()

    project = os.environ.get("GOOGLE_CLOUD_PROJECT")
    location = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1")
    api_key = os.environ.get("GEMINI_API_KEY")
    timeout_ms = int(timeout_s * 1000)  # HttpOptions.timeout is in milliseconds
    # No automatic retries: a retried request after a timeout can be billed
    # twice ($0.10 per Lyria 4 request) and multiplies the wait.
    no_retry = types.HttpRetryOptions(attempts=1)

    if project:
        return (
            genai.Client(
                vertexai=True,
                project=project,
                location=location,
                http_options=types.HttpOptions(timeout=timeout_ms, retry_options=no_retry),
            ),
            "vertex",
        )

    if api_key:
        return (
            genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    api_version="v1beta", timeout=timeout_ms, retry_options=no_retry
                ),
            ),
            "gemini",
        )

    print(
        "Error: No API credentials found.\n"
        "Set one of:\n"
        "  GEMINI_API_KEY           - for Gemini Developer API\n"
        "  GOOGLE_CLOUD_PROJECT     - for Vertex AI API\n",
        file=sys.stderr,
    )
    sys.exit(1)


# --------------------------------------------------------------------------- #
# Routing
# --------------------------------------------------------------------------- #
def resolve_model_name(name: str) -> str:
    return MODEL_ALIASES.get(name.strip().lower(), name.strip())


def select_model(
    prompt: str,
    forced: str | None = None,
    images: list[str] | None = None,
    audio: str | None = None,
    edit_from: str | None = None,
    duration: float | None = None,
) -> tuple[str, str]:
    """Pick the model. Returns (model_id, reason).

    Lyria 4 is the default. A Lyria 3 model is chosen only for what Lyria 4
    cannot do:
      - images given              -> Lyria 3.5 (Lyria 3 Clip if a short clip
                                     is requested); Lyria 4 has no image input
      - duration < 45 s, or clip / loop / jingle words without long-form
        words (minutes, full, verse, ...) -> Lyria 3 Clip
    Audio references and edits always need Lyria 4.
    --model / --clip / --pro, then LYRIA_MODEL (env), override the routing.
    """
    # Explicit CLI choice beats the environment default.
    if forced:
        return resolve_model_name(forced), "forced by option"
    override = os.environ.get("LYRIA_MODEL")
    if override:
        return resolve_model_name(override), "LYRIA_MODEL environment variable"

    if edit_from:
        return MODEL_4, "multi-turn editing is Lyria 4 only"
    if audio:
        return MODEL_4, "audio reference input is Lyria 4 only"

    clip_why: str | None = None
    if duration is not None:
        if duration < LYRIA4_MIN_SECONDS:
            clip_why = f"--duration {duration:g} s"
    else:
        hit = _CLIP_RE.search(prompt)
        if hit and not _LONG_RE.search(prompt):
            clip_why = f'prompt mentions "{hit.group(0).strip()}"'

    if images:
        if clip_why:
            return MODEL_CLIP, f"image input + short clip, {clip_why} (Lyria 4 has no image input)"
        return MODEL_35, "image-to-music (Lyria 4 has no image input)"
    if clip_why:
        return MODEL_CLIP, f"short clip / loop / jingle: {clip_why} (Lyria 4 renders 45 s minimum)"
    return MODEL_4, "default (full songs, best quality)"


def validate_combination(
    model: str,
    images: list[str],
    audio: str | None,
    edit_from: str | None,
    wav: bool,
    duration: float | None,
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for the chosen model and inputs."""
    errors: list[str] = []
    warns: list[str] = []
    is4 = model == MODEL_4

    if (audio or edit_from) and not is4:
        errors.append(
            f"--audio / --edit-from need Lyria 4, but the model is {model}."
        )
    if images and is4:
        errors.append("Lyria 4 takes no image input. Drop --image or use --model 3.5 / clip.")
    if len(images) > MAX_IMAGES:
        errors.append(f"At most {MAX_IMAGES} images are supported (got {len(images)}).")
    if wav and not is4:
        warns.append(f"WAV output is supported here only for Lyria 4; {model} returns MP3.")
    if duration is not None:
        if is4 and duration < LYRIA4_MIN_SECONDS:
            warns.append(f"Lyria 4 renders about {LYRIA4_MIN_SECONDS} s minimum; the track will be longer.")
        if is4 and duration > LYRIA4_MAX_SECONDS:
            warns.append(f"Lyria 4 renders about {LYRIA4_MAX_SECONDS} s maximum; the track will be shorter.")
        if model == MODEL_CLIP and duration > 30:
            warns.append("Lyria 3 Clip always returns ~30-second clips.")
        if model == MODEL_35 and duration > 180:
            warns.append("Lyria 3.5 renders up to ~3 minutes.")
    return errors, warns


# --------------------------------------------------------------------------- #
# Prompt helpers
# --------------------------------------------------------------------------- #
def build_prompt(
    prompt: str,
    duration: float | None = None,
    bpm: float | None = None,
    key: str | None = None,
    instrumental: bool = False,
    lyrics: str | None = None,
) -> str:
    """Append prompt-only controls. Lyria has no API fields for duration,
    tempo, key or instrumental mode: they are written into the prompt."""
    extras: list[str] = []
    if duration is not None:
        extras.append(f"Create a track about {int(round(duration))} seconds long.")
    if bpm is not None:
        extras.append(f"Tempo: {bpm:g} BPM.")
    if key:
        extras.append(f"Key: {key}.")
    if instrumental:
        extras.append("Instrumental only, no vocals.")

    text = prompt.strip()
    if extras:
        text = f"{text}\n\n" + " ".join(extras) if text else " ".join(extras)
    if lyrics:
        text = f"{text}\n\nLyrics:\n{lyrics.strip()}"
    return text


def guess_mime(path: str, default: str) -> str:
    mime, _ = mimetypes.guess_type(path)
    if mime == "audio/x-wav" or mime == "audio/wave":
        return "audio/wav"
    return mime or default


def load_edit_parent(edit_from: str) -> tuple[str, dict | None]:
    """Accept an interaction ID or a sidecar .json written by this script."""
    path = Path(edit_from)
    looks_like_path = (
        path.suffix.lower() in AUDIO_EXTS | {".json"} or os.sep in edit_from
    )
    if path.suffix.lower() != ".json" and path.with_suffix(".json").is_file():
        # The audio file itself was passed: read its sidecar.
        path = path.with_suffix(".json")
    if path.suffix.lower() == ".json" and path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        meta = data.get("metadata", data)
        interaction_id = meta.get("interaction_id")
        if not interaction_id:
            raise ValueError(f"{path} has no interaction_id (only Lyria 4 tracks can be edited).")
        return interaction_id, meta
    if looks_like_path:
        raise ValueError(
            f"--edit-from {edit_from}: no sidecar JSON found. Pass the .json written "
            "next to a Lyria 4 track (not created with --no-sidecar) or its interaction ID."
        )
    return edit_from, None


# --------------------------------------------------------------------------- #
# Output helpers
# --------------------------------------------------------------------------- #
def ext_for_mime(mime_type: str | None) -> str:
    if not mime_type:
        return ".mp3"
    mime = mime_type.lower()
    if "wav" in mime or "wave" in mime:
        return ".wav"
    if "mpeg" in mime or "mp3" in mime:
        return ".mp3"
    return mimetypes.guess_extension(mime) or ".mp3"


def resolve_output_path(output_path: str | None, ext: str) -> str:
    if output_path is None:
        output_dir = os.environ.get("AUDIO_OUTPUT_DIR", "./lyria-music")
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return str(Path(output_dir) / f"lyria_{ts}{ext}")
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    return str(output_path)


def friendly_error(msg: str) -> str:
    low = msg.lower()
    if "prohibited_content" in low:
        return (
            "Blocked (prohibited_content). Audio references must be purely "
            "instrumental (no singing, speech or humming), and prompts must not "
            f"ask for real artists' voices. Details: {msg}"
        )
    if "recitation" in low:
        return f"Blocked (recitation): too close to existing content. Rephrase or use original lyrics. Details: {msg}"
    if "safety" in low or "blocklist" in low or "content_blocked" in low:
        return f"Content blocked by safety filters. Rephrase the prompt (avoid artist / song names). Details: {msg}"
    if "429" in low or "resource_exhausted" in low or "quota" in low or "rate limit" in low:
        return f"API rate / spend limit reached. Wait and retry. Lyria has no free tier: a paid key is required. Details: {msg}"
    if "404" in low and "lyria" in low:
        return f"Model not found. Lyria needs API version v1beta (and lyria-4 may not be available on this platform). Details: {msg}"
    return msg


def _block_dict(block) -> dict:
    if isinstance(block, dict):
        return block
    if hasattr(block, "model_dump"):
        return block.model_dump(exclude_none=True)
    return dict(getattr(block, "__dict__", {}))


# --------------------------------------------------------------------------- #
# Lyria 4 (Interactions API)
# --------------------------------------------------------------------------- #
def run_lyria4(
    client: genai.Client,
    platform: str,
    prompt: str,
    audio: str | None,
    previous_id: str | None,
    wav: bool,
    verbose: bool,
) -> dict:
    blocks: list[dict] = []
    if prompt:
        blocks.append({"type": "text", "text": prompt})

    if audio:
        audio_path = Path(audio)
        mime = guess_mime(audio, "audio/wav")
        if mime not in ("audio/wav", "audio/mpeg", "audio/mp3"):
            raise ValueError(f"Audio reference must be WAV or MP3 (got {mime}).")
        size = audio_path.stat().st_size
        if size <= INLINE_AUDIO_LIMIT_BYTES:
            blocks.append({
                "type": "audio",
                "mime_type": mime,
                "data": base64.b64encode(audio_path.read_bytes()).decode("ascii"),
            })
        else:
            if platform == "vertex":
                raise ValueError(
                    f"Audio reference is {size / 1e6:.1f} MB; above "
                    f"{INLINE_AUDIO_LIMIT_BYTES // (1024 * 1024)} MB it needs the Files API, "
                    "which is Gemini Developer API only. Trim or compress it (e.g. to MP3)."
                )
            if verbose:
                print("Audio reference is large: uploading via the Files API "
                      "(the file expires after 48 h; edits chained from this "
                      "turn will fail after that).", file=sys.stderr)
            uploaded = client.files.upload(file=str(audio_path))
            blocks.append({"type": "audio", "uri": uploaded.uri, "mime_type": uploaded.mime_type or mime})

    kwargs: dict = {"model": MODEL_4, "input": blocks}
    if previous_id:
        kwargs["previous_interaction_id"] = previous_id
    if wav:
        kwargs["response_format"] = {"type": "audio", "mime_type": "audio/wav"}

    interaction = client.interactions.create(**kwargs)

    status = str(getattr(interaction, "status", "") or "")
    interaction_id = getattr(interaction, "id", None)
    output_audio = getattr(interaction, "output_audio", None)
    data = getattr(output_audio, "data", None) if output_audio is not None else None
    text = getattr(interaction, "output_text", None) or None

    if not data:
        # Fail only when no audio came back; diagnostics alone are not fatal.
        errors = getattr(interaction, "errors", None) or []
        detail = "; ".join(
            f"{_block_dict(e).get('code', '')}: {_block_dict(e).get('message', '')}" for e in errors
        )
        msg = f"No audio returned (status={status or 'unknown'}, interaction_id={interaction_id})"
        if detail:
            msg += f": {detail}"
        elif text:
            msg += f": {text}"
        return {"audio": None, "mime_type": None, "text": text,
                "interaction_id": interaction_id, "error": friendly_error(msg)}

    audio_bytes = base64.b64decode(data) if isinstance(data, str) else bytes(data)
    mime_type = getattr(output_audio, "mime_type", None) or ("audio/wav" if wav else "audio/mpeg")
    return {
        "audio": audio_bytes,
        "mime_type": str(mime_type),
        "text": text,
        "interaction_id": interaction_id,
    }


# --------------------------------------------------------------------------- #
# Lyria 3.5 / Lyria 3 Clip (generateContent, single-turn)
# --------------------------------------------------------------------------- #
def run_lyria3(
    client: genai.Client,
    model: str,
    prompt: str,
    images: list[str],
) -> dict:
    parts: list = []
    for img in images:
        parts.append(types.Part.from_bytes(data=Path(img).read_bytes(), mime_type=guess_mime(img, "image/png")))
    parts.append(types.Part.from_text(text=prompt))

    response = client.models.generate_content(
        model=model,
        contents=[types.Content(role="user", parts=parts)],
        config=types.GenerateContentConfig(response_modalities=["AUDIO", "TEXT"]),
    )

    feedback = getattr(response, "prompt_feedback", None)
    block_reason = getattr(feedback, "block_reason", None) if feedback else None

    audio_chunks: list[bytes] = []
    mime_type: str | None = None
    text: str | None = None
    for part in response.parts or []:
        if part.inline_data is not None and part.inline_data.data:
            audio_chunks.append(part.inline_data.data)
            mime_type = mime_type or part.inline_data.mime_type
        elif part.text:
            text = (text or "") + part.text

    if not audio_chunks:
        reasons = [str(block_reason)] if block_reason else []
        for cand in getattr(response, "candidates", None) or []:
            fr = getattr(cand, "finish_reason", None)
            if fr and "STOP" not in str(fr).upper():
                reasons.append(str(fr))
        if reasons:
            raise RuntimeError(", ".join(reasons))
    return {
        "audio": b"".join(audio_chunks) if audio_chunks else None,
        "mime_type": mime_type,
        "text": text,
        "interaction_id": None,
    }


# --------------------------------------------------------------------------- #
# Main entry
# --------------------------------------------------------------------------- #
def generate_music(
    prompt: str,
    output_path: str | None = None,
    model: str | None = None,
    images: list[str] | None = None,
    audio: str | None = None,
    edit_from: str | None = None,
    duration: float | None = None,
    bpm: float | None = None,
    key: str | None = None,
    instrumental: bool = False,
    lyrics: str | None = None,
    wav: bool = False,
    verbose: bool = False,
    no_ssl_verify: bool = False,
    timeout_s: int = 600,
    write_sidecar: bool = True,
) -> dict:
    """Generate or edit music with Lyria.

    Returns a dict with keys: success, path, text (song plan / lyrics),
    error, metadata (model, interaction_id, ...), sidecar.
    """
    images = images or []

    # "-o song.wav" means WAV: request it instead of writing MP3 into a .wav.
    if output_path and Path(output_path).suffix.lower() == ".wav":
        wav = True

    if edit_from and any(v is not None for v in (duration, bpm, key)) or (edit_from and instrumental):
        print("Warning: --duration / --bpm / --key / --instrumental are ignored when "
              "editing; write the change into the edit instruction instead.", file=sys.stderr)
        duration = bpm = key = None
        instrumental = False

    def fail(msg: str, model_id: str | None = None) -> dict:
        return {"success": False, "error": msg, "path": None, "text": None,
                "sidecar": None, "metadata": {"model": model_id} if model_id else None}

    for p in images + ([audio] if audio else []):
        if not Path(p).is_file():
            return fail(f"File not found: {p}")

    previous_id: str | None = None
    parent_meta: dict | None = None
    if edit_from:
        try:
            previous_id, parent_meta = load_edit_parent(edit_from)
        except (ValueError, OSError, UnicodeDecodeError) as e:
            return fail(f"Cannot read --edit-from: {e}")

    model_id, reason = select_model(
        prompt=prompt, forced=model, images=images, audio=audio,
        edit_from=edit_from, duration=duration,
    )
    errors, warns = validate_combination(model_id, images, audio, edit_from, wav, duration)
    if model_id not in (MODEL_4, MODEL_35, MODEL_CLIP):
        warns.append(f"Unknown model '{model_id}'; known: 4, 3.5, clip. Sending it to generateContent as-is.")
    if errors:
        return fail(" ".join(errors), model_id)
    for w in warns:
        print(f"Warning: {w}", file=sys.stderr)

    full_prompt = build_prompt(prompt, duration, bpm, key, instrumental, lyrics)

    client, platform = create_client(no_ssl_verify=no_ssl_verify, timeout_s=timeout_s)
    if model_id == MODEL_4 and platform == "vertex":
        print("Warning: Lyria 4 is documented for the Gemini Developer API; "
              "Vertex AI availability is unconfirmed.", file=sys.stderr)

    if verbose:
        print(f"Model: {model_id} ({reason})")
        if previous_id:
            print(f"Editing from interaction: {previous_id}")
        print(f"Prompt: {full_prompt}")
        print("Generating music (this can take a few minutes)...")

    try:
        if model_id == MODEL_4:
            result = run_lyria4(client, platform, full_prompt, audio, previous_id, wav, verbose)
        else:
            result = run_lyria3(client, model_id, full_prompt, images)
    except Exception as e:  # noqa: BLE001 - surface API errors to the caller
        return fail(friendly_error(str(e)), model_id)

    if not result["audio"]:
        res = fail(
            result.get("error") or result["text"]
            or "No audio returned. The prompt may have been blocked; make it more concrete.",
            model_id,
        )
        if res["metadata"] is not None:
            res["metadata"]["interaction_id"] = result.get("interaction_id")
        res["text"] = result["text"]
        return res

    ext = ext_for_mime(result["mime_type"])
    if output_path and Path(output_path).suffix.lower() != ext:
        fixed = str(Path(output_path).with_suffix(ext))
        print(f"Warning: the model returned {result['mime_type']}; saving as {fixed} "
              f"instead of {output_path}.", file=sys.stderr)
        output_path = fixed
    out = resolve_output_path(output_path, ext)
    with open(out, "wb") as f:
        f.write(result["audio"])

    metadata = {
        "model": model_id,
        "routing_reason": reason,
        "prompt": full_prompt,
        "mime_type": result["mime_type"],
        "interaction_id": result["interaction_id"],
        "parent_interaction_id": previous_id,
        "audio_reference": audio,
        "images": images or None,
        "timestamp": datetime.now().isoformat(),
    }
    if parent_meta and parent_meta.get("root_interaction_id"):
        metadata["root_interaction_id"] = parent_meta["root_interaction_id"]
    elif previous_id:
        metadata["root_interaction_id"] = previous_id
    elif result["interaction_id"]:
        metadata["root_interaction_id"] = result["interaction_id"]

    sidecar = None
    if write_sidecar:
        sidecar = str(Path(out).with_suffix(".json"))
        Path(sidecar).write_text(
            json.dumps({"path": out, "text": result["text"], "metadata": metadata},
                       ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    if verbose:
        print(f"Saved: {out}")
        if sidecar:
            print(f"Sidecar: {sidecar}")
        if result["text"]:
            print("--- Song plan / lyrics ---")
            print(result["text"])

    return {
        "success": True,
        "path": out,
        "text": result["text"],
        "error": None,
        "sidecar": sidecar,
        "metadata": metadata,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Generate or edit music with Lyria. Lyria 4 by default; routes to "
            "Lyria 3 Clip for <45 s clips / loops / jingles and to Lyria 3.5 "
            "for image-to-music."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
  %(prog)s "lofi hip hop, mellow piano, rainy night" -o track.mp3
  %(prog)s "cinematic trailer, epic brass" --duration 150 --instrumental --wav -o trailer.wav
  %(prog)s "upbeat synthwave jingle, 80s" --clip -o jingle.mp3
  %(prog)s "soundtrack for this photo" --image beach.jpg -o beach.mp3
  %(prog)s "turn this groove into a funk song" --audio drums.wav -o funk.mp3
  %(prog)s "Extend the end by 30 seconds with a big final chorus" --edit-from track.json -o track_v2.mp3
  %(prog)s "Remove the vocals, keep everything else" --edit-from track_v2.json -o inst.mp3
""",
    )

    parser.add_argument("prompt", help="Music description, or the edit instruction with --edit-from")
    parser.add_argument("-o", "--output",
                        help="Output file path (.wav requests WAV; a mismatched extension is corrected)")

    sel = parser.add_argument_group("model selection (default: automatic, Lyria 4 first)")
    mx = sel.add_mutually_exclusive_group()
    mx.add_argument("--model", help="Force a model: 4 | 3.5 | clip | full model ID")
    mx.add_argument("--clip", action="store_true", help="Force Lyria 3 Clip (30 s clips, loops, jingles)")
    mx.add_argument("--pro", action="store_true", help="Force Lyria 4 (full songs). Kept for compatibility")

    inp = parser.add_argument_group("inputs")
    inp.add_argument("--audio", help="Instrumental audio reference, WAV/MP3, 3 s to ~5 min (Lyria 4)")
    inp.add_argument("--image", action="append", default=[], metavar="PATH",
                     help="Image prompt, repeatable up to 10 (Lyria 3.5 / Clip)")
    inp.add_argument("--edit-from", metavar="ID|JSON",
                     help="Edit a previous Lyria 4 track: its sidecar .json, audio file, or interaction ID")
    inp.add_argument("--lyrics", metavar="FILE", help="Text file with your own lyrics ([Verse] / [Chorus] tags)")

    ctl = parser.add_argument_group("prompt controls (written into the prompt)")
    ctl.add_argument("--duration", type=float, metavar="SEC", help="Target length in seconds (<45 routes to Clip)")
    ctl.add_argument("--bpm", type=float, help="Tempo in BPM")
    ctl.add_argument("--key", help='Musical key, e.g. "A minor"')
    ctl.add_argument("--instrumental", action="store_true", help="No vocals")

    out = parser.add_argument_group("output")
    out.add_argument("--wav", action="store_true", help="WAV output, 48 kHz 16-bit (Lyria 4 only)")
    out.add_argument("--no-sidecar", action="store_true", help="Do not write the <output>.json sidecar")
    out.add_argument("--json", action="store_true", dest="json_output", help="Print the result as JSON")
    out.add_argument("-v", "--verbose", action="store_true", help="Show progress and the song plan")
    out.add_argument("--timeout", type=int, default=600, metavar="SEC", help="Client timeout (default 600)")
    out.add_argument("--no-ssl-verify", action="store_true", help="Disable SSL certificate verification")

    args = parser.parse_args()

    forced = args.model or ("clip" if args.clip else None) or ("4" if args.pro else None)

    lyrics = None
    if args.lyrics:
        try:
            lyrics = Path(args.lyrics).read_text(encoding="utf-8")
        except OSError as e:
            print(f"Error: cannot read lyrics file: {e}", file=sys.stderr)
            sys.exit(2)

    result = generate_music(
        prompt=args.prompt,
        output_path=args.output,
        model=forced,
        images=args.image,
        audio=args.audio,
        edit_from=args.edit_from,
        duration=args.duration,
        bpm=args.bpm,
        key=args.key,
        instrumental=args.instrumental,
        lyrics=lyrics,
        wav=args.wav,
        verbose=args.verbose or (args.output is None and not args.json_output),
        no_ssl_verify=args.no_ssl_verify,
        timeout_s=args.timeout,
        write_sidecar=not args.no_sidecar,
    )

    if args.json_output:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif result["success"]:
        print(result["path"])
    else:
        print(f"Error: {result['error']}", file=sys.stderr)

    sys.exit(0 if result["success"] else 1)


if __name__ == "__main__":
    main()
