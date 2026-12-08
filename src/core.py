"""工具箱内核：配置读写、路径解析、提权判断与进程启动。

这一层不依赖 Qt，方便单独调试与将来复用到别的壳。
"""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys

if getattr(sys, "frozen", False):
    # 打包后：配置与工具目录跟随 exe，保证整个文件夹可以整体搬走
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(APP_DIR, "tools.json")
STATE_PATH = os.path.join(APP_DIR, "state.json")
SERVER_KEY = "DesktopToolbox.v1"

# 工具路径的解析根：默认跟随 exe，可在界面上指到别处（例如把 tools 目录放在
# 另一个盘），这样仓库里的 exe 不必再复制一份 120MB 的工具包。
ROOT = APP_DIR

SW_SHOWNORMAL = 1
CREATE_NEW_CONSOLE = 0x00000010


# ---------------------------------------------------------------- 配置读写

DEFAULT_CONFIG = {"version": 1, "title": "桌面工具箱", "groups": ["全部"], "tools": []}


def load_config() -> dict:
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
        if not isinstance(cfg.get("tools"), list):
            raise ValueError("tools 字段缺失")
        return cfg
    except Exception:
        return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg: dict) -> None:
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_PATH)


def load_state() -> dict:
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_state(state: dict) -> None:
    try:
        with open(STATE_PATH, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------- 路径与权限

def set_root(path: str | None) -> str:
    """设置工具路径的解析根；传空则回到 exe 所在目录。返回生效后的根。"""
    global ROOT
    p = os.path.normpath(path) if path else ""
    ROOT = p if p and os.path.isdir(p) else APP_DIR
    return ROOT


def current_root() -> str:
    return ROOT


def resolve(tool: dict) -> str:
    path = tool.get("path", "")
    if os.path.isabs(path):
        return path
    return os.path.normpath(os.path.join(ROOT, path))


def available(tool: dict) -> bool:
    return os.path.isfile(resolve(tool))


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _shell_execute(verb: str, exe: str, args: str, cwd: str) -> bool:
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, verb, exe, args or None, cwd or None, SW_SHOWNORMAL
        )
        return int(rc) > 32
    except Exception:
        return False


# ---------------------------------------------------------------- 启动

def tool_env(tool: dict) -> dict | None:
    """按工具注入环境变量（如 JAVA_HOME 指向内置 JRE）。

    值可以是相对路径，按工具箱目录展开；Windows 上 ShellExecute 无法传环境，
    因此这类工具不应标记为需要提权。
    """
    extra = tool.get("env")
    if not isinstance(extra, dict) or not extra:
        return None
    env = os.environ.copy()
    for key, value in extra.items():
        p = str(value)
        if not os.path.isabs(p):
            p = os.path.join(ROOT, p)
        env[str(key)] = os.path.normpath(p)
    return env


def launch(tool: dict, force_admin: bool | None = None,
           extra_args: str = "", terminal: bool = False):
    """启动一个工具，返回 (是否成功, 提示文案, Popen 或 None)。"""
    exe = resolve(tool)
    if not os.path.isfile(exe):
        return False, "程序文件不存在，请右键重新定位", None

    cwd = tool.get("cwd") or os.path.dirname(exe)
    args = " ".join(x for x in (tool.get("args", ""), extra_args) if x).strip()
    need_admin = bool(tool.get("admin")) if force_admin is None else force_admin
    env = tool_env(tool)

    if terminal or tool.get("console"):
        cmdline = f'"{exe}"' + (f" {args}" if args else "")
        try:
            subprocess.Popen([os.environ.get("COMSPEC", "cmd.exe"), "/k", cmdline],
                             cwd=cwd, env=env, creationflags=CREATE_NEW_CONSOLE)
            return True, "已在独立终端中启动", None
        except Exception as exc:
            return False, f"启动失败：{exc}", None

    if need_admin and not is_admin():
        ok = _shell_execute("runas", exe, args, cwd)
        return (ok, "已请求管理员权限启动", None) if ok else (False, "管理员授权被取消", None)

    if not need_admin and is_admin() and not args:
        # 本进程已是管理员：无参数的场景交给 explorer 以登录用户身份启动，避免权限外溢。
        # 带参数（例如 Everything -search）时仍直接启动，否则参数会丢失。
        # 需要一个干净环境（例如自带 JRE）的工具也直启，explorer 无法带环境变量。
        if env is None:
            try:
                subprocess.Popen(["explorer.exe", exe])
                return True, "已降权启动", None
            except Exception:
                pass

    try:
        proc = subprocess.Popen(f'"{exe}"' + (f" {args}" if args else ""),
                                cwd=cwd, env=env, shell=False)
        return True, "已启动", proc
    except Exception as exc:
        return False, f"启动失败：{exc}", None


def relaunch_as_admin() -> bool:
    """以管理员身份重启整个工具箱（子进程将继承提权令牌）。"""
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, "--takeover"
    else:
        exe = sys.executable
        pythonw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.isfile(pythonw):
            exe = pythonw
        params = f'"{os.path.join(APP_DIR, "app.py")}" --takeover'
    return _shell_execute("runas", exe, params, APP_DIR)


def available_count(tools: list) -> int:
    return sum(1 for t in tools if available(t))


def _init_root() -> None:
    """启动时恢复上次指定的工具根目录（若仍存在）。"""
    saved = load_state().get("tools_root")
    if isinstance(saved, str) and saved and os.path.isdir(saved):
        set_root(saved)


_init_root()
