"""Главное меню, пауза, настройки и справка в стиле закатного Майами (Panda3D, без внешних GUI-библиотек)."""
import math
import os

from direct.gui.DirectGui import DGG, DirectButton
from direct.gui.OnscreenText import OnscreenText
from direct.showbase.DirectObject import DirectObject
from panda3d.core import CardMaker, Filename, TextNode, TransparencyAttrib

import quality
import save as savemod
from util import resource_path

PINK = (1.0, 0.33, 0.64, 1)
CYAN = (0.15, 0.92, 0.95, 1)
ORANGE = (1.0, 0.62, 0.25, 1)
DARK = (0.10, 0.02, 0.20, 1)
WHITE = (1, 1, 1, 1)


def load_font(game):
    """Шрифт с кириллицей: свой из assets/fonts, иначе системный."""
    cands = [
        resource_path("assets/fonts/DejaVuSans-BoldOblique.ttf"),
        "C:/Windows/Fonts/arialbi.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf",
    ]
    for p in cands:
        if p and os.path.isfile(p):
            font = game.loader.loadFont(Filename.fromOsSpecific(p).getFullpath())
            if font:
                font.setPixelsPerUnit(110)
                font.setPageSize(1024, 1024)
                return font
    return None


def _lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


HELP = {
    "pc": ("УПРАВЛЕНИЕ - КОМПЬЮТЕР", [
        "WASD - ходьба; в машине: газ, тормоз, руль",
        "Shift - бег     Пробел - прыжок / ручной тормоз",
        "F - сесть в машину / выйти / войти в магазин",
        "Мышь - камера      Левая кнопка - огонь",
        "1-4 или колесо мыши - смена оружия",
        "F5 - вид от первого / третьего лица",
        "P - телефон      M - карта      Esc - пауза",
        "F6 - быстрое сохранение",
    ]),
    "touch": ("УПРАВЛЕНИЕ - ТЕЛЕФОН", [
        "Левый джойстик - движение (в машине: газ и руль)",
        "Правая часть экрана - камера (проведи пальцем)",
        "Кнопки справа: прыжок, огонь, вход/выход, бег,",
        "вид камеры, телефон, карта, пауза.",
        "Вид камеры можно выбрать в настройках.",
        "Смена управления: Настройки > Управление",
        "(игра сохранится и перезапустится).",
    ]),
    "about": ("ОБ ИГРЕ", [
        "Ты в большом городе у океана. Бери машины, зарабатывай",
        "деньги, проходи 20 миссий. Начинаешь с кнопочным",
        "телефоном; пройди все миссии и купи смартфон.",
        "Преступления повышают розыск (до 5 звёзд). Копы",
        "гонятся за тобой, пока не оторвёшься.",
        "Магазины: оружие, аптека, автосалон, телефоны.",
        "Радар показывает миссии (жёлтые), цели (белые),",
        "магазины (цветные) и полицию (красные/синие).",
    ]),
    "tips": ("СОВЕТЫ", [
        "Миссии приходят в СМС. Метка на радаре - начало.",
        "Не врезайся в стены на скорости - машина ломается.",
        "Звёзды спадают, если спрятаться от полиции.",
        "Аптека восстанавливает здоровье и броню.",
        "Если тебя задержали или ты погиб - вернёшься к",
        "больнице, потеряв часть денег.",
        "Игра сохраняется автоматически раз в минуту.",
    ]),
}


