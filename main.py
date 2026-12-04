import faulthandler
import gc
import math
import os
import random
import subprocess
import sys
import traceback

IS_ANDROID = sys.platform == "android" or "ANDROID_ARGUMENT" in os.environ
SAFE = "--safe" in sys.argv or bool(os.environ.get("SUNSET_SAFE"))

if IS_ANDROID:
    def _android_excepthook(exc_type, exc_value, exc_tb):
        for p in ("/sdcard/Download/sunset_crash.txt", os.path.expanduser("~/sunset_crash.txt")):
            try:
                with open(p, "w", encoding="utf-8") as f:
                    traceback.print_exception(exc_type, exc_value, exc_tb, file=f)
                break
            except Exception:
                pass
    sys.excepthook = _android_excepthook

from direct.gui.OnscreenText import OnscreenText
from direct.showbase.ShowBase import ShowBase
from panda3d.core import (AntialiasAttrib, CardMaker, ClockObject, LineSegs, Point3, TextNode, TransparencyAttrib,
                          WindowProperties, loadPrcFileData)

import cheats
import quality
import save as savemod
from city import City
from controls import Controls
from fx import PostFX
from geom import solid_box
from hud import FullMap, Hud
from intro import Intro, find_intro
from menu import MainMenu, PauseMenu, load_font
from missions import MissionManager, MISSIONS
from peds import PedManager
from phone import Phone
from props import Props, signal_states
from shops import SHOP_DEFS, ShopManager, ShopMenu
from sky import Sky
from traffic import Net, TrafficManager, angle_diff
from util import resource_path
from vehicles import KINDS
from wanted import Wanted
from weapons import Arsenal, ORDER, WEAPONS, ray_sphere

_s0 = savemod.load_settings()
if IS_ANDROID:
    _prc = "load-display pandagles2\naux-display pandagles\ntextures-power-2 none\n"
else:
    _prc = "window-title Sunset Coast\nwin-size 1280 720\nsync-video 1\ntextures-power-2 none\nffmpeg-thread-count 4\n"
    if not SAFE and _s0.get("gfx") in ("medium", "high", "ultra"):
        _prc += "framebuffer-multisample 1\nmultisamples %d\n" % (2 if _s0["gfx"] == "medium" else 4)
loadPrcFileData("", _prc)

