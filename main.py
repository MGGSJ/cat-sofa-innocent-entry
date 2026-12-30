#!/usr/bin/env python3
"""Draw a very innocent cat beside a very guilty-looking sofa.

Procedural PIL illustration, no text. Rendered at 2x and downscaled for
clean edges; fully deterministic so repeated runs are byte-identical.
"""
import os
import random

from PIL import Image, ImageDraw, ImageFilter

S = 2  # supersampling factor


def sc(v):
    return int(round(v * S))


def box(x0, y0, x1, y1):
    return [sc(x0), sc(y0), sc(x1), sc(y1)]


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def draw_scene(d, img):
    rng = random.Random(20261230)

    # ---- wall: warm vertical gradient + wainscot line ----
    top, bottom = (247, 236, 214), (233, 214, 182)
    for y in range(0, 700):
        d.line([0, sc(y), sc(1024), sc(y)], fill=lerp(top, bottom, y / 700))
    d.rectangle(box(0, 688, 1024, 700), fill=(214, 190, 152))
    # soft window light wash from upper left
    light = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(light)
    ld.polygon([(sc(60), 0), (sc(430), 0), (sc(760), sc(700)), (sc(240), sc(700))],
               fill=(255, 246, 214, 46))
    img.paste(Image.alpha_composite(img.convert("RGBA"), light).convert("RGB"), (0, 0))
    d = ImageDraw.Draw(img)

    # ---- framed abstract art (no text) ----
    d.rounded_rectangle(box(96, 84, 330, 300), sc(10), fill=(120, 84, 52))
    d.rounded_rectangle(box(110, 98, 316, 286), sc(6), fill=(250, 243, 226))
    d.ellipse(box(150, 128, 262, 240), fill=(233, 150, 92))
    d.polygon([(sc(118), sc(278)), (sc(212), sc(188)), (sc(306), sc(278))], fill=(84, 140, 132))
    d.ellipse(box(252, 118, 292, 158), fill=(247, 201, 72))
    # small round wall clock, plain face
    d.ellipse(box(830, 96, 946, 212), fill=(120, 84, 52))
    d.ellipse(box(842, 108, 934, 200), fill=(252, 248, 236))
    d.line([sc(888), sc(154), sc(888), sc(122)], fill=(70, 60, 50), width=sc(6))
    d.line([sc(888), sc(154), sc(912), sc(166)], fill=(70, 60, 50), width=sc(6))
    d.ellipse(box(880, 146, 896, 162), fill=(70, 60, 50))

    # ---- floor: warm planks ----
    d.rectangle(box(0, 700, 1024, 1024), fill=(196, 146, 96))
    for i, y in enumerate(range(700, 1024, 54)):
        d.line([0, sc(y), sc(1024), sc(y)], fill=(170, 120, 74), width=sc(3))
        seam = (i * 317) % 1024
        d.line([sc(seam), sc(y), sc(seam), sc(min(y + 54, 1024))], fill=(170, 120, 74), width=sc(3))
        d.line([0, sc(y + 4), sc(1024), sc(y + 4)], fill=(212, 166, 116), width=sc(2))

    # ---- rug ----
    d.ellipse(box(70, 792, 970, 1006), fill=(203, 92, 78))
    d.ellipse(box(104, 812, 936, 988), fill=(216, 112, 94))
    d.ellipse(box(150, 834, 890, 968), outline=(240, 198, 160), width=sc(5))
    for x in range(210, 860, 86):
        d.polygon([(sc(x), sc(886)), (sc(x + 22), sc(908)), (sc(x), sc(930)), (sc(x - 22), sc(908))],
                  outline=(240, 198, 160), width=sc(3))

    # ---- sofa shadow ----
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse(box(84, 756, 742, 852), fill=(90, 55, 30, 110))
    shadow = shadow.filter(ImageFilter.GaussianBlur(sc(14)))
    img.paste(Image.alpha_composite(img.convert("RGBA"), shadow).convert("RGB"), (0, 0))
    d = ImageDraw.Draw(img)

    teal_dark, teal, teal_light = (34, 96, 88), (46, 125, 116), (63, 150, 139)
    # legs
    for lx in (150, 640):
        d.polygon([(sc(lx), sc(742)), (sc(lx + 30), sc(742)), (sc(lx + 24), sc(806)), (sc(lx + 6), sc(806))],
                  fill=(104, 68, 40))
    # backrest
    d.rounded_rectangle(box(118, 330, 716, 640), sc(56), fill=teal_dark)
    d.rounded_rectangle(box(134, 346, 700, 624), sc(48), fill=teal)
    # back cushions with seams + tuft buttons
    for cx0, cx1 in ((158, 402), (424, 676)):
        d.rounded_rectangle(box(cx0, 372, cx1, 592), sc(38), fill=teal_light)
        d.rounded_rectangle(box(cx0 + 14, 386, cx1 - 14, 578), sc(30), outline=(40, 110, 100), width=sc(3))
        for bx in (cx0 + 62, (cx0 + cx1) // 2, cx1 - 62):
            for by in (440, 518):
                d.ellipse(box(bx - 9, by - 9, bx + 9, by + 9), fill=teal_dark)
                d.ellipse(box(bx - 4, by - 5, bx + 3, by + 2), fill=(92, 176, 162))
    # seat base + cushions
    d.rounded_rectangle(box(118, 580, 716, 760), sc(34), fill=teal_dark)
    for cx0, cx1 in ((176, 404), (418, 646)):
        d.rounded_rectangle(box(cx0, 576, cx1, 686), sc(30), fill=(72, 160, 147))
        d.rounded_rectangle(box(cx0 + 12, 588, cx1 - 12, 674), sc(24), outline=(46, 125, 116), width=sc(3))
    # arms
    d.rounded_rectangle(box(96, 462, 212, 762), sc(48), fill=teal)
    d.rounded_rectangle(box(620, 462, 738, 762), sc(48), fill=teal)
    d.rounded_rectangle(box(112, 478, 196, 746), sc(38), outline=teal_dark, width=sc(4))
    d.rounded_rectangle(box(636, 478, 722, 746), sc(38), outline=teal_dark, width=sc(4))
    d.ellipse(box(104, 448, 204, 512), fill=teal_light)
    d.ellipse(box(628, 448, 730, 512), fill=teal_light)

    # ---- cat-shaped dent in the right seat cushion ----
    dent = (38, 104, 96)
    d.ellipse(box(452, 596, 616, 676), fill=dent)                    # curled body
    d.ellipse(box(556, 576, 630, 650), fill=dent)                    # head
    d.polygon([(sc(566), sc(592)), (sc(574), sc(556)), (sc(596), sc(584))], fill=dent)
    d.polygon([(sc(602), sc(582)), (sc(622), sc(554)), (sc(628), sc(592))], fill=dent)
    d.arc(box(452, 596, 616, 676), 20, 160, fill=(96, 188, 172), width=sc(5))
    d.arc(box(556, 576, 630, 650), 300, 80, fill=(96, 188, 172), width=sc(4))
    # tail curve of the dent
    d.arc(box(430, 612, 540, 692), 90, 260, fill=dent, width=sc(13))

    # ---- scratch damage: pale claw rakes + torn flaps + stuffing ----
    def rake(x, y, length, angle_deg, n=4, gap=13):
        import math
        a = math.radians(angle_deg)
        px, py = math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
        for i in range(n):
            ox, oy = px * gap * (i - (n - 1) / 2), py * gap * (i - (n - 1) / 2)
            x0, y0 = x + ox, y + oy
            x1, y1 = x0 + math.cos(a) * length, y0 + math.sin(a) * length
            mx, my = (x0 + x1) / 2 + px * 6, (y0 + y1) / 2 + py * 6
            d.line([sc(x0), sc(y0), sc(mx), sc(my), sc(x1), sc(y1)],
                   fill=(226, 238, 214), width=sc(7), joint="curve")
            d.line([sc(x0), sc(y0), sc(mx), sc(my), sc(x1), sc(y1)],
                   fill=(150, 196, 178), width=sc(3), joint="curve")

    rake(668, 540, 118, 78)          # right arm, long vertical rakes
    rake(150, 520, 96, 84)           # left arm
    rake(238, 402, 108, 58)          # left back cushion diagonal
    rake(560, 420, 84, 116)          # right back cushion
    # torn flap + stuffing puffs on right arm
    d.polygon([(sc(648), sc(640)), (sc(700), sc(618)), (sc(692), sc(672)), (sc(654), sc(680))],
              fill=(28, 78, 72))
    for fx, fy, r in ((664, 646, 20), (688, 636, 15), (676, 664, 14)):
        d.ellipse(box(fx - r, fy - r * 0.72, fx + r, fy + r * 0.72), fill=(250, 246, 232))
    d.polygon([(sc(648), sc(640)), (sc(700), sc(618)), (sc(686), sc(652))], fill=(84, 168, 154))

    # ---- fallen cushion on the floor (rotated layer) ----
    pil = Image.new("RGBA", (sc(280), sc(280)), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pil)
    pd.rounded_rectangle([sc(34), sc(74), sc(246), sc(216)], sc(40), fill=(240, 178, 84, 255))
    pd.rounded_rectangle([sc(48), sc(88), sc(232), sc(202)], sc(32), outline=(214, 138, 52, 255), width=sc(5))
    pd.ellipse([sc(118), sc(126), sc(162), sc(164)], fill=(224, 150, 62, 255))
    for tx, ty in ((58, 96), (222, 96), (58, 194), (222, 194)):
        pd.ellipse([sc(tx - 8), sc(ty - 8), sc(tx + 8), sc(ty + 8)], fill=(255, 214, 140, 255))
    pil = pil.rotate(24, resample=Image.BICUBIC, expand=False)
    img.paste(pil, (sc(96), sc(756)), pil)
    d = ImageDraw.Draw(img)

    # ---- scattered cat fur everywhere ----
    fur_cols = [(255, 214, 160), (250, 190, 120), (255, 238, 205)]
    fur_zones = [(180, 600, 640, 690), (140, 400, 680, 580), (120, 800, 760, 950), (620, 500, 730, 740)]
    for zx0, zy0, zx1, zy1 in fur_zones:
        for _ in range(30):
            fx, fy = rng.uniform(zx0, zx1), rng.uniform(zy0, zy1)
            ang = rng.uniform(0, 6.283)
            ln = rng.uniform(7, 14)
            import math
            d.line([sc(fx), sc(fy), sc(fx + math.cos(ang) * ln), sc(fy + math.sin(ang) * ln * 0.5)],
                   fill=rng.choice(fur_cols), width=sc(3))

    # ================= the cat: extremely innocent =================
    shadow2 = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow2).ellipse(box(700, 884, 968, 956), fill=(90, 55, 30, 120))
    shadow2 = shadow2.filter(ImageFilter.GaussianBlur(sc(12)))
    img.paste(Image.alpha_composite(img.convert("RGBA"), shadow2).convert("RGB"), (0, 0))
    d = ImageDraw.Draw(img)

    orange, orange_dark, cream = (244, 165, 65), (217, 126, 43), (255, 240, 214)
    cx = 836
    # haunches + body (pear)
    d.ellipse(box(728, 724, 944, 928), fill=orange)
    d.ellipse(box(756, 640, 916, 910), fill=orange)
    d.ellipse(box(788, 716, 884, 912), fill=cream)
    # body stripes, soft and short
    for sy in (712, 756, 800):
        d.arc(box(758, sy - 34, 822, sy + 34), 118, 188, fill=orange_dark, width=sc(7))
        d.arc(box(850, sy - 34, 914, sy + 34), -8, 62, fill=orange_dark, width=sc(7))
    # front legs pressed together, paws neat
    d.rounded_rectangle(box(796, 756, 834, 916), sc(18), fill=orange)
    d.rounded_rectangle(box(838, 756, 876, 916), sc(18), fill=orange)
    d.ellipse(box(790, 892, 840, 930), fill=cream)
    d.ellipse(box(832, 892, 882, 930), fill=cream)
    for px in (806, 822, 848, 864):
        d.line([sc(px), sc(902), sc(px), sc(920)], fill=(214, 170, 130), width=sc(3))
    # side paws peeking out
    d.ellipse(box(724, 876, 792, 924), fill=cream)
    d.ellipse(box(882, 876, 950, 924), fill=cream)
    # tail curled neatly in front of the paws, striped, cream tip
    d.arc(box(706, 806, 966, 962), 24, 158, fill=orange, width=sc(34))
    for a0 in (40, 66, 92, 118):
        d.arc(box(706, 806, 966, 962), a0, a0 + 10, fill=orange_dark, width=sc(34))
    d.arc(box(706, 806, 966, 962), 140, 160, fill=cream, width=sc(34))

    # ears
    d.polygon([(sc(748), sc(512)), (sc(734), sc(398)), (sc(824), sc(466))], fill=orange)
    d.polygon([(sc(924), sc(512)), (sc(938), sc(398)), (sc(848), sc(466))], fill=orange)
    d.polygon([(sc(760), sc(494)), (sc(754), sc(428)), (sc(806), sc(466))], fill=(248, 170, 170))
    d.polygon([(sc(912), sc(494)), (sc(918), sc(428)), (sc(866), sc(466))], fill=(248, 170, 170))
    # head
    d.ellipse(box(724, 448, 948, 692), fill=orange)
    d.ellipse(box(764, 566, 908, 692), fill=cream)  # muzzle/chin patch
    # forehead stripes
    for sx, tilt in ((792, -8), (836, 0), (880, 8)):
        d.line([sc(sx), sc(462), sc(sx + tilt), sc(512)], fill=orange_dark, width=sc(10))
    # cheek stripes
    d.line([sc(736), sc(566), sc(776), sc(578)], fill=orange_dark, width=sc(8))
    d.line([sc(936), sc(566), sc(896), sc(578)], fill=orange_dark, width=sc(8))
    # blush
    d.ellipse(box(742, 596, 796, 630), fill=(248, 178, 150))
    d.ellipse(box(876, 596, 930, 630), fill=(248, 178, 150))
    # HUGE innocent eyes, gazing up at the viewer
    for ex in (788, 884):
        d.ellipse(box(ex - 40, 516, ex + 40, 616), fill=(255, 255, 255))
        d.ellipse(box(ex - 31, 524, ex + 31, 608), fill=(94, 58, 34))
        d.ellipse(box(ex - 24, 530, ex + 24, 602), fill=(38, 26, 22))
        d.ellipse(box(ex - 18, 532, ex + 6, 560), fill=(255, 255, 255))
        d.ellipse(box(ex + 8, 578, ex + 22, 594), fill=(255, 255, 255))
        d.arc(box(ex - 42, 512, ex + 42, 620), 180, 360, fill=(120, 70, 30), width=sc(6))
    # raised brows: who, me?
    d.arc(box(740, 470, 836, 540), 196, 318, fill=orange_dark, width=sc(8))
    d.arc(box(836, 470, 932, 540), 222, 344, fill=orange_dark, width=sc(8))
    # nose + tiny w mouth
    d.polygon([(sc(822), sc(606)), (sc(850), sc(606)), (sc(836), sc(622))], fill=(238, 120, 130))
    d.arc(box(806, 612, 836, 644), 8, 168, fill=(150, 84, 60), width=sc(5))
    d.arc(box(836, 612, 866, 644), 12, 172, fill=(150, 84, 60), width=sc(5))
    # whiskers
    for wy, tilt in ((592, -12), (610, 0), (628, 12)):
        d.line([sc(792), sc(wy), sc(696), sc(wy + tilt)], fill=(255, 250, 240), width=sc(4))
        d.line([sc(880), sc(wy), sc(976), sc(wy + tilt)], fill=(255, 250, 240), width=sc(4))

    # halo, floating slightly tilted, with sparkles
    halo = Image.new("RGBA", (sc(300), sc(140)), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse([sc(40), sc(34), sc(260), sc(106)], outline=(247, 201, 72, 255), width=sc(17))
    hd.ellipse([sc(40), sc(34), sc(260), sc(106)], outline=(255, 230, 150, 255), width=sc(6))
    halo = halo.rotate(-7, resample=Image.BICUBIC, expand=False)
    img.paste(halo, (sc(cx - 150), sc(300)), halo)
    d = ImageDraw.Draw(img)
    for sx, sy, r in ((668, 356, 15), (1002, 330, 12), (962, 452, 10), (700, 470, 9)):
        d.polygon([(sc(sx), sc(sy - r)), (sc(sx + r * 0.32), sc(sy - r * 0.32)),
                   (sc(sx + r), sc(sy)), (sc(sx + r * 0.32), sc(sy + r * 0.32)),
                   (sc(sx), sc(sy + r)), (sc(sx - r * 0.32), sc(sy + r * 0.32)),
                   (sc(sx - r), sc(sy)), (sc(sx - r * 0.32), sc(sy - r * 0.32))],
                  fill=(247, 201, 72))
    return img


def main() -> None:
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    img = Image.new("RGB", (sc(1024), sc(1024)), (247, 236, 214))
    img = draw_scene(ImageDraw.Draw(img), img)
    img = img.resize((1024, 1024), Image.LANCZOS)
    img.save(os.path.join(out_dir, "entry.png"), format="PNG", optimize=True)


if __name__ == "__main__":
    main()
