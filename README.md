# 浮光时钟

Windows 10/11 x64 桌面悬浮时钟。打包后的启动文件：`delivery/FloatingClock.exe`。

## 下载运行

前往 [v1.3.2 发布页](https://github.com/2317288517/FloatingClock/releases/tag/v1.3.2) 下载：

- [FloatingClock.exe](https://github.com/2317288517/FloatingClock/releases/download/v1.3.2/FloatingClock.exe)：单文件启动，无需安装 Python。
- [完整压缩包](https://github.com/2317288517/FloatingClock/releases/download/v1.3.2/FloatingClock-v1.3.2-win-x64.zip)：包含 EXE、说明和第三方许可证。
- [SHA256 校验文件](https://github.com/2317288517/FloatingClock/releases/download/v1.3.2/SHA256SUMS.txt)。

适用于 Windows 10/11 x64。每次打开默认显示非固定时钟；通过齿轮或托盘打开设置。

源码仓库不包含 EXE、虚拟环境和临时打包文件。使用方法见 [使用说明](docs/使用说明.txt)。

图钉固定位置、透明背景、鼠标穿透；字体/大小/颜色/不透明度、粗体/秒数/阴影；托盘、全局快捷键、自动保存、单实例、当前用户登录启动。

每次启动只显示非固定时钟，不自动打开设置。重复启动会显示并解锁已有时钟；齿轮和托盘可主动打开设置。

## 本地修复

- 主题及字体下拉列表固定使用深色背景、浅色文字和清晰选中高亮，避免 Windows 浅色弹层导致白底白字。
- 拖动时钟时不显示工具栏悬停高亮，鼠标拖动产生的自动焦点也不再让设置按钮持续发亮；正常悬停、点击和键盘导航反馈保留。

## 设置入口修复

悬浮窗工具栏采用统一线条图标，左起为设置、固定、隐藏。点击调节滑杆图标打开设置。设置窗口置于上层，支持关闭后重新打开、最小化恢复和屏幕外窗口找回。

## 设置分类

设置采用固定左侧导航与右侧卡片布局，记住上次查看的分类，支持调整窗口大小。

| 分类 | 功能 |
| --- | --- |
| 系统 | 开机启动、固定/解锁、显示/隐藏、找回时钟 |
| 时钟外观 | 预设/自定义主题、实时预览、字体、大小、颜色、不透明度、粗体、秒数、阴影 |
| 快捷键 | 组合键录入、应用、恢复默认与冲突提示 |
| 关于 | 版本、GitHub 仓库、下载更新、第三方说明 |

## 时钟配置与主题

在“时钟外观”顶部选择预设主题：经典纯白、清新薄荷、暖金时刻、霓虹紫、极简细字。主题只包含外观，位置、快捷键和启动设置保持不变。

自定义外观后点击“另存为主题”，命名后自动保存。选择自定义主题可整套恢复；修改后使用“更新主题”覆盖保存，或另存为新的主题。支持重命名、删除确认、重复名称检查和重启恢复。

预设只读。点击“应用”可重新载入所选主题，删除自定义主题会保留当前时钟外观。

## 自定义快捷键

在设置左侧选择“快捷键”，点击输入框直接按下组合键，再点击“应用快捷键”。快捷键立即生效并保存，托盘菜单和时钟提示同步更新。

- 默认：`Ctrl+Alt+F8` 固定/解锁；`Ctrl+Alt+F9` 显示/隐藏。
- 支持 Ctrl/Alt/Shift 配合字母、数字、F1–F24、方向键及导航键；F12 为系统保留键。
- 相同组合、无效组合和其他程序占用会提示；更新失败保留原快捷键。
- 录入时暂停全局快捷键，离开输入框后恢复；可一键恢复默认。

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
- `themes.py`：预设、自定义主题管理、外观快照与数据校验。
- `hotkeys.py`：快捷键解析、Windows 注册、冲突回滚和录入期间暂停。
- `app.py`：应用生命周期、托盘、全局快捷键、单实例与显示器位置恢复。

后续桌宠可以新增独立窗口和模型模块，在 Controller 中接入。当前版本不加载第三方插件。

兼容范围：系统置顶窗口适合窗口化/无边框游戏；不保证独占全屏覆盖。Qt 透明窗口和鼠标穿透行为参考 [Qt 官方文档](https://doc.qt.io/qtforpython-6/PySide6/QtCore/Qt.html)。

依赖：PySide6 Essentials / Qt（LGPLv3），PyInstaller（GPL with bootloader exception）。发行说明和许可证见 [第三方说明](docs/第三方说明.txt) 与 `docs/licenses/`。打包脚本会将这些说明复制到交付目录。