class Item:
    """Пункт меню: розовая плашка выезжает слева при выборе."""

    H0, H1 = -0.055, 0.08

    def __init__(self, parent, text, z, width, command, adjust, scale, font):
        self.command = command
        self.adjust = adjust
        self.interactable = True
        self.fill = 0.0
        self._last = (-1.0, True)
        self.node = parent.attachNewNode("item")
        self.node.setZ(z)

        cm = CardMaker("bar")
        cm.setFrame(0, width, self.H0, self.H1)
        self.bar = self.node.attachNewNode(cm.generate())
        self.bar.setColor(PINK[0], PINK[1], PINK[2], 0.93)
        self.bar.setTransparency(TransparencyAttrib.MAlpha)
        self.bar.setSx(0.001)

        self.label = OnscreenText(
            text=text, parent=self.node, pos=(0.04, -0.012), scale=scale, fg=WHITE,
            shadow=(0, 0, 0, 0.55), align=TextNode.ALeft, font=font, mayChange=True)

        self.arrows, self.arrow_buttons = [], []
        self.button = DirectButton(
            parent=self.node, relief=None, frameSize=(0, width, self.H0, self.H1),
            command=self._click, pressEffect=0, rolloverSound=None, clickSound=None)
        if adjust:
            for sgn, ch, x in ((-1, "<", width - 0.30), (1, ">", width - 0.08)):
                self.arrows.append(OnscreenText(
                    text=ch, parent=self.node, pos=(x, -0.014), scale=0.07, fg=WHITE,
                    align=TextNode.ACenter, font=font, mayChange=True))
                self.arrow_buttons.append(DirectButton(
                    parent=self.node, relief=None, frameSize=(x - 0.06, x + 0.06, self.H0, self.H1),
                    command=self._adjust, extraArgs=[sgn], pressEffect=0,
                    rolloverSound=None, clickSound=None))

    def _click(self):
        if not self.interactable:
            return
        if self.adjust:
            self.adjust(1)
        elif self.command:
            self.command()

    def _adjust(self, d):
        if self.interactable and self.adjust:
            self.adjust(d)

    def activate(self):
        self._click()

    def set_text(self, text):
        self.label.setText(text)

    def update(self, dt, selected):
        target = 1.0 if (selected and self.interactable) else 0.0
        step = dt * 7.0
        self.fill += max(-step, min(step, target - self.fill))
        e = self.fill * self.fill * (3 - 2 * self.fill)
        self.bar.setSx(max(0.001, e))
        self.label.setPos(0.04 + 0.05 * e, -0.012)
        if abs(e - self._last[0]) > 0.002 or self.interactable != self._last[1]:
            self._last = (e, self.interactable)
            base = WHITE if self.interactable else (1, 1, 1, 0.28)
            col = _lerp(base, DARK, e)
            self.label.setFg(col)
            for a in self.arrows:
                a.setFg(col)

    def destroy(self):
        for b in [self.button] + self.arrow_buttons:
            b.destroy()
        for t in [self.label] + self.arrows:
            t.destroy()
        self.node.removeNode()


class Page:
    def __init__(self, root, spacing=0.15, start=0.12):
        self.root = root
        self.items = []
        self.index = 0
        self.texts = []
        self.spacing = spacing
        self.start = start


