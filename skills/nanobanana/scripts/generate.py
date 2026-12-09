#!/usr/bin/env python3
"""
Nano Banana - AI Image Generation using Google Gemini

Default model: Nano Banana 3 (gemini-nano-banana-3).
Older models can be chosen with --model (pro / 2.1 / 2 / 2-lite / raw model ID).

Nano Banana 3 features exposed by this script:
  - Aspect ratios 1:8 ... 8:1, sizes 1K / 2K / 4K / 8K (and WxH on Vertex AI)
  - Native transparent background (--background transparent)
  - Hard-mask editing (--mask, white = editable)
  - Layer decomposition (--layers N, 3-6 full-canvas layers)
  - Direct upscaling (--upscale, no prompt)
  - Editable SVG output (--svg)
  - Thinking levels (--thinking minimal|medium|high)
  - Google Search / Image Search grounding (--search / --image-search)

Supports both Gemini Developer API and Vertex AI API platforms.

Usage:
    python generate.py "a cute robot" -o robot.png
    python generate.py "make it blue" -i input.jpg -o output.png
    python generate.py "landscape" --ratio 16:9 --size 4K -o landscape.png
    python generate.py "sticker of a cat" --background transparent -o cat.png
    python generate.py --upscale -i small.jpg --size 4K -o big.png

Environment Variables:
    Gemini Developer API:
        GEMINI_API_KEY - API key from https://aistudio.google.com/apikey

    Vertex AI API:
        GOOGLE_CLOUD_PROJECT  - GCP project ID
        NANOBANANA_LOCATION   - Vertex AI location (default: global;
                                Nano Banana 3 is served from global only)

    Common:
        NANOBANANA_MODEL      - Default model when --model / --pro is not given
        IMAGE_OUTPUT_DIR      - Default output directory (default: ./nanobanana-images)
        NANOBANANA_NO_SSL_VERIFY - Disable SSL verification (1 / true / yes)
"""

import argparse
import io
import json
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
    print("Install with: pip install -U 'google-genai>=3.8.0' Pillow", file=sys.stderr)
    sys.exit(1)

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

MODEL_NB3 = "gemini-nano-banana-3"
MODEL_PRO = "gemini-3-pro-image"
MODEL_NB21 = "gemini-nano-banana-2.1"
MODEL_NB2 = "gemini-3.1-flash-image"
MODEL_NB2_LITE = "gemini-3.1-flash-lite-image"

DEFAULT_MODEL = MODEL_NB3

MODEL_ALIASES = {
    "nb3": MODEL_NB3,
    "3": MODEL_NB3,
    "pro": MODEL_PRO,
    "2.1": MODEL_NB21,
    "nb2.1": MODEL_NB21,
    "2": MODEL_NB2,
    "nb2": MODEL_NB2,
    "2-lite": MODEL_NB2_LITE,
    "lite": MODEL_NB2_LITE,
}

# ---------------------------------------------------------------------------
# Parameter values
# ---------------------------------------------------------------------------

VALID_ASPECT_RATIOS = [
    "1:1", "1:4", "1:8", "2:3", "3:2", "3:4", "4:1",
    "4:3", "4:5", "5:4", "8:1", "9:16", "16:9", "21:9",
]

# "512" is only available on Nano Banana 2 (gemini-3.1-flash-image).
# "8K" is Nano Banana 3 only.
VALID_SIZES = ["512", "1K", "2K", "4K", "8K"]
_CUSTOM_SIZE_RE = re.compile(r"^\d{2,5}x\d{2,5}$")

VALID_BACKGROUNDS = ["auto", "transparent", "opaque"]
VALID_THINKING = ["minimal", "medium", "high"]
VALID_FORMATS = ["png", "jpeg", "webp"]

_FORMAT_EXT = {"png": ".png", "jpeg": ".jpg", "webp": ".webp"}
_FORMAT_MIME = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp"}
_MIME_EXT = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
}
_PIL_FORMAT = {"png": "PNG", "jpeg": "JPEG", "webp": "WEBP"}

