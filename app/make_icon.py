"""Рисует логотип KustBooster (куст на датчике): icon.ico и logo.png. Запуск: python make_icon.py"""
import math

from PIL import Image, ImageDraw

S = 1024
K = S / 100


def bez(p0, p1, p2, p3, n=30):
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append(tuple((1 - t) ** 3 * p0[j] + 3 * (1 - t) ** 2 * t * p1[j]
                         + 3 * (1 - t) * t * t * p2[j] + t ** 3 * p3[j] for j in (0, 1)))
    return pts


def leaf(d, ox, oy, ang, sc, color):
    shape = bez((0, 0), (9, -12), (9, -32), (0, -46)) + bez((0, -46), (-9, -32), (-9, -12), (0, 0))
    a = math.radians(ang)
    pts = []
    for x, y in shape:
        x, y = x * sc, y * sc
        pts.append(((ox + x * math.cos(a) - y * math.sin(a)) * K,
                    (oy + x * math.sin(a) + y * math.cos(a)) * K))
    d.polygon(pts, fill=color)


def draw():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, S - 1, S - 1), radius=22 * K, fill="#0f1117")
    box = (20 * K, 20 * K, 80 * K, 80 * K)
    w = int(7 * K)
    d.arc(box, 135, 405, fill="#2a2f3e", width=w)
    end = 135 + 270 * 106 / 141.4
    d.arc(box, 135, end, fill="#7c5cff", width=w)
    for ang, col in ((135, "#7c5cff"), (end, "#7c5cff")):
        x = 50 + 30 * math.cos(math.radians(ang))
        y = 50 + 30 * math.sin(math.radians(ang))
        d.ellipse(((x - 3.5) * K, (y - 3.5) * K, (x + 3.5) * K, (y + 3.5) * K), fill=col)
    leaf(d, 50, 62, -38, 0.4, "#27ae60")
    leaf(d, 50, 62, 38, 0.4, "#27ae60")
    leaf(d, 50, 62, 0, 0.48, "#2ecc71")
    return img.resize((256, 256), Image.LANCZOS)


if __name__ == "__main__":
    im = draw()
    im.save("logo.png")
    im.save("icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print("Готово: icon.ico и logo.png")
