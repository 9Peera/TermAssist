# TermAssist — "Open terminal here" dialog.
# Author: Peera Pilarit
import os

import wx
from gui import guiHelper

from . import terminals
from .i18n import lang, tr

LEVEL_NOTE = {
	terminals.TEST: ("not yet tested with NVDA", "ยังไม่ได้ทดสอบกับ NVDA"),
	terminals.LIMITED: ("NVDA can read it only a little", "NVDA อ่านได้จำกัด"),
}


def _finish(dlg, sHelper, bHelper):
	sHelper.addDialogDismissButtons(bHelper)
	main = wx.BoxSizer(wx.VERTICAL)
	main.Add(sHelper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL | wx.EXPAND)
	main.Fit(dlg)
	dlg.SetSizer(main)
	dlg.CentreOnScreen()


class LauncherDialog(wx.Dialog):
	"""Choose a program and open it in a folder. Result: (entry, folder, admin, inWT) or a custom-program change."""

	def __init__(self, parent, folder, entries, store, preferWT, showLimited, redetect, selectedFolder=None, useSelected=False):
		super().__init__(parent, title=tr("TermAssist — Open terminal here", "TermAssist — เปิดเทอร์มินัลที่โฟลเดอร์"))
		self.lang = lang()
		self.store = store
		self.preferWT = preferWT
		self.showLimited = showLimited
		self.redetect = redetect  # callback() -> new entries
		self.result = None
		self._allEntries = entries
		s = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.folder = s.addLabeledControl(tr("&Folder:", "&โฟลเดอร์:"), wx.TextCtrl, size=(560, -1))
		self.folder.SetValue(folder)
		self._openFolder = folder
		self._selectedFolder = selectedFolder
		self.useSelected = None
		if selectedFolder:
			name = os.path.basename(selectedFolder.rstrip("\\/")) or selectedFolder
			self.useSelected = s.addItem(wx.CheckBox(self, label=tr(
				f"Open in the &selected folder instead: {name}", f"เปิดในโฟลเดอร์ที่&เลือกแทน: {name}",
			)))
			self.useSelected.SetValue(useSelected)
			self.useSelected.Bind(wx.EVT_CHECKBOX, self._onUseSelected)
			if useSelected:
				self.folder.SetValue(selectedFolder)
		browse = s.addItem(wx.Button(self, label=tr("&Browse...", "เ&ลือกโฟลเดอร์...")))
		browse.Bind(wx.EVT_BUTTON, self._onBrowse)
		self.list = s.addLabeledControl(tr("&Program:", "โปร&แกรม:"), wx.ListBox, size=(560, 280))
		self.inWT = s.addItem(wx.CheckBox(self, label=tr("Open in &Windows Terminal (best for NVDA)", "เปิดใน &Windows Terminal (NVDA อ่านได้ดีที่สุด)")))
		self.admin = s.addItem(wx.CheckBox(self, label=tr("Run as &administrator", "เปิดแบบผู้ดูแล&ระบบ")))
		b = guiHelper.ButtonHelper(wx.HORIZONTAL)
		self.openBtn = b.addButton(self, label=tr("&Open", "เ&ปิด"))
		addBtn = b.addButton(self, label=tr("Add my &own program...", "เพิ่มโปรแกรม&เอง..."))
		self.delBtn = b.addButton(self, label=tr("&Remove", "ลบ&ออก"))
		detectBtn = b.addButton(self, label=tr("Find &new programs", "ตรวจหาโปรแกรม&ใหม่"))
		b.addButton(self, id=wx.ID_CANCEL, label=tr("Cancel", "ยกเลิก"))
		self.openBtn.SetDefault()
		self.openBtn.Bind(wx.EVT_BUTTON, self._onOpen)
		addBtn.Bind(wx.EVT_BUTTON, self._onAdd)
		self.delBtn.Bind(wx.EVT_BUTTON, self._onRemove)
		detectBtn.Bind(wx.EVT_BUTTON, self._onRedetect)
		self.list.Bind(wx.EVT_LISTBOX, lambda e: self._sync())
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, self._onOpen)
		_finish(self, s, b)
		self._fill(select=store.data.get("lastLauncher"))
		self.list.SetFocus()

	# ---- list
	def _visible(self):
		items = [e for e in self._allEntries if self.showLimited or e.level != terminals.LIMITED]
		order = {g[0]: i for i, g in enumerate(terminals.GROUPS)}
		items.sort(key=lambda e: order.get(e.group, 99))  # stable: keeps detection order inside a group
		last = self.store.data.get("lastLauncher")
		items.sort(key=lambda e: 0 if e.id == last else 1)
		return items

	def _label(self, e):
		groups = {g[0]: (g[2], g[1]) for g in terminals.GROUPS}
		g = groups.get(e.group, ("", ""))
		parts = [e.label(self.lang), g[1] if self.lang == "th" else g[0]]
		note = LEVEL_NOTE.get(e.level)
		if note:
			parts.append(note[1] if self.lang == "th" else note[0])
		return " — ".join(p for p in parts if p)

	def _fill(self, select=None):
		self.items = self._visible()
		self.list.Set([self._label(e) for e in self.items])
		idx = next((i for i, e in enumerate(self.items) if e.id == select), 0)
		if self.items:
			self.list.SetSelection(idx)
		self._sync()

	def _selected(self):
		i = self.list.GetSelection()
		return self.items[i] if 0 <= i < len(self.items) else None

	def _sync(self):
		e = self._selected()
		self.openBtn.Enable(e is not None)
		self.inWT.Enable(bool(e and e.canUseWT))
		self.inWT.SetValue(bool(e and terminals.defaultInWT(e, self.preferWT)))
		self.admin.Enable(bool(e and e.admin))
		if not (e and e.admin):
			self.admin.SetValue(False)
		self.delBtn.Enable(bool(e and e.group == "custom"))
		usesFolder = not (e and not e.usesFolder)
		self.folder.Enable(usesFolder)
		if self.useSelected:
			self.useSelected.Enable(usesFolder)

	# ---- actions
	def _onUseSelected(self, evt):
		self.folder.SetValue(self._selectedFolder if self.useSelected.GetValue() else self._openFolder)

	def _onBrowse(self, evt):
		start = self.folder.GetValue() if os.path.isdir(self.folder.GetValue()) else os.path.expanduser("~")
		with wx.DirDialog(self, tr("Choose a folder", "เลือกโฟลเดอร์"), defaultPath=start) as d:
			if d.ShowModal() == wx.ID_OK:
				self.folder.SetValue(d.GetPath())
		self.list.SetFocus()

	def _onOpen(self, evt):
		e = self._selected()
		if not e:
			return
		folder = self.folder.GetValue().strip().strip('"')
		if e.usesFolder and not os.path.isdir(folder):
			wx.Bell()
			self.folder.SetFocus()
			return
		self.result = (e, folder, self.admin.GetValue() and e.admin, self.inWT.GetValue() and e.canUseWT)
		self.EndModal(wx.ID_OK)

	def _onAdd(self, evt):
		with wx.FileDialog(
			self, tr("Choose the program", "เลือกไฟล์โปรแกรม"),
			wildcard="Programs (*.exe;*.cmd;*.bat)|*.exe;*.cmd;*.bat|All files (*.*)|*.*",
			style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
		) as d:
			if d.ShowModal() != wx.ID_OK:
				return
			path = d.GetPath()
		name = wx.GetTextFromUser(
			tr("Name shown in the list:", "ชื่อที่แสดงในรายการ:"), tr("Add program", "เพิ่มโปรแกรม"),
			default_value=os.path.splitext(os.path.basename(path))[0], parent=self,
		).strip()
		if not name:
			return
		args = wx.GetTextFromUser(
			tr(
				'Arguments. Write {dir} where the folder goes, for example --cd="{dir}". Leave empty to start in the folder:',
				'อาร์กิวเมนต์ ใช้ {dir} แทนตำแหน่งโฟลเดอร์ เช่น --cd="{dir}" หรือเว้นว่างเพื่อเริ่มที่โฟลเดอร์:',
			),
			tr("Add program", "เพิ่มโปรแกรม"), parent=self,
		).strip()
		progs = self.store.data.setdefault("launchers", [])
		progs[:] = [p for p in progs if p.get("name") != name] + [{"name": name, "path": path, "args": args}]
		self.store.save()
		self._allEntries = self.redetect()
		self._fill(select=f"custom:{name}")
		self.list.SetFocus()

	def _onRemove(self, evt):
		e = self._selected()
		if not e or e.group != "custom":
			return
		name = e.id.split(":", 1)[1]
		progs = self.store.data.setdefault("launchers", [])
		progs[:] = [p for p in progs if p.get("name") != name]
		self.store.save()
		self._allEntries = self.redetect()
		self._fill()
		self.list.SetFocus()

	def _onRedetect(self, evt):
		sel = self._selected()
		self._allEntries = self.redetect()
		self._fill(select=sel.id if sel else None)
		self.list.SetFocus()
