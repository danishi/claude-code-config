---
name: nanobanana
description: >
  Generate and edit images using Google Gemini Nano Banana 3 (gemini-nano-banana-3),
  with Nano Banana Pro / 2.1 / 2 selectable. Supports text-to-image, image editing
  with up to 14 reference images, aspect ratios from 1:8 to 8:1, 1K/2K/4K/8K output,
  native transparent backgrounds, hard-mask (inpainting) editing, layer decomposition,
  direct upscaling, editable SVG output, thinking levels, Google Search / Image Search
  grounding, and batch generation. Works with both Gemini Developer API and Vertex AI.
---

# Nano Banana - AI Image Generation Skill

Use the Python scripts in `scripts/` to generate and edit images via Google Gemini.
**Nano Banana 3 is the default model.** Older models stay available with `--model`.

| Alias (`--model`) | Model ID | Notes |
|---|---|---|
| `nb3` _(default)_ | `gemini-nano-banana-3` | Latest. All features below. Same price as 2.1 |
| `pro` (or `--pro`) | `gemini-3-pro-image` | Previous premium model (thinking: high only) |
| `2.1` | `gemini-nano-banana-2.1` | Previous default |
| `2` | `gemini-3.1-flash-image` | Previous generation (supports `--size 512`) |
| `2-lite` | `gemini-3.1-flash-lite-image` | Lightweight |

A full model ID can also be passed (`--model gemini-...`). Priority:
`--model` > `--pro` > `NANOBANANA_MODEL` env var > Nano Banana 3.

### Nano Banana 3 only features

| Feature | Option |
|---|---|
| Extreme aspect ratios (1:8, 1:4, 4:1, 8:1) | `--ratio` |
| 8K output / custom `WIDTHxHEIGHT` (Vertex AI) | `--size` |
| Native transparent background (PNG alpha) | `--background transparent` |
| Hard-mask editing (pixel-locked inpainting) | `--mask mask.png` |
| Layer decomposition (3-6 layers) | `--layers N` |
| Direct upscaling | `--upscale` |
| Editable SVG + PNG preview | `--svg` |
| Thinking level `minimal` / `medium` / `high` | `--thinking` |

Using these with an older model prints a warning (the API may reject them).

## Prerequisites

### 1. Install dependencies

```bash
pip install -U "google-genai>=3.8.0" Pillow
```

`google-genai` 3.8.0+ is required for `background`, `task` and the mask
metadata. Pillow is used to convert the output to the format of the `-o`
extension (the Gemini Developer API often returns opaque images as JPEG).

### 2. Configure API credentials (one of the following)

#### Option A: Gemini Developer API (recommended for personal use)

Set the `GEMINI_API_KEY` environment variable (paid tier; Nano Banana 3 has no free tier).
Get a key at https://aistudio.google.com/apikey

```bash
export GEMINI_API_KEY="your-api-key"
```

The script calls the `v1beta` API version, which Nano Banana 3's new fields need.

#### Option B: Vertex AI API (for Google Cloud users)

Set `GOOGLE_CLOUD_PROJECT`. Requires a GCP project with the Vertex AI API enabled and
Application Default Credentials (`gcloud auth application-default login`).
Express-mode API keys are not supported for Nano Banana 3.

```bash
export GOOGLE_CLOUD_PROJECT="your-project-id"
export NANOBANANA_LOCATION="global"   # optional, defaults to global
```

> Nano Banana 3 is served from the **`global`** location only (regional
> endpoints return 404). `GOOGLE_CLOUD_LOCATION` is intentionally ignored so a
> regional value set for other tools does not break image generation.
>
> **Priority:** If both `GOOGLE_CLOUD_PROJECT` and `GEMINI_API_KEY` are set,
> Vertex AI is used.

### 3. Optional environment variables

