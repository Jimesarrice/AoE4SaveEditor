"""帝国时代 IV 存档修改器 —— 启动入口。

    python run.py            # 打开图形界面
    python run.py --selftest # 只跑自检（不写任何文件）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    if '--selftest' in sys.argv:
        from tests.selftest import run
        return run()
    from aoe4save.gui import main as gui_main
    gui_main()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
