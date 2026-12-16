# Identity Theft - GNU GPL v3; see LICENSE and NOTICE.
"""The Windows executable's branded startup screen."""
import ctypes
import os
import re
import sys
from pathlib import Path


_RESET = "\x1b[0m"
_FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "Y": ("10001", "01010", "00100", "00100", "00100", "00100", "00100"),
}
_INK = {
    "p": (250, 40, 137),
    "v": (167, 112, 247),
    "o": (255, 148, 60),
    "y": (251, 210, 107),
    "c": (70, 222, 214),
    "b": (44, 107, 151),
}
_ICON = (
    "....pppp....",
    "...pppppp...",
    "..pppppppp..",
    ".vvyyyyyyvv.",
    ".vvyyyyyyvv.",
    ".ppoooooooo.",
    ".pppppppppp.",
    ".cccccccccc.",
    ".bbbbbbbbbb.",
    "..bbbbbbbb..",
    "...bbbbbb...",
    "............",
)
_STATE = {
    "READY": (70, 222, 214),
    "OPEN": (250, 40, 137),
    "WAIT": (251, 210, 107),
    "OPTIONAL": (167, 112, 247),
    "CHECK": (255, 148, 60),
    "ERROR": (243, 65, 60),
}


def _rgb(value):
    return "\x1b[38;2;%d;%d;%dm" % value


def _version(root):
    try:
        source = (Path(root) / "engine" / "app.py").read_text("utf-8")
    except OSError:
        return "unknown"
    match = re.search(r"^VERSION = '([^']+)'", source, re.M)
    return match.group(1) if match else "unknown"


class StartupConsole:
    def __init__(self, stream=None):
        self.stream = stream or sys.stdout
        self.active = False
        self.ansi = False
        self.rows = {}
        self.line = 0
        self.statuses = {
            "service": ("WAIT", "Editor engine", "Starting up"),
            "keys": ("WAIT", "Xbox keys", "Checking setup"),
            "window": ("OPEN", "Desktop window", "Starting up"),
        }

    def start(self, root, enabled=None):
        if enabled is None:
            enabled = os.name == "nt" and getattr(sys, "frozen", False)
        if not enabled or not getattr(self.stream, "isatty", lambda: False)():
            return False
        self.active = True
        version = _version(root)
        if self.stream is sys.stdout and os.name == "nt":
            self.ansi = self._prepare_windows_terminal(version)
        self._draw(version)
        return True

    def status(self, key, state, detail):
        if key not in self.statuses:
            raise KeyError(key)
        if state not in _STATE:
            raise ValueError("unknown startup state: %s" % state)
        old = self.statuses[key]
        self.statuses[key] = (state, old[1], str(detail))
        if not self.active:
            return
        row = self.rows[key]
        rendered = self._status_line(*self.statuses[key])
        if self.ansi:
            self.stream.write("\x1b[s\x1b[%d;1H\x1b[2K%s\x1b[u" % (row, rendered))
        else:
            self.stream.write(rendered + "\n")
        self.stream.flush()

    def _prepare_windows_terminal(self, version):
        try:
            from ctypes import wintypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.GetStdHandle.argtypes = (wintypes.DWORD,)
            kernel.GetStdHandle.restype = wintypes.HANDLE
            kernel.GetConsoleMode.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
            kernel.GetConsoleMode.restype = wintypes.BOOL
            kernel.SetConsoleMode.argtypes = (wintypes.HANDLE, wintypes.DWORD)
            kernel.SetConsoleMode.restype = wintypes.BOOL
            kernel.SetConsoleTitleW.argtypes = (wintypes.LPCWSTR,)
            kernel.SetConsoleTitleW.restype = wintypes.BOOL
            kernel.SetConsoleOutputCP.argtypes = (wintypes.UINT,)
            kernel.SetConsoleOutputCP.restype = wintypes.BOOL
            kernel.SetConsoleOutputCP(65001)
            kernel.SetConsoleTitleW("Identity Theft v" + version)
            handle = kernel.GetStdHandle(-11)
            mode = wintypes.DWORD()
            return bool(kernel.GetConsoleMode(handle, ctypes.byref(mode))
                        and kernel.SetConsoleMode(handle, mode.value | 0x0004))
        except (AttributeError, OSError):
            return False

    def _paint(self, text, color):
        return _rgb(color) + text + _RESET if self.ansi else text

    def _word_row(self, word, row, colors):
        letters = []
        for index, letter in enumerate(word):
            pixels = "".join("██" if bit == "1" else "  " for bit in _FONT[letter][row])
            letters.append(self._paint(pixels, colors[index % len(colors)]))
        return "  ".join(letters)

    def _icon_row(self, row):
        return "".join(self._paint("██", _INK[pixel]) if pixel != "." else "  " for pixel in _ICON[row])

    def _status_line(self, state, label, detail):
        state = state[:8].ljust(8)
        label = label[:18].ljust(18)
        detail = detail[:42].ljust(42)
        if self.ansi:
            state = self._paint(state, _STATE[state.strip()])
        return "│ %s │ %s │ %s │" % (state, label, detail)

    def _draw(self, version):
        if self.ansi:
            self.stream.write("\x1b[2J\x1b[H")
        self.line = 0
        for row in range(len(_ICON)):
            identity = self._word_row("IDENTITY", row, (_INK["p"], _INK["v"])) if row < 7 else " " * 94
            self._print("%s   %s" % (self._icon_row(row), identity))
        for row in range(7):
            self._print("%s   %s" % (" " * (len(_ICON[0]) * 2), self._word_row("THEFT", row, (_INK["y"], _INK["o"], _INK["p"]))))
        self._print("")
        self._print("IDENTITY THEFT v%s  ·  A Save Garage add-on" % version)
        tagline = self._paint("new face, who dis?", _INK["p"])
        self._print("%s  ✦  character swaps and save conversion for GTA VI story saves" % tagline)
        self._print("Your originals are never changed: each result is a new, checked copy.")
        self._print("")
        self._print("╭" + "─" * 76 + "╮")
        for key in ("service", "keys", "window"):
            self.rows[key] = self.line + 1
            self._print(self._status_line(*self.statuses[key]))
        self._print("╰" + "─" * 76 + "╯")
        self._print("")
        self._print("%s Keep this window open while you work. Closing it closes Identity Theft."
                    % self._paint("♥", _INK["p"]))
        self.stream.flush()

    def _print(self, line):
        self.stream.write(line + "\n")
        self.line += 1


SCREEN = StartupConsole()


def start(root, enabled=None):
    return SCREEN.start(root, enabled)


def status(key, state, detail):
    SCREEN.status(key, state, detail)


def active():
    return SCREEN.active
