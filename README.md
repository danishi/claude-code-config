# claude-code-config

[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/danishi/claude-code-config)

Personal repository for managing Claude Code settings, plugins, and development customizations.

## Repository Structure

```
.
├── .claude/                    # Claude Code project settings
│   ├── CLAUDE.md              # Project guidelines & principles
│   ├── settings.json          # Permissions, hooks, MCP servers
│   └── statusline-fable-usage.sh  # Status line helper (Fable weekly usage)
├── .claude-plugin/
│   └── marketplace.json       # Plugin marketplace definition
├── .mcp.json                  # MCP server configurations
├── plugins/
│   ├── danishi/               # Base toolkit plugin
│   └── pdf-editor/            # PDF manipulation plugin
└── skills/
    ├── codex-imagegen/        # AI image generation skill (Codex CLI)
    ├── nanobanana/            # AI image generation skill (Gemini)
    ├── lyria/                 # AI music generation skill
    ├── gemini-tts/            # AI text-to-speech (read-aloud) skill
    ├── gemini-omni/           # AI video generation & editing skill (Gemini Omni)
    ├── veo/                   # AI video generation skill (Vertex AI)
    ├── video-composer/        # Remotion video orchestration skill
    ├── neon-tech-visuals/     # Code-only neon tech video skill (GLSL)
    ├── live-photo/            # iPhone Live Photo maker (macOS)
    └── skill-packager/        # Skill packaging utility
```

## Plugins & Skills

This repository provides twelve plugins via the Claude Code marketplace:

### danishi Plugin

Personal base toolkit with the following features:

| Feature | Description |
|---------|-------------|
| `/review-spec-doc` | Reviews system specification documents and outputs improvement suggestions in Markdown |
| Hooks | macOS notification integration (alerts on permission requests and task completion) |
| MCP Servers | Pre-configured integration with chrome-devtools and aws-knowledge |

### pdf-editor Plugin

PDF page manipulation toolkit with a specialized `pdf-operator` agent:

- **Delete** - Remove specific pages or page ranges
- **Reorder** - Rearrange page order
- **Insert** - Insert pages from another PDF
- **Rotate** - Rotate pages (90/180/270 degrees)
- **Split** - Split into multiple files (per-page, ranges, or chunks)
- **Merge** - Combine multiple PDFs into one

### codex-imagegen Skill

AI image generation using Codex CLI's built-in image_gen tool:

- **No API Key Required** - Uses Codex's built-in image generation (no `OPENAI_API_KEY` needed)
- **Prompt to Image** - Generate an image from a text prompt
- **Document to Diagram** - Turn a document into an information-rich infographic or diagram
- **Image Refinement** - Modify an existing image with natural language instructions
- **Style / Aspect Ratio / Negative** - Controlled through the prompt (watercolor, 16:9, "Avoid: text, watermark", ...)
- **Parallel Generation** - Multiple images at once with per-job `CODEX_HOME` isolation

### nanobanana Skill

AI image generation using Google Gemini Nano Banana 3 (Pro / 2.1 / 2 selectable with `--model`):

- **Text-to-Image** - Generate images from text prompts
- **Image Editing** - Transform existing images with natural language instructions (up to 14 references)
- **Aspect Ratios** - 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9, plus 1:4, 4:1, 1:8, 8:1
- **High Resolution** - 1K, 2K, 4K, and 8K output (custom `WIDTHxHEIGHT` on Vertex AI)
- **Transparent Background** - Native PNG alpha for stickers, logos, and cut-outs
- **Hard-mask Editing** - Pixel-locked inpainting with a black/white PNG mask
- **Layer Decomposition** - Split an image into 3-6 full-canvas RGBA layers
- **Upscaling / SVG** - Direct upscaling to 2K-8K and editable SVG output
- **Thinking Levels / Grounding** - `minimal` / `medium` / `high`, Google Search and Image Search
- **Batch Generation** - Generate multiple images with parallel execution support
- **Prompt Reference** - Built-in prompt templates and best practices

