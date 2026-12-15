# TermAssist — terminal programs: find what is installed and build the command that opens it in a folder.
# Everything that touches Windows goes through a Probe, so command building can be tested anywhere.
# Author: Peera Pilarit
import json
import os
import re
import subprocess
from urllib.parse import unquote

# How well NVDA can read the program (shown in the list).
GOOD, TEST, LIMITED, OTHER = "good", "test", "limited", "other"

GROUPS = [
	("windows", "Windows", "Windows"),
	("wt", "Windows Terminal", "Windows Terminal"),
	("linux", "Shell แบบ Linux", "Linux-style shells"),
	("ssh", "เชื่อมต่อเซิร์ฟเวอร์", "Remote servers"),
	("emulators", "โปรแกรมเทอร์มินัลอื่น", "Other terminal programs"),
	("dev", "สำหรับนักพัฒนา", "Developer tools"),
	("custom", "โปรแกรมของฉัน", "My programs"),
]


def q(arg):
	"""Quote one argument by the Windows command-line rules (CommandLineToArgvW)."""
	return subprocess.list2cmdline([str(arg)])


def wtEscape(params):
	"""Windows Terminal splits its command line on ';' — escape them."""
	return params.replace(";", "\\;")


def psQuote(text):
	"""Single-quoted PowerShell string."""
	return "'" + str(text).replace("'", "''") + "'"


class Launch:
	"""What to start: ShellExecute(file, params, directory)."""

	def __init__(self, file, params="", directory=None):
		self.file, self.params, self.directory = file, params, directory

	def __repr__(self):
		return f"Launch({self.file!r}, {self.params!r}, dir={self.directory!r})"


class Entry:
	"""One item in the launcher list."""

	def __init__(self, id, name, group, level, build, wtBuild=None, admin=True, usesFolder=True):
		self.id = id
		self.name = name  # {"th":..., "en":...}
		self.group = group
		self.level = level
		self._build = build  # build(folder) -> Launch
		self._wtBuild = wtBuild  # wtBuild(folder) -> Launch, or None
		self.admin = admin  # can be started as administrator and still open in the folder
		self.usesFolder = usesFolder  # False for PuTTY sessions

	@property
	def canUseWT(self):
		return self._wtBuild is not None

	def label(self, lang):
		return self.name.get(lang) or self.name.get("en")

	def launch(self, folder, inWT=False):
		if inWT and self._wtBuild:
			return self._wtBuild(folder)
		return self._build(folder)


# ---------------------------------------------------------------- Windows Terminal settings
def stripJsonc(text):
	"""Remove // and /* */ comments and trailing commas (Windows Terminal settings are JSON with comments)."""
	out, i, n, inStr = [], 0, len(text), False
	while i < n:
		c = text[i]
		if inStr:
			out.append(c)
			if c == "\\" and i + 1 < n:
				out.append(text[i + 1])
				i += 2
				continue
			if c == '"':
				inStr = False
			i += 1
		elif c == '"':
			inStr = True
			out.append(c)
			i += 1
		elif text.startswith("//", i):
			while i < n and text[i] not in "\r\n":
				i += 1
		elif text.startswith("/*", i):
			end = text.find("*/", i + 2)
			i = n if end < 0 else end + 2
		else:
			out.append(c)
			i += 1
	return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def wtProfiles(settingsText):
	"""Visible profile names from Windows Terminal settings.json."""
	try:
		data = json.loads(stripJsonc(settingsText))
	except ValueError:
		return []
	profiles = data.get("profiles", [])
	if isinstance(profiles, dict):
		profiles = profiles.get("list", [])
	names = []
	for p in profiles:
		if isinstance(p, dict) and p.get("name") and not p.get("hidden", False) and p["name"] not in names:
			names.append(p["name"])
	return names


