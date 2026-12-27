"""The one template's CSS, its fonts, and the fit ladder that steps the
type down until the export fits the source CV's page count.
"""

from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


_FONT_FACES = "".join(
    f"""
    @font-face {{
      font-family: "Liberation Sans";
      src: url("{(FONT_DIR / file).as_uri()}");
      font-weight: {weight};
      font-style: {style};
    }}"""
    for file, weight, style in [
        ("LiberationSans-Regular.ttf", "normal", "normal"),
        ("LiberationSans-Bold.ttf", "bold", "normal"),
        ("LiberationSans-Italic.ttf", "normal", "italic"),
    ]
)


# The one template, shared verbatim between the PDF and the browser preview
# so the preview can never drift from what downloads. Plain enough that
# changing it needs a conversation. Arial is the browser fallback: Liberation
# Sans is metric-compatible with it by design. Every size except the body's
# is in em, so the one-page fit ladder scales the whole sheet with a single
# knob (__PT__, filled in by _rules).
_RULES_TEMPLATE = """
    body {
      font-family: "Liberation Sans", Arial, sans-serif;
      font-size: __PT__pt;
      line-height: __LH__;
      color: #1c1a18;
      margin: 0;
    }
    a { color: inherit; text-decoration: none; }

    h1 {
      font-size: 2em;
      font-weight: bold;
      line-height: 1.15;
      margin: 0;
      text-align: center;
    }
    .contact {
      font-size: 0.92em;
      color: #55504a;
      margin: 2pt 0 0;
      text-align: center;
    }
    /* wrap between contact items, never inside one */
    .contact a { white-space: nowrap; }

    h2 {
      font-size: 1.05em;
      letter-spacing: 0.6pt;
      margin: 0.9em 0 0.35em;
      padding-bottom: 1.5pt;
      border-bottom: 0.6pt solid #a89f94;
      break-after: avoid;
      break-inside: avoid;
    }

    p { margin: 0; }
    .entry { margin-top: 0.55em; }
    /* the first entry under a heading sits on the heading's own margin */
    h2 + .entry { margin-top: 0; }
    .entry-head { display: flex; justify-content: space-between; gap: 12pt; }
    .role-title { font-weight: bold; }
    .dates {
      flex-shrink: 0;
      white-space: nowrap;
      font-size: 0.95em;
      color: #55504a;
    }
    .url { color: #55504a; }

    ul { margin: 0.12em 0 0; padding: 0; list-style: none; }
    li {
      position: relative;
      padding-left: 4.2mm;
      margin-top: 0.16em;
      break-inside: avoid;
    }
    li::before { content: "•"; position: absolute; left: 0.8mm; }

    .skills p { margin-top: 0.12em; }
    .skills p:first-of-type { margin-top: 0; }
    """


def _rules(font_pt: float, line_height: float) -> str:
    return _RULES_TEMPLATE.replace("__PT__", str(font_pt)).replace(
        "__LH__", str(line_height)
    )


BASE_FONT_PT = 10.0


BASE_LINE_HEIGHT = 1.36


# The export matches the source CV's page count (a 1-page CV must export as
# 1 page; a 2-page source is allowed 2). When content overflows the target,
# spacing goes first and type size last: a reader notices 9.5pt body text
# long before they notice a 12mm margin, so shrinking the words to protect
# the whitespace is the wrong trade. Measured over the 29-CV corpus when the
# order was fixed: 11 CVs kept a full point size they had been losing, 18
# were unchanged, and none gained a page.
#
# The floor (8pt, dense-but-print conventional) fits a packed single-page
# source CV; one that still overflows there stays over target, because
# dropping content is never an option.
FIT_LADDER: list[tuple[float, float, int, int]] = [
    # (body pt, line height, vertical margin mm, horizontal mm)
    (BASE_FONT_PT, BASE_LINE_HEIGHT, 16, 18),
    (BASE_FONT_PT, 1.32, 14, 16),
    (BASE_FONT_PT, 1.28, 12, 14),
    (9.5, 1.30, 12, 14),
    (9.5, 1.26, 10, 12),
    (9.0, 1.24, 10, 12),
    (8.5, 1.22, 9, 11),
    (8.0, 1.20, 9, 11),
]


A4_WIDTH_MM = 210


A4_HEIGHT_MM = 297


