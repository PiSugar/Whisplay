"""Host-side Luckfox detection, GPIO/SPI selection and DTB install checks."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import mock_open, patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("whisplay_luckfox_test", ROOT / "runtime/whisplay.py")
whisplay = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {"spidev": types.ModuleType("spidev"), "gpiod": types.ModuleType("gpiod")}):
    spec.loader.exec_module(whisplay)


class LuckfoxTests(unittest.TestCase):
    def detect(self, model, compatible):
        files = {"/proc/device-tree/model": model, "/proc/device-tree/compatible": compatible}

        def read(path, *args, **kwargs):
            if path not in files:
                raise FileNotFoundError(path)
            return mock_open(read_data=files[path])()

        with patch("builtins.open", side_effect=read), patch.object(whisplay.glob, "glob", return_value=[]):
            return whisplay._detect_platform()

    def test_model_and_compatible_detection(self):
        self.assertEqual(self.detect("Luckfox Lyra Zero W\0", "")[0], "luckfox")
        for compatible in ("luckfox,lyra-zero-w", "luckfox,rk3506b-luckfox-lyra-zero-w", "rockchip,rk3506b-luckfox-lyra-zero-w"):
            self.assertEqual(self.detect("RK3506", compatible + "\0rockchip,rk3506\0")[0], "luckfox")

    def test_other_lyra_boards_are_not_selected(self):
        self.assertEqual(self.detect("Luckfox Lyra Ultra W", "rockchip,rk3506")[0], "unknown")
        self.assertEqual(self.detect("Luckfox Lyra Zero", "rockchip,rk3506")[0], "unknown")

    def test_existing_platform_detection(self):
        self.assertEqual(self.detect("Raspberry Pi Zero 2 W", "")[0], "rpi")
        self.assertEqual(self.detect("Radxa ZERO 3W", "")[0], "radxa")

    def test_controls_match_header_schematic(self):
        # LCD DC/RST/BL, RGB R/G/B, button, five-way Joy: native bank offsets.
        expected = {13: (0, 4), 7: (0, 2), 15: (0, 5), 22: (0, 11),
                    18: (0, 12), 16: (0, 13), 11: (0, 3), 32: (1, 26),
                    33: (1, 18), 31: (1, 11), 36: (1, 25), 37: (1, 19)}
        self.assertEqual({p: whisplay.LUCKFOX_LYRA_ZERO_W_PIN_MAP[p] for p in expected}, expected)
        self.assertEqual(len(set(whisplay.LUCKFOX_LYRA_ZERO_W_PIN_MAP.values())), 28)

    def test_board_initialization_selects_dynamic_spi_bus(self):
        methods = ("_init_gpio", "_init_spi", "_detect_hardware_version", "_detect_wm8960",
                   "set_backlight", "_reset_lcd", "_init_display", "fill_screen")
        from contextlib import ExitStack
        with ExitStack() as stack:
            for method in methods:
                stack.enter_context(patch.object(whisplay.WhisplayBoard, method))
            stack.enter_context(patch.object(whisplay, "PLATFORM", "luckfox"))
            find = stack.enter_context(patch.object(whisplay, "_find_spi_device", return_value=(2, 0)))
            board = whisplay.WhisplayBoard(enable_joystick=True)
        find.assert_called_once_with("ff120000", 0, fallback_bus=0)
        self.assertEqual((board._spi_bus, board._spi_cs), (2, 0))
        self.assertIs(board._pin_map, whisplay.LUCKFOX_LYRA_ZERO_W_PIN_MAP)


@unittest.skipUnless(all(shutil.which(x) for x in ("dtc", "fdtoverlay", "fdtget", "fdtput")), "device-tree tools required")
class OverlayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.dtb = self.directory / "board.dtb"
        base = self.directory / "board.dts"
        base.write_text('''/dts-v1/;
/ {
 compatible = "luckfox,lyra-zero-w", "rockchip,rk3506";
 pinctrl: pinctrl { gpio1: gpio@ff870000 { gpio-controller; #gpio-cells = <2>; }; pcfg_pull_none: none { bias-disable; }; };
 i2c@ff050000 { status = "disabled"; };
 spi@ff120000 { status = "disabled"; };
 sai1: sai { status = "disabled"; #sound-dai-cells = <0>; };
 untouched { value = "preserved"; };
};
''')
        subprocess.run(["dtc", "-@", "-I", "dts", "-O", "dtb", "-o", str(self.dtb), str(base)], check=True, capture_output=True)
        self.original = self.dtb.read_bytes()

    def install(self, *args, dtb=None):
        return subprocess.run(["bash", str(ROOT / "audio/whisplay-soundcard/scripts/install-luckfox-overlay.sh"),
                               str(ROOT / "audio/whisplay-soundcard/src/dts/whisplay-soundcard-luckfox-lyra-zero-w.dts"), *args],
                              env={**os.environ, "WHISPLAY_DTB": str(dtb or self.dtb)}, capture_output=True, text=True)

    def get(self, node, prop, fmt="s"):
        return subprocess.check_output(["fdtget", "-t", fmt, str(self.dtb), node, prop], text=True).strip()

    def test_preflight_install_reinstall_and_backup(self):
        result = self.install("--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.dtb.read_bytes(), self.original)
        self.assertFalse(Path(str(self.dtb) + ".whisplay-backup").exists())
        for _ in range(2):
            result = self.install()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.get("/sound", "compatible"), "pisugar,whisplay-soundcard")
            self.assertEqual(self.get("/spi@ff120000/spidev@0", "spi-max-frequency", "u"), "48000000")
            self.assertEqual(self.get("/i2c@ff050000", "status"), "okay")
            self.assertEqual(self.get("/sai", "status"), "okay")
            self.assertEqual(self.get("/untouched", "value"), "preserved")
        self.assertEqual(Path(str(self.dtb) + ".whisplay-backup").read_bytes(), self.original)
        self.assertEqual(self.get("/sound", "i2s-controller", "x"), self.get("/sai", "phandle", "x"))
        # PI1 pins 12, 35, 38 and 40 on the Lyra Zero W schematic.
        pins = self.get("/pinctrl/whisplay/sai1-pins", "rockchip,pins", "u").split()
        self.assertEqual([pins[i:i+3] for i in range(0, len(pins), 4)],
                         [["0", "14", "75"], ["0", "16", "76"], ["0", "17", "77"], ["0", "18", "78"]])
        spi = self.get("/pinctrl/whisplay/spi0-pins", "rockchip,pins", "u").split()
        self.assertEqual(spi[12:15], ["0", "10", "85"])

    def test_missing_symbols_and_wrong_soc_do_not_modify_dtb(self):
        subprocess.run(["fdtput", "-d", str(self.dtb), "/__symbols__", "sai1"], check=True)
        before = self.dtb.read_bytes()
        self.assertNotEqual(self.install().returncode, 0)
        self.assertEqual(self.dtb.read_bytes(), before)
        subprocess.run(["fdtput", "-t", "s", str(self.dtb), "/", "compatible", "rockchip,rk3566"], check=True)
        self.assertIn("Not an RK3506", self.install().stderr)

    def test_stock_dtb_without_symbols_or_sai1(self):
        source = self.directory / "stock.dts"
        source.write_text('''/dts-v1/;
/ {
 model = "Luckfox Lyra Zero W";
 compatible = "rockchip,rk3506g-demo-display-control", "rockchip,rk3506";
 #address-cells = <1>;
 #size-cells = <1>;
 clock-controller@ff9a0000 { phandle = <2>; };
 dma-controller@ff008000 { #dma-cells = <5>; phandle = <0x12>; };
 pinctrl { phandle = <0x40>; gpio@ff870000 { gpio-controller; #gpio-cells = <2>; phandle = <0x131>; }; pcfg-pull-none { phandle = <0x41>; bias-disable; }; };
 i2c@ff050000 { status = "disabled"; };
 spi@ff120000 { status = "disabled"; };
};
''')
        subprocess.run(["dtc", "-q", "-o", str(self.dtb), str(source)], check=True)
        original = self.dtb.read_bytes()
        result = self.install("--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.dtb.read_bytes(), original)

        for _ in range(2):
            result = self.install()
            self.assertEqual(result.returncode, 0, result.stderr)
            sai = "/sai@ff310000"
            self.assertEqual(self.get(sai, "status"), "okay")
            self.assertEqual(self.get(sai, "clocks", "u"), "2 159 2 160")
            self.assertEqual(self.get(sai, "dmas", "x"),
                             "12 3 ff2880a4 4000000 0 0 12 2 ff2880a4 2000000 0 0")
            self.assertEqual(self.get("/sound", "i2s-controller", "x"), self.get(sai, "phandle", "x"))
        self.assertEqual(self.dtb.with_suffix(".dtb.whisplay-backup").read_bytes(), original)

    def test_symlink_dtb_is_rejected(self):
        link = self.directory / "linked.dtb"
        link.symlink_to(self.dtb)
        self.assertNotEqual(self.install(dtb=link).returncode, 0)
        self.assertEqual(self.dtb.read_bytes(), self.original)


if __name__ == "__main__":
    unittest.main()