def parseWslList(raw):
	"""Distro names from `wsl.exe -l -q` (UTF-16LE output)."""
	if raw is None:
		return []
	text = raw.decode("utf-16-le", errors="ignore") if isinstance(raw, bytes) else raw
	return [l.strip().strip("\x00") for l in text.replace("\x00", "").splitlines() if l.strip().strip("\x00")]


# ---------------------------------------------------------------- probe (Windows access)
class Probe:
	"""Real Windows lookups. Tests use a fake with the same methods."""

	def env(self, name):
		return os.environ.get(name)

	def exists(self, path):
		return bool(path) and os.path.exists(path)

	def which(self, name):
		exts = [""] + os.environ.get("PATHEXT", ".EXE").lower().split(";")
		for d in os.environ.get("PATH", "").split(os.pathsep):
			for e in exts:
				p = os.path.join(d.strip('"'), name if name.lower().endswith(e) else name + e)
				if e and os.path.isfile(p):
					return p
		return None

	def reg(self, root, key, value=""):
		try:
			import winreg
		except ImportError:
			return None
		hive = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}[root]
		for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
			try:
				with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view) as k:
					return str(winreg.QueryValueEx(k, value)[0])
			except OSError:
				continue
		return None

	def regSubkeys(self, root, key):
		try:
			import winreg
		except ImportError:
			return []
		hive = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}[root]
		try:
			with winreg.OpenKey(hive, key) as k:
				names, i = [], 0
				while True:
					try:
						names.append(winreg.EnumKey(k, i))
					except OSError:
						return names
					i += 1
		except OSError:
			return []

	def run(self, args, timeout=5):
		try:
			flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
			r = subprocess.run(args, capture_output=True, timeout=timeout, creationflags=flags)
			return r.stdout if r.returncode == 0 else None
		except (OSError, subprocess.SubprocessError):
			return None

	def readText(self, path):
		try:
			with open(path, encoding="utf-8-sig") as f:
				return f.read()
		except OSError:
			return None

	def listdir(self, path):
		try:
			return os.listdir(path)
		except OSError:
			return []


# ---------------------------------------------------------------- detection
def _first(probe, *paths):
	for p in paths:
		if p and probe.exists(p):
			return p
	return None


def _pf(probe, *parts):
	"""Same relative path under Program Files (64-bit), Program Files (x86) and the user's Programs folder."""
	bases = [probe.env("ProgramW6432"), probe.env("ProgramFiles"), probe.env("ProgramFiles(x86)")]
	local = probe.env("LOCALAPPDATA")
	if local:
		bases.append(os.path.join(local, "Programs"))
	return [os.path.join(b, *parts) for b in bases if b]


def findWindowsTerminal(probe):
	local = probe.env("LOCALAPPDATA") or ""
	return probe.which("wt.exe") or _first(probe, os.path.join(local, "Microsoft", "WindowsApps", "wt.exe"))


def wtSettingsPaths(probe):
	local = probe.env("LOCALAPPDATA") or ""
	return [
		os.path.join(local, "Packages", "Microsoft.WindowsTerminal_8wekyb3d8bbwe", "LocalState", "settings.json"),
		os.path.join(local, "Packages", "Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe", "LocalState", "settings.json"),
		os.path.join(local, "Microsoft", "Windows Terminal", "settings.json"),
	]


def findGit(probe):
	inst = probe.reg("HKLM", r"SOFTWARE\GitForWindows", "InstallPath") or probe.reg("HKCU", r"SOFTWARE\GitForWindows", "InstallPath")
	cands = [inst] if inst else []
	cands += _pf(probe, "Git")
	for root in cands:
		if probe.exists(os.path.join(root, "git-bash.exe")):
			return root
	return None


def findMsys2(probe):
	for root in ("C:\\msys64", "C:\\msys2", os.path.join(probe.env("USERPROFILE") or "", "msys64")):
		if probe.exists(os.path.join(root, "msys2_shell.cmd")):
			return root
	return None