LAYERS_MIN, LAYERS_MAX = 3, 6

# 300 s: recommended by Google for 4K / 8K, multi-layer and SVG requests.
_HTTP_TIMEOUT_MS = 300_000

_ssl_verification_disabled = False


def disable_ssl_verification() -> None:
    """Disable SSL certificate verification globally.

    Useful for environments behind corporate proxies or with self-signed
    certificates.  Called once when --no-ssl-verify is passed or when the
    NANOBANANA_NO_SSL_VERIFY environment variable is set.
    """
    global _ssl_verification_disabled
    if _ssl_verification_disabled:
        return

    # Override the default HTTPS context so that stdlib and libraries that
    # rely on ssl.create_default_context() skip certificate verification.
    ssl._create_default_https_context = ssl._create_unverified_context

    # Suppress noisy warnings about unverified requests.
    warnings.filterwarnings("ignore", message=".*certificate verify failed.*")
    warnings.filterwarnings("ignore", message=".*Unverified HTTPS.*")

    try:
        import urllib3

        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    except ImportError:
        pass

    # Monkey-patch httpx (used internally by google-genai) so that any
    # Client / AsyncClient instances created later default to verify=False.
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


def _warn(msg: str) -> None:
    print(f"Warning: {msg}", file=sys.stderr)


def is_vertex() -> bool:
    """True when requests go to Vertex AI (GOOGLE_CLOUD_PROJECT is set)."""
    return bool(os.environ.get("GOOGLE_CLOUD_PROJECT"))


def create_client(no_ssl_verify: bool = False) -> genai.Client:
    """Create a GenAI client based on available environment variables.

    Priority:
        1. Vertex AI (if GOOGLE_CLOUD_PROJECT is set), location ``global``
        2. Gemini Developer API (if GEMINI_API_KEY is set), API version v1beta

    Nano Banana 3's new fields (background, task, image_metadata, 8K) need
    v1beta on the Gemini Developer API, and the model is only served from the
    ``global`` location on Vertex AI.
    """
    if no_ssl_verify or os.environ.get("NANOBANANA_NO_SSL_VERIFY", "").lower() in (
        "1",
        "true",
        "yes",
    ):
        disable_ssl_verification()

    project = os.environ.get("GOOGLE_CLOUD_PROJECT")
    api_key = os.environ.get("GEMINI_API_KEY")

    if project:
        location = os.environ.get("NANOBANANA_LOCATION", "global")
        return genai.Client(
            vertexai=True,
            project=project,
            location=location,
            http_options=types.HttpOptions(timeout=_HTTP_TIMEOUT_MS),
        )

    if api_key:
        return genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                api_version="v1beta", timeout=_HTTP_TIMEOUT_MS
            ),
        )

    print(
        "Error: No API credentials found.\n"
        "Set one of:\n"
        "  GEMINI_API_KEY           - for Gemini Developer API\n"
        "  GOOGLE_CLOUD_PROJECT     - for Vertex AI API\n",
        file=sys.stderr,
    )
    sys.exit(1)


def resolve_model(model: str | None = None, force_pro: bool = False) -> str:
    """Resolve the model ID.

    Priority: ``model`` argument (--model) > ``force_pro`` (--pro) >
    NANOBANANA_MODEL env var > Nano Banana 3.
    Aliases: nb3/3, pro, 2.1, 2, 2-lite. Any other value is used as-is.
    """
    chosen = model or (MODEL_PRO if force_pro else None) or os.environ.get(
        "NANOBANANA_MODEL"
    ) or DEFAULT_MODEL
    return MODEL_ALIASES.get(chosen.lower(), chosen)


def normalize_size(size: str | None) -> str | None:
    """Normalize ``--size``: tiers become uppercase (``4k`` -> ``4K``);
    custom ``WIDTHxHEIGHT`` stays lowercase ``x``."""
    if not size:
        return None
    s = size.strip()
    if _CUSTOM_SIZE_RE.match(s.lower()):
        return s.lower()
    return s.upper()