### lyria Skill

AI music generation and editing using Google Gemini Lyria (Lyria 4 / Lyria 3.5 / Lyria 3 Clip):

- **Lyria 4 by Default** - 45 s to 5 min songs at 48 kHz with a timestamped song plan and lyrics
- **Audio Reference** - Turn an instrumental loop, stem, or groove into a full song
- **Multi-turn Editing** - Extend, inpaint a time range, replace / insert sections, rewrite or translate lyrics, isolate / remove / add / swap stems, genre change (chained via sidecar JSON)
- **Smart Routing** - Lyria 3 Clip for 30 s clips, loops, and jingles (Lyria 4 starts at ~45 s); Lyria 3.5 for image-to-music (Lyria 4 has no image input)
- **Prompt Controls** - Duration, BPM, key, instrumental, and custom lyrics files
- **Output Formats** - MP3 (default) and WAV 48 kHz (Lyria 4)
- **Prompt Reference** - Genre templates, song-plan structure, audio-reference and edit recipes

### gemini-tts Skill

AI text-to-speech (read-aloud) using Google Gemini 3.8 TTS:

- **Auto Model Selection** - Gemini 3.8 Flash TTS for expressive narration / dialogue, Gemini 3.8 Flash-Lite TTS for long-form / bulk read-aloud (`--flash` / `--lite` to override)
- **Auto Mode Detection** - Single-speaker narration for plain text, multi-speaker for 2-person dialogue
- **30 Prebuilt Voices** - Choose by characteristic (bright, warm, firm, youthful, etc.)
- **Multi-speaker Dialogue** - Maps `Name:` labels to distinct voices (up to 2 speakers)
- **Style Control** - Structured styles (`--style`, per-speaker `--speaker-style`) and inline vocal tags (`<sigh>`, `<laughs>`)
- **Flexible Input** - Read from a command argument or a text file (`-f`)
- **WAV Output** - 16-bit, 24 kHz mono WAV (PCM auto-wrapped)
- **Voice Reference** - Built-in voice list and style / audio-tag guide

### gemini-omni Skill

AI video generation and editing with audio using Google Gemini Omni Flash (`gemini-omni-1.1-flash`) via the Interactions API:

- **One Model, Many Modes** - Text-to-video, image-to-video, first/last frame interpolation, and subject reference (up to 10 images), inferred from the inputs
- **Edit & Extend** - Edit an uploaded clip ("make it anime") or extend it (+~10s per turn, up to 40s)
- **Multi-turn Editing** - Keep refining a generated video with `--previous` ("Keep everything else the same.")
- **Native Audio & Text** - Speech, music, and sound effects in the clip; legible on-screen text
- **Both Platforms** - Gemini Developer API (`GEMINI_API_KEY`) or Vertex AI (`GOOGLE_CLOUD_PROJECT`)
- **Output Control** - 16:9 / 9:16, 360p-4k (1080p / 4k via URI delivery)
- **Prompt Reference** - Built-in prompt guide (single shot, audio, timing, text, editing, extension)

### veo Skill

AI video generation using Google Veo 3.1 on Vertex AI:

- **GA Default** - Uses the GA Veo 3.1 Fast model (`veo-3.1-fast-generate-001`); the premium (`--pro`) and cheapest Lite (`--lite`, Preview) models are opt-in
- **Vertex AI Only** - The Gemini Developer API no longer serves Veo (the `veo-3.1-*-generate-preview` models were shut down on 2026-10-22)
- **Text-to-Video** - Generate clips from a text prompt
- **Image-to-Video** - Animate a starting frame, with an optional last-frame constraint
- **Cinematic Control** - Aspect ratio (16:9 / 9:16), resolution (720p / 1080p, 4k on Pro), 4-8s duration
- **Batch** - Generate 1-4 video variations per request
- **Async Handling** - Submits the long-running job and polls until the `.mp4` is ready
- **Prompt Reference** - Built-in camera-movement vocabulary and prompt templates

