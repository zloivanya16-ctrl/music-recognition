from array import array
import asyncio
from collections import deque
import ctypes
from datetime import datetime
import json
import math
import msvcrt
import os
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import comtypes
import psutil
from pycaw.pycaw import AudioUtilities
import requests
import uiautomation as auto
from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as MediaManager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
)

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "MusicRecognition")
LOG_PATH = os.path.join(DATA_DIR, "music_recognition.log")
CRASH_LOG_PATH = os.path.join(DATA_DIR, "crash.log")
LOCK_FILE = os.path.join(DATA_DIR, "app.lock")
PID_FILE = os.path.join(DATA_DIR, "app.pid")
YANDEX_MUSIC_EXE = os.path.expandvars(r"%LOCALAPPDATA%\Programs\YandexMusic\Яндекс Музыка.exe")
SPOTIFY_EXE = os.path.expandvars(r"%APPDATA%\Spotify\Spotify.exe")

# Win32 Media & Volume Virtual Keys
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002

# Spotify search queries for genre/mood waves
SPOTIFY_VIBE_QUERIES = {
    "user:onyourwave": "микс дня",
    "genre:rock": "рок микс",
    "genre:rap": "рэп микс",
    "genre:pop": "поп хиты",
    "genre:electronics": "электроника микс",
    "genre:metal": "метал микс",
    "genre:classical": "классическая музыка",
    "genre:jazz": "джаз",
    "mood:sad": "грустная музыка",
    "mood:fun": "веселая музыка",
    "mood:calm": "спокойная музыка",
    "mood:energetic": "бодрая музыка",
}

# Exact standalone commands mapped to (action, min_word_confidence)
EXACT_COMMAND_MAP = {
    # Track navigation
    "дальше": ("next", 0.78),
    "пропусти": ("next", 0.80),
    "следующий трек": ("next", 0.75),
    "трек дальше": ("next", 0.75),
    "музыка дальше": ("next", 0.75),
    "назад": ("prev", 0.78),
    "прошлый трек": ("prev", 0.75),
    "предыдущий трек": ("prev", 0.75),
    "трек назад": ("prev", 0.75),
    "музыка назад": ("prev", 0.75),
    "сначала": ("restart", 0.80),
    "заново": ("restart", 0.80),
    "в начало": ("restart", 0.78),
    "перемотай в начало": ("restart", 0.75),
    "перемотай вперед": ("seek_fwd", 0.75),
    "перемотай назад": ("seek_back", 0.75),
    # Playback state
    "пауза": ("pause", 0.78),
    "стоп": ("pause", 0.85),
    "на паузу": ("pause", 0.75),
    "поставь паузу": ("pause", 0.75),
    "поставь на паузу": ("pause", 0.75),
    "останови музыку": ("pause", 0.75),
    "музыка пауза": ("pause", 0.75),
    "музыка стоп": ("pause", 0.75),
    "продолжить": ("play", 0.55),
    "продолжи": ("play", 0.55),
    "продолжай": ("play", 0.55),
    "продолжать": ("play", 0.55),
    "продолжаем": ("play", 0.58),
    "продолжим": ("play", 0.58),
    "продолжил": ("play", 0.62),
    "продолжу": ("play", 0.62),
    "продолжить музыку": ("play", 0.55),
    "продолжи музыку": ("play", 0.55),
    "продолжай музыку": ("play", 0.55),
    "возобнови": ("play", 0.65),
    "возобновить": ("play", 0.65),
    "сними с паузы": ("play", 0.65),
    "убери паузу": ("play", 0.65),
    "играй": ("play", 0.80),
    "плей": ("play", 0.78),
    "включи музыку": ("play", 0.72),
    # Volume
    "громче": ("vol_up", 0.78),
    "погромче": ("vol_up", 0.78),
    "сделай громче": ("vol_up", 0.75),
    "сделай погромче": ("vol_up", 0.75),
    "прибавь громкость": ("vol_up", 0.75),
    "прибавь звук": ("vol_up", 0.75),
    "тише": ("vol_down", 0.78),
    "потише": ("vol_down", 0.78),
    "сделай тише": ("vol_down", 0.75),
    "сделай потише": ("vol_down", 0.75),
    "убавь громкость": ("vol_down", 0.75),
    "убавь звук": ("vol_down", 0.75),
    "без звука": ("mute", 0.78),
    "выключи звук": ("mute", 0.75),
    "убери звук": ("mute", 0.75),
    "верни звук": ("unmute", 0.75),
    "включи звук": ("unmute", 0.75),
    # Reactions & modes
    "лайк": ("like", 0.85),
    "поставь лайк": ("like", 0.75),
    "нравится": ("like", 0.80),
    "мне нравится": ("like", 0.75),
    "дизлайк": ("dislike", 0.82),
    "поставь дизлайк": ("dislike", 0.75),
    "не нравится": ("dislike", 0.78),
    "повтор": ("repeat", 0.82),
    "на повтор": ("repeat", 0.75),
    "повторяй": ("repeat", 0.80),
    "повторяй трек": ("repeat", 0.75),
    "перемешай": ("shuffle", 0.80),
    "перемешать": ("shuffle", 0.80),
    "вперемешку": ("shuffle", 0.80),
    # Waves & presets
    "моя волна": ("vibe:user:onyourwave", 0.72),
    "включи мою волну": ("vibe:user:onyourwave", 0.68),
    "поставь мою волну": ("vibe:user:onyourwave", 0.68),
    "включи волну": ("vibe:user:onyourwave", 0.72),
    "включи рок": ("vibe:genre:rock", 0.72),
    "включи рэп": ("vibe:genre:rap", 0.72),
    "включи поп": ("vibe:genre:pop", 0.72),
    "включи попсу": ("vibe:genre:pop", 0.72),
    "включи электронику": ("vibe:genre:electronics", 0.72),
    "включи метал": ("vibe:genre:metal", 0.72),
    "включи металл": ("vibe:genre:metal", 0.72),
    "включи классику": ("vibe:genre:classical", 0.72),
    "включи джаз": ("vibe:genre:jazz", 0.72),
    "включи грустную": ("vibe:mood:sad", 0.72),
    "включи грустную музыку": ("vibe:mood:sad", 0.70),
    "включи веселую": ("vibe:mood:fun", 0.72),
    "включи веселую музыку": ("vibe:mood:fun", 0.70),
    "включи спокойную": ("vibe:mood:calm", 0.72),
    "включи спокойную музыку": ("vibe:mood:calm", 0.70),
    "включи бодрую": ("vibe:mood:energetic", 0.72),
    "включи бодрую музыку": ("vibe:mood:energetic", 0.70),
    "включи любимые": ("open_collection", 0.72),
    "включи любимые треки": ("open_collection", 0.70),
    "включи мои лайки": ("open_collection", 0.70),
    "включи мою музыку": ("open_collection", 0.70),
    # Player switcher (optional if both open at once)
    "режим спотифай": ("set_player:spotify", 0.70),
    "переключи на спотифай": ("set_player:spotify", 0.70),
    "режим яндекс": ("set_player:yandex", 0.70),
    "переключи на яндекс": ("set_player:yandex", 0.70),
    "автоматический режим": ("set_player:auto", 0.72),
    "режим авто": ("set_player:auto", 0.72),
    "любой плеер": ("set_player:auto", 0.72),
    # Now playing announcement
    "что играет": ("what_plays", 0.72),
    "что сейчас играет": ("what_plays", 0.68),
    "какой трек": ("what_plays", 0.72),
    "что за трек": ("what_plays", 0.72),
    "что за песня": ("what_plays", 0.72),
    "кто поет": ("what_plays", 0.72),
    "название трека": ("what_plays", 0.72),
}