WALK_SPEED = 5.0
RUN_SPEED = 9.0
TURN_SPEED = 720.0
PLAYER_RADIUS = 0.4
AUTOSAVE_EVERY = 60.0
NIGHT_START, NIGHT_END = 19.0, 5.5


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Game(ShowBase):
    def __init__(self):
        super().__init__()
        self.disableMouse()
        self.camLens.setFov(70)
        self.camLens.setNearFar(0.15, 700.0)

        self.state = "boot"
        self.slot = -1
        self.data = None
        self.world_ready = False
        self.rng = random.Random()
        self.settings = savemod.load_settings()
        if IS_ANDROID:
            self.settings["controls"] = "touch"
        self.font = load_font(self)
        self.controls = None
        self.hud = None
        self.autosave_t = 0.0
        self.sig_t = 0.0
        self.last_night = None
        self.no_npc = False
        self.player_vehicle = None
        self.health, self.armor = 100.0, 0.0
        self.px, self.py, self.pz, self.vz = 30.0, 30.0, 0.0, 0.0
        self.pyaw = 0.0
        self.cam_yaw, self.cam_pitch = 0.0, -12.0
        self.view = self.settings.get("camera_view", "third")
        self.look_idle = 0.0
        self.cam_pos = (0.0, 0.0, 2.0)
        self.god = False
        self.down_kind = None
        self.down_t = 0.0
        self.busted_acc = 0.0
        self.cop_fire_t = 0.0
        self.mouse_captured = False

        self.on_exit_called = False
        self.exitFunc = self.on_exit
        self.accept("escape", self.on_escape)

        self.apply_audio_settings()
        if self.settings.get("fullscreen") and not IS_ANDROID:
            self.set_fullscreen(True)

        self.main_menu = MainMenu(self, self.font, self.settings, self.start_game, self.quit_game)
        self.pause_menu = PauseMenu(self, self.font, self.settings, self.resume, self.save_manual, self.to_main_menu)
        self.build_fade()
        self.taskMgr.add(self.update, "update")
        self.taskMgr.add(self.fade_task, "fade")
        self.cam.node().setActive(False)

        intro_path = None if SAFE else find_intro()
        if intro_path:
            try:
                self.state = "intro"
                hint_txt = "НАЖМИТЕ - ПРОПУСТИТЬ" if IS_ANDROID else "ПРОБЕЛ - ПРОПУСТИТЬ"
                self.intro = Intro(self, intro_path, self.show_menu, hint=hint_txt)
            except Exception:
                self.show_menu()
        else:
            self.show_menu()

    def build_fade(self):
        cm = CardMaker("fade")
        cm.setFrameFullscreenQuad()
        self.fade = self.render2d.attachNewNode(cm.generate())
        self.fade.setTransparency(TransparencyAttrib.MAlpha)
        self.fade.setColor(0, 0, 0, 0)
        self.fade.hide()
        self.fade_alpha = self.fade_target = 0.0
        self.fade_speed = 1.0
        self.fade_done = None
        self.loading = OnscreenText(text="", parent=self.render2d, pos=(0, -0.05), scale=0.08, fg=(1, 1, 1, 1),
                                    align=TextNode.ACenter, font=self.font, mayChange=True)
        self.loading.hide()

    def fade_to(self, target, duration, done=None):
        self.fade_target = target
        self.fade_speed = 1.0 / max(0.05, duration)
        self.fade_done = done
        self.fade.show()

    def fade_task(self, task):
        dt = min(ClockObject.getGlobalClock().getDt(), 0.1)
        if self.fade_alpha != self.fade_target:
            step = dt * self.fade_speed
            self.fade_alpha += max(-step, min(step, self.fade_target - self.fade_alpha))
            self.fade.setColor(0, 0, 0, self.fade_alpha)
            if self.fade_alpha == self.fade_target:
                if self.fade_alpha <= 0.0:
                    self.fade.hide()
                done, self.fade_done = self.fade_done, None
                if done:
                    done()
        return task.cont

    def show_loading(self, text):
        self.fade_alpha = self.fade_target = 1.0
        self.fade.setColor(0, 0, 0, 1)
        self.fade.show()
        self.loading.setText(text)
        self.loading.show()
        self.graphicsEngine.renderFrame()
        self.graphicsEngine.renderFrame()

    def capture_mouse(self, on):
        if IS_ANDROID:
            return
        on = bool(on) and self.settings["controls"] == "pc"
        props = WindowProperties()
        props.setCursorHidden(on)
        props.setMouseMode(WindowProperties.M_confined if on else WindowProperties.M_absolute)
        self.win.requestProperties(props)
        self.mouse_captured = on
        if self.controls is not None:
            self.controls.mouse_captured = on
        if on:
            self.win.movePointer(0, self.win.getXSize() // 2, self.win.getYSize() // 2)

    def set_fullscreen(self, on):
        if IS_ANDROID:
            return
        props = WindowProperties()
        if on:
            props.setFullscreen(True)
            props.setSize(self.pipe.getDisplayWidth(), self.pipe.getDisplayHeight())
        else:
            props.setFullscreen(False)
            props.setSize(1280, 720)
        self.win.requestProperties(props)

    def apply_audio_settings(self):
        for m in self.sfxManagerList:
            m.setVolume(self.settings["sfx_vol"])

    def apply_view_settings(self):
        self.camLens.setFov(self.settings["fov"])

    def apply_graphics(self):
        q = quality.preset(self.settings["gfx"])
        self.camLens.setNearFar(0.15, q["far"])
        self.apply_view_settings()
        if not self.world_ready:
            return
        self.sky.set_shadow_size(0 if SAFE or IS_ANDROID else q["shadow"])
        self.sky.fog.setExpDensity(q["fog"])
        self.traffic.target_npc = 0 if self.no_npc else q["traffic"]
        self.peds.set_count(0 if self.no_npc else q["peds"])
        if self.state in ("playing", "paused", "overlay") and not SAFE and not IS_ANDROID:
            self.fx.apply(q["bloom"], q["ao"])

    def restart_with_controls(self, new):
        self.settings["controls"] = new
        savemod.save_settings(self.settings)
        if self.state in ("playing", "paused", "overlay"):
            self.save_now()
        if IS_ANDROID:
            return
        self.on_exit_called = True
        cmd = [sys.executable] + (sys.argv[1:] if getattr(sys, "frozen", False) or sys.argv[0].lower().endswith(".exe") else sys.argv)
        try:
            subprocess.Popen(cmd)
        except Exception as e:
            print("Не удалось перезапустить автоматически, запусти игру заново:", e)
        self.userExit()

    # ==================================================================== сборка мира (один раз)
    def ensure_world(self):
        if self.world_ready:
            return
        q = quality.preset(self.settings["gfx"])
        steps = [
            ("ЗАГРУЗКА: ГОРОД...", self._w_city),
            ("ЗАГРУЗКА: НЕБО И СВЕТ...", self._w_sky),
            ("ЗАГРУЗКА: УЛИЦЫ...", self._w_props),
            ("ЗАГРУЗКА: ТРАНСПОРТ И ЛЮДИ...", self._w_traffic),
            ("ЗАГРУЗКА: ИНТЕРФЕЙС...", self._w_ui),
        ]
        for text, fn in steps:
            self.show_loading(text)
            fn()
        self.world_ready = True
        self.apply_graphics()
        try:
            self.render.setShaderAuto()
            self.render.setAntialias(AntialiasAttrib.MAuto)
            self.render.prepareScene(self.win.getGsg())     # прогрев: текстуры и шейдеры загружаются заранее
        except Exception as e:
            print("Прогрев сцены:", e)
        self.loading.hide()

    def _w_city(self):
        self.city = City(self, radius=4)
        self.net = Net(self.city.R)

    def _w_sky(self):
        q = quality.preset(self.settings["gfx"])
        self.sky = Sky(self, start_hour=9.5, shadow_size=0 if SAFE else q["shadow"])
        self.sky.fog.setExpDensity(q["fog"])

    def _w_props(self):
        self.props = Props(self, self.city)
        self.shopspManager(self)
        self.player = self.render.attachNewNode("player")
        solid_box(self.player, (0.22, 0.22, 0.85), (-0.14, 0, 0), (0.15, 0.17, 0.22, 1))
        solid_box(self.player, (0.22, 0.22, 0.85), (0.14, 0, 0), (0.15, 0.17, 0.22, 1))
        solid_box(self.player, (0.55, 0.30, 0.65), (0, 0, 0.85), (0.95, 0.35, 0.62, 1))
        solid_box(self.player, (0.13, 0.13, 0.60), (-0.3, 0.88), (0.80, 0.28, 0.52, 1))
        solid_box(self.player, (0.13, 0.13, 0.60), (0.34, 0, 0.88), (0.80, 0.28, 0.52, 1))
        solid_box(self.player, (0.24, 0.24, 0.26), (0, 0, 1.50), (0.80, 0.62, 0.50, 1))
        self.player.flattenStrong()
        self.camera.reparentTo(self.render)

    def _w_traffic(self):
        self.traffic = TrafficManager(self, self.city, self.net)
        self.peds = PedManager(self, self.city)

    def _w_ui(self):
        self.hud = Hud(self, self.font, self.city)
        self.full_map = FullMap(self, self.font, self.hud, self.close_overlay)
        self.phone = Phone(self, self.font, self.close_overlay)
        self.shop_menu = ShopMenu(self, self.font, self.close_overlay)
        self.controls = Controls(self, self.settings["controls"])
        self.fx = PostFX(self)
        self.arsenal = Arsenal()
        self.wanted = Wanted()
        self.missions = MissionManager(self)

    # ==================================================================== состояния
    def show_menu(self):
        self.state = "menu"
        self.cam.node().setActive(False)
        self.capture_mouse(False)
        if self.world_ready:
            self.hud.hide()
            self.controls.enabled = False
            self.controls.set_visible(False)
            self.fx.suspend()
        self.loading.hide()
        self.main_menu.show()
        self.fade_to(0.0, 0.8)

    def start_game(self, slot, data, is_new=False):
        if is_new:
            self.fade_to(1.0, 0.8, lambda: self._play_opening(slot, data))
        else:
            self.fade_to(1.0, 0.8, lambda: self._enter_game(slot, data))

    def _play_opening(self, slot, data):
        self.main_menu.hide()
        self.state = "loading"
        try:
            self.ensure_world()
        except Exception:
            self.crash_to_log()
            return
        path = None if SAFE else resource_path("assets/opening.mp4")
        if not path:
            self._enter_game(slot, data)
            return
        self.state = "cutscene"
        self.fade_to(0.0, 0.5)
        self.opening = Intro(self, path, lambda: self._after_opening(slot, data), hint="ПРОБЕЛ - ПРОПУСТИТЬ ВИДЕО")

    def _after_opening(self, slot, data):
        self.opening = None
        self.fade_alpha = self.fade_target = 1.0
        self.fade.setColor(0, 0, 0, 1)
        self.fade.show()
        self._enter_game(slot, data)

    def _enter_game(self, slot, data):
        self.state = "loading"
        try:
            self.ensure_world()
        except Exception:
            self.crash_to_log()
            return
        self.slot, self.data = slot, data
        self.main_menu.hide()
        self.apply_data(data)
        self.apply_graphics()
        self.cam.node().setActive(True)
        self.hud.show()
        self.controls.reset()
        self.controls.enabled = True
        self.controls.set_visible(self.settings["controls"] == "touch")
        self.capture_mouse(True)
        self.autosave_t = 0.0
        self.last_night = None
        self.state = "playing"
        self.fade_to(0.0, 0.8)
        gc.collect()

    def apply_data(self, d):
        self.traffic.clear()
        self.traffic.spawn_parked(14, avoid=self.city.spawn)
        for _ in range(8):
            self.traffic.spawn_npc(None)
        x, y, z = d["position"]
        if self.city.collides(x, y, PLAYER_RADIUS):
            x, y, z = self.city.spawn
        self.px, self.py, self.pz, self.vz = x, y, 0.0, 0.0
        self.player_vehicle = None
        self.cam_yaw, self.cam_pitch = d["yaw"], -12.0
        self.pyaw = d["yaw"]
        self.health = float(d.get("health", 100.0))
        if self.health <= 0:
            self.health = 100.0
        self.armor = float(d.get("armor", 0.0))
        self.arsenal.load(d.get("weapons"))
        self.wanted.clear()
        self.sky.set_hour(d["time_of_day"])
        self.missions.reset()
        self.player.show()
        self.player.setPosHpr(self.px, self.py, 0, self.pyaw, 0, 0)
        self.down_kind = None
        self.busted_acc = 0.0
        self.view = self.settings.get("camera_view", "third")

    def on_escape(self):
        if self.state == "playing":
            self.pause()
        elif self.state == "paused":
            if not self.pause_menu.back():
                self.resume()

    def pause(self):
        self.state = "paused"
        self.controls.enabled = False
        self.capture_mouse(False)
        self.controls.set_visible(False)
        self.pause_menu.show()

    def resume(self):
        self.pause_menu.hide()
        self.controls.reset()
        self.controls.enabled = True
        self.controls.set_visible(self.settings["controls"] == "touch")
        self.capture_mouse(True)
        self.apply_view_settings()
        self.state = "playing"

    def to_main_menu(self):
        self.save_now()
        self.pause_menu.hide()
        self.fade_to(1.0, 0.5, self.show_menu)

    def quit_game(self):
        savemod.save_settings(self.settings)
        self.userExit()

    def on_exit(self):
        if self.on_exit_called:
            return
        self.on_exit_called = True
        if self.world_ready and self.state in ("playing", "paused", "overlay"):
            self.save_now()

    def crash_to_log(self):
        text = traceback.format_exc()
        print(text)
        write_crash_log(text)
        self.loading.setText("ОШИБКА. Лог: crash_log.txt")
        self.loading.show()

    # ---- оверлеи: телефон, карта, магазин ----
    def enter_overlay(self):
        self.state = "overlay"
        self.controls.enabled = False
        self.controls.set_visible(False)
        self.capture_mouse(False)

    def close_overlay(self):
        if self.state != "overlay":
            return
        self.state = "playing"
        self.controls.reset()
        self.controls.enabled = True
        self.controls.set_visible(self.settings["controls"] == "touch")
        self.capture_mouse(True)

    def open_phone(self):
        self.enter_overlay()
        self.phone.open()

    def show_map(self):
        self.enter_overlay()
        self.full_map.open(self.px, self.py, self.blip_list())

    def open_shop(self, key):
        self.enter_overlay()
        self.shop_menu.open(key)

    # ==================================================================== сохранение
    def collect_data(self):
        d = self.data
        d["position"] = [round(self.px, 2), round(self.py, 2), 0.0]
        d["yaw"] = round(self.cam_yaw, 1)
        d["time_of_day"] = round(self.sky.hour, 3)
        d["health"] = round(self.health, 1)
        d["armor"] = round(self.armor, 1)
        d["weapons"] = self.arsenal.dump()
        d["wanted"] = self.wanted.level
        return d

    def save_now(self, toast=False):
        if self.data is None or self.slot < 0 or not self.world_ready:
            return False
        ok = savemod.save(self.slot, self.collect_data())
        if ok and toast:
            self.toast("СОХРАНЕНО")
        return ok

    def save_manual(self):
        self.save_now()

    # ==================================================================== помощники для подсистем
    def player_xy(self):
        return self.px, self.py

    def toast(self, text):
        if self.hud is not None:
            self.hud.notify(text)

    def subtitle(self, text, secs=3.0):
        if self.hud is not None:
            self.hud.say(text, secs)

    def add_money(self, n):
        self.data["money"] += int(n)

    def spend(self, n):
        if self.data["money"] < n:
            return False
        self.data["money"] -= int(n)
        return True

    def sms(self, sender, text):
        sms = self.data.setdefault("sms", [])
        sms.append([sender, text])
        del sms[:-40]
        self.toast("Новое СМС от: %s" % sender)

    def give_weapon(self, name, ammo):
        self.arsenal.give(name, ammo)
        if self.arsenal.current == "fist":
            self.arsenal.current = name
        self.toast("ПОЛУЧЕНО: %s" % WEAPONS[name]["label"].upper())

    def spawn_bought_car(self, kind, shop_key):
        x, y = SHOP_DEFS[shop_key]["pos"]
        cx, cy = 30.0 + 60.0 * round((x - 30.0) / 60.0), 30.0 + 60.0 * round((y - 30.0) / 60.0)
        sx, sy = (1 if x > cx else -1), (1 if y > cy else -1)
        self.traffic.add(kind, cx + sx * 5.4, cy + sy * 22.0, 0.0 if sy > 0 else 180.0, "none")

    def spawn_car_near(self, kind):
        fx, fy = -math.sin(math.radians(self.cam_yaw)), math.cos(math.radians(self.cam_yaw))
        for dist in (6.0, 9.0, 12.0, 3.0):
            x, y = self.px + fx * dist, self.py + fy * dist
            v = self.traffic.add(kind, x, y, self.cam_yaw, "none")
            if v.hits_city(self.city):
                self.traffic.remove(v)
                continue
            return v
        return self.traffic.add(kind, self.px, self.py, self.cam_yaw, "none")

    def apply_cheat(self, action):
        if action == "fastest_car":
            self.spawn_car_near("super")
        elif action in ("car_sports", "car_truck", "car_police", "car_sedan"):
            self.spawn_car_near(action[4:])
        elif action == "money":
            self.add_money(100000)
        elif action == "rich":
            self.add_money(1000000)
        elif action == "heal":
            self.health, self.armor = 100.0, 100.0
        elif action == "weapons":
            for name in ORDER[1:]:
                self.arsenal.give(name, 300)
            if self.arsenal.current == "fist":
                self.arsenal.current = "pistol"
        elif action == "clear_wanted":
            self.wanted.clear()
        elif action == "wanted_up":
            self.wanted.set_level(self.wanted.level + 2)
        elif action in ("day", "night", "sunset"):
            self.sky.set_hour({"day": 12.0, "night": 23.0, "sunset": 18.2}[action])
        elif action == "god":
            self.god = not self.god
            self.toast("БЕССМЕРТИЕ: " + ("ВКЛ" if self.god else "ВЫКЛ"))
        elif action == "infinite_ammo":
            self.arsenal.infinite = not self.arsenal.infinite
        elif action == "no_wanted":
            self.wanted.disabled = not self.wanted.disabled
        elif action == "no_traffic":
            self.no_npc = not self.no_npc
            self.apply_graphics()
        elif action == "complete":
            self.data["completed_missions"] = [m["id"] for m in MISSIONS]
            self.data["game_complete"] = True
            self.missions.reset()

    # ==================================================================== урон и последствия
    def hurt(self, amount):
        if self.god or self.down_kind or amount <= 0:
            return
        if self.armor > 0:
            absorbed = min(self.armor, amount * 0.7)
            self.armor -= absorbed
            amount -= absorbed
        self.health -= amount
        if self.health <= 0:
            self.health = 0.0
            self.begin_down("wasted")

    def begin_down(self, kind):
        self.down_kind = kind
        self.down_t = 2.8
        self.hud.big.setText("ВЫ ПОГИБЛИ" if kind == "wasted" else "ВАС ЗАДЕРЖАЛИ")
        self.hud.big.setFg((0.9, 0.1, 0.15, 1) if kind == "wasted" else (0.3, 0.5, 1.0, 1))
        self.missions.fail("вы погибли" if kind == "wasted" else "вас задержали")
        if self.player_vehicle is not None:
            self.exit_vehicle(force=True)

    def respawn(self):
        kind = self.down_kind
        self.down_kind = None
        self.hud.big.setText("")
        if kind == "wasted":
            self.add_money(-min(self.data["money"], 200))
        else:
            self.add_money(-min(self.data["money"], self.data["money"] // 10))
            self.arsenal.clear()
        self.health, self.armor = 100.0, 0.0
        self.wanted.clear()
        x, y, _ = self.city.spawn
        self.px, self.py, self.pz = x, y, 0.0
        self.busted_acc = 0.0
        self.fade_alpha = self.fade_target = 1.0
        self.fade.setColor(0, 0, 0, 1)
        self.fade.show()
        self.fade_to(0.0, 1.0)

    # ==================================================================== главный цикл
    def update(self, task):
        dt = min(ClockObject.getGlobalClock().getDt(), 0.05)
        if self.hud is not None:
            self.hud.tick(dt)
        if self.state != "playing":
            return task.cont
        try:
            self.update_playing(dt)
        except Exception:
            text = traceback.format_exc()
            print(text)
            write_crash_log(text)
            raise
        return task.cont

    def update_playing(self, dt):
        inp = self.controls.poll()
        sens = self.settings["sens"]
        if not self.down_kind:
            self.cam_yaw -= inp.look_x * sens
            lim = 80.0 if self.view == "first" else 45.0
            self.cam_pitch = clamp(self.cam_pitch - inp.look_y * sens, -80.0 if self.view == "first" else -60.0, lim)
            if abs(inp.look_x) + abs(inp.look_y) > 0.5:
                self.look_idle = 0.0
            else:
                self.look_idle += dt
            if inp.view:
                self.view = "first" if self.view == "third" else "third"
                self.settings["camera_view"] = self.view
            if inp.phone:
                self.open_phone()
                return
            if inp.map:
                self.show_map()
                return
            if inp.quick_save:
                self.save_now(toast=True)
            if inp.weapon_slot is not None:
                self.arsenal.select_slot(inp.weapon_slot)
            if inp.weapon_delta:
                self.arsenal.switch(inp.weapon_delta)
            if inp.act and self.on_act():
                return
            if self.player_vehicle is not None:
                self.update_driving(dt, inp)
            else:
                self.update_foot(dt, inp)
            self.arsenal.tick(dt)
            if inp.shoot:
                self.try_fire()
        else:
            self.down_t -= dt
            if self.down_t <= 0:
                self.respawn()

        self.sim(dt)
        self.update_camera(dt)
        self.update_hud(dt)

    # ---- действие F ----
    def on_act(self):
        if self.player_vehicle is not None:
            self.exit_vehicle()
            return False
        shop = self.shops.near(self.px, self.py)
        if shop:
            self.open_shop(shop)
            return True
        v = self.traffic.nearest_free(self.px, self.py)
        if v is not None:
            if v.driver in ("npc", "police"):
                self.wanted.add(1.0)          # угон
            v.driver = "player"
            v.ai = None
            self.player_vehicle = v
            self.cam_yaw = v.h
            self.player.hide()
        return False

    def exit_vehicle(self, force=False):
        v = self.player_vehicle
        if v is None:
            return
        rx, ry = v.right()
        for side in (1.0, -1.0, 0.0):
            x, y = v.x + rx * 2.4 * side, v.y + ry * 2.4 * side
            if not self.city.collides(x, y, PLAYER_RADIUS) or side == 0.0:
                self.px, self.py = x, y
                break
        v.driver = "none"
        self.player_vehicle = None
        self.player.show()

    # ---- пешком ----
    def update_foot(self, dt, inp):
        h = math.radians(self.cam_yaw)
        fx, fy = -math.sin(h), math.cos(h)
        rx, ry = math.cos(h), math.sin(h)
        dx = fx * inp.my + rx * inp.mx
        dy = fy * inp.my + ry * inp.mx
        mag = math.hypot(dx, dy)
        if mag > 1.0:
            dx, dy, mag = dx / mag, dy / mag, 1.0
        if mag > 0.01:
            speed = RUN_SPEED if inp.sprint else WALK_SPEED
            lim = self.city.limit
            nx = clamp(self.px + dx * speed * dt, -lim, lim)
            if not self.city.collides(nx, self.py, PLAYER_RADIUS):
                self.px = nx
            ny = clamp(self.py + dy * speed * dt, -lim, lim)
            if not self.city.collides(self.px, ny, PLAYER_RADIUS):
                self.py = ny
            target = math.degrees(math.atan2(-dx, dy))
            diff = angle_diff(target, self.pyaw)
            turn = TURN_SPEED * dt
            self.pyaw += clamp(diff, -turn, turn)
        if inp.shoot or self.view == "first":
            self.pyaw = self.cam_yaw
        if inp.jump and self.pz <= 0.01:
            self.vz = 6.0
        self.vz -= 20.0 * dt
        self.pz = max(0.0, self.pz + self.vz * dt)
        if self.pz == 0.0 and self.vz < 0:
            self.vz = 0.0
        # не проходить сквозь машины
        for v in self.traffic.vehicles:
            ddx, ddy = self.px - v.x, self.py - v.y
            if abs(ddx) < 3.5 and abs(ddy) < 3.5:
                fx2, fy2 = v.forward()
                along = ddx * fx2 + ddy * fy2
                rx2, ry2 = v.right()
                side = ddx * rx2 + ddy * ry2
                hl, hw = v.spec["l"] / 2 + 0.3, v.spec["w"] / 2 + 0.3
                if abs(along) < hl and abs(side) < hw and self.pz < 1.0:
                    if hl - abs(along) < hw - abs(side):
                        s = 1.0 if along >= 0 else -1.0
                        self.px += fx2 * s * (hl - abs(along))
                        self.py += fy2 * s * (hl - abs(along))
                    else:
                        s = 1.0 if side >= 0 else -1.0
                        self.px += rx2 * s * (hw - abs(side))
                        self.py += ry2 * s * (hw - abs(side))
        self.player.setPosHpr(self.px, self.py, self.pz, self.pyaw, 0, 0)

    # ---- за рулём ----
    def update_driving(self, dt, inp):
        v = self.player_vehicle
        impact = v.drive(dt, inp.my, inp.mx, inp.jump_held, self.city)
        if impact > 7.0:
            self.hurt(impact * 0.25)
        if v.wrecked:
            self.hurt(60.0)
            self.exit_vehicle(force=True)
            return
        self.px, self.py = v.x, v.y
        if self.look_idle > 1.2 and abs(v.speed) > 3.0 and self.view == "third":
            self.cam_yaw += angle_diff(v.h if v.speed >= 0 else v.h + 180.0, self.cam_yaw) * min(1.0, dt * 2.5)

    # ---- стрельба ----
    def try_fire(self):
        a = self.arsenal
        if not a.can_fire():
            return
        a.consume()
        spec = a.spec
        cx, cy, cz = self.cam_pos
        yaw, pit = math.radians(self.cam_yaw), math.radians(self.cam_pitch)
        base = (-math.sin(yaw) * math.cos(pit), math.cos(yaw) * math.cos(pit), math.sin(pit))
        self.wanted.add(0.12)
        muzzle = (self.px, self.py, 1.4)
        for _ in range(max(1, spec["pellets"])):
            d = [base[0] + self.rng.uniform(-1, 1) * spec["spread"], base[1] + self.rng.uniform(-1, 1) * spec["spread"],
                 base[2] + self.rng.uniform(-1, 1) * spec["spread"]]
            n = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
            d = [c / n for c in d]
            kind, obj, t = self.ray_hit((cx, cy, cz), d, spec["range"])
            end = (cx + d[0] * t, cy + d[1] * t, cz + d[2] * t)
            self.tracer(muzzle, end)
            if kind == "ped":
                obj.kill()
                self.wanted.add(1.0)
            elif kind == "veh":
                obj.damage(spec["dmg"] * 1.2)
                if obj.driver == "police":
                    self.wanted.add(0.8)
                elif obj.driver == "npc":
                    self.wanted.add(0.4)

    def ray_hit(self, o, d, maxd):
        best, kind, obj = maxd, None, None
        tw = self.city.raycast(o[0], o[1], o[2], d[0], d[1], d[2], maxd)
        if tw is not None and tw < best:
            best, kind = tw, "wall"
        for p in self.peds.peds:
            if p.alive:
                t = ray_sphere(o[0], o[1], o[2], d[0], d[1], d[2], p.x, p.y, 0.9, 0.55)
                if t is not None and t < best:
                    best, kind, obj = t, "ped", p
        for v in self.traffic.vehicles:
            if v is self.player_vehicle or v.wrecked:
                continue
            t = ray_sphere(o[0], o[1], o[2], d[0], d[1], d[2], v.x, v.y, 0.9, 2.3)
            if t is not None and t < best:
                best, kind, obj = t, "veh", v
        return kind, obj, best

    def tracer(self, a, b):
        ls = LineSegs()
        ls.setThickness(2)
        ls.setColor(1.0, 0.9, 0.5, 1)
        ls.moveTo(*a)
        ls.drawTo(*b)
        np = self.render.attachNewNode(ls.create())
        np.setLightOff()
        self.taskMgr.doMethodLater(0.06, lambda t, n=np: n.removeNode(), "tracer")

    # ==================================================================== симуляция мира
    def sim(self, dt):
        self.sig_t += dt
        sx, sy = signal_states(self.sig_t)
        self.props.set_signals(sx, sy)
        v = self.player_vehicle
        foot = None if v is not None else (self.px, self.py)
        ctx = dict(player=(self.px, self.py), player_speed=(v.speed if v else 0.0), city=self.city,
                   signal=(lambda axis: sx if axis == "x" else sy), foot=foot)
        self.traffic.police_level = self.wanted.level
        self.traffic.update(dt, ctx)
        self.peds.update(dt, self.px, self.py)

        # брошенные машины катятся по инерции
        for c in self.traffic.vehicles:
            if c.driver == "none" and abs(c.speed) > 0.1 and not c.wrecked:
                c.speed *= max(0.0, 1.0 - 2.5 * dt)
                fx, fy = c.forward()
                nx, ny = c.x + fx * c.speed * dt, c.y + fy * c.speed * dt
                if not c.hits_city(self.city, nx, ny):
                    c.x, c.y = nx, ny
                    c.set_pose()
                else:
                    c.speed = 0.0

        # столкновения игрока-водителя
        if v is not None:
            killed = self.peds.hit_by_vehicle(v)
            if killed:
                self.wanted.add(1.0 * killed)
                self.toast("СБИТ ПРОХОЖИЙ")
            for o in self.traffic.vehicles:
                if o is v or o.wrecked:
                    continue
                ddx, ddy = v.x - o.x, v.y - o.y
                d = math.hypot(ddx, ddy)
                if d < 3.4 and d > 1e-3:
                    nx, ny = ddx / d, ddy / d
                    push = (3.4 - d) * 0.5
                    v.x += nx * push
                    v.y += ny * push
                    if not o.hits_city(self.city, o.x - nx * push, o.y - ny * push):
                        o.x -= nx * push
                        o.y -= ny * push
                        o.set_pose()
                    if abs(v.speed) > 5.0:
                        v.damage(abs(v.speed) * 0.5)
                        o.damage(abs(v.speed) * 0.8)
                        self.hurt(abs(v.speed) * 0.08)
                    v.speed *= 0.6
                    if o.ai is not None:
                        o.ai.hold = 1.2
                    if o.driver == "police":
                        self.wanted.add(0.1)
                    elif o.driver == "npc" and abs(v.speed) > 8.0:
                        self.wanted.add(0.05)
            v.set_pose()
        else:
            # машина сбивает пешехода-игрока
            for c in self.traffic.vehicles:
                if c.driver in ("npc", "police") and abs(c.speed) > 5.0 and (c.x - self.px) ** 2 + (c.y - self.py) ** 2 < 2.2 ** 2:
                    self.hurt(abs(c.speed) * 1.5)
                    c.speed *= 0.5
                    c.ai.hold = 0.8
                    break

        # полиция: стрельба и задержание
        lvl = self.wanted.level
        near_cops = False
        busted_near = False
        for c in self.traffic.vehicles:
            if c.driver != "police" or c.wrecked:
                continue
            d = math.hypot(c.x - self.px, c.y - self.py)
            if d < 70.0:
                near_cops = True
            if d < 6.5 and (v is None or abs(v.speed) < 5.0):
                busted_near = True
            if lvl >= 2 and d < 35.0 and self.cop_fire_t <= 0 and self.city.segment_clear(c.x, c.y, self.px, self.py):
                self.cop_fire_t = 0.7
                if self.rng.random() < 0.35:
                    self.hurt(self.rng.uniform(3, 7))
        self.cop_fire_t -= dt
        if lvl > 0 and busted_near and not self.down_kind:
            self.busted_acc += dt
            if self.busted_acc > 2.0:
                self.begin_down("busted")
        else:
            self.busted_acc = max(0.0, self.busted_acc - dt)
        self.wanted.update(dt, near_cops)

        self.missions.update(dt)

        night = self.sky.is_night
        self.sky.update(dt, Point3(self.px, self.py, 0.0))
        if night != self.last_night:
            self.last_night = night
            self.city.set_night(night)
            self.props.set_night(night)
            self.traffic.set_night(night)

        self.autosave_t += dt
        self.data["play_time"] += dt
        if self.autosave_t >= AUTOSAVE_EVERY:
            self.autosave_t = 0.0
            self.save_now()

    # ==================================================================== камера
    def update_camera(self, dt):
        v = self.player_vehicle
        yaw, pit = math.radians(self.cam_yaw), math.radians(self.cam_pitch)
        f = (-math.sin(yaw) * math.cos(pit), math.cos(yaw) * math.cos(pit), math.sin(pit))
        fov = self.settings["fov"]
        if v is not None:
            fov += min(14.0, abs(v.speed) * 0.25)
        self.camLens.setFov(fov)
        if self.view == "first":
            if v is not None:
                rx, ry = v.right()
                fx, fy = v.forward()
                pos = (v.x - rx * 0.45 + fx * 0.2, v.y - ry * 0.45 + fy * 0.2, 1.25)
            else:
                pos = (self.px, self.py, self.pz + 1.65)
            self.player.hide()
        else:
            height, dist = (2.3, 8.5) if v is not None else (1.7, 5.5)
            pivot = (self.px, self.py, self.pz + height)
            t = self.city.raycast(pivot[0], pivot[1], pivot[2], -f[0], -f[1], -f[2], dist + 0.5)
            d = dist if t is None else clamp(t - 0.5, 0.4, dist)
            pos = (pivot[0] - f[0] * d, pivot[1] - f[1] * d, max(0.35, pivot[2] - f[2] * d))
            if v is None:
                self.player.show()
        self.cam_pos = pos
        self.camera.setPos(*pos)
        self.camera.setHpr(self.cam_yaw, self.cam_pitch, 0)

    # ==================================================================== интерфейс
    def blip_list(self):
        out = []
        for (x, y, kind) in self.missions.markers():
            out.append((x, y, (1.0, 0.85, 0.1, 1) if kind == "start" else (1, 1, 1, 1)))
        for (x, y, col) in self.shops.blips():
            out.append((x, y, (col[0], col[1], col[2], 1)))
        for c in self.traffic.vehicles:
            if c.driver == "police" and not c.wrecked:
                blink = int(self.sig_t * 4) % 2 == 0
                out.append((c.x, c.y, (1.0, 0.1, 0.1, 1) if blink else (0.2, 0.4, 1.0, 1)))
        return out[:48]

    def update_hud(self, dt):
        h, d = self.hud, self.data
        h.update_radar(self.px, self.py, self.cam_yaw, self.blip_list())
        h.set_bars(self.health, self.armor)
        h.clock.setText(self.sky.clock_text())
        h.money.setText("$%d" % d["money"])
        h.set_stars(self.wanted.level)
        a = self.arsenal
        h.weapon.setText(a.spec["label"] if a.current == "fist" else "%s  %s" % (a.spec["label"], "∞" if a.infinite else a.ammo_left()))
        if a.current != "fist" and self.view == "first":
            h.cross.show()
        elif a.current != "fist":
            h.cross.show()
        else:
            h.cross.hide()
        v = self.player_vehicle
        if v is not None:
            h.speed.setText("%d км/ч" % int(abs(v.speed) * 3.6))
            h.speed.show()
        else:
            h.speed.hide()
        m = self.missions
        if self.settings["show_objective"] and m.objective:
            h.objective.setText(m.objective)
        else:
            h.objective.setText("")
        h.timer.setText("%d:%02d" % (int(m.timer) // 60, int(m.timer) % 60) if m.timer is not None else "")
        prompt = ""
        if v is None:
            shop = self.shops.near(self.px, self.py)
            if shop:
                prompt = "F - " + SHOP_DEFS[shop]["label"]
            elif self.traffic.nearest_free(self.px, self.py) is not None:
                prompt = "F - СЕСТЬ В МАШИНУ"
        h.prompt.setText(prompt)


def write_crash_log(text):
    try:
        path = os.path.join(savemod.data_dir(), "crash_log.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path
    except Exception:
        return None


def main():
    fh = None
    try:
        fh = open(os.path.join(savemod.data_dir(), "faulthandler_log.txt"), "w")
        faulthandler.enable(file=fh)
    except Exception:
        pass
    try:
        Game().run()
    except Exception:
        text = traceback.format_exc()
        print(text)
        path = write_crash_log(text)
        print("Лог ошибки сохранён:", path)
        print("Попробуй запустить с ключом --safe (python main.py --safe)")
        raise


if __name__ == "__main__":
    main()
