import argparse
import asyncio
import json
import os
from pathlib import Path
import queue
import sys
import threading
import time
import tkinter.messagebox

import customtkinter as ctk
from PIL import Image
from infi.systray import SysTrayIcon

import app


NAME = "Music Recognition"
ASSETS = Path(app.APP_DIR) / "assets"
MODES = {"Автоматически": None, "Spotify": "spotify", "Яндекс Музыка": "yandex"}
BG = "#141413"
PANEL = "#1F1F1D"
BORDER = "#333431"
TEXT = "#F2F3EF"
MUTED = "#AEB1AA"
ACCENT = "#69EAD9"
ACCENT_HOVER = "#91F0E3"


class DesktopApp:
    def __init__(self, listen=False):
        self.service = app.MusicRecognitionService(listen=listen)
        self.tray_actions = queue.SimpleQueue()
        self.snapshot = ("", "", "", False)
        self.poll_thread = None
        self.last_poll = 0.0
        self.tray = None
        self.voice_thread = None
        self.exiting = False

        ctk.set_appearance_mode("dark")
        self.window = ctk.CTk(fg_color=BG)
        self.window.withdraw()
        self.window.title(NAME)
        self.window.geometry("568x558")
        self.window.minsize(530, 558)
        self.window.iconbitmap(str(ASSETS / "waveform.ico"))
        self.window.protocol("WM_DELETE_WINDOW", self.hide)
        self.icon = Image.open(ASSETS / "waveform.png").copy()
        self.mark = ctk.CTkImage(self.icon, size=(44, 44))
        self._build()
        self._refresh()

    @staticmethod
    def _font(size, weight="normal"):
        return ctk.CTkFont(family="Segoe UI", size=size, weight=weight)

    def _label(self, parent, text, size=14, color=TEXT, weight="normal", **kwargs):
        return ctk.CTkLabel(
            parent, text=text, text_color=color, font=self._font(size, weight),
            anchor="w", justify="left", **kwargs,
        )

    def _button(self, parent, text, command, primary=False, width=100):
        return ctk.CTkButton(
            parent, text=text, command=command, width=width, height=37, corner_radius=9,
            font=self._font(13, "bold"), fg_color=ACCENT if primary else "#2A2C29",
            hover_color=ACCENT_HOVER if primary else "#363A35",
            text_color=BG if primary else TEXT,
        )

    def _panel(self, parent):
        panel = ctk.CTkFrame(parent, fg_color=PANEL, border_color=BORDER, border_width=1, corner_radius=14)
        panel.pack(fill="x", pady=(0, 13))
        return panel

    def _build(self):
        content = ctk.CTkFrame(self.window, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=25, pady=23)

        header = ctk.CTkFrame(content, fg_color="transparent")
        header.pack(fill="x", pady=(0, 19))
        ctk.CTkLabel(header, text="", image=self.mark, width=44, height=44).pack(side="left", padx=(0, 12))
        heading = ctk.CTkFrame(header, fg_color="transparent")
        heading.pack(side="left", fill="x", expand=True)
        self._label(heading, NAME, 25, weight="bold").pack(anchor="w")
        self._label(heading, "Голосовое управление музыкой", 13, MUTED).pack(anchor="w")

        player = self._panel(content)
        bar = ctk.CTkFrame(player, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(14, 4))
        self._label(bar, "Сейчас играет", 13, ACCENT, "bold").pack(side="left")
        self.mode = ctk.CTkOptionMenu(
            bar, values=list(MODES), command=self._set_mode, width=150, height=28,
            font=self._font(12), fg_color="#30332F", button_color="#363B35",
            button_hover_color="#424842", dropdown_fg_color="#292B28",
        )
        self.mode.pack(side="right")

        self.song = self._label(player, "Плеер не обнаружен", 22, weight="bold")
        self.song.pack(fill="x", padx=16, pady=(1, 1))
        self.track_details = self._label(player, "Открой музыку в любом плеере с медиакнопками Windows.", 13, MUTED)
        self.track_details.pack(fill="x", padx=16)

        transport = ctk.CTkFrame(player, fg_color="transparent")
        transport.pack(fill="x", padx=16, pady=(13, 15))
        for column in range(3):
            transport.columnconfigure(column, weight=1, uniform="transport")
        self.previous = self._button(transport, "Назад", lambda: self._media("prev"))
        self.previous.grid(row=0, column=0, sticky="ew", padx=(0, 7))
        self.play = self._button(transport, "Играть / пауза", lambda: self._media("toggle"), primary=True)
        self.play.grid(row=0, column=1, sticky="ew", padx=3)
        self.next = self._button(transport, "Дальше", lambda: self._media("next"))
        self.next.grid(row=0, column=2, sticky="ew", padx=(7, 0))

        voice = self._panel(content)
        mic_row = ctk.CTkFrame(voice, fg_color="transparent")
        mic_row.pack(fill="x", padx=16, pady=(12, 0))
        self._label(mic_row, "Микрофон", 17, weight="bold").pack(side="left")
        self.mic_switch = ctk.CTkSwitch(
            mic_row, text="Слушать", command=lambda: self._set_listening(bool(self.mic_switch.get())),
            font=self._font(13), text_color=TEXT, progress_color="#238C7B",
            fg_color="#464B44", button_color=TEXT, button_hover_color=ACCENT, width=104,
        )
        self.mic_switch.pack(side="right")
        self.mic_state = self._label(voice, "Выключен", 14, MUTED)
        self.mic_state.pack(fill="x", padx=16, pady=(3, 0))
        self._label(voice, "«Дальше»  ·  «Назад»  ·  «Пауза»  ·  «Что играет»", 13, MUTED).pack(
            fill="x", padx=16, pady=(9, 13)
        )

        self.result = self._label(content, "", 13, MUTED)
        self.result.pack(fill="x", pady=(0, 8))
        footer = ctk.CTkFrame(content, fg_color="transparent")
        footer.pack(fill="x")
        self._button(footer, "Журнал", self._open_log).pack(side="left")
        self._button(footer, "Свернуть в трей", self.hide, width=136).pack(side="right")

    def _set_mode(self, label):
        target = MODES[label] or "auto"
        self.service.execute_action(f"set_player:{target}", source="ПАНЕЛЬ")
        self.last_poll = 0.0

    def _set_listening(self, enabled):
        self.service.set_listening(enabled)
        if enabled and self.voice_thread is not None and not self.voice_thread.is_alive():
            self.voice_thread = threading.Thread(target=self._run_voice, daemon=True)
            self.voice_thread.start()
        if self.tray is not None:
            status = "микрофон включён" if enabled else "микрофон выключен"
            self.tray.update(hover_text=f"{NAME} — {status}")

    def _media(self, action):
        self.service.execute_action(action, source="ПАНЕЛЬ")
        self.last_poll = 0.0

    def _poll_player(self):
        self.snapshot = self.service.media.get_playback(self.service.preferred_player)

    @staticmethod
    def _fit(value, limit):
        return value if len(value) <= limit else value[:limit - 1].rstrip() + "…"

    def _refresh(self):
        if self.exiting:
            return
        while not self.tray_actions.empty():
            action = self.tray_actions.get_nowait()
            if action == "show":
                self.show()
            elif action == "microphone":
                self._set_listening(not self.service.listening.is_set())
            elif action == "exit":
                self.exit()
                return

        visible = self.window.state() != "withdrawn"
        now = time.monotonic()
        if visible and now - self.last_poll >= 1.6 and (
            self.poll_thread is None or not self.poll_thread.is_alive()
        ):
            self.last_poll = now
            self.poll_thread = threading.Thread(target=self._poll_player, daemon=True)
            self.poll_thread.start()

        app_id, artist, title, playing = self.snapshot
        song = title or ("Название недоступно" if app_id else "Плеер не обнаружен")
        details = "  ·  ".join(part for part in (artist, app.player_label(app_id) if app_id else "") if part)
        self.song.configure(text=self._fit(song, 37))
        self.track_details.configure(text=self._fit(details, 63) or "Открой плеер с медиакнопками Windows.")
        self.play.configure(text=("Пауза" if playing else "Играть") if app_id else "Играть / пауза",
                            state="normal" if app_id else "disabled")
        self.result.configure(text=self._fit(self.service.last_media_result, 62))

        active = self.service.listening.is_set()
        if active != bool(self.mic_switch.get()):
            self.mic_switch.select() if active else self.mic_switch.deselect()
        state, detail = self.service.microphone_status
        if active:
            status = self._fit(detail, 59) if state in ("listening", "error") else "Подключаю микрофон…"
        else:
            status = "Останавливаю микрофон…" if state == "listening" else "Выключен"
        self.mic_state.configure(text=status, text_color=ACCENT if active and state == "listening" else MUTED)
        self.mode.set(next(label for label, value in MODES.items() if value == self.service.preferred_player))
        self.window.after(250, self._refresh)

    def _run_voice(self):
        try:
            self.service.run_voice_loop()
        except Exception as error:
            self.service.microphone_status = ("error", "Не удалось запустить распознавание")
            app.log_event(f"Сбой распознавания: {error}")

    def _open_log(self):
        if Path(app.LOG_PATH).is_file():
            os.startfile(app.LOG_PATH)
        else:
            tkinter.messagebox.showinfo(NAME, "Журнал появится после запуска распознавания.", parent=self.window)

    def show(self):
        self.window.deiconify()
        self.window.lift()

    def hide(self):
        if self.tray is None:
            self.exit()
        else:
            self.window.withdraw()

    def start(self, minimized):
        self.tray = SysTrayIcon(
            str(ASSETS / "waveform.ico"), NAME,
            (("Открыть", None, lambda _: self.tray_actions.put("show")),
             ("Микрофон вкл. / выкл.", None, lambda _: self.tray_actions.put("microphone"))),
            on_quit=lambda _: self.tray_actions.put("exit"),
        )
        try:
            self.tray.start()
        except Exception as error:
            app.log_event(f"Сбой области уведомлений: {error}")
            self.tray = None
        self.voice_thread = threading.Thread(target=self._run_voice, daemon=True)
        self.voice_thread.start()
        if not minimized or self.tray is None:
            self.show()
        self.window.mainloop()

    def exit(self):
        if self.exiting:
            return
        self.exiting = True
        self.service.stop()
        if self.tray is not None:
            self.tray.shutdown()
        if self.voice_thread is not None:
            self.voice_thread.join(timeout=0.8)
        self.service.media.close()
        self.window.destroy()


