"""Render a UML-style class diagram of the Flowabot MongoDB schema to PNG."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import math

OUT = Path(__file__).parent / "mongodb-uml.png"

W, H = 1900, 2500
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
HEADER_BG = (232, 232, 232)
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

F_HEADER = load_font(26, bold=True)
F_FIELD = load_font(19)
F_FIELD_B = load_font(19, bold=True)
F_CARD = load_font(18, bold=True)
F_NOTE = load_font(18)

# Field spec: (name, type, is_pk, is_fk, indent)
COLLECTIONS = {
    "users": [
        ("_id", "ObjectId", True, False, 0),
        ("email", "string?", False, False, 0),
        ("role", "enum", False, False, 0),
        ("status", "enum", False, False, 0),
        ("enterprise_id", "ObjectId?", False, True, 0),
        ("created_at", "datetime", False, False, 0),
    ],
    "enterprises": [
        ("_id", "ObjectId", True, False, 0),
        ("name", "string", False, False, 0),
        ("email", "string", False, False, 0),
        ("owner_id", "ObjectId", False, True, 0),
        ("created_at", "datetime", False, False, 0),
    ],
    "enterprise_settings": [
        ("_id", "ObjectId", True, False, 0),
        ("enterprise_id", "ObjectId", False, True, 0),
        ("title", "string", False, False, 0),
        ("default_language", "enum", False, False, 0),
        ("plan_type", "enum", False, False, 0),
        ("usage_embedding_cost", "float", False, False, 0),
        ("usage_reply_cost", "float", False, False, 0),
        ("storage_used_bytes", "int", False, False, 0),
        ("allowed_origins", "string[]", False, False, 0),
    ],
    "notifications": [
        ("_id", "ObjectId", True, False, 0),
        ("user_id", "ObjectId", False, True, 0),
        ("enterprise_id", "ObjectId", False, True, 0),
        ("conversation_id", "ObjectId", False, True, 0),
        ("type", "enum", False, False, 0),
        ("preview_text", "string", False, False, 0),
        ("is_read", "bool", False, False, 0),
        ("created_at", "datetime", False, False, 0),
    ],
    "conversations": [
        ("_id", "ObjectId", True, False, 0),
        ("user_id", "ObjectId", False, True, 0),
        ("enterprise_id", "ObjectId", False, True, 0),
        ("assigned_employee_id", "ObjectId?", False, True, 0),
        ("mode", "enum", False, False, 0),
        ("status", "enum", False, False, 0),
        ("title", "string?", False, False, 0),
        ("updated_at", "datetime", False, False, 0),
    ],
    "conversation_knowledge": [
        ("_id", "ObjectId", True, False, 0),
        ("enterprise_id", "ObjectId", False, True, 0),
        ("conversation_id", "ObjectId", False, True, 0),
        ("created_by_id", "ObjectId", False, True, 0),
        ("summary_markdown", "string", False, False, 0),
        ("created_at", "datetime", False, False, 0),
    ],
    "chat_messages": [
        ("_id", "ObjectId", True, False, 0),
        ("conversation_id", "ObjectId", False, True, 0),
        ("enterprise_id", "ObjectId", False, True, 0),
        ("role", "enum", False, False, 0),
        ("content", "string", False, False, 0),
        ("response_type", "enum?", False, False, 0),
        ("answer_type", "enum?", False, False, 0),
        ("total_tokens", "int?", False, False, 0),
        ("created_at", "datetime", False, False, 0),
        ("sources[]:", "", False, False, 0),
        ("document_id", "ObjectId", False, True, 1),
        ("source_id", "ObjectId?", False, True, 1),
        ("source_type", "enum", False, False, 1),
        ("filename", "string", False, False, 1),
        ("snippet", "string?", False, False, 1),
    ],
    "documents": [
        ("_id", "ObjectId", True, False, 0),
        ("enterprise_id", "ObjectId", False, True, 0),
        ("user_id", "ObjectId", False, True, 0),
        ("filename", "string", False, False, 0),
        ("content_type", "enum", False, False, 0),
        ("file_size", "int", False, False, 0),
        ("uploaded_at", "datetime", False, False, 0),
    ],
    "document_chunks": [
        ("_id", "ObjectId", True, False, 0),
        ("document_id", "ObjectId", False, True, 0),
        ("enterprise_id", "ObjectId", False, True, 0),
        ("user_id", "ObjectId", False, True, 0),
        ("chunk_index", "int", False, False, 0),
        ("text", "string", False, False, 0),
        ("created_at", "datetime", False, False, 0),
    ],
}

# Grid layout (col, row). 3 cols x 3 rows.
LAYOUT = {
    "users":                 (0, 0),
    "enterprises":           (1, 0),
    "enterprise_settings":   (2, 0),
    "notifications":         (0, 1),
    "conversations":         (1, 1),
    "conversation_knowledge":(2, 1),
    "chat_messages":         (0, 2),
    "documents":             (1, 2),
    "document_chunks":       (2, 2),
}

BOX_W = 540
HDR_H = 50
ROW_H = 30
PAD_X = 14
COL_X = [40, 680, 1320]
ROW_Y = [60, 800, 1500]

def box_height(name):
    return HDR_H + ROW_H * len(COLLECTIONS[name]) + 12

def box_rect(name):
    col, row = LAYOUT[name]
    x = COL_X[col]
    y = ROW_Y[row]
    return x, y, x + BOX_W, y + box_height(name)

def draw_box(draw, name):
    x0, y0, x1, y1 = box_rect(name)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=8, fill=WHITE, outline=BORDER, width=2)
    draw.rounded_rectangle((x0, y0, x1, y0 + HDR_H), radius=8, fill=HEADER_BG, outline=BORDER, width=2)
    draw.rectangle((x0, y0 + HDR_H - 8, x1, y0 + HDR_H), fill=HEADER_BG, outline=None)
    draw.line((x0, y0 + HDR_H, x1, y0 + HDR_H), fill=BORDER, width=2)
    title = name
    tw = draw.textlength(title, font=F_HEADER)
    draw.text((x0 + (BOX_W - tw) / 2, y0 + 10), title, fill=BLACK, font=F_HEADER)
    y = y0 + HDR_H + 6
    for fname, ftype, is_pk, is_fk, indent in COLLECTIONS[name]:
        tx = x0 + PAD_X + indent * 18
        font = F_FIELD_B if is_pk else F_FIELD
        draw.text((tx, y), fname, fill=BLACK, font=font)
        nw = draw.textlength(fname, font=font)
        if is_pk:
            ul_y = y + 22
            draw.line((tx, ul_y, tx + nw, ul_y), fill=BLACK, width=1)
        if ftype:
            type_label = f" : {ftype}"
            draw.text((tx + nw, y), type_label, fill=BLACK, font=F_FIELD)
            full_w = nw + draw.textlength(type_label, font=F_FIELD)
        else:
            full_w = nw
        if is_fk:
            draw.text((tx + full_w + 6, y), "«FK»", fill=(90, 90, 90), font=F_FIELD)
        y += ROW_H

def anchor(name, side, frac=0.5):
    x0, y0, x1, y1 = box_rect(name)
    if side == "L":
        return (x0, y0 + (y1 - y0) * frac)
    if side == "R":
        return (x1, y0 + (y1 - y0) * frac)
    if side == "T":
        return (x0 + (x1 - x0) * frac, y0)
    if side == "B":
        return (x0 + (x1 - x0) * frac, y1)

def arrowhead(draw, p_from, p_to, color, width):
    ang = math.atan2(p_to[1] - p_from[1], p_to[0] - p_from[0])
    ah = 14
    aw = math.radians(22)
    p_a = (p_to[0] - ah * math.cos(ang - aw), p_to[1] - ah * math.sin(ang - aw))
    p_b = (p_to[0] - ah * math.cos(ang + aw), p_to[1] - ah * math.sin(ang + aw))
    draw.line((p_to, p_a), fill=color, width=width)
    draw.line((p_to, p_b), fill=color, width=width)

def _dseg(draw, p0, p1, color, width):
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    if dist == 0:
        return
    ux, uy = dx / dist, dy / dist
    seg, gap = 12, 8
    t = 0
    while t < dist:
        t2 = min(t + seg, dist)
        draw.line((x0 + ux * t, y0 + uy * t, x0 + ux * t2, y0 + uy * t2), fill=color, width=width)
        t = t2 + gap

def draw_path(draw, points, label_start=None, label_end=None, dashed=False, color=BLACK, width=2):
    for i in range(len(points) - 1):
        if dashed:
            _dseg(draw, points[i], points[i+1], color, width)
        else:
            draw.line((points[i], points[i+1]), fill=color, width=width)
    arrowhead(draw, points[-2], points[-1], color, width)
    if label_start:
        sx, sy = points[0]
        nx, ny = points[1]
        # Offset label outward along the perpendicular and a bit past start
        dx, dy = nx - sx, ny - sy
        d = math.hypot(dx, dy) or 1
        ox = -dy / d * 14
        oy = dx / d * 14
        # also push along the segment a bit
        px = sx + dx / d * 14 + ox - 6
        py = sy + dy / d * 14 + oy - 10
        draw.text((px, py), label_start, fill=color, font=F_CARD)
    if label_end:
        ex, ey = points[-1]
        px, py = points[-2]
        dx, dy = px - ex, py - ey
        d = math.hypot(dx, dy) or 1
        ox = -dy / d * 14
        oy = dx / d * 14
        # back off from arrow tip
        bx = ex + dx / d * 18
        by = ey + dy / d * 18
        draw.text((bx + ox - 6, by + oy - 10), label_end, fill=color, font=F_CARD)

def main():
    img = Image.new("RGB", (W, H), WHITE)
    draw = ImageDraw.Draw(img)

    for name in COLLECTIONS:
        draw_box(draw, name)

    # ---- Relationship edges (clean, well-routed) ----
    # Each arrow goes FROM the collection holding the FK TO the referenced collection.

    # enterprises.owner_id -> users (right of users <- left of enterprises)
    draw_path(draw, [
        anchor("enterprises", "L", 0.30),
        anchor("users", "R", 0.30),
    ], label_start="1", label_end="1")

    # enterprise_settings.enterprise_id -> enterprises
    draw_path(draw, [
        anchor("enterprise_settings", "L", 0.50),
        anchor("enterprises", "R", 0.50),
    ], label_start="1", label_end="1")

    # conversations.user_id -> users (route via gap between rows, not through enterprises)
    sp = anchor("conversations", "L", 0.20)
    ep = anchor("users", "R", 0.65)
    midx = COL_X[1] - 30
    draw_path(draw, [sp, (midx, sp[1]), (midx, ep[1]), ep],
              label_start="*", label_end="1")

    # conversations.assigned_employee_id -> users
    sp = anchor("conversations", "L", 0.40)
    ep = anchor("users", "R", 0.85)
    midx = COL_X[1] - 60
    draw_path(draw, [sp, (midx, sp[1]), (midx, ep[1]), ep],
              label_start="*", label_end="0..1")

    # notifications.user_id -> users
    draw_path(draw, [
        anchor("notifications", "T", 0.20),
        anchor("users", "B", 0.20),
    ], label_start="*", label_end="1")

    # notifications.conversation_id -> conversations
    draw_path(draw, [
        anchor("notifications", "R", 0.50),
        anchor("conversations", "L", 0.50),
    ], label_start="*", label_end="1")

    # documents.user_id -> users (route ABOVE row 2, then up the left margin)
    ux, uy = anchor("users", "L", 0.85)
    dox, doy = anchor("documents", "T", 0.20)
    y_gap_r1_r2 = (max(box_rect(n)[3] for n in COLLECTIONS if LAYOUT[n][1] == 1) + ROW_Y[2]) / 2
    draw_path(draw, [
        (dox, doy),
        (dox, y_gap_r1_r2),
        (COL_X[0] - 20, y_gap_r1_r2),
        (COL_X[0] - 20, uy),
        (ux, uy),
    ], label_start="*", label_end="1")

    # chat_messages.conversation_id -> conversations
    cx, cy = anchor("chat_messages", "T", 0.40)
    tx, ty = anchor("conversations", "B", 0.30)
    draw_path(draw, [
        (cx, cy),
        (cx, cy - 60),
        (tx, cy - 60),
        (tx, ty),
    ], label_start="*", label_end="1")

    # document_chunks.document_id -> documents
    draw_path(draw, [
        anchor("document_chunks", "L", 0.30),
        anchor("documents", "R", 0.30),
    ], label_start="*", label_end="1")

    # conversation_knowledge.conversation_id -> conversations
    draw_path(draw, [
        anchor("conversation_knowledge", "L", 0.45),
        anchor("conversations", "R", 0.45),
    ], label_start="*", label_end="1")

    # chat_messages.sources[].document_id -> documents (dashed, straight right)
    cm_r = anchor("chat_messages", "R", 0.80)
    doc_l = anchor("documents", "L", 0.75)
    draw_path(draw, [cm_r, doc_l],
              label_start="*", label_end="*", dashed=True)

    # chat_messages.sources[].source_id -> conversation_knowledge (dashed)
    # Route under the TALLEST row-2 box, then up the right side of the canvas
    # (clear of document_chunks), then left into conversation_knowledge's right edge.
    cm_b = anchor("chat_messages", "B", 0.85)
    ck_r = anchor("conversation_knowledge", "R", 0.85)
    y_floor = max(box_rect(n)[3] for n in COLLECTIONS if LAYOUT[n][1] == 2) + 50
    x_outside_right = box_rect("document_chunks")[2] + 30
    draw_path(draw, [
        cm_b,
        (cm_b[0], y_floor),
        (x_outside_right, y_floor),
        (x_outside_right, ck_r[1]),
        ck_r,
    ], label_start="*", label_end="*", dashed=True)

    # ---- Footnote (no grey arrows; covers enterprise_id scope) ----
    note_y = H - 90
    draw.text((40, note_y),
              "Note: every collection carries enterprise_id -> enterprises for tenant scoping; "
              "those edges are omitted to keep the diagram readable.",
              fill=(80, 80, 80), font=F_NOTE)
    draw.text((40, note_y + 32),
              "Solid black = direct ObjectId reference.   "
              "Dashed = reference via embedded sources[] array.   "
              "Cardinalities at each end (1, *, 0..1).",
              fill=(80, 80, 80), font=F_NOTE)

    img.save(OUT, "PNG", dpi=(300, 300))
    print(f"Wrote {OUT}")

if __name__ == "__main__":
    main()
