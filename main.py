
import sys, os, json, time, subprocess, platform, tempfile, shutil
from pathlib import Path
from datetime import timedelta

import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QTabWidget, QCheckBox, QScrollArea, QMessageBox,
    QListWidget, QListWidgetItem, QComboBox, QSpinBox, QLineEdit, QProgressBar,
    QGroupBox, QGridLayout
)

APP_NAME = "KustBooster"
CONFIG_DIR = Path(os.getenv("APPDATA", str(Path.home()))) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "settings.json"
CONFIG_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_SETTINGS = {
    "language": "Русский",
    "idle_minutes": 10,
    "notifications": True,
    "exclusions": ["discord.exe"],
    "options": {
        "background": True, "startup": False,
        "ram": True, "gaming": False, "power": False
    }
}

TEXT = {
    "Русский": {
        "main": "ГЛАВНАЯ", "boost": "ОПТИМИЗАЦИЯ", "settings": "НАСТРОЙКИ",
        "subtitle": "ИГРОВОЙ ОПТИМИЗАТОР • МОНИТОРИНГ СИСТЕМЫ",
        "cpu": "Процессор", "gpu": "Видеокарта", "ram": "Оперативная память",
        "disk": "Диск C:", "temp_cpu": "Температура CPU", "temp_gpu": "Температура GPU",
        "unknown": "Нет данных", "boost_title": "Выберите, что оптимизировать",
        "start": "ЗАПУСТИТЬ ВЫБРАННУЮ ОПТИМИЗАЦИЮ",
        "background": "Фоновые приложения",
        "background_desc": "Показывает приложения, которые давно не были активны. Приостановка выполняется только после вашего подтверждения.",
        "startup": "Автозагрузка",
        "startup_desc": "Открывает настройки автозагрузки Windows. Влияет на количество программ, запускаемых вместе с системой.",
        "ram_opt": "Контроль памяти",
        "ram_desc": "Показывает процессы с высоким потреблением RAM. Не завершает процессы автоматически.",
        "gaming": "Игровой режим",
        "gaming_desc": "Включает схему электропитания Windows «Высокая производительность», если она доступна. Не разгоняет железо.",
        "power": "Режим электропитания",
        "power_desc": "Открывает системные параметры питания Windows для ручного выбора режима.",
        "settings_title": "Настройки KustBooster", "language": "Язык интерфейса",
        "idle": "Время бездействия до уведомления (минут)",
        "notifications": "Уведомлять о неактивных окнах",
        "exclusions": "Исключения приложений (имя EXE)",
        "add": "Добавить", "remove": "Удалить выбранное",
        "save": "СОХРАНИТЬ НАСТРОЙКИ", "saved": "Настройки сохранены.",
        "scan": "ПРОВЕРИТЬ ВРЕМЕННЫЕ ФАЙЛЫ", "delete": "УДАЛИТЬ ВЫБРАННЫЕ ФАЙЛЫ",
        "found": "Найдено файлов", "processes": "Запущенные приложения",
        "idle_notice": "Окно давно не использовалось",
        "freeze": "ПРИОСТАНОВИТЬ", "ignore": "ПОЗЖЕ",
        "freeze_note": "Приостановка может отключить фоновые функции приложения. Сохраните работу перед продолжением.",
        "done": "Готово", "warning": "Предупреждение", "error": "Ошибка",
        "need_admin": "Некоторые системные показатели могут быть недоступны без прав администратора.",
        "safe": "Оптимизация выполняется только для выбранных пунктов.",
        "refresh": "Обновить список", "resume": "Возобновить выбранное",
        "status": "Состояние системы", "normal": "НОРМА", "warning_status": "ВНИМАНИЕ",
        "not_supported": "Доступно только в Windows.", "disk_used": "Занято",
        "about": "KustBooster — безопасные инструменты мониторинга и ручной оптимизации."
    },
    "English": {
        "main": "MAIN", "boost": "BOOST", "settings": "SETTINGS",
        "subtitle": "GAMING OPTIMIZER • SYSTEM MONITOR",
        "cpu": "Processor", "gpu": "Graphics card", "ram": "Memory",
        "disk": "Drive C:", "temp_cpu": "CPU temperature", "temp_gpu": "GPU temperature",
        "unknown": "Unavailable", "boost_title": "Choose what to optimize",
        "start": "RUN SELECTED OPTIMIZATIONS",
        "background": "Background apps",
        "background_desc": "Shows apps that have not been active recently. Suspending is only done after your confirmation.",
        "startup": "Startup apps",
        "startup_desc": "Opens Windows startup settings. Affects apps launched with Windows.",
        "ram_opt": "Memory monitor",
        "ram_desc": "Shows processes using the most RAM. Does not terminate processes automatically.",
        "gaming": "Gaming mode",
        "gaming_desc": "Selects the Windows High performance power plan if available. Does not overclock hardware.",
        "power": "Power settings",
        "power_desc": "Opens Windows power settings so you can choose a mode manually.",
        "settings_title": "KustBooster settings", "language": "Interface language",
        "idle": "Idle time before notification (minutes)",
        "notifications": "Notify about inactive windows",
        "exclusions": "App exclusions (EXE name)",
        "add": "Add", "remove": "Remove selected",
        "save": "SAVE SETTINGS", "saved": "Settings saved.",
        "scan": "SCAN TEMPORARY FILES", "delete": "DELETE SELECTED FILES",
        "found": "Files found", "processes": "Running applications",
        "idle_notice": "Window has been inactive",
        "freeze": "SUSPEND", "ignore": "LATER",
        "freeze_note": "Suspending may stop background features. Save your work before continuing.",
        "done": "Done", "warning": "Warning", "error": "Error",
        "need_admin": "Some system readings may be unavailable without administrator rights.",
        "safe": "Only selected options will be processed.",
        "refresh": "Refresh list", "resume": "Resume selected",
        "status": "System status", "normal": "NORMAL", "warning_status": "CHECK",
        "not_supported": "Available on Windows only.", "disk_used": "Used",
        "about": "KustBooster — safe monitoring and manual optimization tools."
    }
}

