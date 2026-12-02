"""KustBooster - ускоритель для игр (Windows). Запуск: python kustbooster.py"""
import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk
import psutil

import core
import i18n
from auth import REQUIRE_LOGIN, Auth
from i18n import tr
from widgets import (ACCENT, BG, CARD, FG, GREEN, MUTED, RED, SIDE, TRACK, YELLOW, Ask, Card, DiskRow,
                     Meter, Toast, btn, font, logo_label, names, num, pw_ok, res)

COMPACT, WIDE = "700x800", "1180x800"


def section(master, text):
    ctk.CTkLabel(master, text=text, font=font(12), text_color=MUTED, anchor="w").pack(anchor="w", pady=(14, 6))


def box(master):
    f = ctk.CTkFrame(master, fg_color=CARD, corner_radius=14)
    f.pack(fill="x")
    return f


def entry(master, key, secret=False):
    e = ctk.CTkEntry(master, placeholder_text=tr(key), show="•" if secret else "", height=40,
                     fg_color=BG, border_color="#2f3547", corner_radius=10)
    e.pack(fill="x", padx=14, pady=5)
    return e


def switch(master, app, text, key):
    var = ctk.BooleanVar(value=bool(app.cfg[key]))

    def changed():
        app.cfg[key] = var.get()
        core.save_cfg(app.cfg)
    ctk.CTkSwitch(master, text=text, variable=var, command=changed, progress_color=ACCENT,
                  font=font(13)).pack(anchor="w", padx=14, pady=8)