# Prefix triggers for dynamic commands
TRACK_SEARCH_PREFIXES = (
    "включи трек ",
    "включить трек ",
    "включи песню ",
    "включить песню ",
    "включи музыку ",
    "поставь трек ",
    "поставь песню ",
    "найди трек ",
    "найди песню ",
    "сыграй трек ",
    "сыграй песню ",
)
ARTIST_SEARCH_PREFIXES = (
    "включи группу ",
    "включить группу ",
    "включи исполнителя ",
    "поставь группу ",
    "поставь исполнителя ",
)
BARE_PLAY_PREFIXES = (
    "включи ",
    "включить ",
    "поставь ",
    "найди ",
    "сыграй ",
)
WAIT_FOR_TITLE_TRIGGERS = {
    "включи трек": "track",
    "включить трек": "track",
    "включи песню": "track",
    "включить песню": "track",
    "поставь трек": "track",
    "поставь песню": "track",
    "найди трек": "track",
    "включи группу": "artist",
    "включи исполнителя": "artist",
}
VOLUME_PREFIXES = (
    "поставь громкость на ",
    "поставь громкость ",
    "сделай громкость на ",
    "сделай громкость ",
    "громкость на ",
    "громкость ",
)
NON_MUSIC_WORDS = {
    "свет", "лампу", "лампочку", "комп", "компьютер", "микрофон", "демку",
    "экран", "телевизор", "чайник", "вентилятор", "кондиционер", "игру",
    "дискорд", "камеру", "вебку", "запись", "трансляцию", "обратно",
    "звук", "погромче", "потише", "тише", "громче",
}
LONG_PHRASE_STARTS = ("включи", "включить", "поставь", "найди", "громкость", "сыграй", "моя")

RU_NUMBERS = {
    "ноль": 0, "один": 1, "одну": 1, "два": 2, "две": 2, "три": 3, "четыре": 4,
    "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10,
    "одиннадцать": 11, "двенадцать": 12, "тринадцать": 13, "четырнадцать": 14,
    "пятнадцать": 15, "шестнадцать": 16, "семнадцать": 17, "восемнадцать": 18,
    "девятнадцать": 19, "двадцать": 20, "тридцать": 30, "сорок": 40,
    "пятьдесят": 50, "шестьдесят": 60, "семьдесят": 70, "восемьдесят": 80,
    "девяносто": 90, "сто": 100,
    "минимум": 10, "максимум": 100, "всю": 100, "полную": 100, "половину": 50,
}

_lock_fd = None


def parse_russian_volume(text: str):
    """Parse volume percent 0..100 from spoken Russian words (1..10 scales x10)."""
    cleaned = text.strip().lower().replace("ё", "е")
    cleaned = re.sub(r"\b(процентов|процента|процент|на)\b", " ", cleaned).strip()
    if not cleaned:
        return None
    if cleaned.isdigit():
        val = int(cleaned)
        return val * 10 if 1 <= val <= 10 else max(0, min(100, val))

    words = cleaned.split()
    total = 0
    matched = False
    for w in words:
        if w in RU_NUMBERS:
            total += RU_NUMBERS[w]
            matched = True
        else:
            return None
    if not matched:
        return None
    if 1 <= total <= 10 and len(words) == 1 and words[0] not in ("минимум",):
        return total * 10
    return max(0, min(100, total))


def trim_ram():
    """Release unused initialization pages from working set RAM (64-bit safe)."""
    try:
        k32 = ctypes.windll.kernel32
        k32.K32EmptyWorkingSet.argtypes = [ctypes.c_void_p]
        k32.K32EmptyWorkingSet(ctypes.c_void_p(-1))
    except Exception:
        pass


def ensure_single_instance() -> bool:
    """Use one per-user lock for both the tray app and the headless listener."""
    global _lock_fd
    os.makedirs(DATA_DIR, exist_ok=True)
    lock = open(LOCK_FILE, "a+b")
    try:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock.close()
        return False
    _lock_fd = lock
    with open(PID_FILE, "w", encoding="utf-8") as pid_file:
        pid_file.write(str(os.getpid()))
    return True


def is_process_running(exe_lower: str) -> bool:
    try:
        return any((p.info["name"] or "").lower() == exe_lower for p in psutil.process_iter(["name"]))
    except Exception:
        return False


def ensure_player_running(player: str):
    try:
        if player == "spotify":
            if os.path.exists(SPOTIFY_EXE) and not is_process_running("spotify.exe"):
                subprocess.Popen([SPOTIFY_EXE], close_fds=True)
        else:
            if os.path.exists(YANDEX_MUSIC_EXE) and not is_process_running("яндекс музыка.exe"):
                subprocess.Popen([YANDEX_MUSIC_EXE, "--force-renderer-accessibility"], close_fds=True)
    except Exception:
        pass


def press_vk(vk_code: int, times: int = 1):
    user32 = ctypes.windll.user32
    for _ in range(times):
        user32.keybd_event(vk_code, 0, KEYEVENTF_EXTENDEDKEY, 0)
        user32.keybd_event(vk_code, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)