def self_test(report: Path):
    import ctypes
    import sounddevice
    import uiautomation
    from vosk import Model, SetLogLevel

    instance = DesktopApp()
    try:
        instance.window.update_idletasks()
        instance.snapshot = ("TestPlayer", "Тестовый исполнитель", "Тестовая композиция", True)
        instance._refresh()
        assert instance.song.cget("text") == "Тестовая композиция" and instance.play.cget("text") == "Пауза"
        assert instance.icon.size == (256, 256)
        assert not instance.service.listening.is_set() and instance.window.state() == "withdrawn"
        sounddevice.query_devices()
        uia_dll = Path(uiautomation.__file__).parent / "bin" / "UIAutomationClient_VC140_X64.dll"
        ctypes.WinDLL(str(uia_dll))
        SetLogLevel(-1)
        model = Model(str(Path(app.APP_DIR) / "vosk-model-small-ru-0.22"))
        assert model is not None and app.EXACT_COMMAND_MAP["назад"][0] == "prev"
        async def session_count():
            manager = await app.MediaManager.request_async()
            return len(list(manager.get_sessions()))

        media_check = asyncio.run_coroutine_threadsafe(session_count(), instance.service.media.loop)
        media_check.result(timeout=4)
        report.write_text(json.dumps({"status": "ok", "frozen": bool(getattr(sys, "frozen", False)),
                                      "window": "ok", "model": "ok", "media": "ok"}, ensure_ascii=False),
                          encoding="utf-8")
    finally:
        instance.exit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--minimized", action="store_true")
    parser.add_argument("--listen", action="store_true")
    parser.add_argument("--self-test", type=Path, metavar="REPORT")
    args = parser.parse_args()
    if args.self_test:
        try:
            self_test(args.self_test)
        except Exception as error:
            args.self_test.write_text(json.dumps({"status": "error", "error": str(error)},
                                                 ensure_ascii=False), encoding="utf-8")
            return 1
        return 0
    sys.excepthook = app.handle_uncaught_exception
    if not app.ensure_single_instance():
        if not args.minimized:
            tkinter.messagebox.showinfo(NAME, "Приложение уже запущено. Открой его из области уведомлений.")
        return
    app.rotate_log()
    app.log_event("Music Recognition — приложение запущено")
    DesktopApp(listen=args.listen).start(minimized=args.minimized)


if __name__ == "__main__":
    sys.exit(main())
