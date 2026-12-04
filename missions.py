"""20 простых миссий: данные и менеджер. Миссии идут по порядку, после прохождения всех их можно переигрывать."""
import math

from props import make_marker


def P(i, j, dx=0.0, dy=0.0):
    return 30.0 + 60.0 * i + dx, 30.0 + 60.0 * j + dy


def G(i, j, text):
    return dict(t="goto", p=P(i, j), text=text)


def D(i, j, text):
    return dict(t="drive", p=P(i, j), text=text)


MISSIONS = [
    dict(id="m01", title="Первый день", giver="Лео", start=P(0, 0),
         sms="Привет, новичок. Есть работа: дойди до перекрёстка к востоку и север.",
         intro=["Лео: Осмотрись в городе.", "Лео: Иди к точке на карте."],
         stages=[G(1, 1, "Дойди до точки")], reward=200, done="Лео: Неплохо для начала."),
    dict(id="m02", title="Посылка", giver="Лео", start=P(1, 1),
         sms="Забери посылку и доставь её. Пешком, чтобы не светиться.",
         intro=["Лео: Посылка лежит на углу."],
         stages=[G(1, -1, "Забери посылку"), G(-1, -1, "Доставь посылку")], reward=300, done="Лео: Клиент доволен."),
    dict(id="m03", title="Своя тачка", giver="Мама", start=P(-1, -1),
         sms="Сынок, не ходи пешком. Возьми любую машину и приезжай ко мне.",
         intro=["Мама: Возьми любую машину."],
         stages=[dict(t="car", text="Сядь в машину (F)"), D(1, 2, "Приезжай к маме")], reward=350, done="Мама: Береги себя!"),
    dict(id="m04", title="Опоздание", giver="Босс", start=P(1, 2),
         sms="Клиент ждёт. У тебя 45 секунд. На машине.",
         intro=["Босс: Не опаздывай."],
         stages=[D(-2, 2, "Успей вовремя")], reward=400, time=45, done="Босс: Успел. Молодец."),
    dict(id="m05", title="Мелочь по карманам", giver="Лео", start=P(-2, 2),
         sms="Деньги рассыпались по району. Собери все пять мешков.",
         intro=["Лео: Пять мешков, поторопись."],
         stages=[dict(t="pickup", ps=[P(-2, 1), P(-1, 0), P(-2, 0), P(-3, 1), P(-1, 2)], text="Собери мешки")],
         reward=300, done="Лео: Всё на месте."),
    dict(id="m06", title="Тёплый приём", giver="Босс", start=P(0, 2),
         sms="Нужно проверить, как быстро приезжает полиция. Привлеки внимание и оторвись.",
         intro=["Босс: Две звезды, потом исчезни."],
         stages=[dict(t="evade", n=2, text="Привлеки полицию")], reward=500, done="Босс: Быстро бегаешь."),
    dict(id="m07", title="Первая гонка", giver="Такси", start=P(-2, 0),
         sms="Уличная гонка. Четыре чекпоинта, 70 секунд.",
         intro=["Такси: Газуй!"],
         stages=[dict(t="race", ps=[P(-2, -2), P(0, -2), P(2, -2), P(2, 0)], text="Проезжай чекпоинты")],
         reward=600, time=70, done="Такси: Красиво."),
    dict(id="m08", title="Мишени", giver="Босс", start=P(2, 0),
         sms="Тренировка. Поломай три тачки-мишени. Ствол дадим.",
         intro=["Босс: Держи пистолет."],
         stages=[dict(t="shoot", ps=[P(3, 1, 8, 0), P(3, 0, 8, 0), P(3, -1, 8, 0)], text="Уничтожь мишени")],
         reward=500, done="Босс: Меткий глаз."),
    dict(id="m09", title="Доставка пиццы", giver="Лео", start=P(-3, 1),
         sms="Три заказа, горячая пицца. 2 минуты.",
         intro=["Лео: Остывает, не тяни."],
         stages=[D(-3, -1, "Заказ 1"), D(-1, -3, "Заказ 2"), D(1, -3, "Заказ 3")],
         reward=700, time=120, done="Лео: Чаевые твои."),
    dict(id="m10", title="Разведка", giver="Босс", start=P(0, -2),
         sms="Обойди четыре точки по краям района. Пешком, 2.5 минуты.",
         intro=["Босс: Смотри по сторонам."],
         stages=[G(-3, -3, "Точка 1"), G(3, -3, "Точка 2"), G(3, 3, "Точка 3"), G(-3, 3, "Точка 4")],
         reward=600, time=150, done="Босс: Отчёт принят."),
    dict(id="m11", title="Жарко", giver="Босс", start=P(-1, 3),
         sms="Теперь серьёзнее: три звезды и уйти от погони.",
         intro=["Босс: Не дай себя поймать."],
         stages=[dict(t="evade", n=3, text="Получи три звезды")], reward=900, done="Босс: Уважаю."),
    dict(id="m12", title="Спорткар на заказ", giver="Такси", start=P(2, 2),
         sms="Клиент заказал спорткар. Он стоит на углу. Пригони по адресу.",
         intro=["Такси: Аккуратнее с краской."],
         stages=[dict(t="spawncar", kind="sports", p=P(2, 2, 8, 8), text="Сядь в спорткар"), D(-2, -2, "Пригони машину")],
         reward=1000, done="Такси: Клиент в восторге."),
    dict(id="m13", title="Спринт", giver="Лео", start=P(0, 0),
         sms="Пари на скорость: добеги до дальнего перекрёстка за 45 секунд.",
         intro=["Лео: Держи Shift!"],
         stages=[G(3, 3, "Беги!")], reward=600, time=45, done="Лео: Ты монстр."),
    dict(id="m14", title="Инкассатор", giver="Босс", start=P(-2, -1),
         sms="Мешки по всему городу. Восемь штук за 100 секунд.",
         intro=["Босс: На машине быстрее."],
         stages=[dict(t="pickup", ps=[P(-3, -2), P(-1, -3), P(1, -2), P(3, -1), P(3, 1), P(1, 3), P(-1, 3), P(-3, 2)], text="Собери мешки")],
         reward=1200, time=100, done="Босс: Хорошая добыча."),
    dict(id="m15", title="Уличные гонки", giver="Такси", start=P(0, -3),
         sms="Большая гонка. Шесть чекпоинтов, 100 секунд.",
         intro=["Такси: Все на старт!"],
         stages=[dict(t="race", ps=[P(2, -3), P(3, -1), P(3, 2), P(0, 3), P(-3, 2), P(-3, -1)], text="Проезжай чекпоинты")],
         reward=1500, time=100, done="Такси: Победа!"),
    dict(id="m16", title="Зачистка", giver="Босс", start=P(3, 3),
         sms="Пять тачек конкурентов. Сделай из них металлолом.",
         intro=["Босс: Не жалей патронов."],
         stages=[dict(t="shoot", ps=[P(-3, 2, 8, 0), P(-3, 0, 8, 0), P(-3, -2, 8, 0), P(-4, 1, 8, 0), P(-4, -1, 8, 0)], text="Уничтожь машины")],
         reward=1200, done="Босс: Чисто."),
    dict(id="m17", title="Большой побег", giver="Босс", start=P(1, -3),
         sms="Четыре звезды. Потом исчезни. Это проверка.",
         intro=["Босс: Только не попадись."],
         stages=[dict(t="evade", n=4, text="Получи четыре звезды")], reward=1800, done="Босс: Ты легенда улиц."),
    dict(id="m18", title="VIP-клиент", giver="Такси", start=P(0, 3),
         sms="VIP ждёт седан. Три адреса, 150 секунд.",
         intro=["Такси: Без царапин!"],
         stages=[dict(t="spawncar", kind="sedan", p=P(0, 3, 8, 8), text="Сядь в седан"), D(3, -3, "Адрес 1"), D(-3, -3, "Адрес 2")],
         reward=2000, time=150, done="Такси: Огромные чаевые."),
    dict(id="m19", title="Последняя работа", giver="Босс", start=P(-4, 0),
         sms="Последнее дело: угони тачку, привези на склад и оторвись от копов.",
         intro=["Босс: Всё или ничего."],
         stages=[dict(t="car", text="Угони машину"), D(3, 3, "Привези на склад"), dict(t="evade", n=2, text="Привлеки полицию")],
         reward=3000, done="Босс: Мы в расчёте."),
    dict(id="m20", title="Новый телефон", giver="Лео", start=P(0, 0),
         sms="Ты закончил все дела. Купи себе нормальный смартфон в магазине телефонов. Ты заслужил.",
         intro=["Лео: Магазин телефонов рядом."],
         stages=[dict(t="goto", p=None, shop="phone", text="Иди в магазин телефонов"),
                 dict(t="buy", item="smartphone", text="Купи смартфон")],
         reward=0, done="Лео: Теперь ты на связи. Игра пройдена!"),
]
BY_ID = {m["id"]: m for m in MISSIONS}


