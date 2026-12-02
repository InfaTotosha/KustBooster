"""Общие элементы интерфейса KustBooster."""
import os
import sys
import tkinter as tk

import customtkinter as ctk
from PIL import Image

import i18n
from i18n import tr

BG, SIDE, CARD, FG = "#0f1117", "#151821", "#1b1f2b", "#e8e8ee"
ACCENT, MUTED, TRACK = "#7c5cff", "#8b91a3", "#2a2f3e"
GREEN, YELLOW, RED = "#2ecc71", "#f1c40f", "#ff4d4f"


def res(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def font(size, bold=False):
    return ("Segoe UI", size, "bold" if bold else "normal")


def num(x, n=1):
    s = f"{x:.{n}f}"
    return s.replace(".", ",") if i18n.LANG == "ru" else s


def names(key):
    return tr(key).split("|")


def rate(v, warn, hot, labels):
    i = 2 if v >= hot else 1 if v >= warn else 0
    return i, labels[i], (GREEN, YELLOW, RED)[i]


def btn(master, text, cmd, kind="sec", **kw):
    colors = {"pri": (ACCENT, "#6a4be6"), "sec": (TRACK, "#353b50"),
              "red": ("#c0392b", "#a93226"), "ghost": ("transparent", "#232838")}
    c, h = colors[kind]
    return ctk.CTkButton(master, text=text, command=cmd, fg_color=c, hover_color=h, corner_radius=10,
                         height=kw.pop("height", 34), font=font(13, True), **kw)


def logo_label(master, size):
    p = res("logo.png")
    if os.path.exists(p):
        img = Image.open(p)
        return ctk.CTkLabel(master, text="", image=ctk.CTkImage(light_image=img, dark_image=img, size=(size, size)))
    return ctk.CTkLabel(master, text="K", font=font(size // 2, True), text_color=ACCENT)


def strength(pw):
    if len(pw) < 8:
        return 0 if len(pw) < 5 else 1
    k = sum([any(c.islower() for c in pw), any(c.isupper() for c in pw),
             any(c.isdigit() for c in pw), any(not c.isalnum() for c in pw)])
    return min(4, max(1, k + (1 if len(pw) >= 12 else 0)))


def pw_ok(pw):
    k = sum([any(c.islower() for c in pw), any(c.isupper() for c in pw),
             any(c.isdigit() for c in pw), any(not c.isalnum() for c in pw)])
    return len(pw) >= 8 and (k >= 2 or len(pw) >= 14)


class Meter(ctk.CTkFrame):
    """Полоска надёжности пароля."""

    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x")
        self.segs = []
        for _ in range(4):
            s = ctk.CTkFrame(row, height=4, corner_radius=2, fg_color=TRACK)
            s.pack(side="left", expand=True, fill="x", padx=2)
            self.segs.append(s)
        self.lbl = ctk.CTkLabel(self, text="", font=font(11), text_color=MUTED, anchor="w")
        self.lbl.pack(anchor="w")

    def update_for(self, pw):
        lv = strength(pw) if pw else 0
        col = (RED, RED, YELLOW, GREEN, GREEN)[lv]
        for i, s in enumerate(self.segs):
            s.configure(fg_color=col if i < lv else TRACK)
        self.lbl.configure(text=tr(f"st{lv}") if pw else "", text_color=col)


class Card(ctk.CTkFrame):
    def __init__(self, master, key, unit):
        super().__init__(master, corner_radius=16, fg_color=CARD)
        self.unit = unit
        ctk.CTkLabel(self, text=tr(key), text_color=MUTED, font=font(12), anchor="w"
                     ).pack(anchor="w", padx=16, pady=(12, 0))
        self.v = ctk.CTkLabel(self, text="—", font=font(30, True))
        self.v.pack(anchor="w", padx=16)
        self.bar = ctk.CTkProgressBar(self, height=6, fg_color=TRACK)
        self.bar.set(0)
        self.bar.pack(fill="x", padx=16, pady=6)
        self.s = ctk.CTkLabel(self, text="", font=font(13, True), anchor="w", wraplength=210, justify="left")
        self.s.pack(anchor="w", padx=16)
        self.sub = ctk.CTkLabel(self, text="", text_color=MUTED, font=font(11), anchor="w")
        self.sub.pack(anchor="w", padx=16, pady=(0, 12))

    def set(self, v, warn, hot, labels, sub="", na=""):
        """Обновляет карточку, возвращает уровень 0/1/2 (или None, если данных нет)."""
        self.sub.configure(text=sub)
        if v is None:
            self.v.configure(text="—")
            self.bar.set(0)
            self.s.configure(text=na, text_color=MUTED)
            return None
        i, text, color = rate(v, warn, hot, labels)
        self.v.configure(text=f"{v:.0f}{self.unit}")
        self.bar.configure(progress_color=color)
        self.bar.set(min(v, 100) / 100)
        self.s.configure(text=text, text_color=color)
        return i


class DiskRow(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x")
        left = ctk.CTkFrame(top, fg_color="transparent")
        left.pack(side="left")
        self.n = ctk.CTkLabel(left, text="", font=font(13, True), anchor="w")
        self.n.pack(anchor="w")
        self.rw = ctk.CTkLabel(left, text="", font=font(11), text_color=MUTED, anchor="w")
        self.rw.pack(anchor="w")
        right = ctk.CTkFrame(top, fg_color="transparent")
        right.pack(side="right")
        self.pct = ctk.CTkLabel(right, text="—", font=font(20, True), anchor="e")
        self.pct.pack(anchor="e")
        self.st = ctk.CTkLabel(right, text="", font=font(11, True), anchor="e")
        self.st.pack(anchor="e")
        self.bar = ctk.CTkProgressBar(self, height=6, fg_color=TRACK)
        self.bar.pack(fill="x", pady=(6, 0))
        self.cv = tk.Canvas(self, height=30, bg=CARD, highlightthickness=0)
        self.info = ctk.CTkLabel(self, text="", font=font(11), text_color=MUTED, anchor="w", justify="left")
        self.sbar = ctk.CTkProgressBar(self, height=6, fg_color=TRACK)
        self.sl = ctk.CTkLabel(self, text="", font=font(11), text_color=MUTED, anchor="w")

    def set(self, d, expanded):
        """Возвращает уровень нагрузки 0/1/2 (или None)."""
        lvl, color = None, MUTED
        if d["load"] is not None:
            lvl, text, color = rate(d["load"], 50, 85, names("n_load"))
            self.pct.configure(text=f"{d['load']:.0f}%", text_color=color)
            self.st.configure(text=text, text_color=color)
            self.bar.configure(progress_color=color)
            self.bar.set(d["load"] / 100)
        else:
            self.pct.configure(text="—", text_color=MUTED)
            self.st.configure(text="")
            self.bar.set(0)
        kind = f" · {d['kind']}" if d["kind"] else ""
        self.n.configure(text=f"{d['name']}{kind}")
        if d["read"] is not None:
            self.rw.configure(text=f"{tr('read')} {d['read']:.0f} {tr('mbs')} · {tr('write')} {d['write']:.0f} {tr('mbs')}")
        for w in (self.cv, self.info, self.sbar, self.sl):
            w.pack_forget()
        if not expanded:
            return lvl
        self.cv.pack(fill="x", pady=(8, 0))
        self.info.pack(anchor="w", pady=(4, 0))
        self.sbar.pack(fill="x", pady=(4, 0))
        self.sl.pack(anchor="w")
        self.spark(d["hist"], color)
        parts = []
        if d["temp"] is not None:
            hdd = d["kind"] == "HDD"
            _, _, tc = rate(d["temp"], 45 if hdd else 65, 55 if hdd else 75, names("n_temp"))
            parts.append(f"{tr('temp')} {d['temp']:.0f}°C")
        if d["health"] in (0, 1, 2):
            parts.append(f"{tr('health')}: {tr('h' + str(d['health']))}")
        self.info.configure(text="  ·  ".join(parts))
        _, _, sc = rate(d["pct"], 80, 92, names("n_space"))
        self.sbar.configure(progress_color=sc)
        self.sbar.set(d["pct"] / 100)
        self.sl.configure(text=tr("used_of", u=num(d["used"], 0), t=num(d["size"], 0)))
        return lvl

    def spark(self, hist, color):
        cv = self.cv
        cv.delete("all")
        w = max(cv.winfo_width(), 120)
        if len(hist) < 2:
            return
        pts = []
        for i, v in enumerate(hist):
            pts += [i * (w - 4) / (len(hist) - 1) + 2, 28 - (v / 100) * 26]
        cv.create_line(*pts, fill=color, width=2, smooth=True)


class Ask(ctk.CTkToplevel):
    """Небольшое окно с одним полем ввода."""

    def __init__(self, master, title, label, on_ok, secret=False):
        super().__init__(master, fg_color=BG)
        self.on_ok = on_ok
        self.title(title)
        self.resizable(False, False)
        w, h = 360, 200
        x = master.winfo_rootx() + (master.winfo_width() - w) // 2
        y = master.winfo_rooty() + (master.winfo_height() - h) // 3
        self.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")
        self.attributes("-topmost", True)
        ctk.CTkLabel(self, text=label, wraplength=310, font=font(13)).pack(padx=24, pady=(24, 10))
        self.e = ctk.CTkEntry(self, show="•" if secret else "", width=300, height=38)
        self.e.pack()
        self.e.focus()
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=18)
        btn(row, tr("cancel"), self.destroy, "sec", width=110).pack(side="left", padx=6)
        btn(row, tr("ok"), self.ok, "pri", width=110).pack(side="left", padx=6)
        self.bind("<Return>", lambda e: self.ok())

    def ok(self):
        v = self.e.get().strip()
        if v:
            self.destroy()
            self.on_ok(v)


class Toast(ctk.CTkToplevel):
    """Красивое уведомление в правом нижнем углу."""
    W = 360

    def __init__(self, app, title, text, color, glyph, chips=(), buttons=(), timeout=45):
        super().__init__(app, fg_color=BG)
        self.app, self.closed = app, False
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        box = ctk.CTkFrame(self, fg_color=SIDE, corner_radius=14, border_width=1, border_color="#2f3547")
        box.pack(fill="both", expand=True, padx=1, pady=1)
        head = ctk.CTkFrame(box, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(10, 0))
        ctk.CTkLabel(head, text="KustBooster", text_color=MUTED, font=font(11)).pack(side="left")
        ctk.CTkButton(head, text="✕", width=22, height=22, fg_color="transparent", hover_color=TRACK,
                      text_color=MUTED, command=self.close).pack(side="right")
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=8)
        tile = ctk.CTkFrame(row, width=42, height=42, corner_radius=12, fg_color=color)
        tile.pack(side="left")
        tile.pack_propagate(False)
        ctk.CTkLabel(tile, text=glyph, font=font(18, True), text_color="white").pack(expand=True)
        col = ctk.CTkFrame(row, fg_color="transparent")
        col.pack(side="left", padx=12, fill="x", expand=True)
        ctk.CTkLabel(col, text=title, font=font(14, True), anchor="w", justify="left", wraplength=250
                     ).pack(anchor="w")
        ctk.CTkLabel(col, text=text, font=font(12), text_color=MUTED, anchor="w", justify="left", wraplength=250
                     ).pack(anchor="w")
        if chips:
            cr = ctk.CTkFrame(box, fg_color="transparent")
            cr.pack(fill="x", padx=14)
            for c in chips:
                ctk.CTkLabel(cr, text=f" {c} ", font=font(11), text_color="#c9cdd9", fg_color=TRACK,
                             corner_radius=6).pack(side="left", padx=(0, 6))
        br = ctk.CTkFrame(box, fg_color="transparent")
        br.pack(fill="x", padx=14, pady=(10, 14))
        for label, kind, cb in buttons:
            btn(br, label, lambda cb=cb: self.press(cb), kind, height=32).pack(side="left", padx=(0, 6))
        app.toasts.append(self)
        app.place_toasts()
        self.after(timeout * 1000, self.close)

    def press(self, cb):
        self.close()
        cb()

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self in self.app.toasts:
            self.app.toasts.remove(self)
        self.destroy()
        self.app.place_toasts()