def load_image_bytes(path: str) -> tuple[bytes, str]:
    """Load an image file and return raw bytes and MIME type."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Image file not found: {path}")

    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".heic": "image/heic",
        ".heif": "image/heif",
    }
    mime_type = mime_map.get(p.suffix.lower(), "image/png")

    return p.read_bytes(), mime_type


def generate_output_path(output_dir: str | None = None, ext: str = ".png") -> str:
    """Generate a timestamped output file path."""
    if output_dir is None:
        output_dir = os.environ.get("IMAGE_OUTPUT_DIR", "./nanobanana-images")

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return str(Path(output_dir) / f"nanobanana_{ts}{ext}")


def format_from_path(path: str | None) -> str | None:
    """Infer an output format (png / jpeg / webp) from a file extension."""
    if not path:
        return None
    suffix = Path(path).suffix.lower()
    return {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp"}.get(
        suffix
    )


def layer_instruction(count: int) -> str:
    """Prompt suffix asking Nano Banana 3 for a layer decomposition."""
    return (
        f"Decompose the image into exactly {count} full-canvas layers in z-order "
        "(back to front). Layer 0 is the complete background with the areas "
        "behind foreground elements inpainted. Each following layer is a "
        "transparent RGBA layer containing one foreground element at its "
        "original position."
    )


_KNOWN_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg"}


def with_ext(path: Path, ext: str) -> Path:
    """Swap a known image extension for ``ext``, or append ``ext`` when the
    name has no image extension (``shot.2026.12.09`` -> ``shot.2026.12.09.png``)."""
    if path.suffix.lower() == ext:
        return path
    if path.suffix.lower() in _KNOWN_EXTS:
        return path.with_suffix(ext)
    return path.with_name(path.name + ext)


def save_image(
    data: bytes,
    mime_type: str,
    path: Path,
    fmt: str | None,
    quality: int | None = None,
) -> Path:
    """Save image bytes, converting to ``fmt`` with Pillow when needed.

    The Gemini Developer API decides the output MIME itself (opaque results
    are often JPEG), so a ``.png`` request may need a local conversion.
    Without Pillow the raw bytes are saved with the matching extension.
    Returns the path actually written.
    """
    path.parent.mkdir(parents=True, exist_ok=True)

    if mime_type == "image/svg+xml" or fmt is None:
        ext = _MIME_EXT.get(mime_type, path.suffix or ".png")
        target = with_ext(path, ext)
        target.write_bytes(data)
        return target

    target = with_ext(path, _FORMAT_EXT[fmt])
    wanted_mime = _FORMAT_MIME[fmt]
    if mime_type == wanted_mime and quality is None:
        target.write_bytes(data)
        return target

    try:
        from PIL import Image
    except ImportError:
        actual = with_ext(path, _MIME_EXT.get(mime_type, ".png"))
        _warn(
            f"model returned {mime_type}; Pillow is not installed so it was "
            f"saved as {actual.name} instead of converting to {fmt}"
        )
        actual.write_bytes(data)
        return actual

    img = Image.open(io.BytesIO(data))
    save_kwargs: dict = {}
    if fmt == "jpeg":
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[-1])
            img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")
        save_kwargs["quality"] = quality or 95
    else:
        if img.mode not in ("RGB", "RGBA", "L", "LA", "P"):
            img = img.convert("RGBA" if "A" in img.mode else "RGB")
        if fmt == "webp" and quality is not None:
            save_kwargs["quality"] = quality
    img.save(target, format=_PIL_FORMAT[fmt], **save_kwargs)
    return target


def _check_mask_size(base_path: str, mask_path: str) -> str | None:
    """Return an error message when the mask and base image sizes differ."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None
    try:
        with Image.open(base_path) as base, Image.open(mask_path) as mask:
            base_size = ImageOps.exif_transpose(base).size
            mask_size = ImageOps.exif_transpose(mask).size
    except FileNotFoundError as e:
        return str(e)
    except Exception:  # noqa: BLE001 - let the API judge unreadable files
        return None
    if base_size != mask_size:
        return (
            f"--mask size {mask_size[0]}x{mask_size[1]} does not match the base "
            f"image {base_size[0]}x{base_size[1]}."
        )
    return None


