# 桌面工具箱 · DesktopUtilityBox

把 10 个常用 Windows 小工具收进**一个浅色界面**里，双击即用、整目录可搬走。
清单驱动（`tools.json`），加一个工具不用改一行代码；一次提权，避免每个工具弹一次 UAC。

![主界面](docs/screenshot-main.png)

## 亮点

- **便携**：所有工具路径都是相对路径，把整个文件夹拷到 U 盘/另一台电脑照样能用（含中文、空格路径已实测）。
- **工具目录可搬家**：`tools` 不必和 exe 挨着。卡片失效时点一下「指定工具目录…」，指到任意一份 `tools/` 所在的那层即可，不必复制 100+ MB；选择会持久化。
- **内置运行时**：自带 jlink 裁剪的 Java 25 运行时（`tools/jre`，约 48 MB），JD-GUI 和反编译器都不需要本机装 Java。
- **一次提权**：需要管理员的小工具（Dism++、DiskTree）走 `ShellExecuteW(runas)`；工具箱本身可整体提权，子进程继承令牌；反过来，已提权时免提权工具用 `explorer.exe` 降权启动，避免权限外溢。
- **清单驱动**：工具定义全在 `tools.json`，卡片图标取真实 exe 图标，缺失时显示「路径失效」并可右键重新定位。
- **反编译器自带 GUI**：点卡片打开弹窗，拖入 `.class` / `.jar`，选 Vineflower 或 CFR，出源码后自动在资源管理器里选中第一个 `.java`。

| 反编译器 | JD-GUI |
|---|---|
| ![反编译器](docs/screenshot-decompiler.png) | ![JD-GUI](docs/screenshot-jdgui.png) |

## 工具清单

| 工具 | 分组 | 说明 | 需管理员 |
|---|---|---|---|
| Everything | 磁盘文件 | 全盘文件毫秒级搜索 | |
| DiskTree | 磁盘文件 | 磁盘空间可视化分析 | ✓ |
| Dism++ | 系统维护 | 系统映像与启动项维护 | ✓ |
| Geek Uninstaller | 系统维护 | 彻底卸载 + 残留清理 | |
| TCPView | 网络诊断 | 进程端口连接实时查看 | |
| tcping | 网络诊断 | TCP 端口探测（带参数对话框） | |
| IP 子网计算 | 网络诊断 | 网段/掩码计算 | |
| JSON Viewer | 开发工具 | JSON 树形格式化查看 | |
| JD-GUI | 开发工具 | Java 字节码反编译查看（≤ Java 21） | |
| 反编译器 | 开发工具 | 字节码转源码，Vineflower / CFR 双引擎（含 Java 25） | |

## 快速开始

仓库里的 `dist/桌面工具箱.exe` 只是**外壳**：第三方工具本体按各自许可分发，没有入库。三种用法：

**A. 手头已有一份完整的 tools 目录**
双击 `dist/桌面工具箱.exe` 后，卡片会显示「路径失效」——别慌，这不是坏了：
点任意卡片 →「指定工具目录…」，选中**放着 `tools` 文件夹的那一层**（例如 `桌面工具箱\`），
10 个工具会一起恢复。选择会记进 `state.json`，下次启动自动生效；
也可以右键任意卡片 →「指定工具目录…」，或「单独定位…」只修某一个工具。

**B. 用你自己的 portable 小工具**
右键卡片 →「指定程序位置…」，选中你机器上的 exe，路径会写回 `dist/tools.json`。

**C. 从源码跑**
```bash
pip install PySide6            # 需要 Python 3.10+
cd src && python app.py        # 开发模式（读取 src/tools.json）
```

## 填充工具目录

把工具按下面的路径放进 `dist/tools/`（文件名不区分大小写，路径写死在 `dist/tools.json` 里，可自行改）：

```
dist/
├── 桌面工具箱.exe
├── tools.json
└── tools/
    ├── everything/Everything.exe
    ├── disktree/disktree.exe              # 需管理员
    ├── dism/Dism++x64.exe                 # 需管理员，旁边必须有完整的 Config/ 目录
    ├── geek/geek.exe
    ├── tcpview/tcpview64.exe
    ├── tcping/tcping.exe
    ├── ipcalc/IPSubnetCalc.exe
    ├── jsonview/JsonView.exe
    ├── jdgui/jd-gui.exe                   # 依赖 tools/jre
    ├── decomp/vineflower-*.jar            # 依赖 tools/jre
    ├── decomp/cfr-*.jar
    └── jre/                               # 内置 Java 25 运行时（jlink 裁剪）
