# TermAssist — questions to the user through NVDA's own message dialog (gui.message.MessageDialog,
# NVDA 2025.1+), which handles focus, sounds and accessibility the way the rest of NVDA does.
# Call these on the GUI thread (from a dialog callback or wx.CallAfter).
import gui
from gui.message import DefaultButtonSet, DialogType, MessageDialog, ReturnCode


def confirmRisky(message, caption, okLabel, parent=None):
	"""Warning dialog for a high-risk action. Cancel has the focus. True when the user chose OK."""
	dlg = MessageDialog(
		parent or gui.mainFrame, message, caption,
		dialogType=DialogType.WARNING, buttons=DefaultButtonSet.OK_CANCEL,
	)
	dlg.setButtonLabel(ReturnCode.OK, okLabel)
	dlg.setDefaultFocus(ReturnCode.CANCEL)
	return dlg.ShowModal() == ReturnCode.OK


def askYesNoCancel(message, caption, yesLabel, noLabel, cancelLabel):
	"""Returns "yes", "no" or "cancel"."""
	dlg = MessageDialog(gui.mainFrame, message, caption, buttons=DefaultButtonSet.YES_NO_CANCEL)
	dlg.setButtonLabel(ReturnCode.YES, yesLabel)
	dlg.setButtonLabel(ReturnCode.NO, noLabel)
	dlg.setButtonLabel(ReturnCode.CANCEL, cancelLabel)
	res = dlg.ShowModal()
	return {ReturnCode.YES: "yes", ReturnCode.NO: "no"}.get(res, "cancel")


def alertError(message, caption, parent=None):
	MessageDialog.alert(message, caption, parent)
