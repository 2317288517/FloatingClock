# 浮光时钟

Windows 10/11 x64 桌面悬浮时钟。打包后的启动文件：`delivery/FloatingClock.exe`。

## 下载运行

前往 [v1.0.0 发布页](https://github.com/2317288517/FloatingClock/releases/tag/v1.0.0) 下载：

- [FloatingClock.exe](https://github.com/2317288517/FloatingClock/releases/download/v1.0.0/FloatingClock.exe)：单文件启动，无需安装 Python。
- [完整压缩包](https://github.com/2317288517/FloatingClock/releases/download/v1.0.0/FloatingClock-v1.0-win-x64.zip)：包含 EXE、使用说明及第三方许可证。

适用于 Windows 10/11 x64。每次打开默认显示非固定时钟；通过齿轮或托盘打开设置。

源码仓库不包含 EXE、虚拟环境和临时打包文件。使用方法见 [使用说明](docs/使用说明.txt)。

图钉固定位置、透明背景、鼠标穿透；字体/大小/颜色/不透明度、粗体/秒数/阴影；托盘、全局快捷键、自动保存、单实例、当前用户登录启动。

每次启动只显示非固定时钟，不自动打开设置。重复启动会显示并解锁已有时钟；齿轮和托盘可主动打开设置。

## 开发

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python src\main.py
```

## 打包与验证

```powershell
.\build.ps1
.\.venv\Scripts\python src\main.py --self-test artifacts\source-test
Start-Process -FilePath .\delivery\FloatingClock.exe -ArgumentList '--self-test artifacts\exe-test' -Wait
```

自检使用临时设置，不修改用户开机启动。输出 JSON 报告与界面截图。

## 架构

- `config.py`：类型校验、原子保存、当前用户 Run 注册表开机启动。
- `overlay.py`：透明绘制、图钉、拖动、实时刷新。
- `settings_ui.py`：外观设置，信号驱动实时预览。
- `app.py`：应用生命周期、托盘、全局快捷键、单实例与显示器位置恢复。

后续桌宠可以新增独立窗口和模型模块，在 Controller 中接入。当前版本不加载第三方插件。

兼容范围：系统置顶窗口适合窗口化/无边框游戏；不保证独占全屏覆盖。Qt 透明窗口和鼠标穿透行为参考 [Qt 官方文档](https://doc.qt.io/qtforpython-6/PySide6/QtCore/Qt.html)。

依赖：PySide6 Essentials / Qt（LGPLv3），PyInstaller（GPL with bootloader exception）。发行说明和许可证见 [第三方说明](docs/第三方说明.txt) 与 `docs/licenses/`。打包脚本会将这些说明复制到交付目录。