# =============================== вход ===============================
class LoginFrame(ctk.CTkFrame):
    def __init__(self, app):
        super().__init__(app, fg_color=BG)
        self.app, self.mode = app, "login"
        seg = ctk.CTkSegmentedButton(self, values=["RU", "EN"], command=lambda v: app.set_lang(v.lower()),
                                     selected_color=ACCENT, width=90)
        seg.set(i18n.LANG.upper())
        seg.place(relx=1, x=-16, y=14, anchor="ne")
        card = ctk.CTkFrame(self, fg_color=SIDE, corner_radius=18)
        card.place(relx=0.5, rely=0.5, anchor="center")
        logo_label(card, 72).pack(pady=(26, 0))
        ctk.CTkLabel(card, text="KustBooster", font=font(22, True)).pack(pady=(6, 0))
        self.sub = ctk.CTkLabel(card, text=tr("l_title"), text_color=MUTED, font=font(12))
        self.sub.pack(pady=(0, 12))
        self.seg = ctk.CTkSegmentedButton(card, values=[tr("login"), tr("register")], command=self.switch,
                                          selected_color=ACCENT, width=300)
        self.seg.set(tr("login"))
        self.seg.pack(padx=30, pady=(0, 10))
        self.form = ctk.CTkFrame(card, fg_color="transparent", width=340)
        self.form.pack(padx=16)
        self.nick = ctk.CTkEntry(self.form, placeholder_text=tr("nick"), height=40, width=300, fg_color=BG, border_color="#2f3547")
        self.email = ctk.CTkEntry(self.form, placeholder_text=tr("email"), height=40, width=300, fg_color=BG, border_color="#2f3547")
        self.pw = ctk.CTkEntry(self.form, placeholder_text=tr("password"), show="•", height=40, width=300, fg_color=BG, border_color="#2f3547")
        self.pw2 = ctk.CTkEntry(self.form, placeholder_text=tr("password2"), show="•", height=40, width=300, fg_color=BG, border_color="#2f3547")
        self.meter = Meter(self.form)
        self.pw.bind("<KeyRelease>", lambda e: self.meter.update_for(self.pw.get()) if self.mode == "reg" else None)
        self.err = ctk.CTkLabel(card, text="", text_color=RED, font=font(12), wraplength=300)
        self.err.pack(pady=(4, 0))
        self.go = btn(card, tr("submit_login"), self.submit, "pri", width=300, height=44)
        self.go.pack(padx=30, pady=(6, 4))
        self.forgot = ctk.CTkButton(card, text=tr("forgot"), fg_color="transparent", hover_color="#232838",
                                    text_color="#9f8bff", font=font(12), command=self.forgot_flow)
        self.forgot.pack(pady=(0, 20))
        self.layout()
        self.email.bind("<Return>", lambda e: self.submit())
        self.pw.bind("<Return>", lambda e: self.submit())

    def layout(self):
        for w in (self.nick, self.email, self.pw, self.meter, self.pw2):
            w.pack_forget()
        if self.mode == "reg":
            self.nick.pack(pady=5)
        self.email.pack(pady=5)
        self.pw.pack(pady=5)
        if self.mode == "reg":
            self.meter.pack(fill="x", padx=4)
            self.pw2.pack(pady=5)
        self.sub.configure(text=tr("l_title_reg" if self.mode == "reg" else "l_title"))
        self.go.configure(text=tr("submit_reg" if self.mode == "reg" else "submit_login"))
        if self.mode == "reg":
            self.forgot.pack_forget()
        else:
            self.forgot.pack(pady=(0, 20))

    def switch(self, v):
        self.mode = "login" if v == tr("login") else "reg"
        self.err.configure(text="")
        self.layout()

    def show_err(self, text, good=False):
        self.err.configure(text=text, text_color=GREEN if good else RED)

    def submit(self):
        em, pw = self.email.get().strip(), self.pw.get()
        if self.mode == "login":
            if not em or not pw:
                return self.show_err(tr("fill_all"))
            self.go.configure(state="disabled")
            self.app.call(lambda: self.app.auth.login(em, pw), lambda r, e: self.after_login(r, e, em, pw))
        else:
            nick = self.nick.get().strip()
            if not (nick and em and pw):
                return self.show_err(tr("fill_all"))
            if pw != self.pw2.get():
                return self.show_err(tr("mismatch"))
            if not pw_ok(pw):
                return self.show_err(tr("err_weak_password"))
            self.go.configure(state="disabled")
            self.app.call(lambda: self.app.auth.register(nick, em, pw), lambda r, e: self.after_register(e, em, pw))

    def after_login(self, user, e, em, pw):
        self.go.configure(state="normal")
        if e:
            if str(e) == "email_not_verified":
                return self.verify_flow(em, pw, resend=True)
            return self.show_err(self.app.err_text(e))
        self.app.logged_in(user)

    def after_register(self, e, em, pw):
        self.go.configure(state="normal")
        if e:
            return self.show_err(self.app.err_text(e))
        self.verify_flow(em, pw)

    def verify_flow(self, em, pw, resend=False):
        if resend:
            self.app.call(lambda: self.app.auth.resend(em))
        Ask(self.app, tr("register"), tr("code_email_q", e=em), lambda code: self.app.call(
            lambda: self.app.auth.verify(em, code), lambda r, e: self.after_verify(e, em, pw)))

    def after_verify(self, e, em, pw):
        if e:
            return self.show_err(self.app.err_text(e))
        self.app.call(lambda: self.app.auth.login(em, pw), lambda r, e2: self.after_login(r, e2, em, pw))

    def forgot_flow(self):
        def got_email(em):
            self.app.call(lambda: self.app.auth.forgot(em))
            Ask(self.app, tr("forgot"), tr("code_email_q", e=em), lambda code: got_code(em, code))

        def got_code(em, code):
            Ask(self.app, tr("forgot"), tr("new_pw_q"), lambda pw: self.app.call(
                lambda: self.app.auth.reset(em, code, pw), done), secret=True)

        def done(r, e):
            self.show_err(self.app.err_text(e) if e else tr("reset_done"), good=not e)
        Ask(self.app, tr("forgot"), tr("forgot_q"), got_email)


