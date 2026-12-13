"""Tkinter GUI for the Age of Empires IV datastore editor.

Run with:  python run.py
"""
import copy
import os
import subprocess
import sys
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import messagebox, ttk, filedialog

from . import fields as fld
from . import locate
from .datafiles import SPECS, BY_NAME
from .store import DatastoreFile
from .sync import save_document, targets_for

APP_TITLE = '帝国时代 IV 存档修改器  ·  LuaDataStore Editor'


def fmt_value(v):
    if isinstance(v, dict):
        return '{ %d 项 }' % len(v)
    if isinstance(v, list):
        return '[ %d 项 ]' % len(v)
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, float):
        if v == int(v) and abs(v) < 1e15:
            return '%.5f' % v
        return repr(v)
    if isinstance(v, str):
        return v if len(v) <= 60 else v[:57] + '...'
    return str(v)


def type_name(v):
    if isinstance(v, dict):
        return '表'
    if isinstance(v, list):
        return '数组'
    if isinstance(v, bool):
        return '布尔'
    if isinstance(v, int):
        return '整数'
    if isinstance(v, float):
        return '小数'
    if isinstance(v, str):
        return '字符串'
    return type(v).__name__


def parse_input(text, current):
    """Convert the editor text to a value of the same kind as `current`."""
    text = text.strip()
    if isinstance(current, bool):
        low = text.lower()
        if low in ('true', '1', 'yes', 'y', '是', '真'):
            return True
        if low in ('false', '0', 'no', 'n', '否', '假'):
            return False
        raise ValueError('布尔值请填 true / false')
    if isinstance(current, int):
        return int(text, 0)
    if isinstance(current, float):
        return float(text)
    if isinstance(current, str):
        return text
    raise ValueError('该类型不能直接编辑')


def game_running():
    """True / False / None(unknown)."""
    try:
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq RelicCardinal.exe', '/NH'],
                             capture_output=True, text=True, timeout=6,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return 'RelicCardinal.exe' in (out.stdout or '')
    except Exception:
        return None