def rotate_log():
    """Keep music_recognition.log compact by trimming older lines if it exceeds 512 KB."""
    try:
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 512 * 1024:
            with open(LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
                tail = f.readlines()[-400:]
            with open(LOG_PATH, "w", encoding="utf-8", errors="replace") as f:
                f.writelines(tail)
    except Exception:
        pass


def log_event(msg: str):
    ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    line = f"[{ts}] {msg}\n"
    try:
        with open(LOG_PATH, "a", encoding="utf-8", errors="replace") as f:
            f.write(line)
    except Exception:
        pass
    try:
        safe_str = line.encode("ascii", errors="replace").decode("ascii")
        sys.stdout.write(safe_str)
        sys.stdout.flush()
    except Exception:
        pass


class AppVolumeController:
    """Perceptual (exponential) per-app Windows Audio Mixer volume for Spotify.exe or Яндекс Музыка.exe."""

    @staticmethod
    def _lin_to_pct(lin: float) -> int:
        lin = max(0.0, min(1.0, float(lin)))
        return int(round(math.sqrt(lin) * 100.0))

    @staticmethod
    def _pct_to_lin(pct: int) -> float:
        pct = max(0, min(100, int(pct)))
        return (pct / 100.0) ** 2.0

    def _with_sessions(self, player: str, fn):
        needle = "spotify" if player == "spotify" else "яндекс музыка"
        comtypes.CoInitialize()
        try:
            vols = []
            for s in AudioUtilities.GetAllSessions():
                if s.Process and needle in (s.Process.name() or "").lower():
                    vols.append(s.SimpleAudioVolume)
            if vols:
                return fn(vols)
        except Exception:
            pass
        finally:
            try:
                comtypes.CoUninitialize()
            except Exception:
                pass
        return None

    def step_percent(self, player: str, delta_pct: int) -> int:
        def _do(vols):
            cur_pct = self._lin_to_pct(vols[0].GetMasterVolume())
            if delta_pct > 0 and vols[0].GetMute():
                for v in vols:
                    v.SetMute(0, None)
            nxt_pct = max(5, min(100, cur_pct + delta_pct))
            lin = self._pct_to_lin(nxt_pct)
            for v in vols:
                v.SetMasterVolume(lin, None)
            return nxt_pct

        res = self._with_sessions(player, _do)
        return res if res is not None else -1

    def set_percent(self, player: str, pct: int) -> int:
        pct = max(0, min(100, int(pct)))

        def _do(vols):
            lin = self._pct_to_lin(pct)
            for v in vols:
                v.SetMute(0 if pct > 0 else 1, None)
                v.SetMasterVolume(lin, None)
            return pct

        res = self._with_sessions(player, _do)
        return res if res is not None else pct

    def set_mute(self, player: str, muted: bool):
        def _do(vols):
            for v in vols:
                v.SetMute(1 if muted else 0, None)
            return True

        self._with_sessions(player, _do)

    def get_percent(self, player: str) -> int:
        res = self._with_sessions(player, lambda vols: self._lin_to_pct(vols[0].GetMasterVolume()))
        return res if res is not None else 100


class SpotifyUIController:
    """Controls Spotify Desktop natively via spotify: protocol URIs and CEF UIA (zero API keys)."""

    def __init__(self):
        self._lock = threading.Lock()

    @staticmethod
    def _find_spotify_hwnd():
        sp_pids = {
            p.pid
            for p in psutil.process_iter(["name"])
            if (p.info["name"] or "").lower() == "spotify.exe"
        }
        if not sp_pids:
            return None
        user32 = ctypes.windll.user32
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        found = [None]

        def cb(hwnd, lparam):
            if user32.IsWindowVisible(hwnd):
                pid = ctypes.c_ulong()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value in sp_pids:
                    cls = ctypes.create_unicode_buffer(64)
                    user32.GetClassNameW(hwnd, cls, 64)
                    if cls.value == "Chrome_WidgetWin_1":
                        found[0] = hwnd
                        return False
            return True

        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return found[0]

    @staticmethod
    def _wake_accessibility(hwnd):
        user32 = ctypes.windll.user32
        user32.SendMessageTimeoutW(hwnd, 0x003D, 0, -4, 0x0002, 400, None)

    def _get_buttons(self, hwnd):
        self._wake_accessibility(hwnd)
        w = auto.ControlFromHandle(hwnd)
        uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
        cond = uia.CreatePropertyCondition(
            auto.PropertyId.ControlTypeProperty, auto.ControlType.ButtonControl
        )
        return w.Element.FindAll(4, cond)

    @staticmethod
    def _find_content_start(arr) -> int:
        for i in range(arr.Length):
            n = (arr.GetElement(i).CurrentName or "").lower()
            if "полноэкранный режим" in n or "full screen" in n:
                return i + 1
        return min(28, arr.Length)

    def open_uri(self, uri: str):
        ensure_player_running("spotify")
        subprocess.Popen([SPOTIFY_EXE, f"--protocol-uri={uri}"], close_fds=True)

    def search_and_play(self, query: str, mode: str = "track") -> str:
        """Open native Spotify search (spotify:search:<query>) and invoke the Top Result Play button."""
        with self._lock:
            try:
                with auto.UIAutomationInitializerInThread():
                    user32 = ctypes.windll.user32
                    prev_hwnd = user32.GetForegroundWindow()

                    # Snapshot current page content marker before navigating so we detect fresh results
                    old_marker = ""
                    hwnd0 = self._find_spotify_hwnd()
                    if hwnd0:
                        try:
                            arr0 = self._get_buttons(hwnd0)
                            cs0 = self._find_content_start(arr0)
                            old_marker = "|".join(
                                (arr0.GetElement(k).CurrentName or "")
                                for k in range(cs0, min(cs0 + 4, arr0.Length))
                            )
                        except Exception:
                            pass

                    encoded = urllib.parse.quote(query)
                    self.open_uri(f"spotify:search:{encoded}")

                    # Wait up to 4.5s for search page to render new results
                    deadline = time.perf_counter() + 4.5
                    hwnd = None
                    invoked = False
                    played_label = query
                    time.sleep(0.9)

                    while time.perf_counter() < deadline and not invoked:
                        try:
                            hwnd = self._find_spotify_hwnd()
                            if hwnd:
                                arr = self._get_buttons(hwnd)
                                if arr.Length > 25:
                                    cs = self._find_content_start(arr)
                                    cur_marker = "|".join(
                                        (arr.GetElement(k).CurrentName or "")
                                        for k in range(cs, min(cs + 4, arr.Length))
                                    )
                                    if cur_marker and (cur_marker != old_marker or time.perf_counter() > deadline - 2.2):
                                        # Prefer exact top-result "Слушать" or "Включить трек ..."
                                        for i in range(cs, min(cs + 12, arr.Length)):
                                            el = arr.GetElement(i)
                                            name = (el.CurrentName or "").strip()
                                            if name in ("Слушать", "Play") or name.startswith("Включить трек ") or name.startswith("Слушать плейлист "):
                                                btn = auto.ButtonControl(element=el)
                                                try:
                                                    btn.GetInvokePattern().Invoke()
                                                except Exception:
                                                    # Stale element or transient COM error; retry on next tick
                                                    break
                                                invoked = True
                                                if i >= 2:
                                                    prev_n = arr.GetElement(i - 2).CurrentName or ""
                                                    if "контекстное меню:" in prev_n.lower():
                                                        played_label = prev_n.split(":", 1)[1].strip()
                                                break
                        except Exception:
                            pass
                        if not invoked:
                            time.sleep(0.25)

                    if prev_hwnd and prev_hwnd != hwnd:
                        time.sleep(0.25)
                        try:
                            user32.SetForegroundWindow(prev_hwnd)
                        except Exception:
                            pass
                    return played_label if invoked else f"Не удалось запустить «{query}»"
            except Exception as e:
                log_event(f"⚠ Spotify search_and_play: {e}")
                return f"Ошибка Spotify: {e}"

    def open_collection_and_play(self):
        with self._lock:
            try:
                with auto.UIAutomationInitializerInThread():
                    user32 = ctypes.windll.user32
                    prev_hwnd = user32.GetForegroundWindow()
                    self.open_uri("spotify:collection:tracks")
                    time.sleep(1.4)
                    hwnd = self._find_spotify_hwnd()
                    if hwnd:
                        arr = self._get_buttons(hwnd)
                        cs = self._find_content_start(arr)
                        for i in range(cs, min(cs + 12, arr.Length)):
                            el = arr.GetElement(i)
                            n = (el.CurrentName or "").strip()
                            if n in ("Слушать", "Play") or n.startswith("Слушать плейлист") or n.startswith("Включить трек"):
                                auto.ButtonControl(element=el).GetInvokePattern().Invoke()
                                break
                    if prev_hwnd and prev_hwnd != hwnd:
                        time.sleep(0.25)
                        try:
                            user32.SetForegroundWindow(prev_hwnd)
                        except Exception:
                            pass
            except Exception as e:
                log_event(f"⚠ Spotify коллекция: {e}")

    def click_player_bar(self, keywords: tuple) -> bool:
        """Click Like / Shuffle / Repeat in Spotify bottom player bar (between 'Сейчас играет' and 'полноэкранный')."""
        with self._lock:
            try:
                with auto.UIAutomationInitializerInThread():
                    hwnd = self._find_spotify_hwnd()
                    if not hwnd:
                        return False
                    arr = self._get_buttons(hwnd)
                    bar_start = 0
                    bar_end = arr.Length
                    for i in range(arr.Length):
                        n = (arr.GetElement(i).CurrentName or "").lower()
                        if "сейчас играет" in n or "now playing" in n:
                            bar_start = i
                        elif "полноэкранный режим" in n or "full screen" in n:
                            bar_end = i + 1
                            break
                    for i in range(bar_start, bar_end):
                        el = arr.GetElement(i)
                        n = (arr.GetElement(i).CurrentName or "").lower()
                        if any(k.lower() in n for k in keywords):
                            auto.ButtonControl(element=el).GetInvokePattern().Invoke()
                            return True
                    return False
            except Exception as e:
                log_event(f"⚠ Spotify кнопка плеера: {e}")
                return False


class YandexMusicUIController:
    """Controls Yandex Music Desktop via deeplinks, public search API, and UIA InvokePattern."""

    def __init__(self):
        self._lock = threading.Lock()
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": "Yandex-Music-API"})

    @staticmethod
    def _find_ym_hwnd():
        ym_pids = {
            p.pid
            for p in psutil.process_iter(["name"])
            if (p.info["name"] or "").lower() == "яндекс музыка.exe"
        }
        if not ym_pids:
            return None
        user32 = ctypes.windll.user32
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        found = [None]

        def cb(hwnd, lparam):
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in ym_pids:
                cls = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, cls, 64)
                if cls.value == "Chrome_WidgetWin_1":
                    if user32.GetWindowTextLengthW(hwnd) > 0:
                        found[0] = hwnd
                        return False
            return True

        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return found[0]

    def _get_buttons(self, hwnd):
        w = auto.ControlFromHandle(hwnd)
        uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
        cond = uia.CreatePropertyCondition(
            auto.PropertyId.ControlTypeProperty, auto.ControlType.ButtonControl
        )
        return w.Element.FindAll(4, cond)

    def open_deeplink(self, uri: str):
        ensure_player_running("yandex")
        subprocess.Popen([YANDEX_MUSIC_EXE, uri], close_fds=True)

    def play_vibe(self, seeds: str):
        user32 = ctypes.windll.user32
        prev_hwnd = user32.GetForegroundWindow()
        self.open_deeplink(f"yandexmusic://play-vibe?seeds={seeds}")
        if prev_hwnd:
            time.sleep(0.5)
            try:
                user32.SetForegroundWindow(prev_hwnd)
            except Exception:
                pass

    def open_collection_and_play(self):
        with self._lock:
            try:
                with auto.UIAutomationInitializerInThread():
                    user32 = ctypes.windll.user32
                    prev_hwnd = user32.GetForegroundWindow()
                    self.open_deeplink("yandexmusic://collection")
                    time.sleep(1.5)
                    hwnd = self._find_ym_hwnd()
                    if hwnd:
                        arr = self._get_buttons(hwnd)
                        for i in range(arr.Length):
                            el = arr.GetElement(i)
                            if el.CurrentName in ("Воспроизведение", "Слушать"):
                                auto.ButtonControl(element=el).GetInvokePattern().Invoke()
                                break
                    if prev_hwnd and prev_hwnd != hwnd:
                        time.sleep(0.2)
                        try:
                            user32.SetForegroundWindow(prev_hwnd)
                        except Exception:
                            pass
            except Exception as e:
                log_event(f"⚠ Ошибка открытия коллекции YM: {e}")

    def search_and_play(self, query: str, mode: str = "track") -> str:
        try:
            search_type = "all" if mode == "auto" else mode
            r = self._session.get(
                "https://api.music.yandex.net/search",
                params={"type": search_type, "text": query, "page": 0},
                timeout=4.0,
            )
            if r.status_code != 200:
                return f"Ошибка поиска ({r.status_code})"
            res = r.json().get("result", {})

            if mode == "artist":
                artists = res.get("artists", {}).get("results", [])
                if not artists:
                    return f"Исполнитель «{query}» не найден"
                art = artists[0]
                self.play_vibe(f"artist:{art.get('id')}")
                return f"Волна по исполнителю: {art.get('name', query)}"

            best = res.get("best", {})
            if mode == "auto" and best.get("type") == "artist":
                art = best.get("result", {})
                if art.get("id"):
                    self.play_vibe(f"artist:{art.get('id')}")
                    return f"Волна по исполнителю: {art.get('name', query)}"

            tracks = res.get("tracks", {}).get("results", [])
            if not tracks and mode != "all":
                r2 = self._session.get(
                    "https://api.music.yandex.net/search",
                    params={"type": "all", "text": query, "page": 0},
                    timeout=4.0,
                )
                if r2.status_code == 200:
                    res2 = r2.json().get("result", {})
                    tracks = res2.get("tracks", {}).get("results", [])
                    if not tracks and res2.get("artists", {}).get("results"):
                        art = res2["artists"]["results"][0]
                        self.play_vibe(f"artist:{art.get('id')}")
                        return f"Волна по исполнителю: {art.get('name', query)}"

            if not tracks:
                return f"Трек «{query}» не найден"

            tr = tracks[0]
            track_id = tr.get("id")
            albums = tr.get("albums", [])
            if not track_id or not albums:
                return f"Трек «{query}» недоступен"
            album_id = albums[0].get("id")
            title = tr.get("title", query)
            artists_str = ", ".join(a.get("name", "") for a in tr.get("artists", []))
            label = f"{artists_str} — {title}" if artists_str else title

            ok = self._open_track_and_invoke_play(album_id, track_id, expected_title=title)
            if not ok:
                self.play_vibe(f"track:{track_id}")
            return label
        except Exception as e:
            return f"Ошибка поиска: {e}"

    def _open_track_and_invoke_play(self, album_id, track_id, expected_title: str = "") -> bool:
        with self._lock:
            try:
                with auto.UIAutomationInitializerInThread():
                    user32 = ctypes.windll.user32
                    prev_hwnd = user32.GetForegroundWindow()
                    self.open_deeplink(f"yandexmusic://album/{album_id}/track/{track_id}")

                    title_tokens = [w for w in re.findall(r"[a-zа-яё0-9]+", expected_title.lower()) if len(w) >= 3]
                    check_word = title_tokens[0] if title_tokens else ""

                    nav_deadline = time.perf_counter() + 3.5
                    hwnd = None
                    time.sleep(0.5)
                    while time.perf_counter() < nav_deadline:
                        hwnd = self._find_ym_hwnd()
                        if hwnd:
                            n = user32.GetWindowTextLengthW(hwnd)
                            buf = ctypes.create_unicode_buffer(n + 1)
                            user32.GetWindowTextW(hwnd, buf, n + 1)
                            if not check_word or check_word in buf.value.lower():
                                break
                        time.sleep(0.15)

                    time.sleep(0.35)

                    deadline = time.perf_counter() + 3.0
                    invoked = False
                    while time.perf_counter() < deadline and not invoked:
                        hwnd = self._find_ym_hwnd()
                        if hwnd:
                            arr = self._get_buttons(hwnd)
                            for i in range(arr.Length - 1, -1, -1):
                                if arr.GetElement(i).CurrentName == "Закрыть":
                                    for j in range(i + 1, min(i + 6, arr.Length)):
                                        nxt = arr.GetElement(j)
                                        if nxt.CurrentName in ("Воспроизведение", "Слушать"):
                                            auto.ButtonControl(element=nxt).GetInvokePattern().Invoke()
                                            invoked = True
                                            break
                                        if nxt.CurrentName == "Пауза":
                                            invoked = True
                                            break
                                    if invoked:
                                        break
                        if not invoked:
                            time.sleep(0.25)

                    if prev_hwnd and prev_hwnd != hwnd:
                        time.sleep(0.2)
                        try:
                            user32.SetForegroundWindow(prev_hwnd)
                        except Exception:
                            pass
                    return invoked
            except Exception as e:
                log_event(f"⚠ Ошибка запуска трека YM через UIA: {e}")
                return False

    def click_player_bar(self, button_names: tuple) -> bool:
        with self._lock:
            try:
                with auto.UIAutomationInitializerInThread():
                    hwnd = self._find_ym_hwnd()
                    if not hwnd:
                        return False
                    arr = self._get_buttons(hwnd)
                    anchor = -1
                    for i in range(arr.Length - 1, -1, -1):
                        if arr.GetElement(i).CurrentName == "Плеер на весь экран":
                            anchor = i
                            break
                    start_idx = anchor if anchor != -1 else max(0, arr.Length - 14)
                    for i in range(start_idx, arr.Length):
                        el = arr.GetElement(i)
                        name = (el.CurrentName or "").strip()
                        if any(target.lower() in name.lower() for target in button_names):
                            auto.ButtonControl(element=el).GetInvokePattern().Invoke()
                            return True
                    return False
            except Exception as e:
                log_event(f"⚠ UIA кнопка плеера YM: {e}")
                return False


