"""Системная часть KustBooster: датчики, диски, игры, простой программ, действия."""
import ctypes
import getpass
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import traceback
from collections import deque

import psutil

try:  # видеокарты NVIDIA
    import pynvml
    pynvml.nvmlInit()
    GPU = pynvml.nvmlDeviceGetHandleByIndex(0)
except Exception:
    pynvml, GPU = None, None
try:  # датчики из LibreHardwareMonitor и диски через WMI
    import wmi
except Exception:
    wmi = None
try:
    import pythoncom
except Exception:
    pythoncom = None

NOWIN = 0x08000000 if os.name == "nt" else 0
APPDIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "KustBooster")
CFG_FILE = os.path.join(APPDIR, "settings.json")
FROZEN_FILE = os.path.join(APPDIR, "frozen.json")
DEFAULTS = {
    "lang": "ru", "idle_minutes": 10, "auto_freeze": False, "autodetect": True,
    "exclusions": ["discord.exe"], "manual_game": "",
    "boost_close": True, "boost_priority": True, "boost_power": True, "boost_clean": False,
    "server_url": "http://127.0.0.1:8000",
}

# Эти процессы никогда не закрываем и не замораживаем
PROTECTED = {
    "system", "system idle process", "registry", "smss.exe", "csrss.exe", "wininit.exe",
    "services.exe", "lsass.exe", "winlogon.exe", "explorer.exe", "dwm.exe", "svchost.exe",
    "fontdrvhost.exe", "sihost.exe", "ctfmon.exe", "taskmgr.exe", "audiodg.exe",
    "runtimebroker.exe", "searchhost.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe",
    "textinputhost.exe", "taskhostw.exe", "conhost.exe", "dllhost.exe", "applicationframehost.exe",
    "systemsettings.exe", "widgets.exe", "msedgewebview2.exe", "python.exe", "pythonw.exe",
    "kustbooster.exe", "easyanticheat.exe", "beservice.exe", "vgc.exe", "vgtray.exe", "faceit.exe",
    "nvcontainer.exe", "librehardwaremonitor.exe",
}
GAMES = {
    "cs2.exe", "csgo.exe", "dota2.exe", "valorant-win64-shipping.exe", "fortniteclient-win64-shipping.exe",
    "gta5.exe", "rdr2.exe", "cyberpunk2077.exe", "witcher3.exe", "eldenring.exe", "r5apex.exe",
    "robloxplayerbeta.exe", "league of legends.exe", "rocketleague.exe", "tslgame.exe", "destiny2.exe",
    "cod.exe", "hogwartslegacy.exe", "starfield.exe", "bg3.exe", "bg3_dx11.exe", "terraria.exe",
    "factorio.exe", "rustclient.exe", "escapefromtarkov.exe", "warframe.x64.exe", "wow.exe",
    "ffxiv_dx11.exe", "genshinimpact.exe", "overwatch.exe", "helldivers2.exe", "palworld-win64-shipping.exe",
    "minecraft.exe", "stalker2-win64-shipping.exe", "fc24.exe", "fc25.exe", "pathofexile.exe",
}
GAME_DIRS = ("\\steamapps\\common\\", "\\epic games\\", "\\gog galaxy\\games\\", "\\riot games\\",
             "\\ubisoft game launcher\\games\\", "\\ea games\\")
NOT_GAME = ("launcher", "helper", "crash", "service", "setup", "unins", "redist", "anticheat",
            "easyanticheat", "battleye", "bootstrap", "updater")