def findCygwin(probe):
	root = probe.reg("HKLM", r"SOFTWARE\Cygwin\setup", "rootdir")
	for r in ([root] if root else []) + ["C:\\cygwin64", "C:\\cygwin"]:
		if probe.exists(os.path.join(r, "bin", "mintty.exe")):
			return r
	return None


def puttySessions(probe):
	names = []
	for k in probe.regSubkeys("HKCU", r"Software\SimonTatham\PuTTY\Sessions"):
		n = unquote(k)
		if n != "Default Settings":
			names.append(n)
	return sorted(names, key=str.lower)


def kittySessions(probe, kittyPath):
	names = [unquote(k) for k in probe.regSubkeys("HKCU", r"Software\9bis.com\KiTTY\Sessions")]
	if kittyPath:
		names += [unquote(f) for f in probe.listdir(os.path.join(os.path.dirname(kittyPath), "Sessions"))]
	return sorted({n for n in names if n != "Default Settings"}, key=str.lower)


def findVisualStudio(probe):
	pf86 = probe.env("ProgramFiles(x86)") or "C:\\Program Files (x86)"
	vswhere = os.path.join(pf86, "Microsoft Visual Studio", "Installer", "vswhere.exe")
	if not probe.exists(vswhere):
		return None
	out = probe.run([vswhere, "-latest", "-products", "*", "-property", "installationPath"])
	if not out:
		return None
	path = out.decode("utf-8", errors="ignore").strip().splitlines()[0].strip() if out.strip() else ""
	return path if path and probe.exists(os.path.join(path, "Common7", "Tools", "VsDevCmd.bat")) else None


def N(th, en):
	return {"th": th, "en": en}


