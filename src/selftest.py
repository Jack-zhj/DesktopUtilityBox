"""功能自检：筛选、分组、启动链路、对话框校验。"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication

import app as tbx
import core

FAILED = []


def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + (f"  {extra}" if extra else ""))
    if not cond:
        FAILED.append(name)


def main() -> int:
    qapp = QApplication(sys.argv)
    win = tbx.Toolbox()

    print("[1] 初始状态")
    check("工具总数 10", len(win.tools) == 10, str(len(win.tools)))
    check("全部可见 10", len([c for c in win.cards if c.property("matched")]) == 10)
    check("7-Zip 已移除", not any(t["id"] == "sevenzip" for t in win.tools))
    check("压缩分组已移除", "压缩" not in [win.group_list.item(i).data(0x0100)
                                          for i in range(win.group_list.count())])

    print("[2] 关键词筛选")
    win._on_search("端口")
    hits = [c.tool["id"] for c in win.cards if c.property("matched")]
    check("搜索'端口'命中 tcpview+tcping", set(hits) == {"tcpview", "tcping"}, str(hits))

    win._on_search("json")
    hits = [c.tool["id"] for c in win.cards if c.property("matched")]
    check("搜索'json'命中 jsonview", "jsonview" in hits, str(hits))

    win._on_search("不存在的词")
    check("无结果时空状态已挂载", win.grid.indexOf(win.empty_label) != -1 and not win.empty_label.isHidden())
    check("无结果时计数为 0", win.count_label.text().startswith("0 /"), win.count_label.text())

    win._on_search("")
    check("清空后恢复 10", len([c for c in win.cards if c.property("matched")]) == 10)
    check("清空后空状态隐藏", win.empty_label.isHidden())

    print("[3] 分组切换")
    names = [win.group_list.item(i).data(0x0100) for i in range(win.group_list.count())]
    idx = names.index("网络诊断")
    win.group_list.setCurrentRow(idx)
    hits = [c.tool["id"] for c in win.cards if c.property("matched")]
    check("网络诊断=3 个", len(hits) == 3, str(hits))
    win.group_list.setCurrentRow(names.index("开发工具"))
    hits = [c.tool["id"] for c in win.cards if c.property("matched")]
    check("开发工具=3 个（含反编译器）", set(hits) == {"jsonview", "jdgui", "decomp"}, str(hits))
    win.group_list.setCurrentRow(0)
    check("回到全部=10", len([c for c in win.cards if c.property("matched")]) == 10)

    print("[4] 启动链路（模拟普通用户，启动 IP 工具）")
    real_admin = core.is_admin
    core.is_admin = lambda: False
    tool = next(t for t in win.tools if t["id"] == "ipcalc")
    ok, msg, proc = core.launch(tool)
    check("Popen 启动成功", ok and proc is not None, msg)
    if proc is not None:
        time.sleep(1.5)
        alive = proc.poll() is None
        check("进程内用户态仍在运行", alive)
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
    core.is_admin = real_admin

    print("[5] 缺失路径处理")
    ghost = {"id": "ghost", "name": "Ghost", "path": "tools\\nope\\nope.exe"}
    ok, msg, proc = core.launch(ghost)
    check("缺失文件不启动", not ok and "不存在" in msg, msg)
    pm = tbx.icon_for(ghost)
    check("缺失文件返回占位图标", not pm.isNull() and pm.width() == 44)

    print("[6] tcping 对话框校验")
    dlg = tbx.TcpPingDialog()
    dlg.edits[0].setText("10.0.0.1")
    dlg.edits[1].setText("443")
    dlg.edits[2].setText("5")
    dlg._accept()
    check("参数拼接正确", dlg.args == "-n 5 10.0.0.1 443", str(dlg.args))
    dlg2 = tbx.TcpPingDialog()
    dlg2.edits[1].setText("99999")
    dlg2._accept()
    check("非法端口被拦下", dlg2.args is None)

    print("[7] 路径解析")
    check("相对路径基于工具箱目录",
          core.resolve({"path": "tools\\tcpview\\tcpview64.exe"}).startswith(core.APP_DIR))
    check("tcpview64 存在", core.available({"path": "tools/tcpview/tcpview64.exe".replace("/", "\\")}))

    print("[8] Dism++ 完整性（缺 Config 会启动即退出，退出码 3）")
    dism = next((t for t in win.tools if t["id"] == "dism"), None)
    check("清单里有 Dism++", dism is not None)
    if dism is not None:
        dism_exe = core.resolve(dism)
        check("Dism++ 可执行文件存在", os.path.isfile(dism_exe), dism_exe)
        cfg_dir = os.path.join(os.path.dirname(dism_exe), "Config")
        check("Config 目录存在", os.path.isdir(cfg_dir), cfg_dir)
        for need in ("amd64\\wimgapi.dll", "amd64\\CBSHost.dll", "Data.zip",
                     "default.ui.zip", "Languages\\zh-Hans.zip"):
            p = os.path.join(cfg_dir, need)
            check(f"Config\\{need} 存在", os.path.isfile(p), "" if os.path.isfile(p) else p)

    print("[9] Dism++ 真实启动")
    if dism is not None and core.available(dism):
        ok, msg, proc = core.launch(dism)
        time.sleep(4.0)
        alive = proc.poll() is None if proc is not None else False
        check("进程存活（非立即退出）", alive, f"exit={proc.poll() if proc else 'n/a'} / {msg}")
        if proc is not None and alive:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except Exception:
                pass

    print("[10] 便携性：清单内不得出现绝对路径")
    abs_paths = [t["id"] for t in win.tools if os.path.isabs(t.get("path", ""))]
    check("所有工具均为相对路径", not abs_paths, str(abs_paths))
    for t in win.tools:
        check(f"{t['id']:<10} 位于工具箱内",
              os.path.normpath(core.resolve(t)).startswith(os.path.normpath(core.APP_DIR)),
              core.resolve(t))

    print("[11] JD-GUI 内置运行时（jlink 裁剪）")
    jd = next((t for t in win.tools if t["id"] == "jdgui"), None)
    check("清单里有 JD-GUI", jd is not None)
    if jd is not None:
        env = core.tool_env(jd)
        check("已配置 env", isinstance(env, dict) and "JAVA_HOME" in (env or {}))
        jh = (env or {}).get("JAVA_HOME", "")
        check("JAVA_HOME 指向内置运行时且为绝对路径", os.path.isabs(jh), jh)
        check("内置 javaw.exe 存在", os.path.isfile(os.path.join(jh, "bin", "javaw.exe")))
        release = os.path.join(jh, "release")
        check("release 文件存在", os.path.isfile(release))
        mods = ""
        if os.path.isfile(release):
            with open(release, "r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if line.startswith("MODULES="):
                        mods = line.strip()
        for m in ("java.base", "java.desktop", "jdk.zipfs"):
            # jdk.zipfs 是 jar 文件系统提供者，缺了会 ProviderNotFoundException
            check(f"运行时含 {m}", m in mods, mods[:80])

    print("[12] 反编译器（Vineflower / CFR，内置 Java 25 运行时）")
    dec = next((t for t in win.tools if t["id"] == "decomp"), None)
    check("清单里有反编译器", dec is not None)
    check("与 JD-GUI 同组", dec is not None and dec.get("group") == "开发工具",
          (dec or {}).get("group", ""))
    engines = tbx.engine_jars(dec) if dec else {}
    for key in ("vineflower", "cfr"):
        jar = engines.get(key, "")
        check(f"{key} 引擎 jar 存在", bool(jar) and os.path.isfile(jar), jar or "未找到")
    java = tbx.java_exe(dec) if dec else ""
    check("java.exe 存在（共用 tools\\jre）", bool(java) and os.path.isfile(java), java)
    check("JD-GUI 与反编译器共用同一运行时",
          dec is not None and next(t for t in win.tools if t["id"] == "jdgui")
          .get("env", {}).get("JAVA_HOME") == dec.get("env", {}).get("JAVA_HOME"))

    fixture = os.path.join(core.APP_DIR, "tests", "fixture_java25.jar")
    check("Java 25 测试样本存在（javac 25 编译）", os.path.isfile(fixture), fixture)
    if os.path.isfile(fixture) and dec is not None:
        import subprocess
        import tempfile
        env = core.tool_env(dec)
        for key, extra in (("vineflower", []), ("cfr", ["--outputdir"])):
            out = os.path.join(tempfile.gettempdir(), "toolbox-selftest", key)
            cmd = [java, "-jar", engines[key], fixture]
            cmd += extra + ([out] if extra else [out])
            subprocess.run(cmd, capture_output=True, timeout=300, env=env,
                           creationflags=0x08000000)
            got = []
            for root, _dirs, files in os.walk(out):
                got += [os.path.join(root, f) for f in files if f.lower().endswith(".java")]
            check(f"{key} 成功反编译 Java 25 字节码", bool(got), str(len(got)))
            if got:
                body = "".join(open(f, "r", encoding="utf-8", errors="replace").read()
                               for f in got)
                check(f"{key} 还原出 record/sealed 结构",
                      "record Point" in body and "sealed interface Shape" in body,
                      f"{len(got)} 个文件")


    print("[13] 工具目录可重定位（tools_root）")
    import tempfile
    keep = core.current_root()
    total = len(win.tools)
    check("默认根目录下全部可用", core.available_count(win.tools) == total,
          f"{core.available_count(win.tools)}/{total}")
    empty = os.path.join(tempfile.gettempdir(), "toolbox-selftest-empty")
    os.makedirs(empty, exist_ok=True)
    core.set_root(empty)
    check("指向空目录时全部失效", core.available_count(win.tools) == 0,
          f"{core.available_count(win.tools)}/{total}")
    core.set_root(keep)
    check("切回后恢复全部可用", core.available_count(win.tools) == total,
          f"{core.available_count(win.tools)}/{total}")
    core.set_root(r"Z:////不存在的目录")
    check("非法目录自动退回 exe 所在目录", core.current_root() == core.APP_DIR,
          core.current_root())
    core.set_root(keep)
    check("失效标记会随根目录刷新",
          all(c.chip_missing.isVisible() == (not core.available(c.tool))
              for c in win.cards))
    st = core.load_state()
    st.pop("tools_root", None)


    print()
    if FAILED:
        print("失败项:", FAILED)
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