def player_service(app_id: str):
    normalized = re.sub(r"[\W_]+", "", app_id.casefold())
    if "spotify" in normalized:
        return "spotify"
    if "yandexmusic" in normalized or "яндексмузыка" in normalized:
        return "yandex"
    return None


def player_label(app_id: str) -> str:
    labels = {"spotify": "Spotify", "yandex": "Яндекс.Музыка"}
    return labels.get(app_id) or labels.get(player_service(app_id)) or os.path.basename(app_id) or "Windows"


MEDIA_ACTIONS = {
    "next": "Следующий трек",
    "prev": "Предыдущий трек",
    "restart": "В начало трека",
    "seek_fwd": "Перемотка +15 сек",
    "seek_back": "Перемотка −15 сек",
    "pause": "Пауза",
    "play": "Воспроизведение",
    "toggle": "Воспроизведение / пауза",
    "shuffle": "Случайный порядок",
}


class NativeMediaController:
    """Windows media sessions, with optional Spotify or Yandex Music targeting."""

    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.command_lock = asyncio.Lock()
        threading.Thread(target=self._run_loop, daemon=True).start()

    def _run_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    @staticmethod
    def _playback_status(session):
        try:
            return session.get_playback_info().playback_status
        except OSError:
            return None

    async def _get_target(self, preferred=None):
        manager = await asyncio.wait_for(MediaManager.request_async(), timeout=1.2)
        current = manager.get_current_session()
        sessions = list(manager.get_sessions())
        candidates = ([current] if current is not None else []) + sessions
        available = []
        for session in candidates:
            try:
                app_id = session.source_app_user_model_id or ""
            except OSError:
                continue
            if preferred is not None and player_service(app_id) != preferred:
                continue
            status = self._playback_status(session)
            if status == PlaybackStatus.PLAYING:
                return session
            if status != PlaybackStatus.CLOSED and status is not None:
                available.append(session)
        return available[0] if available else None

    async def _active_source(self, preferred):
        target = await self._get_target(preferred)
        return (target.source_app_user_model_id or "") if target is not None else ""

    def active_source(self, preferred=None):
        request = asyncio.run_coroutine_threadsafe(self._active_source(preferred), self.loop)
        try:
            return request.result(timeout=1.6)
        except Exception:
            request.cancel()
            return ""

    async def _transport(self, target, cmd):
        if cmd == "next":
            return await target.try_skip_next_async()
        if cmd == "prev":
            return await target.try_skip_previous_async()
        if cmd in ("pause", "play"):
            status = self._playback_status(target)
            if ((cmd == "pause" and status == PlaybackStatus.PAUSED)
                    or (cmd == "play" and status == PlaybackStatus.PLAYING)):
                return True
            if cmd == "pause":
                return await target.try_pause_async()
            if await target.try_play_async():
                return True
            info = target.get_playback_info()
            if (info.playback_status == PlaybackStatus.PAUSED
                    and info.controls.is_play_pause_toggle_enabled):
                return await target.try_toggle_play_pause_async()
            return info.playback_status == PlaybackStatus.PLAYING
        if cmd == "toggle":
            return await target.try_toggle_play_pause_async()
        if cmd == "restart":
            return await target.try_change_playback_position_async(0)
        if cmd == "shuffle":
            info = target.get_playback_info()
            return await target.try_change_shuffle_active_async(not info.is_shuffle_active)

        timeline = target.get_timeline_properties()
        start = timeline.start_time.total_seconds()
        end = timeline.end_time.total_seconds()
        delta = 15 if cmd == "seek_fwd" else -15
        position = max(start, timeline.position.total_seconds() + delta)
        if end > start:
            position = min(end, position)
        return await target.try_change_playback_position_async(int(position * 10_000_000))

    async def _exec(self, cmd, preferred):
        async with self.command_lock:
            app_id = ""
            try:
                target = await self._get_target(preferred)
                if target is None:
                    media_key = {"next": VK_MEDIA_NEXT_TRACK, "prev": VK_MEDIA_PREV_TRACK}.get(cmd)
                    if preferred is None and media_key is not None:
                        press_vk(media_key)
                        return app_id, "key"
                    return app_id, "missing"

                app_id = target.source_app_user_model_id or ""
                accepted = await asyncio.wait_for(self._transport(target, cmd), timeout=1.5)
                return app_id, "ok" if accepted else "unsupported"
            except TimeoutError:
                return app_id, "timeout"
            except Exception as error:
                log_event(f"⚠ Медиасессия Windows: {error}")
                return app_id, "error"

    def send(self, cmd, preferred=None):
        return asyncio.run_coroutine_threadsafe(self._exec(cmd, preferred), self.loop)

    async def _get_playback(self, preferred):
        target = await self._get_target(preferred)
        if target is None:
            return "", "", "", False
        app_id = target.source_app_user_model_id or ""
        playing = self._playback_status(target) == PlaybackStatus.PLAYING
        try:
            props = await asyncio.wait_for(target.try_get_media_properties_async(), timeout=1.5)
            return app_id, (props.artist or "").strip(), (props.title or "").strip(), playing
        except Exception:
            return app_id, "", "", playing

    def get_playback(self, preferred=None):
        request = asyncio.run_coroutine_threadsafe(self._get_playback(preferred), self.loop)
        try:
            return request.result(timeout=3.0)
        except Exception:
            request.cancel()
            return "", "", "", False

    def get_now_playing(self, preferred=None):
        app_id, artist, title, _ = self.get_playback(preferred)
        return app_id, artist, title

    def close(self):
        self.loop.call_soon_threadsafe(self.loop.stop)


