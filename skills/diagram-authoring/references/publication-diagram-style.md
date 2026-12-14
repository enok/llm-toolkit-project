---
title: Publication diagram style
tags: [diagrams, mermaid, svg, publication, github, readme, article, carousel, pdf, palette, class-diagram, sequence, flowchart, hexagonal, ports-and-adapters, hand-layout]
---

# Publication diagram style

Use this reference for teaching and explainer diagrams that are read in a GitHub README and as a PNG inside an article or social post: class, sequence, and flowchart views of a pattern, a use case, or a small design. The look is reference-driven: white canvas, flat saturated fills, one hue per role, dark borders, UML-style compartments, written relationship labels.

Scope. Architecture views (C4 component, AWS topology, runtime sequence for a system) keep following `deterministic-diagram-system.md`, including its 5-colour gate. This profile is a repo-level theme standard for publication diagrams: a single diagram uses only the roles it needs (usually 3-5), never a colour outside the table below. Export gates from `diagram-export-quality.md` and the image quality check still apply; judge the final PNG at its destination width (section 4). Mermaid is the default source; a figure whose automatic layout cannot meet the bar is laid out by hand as SVG (section 10).

## Contents

- [1. Init line](#1-init-line)
- [2. Role palette](#2-role-palette)
- [3. Grammar per diagram type](#3-grammar-per-diagram-type)
- [4. Legibility and layout](#4-legibility-and-layout)
- [5. GitHub inline Mermaid compatibility](#5-github-inline-mermaid-compatibility)
- [6. Ports-and-adapters (hexagonal) views: hand-authored SVG](#6-ports-and-adapters-hexagonal-views-hand-authored-svg)
- [7. Pilot first](#7-pilot-first)
- [8. Optional render step (PNG for articles and social posts)](#8-optional-render-step-png-for-articles-and-social-posts)
- [9. Carousel pages (HTML to PDF and PNG)](#9-carousel-pages-html-to-pdf-and-png)
- [10. Hand-laid-out figures (SVG on a fixed grid)](#10-hand-laid-out-figures-svg-on-a-fixed-grid)

## 1. Init line

Every `.mmd` source starts with exactly this one line (copy verbatim).

```text
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "Arial, Helvetica, sans-serif", "fontSize": "20px", "background": "#FFFFFF", "primaryColor": "#FFFFFF", "primaryBorderColor": "#1B1F23", "primaryTextColor": "#1B1F23", "secondaryColor": "#FDDCB5", "tertiaryColor": "#F5F7FA", "lineColor": "#3D4650", "textColor": "#1B1F23", "mainBkg": "#FFFFFF", "nodeBorder": "#1B1F23", "clusterBkg": "#F5F7FA", "clusterBorder": "#9AA5B1", "edgeLabelBackground": "#FFFFFF", "noteBkgColor": "#FFF6D6", "noteBorderColor": "#B8860B", "noteTextColor": "#1B1F23", "actorBkg": "#B8E2B4", "actorBorder": "#2F6B35", "actorTextColor": "#1B1F23", "actorLineColor": "#7A8794", "signalColor": "#3D4650", "signalTextColor": "#1B1F23", "labelBoxBkgColor": "#F5F7FA", "labelBoxBorderColor": "#7A8794", "labelTextColor": "#1B1F23", "loopTextColor": "#1B1F23", "activationBkgColor": "#DDEFDB", "activationBorderColor": "#2F6B35", "sequenceNumberColor": "#FFFFFF", "classText": "#1B1F23"}, "flowchart": {"curve": "linear", "nodeSpacing": 50, "rankSpacing": 60, "padding": 16, "htmlLabels": false}, "sequence": {"actorMargin": 50, "messageMargin": 38, "boxMargin": 10, "noteMargin": 10, "mirrorActors": false, "useMaxWidth": false}, "class": {"padding": 12, "htmlLabels": false}, "fontFamily": "Arial, Helvetica, sans-serif"}}%%
```

- Font: the committed source says Arial. GitHub's viewer clipped the last characters of every label when the init named a font viewers do not have (Mermaid measured the fallback wrongly). Put a nicer font in only at PNG render time (section 8). `fontFamily` appears twice; a render-time swap must replace both.
- Text size: `fontSize` 20px is the floor; never lower it and never use `<small>` or tiny labels. `htmlLabels: false` keeps labels as SVG text, which survives GitHub and PNG export.
- Text colour is always `#1B1F23`; the canvas is white (`-b white` when rendering).

## 2. Role palette

Use these names and values exactly. A role is a meaning, not a decoration.

| Role | Meaning | Fill | Stroke |
| --- | --- | --- | --- |
| `context` | Owner: Context, use case, the object that holds the abstraction | `#B8E2B4` | `#2F6B35` |
| `strategy` | Abstraction: interface, strategy, port | `#FDDCB5` | `#B35C0F` |
| `concrete` | Implementers: concrete strategies, adapters | `#F7B267` | `#B35C0F` |
| `adhoc` | Lambda or function implementers, experiments (dashed) | `#FFF1D6` | `#B35C0F` |
| `data` | Value objects, configuration, stores | `#BBDDF7` | `#1F5FA8` |
| `external` | Systems outside the boundary (dashed) | `#FFFFFF` | `#3D4650` |
| `danger` | Fallback, error, breaker open | `#F9C5C0` | `#A5222B` |
| `client` | Callers | `#FFFFFF` | `#1B1F23` |

```text
classDef context fill:#B8E2B4,stroke:#2F6B35,stroke-width:2.5px,color:#1B1F23
classDef strategy fill:#FDDCB5,stroke:#B35C0F,stroke-width:2.5px,color:#1B1F23
classDef concrete fill:#F7B267,stroke:#B35C0F,stroke-width:2.5px,color:#1B1F23
classDef adhoc fill:#FFF1D6,stroke:#B35C0F,stroke-width:2.5px,stroke-dasharray:6 4,color:#1B1F23
classDef data fill:#BBDDF7,stroke:#1F5FA8,stroke-width:2.5px,color:#1B1F23
classDef external fill:#FFFFFF,stroke:#3D4650,stroke-width:2px,stroke-dasharray:6 4,color:#1B1F23
classDef danger fill:#F9C5C0,stroke:#A5222B,stroke-width:2.5px,color:#1B1F23
classDef client fill:#FFFFFF,stroke:#1B1F23,stroke-width:2.5px,color:#1B1F23
```

Subgraph panels: `style SG fill:#F5F7FA,stroke:#7A8794,stroke-width:2px,stroke-dasharray:8 5` (dashed grey group outline). Add a one-line colour key under every class diagram in the surrounding Markdown, for example `Green = context, light orange = abstraction, orange = implementers, blue = data, white dashed = external, red = failure`.

## 3. Grammar per diagram type

Verified with mermaid-cli 11.16: all three grammars below render with the init line and palette above.

### classDiagram

- Colour with one `style ClassName <fill/stroke/stroke-width/stroke-dasharray from the palette>` line per class; omit `color:`. `cssClass` and `class X:::role` did not colour boxes.
- Annotations (`<<interface>>`, `<<lambda>>`) go on their own line inside the class body; on a member line they render as `<>`.
- Keep at most 4 members per class. Mermaid draws an empty attributes compartment when a class has only methods (and an empty methods compartment when it has only attributes), which reads as broken. Give every class at least one attribute and one method, or accept the empty band knowingly.
- Layout: `direction TB`; Client at the top, abstraction in the middle, implementers in one row below.
- Relationships always carry a written label: `Context o-- Strategy : has-a` (aggregation), `Strategy <|.. Concrete : implements` (realisation, dashed), `Child --|> Parent : extends`, `Client ..> Context : uses`, `Client ..> Concrete : creates`, composition `A *-- B : owns`. Add multiplicities (`"1" o-- "*"`) only where they explain something. A `note` is allowed for the one-line idea.

```text
classDiagram
    direction TB
    class Context {
        -strategy Strategy
        +run() Result
    }
    class Strategy {
        <<interface>>
        +execute(input) Result
    }
    Context o-- Strategy : has-a
    style Context fill:#B8E2B4,stroke:#2F6B35,stroke-width:2.5px
    style Strategy fill:#FDDCB5,stroke:#B35C0F,stroke-width:2.5px
```

### sequenceDiagram

- Start with `autonumber`. Participants are plain; they all take the green actor colour from the init. Use short participant ids (avoid `x`/`X` with the `+`/`-` activation shorthand).
- Phases: `rect rgb(245,247,250)` wrapping `Note over A,Z: 1 · Title`, then the calls. Do not combine `box` with `rect` (the rect overdraws the box edge); use one or the other.
- `activate`/`deactivate` (or `+`/`-`) on the object that delegates; solid `->>` calls, dashed `-->>` returns; labels short.

### flowchart

- Apply roles with `class A,B concrete;` plus the `classDef` lines. Shapes carry meaning: rounded `(...)` components, stadium `([...])` start/end and callers, hexagon `{{...}}` ports and interfaces, rhombus `{...}` decisions, cylinder `[(...)]` stores. Quote every label with punctuation: `A["Port: Repository"]`.
- Edge weight carries meaning and nothing else: thick `==>` only for the main request path, thin `-->` for the rest, dashed `-.->` for configuration or "implemented by". Edge labels are role words ("implemented by", "injects", "on error").
- At most about 12 nodes, labels 5 words or fewer (28 characters).
- The shape of the layout decides legibility. Measured in a sandbox render with mermaid-cli 11.16 at scale 2 (2026-10-07): a 7-node chain top-to-bottom rendered 608x1436 (2.4:1, too tall); an 8-node left-to-right layout with a two-way fan-out rendered 1568x226 (6.9:1, a strip whose text was also shrunk by the page-width cap in section 4); a top-to-bottom fan-out (caller, use case, two ports, two adapters, two targets) rendered 846x1140 (1:1.35, passes). Fan out, fold into ranks, or split into two diagrams; do not rely on a subgraph `direction` (ignored when its nodes link outside it).

## 4. Legibility and layout

Judge every PNG at its destination width: effective text px = text px x column width / image width is at least 14 px (target 16) for every label that carries meaning, computed from the source's natural width; at most 9-10 nodes per image; aspect ratio between 2:1 and 1:1.6; a uniform margin with nothing touching an edge; resolution about 2x the displayed size. A diagram that fails legibility is re-laid out, never just re-exported bigger. What this style adds:

- Never lower the init `fontSize` (20px) and never use `<small>` or tiny labels. A diagram too wide to pass the legibility check is split or given fewer participants or nodes, not shrunk.
- Keep node count and label length within the limits in section 3; an article-column or carousel image uses the tighter cap of 9-10 nodes stated above.
- `mmdc` fits diagrams whose `useMaxWidth` is true (the flowchart default) into its page width (`-w`, default 800), so a diagram whose natural width is larger is silently shrunk, text included. Measured in a sandbox render with mermaid-cli 11.16 at scale 2 (2026-10-07): a flowchart with natural width 1385 px came out 1568 px wide; with `-w 2400` it came out 2770 px wide at natural size. A PNG exactly 1568 px wide at scale 2 is the signature of that cap. Pass a large `-w` (section 8), and compute effective text from the SVG's natural `viewBox` width with the formula above.
- Pilot sizes from the original run (scale 2, before the margin): class 1568x1256, flowchart 1568x1700, sequence 2032x1490. The two 1568-px widths match the page-width cap above, so their text may have been shrunk; recompute every PNG from its natural width.

## 5. GitHub inline Mermaid compatibility

GitHub renders the inline ` ```mermaid ` blocks, so use only long-standing syntax: the `%%{init}%%` directive, `classDef`, `class`, `style`, `subgraph`, `autonumber`, `box`, `rect`, `Note`, `activate`. `cssClass` parses but does not colour class boxes (section 3). Avoid frontmatter config, the `look:` option, icons or images, HTML labels, `click` callbacks, and beta diagram types.

If the repo keeps `.mmd` files and inline copies, keep them byte-identical and let CI check it.

## 6. Ports-and-adapters (hexagonal) views: hand-authored SVG

Mermaid cannot draw a real hexagon core with ports on its edges and adapters outside. Author the view as an SVG source file and render it with headless Chromium. Hand-authored SVG (plain markup committed as the source, never generated by drawing code) is allowed for this view and for the hand-laid-out figures of section 10.

- Valid XML, a `viewBox` (for example `0 0 1200 900`), `<title>` and `<desc>`, a white background `<rect>`.
- No external fonts, images, scripts, `@import`, or `foreignObject`; `font-family="Arial, Helvetica, sans-serif"` on the root.
- Text 22-28 px in a 1200-wide viewBox: 24 px or more for labels that carry meaning, 22 px for non-essential captions only (at a 700 px column, 24 px is 14.0 px effective and 22 px is 12.8 px).
- Same role palette as section 2: core `context`, ports `strategy`, adapters `concrete`, outside systems `external` (dashed). Driving adapters on one side pointing in, driven adapters on the other pointing out.
- Geometry: hexagon with centre (cx, cy) and radius R has vertices at (cx+R, cy), (cx+R/2, cy+0.866R), (cx-R/2, cy+0.866R), (cx-R, cy), (cx-R/2, cy-0.866R), (cx+R/2, cy-0.866R). Centre each port rectangle on an edge midpoint so it straddles the edge. Keep at least 28 px between every shape and the viewBox edge (56 px at 2x render scale).
- Arrowheads: `markerUnits="userSpaceOnUse"` with a fixed size; the default scales with stroke width and gives oversized heads.

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 900" width="1200" height="900"
     role="img" aria-labelledby="t d" font-family="Arial, Helvetica, sans-serif">
  <title id="t">Ports and adapters</title>
  <desc id="d">Application core as a hexagon; ports on its edges; adapters and external systems outside.</desc>
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse"
            markerWidth="20" markerHeight="20" orient="auto">
      <path d="M0,0 L10,5 L0,10 z" fill="#3D4650"/>
    </marker>
  </defs>
  <rect width="1200" height="900" fill="#FFFFFF"/>
  <polygon points="870,450 735,683.8 465,683.8 330,450 465,216.2 735,216.2"
           fill="#B8E2B4" stroke="#2F6B35" stroke-width="5" stroke-linejoin="round"/>
  <text x="600" y="440" text-anchor="middle" font-size="30" font-weight="700" fill="#1B1F23">Application core</text>
  <!-- port on the upper-left edge (centred on its midpoint 397,333) -->
  <rect x="302" y="301" width="190" height="64" rx="12" fill="#FDDCB5" stroke="#B35C0F" stroke-width="4"/>
  <text x="397" y="342" text-anchor="middle" font-size="24" fill="#1B1F23">Command port</text>
  <!-- adapter and outside system, with arrows pointing into the core -->
  <rect x="30" y="278" width="190" height="110" rx="14" fill="#F7B267" stroke="#B35C0F" stroke-width="4"/>
  <text x="125" y="326" text-anchor="middle" font-size="26" fill="#1B1F23">Web</text>
  <text x="125" y="358" text-anchor="middle" font-size="26" fill="#1B1F23">adapter</text>
  <rect x="30" y="28" width="190" height="80" rx="10" fill="#FFFFFF" stroke="#3D4650" stroke-width="3" stroke-dasharray="10 6"/>
  <text x="125" y="77" text-anchor="middle" font-size="26" fill="#1B1F23">Browser</text>
  <g stroke="#3D4650" stroke-width="4" fill="none" marker-end="url(#arrow)">
    <path d="M125,108 V274"/>
    <path d="M220,333 H298"/>
  </g>
</svg>
```

Repeat the port, adapter, outside-system and arrow groups for the other three corners (mirror the right side with outward arrows); the full 4-port view renders cleanly at 1200x900.

Render with a browser at an explicit viewport and scale (Playwright shown; any headless Chromium driver that sets the viewport works):

```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1200, "height": 900}, device_scale_factor=2)
    pg.goto("file:///abs/path/view.svg")
    pg.screenshot(path="view.png")
    b.close()
```

Do not use `chrome --headless --screenshot --window-size=W,H` for this: in a sandbox render with Chromium 141 (2026-10-07) the captured viewport was shorter than the window and the bottom of the drawing (about 90 px at 1x) was cut off. Always confirm the PNG's bottom margin is intact. Validate the source before rendering: parse it as XML and grep for `foreignObject`, `<image`, `<script`, `@import`, `href="http`.

## 7. Pilot first

Before restyling a whole set, render 2-3 pilots (one class, one sequence, one flowchart or SVG) and show them to the user. Apply the style to the full set only after the user accepts the pilots; a rejected style costs three diagrams, not thirty. Keep the pilot sources: they become the templates.

Content check before each render: every panel shows the nodes the pattern at hand needs (in the recorded case: the contract, the implementations and an outside selector); a panel without them is redrawn, not shipped.

## 8. Optional render step (PNG for articles and social posts)

Mermaid sources stay on the safe font. The render step makes a temp copy with the nicer font, renders at scale 2, and adds a uniform white margin, because `mmdc` crops tightly (margins were small and variable, often under 35 px, in sandbox renders with mermaid-cli 11.16 on 2026-10-07). Post-processing a raster this way is allowed; authoring diagrams with drawing code is not. The only image-library use is adding the margin, and it is optional: Pillow if installed, otherwise ImageMagick. Reading dimensions needs neither (read them from the PNG header, as `diagram-export-quality.md` describes).

```python
import shutil, subprocess, sys, tempfile
from pathlib import Path

SAFE = '"fontFamily": "Arial, Helvetica, sans-serif"'
NICE = '"fontFamily": "Inter, Arial, sans-serif"'   # only if installed where you render


def render(src: Path, scale: int = 2, extra=()) -> Path:
    text = src.read_text(encoding="utf-8").replace(SAFE, NICE)   # replaces both occurrences
    out = src.with_suffix(".png")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_src = Path(tmp) / src.name
        tmp_src.write_text(text, encoding="utf-8")
        subprocess.run(["mmdc", "-i", str(tmp_src), "-o", str(out), "-b", "white", "-w", "2400",
                        "-s", str(scale), "-q", *extra], check=True)
    return out


def add_margin(png: Path, pad: int = 48) -> None:
    """Uniform white border: Pillow if installed, otherwise ImageMagick (`magick` v7, `convert` v6)."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        tool = shutil.which("magick") or shutil.which("convert")
        if tool is None:
            raise SystemExit("add the margin with Pillow or ImageMagick")
        subprocess.run([tool, str(png), "-bordercolor", "white", "-border", str(pad), str(png)], check=True)
        return
    ImageOps.expand(Image.open(png).convert("RGB"), border=pad, fill="white").save(png, optimize=True)


if __name__ == "__main__":
    for p in sorted(Path(sys.argv[1]).glob("*.mmd")):
        out = render(p, extra=sys.argv[2:])
        add_margin(out)
        print(out.name)
```

- `-w 2400` stops `mmdc` from shrinking wide diagrams to its 800 px page; narrow diagrams are unaffected (measured in a sandbox render with mermaid-cli 11.16, 2026-10-07: a class diagram came out 734x964 with a 48 px margin, with and without it).
- The step is idempotent (the render overwrites the PNG before the margin is added), so re-running does not stack margins. The Pillow path and the ImageMagick 6 (`convert`) path were both run and gave the same dimensions; the ImageMagick 7 `magick` spelling takes the same arguments but was not run.
- Confirm the swapped font exists where you render (`fc-list | grep -i <font>`); if it does not, the fallback is mis-measured exactly as on GitHub and labels clip in the PNG.
- When the longest side is under the 2000 px floor of the image-quality gate, render at `-s 3` (and pad 72). Legibility does not change with scale, because text and image width grow together; only sharpness improves.
- Edge labels in Mermaid 11 flowcharts get a half-transparent background so lines show through the text: pass `--cssFile` to `mmdc` with an opaque label background; the `.mmd` source stays unchanged.
- In a container or as root, pass a puppeteer config through `extra` (`-p puppeteer.json` with `--no-sandbox` and, if the bundled browser is missing, `executablePath`).
- mermaid-cli drives headless Chrome, which an OS-level sandbox around the agent's shell may block; in that case run the render outside that sandbox using a puppeteer config with `--no-sandbox`, and only for diagram sources you wrote or trust. (observed once)
- Render all publication PNGs in one environment and commit those files; hand them to an independent validator before use.

## 9. Carousel pages (HTML to PDF and PNG)

One `<section class="slide">` per page, all 1080x1350 px, system fonts, a neutral `<title>` (it becomes the PDF title), and a footer `<span class="pg">n/N</span>` that the renderer fills. Set `@page { size: 1080px 1350px; margin: 0 }`. Type floors: headline at least 64 px, body at least 36 px, footer and disclosure at least 32 px (a phone shows the page at about 0.35x); page margin 96 px. A diagram slide keeps the 9-10 node cap of section 4.

Render with headless Chromium (Python; one-time `python -m playwright install chromium`; runs the same on Windows, Linux, and macOS). Usage: `python render_carousel.py slides.html out-dir`.

```python
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

src, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()  # in containers: launch(args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2)
    page.goto(src.as_uri())
    page.wait_for_load_state("networkidle")
    page.evaluate("() => { const p = [...document.querySelectorAll('.pg')]; p.forEach((e, i) => e.textContent = `${i + 1}/${p.length}`) }")
    bad = page.evaluate("() => [...document.querySelectorAll('.slide')].flatMap((s, i) => s.scrollHeight > s.clientHeight + 1 || s.scrollWidth > s.clientWidth + 1 ? [i + 1] : [])")
    if bad:
        sys.exit(f"overflow on slides {bad}")  # fix the HTML, never shrink text to fit
    page.pdf(path=str(out / "carousel.pdf"), width="1080px", height="1350px", print_background=True, prefer_css_page_size=True)
    for i, el in enumerate(page.query_selector_all(".slide"), 1):
        el.screenshot(path=str(out / f"slide-{i:02d}.png"))
    browser.close()
```

An overflow exits non-zero before any PDF is written. Then check the PDF (page size as set, text selectable) and inspect every page at phone width.

Before delivery run `python3 scripts/check_carousel.py --slides <html> --pdf <pdf> --source <md>` (exit 0 required): it checks the type floors on the 1080 px page (headline >= 64 px, body >= 36 px, footer and disclosure >= 32 px), the safe area, contrast, and PDF text exactly matching the source markdown.

## 10. Hand-laid-out figures (SVG on a fixed grid)

Use this when a layout engine cannot give a publication figure a clean layout: lines cross, labels sit on edges, boxes come out in uneven sizes, or the text falls under the floor of section 4 at the destination width. Recorded case (2026-12): five README and article figures drawn as Mermaid flowcharts were rejected by the user as ugly; two hand-laid-out pilots were accepted and the set was redrawn. Scope: README, article and preview figures only. Architecture views stay declarative (`deterministic-diagram-system.md`), and a diagram that must render inline on GitHub stays Mermaid.

The `.svg` is the source: plain markup written in a text editor, committed, diffable. Never generate it with drawing code or export it from a design tool, and never edit the `.png`. The source rules of section 6 apply, except its type sizes (valid XML, `viewBox`, `<title>` and `<desc>`, white background `<rect>`, no external fonts, images, scripts, `@import` or `foreignObject`, Arial on the root, `markerUnits="userSpaceOnUse"`). One internal `feDropShadow` filter for a soft card shadow is allowed.

Layout rules:

- Canvas: `viewBox` 1200 wide; outer margin 36 px or more; a preview image for small frames is 1200x630 with at most 9 cards.
- Grid: cards sit on one to four columns of equal width with equal gaps, in rows of equal height; align every edge to the grid. A change then moves one row or column, not the whole figure.
- Cards: `rx="16"`, stroke 2.5, fill and stroke from the role palette (section 2), dashed border for `external`, a pill (`rx` = half the height) for a start or end. A title and at most three more lines of text per card.
- Type: size every text for the narrowest destination with the formula of section 4 (14 px effective floor). In a 1200-wide `viewBox` that is 20 px or more for a README (about 880 px wide: 14.7 px effective) and 24 px or more for a 700 px article column (14.0 px). Titles are bold and 4-6 px larger than the other text; text is `#1B1F23` (secondary lines `#2B323A`); nothing is under 20 px, badge digits included. Every text keeps 14 px or more to the sides of its card in the committed font and in the render font.
- Groups: a band (`#F5F7FA` fill, `#D5DBE1` stroke, `rx="22"`) behind parallel lanes or a phase, with a short heading when it needs a name. Numbered badges (dark circle, white bold digit) only when the order of the steps matters.
- Connectors: 3 px `#3D4650`, horizontal and vertical only, corners rounded with a 16 px radius, one 15 px arrowhead. A connector never crosses a card, a label or another connector: reorder the cards, or route a jump along a side rail. A dashed line marks one secondary relation, named in the caption. Labels sit beside the line in 20-22 px, never on it.
- Tabular content (one item, several attributes) is drawn as a table with ruled rows and columns, not as a grid of boxes.
- At most about 13 cards; split a larger figure.

Check and render with headless Chromium. The script below rejects forbidden markup, measures every text against its card in both fonts, and writes the PNG at scale 2 only when all text fits (needs Node.js with Playwright and its Chromium; keep it outside the repository):

```js
// usage: node svg-figure.js <figure.svg> [<figure.png>]
const { chromium } = require('playwright');
const fs = require('fs');
const SAFE = 'font-family="Arial, Helvetica, sans-serif"';
const NICE = 'font-family="Inter, Arial, Helvetica, sans-serif"'; // only if installed where you render

(async () => {
  const [src, out] = process.argv.slice(2);
  const safe = fs.readFileSync(src, 'utf8');
  if (/foreignObject|<image|<script|@import|href=/.test(safe)) throw new Error('forbidden markup');
  const [, w, h] = safe.match(/viewBox="0 0 (\d+) (\d+)"/).map(Number);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
  const tight = [];
  for (const svg of [safe, safe.split(SAFE).join(NICE)]) {
    await page.setContent(`<body style="margin:0;line-height:0">${svg}</body>`);
    tight.push(...await page.evaluate(() => {
      const cards = [...document.querySelectorAll('g[filter] rect')].map((r) => r.getBBox());
      return [...document.querySelectorAll('text')].flatMap((t) => {
        const b = t.getBBox(), cx = b.x + b.width / 2, cy = b.y + b.height / 2;
        const c = cards.find((r) => cx > r.x && cx < r.x + r.width && cy > r.y && cy < r.y + r.height);
        const pad = c ? Math.min(b.x - c.x, c.x + c.width - b.x - b.width) : 14;
        return pad < 14 && !/^\d{1,2}$/.test(t.textContent) ? [`${t.textContent}: ${Math.round(pad)} px`] : [];
      });
    }));
  }
  if (tight.length) { console.error('text too close to its card edge:\n' + tight.join('\n')); process.exitCode = 1; }
  else if (out) await page.screenshot({ path: out }); // the page shows the render-font copy
  await browser.close();
})();
```

- The check expects the cards inside the group that carries the shadow filter (`<g filter="url(#...)">`); badge digits are skipped.
- Then open the PNG and judge it at its destination width (section 4): every label readable, nothing clipped, margins even, no connector through a card or a label.
- Pilot first (section 7): redraw two figures, get the user's acceptance, then redraw the set.
- Cost: every content change moves coordinates by hand. Keep such figures few and stable; a diagram that changes often stays declarative.
