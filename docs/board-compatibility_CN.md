[English](board-compatibility.md) | [中文](board-compatibility_CN.md)

# 开发板兼容与安装指南

> ⚠️ **重要硬件警告（Orange Pi Zero 3W 和 Radxa Cubie A7Z）**
> Orange Pi Zero 3W 和 Radxa Cubie A7Z **必须搭配 Whisplay V2 硬件使用**。
> 请勿连接 Whisplay V1：其按钮线路带有 5V，按下按钮会导致主板立即断电。

以下命令均从仓库根目录运行。

## Raspberry Pi

Raspberry Pi（所有带 40-pin 排针的型号）

官方 full 版本操作系统。

```bash
sudo bash script/install_raspberry_pi.sh
sudo reboot
```

如果 Raspberry Pi 启动时检测到已烧录的 PiSugar Whisplay HAT EEPROM，安装脚本会让 EEPROM 负责自动加载 `whisplay-soundcard` overlay，并移除旧安装遗留的手动 `dtoverlay=whisplay-soundcard` 配置。

## Orange Pi Zero 2W

[Orange Pi Zero 2W](http://www.orangepi.org/html/hardWare/computerAndMicrocontrollers/details/Orange-Pi-Zero-2W.html)（H618；官方 Debian Bookworm 1.0.2 / Linux 6.1.31）

```bash
sudo bash script/install_orangepi_zero2w.sh
sudo reboot
```

`audio/whisplay-soundcard/src/dts/whisplay-soundcard-orangepi-zero2w.dts`：H618 专用统一 overlay，音频 I2C1 使用物理 3/5 脚，AHUB/I2S0 使用物理 12/35/38/40 脚。安装器还会启用官方 `pi-i2c1`、`spi1-cs0-spidev` overlay（40-pin 物理 19/21/23/24 脚上的 SPI1 CS0），并把 Whisplay user overlay 写入 `/boot/orangepiEnv.txt`。

**Orange Pi OS 1.0.2 内核头文件**：官方镜像仓库没有可安装的 headers 包。在内核严格为 `6.1.31-sun50iw9` 时，安装器会下载固定版本且经过 SHA-256 校验的 headers 归档来编译统一模块；其他内核版本需要自行在 `/lib/modules/$(uname -r)/build` 提供匹配头文件。

**Orange Pi 音频约束**：H618 AHUB 固定使用 48 kHz、2 个 32-bit slot；统一驱动会设置厂商 PLL/TDM 时序，并补齐官方 6.1.31 BSP 缺少的 APBIF0 ↔ I2S0 双向路由。

## MangoPi MQ Quad

[MangoPi MQ Quad](https://linux-sunxi.org/MangoPi_MQ-Quad)（全志 H616；已在 Orange Pi OS 3.0.8 / Linux `5.16.17-sun50iw9`、ES8389 和 V1 WM8960 上验证）

```bash
sudo bash script/install_mangopi_mq_quad.sh
sudo reboot
```

已在 Orange Pi OS 3.0.8 Bullseye 镜像、厂商内核 `5.16.17-sun50iw9` 上，分别使用 ES8389 和 V1 WM8960 版 Whisplay HAT 完成真机验证。该镜像可能将主板识别为 Orange Pi Zero2，可使用 `sudo bash script/install_mangopi_mq_quad.sh` 明确选择芒果派安装器。安装后请重启加载模块和 overlay，不要热解绑 codec。

- 支持 LCD、背光、RGB LED、按键及 daemon 桌面/app 切换；Jump Game 和 Flappy Bird 已通过启用音效后的反复启动、退出测试。
- 已验证扬声器实际发声、两个麦克风通道有效录音，以及同时播放/录音、反复开关音频设备和重启后恢复。另用外部 USB 麦克风独立确认扬声器输出，并非仅通过 DMA 或数字回环判断音频正常。
- 使用 `whisplaysound` ALSA 声卡，音频总线为 48 kHz、两个 32-bit I2S slot。S16_LE、S24_LE、S32_LE 的 SoC 回环均通过声道映射和测试音频率检查。HAT 扬声器为单声道，左右声道映射在数字链路上验证。
- 游戏音频重采样需要保留 `libasound2-plugins`（芒果派安装器已包含）。可选 daemon 需另行运行 `sudo bash daemon/install_whisplay_daemon_service.sh` 安装。
- V1 WM8960 需要 `snd-soc-wm8960`，此厂商内核未附带该模块。安装器会在缺失时构建，前提是 `/lib/modules/$(uname -r)/build` 已提供匹配的内核头文件。统一驱动使用 V1 HAT 的 24 MHz 振荡器与 WM8960 自动 PLL 配置，不再将 24 MHz 直接作为 48 kHz 音频 SYSCLK。

以上结论仅覆盖已测试的 HAT 与厂商内核组合；其他镜像及内核版本未经过本轮芒果派回归验证，可能需要进一步适配。WM8960 的 `aplay` 进程耗时包含 PLL 锁定/启动开销，回归工具会单独测量录音中测试音的实际时长。`codec-loopback` 仅适用于 ES8389；WM8960 请使用 `soc-loopback` 和 `microphone`。

`audio/whisplay-soundcard/src/dts/whisplay-soundcard-mangopi-mq-quad.dts`：H616 专用统一 overlay，启用音频所需的 I2C1、AHUB/I2S0，以及 LCD 所需的 40-pin SPI1 CS0；安装器会将其写入 `/boot/orangepiEnv.txt` 的 `user_overlays`。

**MangoPi MQ Quad / Linux 5.16**：MQ overlay 会启用厂商 DMA 宽度与分频修正，以及每次流配置时的 APBIF 复位/FIFO 初始化，避免 app 切换后左右声道错位。ES8389 在 I2S 时钟稳定后初始化，保留 HAT 板载 MCLK 振荡器。这些厂商兼容处理仅作用于芒果派，不改变其他平台的时钟行为。在板上运行 `sudo python3 audio/whisplay-soundcard/scripts/test-mangopi-audio.py microphone` 可保存并分析真实扬声器到麦克风的录音；`soc-loopback`、`codec-loopback` 验证数字链路，`--format S24_LE` / `--format S32_LE` 验证更宽的 PCM 容器。测试会短暂停止并恢复 daemon，等待 daemon 就绪，同时恢复数字回环位；daemon 重启期间屏幕可能短暂黑屏。

## Orange Pi Zero 3W

[Orange Pi Zero 3W](http://www.orangepi.org/html/hardWare/computerAndMicrocontrollers/details/Orange-Pi-Zero-3W.html)（Allwinner A733；官方 Debian Bookworm 1.0.0 / Linux 6.6.98）

```bash
sudo bash script/install_orangepi_zero3w.sh
sudo reboot
```

`audio/whisplay-soundcard/src/dts/whisplay-soundcard-orangepi-zero3w.dts`：A733 专用统一 overlay，音频 TWI0 使用物理 3/5 脚，I2S0 使用物理 12/35/38/40 脚，安装器会为 LCD 启用 SPI3 CS0。I2S0 MCLK/PB4 不会被占用，因为物理 pin 7 必须保留给 LCD reset。

**Orange Pi Zero 3W 内核头文件**：在官方 `6.6.98-sun60iw2` 镜像上，安装器会下载固定版本并校验 SHA-256 的 A733 Linux 6.6.98 headers 包，调整 kernel release 后再构建模块。

## Luckfox Lyra Zero W

[Luckfox Lyra Zero W](https://wiki.luckfox.com/Luckfox-Lyra-Zero-W/)（RK3506B，厂商 Linux 6.1）

**Ubuntu / Debian** — 安装与当前厂商内核匹配的 BSP 头文件（`/lib/modules/$(uname -r)/build`），并将下方路径替换为 U-Boot 实际加载的独立 DTB。

```bash
sudo WHISPLAY_DTB=/path/to/board.dtb bash install_driver.sh
sudo reboot
```

**Buildroot / FIT 镜像** — 用厂商 SDK 构建统一声卡模块，将模块和 ALSA 配置加入 rootfs。使用仓库的 [overlay 合并脚本](../audio/whisplay-soundcard/scripts/install-luckfox-overlay.sh) 将 [Lyra 设备树 overlay](../audio/whisplay-soundcard/src/dts/whisplay-soundcard-luckfox-lyra-zero-w.dts) 合入板级 DTB，再重新打包启动镜像。

原厂 Buildroot 上，Wi-Fi 配置持久化可用 `python3 script/luckfox_wifi_config.py`（以 root 运行）。AIC8800DC 蓝牙需要 BlueZ、厂商的 `aic_btusb.ko` 和[蓝牙启动脚本](../script/luckfox_aic_bluetooth.sh)（安装为可执行的 `/etc/init.d/S99whisplay-aic-bt`）。设备树中的 HAT ID 总线通过 `i2ctransfer` 读取 EEPROM。使用 Joy 时，在启动 daemon 前运行[摇杆上拉脚本](../script/luckfox_joy_pullups.sh)。

## Radxa ZERO 3W

[Radxa ZERO 3W](https://radxa.com/products/zeros/zero3w/) (RK3566)

Debian 12 (bookworm) 官方镜像。

```bash
sudo bash script/install_radxa_zero3w.sh
sudo reboot
```

`audio/whisplay-soundcard/src/dts/whisplay-soundcard-radxa-zero3w.dts`

**功能**: Radxa ZERO 3W (RK3566) 上统一声卡驱动的设备树 overlay 源文件，配置 WM8960、ES8389、I2C3 和 I2S3 音频接口。

**说明**: 此文件会由 `install_radxa_zero3w.sh` 自动编译并安装。

## Radxa Cubie A7Z

[Radxa Cubie A7Z](https://radxa.com/products/cubie/a7z/) (Allwinner A733)

Debian 11 (bullseye) 官方镜像。

```bash
sudo bash script/install_radxa_cubie_a7z.sh
sudo reboot
```

`audio/whisplay-soundcard/src/dts/whisplay-soundcard-radxa-cubie-a7z.dts`

**功能**: Radxa Cubie A7Z (Allwinner A733) 上统一声卡驱动的设备树 overlay 源文件，配置 WM8960、ES8389、TWI7 和 I2S0 音频接口。

**音频约束**: A7Z 的厂商 I2S0 路径固定使用 48 kHz、2 个 32-bit slot；统一 machine driver 会同时设置 A733 私有的 1-bit I2S TX/RX 数据延迟，避免录音符号位错位。

**TWI 稳定性**: TWI7 使用 100 kHz engine mode；ES8389 的 regmap 事务带有限次重试和传输间隔，可吸收控制器偶发的仲裁丢失/BUS error。

**开机服务**: `whisplay-soundcard-a7z-recover.service` 和 `whisplay-soundcard-warmup.service` 会被安装但默认禁用。仅在明确需要对应 workaround 时，安装声卡驱动时设置 `WHISPLAY_A7Z_RECOVERY=1` 或 `WHISPLAY_A7Z_WARMUP=1`。

**说明**: 此文件会由 `install_radxa_cubie_a7z.sh` 自动编译并安装。