class MusicRecognitionService:
    """Voice control for Windows media sessions and supported music services."""

    def __init__(self, listen=True):
        self.running = True
        self.listening = threading.Event()
        if listen:
            self.listening.set()
        self.microphone_status = ("off", "")
        self.last_media_result = ""
        self.last_cmd_ts = 0.0
        self.speaking_until = 0.0
        self.pending_search_mode = None
        self.pending_search_until = 0.0
        self.preferred_player = None  # None = follow the active Windows media session
        self.media = NativeMediaController()
        self.volume = AppVolumeController()
        self.sp_ui = SpotifyUIController()
        self.ym_ui = YandexMusicUIController()

    def set_listening(self, enabled):
        if enabled:
            self.listening.set()
        else:
            self.listening.clear()
            self.pending_search_mode = None

    def stop(self):
        self.running = False
        self.listening.set()

    def _music_service(self, app_id, allow_launch=False):
        service = self.preferred_player or player_service(app_id)
        if service or not allow_launch:
            return service
        if is_process_running("spotify.exe"):
            return "spotify"
        if is_process_running("яндекс музыка.exe"):
            return "yandex"
        if os.path.isfile(SPOTIFY_EXE):
            return "spotify"
        if os.path.isfile(YANDEX_MUSIC_EXE):
            return "yandex"
        return None

    def _send_media(self, action, source, preferred):
        def _report(result):
            app_id, status = result.result()
            label = player_label(app_id or preferred or "")
            if action == "play" and status in ("missing", "unsupported") and (
                player_service(app_id) == "spotify" or (not app_id and preferred == "spotify")
            ):
                def _play_spotify():
                    ok = self.sp_ui.click_player_bar(("слушать", "воспроизвести", "play"))
                    log_event(f"▶ [{source} | Spotify] {MEDIA_ACTIONS[action]} — "
                              f"{'команда принята' if ok else 'недоступно'}")
                threading.Thread(target=_play_spotify, daemon=True).start()
                return

            messages = {
                "ok": "команда принята",
                "key": "отправлена системная медиаклавиша",
                "missing": "медиасессия не найдена",
                "unsupported": "плеер не принял команду",
                "timeout": "плеер не ответил вовремя",
                "error": "ошибка медиасессии",
            }
            self.last_media_result = f"{MEDIA_ACTIONS[action]} — {messages[status]}"
            log_event(f"🎵 [{source} | {label}] {self.last_media_result}")

        self.media.send(action, preferred).add_done_callback(_report)

    def _speak_with_ducking(self, text: str, player: str):
        def _worker():
            orig_pct = self.volume.get_percent(player) if player else 0
            duck_pct = max(15, int(round(orig_pct * 0.35)))
            self.speaking_until = time.perf_counter() + 6.0
            try:
                if orig_pct > 25:
                    self.volume.set_percent(player, duck_pct)
                ps_cmd = (
                    "Add-Type -AssemblyName System.Speech; "
                    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                    "try { $s.SelectVoice('Microsoft Irina Desktop') } catch {}; "
                    "$s.Rate = 1; "
                    "$s.Speak($env:MUSIC_RECOGNITION_SPOKEN_TEXT); "
                    "$s.Dispose()"
                )
                subprocess.run(
                    ["powershell.exe", "-NoProfile", "-Command", ps_cmd],
                    env={**os.environ, "MUSIC_RECOGNITION_SPOKEN_TEXT": text.replace("\x00", " ")},
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=8,
                )
            except Exception:
                pass
            finally:
                self.speaking_until = time.perf_counter() + 0.5
                if orig_pct > 25:
                    self.volume.set_percent(player, orig_pct)

        threading.Thread(target=_worker, daemon=True).start()

    def execute_action(self, action: str, source: str = "ГОЛОС", arg: str = ""):
        now = time.perf_counter()
        min_gap = 0.50 if action in ("vol_up", "vol_down", "vol_set") else 1.10
        if source.startswith("ГОЛОС"):
            if now - self.last_cmd_ts < min_gap:
                return
            self.last_cmd_ts = now

        if action.startswith("set_player:"):
            target = action.split(":", 1)[1]
            self.preferred_player = None if target == "auto" else target
            label = "автоматический выбор" if target == "auto" else player_label(target)
            log_event(f"🎛 [{source}] Режим плеера ➔ {label}")
            return

        preferred = self.preferred_player
        if action in MEDIA_ACTIONS and action != "shuffle":
            self._send_media(action, source, preferred)
            return

        if action == "what_plays":
            def _announce():
                app_id, artist, title = self.media.get_now_playing(preferred)
                label = player_label(app_id or preferred or "")
                if title:
                    phrase = f"Сейчас играет {artist}, {title}" if artist else f"Сейчас играет {title}"
                    log_event(f"🗣 [{source} | {label}] СЕЙЧАС ИГРАЕТ ➔ {artist} — {title}")
                    self._speak_with_ducking(phrase, player_service(app_id))
                else:
                    log_event(f"🗣 [{source} | {label}] Плеер не передал название трека")
                    self._speak_with_ducking("Плеер не передал название трека", None)
            threading.Thread(target=_announce, daemon=True).start()
            return

        app_id = self.media.active_source(preferred) if preferred is None else ""
        can_launch = action.startswith("vibe:") or action in (
            "open_collection", "play_track", "play_artist", "play_auto",
        )
        player = self._music_service(app_id, allow_launch=can_launch)
        if player is None:
            if action == "shuffle":
                self._send_media(action, source, preferred)
            else:
                log_event(f"🎵 [{source} | {player_label(app_id)}] Команда доступна для Spotify и Яндекс.Музыки")
            return

        pname = player_label(player)
        if action == "vol_up":
            pct = self.volume.step_percent(player, +20)
            log_event(f"🔊 [{source} | {pname}] ГРОМЧЕ ➔ {pct}%")
        elif action == "vol_down":
            pct = self.volume.step_percent(player, -20)
            log_event(f"🔉 [{source} | {pname}] ТИШЕ ➔ {pct}%")
        elif action == "vol_set":
            pct = self.volume.set_percent(player, int(arg))
            log_event(f"🎚 [{source} | {pname}] ГРОМКОСТЬ ➔ {pct}%")
        elif action == "mute":
            self.volume.set_mute(player, True)
            log_event(f"🔇 [{source} | {pname}] БЕЗ ЗВУКА ➔ Mute")
        elif action == "unmute":
            self.volume.set_mute(player, False)
            log_event(f"🔊 [{source} | {pname}] ВЕРНИ ЗВУК ➔ Unmute")
        elif action == "like":
            def _do_like():
                if player == "spotify":
                    ok = self.sp_ui.click_player_bar(("любимые треки", "your library", "like"))
                else:
                    ok = self.ym_ui.click_player_bar(("Нравится", "Убрать лайк"))
                log_event(f"❤️ [{source} | {pname}] ЛАЙК ➔ {'Поставлен' if ok else 'Кнопка не найдена'}")
            threading.Thread(target=_do_like, daemon=True).start()
        elif action == "dislike":
            def _do_dislike():
                if player == "spotify":
                    self._send_media("next", source, player)
                else:
                    ok = self.ym_ui.click_player_bar(("Не нравится",))
                    log_event(f"👎 [{source} | {pname}] ДИЗЛАЙК ➔ {'Поставлен' if ok else 'Кнопка не найдена'}")
            threading.Thread(target=_do_dislike, daemon=True).start()
        elif action == "repeat":
            def _do_rep():
                if player == "spotify":
                    ok = self.sp_ui.click_player_bar(("повтор", "repeat"))
                else:
                    ok = self.ym_ui.click_player_bar(("Повтор",))
                log_event(f"🔁 [{source} | {pname}] ПОВТОР ➔ {'Переключён' if ok else 'Недоступно'}")
            threading.Thread(target=_do_rep, daemon=True).start()
        elif action == "shuffle":
            def _do_shuf():
                if player == "spotify":
                    ok = self.sp_ui.click_player_bar(("случайный порядок", "shuffle"))
                else:
                    ok = self.ym_ui.click_player_bar(("Перемешать",))
                if not ok:
                    self._send_media("shuffle", source, player)
                else:
                    log_event(f"🔀 [{source} | {pname}] ПЕРЕМЕШАТЬ ➔ Переключено")
            threading.Thread(target=_do_shuf, daemon=True).start()
        elif action.startswith("vibe:"):
            seeds = action.split(":", 1)[1]
            def _do_vibe():
                if player == "spotify":
                    q = SPOTIFY_VIBE_QUERIES.get(seeds, "микс дня")
                    res = self.sp_ui.search_and_play(q, mode="auto")
                    log_event(f"🌊 [{source} | Spotify] ВОЛНА ➔ {res}")
                else:
                    self.ym_ui.play_vibe(seeds)
                    log_event(f"🌊 [{source} | Яндекс.Музыка] ВОЛНА ➔ Запуск ({seeds})")
            threading.Thread(target=_do_vibe, daemon=True).start()
        elif action == "open_collection":
            def _do_col():
                if player == "spotify":
                    self.sp_ui.open_collection_and_play()
                else:
                    self.ym_ui.open_collection_and_play()
                log_event(f"⭐ [{source} | {pname}] КОЛЛЕКЦИЯ ➔ Мои любимые треки")
            threading.Thread(target=_do_col, daemon=True).start()
        elif action in ("play_track", "play_artist", "play_auto"):
            mode = {"play_artist": "artist", "play_auto": "auto"}.get(action, "track")
            def _do_search():
                log_event(f"🔎 [{source} | {pname}] ПОИСК ({mode}): «{arg}»...")
                if player == "spotify":
                    result_label = self.sp_ui.search_and_play(arg, mode=mode)
                else:
                    result_label = self.ym_ui.search_and_play(arg, mode=mode)
                log_event(f"🎵 [{source} | {pname}] ВКЛЮЧАЮ ➔ {result_label}")
            threading.Thread(target=_do_search, daemon=True).start()

    # ---------------- RESILIENT LOCAL MIC (FULL DICT + PRE-ROLL VAD) ----------------
    def run_voice_loop(self):
        while self.running and not self.listening.wait(0.25):
            pass
        if not self.running:
            return
        self.microphone_status = ("opening", "")
        model_dir = os.path.join(APP_DIR, "vosk-model-small-ru-0.22")
        if not os.path.exists(os.path.join(model_dir, "conf")):
            self.microphone_status = ("error", "Модель Vosk не найдена")
            log_event("❌ Модель голоса не найдена в папке проекта!")
            return

        import sounddevice as sd
        from vosk import Model, KaldiRecognizer, SetLogLevel

        SetLogLevel(-1)
        model = Model(model_dir)
        rec = KaldiRecognizer(model, 16000)
        rec.SetWords(True)

        trim_ram()
        audio_q = queue.Queue()

        def _cb(indata, frames, time_info, status):
            audio_q.put(bytes(indata))

        while self.running:
            if not self.listening.wait(0.25):
                self.microphone_status = ("off", "")
                continue
            if not self.running:
                break
            self.microphone_status = ("opening", "")
            try:
                chosen_dev = None
                chosen_name = "Микрофон Windows по умолчанию"
                for idx, d in enumerate(sd.query_devices()):
                    if d.get("max_input_channels", 0) > 0 and d.get("hostapi", 0) == 0:
                        name = d.get("name", "")
                        if "fifine" in name.lower():
                            chosen_dev = idx
                            chosen_name = name
                            break

                if chosen_dev is None:
                    chosen_name = sd.query_devices(kind="input")["name"]

                while not audio_q.empty():
                    try:
                        audio_q.get_nowait()
                    except queue.Empty:
                        break

                pre_roll = deque(maxlen=3)
                in_speech = False
                quiet_chunks = 0
                speech_chunks = 0
                peak_rms = 0
                noise_floor = 25.0

                def _reset_utterance():
                    nonlocal in_speech, quiet_chunks, speech_chunks, peak_rms
                    rec.Reset()
                    pre_roll.clear()
                    in_speech = False
                    quiet_chunks = 0
                    speech_chunks = 0
                    peak_rms = 0

                with sd.RawInputStream(
                    samplerate=16000,
                    blocksize=1600,
                    device=chosen_dev,
                    dtype="int16",
                    channels=1,
                    callback=_cb,
                ):
                    self.microphone_status = ("listening", chosen_name)
                    log_event(f"🎙 Микрофон подключён ({chosen_name}): голосовое управление активно")
                    while self.running and self.listening.is_set():
                        try:
                            data = audio_q.get(timeout=0.25)
                        except queue.Empty:
                            continue

                        if not self.running or not self.listening.is_set():
                            break

                        if len(data) < 4:
                            continue

                        if time.perf_counter() < self.speaking_until:
                            if in_speech:
                                _reset_utterance()
                            continue

                        try:
                            samples = array("h", data)
                            rms = int(math.sqrt(sum(x * x for x in samples) / len(samples))) if samples else 0
                        except Exception:
                            rms = 0

                        speech_threshold = max(200, min(420, int(noise_floor * 2.5)))

                        if rms >= speech_threshold:
                            if not in_speech:
                                in_speech = True
                                rec.Reset()
                                quiet_chunks = 0
                                speech_chunks = 0
                                peak_rms = 0
                                for pre_chunk in pre_roll:
                                    rec.AcceptWaveform(pre_chunk)

                            quiet_chunks = 0
                            speech_chunks += 1
                            if rms > peak_rms:
                                peak_rms = rms

                            if speech_chunks > 70:
                                _reset_utterance()
                                continue

                            try:
                                if rec.AcceptWaveform(data):
                                    self._process_utterance(json.loads(rec.Result()), peak_rms=peak_rms)
                                    _reset_utterance()
                            except Exception:
                                _reset_utterance()
                        else:
                            if in_speech:
                                quiet_chunks += 1
                                speech_chunks += 1
                                try:
                                    if rec.AcceptWaveform(data):
                                        self._process_utterance(json.loads(rec.Result()), peak_rms=peak_rms)
                                        _reset_utterance()
                                    else:
                                        needed_quiet = 4
                                        if quiet_chunks == 4:
                                            part = json.loads(rec.PartialResult()).get("partial", "").strip().lower()
                                            if part.startswith(LONG_PHRASE_STARTS):
                                                needed_quiet = 7
                                        elif quiet_chunks > 4:
                                            needed_quiet = 7

                                        if quiet_chunks >= needed_quiet:
                                            self._process_utterance(json.loads(rec.FinalResult()), peak_rms=peak_rms)
                                            _reset_utterance()
                                except Exception:
                                    _reset_utterance()
                            else:
                                noise_floor = max(15.0, min(160.0, noise_floor * 0.95 + rms * 0.05))
                                pre_roll.append(data)

                self.microphone_status = ("off", "")
            except Exception as e:
                self.microphone_status = ("error", "Проверь подключение микрофона")
                log_event(f"⚠ Сбой аудиопотока ({e}). Автоматическое переподключение через 2 сек...")
                try:
                    sd._terminate()
                    sd._initialize()
                except Exception:
                    pass
                time.sleep(2)

    def _process_utterance(self, res: dict, peak_rms: int = 0) -> bool:
        txt = res.get("text", "").strip().lower().replace("ё", "е")
        if not txt:
            return False

        words_info = res.get("result", [])
        if not words_info:
            return False

        now = time.perf_counter()
        first_conf = float(words_info[0].get("conf", 0.0))
        min_conf = min(float(w.get("conf", 0.0)) for w in words_info)
        avg_conf = sum(float(w.get("conf", 0.0)) for w in words_info) / len(words_info)

        # 0. Follow-up title after a paused "включи трек" / "включи группу"
        if self.pending_search_mode and now <= self.pending_search_until:
            mode = self.pending_search_mode
            self.pending_search_mode = None
            self.pending_search_until = 0.0
            if txt not in ("отмена", "стоп", "пауза") and len(txt) >= 2:
                action = "play_artist" if mode == "artist" else "play_track"
                self.execute_action(action, source="ГОЛОС", arg=txt)
                return True

        # 1. Exact standalone commands
        match = EXACT_COMMAND_MAP.get(txt)
        if match:
            action, conf_req = match
            is_single = len(words_info) == 1
            score = min_conf if is_single else avg_conf
            if score < (conf_req if is_single else min(conf_req, 0.68)):
                return False
            if txt in ("стоп", "лайк") and peak_rms < 240:
                return False
            self.execute_action(action, source=f"ГОЛОС «{txt.upper()}» ({int(score * 100)}%)")
            return True

        # 1b. Two-step trigger: user said just "включи трек" and paused before title
        if txt in WAIT_FOR_TITLE_TRIGGERS and avg_conf >= 0.65:
            self.pending_search_mode = WAIT_FOR_TITLE_TRIGGERS[txt]
            self.pending_search_until = now + 4.5
            log_event(f"🎙 [{txt.upper()}] Жду название трека (4.5 сек)...")
            return True

        # 2. Exact volume percentage
        for pref in VOLUME_PREFIXES:
            if txt.startswith(pref):
                rest = txt[len(pref):].strip()
                pct = parse_russian_volume(rest)
                if pct is not None and avg_conf >= 0.68:
                    self.execute_action("vol_set", source=f"ГОЛОС «{txt.upper()}»", arg=str(pct))
                    return True

        # 3. Artist search
        for pref in ARTIST_SEARCH_PREFIXES:
            if txt.startswith(pref):
                query = txt[len(pref):].strip()
                if len(query) >= 2 and first_conf >= 0.62:
                    self.execute_action("play_artist", source="ГОЛОС", arg=query)
                    return True

        # 4. Track search
        for pref in TRACK_SEARCH_PREFIXES:
            if txt.startswith(pref):
                query = txt[len(pref):].strip()
                if len(query) >= 2 and first_conf >= 0.62:
                    self.execute_action("play_track", source="ГОЛОС", arg=query)
                    return True

        # 5. Direct play without "трек"
        for pref in BARE_PLAY_PREFIXES:
            if txt.startswith(pref):
                query = txt[len(pref):].strip()
                first_word = query.split()[0] if query else ""
                if len(query) >= 2 and first_word not in NON_MUSIC_WORDS and first_conf >= 0.68:
                    self.execute_action("play_auto", source="ГОЛОС", arg=query)
                    return True

        return False


def handle_uncaught_exception(exc_type, exc_value, exc_tb):
    err_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    log_event(f"💥 Неперехваченная ошибка: {exc_type.__name__}: {exc_value}\n{err_str}")
    try:
        with open(CRASH_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now()}]\n{err_str}\n")
    except Exception:
        pass


if __name__ == "__main__":
    sys.excepthook = handle_uncaught_exception
    if not ensure_single_instance():
        sys.exit(0)

    rotate_log()

    while True:
        try:
            svc = MusicRecognitionService()
            svc.run_voice_loop()
            break
        except KeyboardInterrupt:
            break
        except Exception as e:
            log_event(f"💥 Сбой главного цикла: {e}\n{traceback.format_exc()}")
            log_event("🔄 Перезапуск сервиса через 2 сек...")
            time.sleep(2)
        finally:
            svc.stop()
            svc.media.close()
