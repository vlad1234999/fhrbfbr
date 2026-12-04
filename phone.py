"""Телефон. В начале - кнопочный (звонки, СМС, контакты, карта). После прохождения игры и покупки
смартфона: соцсеть, миссии с переигровкой, красивые иконки. Читы вводятся как номер в звонилке."""
import random

from direct.gui.DirectGui import DGG, DirectButton
from direct.gui.OnscreenText import OnscreenText
from direct.showbase.DirectObject import DirectObject
from panda3d.core import CardMaker, TextNode, TransparencyAttrib

import cheats
from missions import MISSIONS

CONTACTS = [
    ("Лео", "555-0142", "Лео: Работа сама себя не сделает. Проверь СМС."),
    ("Мама", "555-0199", "Мама: Ты хорошо кушаешь? Приезжай в гости!"),
    ("Такси", "555-0111", "Диспетчер: Все машины заняты. Попробуй угнать свою."),
    ("Босс", "555-0177", "Босс: Не звони мне без дела."),
]
POSTS = [
    ("@cityNews", "Пробки на центральных улицах. Берегите нервы."),
    ("@lena_runs", "Утренняя пробежка по набережной. Закат сегодня огонь!"),
    ("@big_mike", "Кто-то опять носится по городу на жёлтом спорткаре..."),
    ("@pizza_time", "Новая пицца с ананасами. Спорить будем?"),
    ("@night_owl", "Ночью город другой. Окна светятся, улицы пустые."),
    ("@car_fan", "Самая быстрая тачка в городе пока ещё не найдена."),
    ("@sunny", "Океан, пальмы, закат. Жизнь удалась."),
    ("@copwatch", "Видел погоню, копы были в бешенстве."),
    ("@old_tony", "В моё время телефоны были с кнопками!"),
    ("@dj_wave", "Сегодня вечером эфир на волне 87.9"),
]


def wrap(text, width=26):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    if cur:
        lines.append(cur)
    return lines or [""]