### video-composer Skill

Orchestrated rich video production with React Remotion, combining the other media skills:

- **Skill Orchestration** - Drives nanobanana (images), gemini-omni (clips; veo as fallback), lyria (BGM), and gemini-tts (narration) on one timeline
- **Approval Gate** - Returns a scene-by-scene composition plan and waits for approval before generating anything
- **Data-driven Remotion** - Scaffolds a fresh TypeScript Remotion project whose timeline is described entirely by `props.json` (scenes, Ken Burns, captions, transitions, voiceover, BGM)
- **Multimodal Self-Review** - Renders, extracts still frames, visually inspects them against a rubric, and iterates autonomously until the quality bar is met
- **Graceful Degradation** - Detects missing sibling skills and prompts installation (for standalone installs) or falls back to documented alternatives

### neon-tech-visuals Skill

Abstract neon tech videos made entirely from code (no generative image/video AI):

- **GLSL Ray Marching** - Glossy dark structures covered in glowing circuit patterns, with reflections, fog, and light spill
- **Bundled Scenes** - `tunnel`, `city`, and `core`; new subjects can be added as a short scene file
- **Lens & Finish** - Camera-driven motion blur, fisheye, chromatic aberration, mip-based bloom, ACES tone mapping
- **Original Soundtrack** - BPM-synced electronic track synthesized with numpy from the seed (`drive` / `ambient`)
- **Config-driven** - Palettes, speed, warp, density, aspect ratio (16:9 / 9:16 / 1:1), and quality presets (`standard` / `high` / `max`)
- **Preview Loop** - Half-resolution contact sheet, resumable time-boxed rendering, and brightness / loudness checks on the final MP4

### live-photo Skill

Turn a video into an iPhone Live Photo for a moving lock screen wallpaper (macOS):

- **Video to Live Photo** - Trims a clip and writes a HEIC + MOV pair that iOS recognizes as one Live Photo
- **Wallpaper Motion** - Re-encodes to 60 fps HEVC (VideoToolbox frame interpolation for 24/30 fps sources) and writes the `live-photo-info` / `still-image-time` metadata tracks iOS checks before allowing lock screen motion
- **No Extra Packages** - Everything after the ffmpeg trim runs on macOS AVFoundation / VideoToolbox / ImageIO through a small Swift script
- **Lock Screen Ready** - `--portrait` center-crops to 1080x1920; key photo time and clip range are configurable
- **Create from a Subject** - Optionally generates a photoreal still with nanobanana and animates it with gemini-omni
- **Delivery Guide** - Verification commands and AirDrop / lock screen setup steps

### skill-packager Skill

Package a skill directory into a distributable `.skill` archive:

- **One-shot Packaging** - Zips `~/.claude/skills/<skill-name>/` into `~/Desktop/<skill-name>.skill`
- **Pre-flight Inspection** - Lists every file to be included so users can spot credentials, large binaries, or local-only configs before shipping
- **Cache Exclusion** - Automatically excludes `__pycache__/`, `*.pyc`, and `.DS_Store`
- **ASCII-safe Check** - Reminds users to rename non-ASCII filenames (Claude Desktop rejects them)
- **Size Verification** - Reports the final archive path and size for sanity checking

## MCP Servers

Pre-configured MCP (Model Context Protocol) servers:

