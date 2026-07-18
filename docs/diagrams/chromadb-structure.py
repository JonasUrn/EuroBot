"""Render a structure diagram of the Flowabot ChromaDB collection to PNG."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

OUT = Path(__file__).parent / "chromadb-structure.png"

W, H = 1900, 1250
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
HEADER_BG = (232, 232, 232)
ACCENT_BG = (244, 244, 250)
BORDER = BLACK


def load_font(size, bold=False):
    candidates = [
        ("C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf"),
        ("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
    ]
    for c in candidates:
        try:
            return ImageFont.truetype(c, size)
        except OSError:
            continue
    return ImageFont.load_default()


F_TITLE = load_font(34, bold=True)
F_HEADER = load_font(26, bold=True)
F_SUB = load_font(20, bold=True)
F_FIELD = load_font(19)
F_FIELD_B = load_font(19, bold=True)
F_NOTE = load_font(18)
F_MONO = load_font(17)


def draw_box(draw, x0, y0, x1, y1, title, fields, header_bg=HEADER_BG, hdr_h=50, pad_x=14, row_h=30, top_pad=6):
    draw.rounded_rectangle((x0, y0, x1, y1), radius=8, fill=WHITE, outline=BORDER, width=2)
    draw.rounded_rectangle((x0, y0, x1, y0 + hdr_h), radius=8, fill=header_bg, outline=BORDER, width=2)
    draw.rectangle((x0, y0 + hdr_h - 8, x1, y0 + hdr_h), fill=header_bg, outline=None)
    draw.line((x0, y0 + hdr_h, x1, y0 + hdr_h), fill=BORDER, width=2)
    tw = draw.textlength(title, font=F_HEADER)
    draw.text((x0 + ((x1 - x0) - tw) / 2, y0 + 10), title, fill=BLACK, font=F_HEADER)
    y = y0 + hdr_h + top_pad
    for fname, ftype, is_pk in fields:
        tx = x0 + pad_x
        font = F_FIELD_B if is_pk else F_FIELD
        draw.text((tx, y), fname, fill=BLACK, font=font)
        nw = draw.textlength(fname, font=font)
        if is_pk:
            draw.line((tx, y + 22, tx + nw, y + 22), fill=BLACK, width=1)
        if ftype:
            draw.text((tx + nw, y), f" : {ftype}", fill=BLACK, font=F_FIELD)
        y += row_h


def arrowhead(draw, p_from, p_to, color=BLACK, width=2):
    import math
    ang = math.atan2(p_to[1] - p_from[1], p_to[0] - p_from[0])
    ah, aw = 14, math.radians(22)
    p_a = (p_to[0] - ah * math.cos(ang - aw), p_to[1] - ah * math.sin(ang - aw))
    p_b = (p_to[0] - ah * math.cos(ang + aw), p_to[1] - ah * math.sin(ang + aw))
    draw.line((p_to, p_a), fill=color, width=width)
    draw.line((p_to, p_b), fill=color, width=width)


def draw_path(draw, points, color=BLACK, width=2, label_mid=None):
    for i in range(len(points) - 1):
        draw.line((points[i], points[i + 1]), fill=color, width=width)
    arrowhead(draw, points[-2], points[-1], color=color, width=width)
    if label_mid:
        mx = (points[0][0] + points[-1][0]) / 2
        my = (points[0][1] + points[-1][1]) / 2 - 14
        tw = draw.textlength(label_mid, font=F_NOTE)
        draw.text((mx - tw / 2, my), label_mid, fill=color, font=F_NOTE)


def main():
    img = Image.new("RGB", (W, H), WHITE)
    draw = ImageDraw.Draw(img)

    # ---- Title ----
    title = "ChromaDB collection: document_chunks"
    tw = draw.textlength(title, font=F_TITLE)
    draw.text(((W - tw) / 2, 30), title, fill=BLACK, font=F_TITLE)
    sub = "Single vector collection — same record shape, two metadata variants"
    sw = draw.textlength(sub, font=F_NOTE)
    draw.text(((W - sw) / 2, 80), sub, fill=(80, 80, 80), font=F_NOTE)

    # ---- Central record box ----
    rec_w = 900
    rec_x0 = (W - rec_w) // 2
    rec_y0 = 150
    record_fields = [
        ("id", "string  (e.g. \"<document_id>:<chunk_index>\")", True),
        ("document", "string  — the original text chunk", False),
        ("embedding", "float[1536]  — e.g. [ 0.014, -0.221, ..., 0.094 ]", False),
        ("metadata", "object  — shape depends on record type (see below)", False),
    ]
    rec_y1 = rec_y0 + 50 + 6 + len(record_fields) * 30 + 12
    draw_box(draw, rec_x0, rec_y0, rec_x0 + rec_w, rec_y1,
             "Record", record_fields, header_bg=HEADER_BG)

    # ---- Two metadata variants ----
    var_y0 = rec_y1 + 110
    var_w = 800
    gap = 80
    left_x0 = (W - 2 * var_w - gap) // 2
    right_x0 = left_x0 + var_w + gap

    doc_meta = [
        ("document_id", "string", False),
        ("enterprise_id", "string", False),
        ("org_id", "string  (= enterprise_id)", False),
        ("project", "string", False),
        ("filename", "string", False),
        ("content_type", "enum", False),
        ("internal_use_only", "bool", False),
        ("chunk_index", "int", False),
    ]
    knw_meta = [
        ("document_id", "string  (= knowledge_id)", False),
        ("source_id", "string  (= knowledge_id)", False),
        ("enterprise_id", "string", False),
        ("org_id", "string  (= enterprise_id)", False),
        ("type", "\"conversation_knowledge\"", False),
        ("conversation_id", "string", False),
        ("filename", "\"knowledge-<conversation_id>.md\"", False),
        ("display_name", "string", False),
        ("content_type", "\"text/markdown\"", False),
    ]

    def box_h(fields):
        return 50 + 6 + len(fields) * 30 + 12

    doc_h = box_h(doc_meta)
    knw_h = box_h(knw_meta)

    draw_box(draw, left_x0, var_y0, left_x0 + var_w, var_y0 + doc_h,
             "metadata — uploaded document chunk", doc_meta, header_bg=ACCENT_BG)
    draw_box(draw, right_x0, var_y0, right_x0 + var_w, var_y0 + knw_h,
             "metadata — conversation knowledge entry", knw_meta, header_bg=ACCENT_BG)

    # ---- Arrows from Record.metadata down to the two variants ----
    meta_anchor_y = rec_y0 + 50 + 6 + 3 * 30 + 15
    meta_anchor_x = rec_x0 + rec_w / 2
    # Down a bit, then split left/right, then down into each variant header
    split_y = var_y0 - 40
    left_target = (left_x0 + var_w / 2, var_y0)
    right_target = (right_x0 + var_w / 2, var_y0)

    draw_path(draw, [
        (meta_anchor_x, rec_y1),
        (meta_anchor_x, split_y),
        (left_target[0], split_y),
        left_target,
    ])
    draw_path(draw, [
        (meta_anchor_x, rec_y1),
        (meta_anchor_x, split_y),
        (right_target[0], split_y),
        right_target,
    ])

    # ---- Footnote ----
    note_y = max(var_y0 + doc_h, var_y0 + knw_h) + 60
    notes = [
        "Notes:",
        "  - The collection has no SQL-like schema; every record is { id, document, embedding, metadata }.",
        "  - Embeddings are generated by OpenAI text-embedding-3-small (1536 dims) and indexed for cosine similarity search.",
        "  - Filtering at query time uses metadata fields (enterprise_id, internal_use_only, type, ...).",
        "  - ChromaDB is hosted on a Hetzner-rented VM, behind a Cloudflare Access tunnel.",
    ]
    for i, line in enumerate(notes):
        draw.text((60, note_y + i * 30), line, fill=(80, 80, 80), font=F_NOTE)

    img.save(OUT, "PNG", dpi=(300, 300))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