def _numbered(path: Path, index: int, suffix: str = "") -> Path:
    return path.with_name(f"{path.stem}{suffix}_{index:02d}{path.suffix}")


def generate_image(
    prompt: str | None,
    output_path: str | None = None,
    input_paths: list[str] | None = None,
    aspect_ratio: str | None = None,
    image_size: str | None = None,
    use_search: bool = False,
    use_image_search: bool = False,
    force_pro: bool = False,
    model: str | None = None,
    background: str | None = None,
    thinking: str | None = None,
    mask_path: str | None = None,
    layers: int | None = None,
    upscale: bool = False,
    svg: bool = False,
    output_format: str | None = None,
    quality: int | None = None,
    verbose: bool = False,
    no_ssl_verify: bool = False,
) -> dict:
    """Generate or edit an image using the Gemini API.

    Args:
        prompt:           Text description or editing instruction
                          (must be empty for ``upscale``).
        output_path:      Where to save the image. Multiple outputs (layers,
                          upscaling several inputs) are saved as
                          ``<stem>_00.ext``, ``<stem>_01.ext`` ...
        input_paths:      Input image path(s) (up to 14).
        aspect_ratio:     Aspect ratio (e.g. "1:1", "16:9", "8:1").
        image_size:       "1K", "2K", "4K", "8K" (NB3), "512" (NB2) or
                          "WIDTHxHEIGHT" (Vertex AI + NB3 only).
        use_search:       Enable Google Search (web) grounding.
        use_image_search: Enable Google Image Search grounding.
        force_pro:        Use Nano Banana Pro (same as model="pro").
        model:            Model alias or ID (default: Nano Banana 3).
        background:       "auto", "transparent" or "opaque" (NB3).
        thinking:         "minimal", "medium" or "high" (NB3).
        mask_path:        PNG mask for hard-mask editing; the first input
                          image is the base image (NB3).
        layers:           Decompose into N (3-6) full-canvas layers (NB3).
        upscale:          Direct upscaling task, no prompt allowed (NB3).
        svg:              Editable SVG output task (NB3).
        output_format:    "png", "jpeg" or "webp" (default: from extension).
        quality:          JPEG / WebP quality (1-100).
        verbose:          Print progress information.
        no_ssl_verify:    Disable SSL certificate verification.

    Returns:
        dict with keys: success (bool), path (str|None, first image),
        paths (list[str]), text (str|None), error (str|None),
        metadata (dict|None).
    """

    def fail(msg: str, text: str | None = None) -> dict:
        return {
            "success": False,
            "error": msg,
            "path": None,
            "paths": [],
            "text": text,
            "metadata": None,
        }

    model_id = resolve_model(model, force_pro)
    input_paths = list(input_paths or [])
    prompt = (prompt or "").strip()
    image_size = normalize_size(image_size)
    background = background.lower() if background else None
    thinking = thinking.lower() if thinking else None
    output_format = output_format.lower() if output_format else None
    if output_format == "jpg":
        output_format = "jpeg"
    vertex = is_vertex()

    # ---- validation -------------------------------------------------------
    if upscale and svg:
        return fail("--upscale and --svg cannot be combined.")
    if svg and (layers or mask_path):
        return fail("--svg cannot be combined with --layers or --mask.")
    if upscale:
        if not input_paths:
            return fail("--upscale needs at least one input image (-i).")
        if prompt:
            return fail("--upscale does not accept a text prompt (the API returns 400).")
        if aspect_ratio:
            return fail("--upscale does not accept --ratio (output keeps the input ratio).")
        if mask_path or layers:
            return fail("--upscale cannot be combined with --mask or --layers.")
    elif not prompt and not (layers and input_paths):
        return fail("A prompt is required (except for --upscale, or --layers with -i).")
    if mask_path and not input_paths:
        return fail("--mask needs the base image as the first -i input.")
    if mask_path and Path(mask_path).suffix.lower() != ".png":
        return fail("--mask must be a PNG file (white = editable, black = keep).")
    if mask_path and input_paths:
        size_error = _check_mask_size(input_paths[0], mask_path)
        if size_error:
            return fail(size_error)
    if layers is not None and not (LAYERS_MIN <= layers <= LAYERS_MAX):
        return fail(f"--layers must be between {LAYERS_MIN} and {LAYERS_MAX}.")
    if len(input_paths) > 14:
        return fail("Up to 14 input images are supported.")
    if aspect_ratio and aspect_ratio not in VALID_ASPECT_RATIOS:
        _warn(f"'{aspect_ratio}' is not a standard ratio. Valid: {VALID_ASPECT_RATIOS}")
    if image_size:
        if _CUSTOM_SIZE_RE.match(image_size):
            if aspect_ratio:
                return fail("A WIDTHxHEIGHT --size cannot be combined with --ratio.")
            if not vertex:
                return fail(
                    "WIDTHxHEIGHT sizes are supported on Vertex AI only; "
                    "use 1K / 2K / 4K / 8K with --ratio instead."
                )
        elif image_size == "512" and model_id != MODEL_NB2:
            _warn(f"size 512 is only available on {MODEL_NB2}; {model_id} may reject it.")
        elif image_size not in VALID_SIZES:
            _warn(f"'{image_size}' is not a valid size. Valid: {VALID_SIZES} or WIDTHxHEIGHT")
    if (use_search or use_image_search) and (upscale or svg):
        return fail("Search grounding is not supported with --upscale or --svg.")
    if (background == "transparent" or layers) and not svg:
        requested = output_format or format_from_path(output_path)
        if requested and requested != "png":
            reason = "transparent background" if background == "transparent" else "layers"
            _warn(f"{reason} requires PNG alpha; saving as PNG instead of {requested}.")
        output_format = "png"
    if quality is not None and not (1 <= quality <= 100):
        return fail("--quality must be between 1 and 100.")

    nb3_only = {
        "--background": background,
        "--mask": mask_path,
        "--layers": layers,
        "--upscale": upscale,
        "--svg": svg,
        "8K": image_size == "8K",
        "--thinking minimal/medium": thinking in ("minimal", "medium"),
    }
    if model_id != MODEL_NB3:
        used = [k for k, v in nb3_only.items() if v]
        if used:
            _warn(f"{', '.join(used)} is a Nano Banana 3 feature; {model_id} may reject it.")

    # ---- output path ------------------------------------------------------
    if output_format is None:
        output_format = format_from_path(output_path) or "png"
    if output_path is None:
        output_path = generate_output_path(
            ext=".svg" if svg else _FORMAT_EXT[output_format]
        )
    out = Path(output_path)
    if svg:
        out = with_ext(out, ".svg")
    elif format_from_path(str(out)) != output_format:
        out = with_ext(out, _FORMAT_EXT[output_format])
    out.parent.mkdir(parents=True, exist_ok=True)

    # ---- contents ---------------------------------------------------------
    contents: list = []
    try:
        for idx, img_path in enumerate(input_paths):
            img_bytes, mime_type = load_image_bytes(img_path)
            if mask_path and idx == 0:
                contents.append(
                    types.Part(
                        inline_data=types.Blob(mime_type=mime_type, data=img_bytes),
                        image_metadata=types.ImageMetadata(reference_type="BASE_IMAGE"),
                    )
                )
                mask_bytes, _ = load_image_bytes(mask_path)
                contents.append(
                    types.Part(
                        inline_data=types.Blob(mime_type="image/png", data=mask_bytes),
                        image_metadata=types.ImageMetadata(reference_type="MASK"),
                    )
                )
            else:
                contents.append(
                    types.Part.from_bytes(data=img_bytes, mime_type=mime_type)
                )
            if verbose:
                role = " (base image)" if mask_path and idx == 0 else ""
                print(f"Input image: {img_path}{role}")
    except FileNotFoundError as e:
        return fail(str(e))

    if verbose and mask_path:
        print(f"Mask: {mask_path}")

    full_prompt = prompt
    if layers:
        full_prompt = f"{prompt}\n\n{layer_instruction(layers)}".strip()
    if full_prompt and not upscale:
        contents.append(full_prompt)

    # ---- image config -----------------------------------------------------
    image_config_kwargs: dict = {}
    if aspect_ratio:
        image_config_kwargs["aspect_ratio"] = aspect_ratio
    if image_size:
        image_config_kwargs["image_size"] = image_size
    if background:
        image_config_kwargs["background"] = background.upper()
    if upscale:
        image_config_kwargs["task"] = "UPSCALE"
    elif svg:
        image_config_kwargs["task"] = "SVG_LAYERING"
    # Vertex AI can choose the output MIME server-side; the Gemini Developer
    # API cannot, so save_image() converts locally there.
    server_side_format = (
        vertex and model_id == MODEL_NB3 and not svg and output_format in ("png", "jpeg")
    )
    if server_side_format:
        image_config_kwargs["image_output_options"] = types.ImageConfigImageOutputOptions(
            mime_type=_FORMAT_MIME[output_format],
            compression_quality=quality if output_format == "jpeg" else None,
        )

    config_kwargs: dict = {
        "response_modalities": ["IMAGE"] if upscale else ["IMAGE", "TEXT"],
    }
    if image_config_kwargs:
        config_kwargs["image_config"] = types.ImageConfig(**image_config_kwargs)
    if thinking:
        config_kwargs["thinking_config"] = types.ThinkingConfig(
            thinking_level=thinking.upper()
        )
    if use_search or use_image_search:
        if use_image_search:
            search = types.GoogleSearch(
                search_types=types.SearchTypes(
                    web_search=types.WebSearch() if use_search else None,
                    image_search=types.ImageSearch(),
                )
            )
        else:
            search = types.GoogleSearch()
        config_kwargs["tools"] = [types.Tool(google_search=search)]

    generate_config = types.GenerateContentConfig(**config_kwargs)

    if verbose:
        print(f"Model: {model_id}")
        if prompt:
            print(f"Prompt: {prompt}")
        for label, value in (
            ("Aspect ratio", aspect_ratio),
            ("Size", image_size),
            ("Background", background),
            ("Thinking", thinking),
            ("Layers", layers),
        ):
            if value:
                print(f"{label}: {value}")
        if upscale:
            print("Task: UPSCALE")
        if svg:
            print("Task: SVG_LAYERING")
        if use_search:
            print("Google Search grounding: enabled")
        if use_image_search:
            print("Google Image Search grounding: enabled")
        print("Generating...")

    # ---- request ----------------------------------------------------------
    try:
        client = create_client(no_ssl_verify=no_ssl_verify)
        response = client.models.generate_content(
            model=model_id,
            contents=contents,
            config=generate_config,
        )
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        lower = msg.lower()
        if "safety" in lower:
            msg = "Content blocked by safety filters. Try rephrasing your prompt."
        elif "quota" in lower or "rate limit" in lower or "429" in lower:
            msg = "API rate limit reached. Wait a moment and retry."
        elif "404" in lower and vertex:
            msg += (
                "\nHint: Nano Banana 3 is served from the 'global' location only "
                "(check NANOBANANA_LOCATION)."
            )
        return fail(msg)

    if not response.candidates or not response.candidates[0].content or not response.candidates[0].content.parts:
        return fail("No candidates returned. The prompt may have been blocked by safety filters.")

    parts = response.candidates[0].content.parts

    def is_image(p) -> bool:  # type: ignore[no-untyped-def]
        return bool(
            p.inline_data
            and p.inline_data.mime_type
            and p.inline_data.mime_type.startswith("image/")
        )

    final_images = [p for p in parts if is_image(p) and not p.thought]
    if not final_images:
        # Fall back to the last interim (thought) image if that is all we got.
        thought_images = [p for p in parts if is_image(p)]
        final_images = thought_images[-1:]
        if final_images:
            _warn("no final image part; saved the last interim (thought) image instead.")
    texts = [p.text for p in parts if p.text and not p.thought]
    text_response = "\n".join(texts) if texts else None

    if not final_images:
        return fail(text_response or "No image generated by the model.", text_response)

    # ---- save -------------------------------------------------------------
    # When Vertex AI already encoded the requested format, do not re-encode.
    save_quality = None if server_side_format else quality
    saved: list[Path] = []
    try:
        if svg:
            svg_parts = [p for p in final_images if p.inline_data.mime_type == "image/svg+xml"]
            raster_parts = [p for p in final_images if p.inline_data.mime_type != "image/svg+xml"]
            for i, p in enumerate(svg_parts):
                target = out if i == 0 else _numbered(out, i)
                saved.append(save_image(p.inline_data.data, "image/svg+xml", target, None))
            for i, p in enumerate(raster_parts):
                target = out.with_name(
                    f"{out.stem}_preview{_MIME_EXT.get(p.inline_data.mime_type, '.png')}"
                )
                if i:
                    target = _numbered(target, i)
                saved.append(save_image(p.inline_data.data, p.inline_data.mime_type, target, None))
            if not svg_parts:
                _warn("the model returned no SVG part; only raster output was saved.")
        elif len(final_images) == 1 and not layers:
            p = final_images[0]
            saved.append(
                save_image(p.inline_data.data, p.inline_data.mime_type, out, output_format, save_quality)
            )
        else:
            for i, p in enumerate(final_images):
                saved.append(
                    save_image(
                        p.inline_data.data,
                        p.inline_data.mime_type,
                        _numbered(out, i),
                        output_format,
                        save_quality,
                    )
                )

    except Exception as e:  # noqa: BLE001
        return fail(f"Failed to save the generated image: {e}", text_response)

    paths = [str(p) for p in saved]
    if layers and len(paths) != layers:
        _warn(f"requested {layers} layers but the model returned {len(paths)} images.")

    if verbose:
        for p in paths:
            print(f"Saved: {p}")
        if text_response:
            print(f"Model note: {text_response}")

    return {
        "success": True,
        "path": paths[0],
        "paths": paths,
        "text": text_response,
        "error": None,
        "metadata": {
            "model": model_id,
            "prompt": prompt or None,
            "aspect_ratio": aspect_ratio,
            "image_size": image_size,
            "background": background,
            "thinking": thinking,
            "task": "UPSCALE" if upscale else ("SVG_LAYERING" if svg else None),
            "layers": layers,
            "mask": mask_path,
            "input_images": input_paths or None,
            "search_grounding": use_search,
            "image_search_grounding": use_image_search,
            "output_format": "svg" if svg else output_format,
            "timestamp": datetime.now().isoformat(),
        },
    }