# =============================== Main ===============================
class MainPage(ctk.CTkFrame):
    CARDS = [("cpu_l", "c_cpu_load", "%"), ("cpu_t", "c_cpu_temp", "°C"), ("ram", "c_ram", "%"),
             ("gpu_l", "c_gpu_load", "%"), ("gpu_t", "c_gpu_temp", "°C"), ("sys", "c_disk", "%")]

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app, self.expanded, self.rows = app, False, []
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x")
        ctk.CTkLabel(head, text=tr("main"), font=font(26, True)).pack(side="left")
        self.exp = btn(head, tr("more"), self.toggle, "sec", width=120)
        self.exp.pack(side="right")
        self.bf = ctk.CTkFrame(head, fg_color=CARD, corner_radius=10)
        self.bf.pack(side="right", padx=12)
        self.banner = ctk.CTkLabel(self.bf, text=tr("loading"), font=font(13, True), text_color=MUTED)
        self.banner.pack(padx=12, pady=6)
        self.sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.sc.pack(fill="both", expand=True, pady=(12, 0))
        self.cards_f = ctk.CTkFrame(self.sc, fg_color="transparent")
        self.disks_f = ctk.CTkFrame(self.sc, fg_color=CARD, corner_radius=16)
        self.cards = {k: Card(self.cards_f, t, u) for k, t, u in self.CARDS}
        self.disk_title = ctk.CTkLabel(self.disks_f, text=tr("disks_title"), font=font(12), text_color=MUTED, anchor="w")
        self.disk_title.pack(anchor="w", padx=16, pady=(14, 8))
        self.disk_body = ctk.CTkFrame(self.disks_f, fg_color="transparent")
        self.disk_body.pack(fill="x", padx=16, pady=(0, 14))
        self.layout()

    def layout(self):
        cols = 3 if self.expanded else 2
        for c in self.cards.values():
            c.grid_forget()
        for i, c in enumerate(self.cards.values()):
            c.grid(row=i // cols, column=i % cols, padx=5, pady=5, sticky="nsew")
        for j in range(3):
            self.cards_f.grid_columnconfigure(j, weight=1 if j < cols else 0, uniform="c" if j < cols else "")
        self.cards_f.grid(row=0, column=0, sticky="nsew")
        self.disks_f.grid_forget()
        if self.expanded:
            self.disks_f.grid(row=0, column=1, sticky="nsew", padx=(10, 0), pady=5)
            self.sc.grid_columnconfigure(1, minsize=330)
        else:
            self.disks_f.grid(row=1, column=0, sticky="ew", pady=(5, 0))
            self.sc.grid_columnconfigure(1, minsize=0)
        self.sc.grid_columnconfigure(0, weight=1)
        self.disk_title.configure(text=tr("disks_more" if self.expanded else "disks_title"))

    def toggle(self):
        self.expanded = not self.expanded
        self.exp.configure(text=tr("less" if self.expanded else "more"))
        self.layout()
        self.app.set_wide(self.expanded)
        self.update_data(self.app.mon.data)

    def update_data(self, d):
        if not d:
            return
        X, C = self.expanded, self.cards
        T, L, SP = names("n_temp"), names("n_load"), names("n_space")
        lv = [
            C["cpu_l"].set(d["cpu_l"], 70, 90, L, tr("sub_cpu", c=d["cores"], g=num(d["ghz"])) if X and d["ghz"] else ""),
            C["cpu_t"].set(d["cpu_t"], 70, 85, T, tr("sub_cpu_t", m=f"{d['cpu_max']:.0f}") if X and d["cpu_max"] else "", tr("nd_cpu_t")),
            C["ram"].set(d["ram"], 75, 90, L, tr("sub_ram", u=num(d["ram_used"]), t=num(d["ram_total"], 0)) if X else ""),
            C["gpu_l"].set(d["gpu_l"], 90, 99, L, tr("sub_gpu", u=num(d["vram_used"]), t=num(d["vram_total"], 0)) if X and d["vram_total"] else "", tr("nd_gpu")),
            C["gpu_t"].set(d["gpu_t"], 70, 83, T, tr("sub_fan", f=d["fan"]) if X and d["fan"] is not None else "", tr("nd_gpu")),
            C["sys"].set(d["sys_pct"], 80, 92, SP, tr("sub_sys", u=num(d["sys_used"], 0), t=num(d["sys_total"], 0)) if X else ""),
        ]
        disks = d["disks"]
        while len(self.rows) < len(disks):
            r = DiskRow(self.disk_body)
            r.pack(fill="x", pady=(0, 14))
            self.rows.append(r)
        while len(self.rows) > len(disks):
            self.rows.pop().destroy()
        for r, dk in zip(self.rows, disks):
            lv.append(r.set(dk, X))
        red, warm = lv.count(2), lv.count(1)
        if red:
            self.banner.configure(text=tr("red_n", n=red), text_color=RED)
        elif warm:
            self.banner.configure(text=tr("warn_n", n=warm), text_color=YELLOW)
        else:
            self.banner.configure(text=tr("ok_all"), text_color=GREEN)


# =============================== Booster ===============================
class BoosterPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app, self.vars, self.sigs, self._opts = app, {}, {}, []
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x")
        ctk.CTkLabel(head, text=tr("booster"), font=font(26, True)).pack(side="left")
        btn(head, "⚙", lambda: app.shell.show("settings"), "sec", width=40).pack(side="right")
        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True, pady=(8, 0))
        section(sc, tr("sec_game"))
        g = box(sc)
        row = ctk.CTkFrame(g, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=12)
        self.game = ctk.CTkLabel(row, text="", font=font(14, True), anchor="w")
        self.game.pack(side="left")
        self.menu = ctk.CTkOptionMenu(row, values=[tr("auto")], command=self.pick_game, fg_color=TRACK,
                                      button_color=TRACK, width=150)
        self.menu.set(app.cfg["manual_game"] or tr("auto"))
        self.menu.pack(side="right")
        section(sc, tr("sec_boost"))
        t = box(sc)
        for key, text in (("boost_close", "b_close"), ("boost_priority", "b_prio"),
                          ("boost_power", "b_power"), ("boost_clean", "b_clean")):
            switch(t, app, tr(text), key)
        self.idle_title = ctk.CTkLabel(sc, text="", font=font(12), text_color=MUTED, anchor="w")
        self.idle_title.pack(anchor="w", pady=(14, 6))
        self.idle_f = ctk.CTkFrame(sc, fg_color="transparent")
        self.idle_f.pack(fill="x")
        section(sc, tr("sec_frozen"))
        self.frozen_f = ctk.CTkFrame(sc, fg_color="transparent")
        self.frozen_f.pack(fill="x")
        section(sc, tr("sec_apps"))
        self.apps_f = box(sc)
        self.free = ctk.CTkLabel(sc, text="", text_color=GREEN, font=font(12, True), anchor="w")
        self.free.pack(anchor="w", pady=(8, 8))
        btn(sc, "🚀  " + tr("boost_btn"), self.run_boost, "pri", height=46).pack(fill="x")
        self.msg = ctk.CTkLabel(sc, text="", text_color=GREEN, font=font(12), wraplength=560, justify="left")
        self.msg.pack(anchor="w", pady=8)

    def pick_game(self, v):
        self.app.cfg["manual_game"] = "" if v == tr("auto") else v
        core.save_cfg(self.app.cfg)

    def update_data(self, mon):
        g = mon.game
        self.game.configure(text=tr("game_found", n=g) if g else tr("game_none"), text_color=GREEN if g else MUTED)
        opts = [tr("auto")] + sorted(mon.apps)[:40]
        if opts != self._opts:
            self._opts = opts
            self.menu.configure(values=opts)
        self.render_apps(mon.apps)
        self.render_idle(mon.idle)
        self.render_frozen()

    def render(self, key, sig, frame, build):
        if self.sigs.get(key) == sig:
            return
        self.sigs[key] = sig
        for w in frame.winfo_children():
            w.destroy()
        build()

    def render_idle(self, idle):
        self.idle_title.configure(text=tr("sec_idle", m=self.app.cfg["idle_minutes"]))

        def build():
            if not idle:
                ctk.CTkLabel(self.idle_f, text=tr("idle_none"), text_color=MUTED, font=font(12)).pack(anchor="w")
            for n, a in idle.items():
                c = ctk.CTkFrame(self.idle_f, fg_color=CARD, corner_radius=14)
                c.pack(fill="x", pady=4)
                ctk.CTkLabel(c, text=n, font=font(13, True), anchor="w").pack(anchor="w", padx=14, pady=(10, 0))
                ctk.CTkLabel(c, text=tr("idle_info", m=int(a["min"]), r=int(a["mem"] / 2**20)), font=font(11),
                             text_color=MUTED, anchor="w").pack(anchor="w", padx=14)
                r = ctk.CTkFrame(c, fg_color="transparent")
                r.pack(anchor="w", padx=14, pady=(8, 12))
                btn(r, tr("freeze"), lambda n=n: self.app.freeze_app(n), "pri", width=110).pack(side="left", padx=(0, 6))
                btn(r, tr("close"), lambda n=n: self.app.close_app(n), "sec", width=90).pack(side="left")
        self.render("idle", (i18n.LANG, tuple((n, int(a["min"])) for n, a in idle.items()), self.app.cfg["idle_minutes"]),
                    self.idle_f, build)

    def render_frozen(self):
        fr = self.app.frozen

        def build():
            if not fr:
                ctk.CTkLabel(self.frozen_f, text=tr("frozen_none"), text_color=MUTED, font=font(12)).pack(anchor="w")
            for n in fr:
                c = ctk.CTkFrame(self.frozen_f, fg_color=CARD, corner_radius=14)
                c.pack(fill="x", pady=4)
                ctk.CTkLabel(c, text="❄  " + n, font=font(13, True), text_color="#6cb6ff").pack(side="left", padx=14, pady=12)
                btn(c, tr("unfreeze"), lambda n=n: self.app.unfreeze_app(n), "sec", width=120).pack(side="right", padx=10)
        self.render("frozen", (i18n.LANG, tuple(fr)), self.frozen_f, build)

    def render_apps(self, apps):
        top = sorted(apps, key=lambda n: -apps[n]["mem"])[:15]

        def build():
            for n in top:
                v = self.vars.setdefault(n, ctk.BooleanVar())
                ctk.CTkCheckBox(self.apps_f, variable=v, command=lambda: self.recount(apps), fg_color=ACCENT,
                                text=f"{n}   ·   {apps[n]['mem'] / 2**20:.0f} {'MB' if i18n.LANG == 'en' else 'МБ'}"
                                ).pack(anchor="w", padx=14, pady=6)
            self.recount(apps)
        self.render("apps", (i18n.LANG, tuple(top)), self.apps_f, build)

    def recount(self, apps):
        mem = sum(apps[n]["mem"] for n, v in self.vars.items() if v.get() and n in apps)
        self.free.configure(text=tr("will_free", g=num(mem / 2**30)) if mem else "")

    def run_boost(self):
        apps = self.app.mon.apps
        picked = [n for n, v in self.vars.items() if v.get() and n in apps]
        if picked and self.app.cfg["boost_close"] and not messagebox.askyesno(
                "KustBooster", tr("confirm_close", n=", ".join(picked))):
            return
        self.msg.configure(text="…", text_color=MUTED)
        self.app.boost(picked, lambda t: self.msg.configure(text=t, text_color=GREEN))