# ---------- настройки ----------
def load_cfg():
    cfg = dict(DEFAULTS)
    try:
        with open(CFG_FILE, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_cfg(cfg):
    try:
        os.makedirs(APPDIR, exist_ok=True)
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def log_error():
    try:
        os.makedirs(APPDIR, exist_ok=True)
        with open(os.path.join(APPDIR, "error.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + traceback.format_exc() + "\n")
    except OSError:
        pass


# ---------- датчики ----------
def pick(sensors, kind, part, prefer):
    vals = {}
    for s in sensors:
        try:
            if s.SensorType == kind and part in s.Identifier.lower() and s.Value is not None:
                vals[s.Name] = float(s.Value)
        except Exception:
            continue
    for key in prefer:
        for name, v in vals.items():
            if key in name:
                return v
    return max(vals.values()) if vals else None


def foreground_name():
    if os.name != "nt":
        return None
    try:
        u = ctypes.windll.user32
        pid = ctypes.c_ulong()
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
        return psutil.Process(pid.value).name()
    except Exception:
        return None


def audio_names():
    """Программы, из которых сейчас идёт звук (нужен pycaw)."""
    try:
        from pycaw.pycaw import AudioUtilities
        return {s.Process.name() for s in AudioUtilities.GetAllSessions()
                if s.Process and s.State == 1}
    except Exception:
        return set()


class Monitor(threading.Thread):
    """Фоновый поток: раз в 2 секунды обновляет датчики, раз в 6 - список программ."""

    def __init__(self, cfg):
        super().__init__(daemon=True)
        self.cfg = cfg
        self.data, self.apps, self.idle, self.game = {}, {}, {}, None
        self.frozen_names = set()
        self.cpu_max = 0.0
        self.hist = {}
        self.last_active = {}
        self._halt = threading.Event()
        self._lhm = self._cim = None
        self._meta, self._mt, self._n = {}, 0.0, 0

    def stop(self):
        self._halt.set()

    def run(self):
        if pythoncom:
            pythoncom.CoInitialize()
        while not self._halt.is_set():
            try:
                self.sample()
                if self._n % 3 == 0:
                    self.scan()
            except Exception:
                log_error()
            self._n += 1
            self._halt.wait(2)

    # --- датчики ---
    def lhm(self):
        if wmi is None:
            return []
        try:
            if self._lhm is None:
                for ns in ("root\\LibreHardwareMonitor", "root\\OpenHardwareMonitor"):
                    try:
                        c = wmi.WMI(namespace=ns)
                        c.Sensor()
                        self._lhm = c
                        break
                    except Exception:
                        continue
            return list(self._lhm.Sensor()) if self._lhm else []
        except Exception:
            self._lhm = None
            return []

    def sample(self):
        s = self.lhm()
        d = {"cpu_l": psutil.cpu_percent()}
        d["cpu_t"] = pick(s, "Temperature", "cpu", ("Package", "Tctl", "Tdie", "Average"))
        if d["cpu_t"]:
            self.cpu_max = max(self.cpu_max, d["cpu_t"])
        d["cpu_max"] = self.cpu_max or None
        f = psutil.cpu_freq()
        d["ghz"] = f.current / 1000 if f else None
        d["cores"] = psutil.cpu_count(logical=False) or psutil.cpu_count()
        vm = psutil.virtual_memory()
        d.update(ram=vm.percent, ram_used=vm.used / 2**30, ram_total=vm.total / 2**30)
        d.update(gpu_l=None, gpu_t=None, vram_used=None, vram_total=None, fan=None)
        if GPU:
            try:
                d["gpu_t"] = pynvml.nvmlDeviceGetTemperature(GPU, pynvml.NVML_TEMPERATURE_GPU)
                d["gpu_l"] = pynvml.nvmlDeviceGetUtilizationRates(GPU).gpu
                m = pynvml.nvmlDeviceGetMemoryInfo(GPU)
                d["vram_used"], d["vram_total"] = m.used / 2**30, m.total / 2**30
            except Exception:
                pass
            try:
                d["fan"] = pynvml.nvmlDeviceGetFanSpeed(GPU)
            except Exception:
                pass
        if d["gpu_t"] is None:  # AMD / Intel через LibreHardwareMonitor
            d["gpu_t"] = pick(s, "Temperature", "gpu", ("Core",))
            d["gpu_l"] = pick(s, "Load", "gpu", ("Core",))
        u = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        d.update(sys_pct=u.percent, sys_used=u.used / 2**30, sys_total=u.total / 2**30)
        d["disks"] = self.disks(s)
        self.data = d

    def meta(self):
        """Тип диска (SSD/HDD/NVMe), состояние и номер диска, раз в минуту."""
        if time.time() - self._mt < 60:
            return self._meta
        self._mt = time.time()
        m = {}
        try:
            st = wmi.WMI(namespace=r"root\Microsoft\Windows\Storage")
            phys = {int(x.DeviceId): x for x in st.MSFT_PhysicalDisk()}
            for p in st.MSFT_Partition():
                L = p.DriveLetter
                L = chr(L) if isinstance(L, int) else str(L or "").strip("\x00")
                if len(L) == 1 and L.isalpha() and p.DiskNumber in phys:
                    x = phys[p.DiskNumber]
                    kind = "NVMe" if int(x.BusType or 0) == 17 else {3: "HDD", 4: "SSD"}.get(int(x.MediaType or 0), "")
                    m[L.upper() + ":"] = {"num": int(p.DiskNumber), "kind": kind,
                                          "health": None if x.HealthStatus is None else int(x.HealthStatus)}
        except Exception:
            pass
        self._meta = m
        return m

    def disks(self, s):
        perf = {}
        try:
            if self._cim is None:
                self._cim = wmi.WMI()
            for x in self._cim.Win32_PerfFormattedData_PerfDisk_LogicalDisk():
                perf[x.Name] = x
        except Exception:
            self._cim = None
        meta = self.meta()
        temps = []
        try:
            st = [x for x in s if x.SensorType == "Temperature"
                  and re.match(r"/(nvme|hdd|ssd)/", x.Identifier.lower()) and x.Value is not None]
            temps = [float(x.Value) for x in sorted(st, key=lambda x: x.Identifier)]
        except Exception:
            pass
        out = []
        for part in psutil.disk_partitions(all=False):
            if "cdrom" in part.opts or not part.fstype:
                continue
            L = part.device[:2].upper()
            try:
                u = psutil.disk_usage(part.mountpoint)
            except OSError:
                continue
            p, m = perf.get(L), meta.get(L, {})
            load = min(float(p.PercentDiskTime), 100.0) if p else None
            h = self.hist.setdefault(L, deque(maxlen=40))
            if load is not None:
                h.append(load)
            num = m.get("num")
            out.append(dict(
                name=L, kind=m.get("kind", ""), health=m.get("health"), load=load, hist=list(h),
                read=float(p.DiskReadBytesPerSec) / 2**20 if p else None,
                write=float(p.DiskWriteBytesPerSec) / 2**20 if p else None,
                temp=temps[num] if num is not None and num < len(temps) else None,
                pct=u.percent, used=u.used / 2**30, size=u.total / 2**30))
        return out

    # --- программы, игра, простой ---
    def scan(self):
        me = getpass.getuser().lower()
        manual = (self.cfg.get("manual_game") or "").lower()
        apps, game = {}, None
        attrs = ["pid", "name", "memory_info", "username", "cpu_percent", "exe"]
        for p in psutil.process_iter(attrs):
            try:
                i = p.info
                name = i["name"] or ""
                low = name.lower()
                user = (i["username"] or "").split("\\")[-1].lower()
                if user != me or p.pid == os.getpid():
                    continue
                exe = (i["exe"] or "").lower()
                if not game and (low in GAMES or (manual and low == manual) or (
                        any(x in exe for x in GAME_DIRS) and not any(x in low for x in NOT_GAME)
                        and "launcher" not in exe)):
                    game = name
                if low in PROTECTED:
                    continue
                a = apps.setdefault(name, {"pids": [], "mem": 0, "cpu": 0.0})
                a["pids"].append(i["pid"])
                a["mem"] += i["memory_info"].rss if i["memory_info"] else 0
                a["cpu"] += i["cpu_percent"] or 0.0
            except psutil.Error:
                continue
        if game:
            apps.pop(game, None)
        now, fg, audio = time.time(), foreground_name(), audio_names()
        self.last_active = {n: t for n, t in self.last_active.items() if n in apps}
        for n, a in apps.items():
            if n == fg or n in audio or a["cpu"] > 3:
                self.last_active[n] = now
            else:
                self.last_active.setdefault(n, now)
        excl = {x.lower() for x in self.cfg["exclusions"]}
        lim = self.cfg["idle_minutes"] * 60
        idle = {}
        for n, a in apps.items():
            if n.lower() in excl or n in self.frozen_names or a["mem"] < 40 * 2**20:
                continue
            if now - self.last_active[n] >= lim:
                idle[n] = dict(a, min=(now - self.last_active[n]) / 60)
        self.apps, self.game, self.idle = apps, game, idle


# ---------- действия ----------
def kill(pids):
    n = 0
    for pid in pids:
        try:
            p = psutil.Process(pid)
            p.terminate()
            try:
                p.wait(3)
            except psutil.TimeoutExpired:
                p.kill()
            n += 1
        except psutil.Error:
            pass
    return n


def freeze(pids):
    n = 0
    for pid in pids:
        try:
            psutil.Process(pid).suspend()
            n += 1
        except psutil.Error:
            pass
    return n


def unfreeze(pids):
    for pid in pids:
        try:
            psutil.Process(pid).resume()
        except psutil.Error:
            pass


def save_frozen(frozen):
    try:
        os.makedirs(APPDIR, exist_ok=True)
        with open(FROZEN_FILE, "w", encoding="utf-8") as f:
            json.dump(frozen, f)
    except OSError:
        pass


def recover_frozen():
    """Если программа закрылась аварийно, размораживаем то, что она заморозила."""
    try:
        with open(FROZEN_FILE, encoding="utf-8") as f:
            data = json.load(f)
        for name, pids in data.items():
            for pid in pids:
                try:
                    p = psutil.Process(pid)
                    if p.name() == name:
                        p.resume()
                except psutil.Error:
                    pass
        save_frozen({})
    except Exception:
        pass


def prio_high(pids):
    n = 0
    for pid in pids:
        try:
            psutil.Process(pid).nice(psutil.HIGH_PRIORITY_CLASS)
            n += 1
        except (psutil.Error, AttributeError):
            pass
    return n


def clean_temp():
    freed = 0
    for e in os.scandir(tempfile.gettempdir()):
        try:
            if e.is_dir(follow_symlinks=False):
                size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(e.path)
                           for f in fs if os.path.exists(os.path.join(r, f)))
                shutil.rmtree(e.path, ignore_errors=True)
                if os.path.exists(e.path):
                    continue
            else:
                size = e.stat().st_size
                os.remove(e.path)
            freed += size
        except OSError:
            continue
    return freed


def _powercfg(*args):
    return subprocess.run(["powercfg", *args], capture_output=True, text=True,
                          errors="ignore", creationflags=NOWIN)


def power_get():
    try:
        m = re.search(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", _powercfg("/getactivescheme").stdout)
        return m.group(0) if m else None
    except Exception:
        return None


def power_set(scheme):
    try:
        return _powercfg("/setactive", scheme).returncode == 0
    except Exception:
        return False