def add_common_arguments(parser: argparse.ArgumentParser) -> None:
    """Arguments shared by generate.py and batch_generate.py."""
    parser.add_argument(
        "-m", "--model",
        help="Model alias (nb3 [default], pro, 2.1, 2, 2-lite) or a full model ID",
    )
    parser.add_argument(
        "--pro", action="store_true",
        help="Use Nano Banana Pro (gemini-3-pro-image); same as --model pro",
    )
    parser.add_argument(
        "-r", "--ratio", choices=VALID_ASPECT_RATIOS,
        help="Aspect ratio (default: model decides)",
    )
    parser.add_argument(
        "-s", "--size",
        help="Resolution: 1K, 2K, 4K, 8K (NB3), 512 (NB2) or WIDTHxHEIGHT (Vertex AI)",
    )
    parser.add_argument(
        "-b", "--background", choices=VALID_BACKGROUNDS, type=str.lower,
        help="Background: auto (default), transparent (PNG with alpha), opaque",
    )
    parser.add_argument(
        "-t", "--thinking", choices=VALID_THINKING, type=str.lower,
        help="Thinking level (NB3 default: medium; Pro supports only high)",
    )
    parser.add_argument(
        "--search", action="store_true",
        help="Enable Google Search (web) grounding for real-world accuracy",
    )
    parser.add_argument(
        "--image-search", action="store_true",
        help="Enable Google Image Search grounding (visual references; not for people)",
    )
    parser.add_argument(
        "-f", "--format", choices=VALID_FORMATS + ["jpg"], type=str.lower,
        dest="output_format",
        help="Output format (default: from the output extension, else png)",
    )
    parser.add_argument(
        "--quality", type=int,
        help="JPEG / WebP quality 1-100",
    )
    parser.add_argument(
        "--json", action="store_true", dest="json_output",
        help="Output result as JSON",
    )
    parser.add_argument(
        "--no-ssl-verify", action="store_true",
        help="Disable SSL certificate verification (for proxies or self-signed certs)",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate and edit images with Nano Banana 3 (Gemini)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
  %(prog)s "a cute robot mascot" -o robot.png
  %(prog)s "make the sky purple" -i photo.jpg -o edited.png
  %(prog)s "cinematic landscape" --ratio 21:9 --size 8K -o landscape.png
  %(prog)s "die-cut sticker of a cat" --background transparent -o cat.png
  %(prog)s "replace with a red sports car" -i street.png --mask mask.png -o car.png
  %(prog)s "poster" -i poster.png --layers 4 -o poster.png
  %(prog)s --upscale -i small.jpg --size 4K -o big.png
  %(prog)s "flat vector logo, editable text 'ACME'" --svg -o logo.svg
  %(prog)s "photo of Tokyo Tower" --search -o tokyo.png
""",
    )

    parser.add_argument(
        "prompt", nargs="?", default=None,
        help="Text prompt (omit with --upscale, or with --layers to split an -i image)",
    )
    parser.add_argument("-o", "--output", help="Output file path")
    parser.add_argument(
        "-i", "--input", action="append", dest="inputs",
        help="Input image (repeatable, up to 14). With --mask the first one is the base image",
    )
    add_common_arguments(parser)
    parser.add_argument(
        "--mask",
        help="PNG mask for hard-mask editing (white = editable, black = keep; NB3)",
    )
    parser.add_argument(
        "--layers", type=int,
        help=f"Decompose into N full-canvas layers ({LAYERS_MIN}-{LAYERS_MAX}); "
        "saved as <stem>_00 (background) ... (NB3)",
    )
    task = parser.add_mutually_exclusive_group()
    task.add_argument(
        "--upscale", action="store_true",
        help="Direct upscaling of the input image(s) to --size (no prompt; NB3)",
    )
    task.add_argument(
        "--svg", action="store_true",
        help="Generate an editable SVG plus a PNG preview (NB3)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="Show detailed output",
    )

    args = parser.parse_args()

    result = generate_image(
        prompt=args.prompt,
        output_path=args.output,
        input_paths=args.inputs,
        aspect_ratio=args.ratio,
        image_size=args.size,
        use_search=args.search,
        use_image_search=args.image_search,
        force_pro=args.pro,
        model=args.model,
        background=args.background,
        thinking=args.thinking,
        mask_path=args.mask,
        layers=args.layers,
        upscale=args.upscale,
        svg=args.svg,
        output_format=args.output_format,
        quality=args.quality,
        verbose=args.verbose or (args.output is None and not args.json_output),
        no_ssl_verify=args.no_ssl_verify,
    )

    if args.json_output:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif result["success"]:
        print("\n".join(result["paths"]))
    else:
        print(f"Error: {result['error']}", file=sys.stderr)

    sys.exit(0 if result["success"] else 1)


if __name__ == "__main__":
    main()
