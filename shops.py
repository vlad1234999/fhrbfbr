"""Магазины: оружие, аптека, автосалон, телефоны. Заходишь в светящийся круг и жмёшь F."""
import math

from menu import MenuScreen
from props import make_marker
from vehicles import KINDS
from weapons import ORDER, WEAPONS


def corner(i, j, sx, sy):
    return 30.0 + 60.0 * i + sx * 9.6, 30.0 + 60.0 * j + sy * 8.6


SHOP_DEFS = {
    "ammu":   dict(label="AMMU-NATION", color=(1.0, 0.30, 0.20, 0.38), pos=corner(1, 0, 1, 1)),
    "pharm":  dict(label="АПТЕКА", color=(0.20, 1.0, 0.40, 0.38), pos=corner(0, 1, -1, 1)),
    "dealer": dict(label="АВТОСАЛОН", color=(0.30, 0.50, 1.0, 0.38), pos=corner(-1, 0, -1, -1)),
    "phone":  dict(label="МАГАЗИН ТЕЛЕФОНОВ", color=(0.20, 0.90, 1.0, 0.38), pos=corner(0, -1, 1, -1)),
}
CAR_FOR_SALE = ["sedan", "truck", "sports", "super"]


class ShopManager:
    def __init__(self, game):
        self.g = game
        self.nodes = []
        for key, d in SHOP_DEFS.items():
            n = make_marker(game.render, d["color"], height=10.0, size=1.4)
            n.setPos(d["pos"][0], d["pos"][1], 0)
            self.nodes.append(n)

    def pos_of(self, key):
        return SHOP_DEFS[key]["pos"]

    def near(self, x, y, r=3.2):
        for key, d in SHOP_DEFS.items():
            if math.hypot(x - d["pos"][0], y - d["pos"][1]) < r:
                return key
        return None

    def blips(self):
        return [(d["pos"][0], d["pos"][1], d["color"]) for d in SHOP_DEFS.values()]


class ShopMenu(MenuScreen):
    def __init__(self, game, font, on_close):
        super().__init__(game, font)
        self.on_close = on_close
        self.key = None
        self.page = self.add_page("main", spacing=0.13, start=0.12)

    def open(self, key):
        self.key = key
        self.show()
        self.rebuild()

    def rebuild(self):
        g = self.g = self.game
        page = self.page
        idx = page.index
        self.clear_page(page)
        d = SHOP_DEFS[self.key]
        self.add_header(page, d["label"])
        self.add_note(page, "ДЕНЬГИ: $%d" % g.data["money"], z=0.225)
        W, S = 1.5, 0.04
        if self.key == "ammu":
            for name in ORDER[1:]:
                w = WEAPONS[name]
                if g.arsenal.has(name):
                    price = int(w["price"] * 0.4)
                    self.add_item(page, "%s: ПАТРОНЫ +%d   $%d" % (w["label"].upper(), w["pack"], price),
                                  (lambda n=name, p=price: self.buy_ammo(n, p)), None, W, S)
                else:
                    self.add_item(page, "КУПИТЬ %s   $%d" % (w["label"].upper(), w["price"]),
                                  (lambda n=name: self.buy_weapon(n)), None, W, S)
        elif self.key == "pharm":
            self.add_item(page, "АПТЕЧКА +50 ЗДОРОВЬЯ   $50", lambda: self.buy_health(50, 50), None, W, S)
            self.add_item(page, "ПОЛНОЕ ЗДОРОВЬЕ   $120", lambda: self.buy_health(100, 120), None, W, S)
            self.add_item(page, "БРОНЕЖИЛЕТ   $200", self.buy_armor, None, W, S)
        elif self.key == "dealer":
            for kind in CAR_FOR_SALE:
                k = KINDS[kind]
                self.add_item(page, "%s   $%d" % (k["label"].upper(), k["price"]),
                              (lambda kd=kind: self.buy_car(kd)), None, W, S)
        elif self.key == "phone":
            ready = len(g.data["completed_missions"]) >= 19 or g.data.get("game_complete")
            if g.data.get("phone") == "smart":
                it = self.add_item(page, "СМАРТФОН NOVA X - УЖЕ КУПЛЕН", None, None, W, S)
                it.interactable = False
            elif ready:
                self.add_item(page, "СМАРТФОН NOVA X   $1500", self.buy_phone, None, W, S)
            else:
                it = self.add_item(page, "СМАРТФОН: ПОСЛЕ 19 МИССИЙ", None, None, W, S)
                it.interactable = False
        self.add_item(page, "ВЫЙТИ", self.close, None, W, S)
        self.set_page("main")
        page.index = min(idx, len(page.items) - 1)

    def close(self):
        self.hide()
        self.on_close()

    def back(self):
        self.close()
        return True

    # ---- покупки ----
    def _pay(self, price):
        if not self.game.spend(price):
            self.game.toast("НЕ ХВАТАЕТ ДЕНЕГ")
            return False
        return True

    def buy_weapon(self, name):
        if self._pay(WEAPONS[name]["price"]):
            self.game.give_weapon(name, WEAPONS[name]["pack"])
            self.rebuild()

    def buy_ammo(self, name, price):
        if self._pay(price):
            self.game.give_weapon(name, WEAPONS[name]["pack"])
            self.rebuild()

    def buy_health(self, amount, price):
        g = self.game
        if g.health >= 100.0:
            g.toast("ЗДОРОВЬЕ УЖЕ ПОЛНОЕ")
        elif self._pay(price):
            g.health = min(100.0, g.health + amount)
            self.rebuild()

    def buy_armor(self):
        g = self.game
        if g.armor >= 100.0:
            g.toast("БРОНЯ УЖЕ ПОЛНАЯ")
        elif self._pay(200):
            g.armor = 100.0
            self.rebuild()

    def buy_car(self, kind):
        if self._pay(KINDS[kind]["price"]):
            self.game.spawn_bought_car(kind, self.key)
            self.game.toast("МАШИНА ЖДЁТ ВОЗЛЕ САЛОНА")
            self.rebuild()

    def buy_phone(self):
        if self._pay(1500):
            self.game.data["phone"] = "smart"
            self.game.toast("СМАРТФОН КУПЛЕН!")
            self.rebuild()