class MenuScreen(DirectObject):
    """Общая логика: страницы, выбор стрелками/мышью, Enter, Esc."""

    def __init__(self, game, font):
        super().__init__()
        self.game = game
        self.font = font
        self.active = False
        self.locked = False
        self.pages = {}
        self.current = None
        self.t = 0.0
        self.top_left = game.a2dTopLeft.attachNewNode("menu_top_left")
        self.left = game.a2dLeftCenter.attachNewNode("menu_left")
        self.left.setX(0.12)
        self.extra = []
        self.top_left.hide()
        self.left.hide()

    # ---- построение ----
    def add_page(self, name, spacing=0.15, start=0.12):
        page = Page(self.left.attachNewNode(name), spacing, start)
        page.root.hide()
        self.pages[name] = page
        return page

    def add_item(self, page, text, command, adjust=None, width=0.95, scale=0.052, z=None):
        if z is None:
            z = page.start - len(page.items) * page.spacing
        item = Item(page.root, text, z, width, command, adjust, scale, self.font)
        item.button.bind(DGG.WITHIN, self._hover, [page, item])
        page.items.append(item)
        return item

    def add_header(self, page, text):
        t = OnscreenText(
            text=text, parent=page.root, pos=(0.02, 0.30), scale=0.075, fg=CYAN,
            shadow=(0, 0, 0, 0.6), align=TextNode.ALeft, font=self.font)
        page.texts.append(t)

    def add_note(self, page, text, z=0.225, scale=0.04, fg=ORANGE):
        t = OnscreenText(
            text=text, parent=page.root, pos=(0.02, z), scale=scale, fg=fg,
            shadow=(0, 0, 0, 0.6), align=TextNode.ALeft, font=self.font)
        page.texts.append(t)

    def add_lines(self, page, lines, z0=0.18, dz=-0.075, scale=0.038):
        for i, line in enumerate(lines):
            self.add_note(page, line, z=z0 + i * dz, scale=scale, fg=WHITE)

    def clear_page(self, page):
        for it in page.items:
            it.destroy()
        for t in page.texts:
            t.destroy()
        page.items, page.texts, page.index = [], [], 0

    def _hover(self, page, item, event=None):
        if self.locked or page is not self.current or not item.interactable:
            return
        page.index = page.items.index(item)

    # ---- навигация ----
    def set_page(self, name):
        if self.current:
            self.current.root.hide()
        self.current = self.pages[name]
        self.current.root.show()
        first = next((i for i, it in enumerate(self.current.items) if it.interactable), 0)
        self.current.index = first
        self.on_page(name)

    def on_page(self, name):
        pass

    def move(self, d):
        if self.locked or not self.current or not self.current.items:
            return
        n = len(self.current.items)
        i = self.current.index
        for _ in range(n):
            i = (i + d) % n
            if self.current.items[i].interactable:
                break
        self.current.index = i

    def adjust(self, d):
        if self.locked or not self.current or not self.current.items:
            return
        it = self.current.items[self.current.index]
        if it.adjust and it.interactable:
            it.adjust(d)

    def activate(self):
        if self.locked or not self.current or not self.current.items:
            return
        self.current.items[self.current.index].activate()

    def back(self):
        return False

    # ---- показ/скрытие ----
    def show(self):
        self.active = True
        self.locked = False
        self.top_left.show()
        self.left.show()
        for n in self.extra:
            n.show()
        for key in ("arrow_up", "arrow_up-repeat", "w"):
            self.accept(key, self.move, [-1])
        for key in ("arrow_down", "arrow_down-repeat", "s"):
            self.accept(key, self.move, [1])
        for key in ("arrow_left", "a"):
            self.accept(key, self.adjust, [-1])
        for key in ("arrow_right", "d"):
            self.accept(key, self.adjust, [1])
        for key in ("enter", "space", "keypad_enter"):
            self.accept(key, self.activate)
        self.accept("escape", self.back)
        self.game.taskMgr.add(self._anim, "menu_anim_%d" % id(self))

    def hide(self):
        self.active = False
        self.ignoreAll()
        self.game.taskMgr.remove("menu_anim_%d" % id(self))
        self.top_left.hide()
        self.left.hide()
        for n in self.extra:
            n.hide()

    def _anim(self, task):
        from panda3d.core import ClockObject
        dt = min(ClockObject.getGlobalClock().getDt(), 0.1)
        self.t += dt
        if self.current:
            for i, it in enumerate(self.current.items):
                it.update(dt, i == self.current.index)
        self.tick(dt)
        return task.cont

    def tick(self, dt):
        pass

    # ---- общие страницы: настройки, смена управления, справка ----
    def build_common_pages(self, settings, game, back_name):
        self.settings = settings
        self.back_name = back_name

        # настройки
        st = self.add_page("settings", spacing=0.115, start=0.12)
        self.add_header(st, "НАСТРОЙКИ")
        W, S = 1.5, 0.038
        self.it_music = self.add_item(st, "", None, lambda d: self._vol("music_vol", d), W, S)
        self.it_sfx = self.add_item(st, "", None, lambda d: self._vol("sfx_vol", d), W, S)
        self.it_gfx = self.add_item(st, "", None, self._gfx, W, S)
        self.it_full = self.add_item(st, "", self._toggle_full, None, W, S)
        self.it_ctl = self.add_item(st, "", self._ask_controls, None, W, S)
        self.it_view = self.add_item(st, "", self._toggle_view, None, W, S)
        self.it_fov = self.add_item(st, "", None, self._fov, W, S)
        self.it_sens = self.add_item(st, "", None, self._sens, W, S)
        self.it_obj = self.add_item(st, "", self._toggle_obj, None, W, S)
        self.add_item(st, "НАЗАД", lambda: self.set_page(self.back_name), None, W, S)

        # подтверждение смены управления
        self.add_page("ctl_confirm", spacing=0.15, start=-0.05)

        # справка
        hp = self.add_page("help", spacing=0.12, start=0.12)
        self.add_header(hp, "СПРАВКА")
        for key, (title, _lines) in HELP.items():
            self.add_item(hp, title, (lambda k=key: self._show_help(k)), None, 1.3, 0.04)
        self.add_item(hp, "НАЗАД", lambda: self.set_page(self.back_name), None, 1.3, 0.04)
        self.add_page("help_text", spacing=0.12, start=-0.8)
        self.refresh_settings()

    def refresh_settings(self):
        s = self.settings
        self.it_music.set_text("МУЗЫКА    %d%%" % round(s["music_vol"] * 100))
        self.it_sfx.set_text("ЗВУКИ    %d%%" % round(s["sfx_vol"] * 100))
        self.it_gfx.set_text("ГРАФИКА:  " + quality.preset(s["gfx"])["label"])
        self.it_full.set_text("ПОЛНЫЙ ЭКРАН:  " + ("ДА" if s["fullscreen"] else "НЕТ"))
        self.it_ctl.set_text("УПРАВЛЕНИЕ:  " + ("ТЕЛЕФОН" if s["controls"] == "touch" else "КОМПЬЮТЕР"))
        self.it_view.set_text("ВИД КАМЕРЫ:  " + ("ОТ 1-ГО ЛИЦА" if s["camera_view"] == "first" else "ОТ 3-ГО ЛИЦА"))
        self.it_fov.set_text("ОБЗОР (FOV):  %d" % round(s["fov"]))
        self.it_sens.set_text("ЧУВСТВИТЕЛЬНОСТЬ:  %d%%" % round(s["sens"] / 0.15 * 100))
        self.it_obj.set_text("ЦЕЛЬ МИССИИ НА ЭКРАНЕ:  " + ("ДА" if s["show_objective"] else "НЕТ"))

    def _save_settings(self):
        savemod.save_settings(self.settings)
        self.refresh_settings()

    def _vol(self, key, d):
        self.settings[key] = round(max(0.0, min(1.0, self.settings[key] + d * 0.1)), 1)
        self.game.apply_audio_settings()
        self._save_settings()

    def _gfx(self, d):
        self.settings["gfx"] = quality.next_name(self.settings["gfx"], d)
        self._save_settings()
        self.game.apply_graphics()

    def _toggle_full(self):
        self.settings["fullscreen"] = not self.settings["fullscreen"]
        self.game.set_fullscreen(self.settings["fullscreen"])
        self._save_settings()

    def _toggle_view(self):
        self.settings["camera_view"] = "first" if self.settings["camera_view"] == "third" else "third"
        self._save_settings()

    def _fov(self, d):
        self.settings["fov"] = max(55, min(100, self.settings["fov"] + 5 * d))
        self.game.apply_view_settings()
        self._save_settings()

    def _sens(self, d):
        self.settings["sens"] = round(max(0.04, min(0.4, self.settings["sens"] + 0.02 * d)), 3)
        self._save_settings()

    def _toggle_obj(self):
        self.settings["show_objective"] = not self.settings["show_objective"]
        self._save_settings()

    def _ask_controls(self):
        new = "pc" if self.settings["controls"] == "touch" else "touch"
        page = self.pages["ctl_confirm"]
        self.clear_page(page)
        self.add_header(page, "СМЕНИТЬ УПРАВЛЕНИЕ?")
        self.add_note(page, "НОВОЕ: " + ("ТЕЛЕФОННОЕ" if new == "touch" else "КОМПЬЮТЕРНОЕ"), z=0.225)
        self.add_note(page, "НАЖМИ «СОХРАНИТЬ»: ИГРА СОХРАНИТСЯ, ЗАКРОЕТСЯ", z=0.17, scale=0.036)
        self.add_note(page, "И САМА ЗАПУСТИТСЯ С НОВЫМ УПРАВЛЕНИЕМ.", z=0.125, scale=0.036)
        self.add_item(page, "ОТМЕНА", lambda: self.set_page("settings"))
        self.add_item(page, "СОХРАНИТЬ И ПЕРЕЗАПУСТИТЬ", lambda: self.game.restart_with_controls(new), None, 1.35, 0.045)
        self.set_page("ctl_confirm")

    def _show_help(self, key):
        title, lines = HELP[key]
        page = self.pages["help_text"]
        self.clear_page(page)
        self.add_header(page, title)
        self.add_lines(page, lines, z0=0.2)
        self.add_item(page, "НАЗАД", lambda: self.set_page("help"), None, 0.8, 0.04)
        self.set_page("help_text")

    def back_common(self):
        """Esc на общих страницах. True, если обработали."""
        cur = self.current
        if cur is self.pages.get("settings") or cur is self.pages.get("help"):
            self.set_page(self.back_name)
            return True
        if cur is self.pages.get("ctl_confirm"):
            self.set_page("settings")
            return True
        if cur is self.pages.get("help_text"):
            self.set_page("help")
            return True
        return False


