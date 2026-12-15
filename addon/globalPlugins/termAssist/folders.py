# TermAssist — find the folder the user is looking at.
# Explorer windows (including Windows 11 tabs), the desktop, and local terminals (cmd, PowerShell, Git Bash).
# Author: Peera Pilarit
import os
import re

EXPLORER_CLASSES = {"CabinetWClass", "ExploreWClass"}
DESKTOP_CLASSES = {"Progman", "WorkerW"}

_PS_PATH = re.compile(r"^PS (?P<path>[A-Za-z]:\\[^>]*|\\\\[^>]+)>")
_CMD_PATH = re.compile(r"^(?P<path>[A-Za-z]:\\[^>]*|[A-Za-z]:)>")
_MSYS_HEADER = re.compile(r"@[\w.\-]+\s+(?:MINGW64|MINGW32|MSYS|UCRT64|CLANG64|CLANGARM64)\s+(?P<path>\S+)")


class FolderResult:
	"""Where to open a terminal. kind: explorer, desktop, terminal, last, home."""

	def __init__(self, path, kind, label=None, selectedFolder=None, note=None):
		self.path = path
		self.kind = kind
		self.label = label or (os.path.basename(path.rstrip("\\/")) or path)
		self.selectedFolder = selectedFolder  # a single folder selected in Explorer, if any
		self.note = note  # e.g. "special folder, using home"

	def __repr__(self):
		return f"FolderResult({self.path!r}, {self.kind!r}, selected={self.selectedFolder!r})"


# ---------------------------------------------------------------- pure helpers (tested)
def msysToWindows(path, home):
	"""Git Bash / MSYS path to a Windows path: ~ and /c/... forms."""
	if path == "~" or path.startswith("~/"):
		rest = path[2:] if path.startswith("~/") else ""
		return os.path.normpath(os.path.join(home, *rest.split("/"))) if rest else home
	m = re.match(r"^/([a-zA-Z])(/.*)?$", path)
	if m:
		drive = m.group(1).upper() + ":\\"
		rest = (m.group(2) or "").strip("/")
		return drive + rest.replace("/", "\\")
	return None


def folderFromPromptLines(lines, home):
	"""Current folder of a local shell from its last screen lines, or None."""
	for line in reversed([l.strip() for l in lines if l.strip()][-3:]):
		m = _PS_PATH.match(line) or _CMD_PATH.match(line)
		if m:
			p = m.group("path")
			return p + "\\" if re.fullmatch(r"[A-Za-z]:", p) else p
		m = _MSYS_HEADER.search(line)
		if m:
			return msysToWindows(m.group("path"), home)
	return None


def pickExplorerTab(candidates, windowTitle):
	"""Windows 11 tabs share one window handle. candidates: [(locationName, path, shellWindow)].
	The active tab is the one whose name matches the window title ("Documents - File Explorer")."""
	if not candidates:
		return None
	if len(candidates) == 1:
		return candidates[0]
	title = (windowTitle or "").strip()
	for suffix in (" - File Explorer", " - Windows Explorer", " - ตัวสำรวจไฟล์"):
		if title.endswith(suffix):
			title = title[: -len(suffix)]
	for c in candidates:
		if c[0] == title or c[1] == title:
			return c
	for c in candidates:  # title shows the full path or extra text
		if c[0] and c[0] in title:
			return c
	return candidates[0]


def isFileSystemPath(path):
	return bool(path) and not path.startswith("::") and (re.match(r"^[A-Za-z]:\\", path) or path.startswith("\\\\")) is not None


# ---------------------------------------------------------------- Windows side
def _shell():
	import comtypes.client
	return comtypes.client.CreateObject("Shell.Application", dynamic=True)


def explorerFolder(hwnd, windowTitle):
	"""FolderResult for an Explorer window handle, or None."""
	shell = _shell()
	candidates = []
	windows = shell.Windows()
	for i in range(windows.Count):
		try:
			w = windows.Item(i)
			if w is None or int(w.HWND) != int(hwnd):
				continue
			folder = w.Document.Folder
			candidates.append((str(w.LocationName or ""), str(folder.Self.Path or ""), w))
		except Exception:
			continue
	chosen = pickExplorerTab(candidates, windowTitle)
	if not chosen:
		return None
	name, path, w = chosen
	selected = None
	try:
		items = w.Document.SelectedItems()
		if items.Count == 1:
			item = items.Item(0)
			if item.IsFolder and isFileSystemPath(str(item.Path)):
				selected = str(item.Path)
	except Exception:
		pass
	if not isFileSystemPath(path):
		return FolderResult(os.path.expanduser("~"), "home", note=name or path, selectedFolder=selected)
	return FolderResult(path, "explorer", label=name or None, selectedFolder=selected)


def desktopFolder():
	try:
		path = str(_shell().Namespace(0).Self.Path)  # ssfDESKTOP, follows OneDrive redirection
		if isFileSystemPath(path):
			return FolderResult(path, "desktop")
	except Exception:
		pass
	return FolderResult(os.path.join(os.path.expanduser("~"), "Desktop"), "desktop")
