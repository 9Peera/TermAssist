# TermAssist — start a program with ShellExecute ("open", or "runas" for administrator).
# ShellExecute handles .cmd scripts, Windows Terminal's app alias (wt.exe) and the UAC prompt the same way.
import os

SW_SHOWNORMAL = 1

try:
	from winBindings.shell32 import ShellExecute as _ShellExecute
except (ImportError, AttributeError):  # pragma: no cover - older NVDA or outside NVDA
	import ctypes
	from ctypes import wintypes

	_ShellExecute = ctypes.windll.shell32.ShellExecuteW
	_ShellExecute.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int]
	_ShellExecute.restype = ctypes.c_void_p

# ShellExecute error codes (values <= 32)
ERR_FILE_NOT_FOUND = 2
ERR_PATH_NOT_FOUND = 3
ERR_ACCESS_DENIED = 5  # also returned when the user says No to the UAC prompt
ERR_NO_ASSOC = 31


def start(launch, admin=False):
	"""Returns 0 on success, else the ShellExecute error code."""
	directory = launch.directory if launch.directory and os.path.isdir(launch.directory) else None
	res = _ShellExecute(None, "runas" if admin else "open", launch.file, launch.params or None, directory, SW_SHOWNORMAL)
	code = int(res or 0)
	return 0 if code > 32 else (code or ERR_FILE_NOT_FOUND)
