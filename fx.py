"""Постобработка (свечение/bloom, затенение углов AO). Если видеокарта не тянет - тихо отключается."""


class PostFX:
    def __init__(self, game):
        self.game = game
        self.filters = None
        self.state = None
        self.failed = False

    def apply(self, bloom, ao):
        if self.failed:
            return
        want = (bool(bloom), bool(ao))
        if want == self.state:
            return
        try:
            if not (bloom or ao):
                self.suspend()
            else:
                if self.filters is None:
                    from direct.filter.CommonFilters import CommonFilters
                    self.filters = CommonFilters(self.game.win, self.game.cam)
                f = self.filters
                if bloom:
                    f.setBloom(blend=(0.3, 0.4, 0.3, 0.0), mintrigger=0.62, maxtrigger=1.0,
                               desat=0.6, intensity=1.1, size="medium")
                else:
                    f.delBloom()
                if ao:
                    f.setAmbientOcclusion(numsamples=16, radius=0.07, amount=1.6, strength=0.012,
                                          falloff=0.0000007)
                else:
                    f.delAmbientOcclusion()
            self.state = want
        except Exception as e:
            print("Постобработка отключена:", e)
            self.failed = True
            self.suspend()

    def suspend(self):
        """Выключить (например, при выходе в меню), не помечая как сбой."""
        if self.filters is not None:
            try:
                self.filters.cleanup()
            except Exception:
                pass
            self.filters = None
        self.state = None
