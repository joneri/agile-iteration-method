# GitHub Pages Image Assets

Source images intended for the AIM website published through the validated GitHub Pages artifact.

## Graph engineering

`graph-engineering.webp` (1254 × 1254) and `graph-engineering-640.webp`
(640 × 640) are responsive WebP exports of the illustration supplied by
Jonas Eriksson for the Graph engineering section on 1 November 2026.
The original `graph-engineering.png` is also used in his LinkedIn posts;
its SHA-256 is `bf588c5c9ab8c11d4799ab76821e88567a98d4b35e6d14746fb51a469da01258`.
Exports preserve the whole composition, without cropping or retouching,
using Pillow with WebP quality 86 and method 6; the smaller export uses
Lanczos resizing. The scene illustrates coordination, building, review and
feedback; its paths and characters do not define an exact AIM workflow.

## AIM School

`professor-aim.png` is an original cartoon robot teacher generated with the
built-in image generation tool on 1 November 2026. The transparent PNG was
exported proportionately at 512 × 768 for the website. Its exact prompt and
export details are in [professor-aim-prompt.txt](professor-aim-prompt.txt).
Professor AIM illustrates the lessons and fact boxes; the character is not a
live agent, model endorsement or verification claim.

- `aim-2-hero-dark.png`: canonical dark, versionless AIM logo and website hero
  artwork
- `aim-5-logo.png`: AIM 5 campaign lockup, the original golden/blue A identity with
  navy AIM lettering and an expressive blue/cyan ribbon numeral 5 on a
  transparent background; 2172 × 724 RGBA PNG. Use on
  white or pale backgrounds. This versioned campaign asset is separate from
  the canonical versionless brand artwork.
- `AIM_OG.png` at the repository root: retained byte-identical versionless
  brand artwork; current preview metadata uses the separate AIM 5 card below

Brand artwork version policy: versionless. The two brand-image files above must
remain byte-identical and contain no product version. The exact current release
from `VERSION` belongs in accessible alt text, visible HTML, metadata,
manifests, and release documentation outside the image pixels.
The approved source SHA-256 is
`75b1a6a632f311a377e4d6d3f70c75e1445d3183637c9eaa43524566fc5991c5`.

The versionless AIM brand artwork is the selected existing source image and is
copied without generation, retouching, recompression, or other transformation.

Keep current publication assets and explicitly identified historical captures here. Retired campaign artwork,
the earlier conceptual UI illustration and the Portfolio Auto demonstration
remain recoverable from Git history; they are not current website resources.

The AIM 5 campaign logo was generated using the built-in image generation
tool on 2026-12-14. Its exact prompt and provenance are recorded in
`../press/logo-generation.txt`. The selected PNG is copied unchanged into
this repository, with source SHA-256
`fcc9fd413a79a7a3056222ad65d8c360de622f446912a33a4b0d0ac19fb32156`.
The downloadable `../press/aim-5-press-kit.zip` includes that same image,
English and Swedish launch drafts, product facts, usage notes and the
documentation licence. It is a reviewable press package, not a record of
publication. No vector master is included.

## Current AIM UI product captures

- `aim-ui-story-board.png`: unedited `ready.png` (1280 × 1243). Five columns,
  three synthetic order-recovery Stories: Backlog1, Ready2. The Recover an
  order card is expanded to show its criteria.
- `aim-ui-story-dependencies.png`: unedited `dependencies.png` (1280 × 848).
  Three Story nodes and one explicit prerequisite, Recover an order → Retain
  a draft. The selected draft inspector includes an unresolved owner input.

Captured 29 October 2026 from actual AIM UI 4.7.5 by the existing
`python3 scripts/verify_aim_graph.py --output output/playwright/current-graph-audit`
journey, using an isolated synthetic fixture and a real browser. The entry
verifies the current Story board and Graph, persisted lifecycle, owner waiting,
reload, mobile and reduced motion. These two images are different checkpoints
of the same run; they do not claim real customer work or owner acceptance.
No generated interface, retouching or private workspace data is used. The
website labels the examples and actual capture version/date explicitly. The
4.7.6 documentation correction does not change the captured UI behavior.

### Historical captures retained for existing URLs

The following images are no longer selected by the homepage or publication
capture contract. The 4.1.0 board has seven columns; the 4.6.0 graph shows the
former activity view. They remain byte-identical to preserve historical URLs
and can also be recovered from Git commit `c847794`:

- `aim-control-board.png`: SHA-256 `650a7bcbe890abb9f3f219723d6c6f35957fa95126e0aba9c9fe6b14a0cbec1a`.
- `aim-ui-graph.png`: SHA-256 `7afaaec182d9217fe006cb260eedff8da81c3804c027634234cada750b302dcb`.

## Current link preview and icon

- `aim-5-preview.png` is the 1200×630 social preview. Render the #card element
  in `scripts/assets/aim-preview.html` at CSS pixel scale using Playwright
  after fonts have loaded. It uses the AIM 5 logo and the first ride film frame.
- `aim-icon.png` is the existing 192×192 browser and Apple icon.

## Launch film and type

The AIMEdit web export of Jonas Eriksson’s AIM 5 launch film (Cut 05) supplies
the 178-second film, WebVTT English captions and title poster in `../film/`.
The first source is the original exported H.264/AAC MP4 at 1920×1080.
If the browser cannot load it, the same player can select `aim-5-720p.mp4`,
a 1280×720 H.264 Main Level 3.1 encode of the same cut with AAC-LC stereo.
Both use the same timeline, chapter positions and English captions.
The chapter player uses a frame at 75.15 seconds for its cover.
Barlow Semi Condensed and DM Sans are served locally with their OFL licenses
in `../fonts/`.

## DJ Melo

The three sleeves in Built with AIM use the 1100px WebP images from the
djmelo.com Astro build (joneri/AIWebSite, fb6482c). The source artwork is
`public/assets/woman/vocal-deluxe-transparent.png` for Vocal De Luxe,
`src/assets/mix-series/best-of-vocal-de-luxe-1.png` for Best Of and
`src/assets/mix-series/end-of-year-scene.png` for End Of Year Shows.
These images represent the series. The record, typography and sleeve
treatment are CSS.
