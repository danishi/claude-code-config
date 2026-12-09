# Nano Banana Prompt Reference

## Prompt Structure

A good prompt typically includes:
1. **Subject** - What to generate
2. **Style** - Artistic style or aesthetic
3. **Details** - Lighting, colors, composition
4. **Quality** - Resolution hints, professional quality

## Categories

### Pixel Art / 8-bit

```
Pixel art {subject}, 8-bit retro style, limited color palette,
crisp pixels, nostalgic video game aesthetic
```

**Examples:**
```
Pixel art robot mascot, 8-bit style, blue and orange colors,
friendly expression, transparent background

Pixel art landscape, retro video game style, sunset colors,
16-bit era aesthetic, side-scrolling game background

Pixel art food icons, 8-bit style, bright colors,
game UI elements, clean pixel edges
```

### Photorealistic

```
Professional photograph of {subject}, {lighting} lighting,
{lens} lens, high resolution, sharp focus, {mood}
```

**Examples:**
```
Professional product photo of wireless headphones on marble surface,
soft studio lighting, 85mm lens, high resolution, minimalist background

Portrait photograph of elderly craftsman in workshop,
natural window lighting, 50mm lens, shallow depth of field,
warm tones, documentary style

Aerial photograph of coastal city at golden hour,
drone perspective, dramatic lighting, high dynamic range
```

### Digital Art / Illustration

```
Digital illustration of {subject}, {style} style,
{colors} color palette, {mood} atmosphere
```

**Examples:**
```
Digital illustration of enchanted forest, fantasy art style,
purple and teal color palette, mystical atmosphere,
detailed foliage, magical creatures

Character concept art, cyberpunk style, neon lighting,
futuristic armor design, dynamic pose, professional quality

Children's book illustration, whimsical style, pastel colors,
friendly animals in meadow, soft edges, storybook quality
```

### Minimalist / Flat Design

```
Minimalist {subject}, flat design, {colors},
clean lines, simple shapes, modern aesthetic
```

**Examples:**
```
Minimalist logo design, geometric mountain shape,
blue gradient, flat design, vector style, clean edges

Minimalist app icon, flat design, single color,
simple shape, rounded corners, iOS style

Minimalist infographic elements, flat icons,
corporate blue palette, clean vector style
```

### 3D / Isometric

```
3D render of {subject}, isometric view, {style},
soft shadows, {colors}, clean background
```

**Examples:**
```
3D isometric office workspace, low poly style,
pastel colors, soft shadows, cute aesthetic

3D render of floating island, isometric perspective,
fantasy environment, vibrant colors, game asset style

Isometric city block, architectural visualization,
modern buildings, clean lines, professional render
```

### Abstract / Artistic

```
Abstract {subject}, {style} style, {colors},
{texture}, artistic composition
```

**Examples:**
```
Abstract fluid art, vibrant colors, marble texture,
flowing shapes, high contrast, contemporary style

Abstract geometric pattern, bauhaus style,
primary colors, sharp edges, modernist aesthetic

Abstract landscape, impressionist style,
soft brushstrokes, dreamy atmosphere, oil painting texture
```

## Aspect Ratio Guidelines

| Ratio | Use Case | Prompt Tip |
|-------|----------|------------|
| 1:1 | Icons, avatars, social posts | "square format, centered composition" |
| 16:9 | Banners, YouTube thumbnails | "wide format, horizontal composition" |
| 9:16 | Phone wallpapers, stories | "vertical format, portrait orientation" |
| 21:9 | Cinematic, ultra-wide | "cinematic aspect ratio, panoramic view" |
| 4:3 | Presentations, traditional | "standard format, classic composition" |
| 2:3 | Portrait photos | "portrait orientation, full body framing" |
| 4:1 / 8:1 | Header banners, panoramas, timelines (NB3) | "ultra-wide panorama, content spread left to right" |
| 1:4 / 1:8 | Vertical scrolls, skyscraper ads, long infographics (NB3) | "tall vertical layout, sections stacked top to bottom" |

## Quality Modifiers

**Resolution hints:**
- "high resolution"
- "4K quality"
- "ultra detailed"
- "sharp focus"
- "crisp details"

**Professional quality:**
- "professional photograph"
- "studio quality"
- "commercial grade"
- "publication ready"

**Style consistency:**
- "consistent style"
- "cohesive aesthetic"
- "unified color palette"
- "matching visual language"

## Avoiding Unwanted Elements

Describe what you want clearly instead of using negation:

- Instead of "no text" -> "clean image without text, pure visual"
- Instead of "no people" -> "empty scene, unpopulated environment"
- Instead of "not blurry" -> "sharp focus, crisp details, high clarity"

## Nano Banana 3 Feature Recipes

### Transparent background (`--background transparent`)

Describe only the subject and its edges. Do not mention a background color,
"white background", "isolated on white" or "checkerboard" (the model may paint them).

```
Die-cut sticker of a smiling shiba inu, thick white outline,
bold flat colors, clean edges
```

```
Glass bottle of perfume with soft reflections and a subtle drop shadow
```

Semi-transparent materials (glass, smoke, hair) keep partial alpha.

### Hard-mask editing (`-i base.png --mask mask.png`)

The mask is a same-size PNG: **white = change, black = keep**. Describe only
what should appear inside the white area and how it should blend.

```
A red vintage sports car parked at the curb, matching the street's
afternoon lighting and shadows
```

```
Remove the person and fill with the continuing brick wall and sidewalk
```

Without a mask file, an informal alternative is to send the clean image plus a
copy with the area painted red, and ask to edit "the area marked in red"
(not pixel-locked).

### Layer decomposition (`--layers N`)

The script appends the layer instruction; add what each layer should contain
for more control. Layer 0 is the background, then front-most elements last.

```
Movie poster: layer for the sky and city background, layer for the hero
character, layer for the title text "NIGHT RUN", layer for the credits block
```

Combine with `--thinking high` for cleaner separation of text and objects.

### Editable SVG (`--svg`)

Best for logos, icons, diagrams and flat illustrations. Ask explicitly for
editable text and simple shapes.

```
Flat vector logo for "ACME Coffee": coffee cup icon with steam,
wordmark as editable text, two colors (#3B2F2F, #F2C14E)
```

### Upscaling (`--upscale -i image --size 4K`)

No prompt is sent. Use it to finish a good 1K/2K draft at 4K or 8K instead of
regenerating at a high size (cheaper iteration: draft at 1K, upscale the winner).

### Thinking levels (`--thinking`)

| Level | Use |
|---|---|
| `minimal` | Icons, simple assets, large batches (fastest) |
| `medium` | Default; most images |
| `high` | Infographics, dense text, multi-subject scenes, layers |

## Batch Generation Tips

1. **Keep core prompt consistent** - Same subject and style
2. **Vary specific details** - Colors, poses, backgrounds
3. **Use numbered batches** - Track which prompts work best
4. **Iterate on winners** - Refine prompts that produce good results