# =============================== Настройки ===============================
class SettingsPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x")
        btn(head, "←", lambda: app.shell.show("booster"), "ghost", width=40).pack(side="left")
        ctk.CTkLabel(head, text=tr("settings"), font=font(24, True)).pack(side="left", padx=8)
        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True)
        section(sc, tr("s_sec_idle"))
        b = box(sc)
        row = ctk.CTkFrame(b, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=10)
        ctk.CTkLabel(row, text=tr("s_idle"), font=font(13)).pack(side="left")
        plus = btn(row, "+", lambda: self.step(1), "sec", width=34)
        plus.pack(side="right")
        self.val = ctk.CTkLabel(row, text="", font=font(13, True), width=70)
        self.val.pack(side="right")
        btn(row, "−", lambda: self.step(-1), "sec", width=34).pack(side="right")
        self.step(0)
        switch(b, app, tr("s_autofreeze"), "auto_freeze")
        switch(b, app, tr("s_autodetect"), "autodetect")
        section(sc, tr("s_excl"))
        self.ex = box(sc)
        self.render_ex()
        ctk.CTkLabel(sc, text=tr("s_excl_hint"), text_color=MUTED, font=font(11)).pack(anchor="w", pady=(6, 6))
        btn(sc, tr("s_add"), self.add, "ghost", border_width=1, border_color=ACCENT, text_color="#9f8bff").pack(fill="x")
        section(sc, tr("s_lang"))
        seg = ctk.CTkSegmentedButton(sc, values=["Русский", "English"], selected_color=ACCENT, height=36,
                                     command=lambda v: app.set_lang("ru" if v == "Русский" else "en"))
        seg.set("Русский" if i18n.LANG == "ru" else "English")
        seg.pack(fill="x")
        if REQUIRE_LOGIN:
            section(sc, tr("profile"))
            btn(sc, tr("profile"), lambda: app.shell.show("profile"), "sec", height=40).pack(fill="x")

    def step(self, d):
        c = self.app.cfg
        c["idle_minutes"] = max(1, min(120, c["idle_minutes"] + d))
        self.val.configure(text=f"{c['idle_minutes']} {tr('min')}")
        core.save_cfg(c)

    def render_ex(self):
        for w in self.ex.winfo_children():
            w.destroy()
        for n in self.app.cfg["exclusions"]:
            r = ctk.CTkFrame(self.ex, fg_color="transparent")
            r.pack(fill="x", padx=14, pady=4)
            ctk.CTkLabel(r, text=n, font=font(13)).pack(side="left")
            btn(r, "✕", lambda n=n: self.remove(n), "ghost", width=32).pack(side="right")

    def remove(self, n):
        self.app.cfg["exclusions"].remove(n)
        core.save_cfg(self.app.cfg)
        self.render_ex()

    def add(self):
        def ok(v):
            v = v.lower()
            v = v if "." in v else v + ".exe"
            if v not in self.app.cfg["exclusions"]:
                self.app.cfg["exclusions"].append(v)
                core.save_cfg(self.app.cfg)
            self.render_ex()
        Ask(self.app, tr("s_excl"), tr("s_add_q"), ok)


