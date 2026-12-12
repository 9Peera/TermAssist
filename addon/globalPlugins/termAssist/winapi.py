# TermAssist — the two Windows functions the add-on needs.
# Uses NVDA's typed bindings (winBindings, NVDA 2026.1+) when present; plain ctypes otherwise.
import ctypes
from ctypes import wintypes

WM_CHAR = 0x0102

try:
	from winBindings import user32 as _user32

	_PostMessage = _user32.PostMessage
	_IsWindow = _user32.IsWindow
except (ImportError, AttributeError):  # pragma: no cover - older NVDA or outside NVDA
	_dll = ctypes.windll.user32
	_PostMessage = _dll.PostMessageW
	_PostMessage.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
	_PostMessage.restype = wintypes.BOOL
	_IsWindow = _dll.IsWindow
	_IsWindow.argtypes = [wintypes.HWND]
	_IsWindow.restype = wintypes.BOOL


def postChar(hwnd, code):
	return bool(_PostMessage(hwnd, WM_CHAR, code, 0))


def isWindow(hwnd):
	return bool(hwnd) and bool(_IsWindow(hwnd))