class NewFieldDialog(tk.Toplevel):
    """Ask for a key name and value type when adding a child to a table."""

    TYPES = ['整数', '小数', '布尔', '字符串', '子表']

    def __init__(self, master, table_label):
        super().__init__(master)
        self.title('新增字段')
        self.transient(master)
        self.resizable(False, False)
        self.result = None
        body = ttk.Frame(self, padding=12)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='在「%s」下新增字段' % table_label).grid(
            row=0, column=0, columnspan=2, sticky='w', pady=(0, 8))
        ttk.Label(body, text='字段名').grid(row=1, column=0, sticky='w', pady=2)
        self.key_var = tk.StringVar(value='new_field')
        ttk.Entry(body, textvariable=self.key_var, width=34).grid(row=1, column=1, sticky='we', pady=2)
        ttk.Label(body, text='类型').grid(row=2, column=0, sticky='w', pady=2)
        self.type_var = tk.StringVar(value='整数')
        ttk.Combobox(body, textvariable=self.type_var, values=self.TYPES, state='readonly',
                     width=31).grid(row=2, column=1, sticky='we', pady=2)
        ttk.Label(body, text='新增项默认值为 0 / false / 空串 / 空表；\n保存时会对整个文件做完整重写。',
                  foreground='#555').grid(row=3, column=0, columnspan=2, sticky='w', pady=(8, 6))
        btns = ttk.Frame(body)
        btns.grid(row=4, column=0, columnspan=2, sticky='e')
        ttk.Button(btns, text='取消', command=self.destroy).pack(side='right', padx=4)
        ttk.Button(btns, text='添加', command=self._ok).pack(side='right')
        body.columnconfigure(1, weight=1)
        self.grab_set()
        self.bind('<Return>', lambda e: self._ok())
        self.bind('<Escape>', lambda e: self.destroy())

    def _ok(self):
        key = self.key_var.get().strip()
        if not key:
            messagebox.showwarning('提示', '字段名不能为空', parent=self)
            return
        defaults = {'整数': 0, '小数': 0.0, '布尔': False, '字符串': '', '子表': {}}
        self.result = (key, defaults[self.type_var.get()])
        self.destroy()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry('1180x760')
        self.minsize(980, 620)

        self.users_dir = None
        self.steam_root = None
        self.users = []
        self.user = None
        self.docs = {}
        self.current = None            # file name
        self.selected_path = None      # logical path tuple
        self.iid_path = {}
        self.path_iid = {}
        self.backup_root = Path(__file__).resolve().parent.parent / 'backups'
        self.spacer_img = tk.PhotoImage(width=15, height=1)   # 叶子占位，保持缩进对齐

        self._build_ui()
        self.after(200, self.initial_detect)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        toolbar = ttk.Frame(self, padding=(8, 6))
        toolbar.pack(fill='x')

        ttk.Label(toolbar, text='存档目录').pack(side='left')
        self.dir_var = tk.StringVar()
        self.dir_entry = ttk.Entry(toolbar, textvariable=self.dir_var, width=58)
        self.dir_entry.pack(side='left', padx=4)
        ttk.Button(toolbar, text='浏览…', command=self.browse_dir).pack(side='left')
        ttk.Button(toolbar, text='重新扫描', command=self.rescan).pack(side='left', padx=4)

        row2 = ttk.Frame(self, padding=(8, 0))
        row2.pack(fill='x')
        ttk.Label(row2, text='目标用户').pack(side='left')
        self.user_var = tk.StringVar()
        self.user_combo = ttk.Combobox(row2, textvariable=self.user_var, state='readonly', width=62)
        self.user_combo.pack(side='left', padx=4)
        self.user_combo.bind('<<ComboboxSelected>>', lambda e: self.on_user_changed())
        self.steam_var = tk.StringVar(value='Steam 目录：检测中…')
        ttk.Label(row2, textvariable=self.steam_var, foreground='#555').pack(side='left', padx=12)
        self.save_btn = ttk.Button(row2, text='保存到全部副本', command=self.save_all)
        self.save_btn.pack(side='right')

        paned = ttk.Panedwindow(self, orient='horizontal')
        paned.pack(fill='both', expand=True, padx=8, pady=6)

        left = ttk.Labelframe(paned, text='存档文件')
        self.file_tree = ttk.Treeview(left, columns=('kind', 'size', 'state'),
                                      show='tree headings', height=14)
        self.file_tree.heading('#0', text='文件')
        self.file_tree.heading('kind', text='格式')
        self.file_tree.heading('size', text='大小')
        self.file_tree.heading('state', text='状态')
        self.file_tree.column('#0', width=180)
        self.file_tree.column('kind', width=52, anchor='center')
        self.file_tree.column('size', width=70, anchor='e')
        self.file_tree.column('state', width=150)
        self.file_tree.tag_configure('dirty', foreground='#b00000')
        self.file_tree.tag_configure('bad', foreground='#aa0000')
        self.file_tree.pack(fill='both', expand=True)
        self.file_tree.bind('<<TreeviewSelect>>', lambda e: self.on_file_selected())
        paned.add(left, weight=1)

        right = ttk.Panedwindow(paned, orient='vertical')
        paned.add(right, weight=4)

        self.field_frame = ttk.Labelframe(right, text='字段（双击叶子节点即可在下方修改）')
        self.field_tree = ttk.Treeview(self.field_frame, columns=('value', 'type', 'help'),
                                       show='tree headings')
        self.field_tree.heading('#0', text='字段 / 路径')
        self.field_tree.heading('value', text='当前值')
        self.field_tree.heading('type', text='类型')
        self.field_tree.heading('help', text='说明')
        self.field_tree.column('#0', width=270)
        self.field_tree.column('value', width=150)
        self.field_tree.column('type', width=52, anchor='center')
        self.field_tree.column('help', width=330, stretch=True)
        self.field_tree.tag_configure('table', foreground='#0b4f8a')
        hs = ttk.Scrollbar(self.field_frame, orient='horizontal', command=self.field_tree.xview)
        vs = ttk.Scrollbar(self.field_frame, orient='vertical', command=self.field_tree.yview)
        self.field_tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        vs.pack(side='right', fill='y')
        hs.pack(side='bottom', fill='x')
        self.field_tree.pack(fill='both', expand=True)
        self.field_tree.bind('<<TreeviewSelect>>', lambda e: self.on_field_selected())
        self.field_tree.bind('<Double-1>', lambda e: self.on_field_double_click())
        self.field_tree.bind('<Delete>', lambda e: self.delete_field())
        self.field_frame.pack(fill='both', expand=True)
        right.add(self.field_frame, weight=3)

        bottom = ttk.Frame(right)
        det = ttk.Labelframe(bottom, text='字段详情与修改')
        det.pack(fill='x')
        self.detail = tk.Text(det, height=6, wrap='word', relief='flat', background='#f7f7f7')
        self.detail.pack(fill='x', padx=6, pady=(4, 2))
        self.detail.configure(state='disabled')

        edit_row = ttk.Frame(det)
        edit_row.pack(fill='x', padx=6, pady=(0, 6))
        ttk.Label(edit_row, text='新值').pack(side='left')
        self.value_var = tk.StringVar()
        self.value_entry = ttk.Entry(edit_row, textvariable=self.value_var, width=34)
        self.value_entry.pack(side='left', padx=6)
        self.value_entry.bind('<Return>', lambda e: self.apply_edit())
        ttk.Button(edit_row, text='应用修改', command=self.apply_edit).pack(side='left')
        ttk.Button(edit_row, text='还原该值', command=self.revert_edit).pack(side='left', padx=4)
        ttk.Button(edit_row, text='新增子项', command=self.add_field).pack(side='left', padx=(16, 4))
        ttk.Button(edit_row, text='删除所选', command=self.delete_field).pack(side='left')
        self.type_hint = ttk.Label(edit_row, text='', foreground='#666')
        self.type_hint.pack(side='left', padx=10)
        right.add(bottom, weight=1)

        logf = ttk.Labelframe(self, text='日志')
        logf.pack(fill='both', expand=False, padx=8, pady=(0, 8))
        self.log_text = tk.Text(logf, height=7, wrap='word', background='#101418',
                                foreground='#d6e2ea', insertbackground='#d6e2ea')
        self.log_text.pack(fill='both', expand=True)
        self._menu()

    def _menu(self):
        bar = tk.Menu(self)
        m_file = tk.Menu(bar, tearoff=0)
        m_file.add_command(label='选择存档目录…', command=self.browse_dir)
        m_file.add_command(label='重新扫描', command=self.rescan)
        m_file.add_separator()
        m_file.add_command(label='退出', command=self.destroy)
        bar.add_cascade(label='文件', menu=m_file)

        m_tool = tk.Menu(bar, tearoff=0)
        m_tool.add_command(label='炼狱：favor = 50000', command=lambda: self.quick('favor', 50000))
        m_tool.add_command(label='炼狱：favor_cap = 50000',
                           command=lambda: self.quick(('rogue_mode', 'favor_pool_conqueror', 'favor_cap'), 50000))
        m_tool.add_command(label='炼狱：所有已获天赋 level = 4', command=self.quick_perk_levels)
        m_tool.add_command(label='战役：解锁全部任务与子战役', command=self.quick_unlock_campaign)
        m_tool.add_command(label='教学：所有 timesMet 归零', command=self.quick_reset_training)
        bar.add_cascade(label='快捷修改', menu=m_tool)

        m_help = tk.Menu(bar, tearoff=0)
        m_help.add_command(label='字段说明总表', command=self.show_field_catalog)
        m_help.add_command(label='文件格式说明', command=self.show_format_doc)
        m_help.add_command(label='关于', command=self.show_about)
        bar.add_cascade(label='帮助', menu=m_help)
        self.config(menu=bar)

    # ----------------------------------------------------------- detection
    def initial_detect(self):
        self.rescan()

    def rescan(self):
        self.users_dir, self.steam_root, self.users = locate.detect(self.steam_root)
        if self.users_dir:
            self.dir_var.set(str(self.users_dir))
        if self.steam_root:
            self.steam_var.set('Steam 目录：%s' % self.steam_root)
        else:
            self.steam_var.set('Steam 目录：未找到（云端副本将跳过）')
        if not self.users:
            self.user_combo['values'] = []
            self.log('没有检测到存档：请确认游戏至少运行过一次，或用「浏览…」手动指定 Users 目录。')
            return

        def last_activity(u):
            best = 0.0
            for spec in SPECS:
                try:
                    best = max(best, (Path(u.datastore) / spec.name).stat().st_mtime)
                except OSError:
                    pass
            return best

        self.users.sort(key=last_activity, reverse=True)     # 最近玩过的排前面
        self.user_combo['values'] = [u.label() for u in self.users]
        self.user_combo.current(0)
        self.load_user(self.users[0])
        self.log('检测到 %d 个用户存档，已加载最近活跃的 %s' % (len(self.users), self.users[0].steamid))

    def browse_dir(self):
        init = str(self.users_dir) if self.users_dir else str(Path.home())
        d = filedialog.askdirectory(title='选择 ...\\My Games\\Age of Empires IV\\Users 目录',
                                    initialdir=init)
        if not d:
            return
        p = Path(d)
        if p.name.lower() == 'datastore':
            p = p.parent
        self.users_dir = p
        self.dir_var.set(str(p))
        self.users = locate.list_users(p, self.steam_root)
        self.user_combo['values'] = [u.label() for u in self.users]
        if self.users:
            self.user_combo.current(0)
            self.load_user(self.users[0])
        else:
            messagebox.showwarning('没有存档', '这个目录下没有找到 <SteamID64>\\datastore：\n%s' % p)

    def on_user_changed(self):
        i = self.user_combo.current()
        if 0 <= i < len(self.users):
            self.load_user(self.users[i])

    # --------------------------------------------------------------- docs
    def load_user(self, user):
        self.user = user
        self.docs = {}
        for spec in SPECS:
            p = Path(user.datastore) / spec.name
            if not p.is_file():
                continue
            doc = DatastoreFile(p, spec, user.steamid)
            try:
                doc.load()
            except Exception as e:
                doc.error = str(e)
                self.log('!! %s 读取失败：%s' % (spec.name, e))
            self.docs[spec.name] = doc
        self.refresh_file_list()
        first = next((s.name for s in SPECS if s.name in self.docs), None)
        if first:
            self.file_tree.selection_set(self._file_iid(first))
            self.current = first
            self.rebuild_field_tree()
        self.refresh_title()

    def _file_iid(self, name):
        return 'file::' + name

    def refresh_file_list(self, keep_selection=True):
        sel = self.current
        self.file_tree.delete(*self.file_tree.get_children())
        for spec in SPECS:
            doc = self.docs.get(spec.name)
            if doc is None:
                self.file_tree.insert('', 'end', iid=self._file_iid(spec.name), text=spec.name,
                                      values=(spec.kind.upper(), '—', '未找到'), tags=('bad',))
                continue
            if doc.error:
                state, tags = '读取失败', ('bad',)
            elif doc.is_dirty():
                state, tags = '有未保存修改', ('dirty',)
            else:
                state, tags = '已加载', ()
            targets = len(targets_for(self.user, spec)) if self.user else 1
            state = '%s（%d 份副本）' % (state, targets)
            self.file_tree.insert('', 'end', iid=self._file_iid(spec.name), text=spec.name,
                                  values=(spec.kind.upper(), '%d B' % os.path.getsize(doc.path), state),
                                  tags=tags)
        if keep_selection and sel and self._file_iid(sel) in self.file_tree.get_children():
            self.file_tree.selection_set(self._file_iid(sel))

    def on_file_selected(self):
        sel = self.file_tree.selection()
        if not sel:
            return
        iid = sel[0]
        if not iid.startswith('file::'):
            return
        name = iid.split('::', 1)[1]
        doc = self.docs.get(name)
        self.current = name
        self.selected_path = None
        self.detail_clear()
        if doc is None:
            self.rebuild_field_tree()
            self.set_detail('这个文件在当前用户目录里不存在。')
            return
        if doc.error:
            self.rebuild_field_tree()
            self.set_detail('读取失败：%s' % doc.error)
            return
        self.rebuild_field_tree()

    # --------------------------------------------------------- field tree
    def rebuild_field_tree(self):
        self.field_tree.delete(*self.field_tree.get_children())
        self.iid_path.clear()
        self.path_iid.clear()
        doc = self.docs.get(self.current)
        if doc is None or doc.error:
            return
        self._insert_children('', doc.logical_root(), ())

    def _insert_children(self, parent, node, path):
        if isinstance(node, dict):
            items = list(node.items())
        elif isinstance(node, list):
            items = list(enumerate(node))
        else:
            return
        for k, v in items:
            p = path + (k,)
            info = fld.explain(p)
            desc1 = (info.desc or '').split('\n')[0]
            is_tbl = isinstance(v, (dict, list))
            iid = self.field_tree.insert(
                parent, 'end', text=str(k),
                image=('' if is_tbl else self.spacer_img),
                values=(fmt_value(v), type_name(v), '%s · %s' % (info.label, desc1[:70])))
            self.iid_path[iid] = p
            self.path_iid[p] = iid
            if is_tbl:
                self.field_tree.item(iid, tags=('table',))
                self._insert_children(iid, v, p)
                self.field_tree.item(iid, open=(len(p) <= 1))

    def _iid_of(self, path):
        return self.path_iid.get(tuple(path))

    # ------------------------------------------------------------ details
    def detail_clear(self):
        self.detail.configure(state='normal')
        self.detail.delete('1.0', 'end')
        self.detail.insert('end', '在上面的字段树里选中一项，这里会显示它的详细解释。')
        self.detail.configure(state='disabled')
        self.value_var.set('')
        self.type_hint.configure(text='')

    def set_detail(self, text):
        self.detail.configure(state='normal')
        self.detail.delete('1.0', 'end')
        self.detail.insert('end', text)
        self.detail.configure(state='disabled')

    def on_field_selected(self):
        sel = self.field_tree.selection()
        if not sel:
            return
        path = self.iid_path.get(sel[0])
        if path is None:
            return
        self.selected_path = path
        doc = self.docs.get(self.current)
        if doc is None:
            return
        try:
            value = doc.get(path)
        except Exception:
            return
        info = fld.explain(path)
        text = info.text()
        text += '\n\n路径：%s → %s' % (self.current, ' / '.join(map(str, path)))
        text += '\n类型：%s' % type_name(value)
        if isinstance(value, (dict, list)):
            text += ('\n\n这是一个容器，双击可展开/折叠；选中它后可用「新增子项」添加字段，\n'
                     '或用「删除所选」删除整个分支。')
        self.set_detail(text)
        if isinstance(value, (dict, list)):
            self.value_var.set('')
            self.type_hint.configure(text='容器字段不可直接赋值')
        else:
            self.value_var.set(fmt_value(value))
            self.type_hint.configure(text='可直接编辑（%s）' % type_name(value))

    def on_field_double_click(self):
        sel = self.field_tree.selection()
        if not sel:
            return
        iid = sel[0]
        path = self.iid_path.get(iid)
        doc = self.docs.get(self.current)
        if path is None or doc is None:
            return
        value = doc.get(path)
        if isinstance(value, (dict, list)):
            self.field_tree.item(iid, open=not self.field_tree.item(iid, 'open'))
            return
        self.value_entry.focus_set()
        self.value_entry.selection_range(0, 'end')

    # ------------------------------------------------------------- editing
    def apply_edit(self):
        if not self.selected_path:
            messagebox.showinfo('提示', '请先在字段树里选中一个可编辑的字段。')
            return
        doc = self.docs.get(self.current)
        if doc is None:
            return
        try:
            current = doc.get(self.selected_path)
            if isinstance(current, (dict, list)):
                raise ValueError('容器字段请用「新增子项 / 删除所选」来修改')
            new = parse_input(self.value_var.get(), current)
        except ValueError as e:
            messagebox.showerror('输入有误', str(e))
            return
        if new == current:
            self.log('值没有变化：%s' % ' / '.join(map(str, self.selected_path)))
            return
        doc.set(self.selected_path, new)
        self.refresh_after_edit(doc)

    def revert_edit(self):
        doc = self.docs.get(self.current)
        if not doc or not self.selected_path:
            return
        try:
            orig = _get(doc.orig_tree, doc.phys(self.selected_path))
        except Exception:
            return
        doc.set(self.selected_path, orig)
        self.refresh_after_edit(doc)

    def refresh_after_edit(self, doc):
        path = self.selected_path
        iid = self._iid_of(path)
        if iid:
            value = doc.get(path)
            info = fld.explain(path)
            self.field_tree.item(iid, values=(
                fmt_value(value), type_name(value),
                '%s · %s' % (info.label, (info.desc or '').split('\n')[0][:70])))
        self.on_field_selected()
        self.refresh_file_list()
        self.refresh_title()
        self.log('已修改 %s：%s = %s' % (self.current, ' / '.join(map(str, path)),
                                    fmt_value(doc.get(path))))
        self._warn_if_running()

    def add_field(self):
        doc = self.docs.get(self.current)
        if not doc:
            return
        path = self.selected_path or ()
        try:
            node = doc.get(path) if path else doc.logical_root()
        except Exception:
            node = None
        if not isinstance(node, dict):
            messagebox.showinfo('提示', '请选中一个「表」节点（或根节点）再新增子项。')
            return
        dlg = NewFieldDialog(self, ' / '.join(map(str, path)) or '根节点')
        self.wait_window(dlg)
        if not dlg.result:
            return
        key, value = dlg.result
        if key in node:
            messagebox.showwarning('提示', '该字段已存在：%s' % key)
            return
        node[key] = value
        self.rebuild_field_tree()
        self.refresh_file_list()
        self.refresh_title()
        self.log('已新增字段 %s' % ' / '.join(map(str, path + (key,))))

    def delete_field(self):
        doc = self.docs.get(self.current)
        if not doc or not self.selected_path:
            messagebox.showinfo('提示', '请先选中要删除的字段。')
            return
        path = self.selected_path
        if not messagebox.askyesno('确认删除', '确定删除字段：\n%s ？' % ' / '.join(map(str, path))):
            return
        parent, key = doc.parent_of(path)
        if key not in parent:
            return
        del parent[key]
        self.selected_path = None
        self.rebuild_field_tree()
        self.refresh_file_list()
        self.refresh_title()
        self.log('已删除字段 %s' % ' / '.join(map(str, path)))

    # ------------------------------------------------------------- quick
    def _refresh_all(self):
        self.rebuild_field_tree()
        self.refresh_file_list()
        self.refresh_title()

    def quick(self, path, value):
        doc = self.docs.get('rogue_mode.rlc')
        if not doc or doc.error:
            messagebox.showwarning('提示', '炼狱模式存档未加载。')
            return
        if isinstance(path, str):
            path = ('rogue_mode', path)
        try:
            doc.get(path)
        except Exception:
            messagebox.showwarning('提示', '字段不存在：%s' % ' / '.join(map(str, path)))
            return
        doc.set(path, value)
        self._refresh_all()
        self.log('快捷修改：%s = %s' % (' / '.join(map(str, path)), value))

    def quick_perk_levels(self):
        doc = self.docs.get('rogue_mode.rlc')
        if not doc or doc.error:
            return
        perks = doc.get(('rogue_mode', 'perks'))
        n = 0
        for v in perks.values():
            if isinstance(v, dict) and 'level' in v:
                v['level'] = 4
                n += 1
        self._refresh_all()
        self.log('已把 %d 个已获天赋的等级设为 4（观测上限为 4）' % n)

    def quick_unlock_campaign(self):
        doc = self.docs.get('campaign_progress.rlt')
        if not doc or doc.error:
            messagebox.showwarning('提示', '战役进度文件未加载。')
            return
        cp = doc.logical_root()
        for name in ('mission_unlocks', 'subcampaign_unlocks'):
            for k in cp.get(name, {}):
                cp[name][k] = True
        self._refresh_all()
        self.log('已解锁全部任务与子战役（%d / %d）'
                 % (len(cp.get('mission_unlocks', {})), len(cp.get('subcampaign_unlocks', {}))))

    def quick_reset_training(self):
        doc = self.docs.get('TrainingData.rld')
        if not doc or doc.error:
            messagebox.showwarning('提示', '教学数据文件未加载。')
            return
        td = doc.logical_root()
        n = 0
        for v in td.values():
            if isinstance(v, dict) and 'timesMet' in v:
                v['timesMet'] = 0
                n += 1
        self._refresh_all()
        self.log('已把 %d 条教学提示的 timesMet 归零（提示会重新出现）' % n)

    # -------------------------------------------------------------- save
    def save_all(self):
        dirty = [d for d in self.docs.values() if d.is_dirty()]
        if not dirty:
            messagebox.showinfo('无需保存', '当前没有修改。')
            return
        if not self.user:
            return
        lines = []
        for doc in dirty:
            for path, old, new in doc.changes():
                lines.append('%s: %s  %s → %s' % (doc.spec.name, ' / '.join(map(str, path)),
                                                  fmt_value(old), fmt_value(new)))
        preview = '\n'.join(lines[:40])
        if len(lines) > 40:
            preview += '\n… 还有 %d 项' % (len(lines) - 40)
        targets_desc = []
        for doc in dirty:
            for t in targets_for(self.user, doc.spec):
                targets_desc.append('  · %-22s → %s' % (doc.spec.name, t.path))
        msg = '将要写入这些副本：\n%s\n\n修改项（%d）：\n%s\n\n继续吗？' % (
            '\n'.join(targets_desc), len(lines), preview)
        if game_running():
            msg += ('\n\n⚠ 检测到 RelicCardinal.exe 正在运行：游戏退出时会用内存数据覆盖存档，'
                    '建议先退出游戏再保存。仍然继续吗？')
        if not messagebox.askyesno('确认保存', msg):
            return
        ok = 0
        for doc in dirty:
            try:
                save_document(doc, self.user, self.backup_root, log=self.log)
                ok += 1
            except Exception as e:
                self.log('!! %s 保存失败：%s' % (doc.spec.name, e))
                traceback.print_exc()
                messagebox.showerror('保存失败', '%s：%s' % (doc.spec.name, e))
        if ok:
            self.log('已保存 %d 个文件，备份位于 %s' % (ok, self.backup_root))
            self.load_user(self.user)
            messagebox.showinfo('完成', '已保存 %d 个文件，并同步到全部副本。\n备份：%s'
                                % (ok, self.backup_root))

    # -------------------------------------------------------------- misc
    def refresh_title(self):
        n = sum(1 for d in self.docs.values() if d.is_dirty())
        title = APP_TITLE
        if self.user:
            title += '  —  %s' % self.user.steamid
        if n:
            title += '   [%d 个文件未保存]' % n
        self.title(title)

    def log(self, msg):
        self.log_text.insert('end', msg + '\n')
        self.log_text.see('end')

    def _warn_if_running(self):
        if game_running():
            self.log('⚠ 游戏正在运行：退出游戏前不要在游戏里再触发保存，否则会覆盖本次修改。')

    def show_field_catalog(self):
        self._show_text_window('字段说明总表', build_catalog_text())

    def show_format_doc(self):
        path = Path(__file__).resolve().parent.parent / 'docs' / 'FORMAT.md'
        try:
            text = path.read_text(encoding='utf-8')
        except OSError as e:
            text = '无法读取 %s：%s' % (path, e)
        self._show_text_window('文件格式说明', text)

    def _show_text_window(self, title, text):
        win = tk.Toplevel(self)
        win.title(title)
        win.geometry('900x640')
        txt = tk.Text(win, wrap='word', padx=10, pady=8)
        sb = ttk.Scrollbar(win, orient='vertical', command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        txt.pack(fill='both', expand=True)
        txt.insert('end', text)
        txt.configure(state='disabled')

    def show_about(self):
        messagebox.showinfo(
            '关于',
            '帝国时代 IV 存档修改器\n\n'
            '读取 / 修改 ...\\My Games\\Age of Empires IV\\Users\\<SteamID64>\\datastore 下的存档。\n'
            '• .rlc 为 AES-256-CBC，密钥由 SteamID64 经 CityHash64 + EVP_BytesToKey 派生\n'
            '• .rld / .rlc 明文是 “tag + 负载” 的分块流，表体按层序用 id 串联\n'
            '• 保存时同时写 游戏目录、datastore\\cloud 与 Steam 云端 remote 三处，并自动备份\n\n'
            '本工具只在本机读写文件，不联网。')


def _get(tree, path):
    node = tree
    for k in path:
        node = node[k]
    return node


def build_catalog_text():
    out = ['帝国时代 IV 存档字段说明', '=' * 34, '']
    for spec in SPECS:
        out.append('■ %s  (%s)' % (spec.title, spec.name))
        out.append('  ' + spec.desc)
        out.append('')
    out.append('■ 字段明细')
    out.append('')
    for path, info in fld.EXACT.items():
        out.append('· %s' % ' / '.join(map(str, path)))
        out.append('    名称：%s' % info.label)
        out.append('    说明：%s' % info.desc)
        if info.hint:
            out.append('    取值：%s' % info.hint)
        if info.advice:
            out.append('    建议：%s' % info.advice)
        out.append('')
    out.append('■ 通配规则（按 id 生成的字段）')
    for pat, info in fld.PATTERNS:
        out.append('· %s   ->  %s：%s' % (' / '.join(pat), info.label, info.desc))
    return '\n'.join(out)


def main():
    app = App()
    app.mainloop()


if __name__ == '__main__':
    main()