| Variable | Default | Description |
|---|---|---|
| `NANOBANANA_MODEL` | `gemini-nano-banana-3` | Default model (alias or ID) when `--model` / `--pro` is not given |
| `NANOBANANA_LOCATION` | `global` | Vertex AI location |
| `IMAGE_OUTPUT_DIR` | `./nanobanana-images` | Default output directory |
| `NANOBANANA_NO_SSL_VERIFY` | _(unset)_ | Set to `1` / `true` / `yes` to disable SSL certificate verification |

---

## Scripts

### `scripts/generate.py` - Single image generation / editing

#### Text-to-image

```bash
python scripts/generate.py "a cute robot mascot, pixel art style" -o robot.png
```

#### Image editing (with reference image)

```bash
python scripts/generate.py "make the sky purple and add stars" -i photo.jpg -o edited.png
```

#### Multiple reference images (up to 14: up to 10 objects + 4 characters)

```bash
python scripts/generate.py "group photo of these people at a party" \
  -i person1.png -i person2.png -i person3.png -o group.png
```

#### Aspect ratio and resolution

```bash
python scripts/generate.py "cinematic landscape, dramatic lighting" \
  --ratio 21:9 --size 8K -o landscape.png

# Extreme ratios: web banners, vertical scrolls, panoramas
python scripts/generate.py "panoramic skyline banner" --ratio 8:1 -o banner.png

# Custom pixel size (Vertex AI only, otherwise an error; cannot be combined with --ratio)
python scripts/generate.py "app hero image" --size 1536x768 -o hero.png
```

#### Transparent background (stickers, logos, cut-outs)

```bash
python scripts/generate.py "die-cut sticker of a smiling cat, bold outline" \
  --background transparent -o cat.png
```

Always saved as PNG with alpha (a `.jpg` output path is switched to `.png`).
Describe the subject only; avoid "white background" or "checkerboard" in the prompt.
`--background opaque` forces a solid background.

#### Hard-mask editing (inpainting)

```bash
python scripts/generate.py "replace with a red vintage sports car" \
  -i street.png --mask mask.png -o car.png
```

- The **first `-i`** is the base image; other `-i` images are extra references.
- The mask must be a **PNG of the same width/height** as the base image (checked before sending):
  **white = editable, black = preserved** (at least one white pixel).
- Base image: at least 512x512, up to about 2K (≈ 4 MP), ratio up to 8:1.

#### Layer decomposition

```bash
# Split an existing image into layers
python scripts/generate.py "poster with title text and a mascot" \
  -i poster.png --layers 4 -o poster.png

# Or generate a new image directly as layers
python scripts/generate.py "flat illustration: sky, mountains, a hiker" --layers 3 -o scene.png
```

Saved as `poster_00.png` (opaque inpainted background), `poster_01.png` ...
(full-canvas transparent RGBA layers, back to front). Layers are always saved
as PNG. The prompt is optional when splitting an `-i` image. 3-6 layers; each layer
is billed as one image. Leave `--background` unset (transparent would make
layer 0 transparent too). `--thinking high` improves separation.

#### Direct upscaling

```bash
python scripts/generate.py --upscale -i small.jpg --size 4K -o big.png
python scripts/generate.py --upscale -i a.png -i b.png --size 2K -o up.png   # up_00.png, up_01.png
```

No prompt and no `--ratio` (the API rejects both); the input ratio is kept.
Upscaling to 8K needs an input of at least 2K. Search grounding is not supported.

#### Editable SVG

```bash
python scripts/generate.py "flat vector logo for 'ACME Coffee', editable text" \
  --svg -o logo.svg
```

Saves `logo.svg` (editable text and `<g>` groups) plus `logo_preview.png`.

#### Thinking level

```bash
python scripts/generate.py "complex infographic of the water cycle" --thinking high -o info.png
python scripts/generate.py "simple app icon" --thinking minimal -o icon.png   # fastest
```

Nano Banana 3 default is `medium`. Thinking cannot be disabled and is billed.

#### Google Search / Image Search grounding

```bash
python scripts/generate.py "photo of the Eiffel Tower at sunset" --search -o eiffel.png
python scripts/generate.py "a Shiba Inu in the style of ukiyo-e" --image-search -o shiba.png
```