# =============================== Профиль ===============================
class ProfilePage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x")
        btn(head, "←", lambda: app.shell.show("settings"), "ghost", width=40).pack(side="left")
        ctk.CTkLabel(head, text=tr("profile"), font=font(24, True)).pack(side="left", padx=8)
        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True)
        top = box(sc)
        self.nick = ctk.CTkLabel(top, text="", font=font(15, True), anchor="w")
        self.nick.pack(anchor="w", padx=16, pady=(14, 0))
        self.mail = ctk.CTkLabel(top, text="", text_color=MUTED, font=font(12), anchor="w")
        self.mail.pack(anchor="w", padx=16)
        self.ver = ctk.CTkLabel(top, text="", font=font(11), anchor="w")
        self.ver.pack(anchor="w", padx=16, pady=(0, 14))
        section(sc, tr("p_email_sec"))
        b1 = box(sc)
        self.new_email = entry(b1, "p_new_email")
        self.email_pw = entry(b1, "p_cur_pw", True)
        ctk.CTkLabel(b1, text=tr("p_email_hint"), text_color=MUTED, font=font(11)).pack(anchor="w", padx=16)
        btn(b1, tr("p_email_sec"), self.change_email, "sec", height=38).pack(fill="x", padx=14, pady=12)
        section(sc, tr("p_pw_sec"))
        b2 = box(sc)
        self.cur = entry(b2, "p_cur_pw", True)
        self.new = entry(b2, "p_new_pw", True)
        self.meter = Meter(b2)
        self.meter.pack(fill="x", padx=18)
        self.new.bind("<KeyRelease>", lambda e: self.meter.update_for(self.new.get()))
        self.rep = entry(b2, "p_rep_pw", True)
        btn(b2, tr("p_pw_sec"), self.change_pw, "pri", height=38).pack(fill="x", padx=14, pady=12)
        self.msg = ctk.CTkLabel(sc, text="", font=font(12), wraplength=560, justify="left")
        self.msg.pack(anchor="w", pady=8)
        row = ctk.CTkFrame(sc, fg_color="transparent")
        row.pack(fill="x", pady=8)
        btn(row, tr("logout"), self.logout, "sec", width=120).pack(side="left")
        btn(row, tr("delete"), self.delete, "ghost", width=150, text_color=RED).pack(side="right")
        self.refresh()

    def refresh(self):
        u = self.app.user or {}
        self.nick.configure(text=u.get("nick", ""))
        self.mail.configure(text=u.get("email", ""))
        ok = u.get("verified")
        self.ver.configure(text=tr("p_verified" if ok else "p_unverified"), text_color=GREEN if ok else YELLOW)

    def say(self, text, good=False):
        self.msg.configure(text=text, text_color=GREEN if good else RED)

    def change_pw(self):
        cur, new = self.cur.get(), self.new.get()
        if not cur or not new or not self.rep.get():
            return self.say(tr("fill_all"))
        if new != self.rep.get():
            return self.say(tr("mismatch"))
        if not pw_ok(new):
            return self.say(tr("err_weak_password"))

        def done(r, e):
            self.say(self.app.err_text(e) if e else tr("pw_changed"), good=not e)
            if not e:
                for w in (self.cur, self.new, self.rep):
                    w.delete(0, "end")
        self.app.call(lambda: self.app.auth.change_password(cur, new), done)

    def change_email(self):
        new, pw = self.new_email.get().strip(), self.email_pw.get()
        if not new or not pw:
            return self.say(tr("fill_all"))

        def sent(r, e):
            if e:
                return self.say(self.app.err_text(e))
            Ask(self.app, tr("p_email_sec"), tr("code_email_q", e=new), lambda code: self.app.call(
                lambda: self.app.auth.confirm_email(code), confirmed))

        def confirmed(r, e):
            if e:
                return self.say(self.app.err_text(e))
            self.app.user = self.app.auth.user
            self.refresh()
            self.say(tr("email_changed"), good=True)
        self.app.call(lambda: self.app.auth.change_email(pw, new), sent)

    def logout(self):
        self.app.call(self.app.auth.logout, lambda r, e: self.app.show_login())

    def delete(self):
        def go(pw):
            self.app.call(lambda: self.app.auth.delete(pw), lambda r, e: self.say(self.app.err_text(e)) if e
                          else self.app.show_login())
        Ask(self.app, tr("delete"), tr("delete_q"), go, secret=True)


