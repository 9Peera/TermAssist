"""Check that every NVDA module and symbol TermAssist uses still exists in an NVDA source tree.

Usage:  python tools/check_nvda_api.py <path to nvda checkout>/source

It reads the add-on with `ast`, collects:
  * `import X` / `from X import Y` of NVDA modules
  * attribute uses on those modules (e.g. `inputCore.decide_executeGesture`, `gui.mainFrame`)
and looks each one up in the NVDA source (module file, then top-level names defined there).
Exit code 1 lists what is missing, so CI can warn before an API-breaking NVDA release ships.
"""
import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.join(ROOT, "addon", "globalPlugins", "termAssist")

# Standard library / third-party names that are not NVDA modules.
NOT_NVDA = {
	"ast", "collections", "ctypes", "functools", "json", "os", "re", "shlex", "sys", "time", "types",
	"urllib", "winreg", "wx", "typing", "enum", "dataclasses", "inspect", "difflib", "itertools",
	"threading", "subprocess", "ntpath", "comtypes",  # comtypes is bundled with NVDA, not in its source tree
}
# Attributes that are set at runtime or are instance members, not module-level names.
RUNTIME_ATTRS = {
	("gui", "mainFrame"),  # created when NVDA's GUI starts
	("config", "conf"),  # ConfigManager instance, created at startup
	("globalVars", "appArgs"),
}


def addonModules():
	return {f[:-3] for f in os.listdir(ADDON) if f.endswith(".py")}


def collect():
	ours = addonModules()
	uses = set()  # (module, attr or None)
	for fn in sorted(os.listdir(ADDON)):
		if not fn.endswith(".py"):
			continue
		tree = ast.parse(open(os.path.join(ADDON, fn), encoding="utf-8").read())
		aliases = {}
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				for a in node.names:
					top = a.name.split(".")[0]
					if top in NOT_NVDA or top in ours:
						continue
					uses.add((a.name, None))
					aliases[a.asname or top] = a.name if a.asname else top
			elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
				top = node.module.split(".")[0]
				if top in NOT_NVDA:
					continue
				for a in node.names:
					uses.add((node.module, a.name))
		for node in ast.walk(tree):
			if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases:
				mod = aliases[node.value.id]
				uses.add((mod, node.attr))
	return uses


def moduleFile(src, mod):
	base = os.path.join(src, *mod.split("."))
	for cand in (base + ".py", os.path.join(base, "__init__.py")):
		if os.path.isfile(cand):
			return cand
	return None


_DEF = re.compile(r"^(?:async\s+)?(?:def|class)\s+(\w+)", re.M)
_ASSIGN = re.compile(r"^(\w+)\s*(?::[^=\n]*)?=", re.M)
_IMPORT = re.compile(r"^\s*(?:from\s+\S+\s+)?import\s+(.+)$", re.M)


def _namesByText(source):
	"""Fallback for NVDA sources written for a newer Python than the one running this check
	(NVDA's development branch targets Python 3.15). Top-level names only, by line patterns."""
	names = set(_DEF.findall(source)) | set(_ASSIGN.findall(source))
	for imp in _IMPORT.findall(source):
		for part in imp.strip("() ").split(","):
			part = part.strip()
			if part:
				names.add(part.split(" as ")[-1].strip().split(".")[0])
	return names


def definedNames(path):
	source = open(path, encoding="utf-8").read()
	try:
		tree = ast.parse(source)
	except SyntaxError:
		return _namesByText(source)
	names = set()
	for node in tree.body:
		if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
			names.add(node.name)
		elif isinstance(node, ast.Assign):
			for t in node.targets:
				for n in ast.walk(t):
					if isinstance(n, ast.Name):
						names.add(n.id)
		elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and isinstance(node.target, ast.Name):
			names.add(node.target.id)
		elif isinstance(node, (ast.Import, ast.ImportFrom)):
			for a in node.names:
				names.add((a.asname or a.name).split(".")[0])
		elif isinstance(node, (ast.If, ast.Try)):
			for sub in ast.walk(node):
				if isinstance(sub, (ast.FunctionDef, ast.ClassDef)):
					names.add(sub.name)
				elif isinstance(sub, ast.Assign):
					for t in sub.targets:
						if isinstance(t, ast.Name):
							names.add(t.id)
				elif isinstance(sub, (ast.Import, ast.ImportFrom)):
					for a in sub.names:
						names.add((a.asname or a.name).split(".")[0])
	return names


def main(src):
	missing, checked = [], 0
	for mod, attr in sorted(collect(), key=lambda x: (x[0], x[1] or "")):
		path = moduleFile(src, mod)
		if path is None:
			# `from pkg import submodule`
			if attr and moduleFile(src, f"{mod}.{attr}"):
				checked += 1
				continue
			missing.append(f"module {mod}")
			continue
		if attr is None or (mod, attr) in RUNTIME_ATTRS:
			checked += 1
			continue
		if attr in definedNames(path) or moduleFile(src, f"{mod}.{attr}"):
			checked += 1
		else:
			missing.append(f"{mod}.{attr}")
	print(f"Checked {checked} NVDA API uses.")
	if missing:
		print("Missing in this NVDA version:")
		for m in missing:
			print("  -", m)
		return 1
	print("All NVDA APIs used by TermAssist are present.")
	return 0


if __name__ == "__main__":
	if len(sys.argv) != 2:
		print(__doc__)
		sys.exit(2)
	sys.exit(main(sys.argv[1]))
