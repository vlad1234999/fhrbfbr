"""Видео на весь экран через CardMaker + MovieTexture (заставка и вступительный ролик новой игры).
Пропуск: Пробел, Enter, Esc или клик. После показа все ресурсы видео освобождаются (иначе игра потом лагает)."""
import gc
import os

from direct.gui.OnscreenText import OnscreenText
from direct.showbase.DirectObject import DirectObject
from panda3d.core import (AudioSound, CardMaker, Filename, KeyboardButton, MouseButton, MovieTexture,
                          NodePath, TextNode, Texture)

INTRO_CANDIDATES = ("assets/intro.mp4", "assets/intro.webm", "assets/intro.avi")


def find_intro():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    for rel in INTRO_CANDIDATES:
        path = os.path.join(base_dir, rel)
        if os.path.isfile(path):
            return path
    return None


class Intro(DirectObject):
    def __init__(self, game, path, on_done, hint="ПРОБЕЛ - ПРОПУСТИТЬ"):
        super().__init__()
        self.game = game
        self.on_done = on_done
        self.finished = False
        self.tex = None
        self.sound = None
        self.card = None
        self.hint = None
        self.task_name = "intro_watch_%d" % id(self)
        try:
            fn = Filename.fromOsSpecific(path)
            tex = MovieTexture("movie")
            if not tex.read(fn):
                raise IOError("не удалось открыть видео " + path)
            self.tex = tex
            tex.setMagfilter(Texture.FTLinear)
            tex.setMinfilter(Texture.FTLinear)
            # звук идёт потоком из того же файла, видео подстраивается под звук
            self.sound = game.loader.loadMusic(fn)
            tex.synchronizeTo(self.sound)

            game.setBackgroundColor(0, 0, 0)
            vw, vh = tex.getVideoWidth(), tex.getVideoHeight()
            vid_aspect = (float(vw) / vh) if vw and vh else 16.0 / 9.0
            win_aspect = game.getAspectRatio()
            if win_aspect > vid_aspect:
                hx, hy = vid_aspect / win_aspect, 1.0
            else:
                hx, hy = 1.0, win_aspect / vid_aspect
            cm = CardMaker("movie_card")
            cm.setFrame(-hx, hx, -hy, hy)
            cm.setUvRange(tex)
            self.card = NodePath(cm.generate())
            self.card.reparentTo(game.render2d)
            self.card.setTexture(tex)
            self.card.setBin("fixed", 100)
            self.card.setDepthTest(False)
            self.card.setDepthWrite(False)

            if hint:
                self.hint = OnscreenText(text=hint, parent=game.a2dBottomRight, pos=(-0.06, 0.06), scale=0.045,
                                         fg=(1, 1, 1, 0.8), shadow=(0, 0, 0, 0.8), align=TextNode.ARight,
                                         font=getattr(game, "font", None))
                self.hint.setBin("fixed", 101)

            self.sound.play()
            for key in ("space", "enter", "escape", "mouse1"):
                self.accept(key, self.skip)
            game.taskMgr.add(self.watch, self.task_name)
        except Exception as e:
            print("Видео не воспроизвести:", e)
            self.finish()

    def skip(self):
        if self.sound is not None and self.sound.getTime() > 0.4:
            self.finish()

    def watch(self, task):
        if self.finished:
            return task.done
        mw = self.game.mouseWatcherNode
        if task.time > 0.4 and (mw.isButtonDown(KeyboardButton.space()) or mw.isButtonDown(KeyboardButton.enter())
                                or mw.isButtonDown(KeyboardButton.escape())):
            self.finish()
            return task.done
        if self.hint is not None and task.time > 7.0:
            self.hint.destroy()
            self.hint = None
        if self.sound.status() != AudioSound.PLAYING and task.time > 0.5:
            self.finish()
            return task.done
        return task.cont

    def finish(self):
        if self.finished:
            return
        self.finished = True
        self.ignoreAll()
        self.game.taskMgr.remove(self.task_name)
        try:
            if self.sound is not None:
                self.sound.stop()
            if self.tex is not None:
                try:
                    self.tex.stop()
                except Exception:
                    pass
            if self.card is not None:
                self.card.clearTexture()
                self.card.removeNode()
            if self.hint is not None:
                self.hint.destroy()
        except Exception as e:
            print("Очистка видео:", e)
        self.card = self.hint = None
        self.tex = None
        self.sound = None
        gc.collect()
        self.on_done()