# =============================== оболочка ===============================
class Shell(ctk.CTkFrame):
    def __init__(self, app, start="main"):
        super().__init__(app, fg_color=BG)
        self.app = app
        side = ctk.CTkFrame(self, width=170, corner_radius=0, fg_color=SIDE)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo_label(side, 56).pack(pady=(24, 0))
        ctk.CTkLabel(side, text="KustBooster", font=font(16, True)).pack()
        ctk.CTkLabel(side, text=tr("tagline"), font=font(11), text_color=MUTED).pack(pady=(0, 20))
        self.nav = {}
        for key in ("main", "booster"):
            b = ctk.CTkButton(side, text="  " + tr(key), anchor="w", height=42, corner_radius=12, font=font(15, True),
                              fg_color="transparent", hover_color="#232838", command=lambda k=key: self.show(k))
            b.pack(fill="x", padx=12, pady=3)
            self.nav[key] = b
        self.holder = ctk.CTkFrame(self, fg_color="transparent")
        self.holder.pack(side="left", fill="both", expand=True, padx=22, pady=18)
        self.pages = {"main": MainPage(self.holder, app), "booster": BoosterPage(self.holder, app),
                      "settings": SettingsPage(self.holder, app)}
        if REQUIRE_LOGIN:
            self.pages["profile"] = ProfilePage(self.holder, app)
        self.cur = None
        self.show(start)

    def show(self, key):
        for p in self.pages.values():
            p.pack_forget()
        self.cur = key
        self.pages[key].pack(fill="both", expand=True)
        hi = key if key in self.nav else "booster"
        for k, b in self.nav.items():
            b.configure(fg_color=ACCENT if k == hi else "transparent")
        self.app.set_wide(key == "main" and self.pages["main"].expanded)


