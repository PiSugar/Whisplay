[English](README.md) | [中文](README_CN.md)

# PiSugar Whisplay 扩展板驱动

## 项目概览

本项目为 **PiSugar Whisplay 扩展板** 提供完整的驱动程序支持，让您可以轻松控制板载的 LCD 屏幕、物理按键和 LED 指示灯，并支持音频功能。

**支持平台：**

- Raspberry Pi（所有带 40-pin 排针的型号）
- Orange Pi Zero 2W
- MangoPi MQ Quad
- Orange Pi Zero 3W
- Luckfox Lyra Zero W
- Radxa ZERO 3W
- Radxa Cubie A7Z

Orange Pi Zero 3W 和 Radxa Cubie A7Z 仅支持 **Whisplay V2**。各板型的镜像要求、安装步骤和验证记录见[开发板兼容与安装指南](docs/board-compatibility_CN.md)。

更多详细信息请参考 [Whisplay HAT 文档](https://docs.pisugar.com/docs/product-wiki/whisplay/intro)

---

### **💡 总线信息提示 💡**

设备使用了 **I2C、SPI、I2S** 总线。其中 **I2S 和 I2C 总线** 用作音频驱动，会在安装驱动的时候自动启用。

---

### 安装

克隆项目后，统一使用自动识别安装入口：

```bash
git clone https://github.com/PiSugar/Whisplay.git --depth 1
cd Whisplay
sudo bash install_driver.sh
sudo reboot
```

使用示例脚本测试硬件功能：

```shell
cd Whisplay/example
sudo bash run_test.sh
```

### Whisplay Daemon 服务

`whisplay-daemon` 是可选的本地服务，统一管理 LCD、背光、RGB LED、按键事件和 app 前台切换。（单击切换 app，长按启动app，4下快速点击请求退出）

当前 daemon 还内置了四个系统入口：

- `Bluetooth`：进入内部页面后可扫描附近蓝牙设备，并对选中设备执行绑定/解绑
- `WiFi`：进入内部页面后可扫描附近 Wi‑Fi，选择网络并连接；Whisplay Joy 可使用屏幕键盘输入加密网络密码，原版型号仍支持外接键盘
- `Volume`：进入内部页面后可调节扬声器音量
- `Power`：进入 Power Menu，可锁屏、重启或关闭设备；锁屏后背光关闭，RGB 灯显示蓝色呼吸效果，按下 Whisplay 按钮即可唤醒

<p align="center">
  <img src="daemon/img/screenshots/whisplay_desktop.png" width="180" alt="Daemon 桌面" />
  &nbsp;&nbsp;
  <img src="daemon/img/screenshots/whisplay_bluetooth.png" width="180" alt="蓝牙页面" />
  &nbsp;&nbsp;
  <img src="daemon/img/screenshots/whisplay_wifi.png" width="180" alt="WiFi 页面" />
</p>
<p align="center"><em>左：桌面 App 列表 &nbsp;|&nbsp; 中：蓝牙管理 &nbsp;|&nbsp; 右：WiFi 连接</em></p>

如果你使用了 daemon，建议其他 app 不要直接访问硬件，而是通过注册到 daemon 来获取前台控制权和共享 framebuffer 访问。

安装并启动命令：

```shell
sudo bash daemon/install_whisplay_daemon_service.sh
systemctl status whisplay-daemon.service --no-pager
```

安装完成后，daemon 设置保存在 `~/.whisplay-daemon/settings.json`，app 入口从 `~/.whisplay-daemon/app/` 加载。

daemon 设置示例：

```json
{
  "apps_dir": "~/.whisplay-daemon/app",
  "model": "auto",
  "pisugar_home_button": "single",
  "autostart_app_id": ""
}
```

`autostart_app_id` 可填写 `~/.whisplay-daemon/app/` 中已注册 app 的 `app_id`，daemon
每次启动时会自动启动该 app；保持为空字符串或省略该字段则停留在 daemon 桌面。

默认的 `auto` 根据 PiSugar EEPROM 的产品 ID 识别型号（Joy 为 `0x0003`）。如需手动选择型号，在该设备的配置中显式设置 `model`。五轴按键映射为：S1/上
（物理 pin 32，BCM12）、S2/右（pin 33，BCM13）、S4/下（pin 31，BCM6）、
S3/左（pin 36，BCM16）、CENTER（pin 37，BCM26）。daemon 中上/下用于菜单
滚动，右键或 CENTER 确认，左键返回；原 Whisplay 按钮也可单击确认。外部 app
获得前台后可订阅五轴按下和松开事件，退出后恢复桌面导航。

`pisugar_home_button` 用于控制 PiSugar 的哪个按键事件会触发“从前台 app 返回 daemon 首页”。支持 `single`、`double`、`long`、`none`，默认值为 `single`。检测到 PiSugar3（I²C bus 1、地址 `0x57`）时，daemon 会直接读取 `0x02` 寄存器的电源键状态，以电源键单击返回首页，不再占用 PiSugar 自定义按钮的单击事件；设为 `none` 仍可关闭此功能。

查看 daemon 日志：

```shell
journalctl -u whisplay-daemon.service -f
```

如果某个 app 配置了 `use_daemon_default_log: true`，它的 stdout/stderr 会追加到：

```shell
tail -f ~/.whisplay-daemon/daemon-app.log
```

### 项目结构

仓库根目录现在按职责拆分：

- `runtime/`：Python 运行时模块，包括 `whisplay.py` 和 `whisplay_client.py`
- `install_driver.sh`：自动识别平台的驱动安装入口
- `script/`：平台安装脚本
- `daemon/`：本地硬件 daemon、其服务安装脚本，以及 `default_apps/`
- `audio/`：音频安装资源、DTS overlay，以及内置的 Whisplay 统一声卡驱动
- `example/`：面向用户的示例程序

#### 1. `runtime/whisplay.py`

  * **功能**: LCD、物理按键和 LED 的公开 Python 入口。
  * **快速验证**: 参考 `example/test.py` 文件，快速测试 LCD、LED 和按键功能。

#### 1.1 `runtime/whisplay_client.py`

  * **功能**: daemon 模式的 Python 客户端 helper。

#### 1.2 `daemon/whisplay_daemon.py`

  * **功能**: 可选的本地硬件守护进程，独占 LCD、背光、RGB LED、按键和 app 生命周期，并通过本机 Unix Socket 暴露 app 注册、切换和共享 framebuffer 接口。
  * **协议**: 按行分隔的 JSON，固定 `version: 1`
  * **默认 Socket 路径**: `/tmp/whisplay-daemon.sock`
  * **支持命令**: `health.ping`、`app.register`、`app.list`、`app.launch`、`app.autostart.set`、`app.focus.acquire`、`app.focus.release`、`app.exit.request`、`framebuffer.acquire`、`backlight.set`、`led.set`、`led.fade`、`button.get_state`、`events.subscribe`
  * **桌面交互**: 单击切换 app、长按启动/切到前台，前台 app 内快速按 4 下请求退出并回到桌面
  * **内建系统页**: 默认包含 `Bluetooth`、`WiFi`、`Volume` 和 `Power` 四个入口，均由 daemon 自身渲染，无需外部 app 进程
  * **WiFi 输入方式**: Whisplay Joy 选择加密网络后会显示微型 QWERTY 屏幕键盘。S1/S2/S4/S3 分别向上/右/下/左移动，CENTER 或短按原 Whisplay 按钮选择高亮按键；`ABC` 切换大小写及数字符号，`DEL` 删除，`SPACE` 输入空格，`JOIN` 发起连接。按住原 Whisplay 按钮达到长按阈值时会立即退出键盘并闪烁红灯，无需等待松开。原版 Whisplay 仍支持外接键盘（回车/退格/ESC）。
  * **PiSugar 返回集成**: daemon 会先通过 I²C 检测 PiSugar3；检测成功时直接使用电源键单击作为“返回首页”，并释放 PiSugar 自定义按钮单击事件。其他型号仍通过 `pisugar-server`，根据 `~/.whisplay-daemon/settings.json` 中的 `pisugar_home_button` 绑定 `single`、`double` 或 `long`；设为 `none` 可关闭此功能
  * **安装为服务**:
    ```shell
    sudo bash daemon/install_whisplay_daemon_service.sh
    ```
  * **安装结果**: 安装脚本会写入 `~/.whisplay-daemon/settings.json`，并把默认示例 app 的 JSON 同步到 `~/.whisplay-daemon/app/`
#### 2. 统一声卡驱动

  * 所有支持平台共用 `audio/whisplay-soundcard/` 中的 Whisplay 声卡驱动，支持 WM8960 和 ES8389。

  * **旧版驱动**: 旧版驱动位于 `support/wm8960` 分支。如有需要，可以先检出该分支再进行安装。

#### 3. `audio/whisplay-soundcard/`（统一声卡驱动）

  * **功能**: 内置统一声卡驱动源码、安装脚本、ALSA 配置和平台 DTS overlay。
  * **说明**: 各平台安装脚本都会直接从本工程构建并安装该驱动，不需要用户本地另有 `whisplay-soundcard` 仓库。

## 示例程序

`example` 目录下提供 4 个示例程序，如果你正在使用whisplay-daemon，你可以直接在 daemon 的桌面上看到它们的入口；如果没有使用 daemon，可以直接运行这些脚本来测试硬件功能和体验示例应用。

#### `run_test.sh`

  * **功能**: 运行完整硬件测试流程，覆盖屏幕、LED、扬声器、按键、麦克风和回放。
  * **使用方法**:
    ```shell
    cd example
    pip install -r requirements.txt --break-system-packages
    bash run_test.sh
    ```
    **效果**: 程序会先显示 logo 倒计时，再逐步展示每一项测试内容，并在最后显示简洁汇总结果。

#### `play_mp4.py`

  * **功能**: 在 LCD 屏幕上播放 MP4 视频文件。
  * **前置条件**: 确保系统已安装 `ffmpeg`：
    ```shell
    sudo apt-get install ffmpeg
    ```
  * **下载测试视频**:
    将示例 MP4 视频下载到 `example/data` 目录：
    ```shell
    cd example
    wget -O data/whisplay_test.mp4 https://img-storage.pisugar.uk/whisplay_test.mp4
    ```
  * **使用方法**:
    在 `example` 目录下执行：
    ```shell
    sudo python3 play_mp4.py --file data/whisplay_test.mp4
    ```
    **效果**: 指定的 MP4 视频将在 LCD 屏幕上播放。

#### `flappy_bird.py`

  * **功能**: 单按键 Flappy Bird 小游戏，带游戏音效。
  * **使用方法**:
    ```shell
    cd example
    sudo python3 flappy_bird.py
    ```
    **效果**: 短按控制小鸟上升，包含分数统计和 WM8960 音效输出。

#### `jump_game.py`

  * **功能**: 单按键“跳一跳”小游戏，带模拟 3D 倾斜视角和音效。
  * **使用方法**:
    ```shell
    cd example
    sudo python3 jump_game.py
    ```
    **效果**: 按住蓄力、松开跳跃，画面和性能针对 Pi Zero 2W 做了优化。

## 文档和相关项目

### 官方文档

[PiSugar Whisplay 文档](https://docs.pisugar.com/docs/product-wiki/whisplay/intro)

### 接入指南

- [Third-Party App Integration Guide](APP_INTEGRATION.md)
- [第三方 App 接入指南](APP_INTEGRATION_CN.md)

### 相关项目

| 项目 | 作者 | 说明 |
|------|------|------|
| [whisplay-chatgpt](https://github.com/PiSugar/whisplay-chatgpt) | PiSugar | 基于 Whisplay HAT 的 Raspberry Pi ChatGPT 语音助手 |
| [whisplay-ai-chatbot](https://github.com/PiSugar/whisplay-ai-chatbot) | PiSugar | 使用 Whisplay HAT 作为显示和语音控制界面的 AI 聊天机器人 |
| [whisplay-xiaozhi](https://github.com/PiSugar/whisplay-xiaozhi) | PiSugar | 基于 Raspberry Pi 和 Whisplay HAT 的小智聊天机器人客户端实现 |
| [whisplay-talk](https://github.com/PiSugar/whisplay-talk) | PiSugar | 基于 Whisplay HAT 的语音交互项目 |
| [whisplay-lumon-mdr-ui](https://github.com/PiSugar/whisplay-lumon-mdr-ui) | PiSugar | Tiny Lumon MDR 设备实现 |
| [pizero-openclaw](https://github.com/sebastianvkl/pizero-openclaw) | Sebastianvkl | 使用 Whisplay HAT 显示和语音控制的 Openclaw 项目 |
| [pisugar-wx](https://github.com/hemna/pisugar-wx) | Hemna | Whisplay HAT 天气信息显示项目 |