class MainMenu(MenuScreen):
    TITLE = "SUNSET COAST"
    SUBTITLE = "CRIME CITY  -  1986"

    def __init__(self, game, font, settings, on_start, on_quit):
        super().__init__(game, font)
        self.on_start = on_start
        self.on_quit = on_quit
        self.music = None
        self.music_fade = 0.0
        self.music_target = 1.0
        self.music_speed = 1.0 / 3.0

        cm = CardMaker("menu_bg")
        cm.setFrameFullscreenQuad()
        self.bg = game.render2d.attachNewNode(cm.generate())
        self.bg.setBin("fixed", 0)
        path = resource_path("assets/menu_bg.png")
        try:
            if not path:
                raise IOError("нет assets/menu_bg.png")
            self.bg.setTexture(game.loader.loadTexture(Filename.fromOsSpecific(path)))
        except Exception as e:
            print("Фон меню не загрузился:", e)
            self.bg.setColor(0.25, 0.05, 0.35, 1)
        self.bg.hide()
        self.extra.append(self.bg)

        self.title = OnscreenText(
            text=self.TITLE, parent=self.top_left, pos=(0.10, -0.32), scale=0.17, fg=PINK,
            shadow=CYAN, align=TextNode.ALeft, font=font, mayChange=True)
        OnscreenText(
            text=self.SUBTITLE, parent=self.top_left, pos=(0.11, -0.43), scale=0.05, fg=ORANGE,
            shadow=(0, 0, 0, 0.6), align=TextNode.ALeft, font=font)

        main = self.add_page("main")
        self.continue_item = self.add_item(main, "ПРОДОЛЖИТЬ", self.do_continue)
        self.add_item(main, "НОВАЯ ИГРА", self.new_game)
        self.add_item(main, "ЗАГРУЗИТЬ", self.show_slots)
        self.add_item(main, "НАСТРОЙКИ", lambda: self.set_page("settings"))
        self.add_item(main, "СПРАВКА", lambda: self.set_page("help"))
        self.add_item(main, "ВЫХОД", self.on_quit)

        self.build_common_pages(settings, game, "main")
        self.add_page("slots")
        self.add_page("confirm")
        self.confirm_slot = 0

    # ---- новая игра и слоты ----
    def new_game(self):
        slot = savemod.latest_slot()
        if slot < 0:
            self.start(0, savemod.new_save(), True)      # сохранений нет - без предупреждения
        else:
            self.confirm_slot = slot
            self.show_confirm()

    def show_confirm(self):
        page = self.pages["confirm"]
        self.clear_page(page)
        self.add_header(page, "НАЧАТЬ НОВУЮ ИГРУ?")
        self.add_note(page, "СОХРАНЁННЫЙ ПРОГРЕСС БУДЕТ ПЕРЕЗАПИСАН")
        self.add_item(page, "НЕТ, ВЕРНУТЬСЯ", lambda: self.set_page("main"))
        self.add_item(page, "ДА, НАЧАТЬ ЗАНОВО",
                      lambda: self.start(self.confirm_slot, savemod.new_save(), True))
        self.set_page("confirm")

    def show_slots(self):
        page = self.pages["slots"]
        self.clear_page(page)
        self.add_header(page, "ЗАГРУЗИТЬ")
        for s in range(savemod.SLOTS):
            data = savemod.load(s)
            label = "СЛОТ %d  -  %s" % (s + 1, "ПУСТО" if data is None else savemod.describe(data))
            it = self.add_item(page, label, (lambda slot=s, d=data: self.start(slot, d, False)),
                               width=1.55, scale=0.04)
            if data is None:
                it.interactable = False
        self.add_item(page, "НАЗАД", lambda: self.set_page("main"))
        self.set_page("slots")

    def do_continue(self):
        slot = savemod.latest_slot()
        if slot >= 0:
            self.start(slot, savemod.load(slot), False)

    def start(self, slot, data, is_new):
        if self.locked or data is None:
            return
        if is_new:
            savemod.save(slot, data)
        self.locked = True
        self.music_target = 0.0
        self.music_speed = 1.0 / 0.8
        self.on_start(slot, data, is_new)

    def on_page(self, name):
        if name == "main":
            self.continue_item.interactable = savemod.latest_slot() >= 0
            if not self.continue_item.interactable and self.current.index == 0:
                self.current.index = 1

    def back(self):
        if self.locked:
            return True
        if self.back_common():
            return True
        if self.current is not self.pages["main"]:
            self.set_page("main")
            return True
        return False

    # ---- музыка ----
    def start_music(self):
        try:
            if self.music is None:
                path = resource_path("assets/menu_theme.mp3")
                if not path:
                    return
                self.music = self.game.loader.loadMusic(Filename.fromOsSpecific(path).getFullpath())
                if self.music:
                    self.music.setLoop(True)
            if self.music:
                self.music_fade = 0.0
                self.music_target = 1.0
                self.music_speed = 1.0 / 3.0
                self.music.setVolume(0.0)
                self.music.play()
        except Exception as e:
            print("Музыка меню не играет:", e)
            self.music = None

    def tick(self, dt):
        self.title.setPos(0.10, -0.32 + math.sin(self.t * 0.9) * 0.006)
        if self.music:
            step = dt * self.music_speed
            self.music_fade += max(-step, min(step, self.music_target - self.music_fade))
            self.music.setVolume(self.settings["music_vol"] * self.music_fade)

    def show(self):
        super().show()
        self.start_music()
        self.set_page("main")

    def hide(self):
        super().hide()
        if self.music:
            self.music.stop()


