"""Управление: компьютерное (клавиатура + мышь) и телефонное (экранный джойстик и кнопки; мышь/палец).
Клавиатура работает в обоих режимах."""
from direct.gui.DirectGui import DGG, DirectButton
from direct.showbase.DirectObject import DirectObject
from panda3d.core import CardMaker, KeyboardButton, MouseButton, TransparencyAttrib


class Input:
    def __init__(self):
        self.mx = self.my = 0.0
        self.look_x = self.look_y = 0.0
        self.sprint = False
        self.jump = False          # нажатие (один кадр)
        self.jump_held = False
        self.act = False
        self.shoot = False
        self.view = False
        self.phone = False
        self.map = False
        self.quick_save = False
        self.weapon_delta = 0
        self.weapon_slot = None


class Controls(DirectObject):
    JOY_R = 0.20

    def __init__(self, game, mode):
        super().__init__()
        self.g = game
        self.mode = mode
        self.keys = {"w": False, "a": False, "s": False, "d": False, "shift": False, "mouse1": False, "space": False}
        self.once = {"act": False, "view": False, "phone": False, "map": False, "jump": False,
                     "quick_save": False}
        self.wheel = 0
        self.slot = None
        self.enabled = False
        self.touch_hold = {"fire": False, "sprint": False}
        self.touch_widgets = []
        self.joy = None
        self.joy_active = False
        self.joy_vec = (0.0, 0.0)
        self.look_last = None
        self.mouse_captured = False

        for k in ("w", "a", "s", "d", "shift", "mouse1"):
            self.accept(k, self._set, [k, True])
            self.accept(k + "-up", self._set, [k, False])
        self.accept("space", self._space_down)
        self.accept("space-up", self._set, ["space", False])
        self.accept("f", self._once, ["act"])
        self.accept("f5", self._once, ["view"])
        self.accept("p", self._once, ["phone"])
        self.accept("m", self._once, ["map"])
        self.accept("f6", self._once, ["quick_save"])
        self.accept("wheel_up", self._wheel, [1])
        self.accept("wheel_down", self._wheel, [-1])
        for i in range(1, 5):
            self.accept(str(i), self._slot, [i - 1])
        if mode == "touch":
            self._build_touch()

    # ---- события ----
    def _set(self, k, v):
        self.keys[k] = v

    def _space_down(self):
        self.keys["space"] = True
        self.once["jump"] = True

    def _once(self, k):
        self.once[k] = True

    def _wheel(self, d):
        self.wheel += d

    def _slot(self, i):
        self.slot = i

    def reset(self):
        for k in self.keys:
            self.keys[k] = False
        for k in self.once:
            self.once[k] = False
        self.wheel = 0
        self.slot = None
        self.joy_active = False
        self.joy_vec = (0.0, 0.0)
        self.look_last = None
        for k in self.touch_hold:
            self.touch_hold[k] = False

    def set_visible(self, on):
        for w in self.touch_widgets:
            w.show() if on else w.hide()

    # ---- телефонный режим ----
    def _build_touch(self):
        g = self.g
        bl = g.a2dBottomLeft.attachNewNode("joy_root")
        bl.setPos(0.42, 0, 0.42)
        self.joy_root = bl
        cm = CardMaker("joy_base")
        cm.setFrame(-0.26, 0.26, -0.26, 0.26)
        base = bl.attachNewNode(cm.generate())
        base.setColor(1, 1, 1, 0.16)
        base.setTransparency(TransparencyAttrib.MAlpha)
        cm2 = CardMaker("joy_knob")
        cm2.setFrame(-0.08, 0.08, -0.08, 0.08)
        self.knob = bl.attachNewNode(cm2.generate())
        self.knob.setColor(1, 0.33, 0.64, 0.6)
        self.knob.setTransparency(TransparencyAttrib.MAlpha)
        self.touch_widgets += [bl]

        br = g.a2dBottomRight.attachNewNode("btn_root")
        self.touch_widgets.append(br)
        defs = [
            ("ОГОНЬ", -0.30, 0.42, 0.20, "fire", True),
            ("ПРЫЖОК", -0.58, 0.22, 0.14, "jump", False),
            ("F", -0.20, 0.72, 0.12, "act", False),
            ("БЕГ", -0.50, 0.55, 0.12, "sprint", True),
            ("ВИД", -0.80, 0.50, 0.10, "view", False),
        ]
        for label, x, z, r, name, hold in defs:
            self._touch_button(br, label, x, z, r, name, hold)
        tr = g.a2dTopRight.attachNewNode("btn_top")
        self.touch_widgets.append(tr)
        for label, x, name in (("ТЕЛЕФОН", -0.62, "phone"), ("КАРТА", -0.38, "map"), ("II", -0.14, "pause")):
            self._touch_button(tr, label, x, -0.30, 0.09, name, False)
        self.set_visible(False)

    def _touch_button(self, parent, label, x, z, r, name, hold):
        b = DirectButton(parent=parent, relief=DGG.FLAT, frameColor=(0.1, 0.1, 0.15, 0.55),
                         frameSize=(-r, r, -r * 0.8, r * 0.8), pos=(x, 0, z), text=label,
                         text_fg=(1, 1, 1, 1), text_scale=r * 0.45, text_pos=(0, -r * 0.14),
                         text_font=self.g.font, pressEffect=0, rolloverSound=None, clickSound=None)
        b.setTransparency(TransparencyAttrib.MAlpha)
        if hold:
            b.bind(DGG.B1PRESS, self._touch_press, [name, True])
            b.bind(DGG.B1RELEASE, self._touch_press, [name, False])
            b.bind(DGG.EXIT, self._touch_press, [name, False])
        else:
            b.bind(DGG.B1PRESS, self._touch_tap, [name])
        return b

    def _touch_press(self, name, value, event=None):
        if name == "sprint" and value:
            self.touch_hold["sprint"] = not self.touch_hold["sprint"]   # бег переключается нажатием
        elif name == "fire":
            self.touch_hold["fire"] = value

    def _touch_tap(self, name, event=None):
        if name == "pause":
            self.g.on_escape()
        elif name == "jump":
            self.once["jump"] = True
        elif name in self.once:
            self.once[name] = True

    def _pointer(self):
        mw = self.g.mouseWatcherNode
        if not mw.hasMouse():
            return None
        m = mw.getMouse()
        return m.getX() * self.g.getAspectRatio(), m.getY()

    # ---- опрос ----
    def poll(self):
        inp = Input()
        if not self.enabled:
            return inp
        k = self.keys
        inp.mx = (1.0 if k["d"] else 0.0) - (1.0 if k["a"] else 0.0)
        inp.my = (1.0 if k["w"] else 0.0) - (1.0 if k["s"] else 0.0)
        inp.sprint = k["shift"]
        inp.jump_held = k["space"]
        inp.shoot = k["mouse1"] and self.mode == "pc"
        if self.mode == "touch":
            self._poll_touch(inp)
        if self.mode == "pc":
            inp.look_x, inp.look_y = self._mouse_look()
        inp.jump = self.once["jump"]
        inp.act = self.once["act"]
        inp.view = self.once["view"]
        inp.phone = self.once["phone"]
        inp.map = self.once["map"]
        inp.quick_save = self.once["quick_save"]
        inp.weapon_delta = (1 if self.wheel > 0 else -1 if self.wheel < 0 else 0)
        inp.weapon_slot = self.slot
        for key in self.once:
            self.once[key] = False
        self.wheel = 0
        self.slot = None
        return inp

    def _mouse_look(self):
        g = self.g
        if not self.mouse_captured:
            return 0.0, 0.0
        cx, cy = g.win.getXSize() // 2, g.win.getYSize() // 2
        p = g.win.getPointer(0)
        dx, dy = p.getX() - cx, p.getY() - cy
        if g.win.movePointer(0, cx, cy):
            return dx, dy
        return 0.0, 0.0

    def _poll_touch(self, inp):
        ptr = self._pointer()
        down = self.g.mouseWatcherNode.isButtonDown(MouseButton.one())
        inp.shoot = self.touch_hold["fire"] or self.keys["mouse1"]
        inp.sprint = inp.sprint or self.touch_hold["sprint"]
        if not down or ptr is None:
            self.joy_active = False
            self.look_last = None
            self.knob.setPos(0, 0, 0)
            self.joy_vec = (0.0, 0.0)
        else:
            aspect = self.g.getAspectRatio()
            jx, jz = -aspect + 0.42, -1.0 + 0.42
            dx, dz = ptr[0] - jx, ptr[1] - jz
            if not self.joy_active and (dx * dx + dz * dz) < 0.30 ** 2 and self.look_last is None:
                self.joy_active = True
            if self.joy_active:
                r = self.JOY_R
                mag = (dx * dx + dz * dz) ** 0.5
                if mag > r:
                    dx, dz = dx / mag * r, dz / mag * r
                self.knob.setPos(dx, 0, dz)
                self.joy_vec = (dx / r, dz / r)
            elif not self.g.mouseWatcherNode.isOverRegion():
                if self.look_last is not None:
                    inp.look_x = (ptr[0] - self.look_last[0]) * 260.0
                    inp.look_y = -(ptr[1] - self.look_last[1]) * 260.0
                self.look_last = ptr
        if self.joy_active:
            inp.mx, inp.my = self.joy_vec
