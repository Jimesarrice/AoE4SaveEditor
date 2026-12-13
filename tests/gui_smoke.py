"""GUI smoke test: builds the real window, drives a few actions, then closes.

    python tests/gui_smoke.py
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aoe4save.gui import App


def main():
    app = App()
    errors = []

    def step():
        try:
            app.update()
            names = [i for i in app.file_tree.get_children()]
            print('文件节点：', names)
            # 选中炼狱模式
            rogue = 'file::rogue_mode.rlc'
            if rogue in app.file_tree.get_children():
                app.file_tree.selection_set(rogue)
                app.on_file_selected()
                app.update()
                # 找 favor 叶子
                iid = app._iid_of(('rogue_mode', 'favor'))
                print('favor 节点：', iid, '值=', app.field_tree.item(iid, 'values'))
                app.field_tree.selection_set(iid)
                app.on_field_selected()
                app.update()
                print('详情首行：', app.detail.get('1.0', 'end').strip().splitlines()[0])
                before = app.docs['rogue_mode.rlc'].get(('rogue_mode', 'favor'))
                app.value_var.set('4242')
                app.apply_edit()
                after = app.docs['rogue_mode.rlc'].get(('rogue_mode', 'favor'))
                print('apply_edit: %r -> %r, dirty=%s' % (before, after, app.docs['rogue_mode.rlc'].is_dirty()))
                assert after == 4242, '编辑未生效'
                app.revert_edit()
                back = app.docs['rogue_mode.rlc'].get(('rogue_mode', 'favor'))
                print('revert_edit -> %r, dirty=%s' % (back, app.docs['rogue_mode.rlc'].is_dirty()))
                # 快捷修改
                app.quick(('rogue_mode', 'favor'), 50000)
                print('quick favor =', app.docs['rogue_mode.rlc'].get(('rogue_mode', 'favor')))
                # 新增/删除
                root = app.docs['rogue_mode.rlc'].logical_root()
                root['rogue_mode']['__probe__'] = 1
                app._refresh_all()
                app.update()
                iid2 = app._iid_of(('rogue_mode', '__probe__'))
                print('新增探测字段节点：', iid2)
                del root['rogue_mode']['__probe__']
                app._refresh_all()
            # 文本文件
            cp = 'file::campaign_progress.rlt'
            if cp in app.file_tree.get_children():
                app.file_tree.selection_set(cp)
                app.on_file_selected()
                app.update()
                kids = app.field_tree.get_children()
                print('战役进度顶层节点数：', len(kids))
            # 说明总表
            print('字段目录长度：', len(__import__('aoe4save.gui', fromlist=['build_catalog_text']).build_catalog_text()))
        except Exception:
            errors.append(traceback.format_exc())
        finally:
            app.destroy()

    app.after(300, step)
    app.mainloop()
    if errors:
        print('SMOKE FAILED\n' + errors[0])
        return 1
    print('SMOKE OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