`--image-search` uses web images as visual references (it cannot be used to find people).
Both flags can be combined.

#### Output format

The format follows the `-o` extension (`.png` / `.jpg` / `.webp`), or `--format`.
`--quality 1-100` sets JPEG / WebP quality.

```bash
python scripts/generate.py "product photo" -o product.jpg --quality 85
```

#### Use an older model

```bash
python scripts/generate.py "abstract art" --model 2.1 -o art.png
python scripts/generate.py "abstract art" --pro -o art.png
```

#### JSON output (for programmatic use)

```bash
python scripts/generate.py "abstract art" --json -o art.png
```

Returns `success`, `path` (first image), `paths` (all saved files), `text`,
`error` and `metadata`. Without `--json` the saved paths are printed one per line.

#### Full options

```
usage: generate.py [-h] [-o OUTPUT] [-i INPUTS] [-m MODEL] [--pro] [-r RATIO]
                   [-s SIZE] [-b {auto,transparent,opaque}]
                   [-t {minimal,medium,high}] [--search] [--image-search]
                   [-f {png,jpeg,webp,jpg}] [--quality QUALITY] [--json]
                   [--no-ssl-verify] [--mask MASK] [--layers LAYERS]
                   [--upscale | --svg] [-v]
                   [prompt]

Arguments:
  prompt                  Text prompt (omit with --upscale, or with --layers to split an -i image)

Options:
  -o, --output PATH       Output file path (auto-generated if omitted)
  -i, --input PATH        Input image (repeatable, up to 14; first = base image with --mask)
  -m, --model MODEL       nb3 (default), pro, 2.1, 2, 2-lite, or a full model ID
  --pro                   Same as --model pro
  -r, --ratio RATIO       1:1, 1:4, 1:8, 2:3, 3:2, 3:4, 4:1, 4:3, 4:5, 5:4, 8:1, 9:16, 16:9, 21:9
  -s, --size SIZE         1K, 2K, 4K, 8K, 512 (NB2 only) or WIDTHxHEIGHT (Vertex AI)
  -b, --background BG     auto (default), transparent, opaque
  -t, --thinking LEVEL    minimal, medium (NB3 default), high
  --search                Google Search (web) grounding
  --image-search          Google Image Search grounding
  -f, --format FMT        png, jpeg/jpg, webp (default: from -o extension, else png)
  --quality N             JPEG / WebP quality 1-100
  --mask PATH             PNG mask for hard-mask editing (white = editable)
  --layers N              Layer decomposition into N (3-6) layers
  --upscale               Direct upscaling of the -i images (no prompt)
  --svg                   Editable SVG output + PNG preview
  -v, --verbose           Show detailed output
  --json                  Output result as JSON
  --no-ssl-verify         Disable SSL certificate verification
```

---

### `scripts/batch_generate.py` - Batch image generation

Generate multiple image variations from a single prompt. Accepts the same
`--model`, `--pro`, `--ratio`, `--size`, `--background`, `--thinking`,
`--search`, `--image-search`, `--format`, `--quality` and `--no-ssl-verify`
options as `generate.py`.

#### Basic batch

```bash
python scripts/batch_generate.py "pixel art logo" -n 20 -d ./logos -p logo
```

#### High-res batch with aspect ratio

```bash
python scripts/batch_generate.py "product photo, white background" \
  -n 10 --ratio 1:1 --size 4K -d ./products
```

#### Transparent sticker set, fast thinking, in parallel

```bash
python scripts/batch_generate.py "die-cut sticker of a fox" -n 8 \
  --background transparent --thinking minimal --parallel 4 -d ./stickers
```

#### Full options