MM_TO_PX = 96 / 25.4  # CSS reference pixel


def template_css(
    font_pt: float, line_height: float, vmargin_mm: int, hmargin_mm: int
) -> str:
    page = f"@page {{ size: A4; margin: {vmargin_mm}mm {hmargin_mm}mm; }}"
    return _FONT_FACES + page + _rules(font_pt, line_height)


def preview_css(
    font_pt: float, line_height: float, vmargin_mm: int, hmargin_mm: int
) -> str:
    """The chosen fit step, restated for the report's preview pane: browser
    fonts instead of embedded ones, a true-A4-width sheet with the page
    margins as padding (the client scales it to the pane width), and a wash
    on revised text so an approved fix is visible the moment it lands. A
    shadow root has no <body>, so the body rules are mirrored onto the
    .sheet wrapper the client adds; .page-edge marks where a page ends."""
    return (
        _rules(font_pt, line_height)
        + f"""
    .sheet {{
      font-family: "Liberation Sans", Arial, sans-serif;
      font-size: {font_pt}pt;
      line-height: {line_height};
      color: #1c1a18;
      box-sizing: border-box;
      width: {A4_WIDTH_MM * MM_TO_PX:.2f}px;
      /* a sheet of paper is at least one page tall, so the white area ends
         where the page ends */
      min-height: {A4_HEIGHT_MM * MM_TO_PX:.2f}px;
      margin-inline: auto;
      position: relative;
      background: #ffffff;
    }}
    body, .sheet {{
      padding: {vmargin_mm * MM_TO_PX:.2f}px {hmargin_mm * MM_TO_PX:.2f}px;
    }}
    body {{ background: #ffffff; }}
    .fixed-mark {{ background: #f6e7c8; }}
    [data-source] {{ cursor: text; border-radius: 2px; }}
    .add-slot {{
      color: #a89f94;
      border: 1px dashed #cfc8bf;
      border-radius: 3px;
      padding: 0 6px;
    }}
    .add-slot:hover {{ color: #55504a; border-color: #a89f94; }}
    h2 {{ position: relative; }}
    .sec-controls {{
      position: absolute;
      right: 0;
      top: -2px;
      display: none;
    }}
    h2:hover .sec-controls, .sec-controls:focus-within {{ display: inline; }}
    .sec-controls button {{
      margin-left: 4px;
      padding: 1px 6px;
      border: 1px solid #ddd8d1;
      border-radius: 3px;
      background: #ffffff;
      font-family: "Liberation Sans", Arial, sans-serif;
      font-size: 8.5px;
      letter-spacing: 0.4px;
      color: #55504a;
      cursor: pointer;
    }}
    .sec-controls button:hover {{ color: #1c1a18; border-color: #a89f94; }}
    /* the bold popup: floats over the SELECTION inside the line being
       edited, never inside the line itself, so its markup can never end up
       in the fix text */
    .edit-bar {{
      position: absolute;
      z-index: 60;
      display: none;
      gap: 4px;
      padding: 2px 3px;
      border: 1px solid #ddd8d1;
      border-radius: 4px;
      background: #ffffff;
      box-shadow: 0 4px 12px rgba(28, 26, 24, 0.14);
    }}
    .edit-bar button {{
      min-width: 22px;
      padding: 2px 6px;
      border: none;
      border-radius: 3px;
      background: transparent;
      font-family: "Liberation Sans", Arial, sans-serif;
      font-size: 12px;
      font-weight: bold;
      color: #55504a;
      cursor: pointer;
    }}
    .edit-bar button:hover {{ background: #f6e7c8; color: #1c1a18; }}
    [data-source]:hover {{
      outline: 1.5px dashed rgba(201, 130, 30, 0.55);
      outline-offset: 2px;
    }}
    [data-source]:focus {{
      outline: 2px solid #c9821e;
      outline-offset: 2px;
    }}
    .page-edge {{
      position: absolute;
      left: 0;
      right: 0;
      border-top: 1.5px dashed #c9821e;
    }}
    .page-edge span {{
      position: absolute;
      right: 8px;
      top: 3px;
      font-family: "Liberation Sans", Arial, sans-serif;
      font-size: 9px;
      letter-spacing: 0.5px;
      color: #c9821e;
      background: #ffffff;
      padding: 0 5px;
    }}
    """
    )