class Phone(DirectObject):
    def __init__(self, game, font, on_close):
        super().__init__()
        self.g = game
        self.font = font
        self.on_close = on_close
        self.root = game.aspect2d.attachNewNode("phone")
        self.root.hide()
        self.widgets = []
        self.static = []
        self.screen = "home"
        self.dial = ""
        self.call_text = ""
        self.sms_scroll = 0
        self.posts = []
        self.is_open = False
        self.kind = "button"

    # ---- элементы ----
    def _card(self, x0, x1, z0, z1, color, static=False):
        cm = CardMaker("c")
        cm.setFrame(x0, x1, z0, z1)
        n = self.root.attachNewNode(cm.generate())
        n.setColor(*color)
        if color[3] < 1:
            n.setTransparency(TransparencyAttrib.MAlpha)
        (self.static if static else self.widgets).append(n)
        return n

    def _text(self, text, x, z, scale=0.045, fg=(1, 1, 1, 1), align=TextNode.ALeft, static=False):
        t = OnscreenText(text=text, parent=self.root, pos=(x, z), scale=scale, fg=fg, align=align,
                         font=self.font, mayChange=False)
        (self.static if static else self.widgets).append(t)
        return t

    def _btn(self, x0, x1, z0, z1, label, cmd, color, fg=(1, 1, 1, 1), scale=0.045, args=None):
        self._card(x0, x1, z0, z1, color)
        self._text(label, (x0 + x1) / 2, (z0 + z1) / 2 - scale * 0.3, scale, fg, TextNode.ACenter)
        b = DirectButton(parent=self.root, relief=None, frameSize=(x0, x1, z0, z1), command=cmd,
                         extraArgs=args or [], pressEffect=0, rolloverSound=None, clickSound=None)
        self.widgets.append(b)
        return b

    @staticmethod
    def _kill(n):
        if isinstance(n, (DirectButton, OnscreenText)):
            n.destroy()
        else:
            n.removeNode()

    def _clear(self):
        for w in self.widgets:
            self._kill(w)
        self.widgets = []

    # ---- открыть / закрыть ----
    def open(self):
        self.kind = self.g.data.get("phone", "button")
        self._build_body()
        self.screen = "home"
        self.dial = ""
        self.root.show()
        self.is_open = True
        self._render()
        for ch in "0123456789":
            self.accept(ch, self._digit, [ch])
        self.accept("backspace", self._backspace)
        self.accept("enter", self._enter)
        self.accept("escape", self.back)
        self.accept("p", self.close)

    def close(self):
        if not self.is_open:
            return
        self.is_open = False
        self.ignoreAll()
        self._clear()
        for n in self.static:
            self._kill(n)
        self.static = []
        self.root.hide()
        self.on_close()

    def back(self):
        if self.screen != "home":
            self.go("home")
        else:
            self.close()

    def go(self, name):
        self.screen = name
        if name == "dialer":
            self.dial = ""
        if name == "social":
            self._make_posts()
        self._render()

    # ---- корпус ----
    def _build_body(self):
        for n in self.static:
            self._kill(n)
        self.static = []
        if self.kind == "smart":
            self._card(-0.46, 0.46, -0.92, 0.92, (0.05, 0.05, 0.07, 1), True)
            self._card(-0.42, 0.42, -0.86, 0.86, (0.10, 0.12, 0.22, 1), True)
            self._text("NOVA X", 0, 0.88, 0.03, (0.6, 0.6, 0.7, 1), TextNode.ACenter, True)
        else:
            self._card(-0.44, 0.44, -0.92, 0.92, (0.28, 0.28, 0.30, 1), True)
            self._card(-0.36, 0.36, 0.05, 0.80, (0.45, 0.58, 0.40, 1), True)
            self._text("MOBI 3310", 0, 0.84, 0.03, (0.8, 0.8, 0.8, 1), TextNode.ACenter, True)
            for r in range(4):
                for c in range(3):
                    self._card(-0.30 + c * 0.21, -0.12 + c * 0.21, -0.14 - r * 0.17, -0.02 - r * 0.17, (0.18, 0.18, 0.2, 1), True)

    # ---- экраны ----
    @property
    def top(self):
        return 0.72 if self.kind == "smart" else 0.74

    def _screen_bg(self):
        if self.kind == "smart":
            self._card(-0.40, 0.40, -0.84, 0.80, (0.12, 0.14, 0.30, 1))
        else:
            self._card(-0.34, 0.34, 0.07, 0.78, (0.55, 0.68, 0.48, 1))

    def _fg(self):
        return (0.95, 0.95, 1, 1) if self.kind == "smart" else (0.1, 0.18, 0.1, 1)

    def _btn_color(self):
        return (0.25, 0.32, 0.65, 1) if self.kind == "smart" else (0.40, 0.52, 0.36, 1)

    def _render(self):
        self._clear()
        self._screen_bg()
        getattr(self, "_s_" + self.screen)()

    def _title(self, text):
        self._text(text, -0.31, self.top - 0.02, 0.05, self._fg())

    def _s_home(self):
        self._title("МЕНЮ")
        apps = [("ЗВОНОК", "dialer"), ("СМС", "messages"), ("КОНТАКТЫ", "contacts"), ("КАРТА", "map")]
        if self.kind == "smart":
            apps += [("СОЦСЕТЬ", "social"), ("МИССИИ", "missions")]
            for k, (label, scr) in enumerate(apps):
                x, z = -0.33 + (k % 2) * 0.35, 0.55 - (k // 2) * 0.28
                self._btn(x, x + 0.31, z - 0.22, z, label, self._open_app, (0.30, 0.40, 0.85, 1), scale=0.04, args=[scr])
        else:
            for k, (label, scr) in enumerate(apps):
                z = 0.66 - k * 0.15
                self._btn(-0.31, 0.31, z - 0.12, z, "%d. %s" % (k + 1, label), self._open_app, self._btn_color(),
                          self._fg(), 0.042, [scr])
            if self.g.data.get("game_complete"):
                self._text("Игра пройдена!", -0.31, 0.12, 0.035, self._fg())

    def _open_app(self, scr):
        if scr == "map":
            self.close()
            self.g.show_map()
            return
        self.go(scr)

    def _s_dialer(self):
        self._title("НАБЕРИ НОМЕР")
        self._text(self.dial or "_", -0.31, self.top - 0.12, 0.06, self._fg())
        keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "-"]
        zbase = 0.42 if self.kind == "smart" else 0.40
        for k, ch in enumerate(keys):
            x, z = -0.31 + (k % 3) * 0.21, zbase - (k // 3) * 0.14
            self._btn(x, x + 0.18, z - 0.11, z, ch, self._digit, self._btn_color(), self._fg(), 0.05, [ch])
        zb = zbase - 4 * 0.14
        self._btn(-0.31, -0.10, zb - 0.11, zb, "<", self._backspace, self._btn_color(), self._fg(), 0.05)
        self._btn(-0.07, 0.31, zb - 0.11, zb, "ПОЗВОНИТЬ", self._enter, (0.2, 0.55, 0.25, 1), (1, 1, 1, 1), 0.04)

    def _digit(self, ch):
        if self.screen == "dialer" and len(self.dial) < 16:
            self.dial += ch
            self._render()

    def _backspace(self):
        if self.screen == "dialer":
            self.dial = self.dial[:-1]
            self._render()

    def _enter(self):
        if self.screen == "dialer" and self.dial:
            self.call(self.dial)

    def call(self, number):
        self.call_text = ""
        res = cheats.lookup(number)
        if res:
            self.g.apply_cheat(res[0])
            self.call_text = "Код принят: " + res[1]
        else:
            digits = cheats.normalize(number)
            for name, num, line in CONTACTS:
                if cheats.normalize(num) == digits:
                    self.call_text = line
                    break
            else:
                self.call_text = "Абонент недоступен."
        self.dial_shown = number
        self.go("call")

    def _s_call(self):
        self._title("ВЫЗОВ")
        self._text(self.dial_shown, -0.31, self.top - 0.12, 0.05, self._fg())
        for i, line in enumerate(wrap(self.call_text, 24)):
            self._text(line, -0.31, self.top - 0.25 - i * 0.065, 0.04, self._fg())
        self._btn(-0.31, 0.31, -0.02, 0.10, "ЗАВЕРШИТЬ", self.go, (0.7, 0.2, 0.2, 1), (1, 1, 1, 1), 0.045, ["home"])

    def _s_contacts(self):
        self._title("КОНТАКТЫ")
        for k, (name, num, line) in enumerate(CONTACTS):
            z = self.top - 0.12 - k * 0.15
            self._btn(-0.31, 0.31, z - 0.12, z, "%s  %s" % (name, num), self.call, self._btn_color(), self._fg(), 0.04, [num])
        self._btn(-0.31, 0.31, self.top - 0.80, self.top - 0.68, "НАЗАД", self.go, self._btn_color(), self._fg(), 0.04, ["home"])

    def _s_messages(self):
        self._title("СООБЩЕНИЯ")
        sms = self.g.data.get("sms", [])
        view = list(reversed(sms))[self.sms_scroll:self.sms_scroll + 3]
        z = self.top - 0.12
        for sender, text in view:
            self._text(sender, -0.31, z, 0.035, (1, 0.8, 0.3, 1) if self.kind == "smart" else (0.3, 0.2, 0.0, 1))
            z -= 0.05
            for line in wrap(text, 27)[:5]:
                self._text(line, -0.31, z, 0.033, self._fg())
                z -= 0.045
            z -= 0.04
        if not view:
            self._text("Нет сообщений.", -0.31, z, 0.04, self._fg())
        zb = self.top - 0.82 if self.kind == "smart" else self.top - 0.68
        zb = max(zb, -0.80) if self.kind == "smart" else zb
        self._btn(-0.31, -0.03, zb - 0.1, zb, "ВВЕРХ", self._scroll, self._btn_color(), self._fg(), 0.035, [-1])
        self._btn(0.0, 0.31, zb - 0.1, zb, "ВНИЗ", self._scroll, self._btn_color(), self._fg(), 0.035, [1])

    def _scroll(self, d):
        n = len(self.g.data.get("sms", []))
        self.sms_scroll = max(0, min(max(0, n - 1), self.sms_scroll + d))
        self._render()

    def _make_posts(self):
        rng = random.Random(self.g.data.get("play_time", 0) // 30)
        pool = list(POSTS)
        rng.shuffle(pool)
        self.posts = [(u, t, rng.randint(2, 480)) for u, t in pool[:4]]
        if self.g.wanted.level > 0:
            self.posts.insert(0, ("@copwatch", "Погоня в городе! Звёзд: %d" % self.g.wanted.level, rng.randint(50, 900)))
        for p in self.g.data.get("stats", {}).get("posts", [])[-2:]:
            self.posts.insert(0, ("@ты", p, rng.randint(1, 99)))

    def _s_social(self):
        self._title("СОЦСЕТЬ")
        z = self.top - 0.12
        for user, text, likes in self.posts[:5]:
            self._text(user, -0.33, z, 0.032, (0.5, 0.8, 1, 1))
            z -= 0.045
            for line in wrap(text, 30)[:2]:
                self._text(line, -0.33, z, 0.03, self._fg())
                z -= 0.04
            self._text("♥ %d" % likes, 0.2, z + 0.04, 0.028, (1, 0.5, 0.6, 1))
            z -= 0.04
        self._btn(-0.33, -0.02, -0.80, -0.68, "НОВЫЙ ПОСТ", self._post, (0.2, 0.55, 0.25, 1), (1, 1, 1, 1), 0.035)
        self._btn(0.01, 0.33, -0.80, -0.68, "НАЗАД", self.go, self._btn_color(), self._fg(), 0.035, ["home"])

    def _post(self):
        texts = ["Катаюсь по городу, закат невероятный!", "Кто хочет погонять? Я за рулём спорткара.",
                 "Миссии сегодня сложные, но я справляюсь.", "Лучший город для жизни. Без вопросов."]
        t = random.choice(texts)
        stats = self.g.data.setdefault("stats", {})
        stats.setdefault("posts", []).append(t)
        self.g.toast("Пост опубликован")
        self._make_posts()
        self._render()

    def _s_missions(self):
        self._title("МИССИИ")
        done = set(self.g.data["completed_missions"])
        complete = self.g.data.get("game_complete")
        z = self.top - 0.10
        for i, m in enumerate(MISSIONS):
            if i < self.sms_scroll or i >= self.sms_scroll + 9:
                continue
            mark = "[x]" if m["id"] in done else "[ ]"
            label = "%s %02d %s" % (mark, i + 1, m["title"])
            if complete and self.g.missions.active is None:
                self._btn(-0.36, 0.36, z - 0.075, z, label, self._replay, self._btn_color(), self._fg(), 0.033, [i])
            else:
                self._text(label, -0.35, z - 0.05, 0.033, self._fg())
            z -= 0.085
        self._btn(-0.36, -0.03, -0.82, -0.72, "ВВЕРХ", self._mscroll, self._btn_color(), self._fg(), 0.033, [-3])
        self._btn(0.0, 0.36, -0.82, -0.72, "ВНИЗ", self._mscroll, self._btn_color(), self._fg(), 0.033, [3])
        if complete:
            self._text("Нажми миссию, чтобы пройти снова", -0.36, -0.67, 0.028, (1, 0.9, 0.5, 1))

    def _mscroll(self, d):
        self.sms_scroll = max(0, min(len(MISSIONS) - 9, self.sms_scroll + d))
        self._render()

    def _replay(self, idx):
        self.close()
        self.g.missions.start(idx, replay=True)