def detect(probe, customPrograms=(), kittyPath=""):
	"""All launcher entries available on this computer, in display order."""
	entries = []
	sysroot = probe.env("SystemRoot") or "C:\\Windows"
	sys32 = os.path.join(sysroot, "System32")
	wt = findWindowsTerminal(probe)

	def wtWrap(folder, inner, title=None):
		params = f"-d {q(folder)}"
		if title:
			params += f" --title {q(title)}"
		return Launch(wt, wtEscape(f"{params} -- {inner}"))

	# --- Windows
	cmd = probe.env("ComSpec") or os.path.join(sys32, "cmd.exe")
	entries.append(Entry(
		"cmd", N("Command Prompt (cmd)", "Command Prompt (cmd)"), "windows", GOOD,
		lambda f: Launch(cmd, f'/K cd /d "{f}"', f),
	))
	ps = os.path.join(sys32, "WindowsPowerShell", "v1.0", "powershell.exe")
	entries.append(Entry(
		"powershell", N("Windows PowerShell", "Windows PowerShell"), "windows", GOOD,
		lambda f: Launch(ps, f'-NoExit -Command "Set-Location -LiteralPath {psQuote(f)}"', f),
	))
	pwsh = probe.which("pwsh.exe") or _first(probe, *_pf(probe, "PowerShell", "7", "pwsh.exe"))
	if pwsh:
		entries.append(Entry(
			"pwsh", N("PowerShell 7", "PowerShell 7"), "windows", GOOD,
			lambda f: Launch(pwsh, f"-NoExit -WorkingDirectory {q(f)}", f),
		))

	# --- Windows Terminal and its profiles
	if wt:
		entries.append(Entry(
			"wt", N("Windows Terminal (โปรไฟล์เริ่มต้น)", "Windows Terminal (default profile)"), "wt", GOOD,
			lambda f: Launch(wt, wtEscape(f"-d {q(f)}"), f),
		))
		seen = set()
		for path in wtSettingsPaths(probe):
			text = probe.readText(path)
			for name in wtProfiles(text) if text else []:
				if name in seen:
					continue
				seen.add(name)
				entries.append(Entry(
					f"wt:{name}", N(f"Windows Terminal: {name}", f"Windows Terminal: {name}"), "wt", GOOD,
					lambda f, n=name: Launch(wt, wtEscape(f"-d {q(f)} -p {q(n)}"), f),
				))

	# --- Linux-style shells (can run inside Windows Terminal)
	git = findGit(probe)
	if git:
		bash = os.path.join(git, "bin", "bash.exe")
		entries.append(Entry(
			"gitbash", N("Git Bash", "Git Bash"), "linux", GOOD,
			lambda f: Launch(os.path.join(git, "git-bash.exe"), q(f"--cd={f}"), f),
			wtBuild=(lambda f: wtWrap(f, f"{q(bash)} -i -l", "Git Bash")) if wt else None,
		))
	msys = findMsys2(probe)
	if msys:
		script = os.path.join(msys, "msys2_shell.cmd")
		for env, label in (("ucrt64", "UCRT64"), ("mingw64", "MINGW64"), ("msys", "MSYS"), ("clang64", "CLANG64")):
			entries.append(Entry(
				f"msys2:{env}", N(f"MSYS2 {label}", f"MSYS2 {label}"), "linux", TEST,
				lambda f, e=env: Launch(script, f"-{e} -where {q(f)}", f),
				wtBuild=(lambda f, e=env, t=label: wtWrap(f, f"{q(script)} -defterm -here -no-start -{e}", f"MSYS2 {t}")) if wt else None,
			))
	cyg = findCygwin(probe)
	if cyg:
		mintty = os.path.join(cyg, "bin", "mintty.exe")
		envExe = os.path.join(cyg, "bin", "env.exe")
		entries.append(Entry(
			"cygwin", N("Cygwin", "Cygwin"), "linux", TEST,
			lambda f: Launch(mintty, "-i /Cygwin-Terminal.ico /bin/env CHERE_INVOKING=1 /bin/bash --login -i", f),
			wtBuild=(lambda f: wtWrap(f, f"{q(envExe)} CHERE_INVOKING=1 /bin/bash --login -i", "Cygwin")) if wt else None,
			admin=False,  # mintty does not keep the folder when elevated
		))
	wsl = os.path.join(sys32, "wsl.exe")
	if probe.exists(wsl):
		for distro in parseWslList(probe.run([wsl, "-l", "-q"])):
			entries.append(Entry(
				f"wsl:{distro}", N(f"WSL: {distro}", f"WSL: {distro}"), "linux", GOOD,
				lambda f, d=distro: Launch(wsl, f"-d {q(d)} --cd {q(f)}", f),
				wtBuild=(lambda f, d=distro: wtWrap(f, f"{q(wsl)} -d {q(d)}", d)) if wt else None,
			))
	nu = probe.which("nu.exe")
	if nu:
		entries.append(Entry(
			"nushell", N("Nushell", "Nushell"), "linux", TEST,
			lambda f: Launch(nu, "", f),
			wtBuild=(lambda f: wtWrap(f, q(nu), "Nushell")) if wt else None,
			admin=False,
		))

	# --- Remote servers
	putty = probe.which("putty.exe") or _first(probe, *_pf(probe, "PuTTY", "putty.exe"))
	if putty:
		entries.append(Entry(
			"putty", N("PuTTY (เปิดโปรแกรม)", "PuTTY (open program)"), "ssh", GOOD,
			lambda f: Launch(putty, "", f), usesFolder=False,
		))
		for s in puttySessions(probe):
			entries.append(Entry(
				f"putty:{s}", N(f"PuTTY: เชื่อมต่อ {s}", f"PuTTY: connect to {s}"), "ssh", GOOD,
				lambda f, n=s: Launch(putty, f"-load {q(n)}", f), usesFolder=False,
			))
	kitty = (kittyPath if kittyPath and probe.exists(kittyPath) else None) or probe.which("kitty.exe") \
		or _first(probe, *_pf(probe, "KiTTY", "kitty.exe"))
	if kitty:
		entries.append(Entry(
			"kitty", N("KiTTY (เปิดโปรแกรม)", "KiTTY (open program)"), "ssh", GOOD,
			lambda f: Launch(kitty, "", f), usesFolder=False,
		))
		for s in kittySessions(probe, kitty):
			entries.append(Entry(
				f"kitty:{s}", N(f"KiTTY: เชื่อมต่อ {s}", f"KiTTY: connect to {s}"), "ssh", GOOD,
				lambda f, n=s: Launch(kitty, f"-load {q(n)}", f), usesFolder=False,
			))

	# --- Other terminal programs
	cmderRoot = probe.env("CMDER_ROOT")
	cmder = _first(probe, os.path.join(cmderRoot, "Cmder.exe") if cmderRoot else None) or probe.which("Cmder.exe")
	if cmder:
		entries.append(Entry("cmder", N("Cmder", "Cmder"), "emulators", TEST, lambda f: Launch(cmder, f"/START {q(f)}", f)))
	conemu = _first(probe, *_pf(probe, "ConEmu", "ConEmu64.exe"))
	if conemu:
		entries.append(Entry("conemu", N("ConEmu", "ConEmu"), "emulators", TEST, lambda f: Launch(conemu, f"-Dir {q(f)}", f)))
	tabby = _first(probe, *_pf(probe, "Tabby", "Tabby.exe"))
	if tabby:
		entries.append(Entry("tabby", N("Tabby", "Tabby"), "emulators", LIMITED, lambda f: Launch(tabby, f"open {q(f)}", f)))
	wez = probe.which("wezterm-gui.exe") or _first(probe, *_pf(probe, "WezTerm", "wezterm-gui.exe"))
	if wez:
		entries.append(Entry("wezterm", N("WezTerm", "WezTerm"), "emulators", LIMITED, lambda f: Launch(wez, f"start --cwd {q(f)}", f)))
	ala = probe.which("alacritty.exe") or _first(probe, *_pf(probe, "Alacritty", "alacritty.exe"))
	if ala:
		entries.append(Entry("alacritty", N("Alacritty", "Alacritty"), "emulators", LIMITED, lambda f: Launch(ala, f"--working-directory {q(f)}", f)))

	# --- Developer tools
	vs = findVisualStudio(probe)
	if vs:
		bat = os.path.join(vs, "Common7", "Tools", "VsDevCmd.bat")
		dll = os.path.join(vs, "Common7", "Tools", "Microsoft.VisualStudio.DevShell.dll")
		entries.append(Entry(
			"vsdevcmd", N("Developer Command Prompt (Visual Studio)", "Developer Command Prompt (Visual Studio)"), "dev", GOOD,
			lambda f: Launch(cmd, f'/K ""{bat}" && cd /d "{f}""', f),
		))
		entries.append(Entry(
			"vsdevps", N("Developer PowerShell (Visual Studio)", "Developer PowerShell (Visual Studio)"), "dev", GOOD,
			lambda f: Launch(ps, '-NoExit -Command "& { Import-Module ' + psQuote(dll)
				+ "; Enter-VsDevShell -VsInstallPath " + psQuote(vs)
				+ " -SkipAutomaticLocation; Set-Location -LiteralPath " + psQuote(f) + ' }"', f),
		))
	code = _first(probe, *_pf(probe, "Microsoft VS Code", "Code.exe"))
	if code:
		entries.append(Entry(
			"vscode", N("VS Code (เปิดโฟลเดอร์เป็นโปรเจกต์)", "VS Code (open folder)"), "dev", OTHER,
			lambda f: Launch(code, q(f), f),
		))

	# --- My programs
	for i, c in enumerate(customPrograms):
		path, args = c.get("path", ""), c.get("args", "")
		if not path:
			continue
		entries.append(Entry(
			f"custom:{c.get('name') or i}", N(c.get("name") or path, c.get("name") or path), "custom", TEST,
			lambda f, p=path, a=args: Launch(p, a.replace("{dir}", f), f),
		))
	return entries


def defaultInWT(entry, preferWT):
	return bool(preferWT and entry.canUseWT)
