# -*- coding: utf-8 -*-
"""APK Builder для игр на Panda3D. Python 3.8, только стандартная библиотека.

Выбираешь папку игры -> программа готовит setup-файл, ставит Panda3D 1.11 (с поддержкой Android)
и запускает сборку APK. Все файлы из assets (видео, музыка, модели, шрифты) попадают в APK.
"""
import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

DEFAULT_PLATFORM = "android_21_arm64_v8a"
DEV_INDEX = "https://archive.panda3d.org/simple/dev"

TEMPLATE = '''# Создано APK Builder. Можно править руками.
from setuptools import setup

setup(
    name="{name}",
    version="1.0",
    options={{
        "build_apps": {{
            "include_patterns": {patterns},
            "exclude_patterns": ["build/**/*", "dist/**/*", "**/*.bat", "**/__pycache__/**/*"],
            "gui_apps": {{"{name}": "{entry}"}},
            "plugins": {plugins},
            "platforms": ["{platform}"],
            "log_filename": "$USER_APPDATA/{name}/output.log",
            "log_append": False,
        }}
    }},
)
'''


def find_dirs(game):
    """Все папки с ресурсами рядом с игрой (assets, models, sounds и т.д.)."""
    skip = {"build", "dist", "__pycache__", "tools", ".git", "venv", ".venv"}
    out = []
    for n in sorted(os.listdir(game)):
        if os.path.isdir(os.path.join(game, n)) and n not in skip and not n.startswith("."):
            out.append(n)
    return out


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("APK Builder для Panda3D")
        self.geometry("760x560")
        self.q = queue.Queue()
        self.proc = None
        self.vars = {
            "game": tk.StringVar(value=os.path.dirname(os.path.abspath(__file__))),
            "entry": tk.StringVar(value="main.py"),
            "platform": tk.StringVar(value=DEFAULT_PLATFORM),
            "sdk": tk.StringVar(value=os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or ""),
            "jdk": tk.StringVar(value=os.environ.get("JAVA_HOME") or ""),
            "install": tk.BooleanVar(value=True),
            "own_setup": tk.BooleanVar(value=False),
        }
        f = ttk.Frame(self, padding=8)
        f.pack(fill="x")
        self.row(f, 0, "Папка игры:", "game", browse=True)
        self.row(f, 1, "Главный файл:", "entry")
        self.row(f, 2, "Платформа Android:", "platform")
        self.row(f, 3, "Android SDK:", "sdk", browse=True)
        self.row(f, 4, "JDK (JAVA_HOME):", "jdk", browse=True)
        ttk.Checkbutton(f, text="Поставить/обновить Panda3D 1.11 (нужен интернет)", variable=self.vars["install"]).grid(row=5, column=1, sticky="w")
        ttk.Checkbutton(f, text="Использовать мой setup.py (а не создавать новый)", variable=self.vars["own_setup"]).grid(row=6, column=1, sticky="w")
        f.columnconfigure(1, weight=1)
        bf = ttk.Frame(self, padding=(8, 0))
        bf.pack(fill="x")
        self.btn = ttk.Button(bf, text="Собрать APK", command=self.start)
        self.btn.pack(side="left")
        ttk.Button(bf, text="Проверить окружение", command=self.check).pack(side="left", padx=6)
        ttk.Button(bf, text="Открыть папку dist", command=self.open_dist).pack(side="left")
        self.log = scrolledtext.ScrolledText(self, state="disabled", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, padx=8, pady=8)
        self.after(100, self.pump)

    def row(self, f, r, label, key, browse=False):
        ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", pady=2)
        ttk.Entry(f, textvariable=self.vars[key]).grid(row=r, column=1, sticky="ew", padx=4)
        if browse:
            ttk.Button(f, text="...", width=3, command=lambda: self.pick(key)).grid(row=r, column=2)

    def pick(self, key):
        d = filedialog.askdirectory(initialdir=self.vars[key].get() or None)
        if d:
            self.vars[key].set(d)

    def say(self, text):
        self.q.put(text)

    def pump(self):
        try:
            while True:
                t = self.q.get_nowait()
                self.log.configure(state="normal")
                self.log.insert("end", t if t.endswith("\n") else t + "\n")
                self.log.see("end")
                self.log.configure(state="disabled")
        except queue.Empty:
            pass
        self.after(100, self.pump)

    def env(self):
        e = dict(os.environ)
        sdk, jdk = self.vars["sdk"].get().strip(), self.vars["jdk"].get().strip()
        if sdk:
            e["ANDROID_HOME"] = sdk
            e["ANDROID_SDK_ROOT"] = sdk
        if jdk:
            e["JAVA_HOME"] = jdk
            e["PATH"] = os.path.join(jdk, "bin") + os.pathsep + e.get("PATH", "")
        return e

    def check(self):
        self.say("--- Проверка окружения ---")
        self.say("Python: %s (%s-бит)" % (sys.version.split()[0], "64" if sys.maxsize > 2 ** 32 else "32"))
        e = self.env()
        keytool = shutil.which("keytool", path=e["PATH"])
        self.say("JDK keytool: %s" % (keytool or "НЕ НАЙДЕН - поставь JDK 11+ и укажи JAVA_HOME"))
        sdk = self.vars["sdk"].get().strip()
        self.say("Android SDK: %s" % (sdk if sdk and os.path.isdir(sdk) else "НЕ НАЙДЕН - укажи папку SDK"))
        if sdk and os.path.isdir(os.path.join(sdk, "build-tools")):
            self.say("build-tools: " + ", ".join(sorted(os.listdir(os.path.join(sdk, "build-tools")))))
        try:
            import panda3d.core as c
            self.say("Panda3D: %s" % c.PandaSystem.get_version_string())
        except Exception:
            self.say("Panda3D: не установлен (поставится при сборке)")
        if sys.maxsize <= 2 ** 32:
            self.say("ВНИМАНИЕ: 32-битная система. JDK и Android SDK скорее всего не заработают - собирай на 64-битном ПК.")

    def open_dist(self):
        d = os.path.join(self.vars["game"].get(), "dist")
        if os.path.isdir(d):
            os.startfile(d) if hasattr(os, "startfile") else subprocess.Popen(["xdg-open", d])
        else:
            messagebox.showinfo("APK Builder", "Папки dist ещё нет.")

    def start(self):
        game = self.vars["game"].get().strip()
        if not os.path.isdir(game):
            return messagebox.showerror("APK Builder", "Выбери папку игры.")
        entry = self.vars["entry"].get().strip()
        if not self.vars["own_setup"].get() and not os.path.isfile(os.path.join(game, entry)):
            return messagebox.showerror("APK Builder", "Не найден главный файл: " + entry)
        self.btn.configure(state="disabled")
        threading.Thread(target=self.build, args=(game, entry), daemon=True).start()

    def run(self, cmd, cwd):
        self.say("> " + " ".join(cmd))
        p = subprocess.Popen(cmd, cwd=cwd, env=self.env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             universal_newlines=True, errors="replace")
        for line in p.stdout:
            self.say(line.rstrip())
        return p.wait()

    def build(self, game, entry):
        try:
            if self.vars["install"].get():
                self.say("=== 1/3 Установка Panda3D 1.11 ===")
                rc = self.run([sys.executable, "-m", "pip", "install", "--upgrade", "--pre", "--extra-index-url",
                               DEV_INDEX, "panda3d", "setuptools"], game)
                if rc:
                    self.say("Ошибка pip (код %d). Для Python 3.8 нужна сборка Panda3D под него и интернет." % rc)
                    return
            if self.vars["own_setup"].get():
                setup = "setup.py"
            else:
                self.say("=== 2/3 Создаю setup_android.py ===")
                name = "".join(ch for ch in os.path.basename(game.rstrip("\\/")) if ch.isalnum()) or "Game"
                pats = ["%s/**/*" % d for d in find_dirs(game)] or ["assets/**/*"]
                plugins = ["pandagles2", "p3openal_audio", "p3ffmpeg"]
                setup = "setup_android.py"
                with open(os.path.join(game, setup), "w", encoding="utf-8") as fh:
                    fh.write(TEMPLATE.format(name=name, entry=entry, patterns=pats, plugins=plugins,
                                             platform=self.vars["platform"].get().strip()))
                self.say("Папки с ресурсами: " + ", ".join(pats))
            self.say("=== 3/3 Сборка APK (долго, жди) ===")
            rc = self.run([sys.executable, setup, "bdist_apps"], game)
            if rc:
                self.say("СБОРКА НЕ УДАЛАСЬ (код %d). Прочитай ошибку выше." % rc)
            else:
                self.say("ГОТОВО. Ищи .apk в папке dist.")
        except Exception as ex:
            self.say("Ошибка: %r" % (ex,))
        finally:
            self.after(0, lambda: self.btn.configure(state="normal"))


if __name__ == "__main__":
    App().mainloop()
