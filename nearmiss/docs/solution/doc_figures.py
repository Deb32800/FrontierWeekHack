"""Print-quality figures for the solution document, drawn in the deck's style.

Run: /opt/anaconda3/bin/python3 docs/solution/doc_figures.py      (writes docs/solution/figures/doc_*.png)
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
NEARMISS = HERE.parents[1]
OUT = HERE / "figures"
ICONS = OUT / "icons"
FONTS = Path("/Applications/Microsoft PowerPoint.app/Contents/Resources/DFonts")

BRAND, BRAND_T, BRAND_R = (127, 29, 45), (251, 243, 244), (235, 205, 210)
GOLD, GOLD_T, GOLD_R = (161, 98, 7), (254, 248, 234), (239, 217, 163)
INK, TEXT, GREY, FAINT = (24, 20, 22), (55, 50, 52), (107, 101, 103), (160, 154, 156)
LINE, CARD, WHITE = (229, 224, 225), (250, 249, 248), (255, 255, 255)
WATCH_C = (205, 178, 120)
W = 2400


def f(size, weight=""):
    name = {"": "Aptos", "sb": "Aptos-SemiBold", "b": "Aptos-Bold", "xb": "Aptos-ExtraBold", "i": "Aptos-Italic"}[weight]
    return ImageFont.truetype(str(FONTS / f"{name}.ttf"), size)


def wrap(text, font, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if font.getlength(trial) <= width:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + [line] if line else lines


def para(d, xy, text, font, fill, width, gap=1.32):
    x, y = xy
    for line in wrap(text, font, width):
        d.text((x, y), line, font=font, fill=fill)
        y += round(font.size * gap)
    return y


def spaced(d, xy, text, font, fill, spacing):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        x += font.getlength(ch) + spacing
    return x


def icon(name, color, size):
    return Image.open(ICONS / f"{name}_{color}.png").convert("RGBA").resize((size, size), Image.LANCZOS)


def badge(img, xy, name, color, tint, ring, size=104):
    d = ImageDraw.Draw(img)
    x, y = xy
    d.ellipse([x, y, x + size, y + size], fill=tint, outline=ring, width=3)
    ic = icon(name, color, round(size * 0.5))
    img.paste(ic, (x + (size - ic.width) // 2, y + (size - ic.height) // 2), ic)


def card(d, box, fill=CARD, outline=LINE, radius=26, width=3):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def arrow(d, points, color=(150, 143, 145), width=5, head=22):
    d.line(points, fill=color, width=width, joint="curve")
    (x0, y0), (x1, y1) = points[-2], points[-1]
    v = np.array([x1 - x0, y1 - y0], float)
    v /= np.linalg.norm(v)
    p = np.array([-v[1], v[0]])
    tip = np.array([x1, y1])
    d.polygon([tuple(tip), tuple(tip - head * v + head * 0.5 * p), tuple(tip - head * v - head * 0.5 * p)], fill=color)


def mark(size):
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    k = s / 24
    d.rectangle([0, 0, s, s], fill=(255, 199, 44, 255))
    d.polygon([(-2 * k, 14 * k), (10 * k, 2 * k), (15 * k, 2 * k), (3 * k, 14 * k)], fill=(17, 17, 17, 255))
    d.polygon([(5 * k, 22 * k), (21 * k, 10 * k), (21 * k, 15 * k), (14 * k, 22 * k)], fill=(17, 17, 17, 255))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, s - 1, s - 1], radius=round(5 * k), fill=255)
    img.putalpha(mask)
    return img.resize((size, size), Image.LANCZOS)


def save(img, name):
    img.convert("RGB").save(OUT / f"doc_{name}.png", optimize=True)
    print("wrote", name, img.size)


# --------------------------------------------------------------------------- cover banner

def banner():
    bw, bh = 3300, 1180
    yy, xx = np.mgrid[0:bh, 0:bw].astype(float)
    t = (xx / bw + yy / bh) / 2
    stops = [(0, (20, 1, 3)), (0.6, (54, 4, 12)), (1, (86, 7, 22))]
    base = np.zeros((bh, bw, 3))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        m = (t >= t0) & (t <= t1)
        a = ((t - t0) / (t1 - t0))[m][:, None]
        base[m] = np.array(c0) * (1 - a) + np.array(c1) * a
    r = np.hypot((xx / bw - 0.78) * bw, (yy / bh - 0.62) * bh) / (0.75 * np.hypot(bw, bh) / np.sqrt(2))
    r = np.clip(r, 0, 1)[..., None]
    over = np.array([142, 15, 36]) * (1 - r) + np.array([0, 0, 0]) * r
    alpha = 0.38 * (1 - r) + 0.2 * r
    img = Image.fromarray((base * (1 - alpha) + over * alpha).clip(0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    left = 315
    spaced(d, (left, 170), "MICROSOFT AGENT-A-THON  ·  LEVEL 3 ARCHITECT  ·  BUILT ON MICROSOFT FOUNDRY", f(42, "sb"), (217, 169, 178), 6)
    m = mark(250)
    img.paste(m, (left, 360), m)
    d.text((left + 250 + 70, 360 + 125), "NearMiss", font=f(250, "b"), fill=WHITE, anchor="lm")
    d.text((left, 720), "No safety warning goes unanswered.", font=f(104), fill=(243, 214, 219))
    d.text((left, 905), "A multi-agent safety-warning system built on Microsoft Foundry", font=f(54), fill=(226, 196, 202))
    img.convert("RGB").save(OUT / "doc_banner.png", optimize=True)
    print("wrote banner", img.size)


# --------------------------------------------------------------------------- key numbers

def kpis():
    items = [("6", "Foundry agents, each with one job"), ("18 s", "from the worker's report to STOP WORK on the phone"),
             ("33/34", "verdicts exact; the one miss was rated too low"), ("1 h 42 min", "earlier than the Itaewon crush, in the replay")]
    h = 440
    img = Image.new("RGB", (W, h), WHITE)
    d = ImageDraw.Draw(img)
    gap, tw = 36, (W - 3 * 36) // 4
    for i, (num, label) in enumerate(items):
        x = i * (tw + gap)
        card(d, [x, 4, x + tw, h - 4], fill=BRAND_T, outline=BRAND_R)
        d.rectangle([x + 2, 30, x + 12, h - 30], fill=BRAND)
        size = 118
        while f(size, "xb").getlength(num) > tw - 100:
            size -= 2
        d.text((x + 56, 50 + (118 - size) // 2), num, font=f(size, "xb"), fill=BRAND)
        para(d, (x + 58, 225), label, f(44), TEXT, tw - 100)
    save(img, "kpis")


# --------------------------------------------------------------------------- the problem

def problem():
    h = 1100
    img = Image.new("RGB", (W, h), WHITE)
    d = ImageDraw.Draw(img)
    pains = [("FaRegFileAlt", "Reports get lost", "They arrive by phone, on paper and in chats, across different shifts."),
             ("FaEyeSlash", "Nobody sees the pattern", "Each report is handled on its own, so a repeat warning looks new."),
             ("FaUserSlash", "Nobody is in charge", "No one owns the report, and there is no deadline."),
             ("FaCommentSlash", "Workers give up", "When nothing happens, people stop reporting.")]
    cw, ch, gap = 640, 510, 40
    for i, (ic, title, text) in enumerate(pains):
        x, y = (i % 2) * (cw + gap), (i // 2) * (ch + gap)
        card(d, [x, y, x + cw, y + ch])
        badge(img, (x + 48, y + 48), ic, "brand", BRAND_T, BRAND_R, 120)
        d.text((x + 48, y + 200), title, font=f(48, "b"), fill=INK)
        para(d, (x + 48, y + 280), text, f(42), GREY, cw - 96)
    x0 = 2 * cw + gap + 110
    spaced(d, (x0, 6), "IT KEEPS HAPPENING", f(36, "b"), GREY, 5)
    cases = [("Itaewon, Seoul, 2022", "11 calls to the police in 4 hours", "159 died"),
             ("Beirut, 2020", "Officials warned in writing at least 6 times", "218 died"),
             ("Surfside, Florida, 2021", "Damage reported in 2018 and again in 2021", "98 died"),
             ("Grenfell Tower, London, 2017", "Residents warned about fire safety for years", "72 died")]
    y = 80
    for name, fact, toll in cases:
        d.line([x0, y, W, y], fill=LINE, width=3)
        d.text((x0, y + 28), name, font=f(50, "b"), fill=INK)
        d.text((W, y + 28), toll, font=f(50, "b"), fill=BRAND, anchor="ra")
        d.text((x0, y + 98), fact, font=f(42), fill=GREY)
        y += 218
    d.line([x0, y, W, y], fill=LINE, width=3)
    d.text((x0, y + 30), "Every year, ", font=f(42), fill=GREY)
    xx = x0 + f(42).getlength("Every year, ")
    d.text((xx, y + 30), "2.93 million people", font=f(42, "b"), fill=INK)
    d.text((x0, y + 88), "die because of their work (ILO).", font=f(42), fill=GREY)
    save(img, "problem")


# --------------------------------------------------------------------------- how it works

def how():
    h = 590
    img = Image.new("RGB", (W, h), WHITE)
    d = ImageDraw.Draw(img)
    steps = [("FaMobileAlt", "Report", "Speak, type or send a photo, in any language.", "gold"),
             ("FaLink", "Connect", "NearMiss finds every earlier report about the same equipment.", "brand"),
             ("FaClipboardCheck", "Score", "Fixed safety rules decide how urgent it is. No guessing.", "brand"),
             ("FaBookOpen", "Compare", "It shows a real disaster that started the same way.", "brand"),
             ("FaUserCheck", "Decide", "The safety manager approves or closes it. The worker sees the result.", "gold")]
    gap = 58
    cw = (W - 4 * gap) // 5
    ch = 560
    for i, (ic, title, text, kind) in enumerate(steps):
        x = i * (cw + gap)
        tint, ring = (GOLD_T, GOLD_R) if kind == "gold" else (CARD, LINE)
        card(d, [x, 0, x + cw, ch], fill=tint, outline=ring)
        badge(img, (x + 40, 40), ic, kind, GOLD_T if kind == "gold" else BRAND_T, GOLD_R if kind == "gold" else BRAND_R, 112)
        d.text((x + 40, 200), f"{i + 1}. {title}", font=f(52, "b"), fill=INK)
        para(d, (x + 40, 285), text, f(40), GREY, cw - 80)
        if i < 4:
            arrow(d, [(x + cw + 8, ch // 2), (x + cw + gap - 8, ch // 2)], color=(190, 160, 166), width=5, head=18)
    save(img, "how")


# --------------------------------------------------------------------------- score breakdown

def score():
    sys.path.insert(0, str(NEARMISS))
    import engine
    st = engine.new_state()
    payload = {"text": "Gas smell here again. The safety valve is off for testing and the day shift didn't know.",
               "asset_id": "P-101", "hazard_type": "gas_release", "safeguard_bypassed": True, "handover_gap": True,
               "immediate_danger": True, "shift": "day"}
    r = engine.file_report(st, payload, dry_run=True)
    lines, total, verdict = r["risk"]["breakdown"], r["risk"]["score"], r["risk"]["verdict"]
    assert total == 140 and verdict == "ACT NOW", (total, verdict)
    row, top = 104, 10
    h = top + len(lines) * row + 400
    img = Image.new("RGB", (W, h), WHITE)
    d = ImageDraw.Draw(img)
    lx, bx, bw = 0, 1240, 980
    for i, l in enumerate(lines):
        y = top + i * row
        if i % 2 == 0:
            d.rectangle([0, y - 6, W, y + row - 10], fill=CARD)
        d.text((lx + 24, y + 6), l["rule"], font=f(42, "b"), fill=INK)
        d.text((lx + 24, y + 54), l["why"][0].upper() + l["why"][1:], font=f(32), fill=GREY)
        d.rectangle([bx, y + 22, bx + bw * l["points"] / 40, y + 70], fill=BRAND)
        d.text((W - 24, y + 22), f"+{l['points']}", font=f(46, "b"), fill=BRAND, anchor="ra")
    y = top + len(lines) * row + 20
    d.line([0, y, W, y], fill=INK, width=4)
    d.text((24, y + 30), "Total", font=f(52, "b"), fill=INK)
    d.text((W - 24, y + 22), f"{total}", font=f(80, "xb"), fill=BRAND, anchor="ra")
    d.text((W - 190, y + 50), "ACT NOW", font=f(44, "b"), fill=BRAND, anchor="ra")
    sy, sx0, sx1, smax = y + 200, 24, W - 24, 150
    px = lambda v: sx0 + (sx1 - sx0) * v / smax
    bands = [(0, 25, "LOG", (236, 233, 234), GREY), (25, 50, "WATCH", (246, 236, 213), (122, 90, 30)),
             (50, 90, "ESCALATE", (240, 215, 160), (110, 70, 5)), (90, 150, "ACT NOW", (232, 200, 206), BRAND)]
    for a, b, name, fill, ink in bands:
        d.rectangle([px(a), sy, px(b), sy + 90], fill=fill)
        d.text(((px(a) + px(b)) / 2, sy + 45), name, font=f(38, "b"), fill=ink, anchor="mm")
        d.text((px(a), sy + 105), str(a), font=f(32), fill=GREY, anchor="ma")
    d.text((px(150), sy + 105), "150", font=f(32), fill=GREY, anchor="ra")
    mx = px(total)
    d.polygon([(mx, sy - 6), (mx - 22, sy - 44), (mx + 22, sy - 44)], fill=INK)
    d.line([mx, sy - 6, mx, sy + 90], fill=INK, width=5)
    save(img, "score")


# --------------------------------------------------------------------------- architecture

def architecture():
    h = 1330
    img = Image.new("RGB", (W, h), WHITE)
    d = ImageDraw.Draw(img)

    def bullets(x, y, items, width, font=f(38), color=TEXT, dot=FAINT):
        for it in items:
            d.ellipse([x, y + 18, x + 12, y + 30], fill=dot)
            y = para(d, (x + 30, y), it, font, color, width - 30, 1.25) + 14
        return y

    lw = 600
    card(d, [0, 0, lw, 560], fill=GOLD_T, outline=GOLD_R)
    badge(img, (40, 40), "FaMobileAlt", "gold", WHITE, GOLD_R, 96)
    d.text((160, 66), "Worker phone", font=f(50, "b"), fill=GOLD)
    bullets(44, 180, ["Voice, photo or text, in any language", "No name needed: opens with a site code", "Sees the answer and what was done"], lw - 80)
    card(d, [0, 650, lw, 1210], fill=GOLD_T, outline=GOLD_R)
    badge(img, (40, 690), "FaLaptop", "gold", WHITE, GOLD_R, 96)
    d.text((160, 716), "Manager desk", font=f(50, "b"), fill=GOLD)
    bullets(44, 830, ["Personal sign-in", "Live warnings, most urgent first", "Approve, downgrade or close, with their name"], lw - 80)

    mx, mw = 700, 560
    card(d, [mx, 0, mx + mw, 1210])
    badge(img, (mx + 40, 40), "FaServer", "grey", WHITE, LINE, 96)
    d.text((mx + 160, 50), "NearMiss website", font=f(46, "b"), fill=INK)
    d.text((mx + 160, 106), "and engine", font=f(46, "b"), fill=INK)
    d.text((mx + 44, 200), "Azure Functions · Python", font=f(38, "sb"), fill=GREY)
    bullets(mx + 44, 280, ["Sends each report to the agents", "Engine finds the equipment and links earlier reports",
                           "Engine scores with fixed rules", "Stores reports and decisions", "Site code, sign-in and request limits",
                           "Azure AI Speech: voice in and out"], mw - 80)
    arrow(d, [(lw + 12, 280), (mx - 12, 280)])
    arrow(d, [(mx - 12, 930), (lw + 12, 930)])

    fx = 1540
    fw = W - fx
    card(d, [fx, 0, W, 1210], fill=BRAND_T, outline=BRAND_R)
    d.text((fx + 44, 44), "Microsoft Foundry", font=f(52, "b"), fill=BRAND)
    card(d, [fx + 44, 140, W - 44, 250], fill=WHITE, outline=BRAND_R, radius=18)
    d.text(((fx + W) / 2, 175), "Six agents, one workflow", font=f(34, "sb"), fill=INK, anchor="mm")
    d.text(((fx + W) / 2, 218), "Microsoft Agent Framework", font=f(32), fill=GREY, anchor="mm")
    names = ["Intake", "Pattern", "Precedent", "Brief", "Recorder", "Replay"]
    ag = 24
    aw, ah = (fw - 88 - 2 * ag) // 3, 100
    for i, n in enumerate(names):
        x, y = fx + 44 + (i % 3) * (aw + ag), 290 + (i // 3) * (ah + ag)
        card(d, [x, y, x + aw, y + ah], fill=WHITE, outline=BRAND_R, radius=16)
        d.rectangle([x + 16, y + 28, x + 23, y + ah - 28], fill=BRAND)
        d.text((x + aw / 2 + 10, y + ah / 2), n, font=f(36, "b"), fill=INK, anchor="mm")
    facts = [("Knowledge", "7 investigations + the site rules"), ("Memory", "past decisions and standing instructions"),
             ("Prompt Shields", "stops tricks on the AI"), ("Traces and evaluations", "every run recorded")]
    y = 580
    for k, v in facts:
        d.text((fx + 44, y), k, font=f(38, "b"), fill=INK)
        d.text((fx + 44, y + 50), v, font=f(34), fill=GREY)
        y += 118
    d.text((fx + 44, 1080), "All six agents use gpt-5.4-mini.", font=f(34), fill=GREY)
    d.text((fx + 44, 1130), "No keys in prompts or the browser.", font=f(34), fill=GREY)
    gx = (mx + mw + fx) / 2
    arrow(d, [(mx + mw + 12, 420), (fx - 12, 420)], color=BRAND)
    arrow(d, [(fx - 12, 780), (mx + mw + 12, 780)], color=BRAND)
    d.text((gx, 340), "runs the", font=f(30), fill=GREY, anchor="mm")
    d.text((gx, 376), "agents", font=f(30), fill=GREY, anchor="mm")
    d.text((gx, 470), "managed", font=f(30, "sb"), fill=GREY, anchor="mm")
    d.text((gx, 506), "identity", font=f(30, "sb"), fill=GREY, anchor="mm")
    d.text((gx, 700), "calls the", font=f(30), fill=GREY, anchor="mm")
    d.text((gx, 736), "engine", font=f(30), fill=GREY, anchor="mm")
    d.text((gx, 830), "OpenAPI", font=f(30, "sb"), fill=GREY, anchor="mm")
    d.text((gx, 866), "tools", font=f(30, "sb"), fill=GREY, anchor="mm")
    d.text((0, 1260), "Application Insights holds the traces and logs for the website, the engine and every agent run.", font=f(36), fill=GREY)
    save(img, "architecture")


# --------------------------------------------------------------------------- workflow

def workflow():
    h = 1080
    img = Image.new("RGB", (W, h), WHITE)
    d = ImageDraw.Draw(img)
    nw, nh = 340, 124
    c = [20, 418, 816, 1214, 1612, 2010]
    rows = {"top": 40, "upper": 120, "mid": 330, "low": 540, "worker": 640, "rec": 800}
    nodes = {
        "router": (c[0], rows["mid"], "Router", "reads the request", "grey"),
        "replay": (c[1], rows["top"], "Replay agent", "real disasters", "agent"),
        "intake": (c[1], rows["mid"], "Intake agent", "words + photo → facts", "agent"),
        "worker": (c[1], rows["worker"], "Worker answers", "one question", "person"),
        "pattern": (c[2], rows["mid"], "Pattern agent", "files it · engine scores", "agent"),
        "precedent": (c[3], rows["upper"], "Precedent agent", "site rules · real case", "agent"),
        "brief": (c[4], rows["mid"], "Brief agent", "brief · memory", "agent"),
        "manager": (c[5], rows["upper"], "Safety Manager", "decides", "person"),
        "done": (c[5], rows["low"], "Done", "no decision needed", "grey"),
        "recorder": (c[5], rows["rec"], "Recorder agent", "records the decision", "agent"),
    }
    style = {"agent": (WHITE, BRAND), "person": (GOLD_T, GOLD), "grey": ((244, 242, 242), (170, 164, 166))}
    tf, sf, lf = f(36, "b"), f(29), f(30)
    for _, _, title, sub, _ in nodes.values():
        assert tf.getlength(title) <= nw - 60 and sf.getlength(sub) <= nw - 60, (title, sub)

    mid = lambda n: nodes[n][1] + nh // 2
    right = lambda n: nodes[n][0] + nw
    left = lambda n: nodes[n][0]
    grey = (135, 128, 130)

    def label(text, x, y, anchor="la"):
        w = lf.getlength(text)
        x0 = x - w if anchor == "ra" else x
        d.rounded_rectangle([x0 - 10, y - 4, x0 + w + 10, y + 38], radius=8, fill=WHITE)
        d.text((x0, y), text, font=lf, fill=GREY)

    b1, pb, b3, b4, b5 = 389, 787, 1583, 1981, 2385
    arrow(d, [(right("router"), mid("router")), (b1, mid("router")), (b1, mid("replay")), (left("replay"), mid("replay"))], grey)
    label("REPLAY", b1 - 14, 200, "ra")
    arrow(d, [(right("router"), mid("router")), (left("intake"), mid("intake"))], grey)
    arrow(d, [(190, rows["mid"] + nh), (190, 980), (b4, 980), (b4, mid("recorder")), (left("recorder"), mid("recorder"))], grey)
    label("STATUS, or a decision typed in", 760, 940)
    arrow(d, [(540, rows["mid"] + nh), (540, rows["worker"])], grey)
    label("unclear?", 526, 520, "ra")
    arrow(d, [(640, rows["worker"]), (640, rows["mid"] + nh)], grey)
    label("answer", 656, 520)
    arrow(d, [(right("intake"), mid("intake")), (left("pattern"), mid("pattern"))], grey)
    arrow(d, [(right("pattern"), mid("pattern")), (1185, mid("pattern")), (1185, mid("precedent")), (left("precedent"), mid("precedent"))], BRAND)
    label("ESCALATE / ACT NOW", 1171, 255, "ra")
    arrow(d, [(right("pattern"), mid("pattern")), (left("brief"), mid("brief"))], grey)
    label("LOG / WATCH", 1240, mid("pattern") + 18)
    arrow(d, [(right("precedent"), mid("precedent")), (b3, mid("precedent")), (b3, mid("brief")), (left("brief"), mid("brief"))], BRAND)
    arrow(d, [(right("brief"), mid("brief")), (b4, mid("brief")), (b4, mid("manager")), (left("manager"), mid("manager"))], BRAND)
    label("needs a decision", b4 - 14, 255, "ra")
    arrow(d, [(right("brief"), mid("brief")), (b4, mid("brief")), (b4, mid("done")), (left("done"), mid("done"))], grey)
    label("LOG / WATCH", b4 - 14, 520, "ra")
    arrow(d, [(right("manager"), mid("manager")), (b5, mid("manager")), (b5, mid("recorder")), (right("recorder"), mid("recorder"))], GOLD)
    label("decision", b5 - 14, 730, "ra")

    for name, (x, y, title, sub, kind) in nodes.items():
        fill, edge = style[kind]
        d.rounded_rectangle([x + 4, y + 8, x + nw + 4, y + nh + 8], radius=20, fill=(234, 230, 231))
        d.rounded_rectangle([x, y, x + nw, y + nh], radius=20, fill=fill, outline=edge, width=5 if kind != "grey" else 4)
        if kind == "agent":
            d.rounded_rectangle([x + 18, y + 28, x + 26, y + nh - 28], radius=4, fill=BRAND)
        d.text((x + 44, y + 22), title, font=tf, fill=INK)
        d.text((x + 44, y + 74), sub, font=sf, fill=GREY)

    x = 0
    for kind, text in [("agent", "Foundry agent"), ("person", "a person decides"), ("grey", "routing in code")]:
        fill, edge = style[kind]
        d.rounded_rectangle([x, 1032, x + 46, 1066], radius=8, fill=fill, outline=edge, width=4)
        d.text((x + 62, 1030), text, font=f(32), fill=GREY)
        x += 420
    save(img, "workflow")


# --------------------------------------------------------------------------- production readiness

def readiness():
    h = 880
    img = Image.new("RGB", (W, h), WHITE)
    d = ImageDraw.Draw(img)
    cols = [("FaEye", "Observe", ["Every agent run traced in Foundry", "Tool calls, model calls, time and tokens",
                                  "Website requests and errors logged", "Every decision stored with name and time"]),
            ("FaFlask", "Evaluate", ["34 test reports with exact answers", "4 of them try to trick the AI",
                                     "Verdict, equipment, hazard and facts checked", "Every run logged in Foundry"]),
            ("FaShieldAlt", "Govern", ["Scores come from fixed rules in code", "Prompt Shields, then a check in code",
                                       "A person decides every stop-work", "Each agent reaches only its own tools"])]
    gap = 50
    cw = (W - 2 * gap) // 3
    for i, (ic, title, items) in enumerate(cols):
        x = i * (cw + gap)
        card(d, [x, 0, x + cw, 580])
        d.rounded_rectangle([x, 0, x + cw, 130], radius=26, fill=BRAND)
        d.rectangle([x, 100, x + cw, 130], fill=BRAND)
        ic_img = icon(ic, "white", 64)
        img.paste(ic_img, (x + 44, 33), ic_img)
        d.text((x + 132, 65), title, font=f(54, "b"), fill=WHITE, anchor="lm")
        y = 175
        for it in items:
            d.ellipse([x + 44, y + 19, x + 58, y + 33], fill=BRAND)
            y = para(d, (x + 80, y), it, f(40), TEXT, cw - 120, 1.25) + 22
    band = [("33/34", "verdicts exact"), ("34/34", "equipment exact"), ("4/4", "trick reports scored right"), ("2", "points where a person decides")]
    d.rounded_rectangle([0, 620, W, h], radius=26, fill=(40, 8, 14))
    bw = W // 4
    for i, (num, text) in enumerate(band):
        x = i * bw + 60
        d.text((x, 668), num, font=f(92, "xb"), fill=WHITE)
        d.text((x, 783), text, font=f(38), fill=(226, 196, 202))
    save(img, "readiness")


# --------------------------------------------------------------------------- replays

def replays():
    sys.path.insert(0, str(NEARMISS))
    import engine
    colors = {"LOG": (200, 196, 197), "WATCH": WATCH_C, "ESCALATE": GOLD, "ACT NOW": BRAND}
    cases = [("itaewon", "Itaewon crowd crush, Seoul", "29 October 2022", "159 died", "call", lambda t: t.strftime("%-I:%M %p").lower().replace(" ", " ")),
             ("beirut", "Beirut port explosion", "4 August 2020", "218 died", "warning", lambda t: t.strftime("%Y")),
             ("surfside", "Champlain Towers South, Surfside", "24 June 2021", "98 died", "warning", lambda t: t.strftime("%b %Y"))]
    ph = 500
    h = len(cases) * ph + 110
    img = Image.new("RGB", (W, h), WHITE)
    d = ImageDraw.Draw(img)
    for k, (cid, title, date, toll, unit, fmt) in enumerate(cases):
        r = engine.replay(cid)
        y0 = k * ph
        card(d, [0, y0, W, y0 + ph - 40])
        d.text((44, y0 + 34), title, font=f(50, "b"), fill=INK)
        d.text((44 + f(50, "b").getlength(title) + 24, y0 + 44), date, font=f(40), fill=GREY)
        d.text((W - 44, y0 + 34), toll, font=f(50, "b"), fill=BRAND, anchor="ra")
        times = [datetime.fromisoformat(s["time"]) for s in r["steps"]]
        event = datetime.fromisoformat(r["event"]["time"])
        t0, t1 = times[0], event
        ax0, ax1, ay = 90, W - 150, y0 + 270
        span = (t1 - t0).total_seconds()
        px = lambda t: ax0 + (ax1 - ax0) * (t - t0).total_seconds() / span
        d.line([ax0, ay, ax1, ay], fill=LINE, width=6)
        first = r["nearmiss_would_have_said_act_now"] or r["nearmiss_would_have_escalated"]
        key = first["warning"]
        verdict_key = r["steps"][key - 1]["nearmiss_verdict"]
        kx = px(times[key - 1])
        d.rectangle([kx, ay - 10, px(event), ay + 10], fill=(232, 200, 206) if verdict_key == "ACT NOW" else (240, 222, 180))
        for s, t in zip(r["steps"], times):
            x = px(t)
            rad = 24 if s["warning"] == key else 17
            d.ellipse([x - rad, ay - rad, x + rad, ay + rad], fill=colors[s["nearmiss_verdict"]], outline=WHITE, width=4)
        ex = px(event)
        d.line([ex - 22, ay - 22, ex + 22, ay + 22], fill=INK, width=9)
        d.line([ex - 22, ay + 22, ex + 22, ay - 22], fill=INK, width=9)
        d.text((ex, ay + 44), "disaster", font=f(32, "b"), fill=INK, anchor="ma")
        d.text((ax0 - 20, ay + 44), r["steps"][0]["time_label"], font=f(32), fill=GREY, anchor="la")
        n = r["warnings_on_record"]
        note = (f"{verdict_key} at {unit} {key} of {n} · {r['steps'][key - 1]['time_label']} · "
                f"{first['time_before_event']} before")
        nx = min(max(kx - 40, 44), W - 44 - f(40, "b").getlength(note))
        d.line([kx, ay - 28, kx, ay - 70], fill=colors[verdict_key], width=4)
        d.text((nx, ay - 122), note, font=f(40, "b"), fill=colors[verdict_key])
        sub = {"itaewon": "11 emergency calls to the police about the same alley",
               "beirut": "8 written warnings about the stored ammonium nitrate",
               "surfside": "2 reports of damage under the pool deck; NearMiss never reaches ACT NOW, and the replay says so"}[cid]
        d.text((44, y0 + 380), sub, font=f(36), fill=GREY)
    x = 0
    for name in ["WATCH", "ESCALATE", "ACT NOW"]:
        d.ellipse([x, h - 70, x + 36, h - 34], fill=colors[name])
        d.text((x + 52, h - 72), name, font=f(34, "b"), fill=TEXT)
        x += 300
    d.line([x + 4, h - 66, x + 34, h - 36], fill=INK, width=7)
    d.line([x + 4, h - 36, x + 34, h - 66], fill=INK, width=7)
    d.text((x + 52, h - 72), "the disaster", font=f(34, "b"), fill=TEXT)
    save(img, "replays")
    for k in range(len(cases)):
        bottom = h if k == len(cases) - 1 else (k + 1) * ph - 40
        save(img.crop((0, k * ph, W, bottom)), f"replays_{k + 1}")


if __name__ == "__main__":
    which = sys.argv[1:] or ["banner", "kpis", "problem", "how", "score", "architecture", "workflow", "readiness", "replays"]
    for name in which:
        globals()[name]()