class MissionManager:
    def __init__(self, game):
        self.g = game
        self.active = None
        self.objective = ""
        self.targets = []            # [(x, y)] текущие цели
        self.timer = None
        self.offered = None
        self.replay = False
        self.start_node = None
        self.obj_nodes = []
        self.target_cars = []
        self.shop_pos = None

    # ---- данные ----
    def done_ids(self):
        return set(self.g.data["completed_missions"])

    def next_index(self):
        done = self.done_ids()
        for i, m in enumerate(MISSIONS):
            if m["id"] not in done:
                return i
        return None

    def available(self):
        """Что можно начать: следующая по порядку, а после финала - любая."""
        if self.g.data.get("game_complete"):
            return list(range(len(MISSIONS)))
        i = self.next_index()
        return [] if i is None else [i]

    def markers(self):
        """[(x, y, kind)] для радара: 'start' жёлтый, 'goal' белый."""
        out = []
        if self.active is None:
            i = self.next_index()
            if i is not None and not self.g.data.get("game_complete"):
                out.append((MISSIONS[i]["start"][0], MISSIONS[i]["start"][1], "start"))
        else:
            for (x, y) in self.targets:
                out.append((x, y, "goal"))
        return out

    # ---- запуск ----
    def reset(self):
        self.clear_active(silent=True)
        self.offered = None

    def start(self, idx, replay=False):
        if self.active is not None:
            return
        m = MISSIONS[idx]
        self.replay = replay
        self.active = dict(m=m, stage=0, time=m.get("time"), got=set(), phase=0, race=0, idx=idx)
        self.timer = m.get("time")
        for line in m["intro"]:
            self.g.subtitle(line, 3.0)
        self.enter_stage()

    def enter_stage(self):
        a = self.active
        st = a["m"]["stages"][a["stage"]]
        self.objective = st["text"]
        t = st["t"]
        a["got"] = set()
        a["phase"] = 0
        a["race"] = 0
        self.targets = []
        if t in ("goto", "drive"):
            if st.get("shop"):
                self.targets = [self.g.shops.pos_of(st["shop"])]
            else:
                self.targets = [st["p"]]
        elif t == "pickup":
            self.targets = list(st["ps"])
        elif t == "race":
            self.targets = [st["ps"][0]]
        elif t == "spawncar":
            x, y = st["p"]
            v = self.g.traffic.add(st["kind"], x, y, 0.0, "none", color=(1.0, 0.8, 0.1, 1))
            a["car"] = v
            self.targets = [(x, y)]
        elif t == "shoot":
            if not self.g.arsenal.has("pistol"):
                self.g.give_weapon("pistol", 40)
            for (x, y) in st["ps"]:
                v = self.g.traffic.add("sedan", x, y, 90.0, "none", color=(0.9, 0.1, 0.1, 1))
                v.is_target = True
                self.target_cars.append(v)
            self.targets = list(st["ps"])
        elif t == "buy":
            self.targets = [self.g.shops.pos_of("phone")]
        self.refresh_nodes()

    def next_stage(self):
        a = self.active
        a["stage"] += 1
        if a["stage"] >= len(a["m"]["stages"]):
            self.complete()
        else:
            self.enter_stage()

    def complete(self):
        a = self.active
        m = a["m"]
        reward = m["reward"] // 2 if self.replay else m["reward"]
        if reward:
            self.g.add_money(reward)
        if m["id"] not in self.g.data["completed_missions"]:
            self.g.data["completed_missions"].append(m["id"])
        self.g.subtitle(m["done"], 3.5)
        self.g.toast("МИССИЯ ПРОЙДЕНА: %s   +$%d" % (m["title"].upper(), reward))
        self.g.sms(m["giver"], m["done"])
        if len(self.g.data["completed_missions"]) >= len(MISSIONS):
            self.g.data["game_complete"] = True
        self.clear_active()
        self.g.save_now()

    def fail(self, reason):
        if self.active is None:
            return
        title = self.active["m"]["title"]
        self.g.toast("МИССИЯ ПРОВАЛЕНА: %s" % reason)
        self.g.subtitle("%s: %s" % (title, reason), 3.0)
        self.clear_active()

    def clear_active(self, silent=False):
        for v in self.target_cars:
            if v in self.g.traffic.vehicles and not v.wrecked:
                self.g.traffic.remove(v)
        self.target_cars = []
        self.active = None
        self.objective = ""
        self.targets = []
        self.timer = None
        self.refresh_nodes()

    # ---- маркеры в мире ----
    def refresh_nodes(self):
        for n in self.obj_nodes:
            n.removeNode()
        self.obj_nodes = []
        if self.start_node is not None:
            self.start_node.removeNode()
            self.start_node = None
        g = self.g
        if not getattr(g, "world_ready", False):
            return
        if self.active is None:
            i = self.next_index()
            if i is not None and not g.data.get("game_complete"):
                x, y = MISSIONS[i]["start"]
                self.start_node = make_marker(g.render, (1.0, 0.85, 0.1, 0.35))
                self.start_node.setPos(x, y, 0)
        else:
            for (x, y) in self.targets:
                n = make_marker(g.render, (1.0, 1.0, 1.0, 0.3), height=12.0, size=1.2)
                n.setPos(x, y, 0)
                self.obj_nodes.append(n)

    # ---- кадр ----
    def update(self, dt):
        g = self.g
        px, py = g.player_xy()
        if self.active is None:
            i = self.next_index()
            if i != self.offered:
                self.offered = i
                self.refresh_nodes()
                if i is not None and not g.data.get("game_complete"):
                    g.sms(MISSIONS[i]["giver"], MISSIONS[i]["sms"])
            if i is not None and not g.data.get("game_complete"):
                sx, sy = MISSIONS[i]["start"]
                if math.hypot(px - sx, py - sy) < 5.0:
                    self.start(i)
            return

        a = self.active
        if self.timer is not None:
            self.timer -= dt
            if self.timer <= 0:
                self.fail("время вышло")
                return
        st = a["m"]["stages"][a["stage"]]
        t = st["t"]
        veh = g.player_vehicle

        if t == "goto":
            if self.targets and math.hypot(px - self.targets[0][0], py - self.targets[0][1]) < 5.0:
                self.next_stage()
        elif t == "drive":
            if veh is not None and math.hypot(px - self.targets[0][0], py - self.targets[0][1]) < 7.0:
                self.next_stage()
        elif t == "pickup":
            left = [p for p in self.targets if math.hypot(px - p[0], py - p[1]) > 4.0]
            if len(left) != len(self.targets):
                self.targets = left
                self.refresh_nodes()
                g.toast("Осталось: %d" % len(left))
            if not left:
                self.next_stage()
        elif t == "car":
            if veh is not None:
                self.next_stage()
        elif t == "spawncar":
            if veh is not None and veh is a.get("car"):
                self.next_stage()
        elif t == "evade":
            if a["phase"] == 0 and g.wanted.level >= st["n"]:
                a["phase"] = 1
                self.objective = "Оторвись от полиции"
            elif a["phase"] == 1 and g.wanted.level == 0:
                self.next_stage()
        elif t == "shoot":
            alive = [v for v in self.target_cars if not v.wrecked and v in g.traffic.vehicles]
            self.targets = [(v.x, v.y) for v in alive]
            if len(alive) != len(a["got"]):
                a["got"] = set(range(len(alive)))
                self.refresh_nodes()
            if not alive:
                self.target_cars = []
                self.next_stage()
        elif t == "race":
            pts = st["ps"]
            k = a["race"]
            if veh is not None and math.hypot(px - pts[k][0], py - pts[k][1]) < 9.0:
                k += 1
                a["race"] = k
                if k >= len(pts):
                    self.next_stage()
                else:
                    self.targets = [pts[k]]
                    self.refresh_nodes()
                    g.toast("Чекпоинт %d/%d" % (k, len(pts)))
        elif t == "buy":
            if g.data.get("phone") == "smart":
                self.next_stage()