# =============================== приложение ===============================
class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=BG)
        self.cfg = core.load_cfg()
        i18n.set_lang(self.cfg["lang"])
        self.title("KustBooster")
        self.after(300, self.set_icon)
        self.q = queue.Queue()
        self.toasts, self.frozen, self.notified = [], {}, {}
        self.prev_scheme = self.last_game = self.screen = self.shell = self.user = None
        core.recover_frozen()
        self.mon = core.Monitor(self.cfg)
        self.mon.start()
        self.auth = Auth(self.cfg["server_url"])
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.geometry(COMPACT)
        self.minsize(640, 600)
        self.pump()
        self.tick()
        self.boot()

    def set_icon(self):
        try:
            self.iconbitmap(res("icon.ico"))
        except Exception:
            pass

    # --- экраны ---
    def clear(self):
        if self.screen:
            self.screen.destroy()
        self.screen = self.shell = None

    def boot(self):
        if not REQUIRE_LOGIN:
            return self.show_shell()
        self.clear()
        self.screen = ctk.CTkLabel(self, text=tr("loading"), font=font(16), text_color=MUTED)
        self.screen.pack(expand=True)
        self.call(self.auth.restore, lambda u, e: self.logged_in(u) if u else self.show_login())

    def show_login(self):
        self.user = None
        self.clear()
        self.geometry("560x720")
        self.screen = LoginFrame(self)
        self.screen.pack(fill="both", expand=True)

    def logged_in(self, user):
        self.user = user
        self.show_shell()

    def show_shell(self, start="main"):
        self.clear()
        self.geometry(COMPACT)
        self.screen = self.shell = Shell(self, start)
        self.screen.pack(fill="both", expand=True)

    def set_wide(self, wide):
        if self.shell:
            self.geometry(WIDE if wide else COMPACT)

    def set_lang(self, code):
        self.cfg["lang"] = code
        core.save_cfg(self.cfg)
        i18n.set_lang(code)
        if self.shell:
            self.show_shell(self.shell.cur if self.shell.cur != "main" else "settings")
        else:
            self.show_login()

    # --- фоновые вызовы ---
    def call(self, fn, cb=None):
        def run():
            try:
                r, e = fn(), None
            except Exception as ex:
                r, e = None, ex
            if cb:
                self.q.put((cb, r, e))
        threading.Thread(target=run, daemon=True).start()

    def pump(self):
        try:
            while True:
                cb, r, e = self.q.get_nowait()
                try:
                    cb(r, e)
                except tk.TclError:
                    pass
                except Exception:
                    core.log_error()
        except queue.Empty:
            pass
        self.after(100, self.pump)

    def err_text(self, e):
        key = "err_" + str(e)
        return tr(key) if key in i18n.S else tr("err_unknown")

    # --- уведомления ---
    def place_toasts(self):
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        y = sh - 64
        for t in reversed(self.toasts):
            t.update_idletasks()
            h = t.winfo_reqheight()
            y -= h + 10
            t.geometry(f"{Toast.W}x{h}+{sw - Toast.W - 16}+{y}")

    def toast_game(self, g):
        Toast(self, tr("t_game", n=g), tr("t_game_txt"), ACCENT, "▶",
              buttons=[(tr("boost_btn"), "pri", self.boost_default), (tr("not_now"), "ghost", lambda: None)])

    def toast_idle(self, n, a):
        Toast(self, tr("t_idle", n=n), tr("t_idle_txt", m=int(a["min"])), "#27ae60", "⏸",
              chips=[f"CPU {a['cpu']:.0f}%", f"{a['mem'] / 2**20:.0f} MB"],
              buttons=[(tr("freeze"), "pri", lambda: self.freeze_app(n)),
                       (tr("close"), "sec", lambda: self.close_app(n)),
                       (tr("later"), "ghost", lambda: None)])

    # --- действия ---
    def freeze_app(self, name):
        a = self.mon.apps.get(name)
        if not a or name.lower() in core.PROTECTED:
            return
        core.freeze(a["pids"])
        self.frozen[name] = list(a["pids"])
        self.mon.frozen_names.add(name)
        core.save_frozen(self.frozen)

    def unfreeze_app(self, name):
        core.unfreeze(self.frozen.pop(name, []))
        self.mon.frozen_names.discard(name)
        core.save_frozen(self.frozen)

    def close_app(self, name):
        a = self.mon.apps.get(name)
        if a and messagebox.askyesno("KustBooster", tr("confirm_close", n=name)):
            self.call(lambda: core.kill(a["pids"]))

    def boost_default(self):
        self.boost([], None)

    def boost(self, picked, cb):
        cfg, game, apps = self.cfg, self.mon.game, dict(self.mon.apps)

        def work():
            r = {}
            if cfg["boost_close"] and picked:
                r["closed"] = sum(1 for n in picked if n in apps and core.kill(apps[n]["pids"]))
                r["freed"] = sum(apps[n]["mem"] for n in picked if n in apps)
            if cfg["boost_priority"] and game:
                pids = [p.pid for p in psutil.process_iter(["name"]) if p.info["name"] == game]
                r["prio"] = core.prio_high(pids)
            if cfg["boost_power"]:
                prev = core.power_get()
                r["power"] = core.power_set("SCHEME_MIN")
                if r["power"] and prev and self.prev_scheme is None:
                    self.prev_scheme = prev
            if cfg["boost_clean"]:
                r["clean"] = core.clean_temp()
            return r

        def done(r, e):
            parts = []
            if r:
                if "closed" in r:
                    parts.append(tr("sum_closed", n=r["closed"], g=num(r["freed"] / 2**30)))
                if r.get("prio"):
                    parts.append(tr("sum_prio"))
                if "power" in r:
                    parts.append(tr("sum_power" if r["power"] else "sum_power_fail"))
                if "clean" in r:
                    parts.append(tr("sum_clean", m=int(r["clean"] / 2**20)))
            text = "  ·  ".join(parts) or tr("sum_none")
            if cb:
                cb(text)
            else:
                Toast(self, tr("done"), text, ACCENT, "✓", timeout=12)
        self.call(work, done)

    def restore_power(self):
        if self.prev_scheme:
            ok = core.power_set(self.prev_scheme)
            self.prev_scheme = None
            if ok:
                Toast(self, tr("t_back"), tr("t_back_txt"), ACCENT, "✓", timeout=10)

    # --- главный цикл обновления ---
    def tick(self):
        try:
            self.process()
        except Exception:
            core.log_error()
        self.after(1500, self.tick)

    def process(self):
        sh = self.shell
        if not sh or not sh.winfo_exists():
            return
        sh.pages["main"].update_data(self.mon.data)
        sh.pages["booster"].update_data(self.mon)
        g = self.mon.game
        if g and g != self.last_game:
            self.last_game = g
            if self.cfg["autodetect"]:
                self.toast_game(g)
        elif not g and self.last_game:
            self.last_game = None
            self.restore_power()
        for n in [n for n, pids in self.frozen.items() if not any(psutil.pid_exists(p) for p in pids)]:
            self.frozen.pop(n)
            self.mon.frozen_names.discard(n)
        idle, now = self.mon.idle, time.time()
        for n in [n for n in self.notified if n not in idle]:
            self.notified.pop(n)
        for n, a in idle.items():
            if self.notified.get(n, 0) > now:
                continue
            self.notified[n] = now + 1800  # не спрашиваем про это же приложение 30 минут
            if self.cfg["auto_freeze"]:
                self.freeze_app(n)
                Toast(self, tr("t_frozen", n=n), "", "#27ae60", "❄", timeout=8)
            else:
                self.toast_idle(n, a)

    def on_close(self):
        for n in list(self.frozen):
            self.unfreeze_app(n)
        self.restore_power()
        self.mon.stop()
        self.destroy()


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    App().mainloop()
