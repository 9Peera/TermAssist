# TermAssist — configuration spec.
# Registered as soon as this module is imported, before anything reads config.conf["termAssist"].
# NVDA caches a missing key, so reading the section before the spec exists would make it
# unreadable for the rest of the session (KeyError: 'termAssist').
import config

SECTION = "termAssist"
confspec = {
	"language": 'option("auto", "th", "en", default="auto")',
	"announceDone": "boolean(default=True)",
	"speakLineCount": "boolean(default=False)",
	"notifyBackground": "boolean(default=True)",
	"errorSound": "boolean(default=True)",
	"passwordGuard": "boolean(default=True)",
	"sendMethod": 'option("paste", "type", default="paste")',
	"clearLineKeys": 'string(default="control+e,control+u")',
	"promptRegex": 'string(default="")',
	"pollInterval": "integer(default=1000, min=250, max=5000)",
	"historySize": "integer(default=5000, min=500, max=50000)",
	"profileAnnounce": "boolean(default=True)",
	"extraApps": 'string(default="mobaxterm")',
	# Open terminal here
	# Keyboard users always have the item under the cursor selected, so the open folder is the default.
	"launcherUseSelected": "boolean(default=False)",
	"launcherPreferWT": "boolean(default=True)",
	"launcherShowLimited": "boolean(default=False)",
	"kittyPath": 'string(default="")',
}


def register():
	if SECTION not in config.conf.spec:
		config.conf.spec[SECTION] = confspec


register()