```

两个 Java 相关工具共用 `tools/jre`，在清单里通过 `env.JAVA_HOME` 注入，不污染系统环境变量。

## 加一个工具（不改代码）

在 `tools.json` 的 `tools` 数组里加一条即可，重启生效：

```json
{
  "id": "mytool",
  "name": "我的工具",
  "desc": "一句话说明",
  "path": "tools\\mytool\\mytool.exe",
  "group": "系统维护",
  "admin": false,
  "console": false,
  "tags": ["关键词", "便于搜索"],
  "tip": "鼠标悬停时的提示"
}
```

可选字段：

| 字段 | 作用 |
|---|---|
| `admin` | 需要管理员：标准用户下走 UAC，已提权时直接启动 |
| `console` | 在独立 cmd 窗口中运行（适合命令行工具） |
| `env` | 注入环境变量，值可为相对路径，运行时按工具箱目录展开 |
| `dialog` | 用内置对话框代替直接启动，目前支持 `decompile` |
| `icon_glyph` | 没有 exe 图标时用字形代替（如 `{}`） |

## 开发与打包

```bash
cd src
python selftest.py                     # 49 项功能自检（含真实反编译 Java 25 字节码样本）
python -m PyInstaller --noconfirm --onefile --windowed \
    --icon assets/icon.ico --name 桌面工具箱 app.py
```

`selftest.py` 会真实启动 Dism++、反编译 `tests/fixture_java25.jar`（javac 25 编译，major 69），并断言输出里还原出 `record` / `sealed interface`。
`assets/icon.ico` 可由 `python gen_icon.py` 重新生成。

> 没有放置工具本体时，自检里涉及「启动 / 文件完整性 / 内置 JRE」的条目会失败，属预期——先按上一节把 `tools/` 填好即可全绿。

`src/tests/` 下还有几个开发用的辅助脚本：`shot.py` 离屏截主界面，`shot_decomp.py` 截反编译弹窗，`click_e2e.py` 用 Win32 消息在真实 exe 里点一遍完整流程（要求先声明 DPI 感知，否则 `GetWindowRect` 返回的是虚拟化坐标）。

## 已知边界

- 仅支持 **x64 Windows 10/11**；exe 未做代码签名，部分杀软可能误报，加信任即可。
- **JD-GUI 1.6.6** 内置 jd-core 1.1.3，读不了 Java 22+ 字节码（会报 `Unsupported class file major version`）——要看新字节码请用「反编译器」卡片。
- **CFR 0.152** 能读新字节码，但模式匹配 `switch` 会还原成 `SwitchBootstraps.typeSwitch` 的机器码风格；Vineflower 的还原质量更好，所以设为默认。
- **Dism++** 必须带完整的 `Config/` 目录，缺了会启动即静默退出（退出码 3）。
- **Everything** 若本机已有实例在跑，会被既有实例接管窗口。
- 反编译输出默认写到 `%TEMP%\桌面工具箱-反编译\<文件名>`，可在弹窗里改。

## 许可

本项目自身的代码（`src/*.py`、`src/tools.json`、构建脚本）以 MIT 许可发布，见 [LICENSE](LICENSE)。
`dist/tools/` 与 `tools/jre` 里的第三方程序**不在本仓库内**，各自遵循原作者许可（如 JD-GUI 为 GPLv3、Vineflower 为 Apache-2.0、CFR 为 MIT、OpenJDK 运行时为 GPLv2+CE），使用与再分发请以官方发布为准。