```
usage: batch_generate.py [-h] [-n COUNT] [-d DIR] [-p PREFIX] [-m MODEL] [--pro]
                         [-r RATIO] [-s SIZE] [-b BG] [-t LEVEL] [--search]
                         [--image-search] [-f FMT] [--quality N] [--json]
                         [--no-ssl-verify] [--delay DELAY] [--parallel N]
                         [-q] prompt

Options:
  -n, --count N       Number of images (default: 10)
  -d, --dir DIR       Output directory (default: ./nanobanana-images)
  -p, --prefix STR    Filename prefix (default: image)
  --delay SECS        Delay between sequential requests (default: 3)
  --parallel N        Concurrent requests (default: 1, max recommended: 5)
  -q, --quiet         Suppress progress output
  (plus the shared options listed above)
```

---

## Aspect Ratio Guide

| Ratio | Typical use |
|---|---|
| `1:1` | Icons, avatars, social media posts |
| `4:3` | Presentations, traditional photos |
| `3:2` | Standard landscape photos |
| `2:3` | Portrait photos |
| `16:9` | Banners, YouTube thumbnails, widescreen |
| `9:16` | Phone wallpapers, Instagram stories |
| `21:9` | Cinematic ultra-wide |
| `4:5` | Instagram portrait posts |
| `5:4` | Group photos |
| `3:4` | Book covers, portrait art |
| `4:1` / `8:1` | Web header banners, panoramas, timelines _(NB3)_ |
| `1:4` / `1:8` | Vertical scrolls, skyscraper ads, long infographics _(NB3)_ |

When `--ratio` is omitted the model decides (it tends to match the input image).

## Resolution Guide

| Size | 1:1 pixels | 16:9 pixels | Price / image (NB3, Gemini API) |
|---|---|---|---|
| `1K` _(default)_ | 1024x1024 | 1344x756 | ≈ $0.034 |
| `2K` | 2048x2048 | 2720x1530 | ≈ $0.050 |
| `4K` | 4096x4096 | 5440x3060 | ≈ $0.113 |
| `8K` _(NB3)_ | 8192x8192 | 10880x6120 | ≈ $0.340 |

`WIDTHxHEIGHT` (Vertex AI + NB3): roughly 512x512 to 2048x2048, ratio 1:8 to 8:1.
4K / 8K, layers and SVG can take minutes; the script uses a 300-second timeout.

---

## Prompting Tips

Good prompts include:

1. **Subject** - What to generate ("a robot", "sunset over mountains")
2. **Style** - Art style ("pixel art", "watercolor", "photorealistic")
3. **Details** - Specific qualities ("warm lighting", "minimalist", "vibrant colors")

**Examples of effective prompts:**

- `"Professional product photo of wireless headphones on marble, soft studio lighting, 85mm lens"`
- `"Pixel art robot mascot, 8-bit style, blue and orange"` + `--background transparent`
- `"Minimalist logo, geometric mountain shape, blue gradient, flat design, clean edges"`

See `references/prompts.md` for a comprehensive prompt reference with category-specific
templates and Nano Banana 3 feature recipes (transparency, masks, layers, SVG).

---

## Error Handling

| Error | Solution |
|---|---|
| `google-genai package not installed` | Run `pip install -U "google-genai>=3.8.0" Pillow` |
| `No API credentials found` | Set `GEMINI_API_KEY` or `GOOGLE_CLOUD_PROJECT` |
| `Content blocked by safety filters` | Rephrase the prompt to avoid restricted content |
| `API rate limit reached` | Wait and retry; use `--delay` for batch operations |
| `Image file not found` | Verify the `-i` / `--mask` path is correct |
| `400 INVALID_ARGUMENT` with `--upscale` | Remove the prompt and `--ratio`; 8K upscaling needs a ≥2K input |
| `400 INVALID_ARGUMENT` with `--mask` | Mask must be PNG and the same size as the base image |
| `404 NOT_FOUND` on Vertex AI | Use the `global` location (`NANOBANANA_LOCATION`) |
| Unknown field `background` / `task` | Upgrade: `pip install -U "google-genai>=3.8.0"` |
| `SSL: CERTIFICATE_VERIFY_FAILED` | Use `--no-ssl-verify` or set `NANOBANANA_NO_SSL_VERIFY=1` |