| Server | Description |
|--------|-------------|
| [chrome-devtools](https://www.npmjs.com/package/chrome-devtools-mcp) | Browser automation, screenshots, and DevTools interaction |
| [aws-knowledge](https://awslabs.github.io/mcp/) | AWS documentation search, regional availability, and API reference |
| [google-developer-knowledge](https://developers.google.com/) | Google APIs documentation |
| [context7](https://context7.com/) | Up-to-date library documentation lookup |
| [drawio](https://www.npmjs.com/package/@drawio/mcp) | Diagram creation and editing (draw.io) |
| [backlog](https://www.npmjs.com/package/backlog-mcp-server) | Backlog project management integration |

## Installation

### Adding the Marketplace

Add to your Claude Code settings file (`~/.claude/settings.json`):

```json
{
  "extraKnownMarketplaces": {
    "claude-code-config": {
      "source": { "source": "github", "repo": "danishi/claude-code-config" }
    }
  }
}
```

Or add directly via Claude Code command:

```bash
claude marketplace add https://github.com/danishi/claude-code-config
```

### Installing Plugins

List available plugins:
```bash
claude plugin list
```

Install a specific plugin:
```bash
claude plugin install danishi
claude plugin install pdf-editor
claude plugin install codex-imagegen
claude plugin install nanobanana
claude plugin install lyria
claude plugin install gemini-tts
claude plugin install gemini-omni
claude plugin install veo
claude plugin install video-composer
claude plugin install neon-tech-visuals
claude plugin install live-photo
claude plugin install skill-packager
```

### Installing Skills Directly

You can also install individual skills using the `npx skills` command:

```bash
npx skills add danishi/claude-code-config --skill codex-imagegen
npx skills add danishi/claude-code-config --skill nanobanana
npx skills add danishi/claude-code-config --skill lyria
npx skills add danishi/claude-code-config --skill gemini-tts
npx skills add danishi/claude-code-config --skill gemini-omni
npx skills add danishi/claude-code-config --skill veo
npx skills add danishi/claude-code-config --skill video-composer
npx skills add danishi/claude-code-config --skill neon-tech-visuals
npx skills add danishi/claude-code-config --skill live-photo
npx skills add danishi/claude-code-config --skill pdf-editor
npx skills add danishi/claude-code-config --skill skill-packager
```

## Usage

### danishi Plugin

**Document Review Command:**
```bash
/review-spec-doc <input-file-path> <output-file-path|auto>
```

Example:
```bash
/review-spec-doc ./docs/specification.md auto
```

### pdf-editor Plugin

**Using the Specialized Agent:**
```bash
# Start the pdf-operator agent interactively
claude agent start pdf-operator

# Or run a one-off PDF operation
claude agent run pdf-operator "Delete pages 2-4 from document.pdf and save as output.pdf"
```

**Direct Skill Usage:**
You can also use Claude Code's natural language interface to perform PDF operations:
```
"Delete pages 2-4 from document.pdf"
"Rotate all pages in file.pdf by 90 degrees"
"Merge file1.pdf and file2.pdf into combined.pdf"
"Split document.pdf into individual pages"
```

**Requirements:**
```bash
pip install pypdf
```

### codex-imagegen Skill

**Prerequisites:**
```bash
# Codex CLI must be installed (any one of the following)
curl -fsSL https://chatgpt.com/codex/install.sh | sh  # Mac / Linux
brew install --cask codex                               # Homebrew
npm install -g @openai/codex                            # npm

# A ChatGPT account login is required. The stored token expires in ~10 hours,
# and an expired token shows up as a model 404 - re-login when that happens.
codex login
```

**Usage (ask Claude Code in natural language):**
```
"Generate an image of a cute golden retriever puppy"
"Make a diagram from design.md"
"Change the sky in hero.png to a sunset"
```

Claude Code builds the `codex exec` call itself - there is no wrapper script:

```bash
cd <output_dir>
codex exec --sandbox workspace-write --skip-git-repo-check "<instruction>" < /dev/null
```

Style, aspect ratio, and negative prompts are expressed inside the instruction
(e.g. `Style: watercolor painting. ... Use a wide landscape composition (16:9
aspect ratio). Avoid: text, watermark.`).

The Bash tool call must run with Claude Code's sandbox disabled
(`dangerouslyDisableSandbox: true`): the sandbox blocks the network path used by
`image_gen`, so image calls fail with `connection failed: error sending request`
while plain-text `codex exec` calls still succeed.

See [skills/codex-imagegen/SKILL.md](skills/codex-imagegen/SKILL.md) for full documentation and options.

### nanobanana Skill

**Prerequisites:**
```bash
pip install -U "google-genai>=3.8.0" pillow
export GEMINI_API_KEY="your-api-key"  # Get from https://aistudio.google.com/apikey
```

**Generate an image:**
```bash
python3 <skill_dir>/scripts/generate.py "a cute robot mascot, pixel art style" -o robot.png
```

**Edit an existing image:**
```bash
python3 <skill_dir>/scripts/generate.py "make the background blue" -i input.jpg -o output.png
```

**Transparent sticker / layers / upscale (Nano Banana 3):**
```bash
python3 <skill_dir>/scripts/generate.py "die-cut sticker of a cat" --background transparent -o cat.png
python3 <skill_dir>/scripts/generate.py "split into layers" -i poster.png --layers 4 -o poster.png
python3 <skill_dir>/scripts/generate.py --upscale -i small.jpg --size 4K -o big.png
```

**Batch generation:**
```bash
python3 <skill_dir>/scripts/batch_generate.py "pixel art logo" -n 20 -d ./logos -p logo
```

See [skills/nanobanana/SKILL.md](skills/nanobanana/SKILL.md) for full documentation and options.

### lyria Skill

**Prerequisites:**
```bash
pip install google-genai
export GEMINI_API_KEY="your-api-key"  # Get from https://aistudio.google.com/apikey
```

**Generate a song (Lyria 4):**
```bash
python3 <skill_dir>/scripts/generate.py "lofi hip hop, mellow piano, rainy night" -o track.mp3
```

**Build a song from an instrumental clip:**
```bash
python3 <skill_dir>/scripts/generate.py "full funk song on this groove, slap bass, male vocals" --audio drums.wav -o funk.mp3
```

**Edit the track (uses the `track.json` sidecar written next to the audio):**
```bash
python3 <skill_dir>/scripts/generate.py "Extend the end by 30 seconds with a final chorus" --edit-from track.json -o track_v2.mp3
```

**Short clip / jingle (routes to Lyria 3 Clip) and image-to-music (routes to Lyria 3.5):**
```bash
python3 <skill_dir>/scripts/generate.py "upbeat synthwave jingle, 80s" -o jingle.mp3
python3 <skill_dir>/scripts/generate.py "soundtrack for this photo" --image beach.jpg -o beach.mp3
```

See [skills/lyria/SKILL.md](skills/lyria/SKILL.md) for full documentation and options.

### gemini-tts Skill

**Prerequisites:**
```bash
pip install -U google-genai
export GEMINI_API_KEY="your-api-key"  # Get from https://aistudio.google.com/apikey
```

**Read text aloud (single voice):**
```bash
python3 <skill_dir>/scripts/generate.py "Have a wonderful day!" --voice Puck -o hello.wav
```

**Read a file with a style:**
```bash
python3 <skill_dir>/scripts/generate.py -f article.txt --style "calm and slow" -o article.wav
```

**Bulk / long-form read-aloud with Flash-Lite:**
```bash
python3 <skill_dir>/scripts/generate.py -f book.txt --lite -o book.wav
```

**Multi-speaker dialogue (auto-detected from `Name:` labels):**
```bash
python3 <skill_dir>/scripts/generate.py -f dialogue.txt --speaker "Taro:Kore" --speaker "Hanako:Puck" -o conversation.wav
```

See [skills/gemini-tts/SKILL.md](skills/gemini-tts/SKILL.md) for full documentation and options.

### gemini-omni Skill

**Prerequisites:**
```bash
pip install -U google-genai  # needs client.interactions (2.x)
export GEMINI_API_KEY="your-api-key"  # or GOOGLE_CLOUD_PROJECT for Vertex AI
```

**Generate a video with sound:**
```bash
python3 <skill_dir>/scripts/generate.py "Continuous single shot of a cat on a sunny windowsill. Sound: birds. No dialogue." -o cat.mp4
```

**Edit it conversationally, then extend it:**
```bash
python3 <skill_dir>/scripts/generate.py "Make it claymation. Keep everything else the same." --previous cat.mp4 -o cat_clay.mp4
python3 <skill_dir>/scripts/generate.py "Extend this video: the cat jumps down" --previous cat_clay.mp4 -o cat_long.mp4
```

**Animate an image / edit your own clip:**
```bash
python3 <skill_dir>/scripts/generate.py "Bring this photo to life, slow orbit" -i product.png -o product.mp4
python3 <skill_dir>/scripts/generate.py "Make this video anime" --video clip.mp4 -o clip_anime.mp4
```

See [skills/gemini-omni/SKILL.md](skills/gemini-omni/SKILL.md) for full documentation and options.

### veo Skill

**Prerequisites:**
```bash
pip install google-genai
export GOOGLE_CLOUD_PROJECT="your-project-id"  # Vertex AI only (Veo is not on the Gemini Developer API)
gcloud auth application-default login
```

**Generate a video (GA Fast model by default):**
```bash
python3 <skill_dir>/scripts/generate.py "a cat surfing a wave, cinematic lighting" -o cat.mp4
```

**Animate an image (image-to-video):**
```bash
python3 <skill_dir>/scripts/generate.py "gentle breeze, leaves drifting" -i start.jpg -o anim.mp4
```

**Use the premium model explicitly (1080p):**
```bash
python3 <skill_dir>/scripts/generate.py "epic drone shot over mountains" --pro --resolution 1080p -o drone.mp4
```

See [skills/veo/SKILL.md](skills/veo/SKILL.md) for full documentation and options.

### video-composer Skill

**Prerequisites:**
```bash
# Node.js >= 18 (Remotion bundles its own ffmpeg)
node -v
# Sibling media skills + API access (GEMINI_API_KEY or Vertex AI; the veo fallback needs Vertex AI)
export GEMINI_API_KEY="your-api-key"
```

**Trigger with natural language:**
```
"Create a 30-second 16:9 promo video about our new app, with narration and upbeat BGM"
"Make a vertical social clip from these three points"
```

The skill first checks that the sibling skills (nanobanana / gemini-omni or veo / lyria / gemini-tts) are installed (and prompts to install any that are missing), then returns a scene-by-scene composition plan for your approval. After approval it generates the assets, composes them in a scaffolded Remotion project, runs a multimodal self-review loop, and delivers the finished `.mp4`.

```bash
# Check sibling skill availability
python3 <skill_dir>/scripts/check_skills.py
```

See [skills/video-composer/SKILL.md](skills/video-composer/SKILL.md) for full documentation and the workflow.

### neon-tech-visuals Skill

**Prerequisites:**
```bash
# Node.js + Playwright (Chromium renders the shaders; uses the GPU if available, SwiftShader otherwise)
npm i playwright
# Python with numpy / scipy, and ffmpeg
pip install numpy scipy
```

**Trigger with natural language:**
```
"Make a neon cyber tunnel video for an event opening"
"Create a looping tech background video for an LT, magenta palette"
```

**Or drive the scripts directly with a `config.json`:**
```bash
python3 <skill_dir>/scripts/build.py preview config.json work   # 6-frame contact sheet
python3 <skill_dir>/scripts/build.py render  config.json work   # repeat until all frames are done
python3 <skill_dir>/scripts/build.py finish  config.json work out.mp4
```

See [skills/neon-tech-visuals/SKILL.md](skills/neon-tech-visuals/SKILL.md) for full documentation and options.

### live-photo Skill

**Prerequisites:**
```bash
# macOS with ffmpeg and the Swift toolchain
brew install ffmpeg
xcode-select --install
```

**Trigger with natural language:**
```
"Turn this video into a Live Photo"
"Make a moving lock screen wallpaper of a campfire"
```

**Or run the script directly:**
```bash
bash <skill_dir>/scripts/make_live_photo.sh -i src.mp4 -n Campfire -s 2.0 -d 2.5 -k 1.0 --portrait
```

AirDrop the resulting `IMG_<name>.HEIC` and `IMG_<name>.MOV` to the iPhone together so Photos saves them as a single Live Photo.

See [skills/live-photo/SKILL.md](skills/live-photo/SKILL.md) for full documentation and options.

### skill-packager Skill

**Trigger with natural language:**
```
"Package the nanobanana skill into a .skill file"
"Bundle my live-photo skill for distribution"
```

Claude will list the files to be included, exclude caches and OS metadata, and create `~/Desktop/<skill-name>.skill`. The resulting archive is ready to share or install via Claude Desktop.

See [skills/skill-packager/SKILL.md](skills/skill-packager/SKILL.md) for full documentation and options.

## Project Settings

This repository also serves as a personal reference for Claude Code configuration. `.claude/settings.json` is written as the content of `~/.claude/settings.json` (user scope), so it deliberately includes keys that only take effect from user settings:

- **CLAUDE.md** - Project principles (MCP-first approach, language settings, quality standards)
- **Auto mode** - `permissions.defaultMode: "auto"` lets the background classifier approve safe actions. There are no blanket `Bash` / `Edit` allow rules, so every shell command and file edit is actually classified, and `autoMode.classifyAllShell` routes shell commands through the classifier even when a user-level allow rule matches. Note: `"auto"` and `autoMode` are honored only from `~/.claude/settings.json` (or managed settings), not from a project's `.claude/settings.json`
- **Sandbox** - `sandbox.enabled` runs Bash under OS-level filesystem and network isolation (Seatbelt on macOS, bubblewrap + socat on Linux/WSL2). `Read(...)` deny rules are merged into the sandbox read policy, so `cat .env` is blocked the same way as the Read tool
- **Permissions** - Three tiers: `allow` for read-only tools and documentation MCP servers, `ask` for outward-facing or irreversible actions (publishing, `terraform apply`, Backlog writes, arbitrary JS in the browser), `deny` for secrets, system paths, privilege escalation, and destructive commands
- **Hooks** - macOS sound/notification hooks for permission requests (`Notification`) and task completion (`Stop`)
- **Status Line** - Custom status bar showing model, branch, context usage, rate limits, an optional Fable weekly usage segment, cost, and line changes. The usage segment is produced by [`.claude/statusline-fable-usage.sh`](.claude/statusline-fable-usage.sh), which reads the OAuth token from the macOS Keychain and caches the result for 60 seconds; copy it to `~/.claude/statusline-fable-usage.sh` (the status line resolves it under `${CLAUDE_CONFIG_DIR:-$HOME/.claude}`) and the segment is simply omitted when the script is missing or the API is unreachable
- **Plugins & Marketplaces** - `enabledPlugins` and `extraKnownMarketplaces` declare the plugin set and where each marketplace is fetched from, so a fresh machine resolves them without manual `claude marketplace add`

## Related Resources

- [Claude Code Documentation](https://docs.anthropic.com/en/docs/claude-code)
- [Agent Plugins for AWS](https://github.com/awslabs/agent-plugins/tree/main)
- [Agent Skills for Google products and technologies](https://github.com/google/skills)
- [Databricks AI Dev Kit Skills](https://github.com/databricks-solutions/ai-dev-kit/tree/main/databricks-skills)

## License

This is a personal configuration repository. Feel free to reference or fork for your own use.