class PauseMenu(MenuScreen):
    def __init__(self, game, font, settings, on_resume, on_save, on_menu):
        super().__init__(game, font)
        self.on_save = on_save
        self.saved_t = 0.0

        cm = CardMaker("pause_dim")
        cm.setFrameFullscreenQuad()
        dim = game.render2d.attachNewNode(cm.generate())
        dim.setBin("fixed", 0)
        dim.setColor(0.05, 0.0, 0.12, 0.72)
        dim.setTransparency(TransparencyAttrib.MAlpha)
        dim.hide()
        self.extra.append(dim)

        OnscreenText(
            text="ПАУЗА", parent=self.top_left, pos=(0.10, -0.32), scale=0.17, fg=PINK,
            shadow=CYAN, align=TextNode.ALeft, font=font)

        page = self.add_page("main")
        self.add_item(page, "ПРОДОЛЖИТЬ", on_resume)
        self.save_item = self.add_item(page, "СОХРАНИТЬ ИГРУ", self.save_clicked)
        self.add_item(page, "НАСТРОЙКИ", lambda: self.set_page("settings"))
        self.add_item(page, "СПРАВКА", lambda: self.set_page("help"))
        self.add_item(page, "В ГЛАВНОЕ МЕНЮ", on_menu)
        self.build_common_pages(settings, game, "main")

    def save_clicked(self):
        self.on_save()
        self.save_item.set_text("СОХРАНЕНО")
        self.saved_t = 1.5

    def back(self):
        """Esc: на подстраницах - назад (True), на главной - ничего (Game закроет паузу)."""
        return self.back_common()

    def tick(self, dt):
        if self.saved_t > 0:
            self.saved_t -= dt
            if self.saved_t <= 0:
                self.save_item.set_text("СОХРАНИТЬ ИГРУ")

    def show(self):
        super().show()
        self.ignore("escape")         # Esc обрабатывает Game
        self.set_page("main")
