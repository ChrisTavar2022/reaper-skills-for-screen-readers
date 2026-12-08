"""YouTube thumbnails: find good frames, then make a 1280x720 picture with big, readable text.

Usage:
    python thumbnail.py pick [--count 5]
        the best moments for a thumbnail: a clear, sharp, well-lit face, as big as possible; saves a small
        picture of each in the temp folder (thumbnail picks) for Claude to look at and describe
    python thumbnail.py make 2:31 "I TRIED IT" OUT.jpg [--color yellow] [--position auto|top|bottom]
                        [--align left|center|right]
        the frame at 2:31 with the text on it (one or two lines; use | to break the line:
        "I TRIED|EVERY SWEEP"). auto puts the text where your face is not.

The text is very bold with a thick black outline and a soft shadow, so it reads on any picture and at
phone size. It reports the contrast between the text and the picture behind it. The JPEG stays under
2 MB, as YouTube asks.
"""
import os, sys, tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import numpy as np  # noqa: E402
import frames  # noqa: E402
import paths  # noqa: E402

COLORS = {"yellow": (255, 221, 0), "white": (255, 255, 255), "green": (60, 240, 90), "cyan": (40, 220, 255),
          "pink": (255, 90, 190), "orange": (255, 150, 20), "red": (255, 60, 50)}
FONTS = [r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\ariblk.ttf", r"C:\Windows\Fonts\segoeuib.ttf",
         r"C:\Windows\Fonts\arialbd.ttf"]


def lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def pick(count):
    import cv2
    pics = frames.sample(step=1.0, width=480)
    scored = []
    for t, fr in pics:
        f = frames.faces(fr)
        grey = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY)
        sharp = float(cv2.Laplacian(grey, cv2.CV_64F).var())
        light = float(grey.mean())
        size = (f[0][2] * f[0][3]) / (fr.shape[0] * fr.shape[1]) if f else 0
        score = (size * 40 if f else 0) + min(sharp, 400) / 400 + (1 - abs(light - 125) / 125)
        scored.append((score, t, fr, bool(f)))
    scored.sort(key=lambda s: -s[0])
    chosen = []
    for s in scored:
        if all(abs(s[1] - c[1]) > 8 for c in chosen):
            chosen.append(s)
        if len(chosen) == count:
            break
    for k, (score, t, fr, face) in enumerate(chosen, 1):
        folder = os.path.join(tempfile.gettempdir(), "thumbnail picks")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"pick {k}.png")
        frames.save_png(fr, path)
        print(f"{k}. {paths.fmt_time(t)}{' (face)' if face else ''}: {path}")


def make(t, text, out, color, position, align):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    src = frames.source_at(t, frames.video_items())
    if not src:
        sys.exit("No video at that time.")
    fr = frames.grab(*src)
    if fr is None:
        sys.exit("Could not read a picture there.")
    img = Image.fromarray(fr)
    # cover 1280x720
    k = max(1280 / img.width, 720 / img.height)
    img = img.resize((int(img.width * k + 0.5), int(img.height * k + 0.5)), Image.LANCZOS)
    x0, y0 = (img.width - 1280) // 2, (img.height - 720) // 2
    img = img.crop((x0, y0, x0 + 1280, y0 + 720)).convert("RGB")
    face = frames.faces(np.array(img))
    if position == "auto":
        position = "top" if face and face[0][1] + face[0][3] / 2 > 360 else "bottom"
        if face and len(text.split("|")) == 1 and align == "center":
            fx = face[0][0] + face[0][2] / 2
            align = "right" if fx < 500 else "left" if fx > 780 else "center"
    font_path = next((f for f in FONTS if os.path.exists(f)), None)
    lines = [l.strip().upper() for l in text.split("|") if l.strip()]
    maxw = 1280 * (0.9 if align == "center" else 0.6)
    size = 170
    while size > 40:
        font = ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default()
        widths = [font.getbbox(l)[2] - font.getbbox(l)[0] for l in lines]
        if max(widths) <= maxw and size * 1.05 * len(lines) <= 300:
            break
        size -= 6
    line_h = int(size * 1.05)
    block_h = line_h * len(lines)
    y = 40 if position == "top" else 720 - 50 - block_h
    rgb = COLORS.get(color, COLORS["yellow"])
    shadow = Image.new("L", img.size, 0)
    sd = ImageDraw.Draw(shadow)
    draw = ImageDraw.Draw(img)
    stroke = max(6, size // 12)
    boxes = []
    for l, w in zip(lines, widths):
        x = 50 if align == "left" else 1280 - 50 - w if align == "right" else (1280 - w) // 2
        sd.text((x + 8, y + 10), l, font=font, fill=200, stroke_width=stroke, stroke_fill=200)
        boxes.append((x, y, l, w))
        y += line_h
    img.paste((0, 0, 0), (0, 0), shadow.filter(ImageFilter.GaussianBlur(10)))
    for x, yy, l, w in boxes:
        draw.text((x, yy), l, font=font, fill=rgb, stroke_width=stroke, stroke_fill=(0, 0, 0))
    bx0 = min(b[0] for b in boxes)
    bx1 = max(b[0] + b[3] for b in boxes)
    by0, by1 = boxes[0][1], boxes[-1][1] + line_h
    behind = np.array(Image.fromarray(fr).resize((1280, 720)))[max(0, by0):by1, max(0, bx0):bx1].reshape(-1, 3).mean(0)
    q = 92
    while True:
        img.save(out, "JPEG", quality=q)
        if os.path.getsize(out) < 2e6 or q < 60:
            break
        q -= 8
    c = contrast(rgb, tuple(behind))
    print(f"Saved {out} (1280x720, {os.path.getsize(out) / 1e6:.1f} MB). Text {position} {align}, {size} px"
          f"{'; your face is clear of it' if face else ''}.")
    print(f"Contrast of the {color} text against the picture behind it: {c:.1f} to 1"
          + (" (the black outline carries it)" if c < 3 else ""))


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    opt = lambda k, d: args[args.index(k) + 1] if k in args else d
    if args[0] == "pick":
        pick(int(opt("--count", "5")))
    elif args[0] == "make" and len(args) >= 4:
        make(paths.parse_time(args[1]), args[2], args[3], opt("--color", "yellow"), opt("--position", "auto"),
             opt("--align", "center"))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