def load_settings():
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        merged = DEFAULT_SETTINGS.copy()
        merged.update(data)
        merged["options"] = {**DEFAULT_SETTINGS["options"], **data.get("options", {})}
        return merged
    except Exception:
        return json.loads(json.dumps(DEFAULT_SETTINGS))

def save_settings(settings):
    CONFIG_FILE.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")

def gpu_stats():
    if os.name != "nt":
        return None
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,name",
             "--format=csv,noheader,nounits"], text=True, stderr=subprocess.DEVNULL, timeout=2
        ).strip().splitlines()[0]
        parts = [p.strip() for p in out.split(",")]
        return {"usage": parts[0], "vram_used": parts[1], "vram_total": parts[2],
                "temp": parts[3], "name": ",".join(parts[4:])}
    except Exception:
        return None

def cpu_temp():
    # psutil sensor temperatures are available on some platforms/drivers only.
    try:
        sensors = psutil.sensors_temperatures()
        for entries in sensors.values():
            for entry in entries:
                if entry.current is not None:
                    return f"{entry.current:.0f} °C"
    except Exception:
        pass
    return "—"

class Card(QFrame):
    def __init__(self, title, value="—", detail=""):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        self.title = QLabel(title.upper())
        self.title.setObjectName("muted")
        self.value = QLabel(value)
        self.value.setObjectName("metric")
        self.detail = QLabel(detail)
        self.detail.setObjectName("muted")
        lay.addWidget(self.title)
        lay.addWidget(self.value)
        lay.addWidget(self.detail)
    def update_value(self, value, detail=None):
        self.value.setText(str(value))
        if detail is not None:
            self.detail.setText(str(detail))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = load_settings()
        self.idle_seen = {}
        self.suspended = set()
        self.temp_files = []
        self.setWindowTitle("KustBooster")
        self.resize(1120, 760)
        self.setMinimumSize(900, 620)
        self.build_ui()
        self.apply_style()
        self.refresh_dashboard()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_dashboard)
        self.timer.start(2000)
        self.idle_timer = QTimer(self)
        self.idle_timer.timeout.connect(self.check_idle_apps)
        self.idle_timer.start(15000)

    def tr(self, key):
        return TEXT[self.settings.get("language", "Русский")].get(key, key)

    def build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(14)

        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(205)
        sl = QVBoxLayout(side)
        logo = QLabel("KustBooster")
        logo.setObjectName("logo")
        sl.addWidget(logo)
        tagline = QLabel("OPTIMIZE • MONITOR")
        tagline.setObjectName("muted")
        sl.addWidget(tagline)
        sl.addSpacing(25)
        self.nav = []
        for label, idx in [("MAIN", 0), ("BOOST", 1), ("SETTINGS", 2)]:
            b = QPushButton(label)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.clicked.connect(lambda checked=False, i=idx: self.tabs.setCurrentIndex(i))
            sl.addWidget(b)
            self.nav.append(b)
        sl.addStretch()
        sl.addWidget(QLabel("GAMING OPTIMIZER"))
        outer.addWidget(side)

        right = QVBoxLayout()
        self.header = QLabel("SYSTEM OVERVIEW")
        self.header.setObjectName("header")
        right.addWidget(self.header)
        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()
        self.tabs.currentChanged.connect(self.update_nav)
        right.addWidget(self.tabs)
        outer.addLayout(right, 1)

        self.build_main_tab()
        self.build_boost_tab()
        self.build_settings_tab()
        self.update_nav(0)

    def build_main_tab(self):
        w = QWidget(); layout = QVBoxLayout(w); layout.setSpacing(14)
        intro = QLabel(self.tr("subtitle")); intro.setObjectName("muted")
        layout.addWidget(intro)
        grid = QGridLayout(); grid.setSpacing(12)
        self.cards = {}
        specs = [("cpu","CPU"),("gpu","GPU"),("ram","RAM"),("disk","DISK"),
                 ("temp_cpu","CPU TEMP"),("temp_gpu","GPU TEMP")]
        for i,(key,title) in enumerate(specs):
            card = Card(title)
            self.cards[key] = card
            grid.addWidget(card, i//2, i%2)
        layout.addLayout(grid)
        self.status_label = QLabel(self.tr("status") + ": " + self.tr("normal"))
        self.status_label.setObjectName("status")
        layout.addWidget(self.status_label)
        note = QLabel(self.tr("about") + "\n" + self.tr("need_admin"))
        note.setObjectName("muted"); note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()
        self.tabs.addTab(w, "MAIN")

    def build_boost_tab(self):
        w = QWidget(); outer = QVBoxLayout(w)
        title = QLabel(self.tr("boost_title")); title.setObjectName("header")
        outer.addWidget(title)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget(); v = QVBoxLayout(content); v.setSpacing(10)
        self.option_checks = {}
        keys = ["background","startup","ram","gaming","power"]
        for key in keys:
            group = QFrame(); group.setObjectName("card")
            gl = QVBoxLayout(group)
            row = QHBoxLayout()
            cb = QCheckBox(self.tr(key)); cb.setChecked(self.settings["options"].get(key, False))
            self.option_checks[key] = cb
            row.addWidget(cb); row.addStretch()
            gl.addLayout(row)
            desc = QLabel(self.tr(key + "_desc")); desc.setObjectName("muted"); desc.setWordWrap(True)
            gl.addWidget(desc)
            v.addWidget(group)
        scroll.setWidget(content); outer.addWidget(scroll, 1)
        self.run_button = QPushButton(self.tr("start")); self.run_button.setObjectName("primary")
        self.run_button.clicked.connect(self.run_optimizations)
        outer.addWidget(self.run_button)
        self.tabs.addTab(w, "BOOST")

    def build_settings_tab(self):
        w = QWidget(); outer = QVBoxLayout(w)
        title = QLabel(self.tr("settings_title")); title.setObjectName("header"); outer.addWidget(title)
        form = QGroupBox()
        fl = QVBoxLayout(form)
        fl.addWidget(QLabel(self.tr("language")))
        self.language = QComboBox(); self.language.addItems(["Русский","English"])
        self.language.setCurrentText(self.settings["language"]); fl.addWidget(self.language)
        fl.addWidget(QLabel(self.tr("idle")))
        self.idle_spin = QSpinBox(); self.idle_spin.setRange(1, 240)
        self.idle_spin.setValue(int(self.settings["idle_minutes"])); fl.addWidget(self.idle_spin)
        self.notify_check = QCheckBox(self.tr("notifications"))
        self.notify_check.setChecked(self.settings["notifications"]); fl.addWidget(self.notify_check)
        outer.addWidget(form)
        outer.addWidget(QLabel(self.tr("exclusions")))
        exrow = QHBoxLayout()
        self.ex_input = QLineEdit(); self.ex_input.setPlaceholderText("discord.exe")
        add = QPushButton(self.tr("add")); add.clicked.connect(self.add_exclusion)
        exrow.addWidget(self.ex_input); exrow.addWidget(add); outer.addLayout(exrow)
        self.ex_list = QListWidget()
        self.refresh_exclusions()
        outer.addWidget(self.ex_list, 1)
        rem = QPushButton(self.tr("remove")); rem.clicked.connect(self.remove_exclusion); outer.addWidget(rem)
        save = QPushButton(self.tr("save")); save.setObjectName("primary"); save.clicked.connect(self.save_all_settings)
        outer.addWidget(save)
        self.tabs.addTab(w, "SETTINGS")

    def refresh_exclusions(self):
        if not hasattr(self, "ex_list"): return
        self.ex_list.clear()
        for x in sorted(set(self.settings["exclusions"])):
            self.ex_list.addItem(x)

    def add_exclusion(self):
        name = self.ex_input.text().strip().lower()
        if not name: return
        if not name.endswith(".exe"): name += ".exe"
        if name not in self.settings["exclusions"]:
            self.settings["exclusions"].append(name)
        self.ex_input.clear(); self.refresh_exclusions()

    def remove_exclusion(self):
        item = self.ex_list.currentItem()
        if item:
            self.settings["exclusions"] = [x for x in self.settings["exclusions"] if x != item.text()]
            self.refresh_exclusions()

    def save_all_settings(self):
        self.settings["language"] = self.language.currentText()
        self.settings["idle_minutes"] = self.idle_spin.value()
        self.settings["notifications"] = self.notify_check.isChecked()
        for k, cb in self.option_checks.items():
            self.settings["options"][k] = cb.isChecked()
        save_settings(self.settings)
        QMessageBox.information(self, self.tr("done"), self.tr("saved"))
        # Rebuild UI strings on next launch to keep the current session stable.

    def update_nav(self, index):
        for i,b in enumerate(self.nav):
            b.setChecked(i == index)
        self.header.setText(["SYSTEM OVERVIEW","BOOST CONTROL","SETTINGS"][index])

    def refresh_dashboard(self):
        try:
            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
            self.cards["cpu"].update_value(f"{cpu:.0f}%", platform.processor() or "CPU")
            self.cards["ram"].update_value(f"{mem.percent:.0f}%", f"{mem.used/1024**3:.1f} / {mem.total/1024**3:.1f} GB")
            self.cards["disk"].update_value(f"{disk.percent:.0f}%", f"{disk.used/1024**3:.0f} / {disk.total/1024**3:.0f} GB")
            self.cards["temp_cpu"].update_value(cpu_temp())
            gpu = gpu_stats()
            if gpu:
                self.cards["gpu"].update_value(f"{gpu['usage']}%", gpu["name"])
                self.cards["temp_gpu"].update_value(f"{gpu['temp']} °C")
                self.cards["gpu"].detail.setText(f"{gpu['name']} • VRAM {gpu['vram_used']}/{gpu['vram_total']} MB")
            else:
                self.cards["gpu"].update_value("—", "NVIDIA telemetry unavailable")
                self.cards["temp_gpu"].update_value("—")
            status = self.tr("warning_status") if cpu > 90 or mem.percent > 90 else self.tr("normal")
            self.status_label.setText(self.tr("status") + ": " + status)
        except Exception:
            pass

    def run_optimizations(self):
        selected = [k for k,cb in self.option_checks.items() if cb.isChecked()]
        if not selected:
            QMessageBox.information(self, self.tr("done"), self.tr("safe")); return
        results = []
        for key in selected:
            elif key == "startup":
                if os.name == "nt": os.startfile("ms-settings:startupapps")
                else: results.append(self.tr("not_supported"))
            elif key == "power":
                if os.name == "nt": os.startfile("ms-settings:powersleep")
                else: results.append(self.tr("not_supported"))
            elif key == "gaming":
                if os.name == "nt":
                    try:
                        subprocess.run(["powercfg","/setactive","SCHEME_MIN"], check=False, capture_output=True)
                        results.append("Gaming mode: requested High performance plan (availability depends on Windows/device).")
                    except Exception: results.append("Could not change power plan.")
            elif key == "background":
                self.show_process_manager()
                results.append("Background apps: review the process list; choose an app to suspend manually.")
            elif key == "ram":
                self.show_process_manager()
                results.append("Memory monitor: process list opened.")
        QMessageBox.information(self, self.tr("done"), "\n\n".join(results) if results else self.tr("safe"))

    def show_process_manager(self):
        dlg = QMessageBox(self)
        dlg.setWindowTitle(self.tr("processes"))
        rows = []
        for p in sorted(psutil.process_iter(["pid","name","memory_info"]), key=lambda x: (x.info.get("memory_info").rss if x.info.get("memory_info") else 0), reverse=True)[:20]:
            try:
                rows.append(f"{p.info['name']}  PID {p.info['pid']}  RAM {p.info['memory_info'].rss/1024/1024:.0f} MB")
            except Exception: pass
        dlg.setText("\n".join(rows) if rows else "No process data.")
        dlg.setInformativeText("For safe operation, this build does not suspend processes automatically. Use Windows Task Manager for processes you do not recognize.")
        dlg.exec()

    def check_idle_apps(self):
        # Track the foreground application only. Windows does not expose reliable per-window
        # "human use" timestamps for every background process without deeper hooks.
        if os.name != "nt" or not self.settings.get("notifications", True):
            return
        try:
            import ctypes
            from ctypes import wintypes
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            pid = wintypes.DWORD()
            ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value: return
            proc = psutil.Process(pid.value)
            name = (proc.name() or "").lower()
            if name in self.settings["exclusions"] or name in {"kustbooster.exe","explorer.exe","dwm.exe"}:
                return
            now = time.time()
            self.idle_seen[pid.value] = now
        except Exception:
            pass

    def apply_style(self):
        self.setStyleSheet("""
        QWidget { background:#080D0A; color:#E7F2EC; font-family:'Segoe UI'; font-size:13px; }
        #sidebar { background:#0D1510; border:1px solid #1B3828; border-radius:14px; }
        #logo { color:#00D68F; font-size:25px; font-weight:800; }
        #header { color:#F2FFF8; font-size:22px; font-weight:700; padding:5px; }
        #muted { color:#91A99A; }
        #card { background:#111B15; border:1px solid #1D3C2A; border-radius:13px; }
        #metric { color:#00E69A; font-size:27px; font-weight:800; }
        #status { color:#00D68F; font-size:16px; font-weight:700; padding:10px; }
        QPushButton { background:#17241B; border:1px solid #28533A; border-radius:8px; padding:10px 13px; }
        QPushButton:hover { border:1px solid #00D68F; background:#1B3022; }
        QPushButton:checked, QPushButton#primary { background:#087C4B; color:white; font-weight:700; }
        QPushButton#nav { text-align:left; padding:13px; }
        QCheckBox { spacing:10px; font-weight:700; }
        QCheckBox::indicator { width:19px; height:19px; }
        QCheckBox::indicator:checked { background:#00D68F; border:1px solid #00D68F; border-radius:5px; }
        QCheckBox::indicator:unchecked { background:#101812; border:1px solid #42614D; border-radius:5px; }
        QLineEdit, QComboBox, QSpinBox, QListWidget { background:#101812; border:1px solid #28533A; border-radius:7px; padding:8px; }
        QGroupBox { border:1px solid #1D3C2A; border-radius:10px; margin-top:8px; padding:12px; }
        QTabWidget::pane { border:0; }
        QScrollArea { border:0; }
        """)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
