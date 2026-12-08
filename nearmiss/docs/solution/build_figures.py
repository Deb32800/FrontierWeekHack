"""Figures for the solution document, from the deck, the demo recordings and the Foundry screenshots in final/.

Run: /opt/anaconda3/bin/python3 docs/solution/build_figures.py      (writes docs/solution/figures/*.png)
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
NEARMISS = HERE.parents[1]
FINAL = NEARMISS.parent / "final"
OUT = HERE / "figures"
sys.path.insert(0, str(NEARMISS / "video" / "demo"))
import make_demo  # noqa: E402

FONTS = Path("/Applications/Microsoft PowerPoint.app/Contents/Resources/DFonts")
BRAND, GOLD, INK, GREY, PAPER = (127, 29, 45), (161, 98, 7), (24, 20, 22), (110, 104, 106), (250, 247, 247)
W, H = 1920, 1080


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def frame(src, at, scale=None):
    out = Path(tempfile.mkdtemp()) / "f.png"
    vf = ["-vf", scale] if scale else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(src), "-frames:v", "1", *vf, str(out)], check=True)
    return out


def deck_slides():
    folder = Path(tempfile.mkdtemp())
    subprocess.run(["pdftoppm", "-scale-to-x", str(W), "-scale-to-y", str(H), "-png", str(FINAL / "NearMiss_Deck.pdf"),
                    str(folder / "s")], check=True)
    for f in folder.glob("s-*.png"):
        Image.open(f).save(OUT / f"slide{int(f.stem.split('-')[1])}.png")


def hero():
    make_demo.HIGHLIGHTS = []
    laptop = frame(make_demo.LAPTOP_SRC, 35.0, "scale=2240:1400")
    phone = frame(make_demo.PHONE_SRC, 55.0, f"scale=-2:{make_demo.PHONE_H}")
    shot = make_demo.render([(-1e9, 1e9, [phone])], [(-1e9, 1e9, [laptop])], None, only=[17.9])[0]
    Image.fromarray(shot).save(OUT / "hero.png")


def soft_shadow(size, radius, blur=26, alpha=90):
    w, h = size
    m = Image.new("L", (w + 4 * blur, h + 4 * blur))
    ImageDraw.Draw(m).rounded_rectangle([2 * blur, 2 * blur + 12, 2 * blur + w, 2 * blur + h + 12], radius=radius, fill=alpha)
    return m.filter(ImageFilter.GaussianBlur(blur))


def phone_card(img, height):
    img = img.resize((round(img.width * height / img.height), height), Image.LANCZOS)
    r, bez = round(height * 0.055), 12
    body = Image.new("RGBA", (img.width + 2 * bez, height + 2 * bez))
    ImageDraw.Draw(body).rounded_rectangle([0, 0, body.width - 1, body.height - 1], radius=r + bez, fill=(18, 16, 17, 255))
    mask = Image.new("L", img.size)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius=r, fill=255)
    body.paste(img, (bez, bez), mask)
    return body, r + bez


def phones():
    canvas = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(canvas)
    steps = [(27.6, "1", "The worker sends a photo", "of the tag and one sentence"),
             (55.0, "2", "NearMiss answers", "STOP WORK, report 3 on P-101"),
             (76.6, "3", "The worker sees the decision", "work stopped, by whom")]
    xs = [150, 735, 1320]
    for x, (at, n, title, sub) in zip(xs, steps):
        body, r = phone_card(Image.open(frame(make_demo.PHONE_SRC, at)).convert("RGB"), 820)
        cx = x + 225
        sh = soft_shadow(body.size, r)
        canvas.paste((0, 0, 0), (cx - body.width // 2 - 52, 70 - 52), sh)
        canvas.paste(body, (cx - body.width // 2, 70), body)
        d.ellipse([cx - 160, 935, cx - 116, 979], fill=BRAND)
        d.text((cx - 138, 957), n, font=font("Aptos-Bold.ttf", 26), fill=(255, 255, 255), anchor="mm")
        d.text((cx - 100, 936), title, font=font("Aptos-Bold.ttf", 30), fill=INK)
        d.text((cx - 100, 978), sub, font=font("Aptos.ttf", 26), fill=GREY)
    canvas.save(OUT / "phone.png")


def crop(src, box, name, border=True):
    img = Image.open(src).convert("RGB").crop(box)
    if border:
        framed = Image.new("RGB", (img.width + 4, img.height + 4), (205, 198, 200))
        framed.paste(img, (2, 2))
        img = framed
    img.save(OUT / f"{name}.png")


def desk():
    crop(frame(make_demo.LAPTOP_SRC, 35.0), (1322, 425, 3312, 1790), "desk_report")
    crop(frame(make_demo.LAPTOP_SRC, 45.8), (1322, 850, 3312, 1890), "desk_brief")


def foundry():
    crop(FINAL / "allagents_foundry.png", (480, 135, 2985, 1100), "foundry_agents", border=False)
    crop(frame(FINAL / "foundryrecord.mov", 8.0), (240, 75, 2760, 1515), "foundry_trace", border=False)
    crop(frame(FINAL / "fooundry evaluations.mov", 5.5), (450, 150, 2985, 1250), "foundry_evals", border=False)


def workflow():
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((70, 56), "MULTI-AGENT WORKFLOW · MICROSOFT AGENT FRAMEWORK", font=font("Aptos-SemiBold.ttf", 24), fill=BRAND)
    d.text((70, 96), "Six Foundry agents, connected in code, with two pauses for people",
           font=font("Aptos-Bold.ttf", 46), fill=INK)
    d.text((70, 162), "Every agent node calls the real Foundry agent of the same name, so every run is traced in Foundry.",
           font=font("Aptos.ttf", 27), fill=GREY)

    nw, nh = 262, 96
    c = [30, 350, 665, 985, 1305, 1615]
    nodes = {  # name: (x, y, title, subtitle, kind)
        "router": (c[0], 520, "Router", "start", "grey"),
        "replay": (c[1], 300, "Replay agent", "real disasters, same rules", "agent"),
        "intake": (c[1], 520, "Intake agent", "words + photo → facts", "agent"),
        "worker": (c[1], 760, "Worker answers", "one question, if unclear", "person"),
        "pattern": (c[2], 520, "Pattern agent", "files it · engine scores", "agent"),
        "precedent": (c[3], 360, "Precedent agent", "site rules · real case", "agent"),
        "brief": (c[4], 520, "Brief agent", "decision brief · memory", "agent"),
        "manager": (c[5], 360, "Safety Manager", "approve, downgrade, close", "person"),
        "done": (c[5], 680, "Done", "no decision needed", "grey"),
        "recorder": (c[5], 880, "Recorder agent", "records the decision", "agent"),
    }
    style = {"agent": ((255, 255, 255), BRAND, INK), "person": ((253, 246, 231), GOLD, INK),
             "grey": ((244, 242, 242), (170, 164, 166), INK)}
    title_f, sub_f = font("Aptos-Bold.ttf", 26), font("Aptos.ttf", 19)
    for _, _, title, sub, _ in nodes.values():
        assert title_f.getlength(title) <= nw - 40 and sub_f.getlength(sub) <= nw - 40, (title, sub)

    def arrow(points, label=None, at=None, color=(120, 112, 115), right=False):
        d.line(points, fill=color, width=4, joint="curve")
        (x0, y0), (x1, y1) = points[-2], points[-1]
        v = np.array([x1 - x0, y1 - y0], float)
        v /= np.linalg.norm(v)
        p = np.array([-v[1], v[0]])
        tip = np.array([x1, y1])
        d.polygon([tuple(tip), tuple(tip - 18 * v + 9 * p), tuple(tip - 18 * v - 9 * p)], fill=color)
        if label:
            f = font("Aptos.ttf", 22)
            x, y = at
            if right:
                x -= f.getlength(label)
            d.rounded_rectangle([x - 8, y - 4, x + f.getlength(label) + 8, y + 28], radius=6, fill=(255, 255, 255))
            d.text((x, y), label, font=f, fill=GREY)

    mid = lambda n: nodes[n][1] + nh // 2
    right = lambda n: nodes[n][0] + nw
    left = lambda n: nodes[n][0]
    bus1, bus2, bus3, bus4 = 321, 636, 1276, 1586
    arrow([(right("router"), mid("router")), (bus1, mid("router")), (bus1, mid("replay")), (left("replay"), mid("replay"))],
          "REPLAY <case>", (bus1 - 12, 420), right=True)
    arrow([(right("router"), mid("router")), (left("intake"), mid("intake"))])
    arrow([(150, 616), (150, 1000), (bus4, 1000), (bus4, mid("recorder")), (left("recorder"), mid("recorder"))],
          "STATUS, or a decision typed in", (640, 964))
    arrow([(440, 616), (440, 760)], "unclear?", (430, 672), right=True)
    arrow([(520, 760), (520, 616)], "answer", (534, 672))
    arrow([(right("intake"), mid("intake")), (left("pattern"), mid("pattern"))])
    pb = 956
    arrow([(right("pattern"), mid("pattern")), (pb, mid("pattern")), (pb, mid("precedent")), (left("precedent"), mid("precedent"))],
          "ESCALATE / ACT NOW", (pb - 12, 470), right=True)
    arrow([(right("pattern"), mid("pattern")), (left("brief"), mid("brief"))], "LOG / WATCH", (1050, 584))
    arrow([(right("precedent"), mid("precedent")), (bus3, mid("precedent")), (bus3, mid("brief")), (left("brief"), mid("brief"))])
    arrow([(right("brief"), mid("brief")), (bus4, mid("brief")), (bus4, mid("manager")), (left("manager"), mid("manager"))],
          "needs a decision", (bus4 - 12, 470), right=True)
    arrow([(right("brief"), mid("brief")), (bus4, mid("brief")), (bus4, mid("done")), (left("done"), mid("done"))],
          "LOG / WATCH", (bus4 - 12, 640), right=True)
    arrow([(right("manager"), mid("manager")), (1898, mid("manager")), (1898, mid("recorder")), (right("recorder"), mid("recorder"))],
          "decision", (1886, 812), right=True)

    for name, (x, y, title, sub, kind) in nodes.items():
        fill, edge, ink = style[kind]
        d.rounded_rectangle([x + 3, y + 6, x + nw + 3, y + nh + 6], radius=16, fill=(232, 228, 229))
        d.rounded_rectangle([x, y, x + nw, y + nh], radius=16, fill=fill, outline=edge, width=4 if kind != "grey" else 3)
        if kind == "agent":
            d.rounded_rectangle([x + 14, y + 22, x + 20, y + nh - 22], radius=3, fill=BRAND)
        d.text((x + 34, y + 20), title, font=title_f, fill=ink)
        d.text((x + 34, y + 58), sub, font=sub_f, fill=GREY)

    legend = [("agent", "Foundry agent"), ("person", "a person decides"), ("grey", "routing")]
    x = 70
    for kind, text in legend:
        fill, edge, _ = style[kind]
        d.rounded_rectangle([x, 1032, x + 34, 1056], radius=6, fill=fill, outline=edge, width=3)
        d.text((x + 46, 1030), text, font=font("Aptos.ttf", 22), fill=GREY)
        x += 300
    img.save(OUT / "workflow.png")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    deck_slides()
    hero()
    phones()
    desk()
    foundry()
    workflow()
    print("figures in", OUT)
