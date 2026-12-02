# Banana Pi BPI-M2C（sprd-uis7885）預建輸入

[English](README.md) | [简体中文](README_zh-CN.md)

`sprd-uis7885` 板族（板子 `bananapim2c`，展銳 UIS7885／T820）用到的二進位元件，不含原始碼。核心與 U-Boot 從原始碼建置：

| 部分 | 原始碼 |
|---|---|
| Linux 5.4.180 | [BPI-SINOVOIP/pi-linux](https://github.com/BPI-SINOVOIP/pi-linux)，分支 `uis7885-5.4` |
| U-Boot 2023.01（v4.9.1） | [BPI-SINOVOIP/pi-u-boot](https://github.com/BPI-SINOVOIP/pi-u-boot)，分支 `uis7885-2023.01` |

建置時 `config/sources/families/sprd-uis7885.conf` 的 `fetch_sources_tools__sprd_uis7885_inputs` 把這些檔複製（`.xz` 先解壓）到
`cache/sprd-uis7885-inputs/`，並解開 `m2c-pro-v28.tar`。每個檔使用前都以下面的 SHA256 核對，不符就停止建置。

| 檔案 | 內容 | SHA256 |
|---|---|---|
| `m2c-bootchain-p1-p40-armbian-v15.bin.xz` | SD 卡前 90 MiB：保護性 MBR、GPT 與原廠分割 p1–p40（SPL、SML／TEE、logo…）；p4／p8 換成從原始碼建置的 U-Boot | `cc513c2a11790ea68e2cededf93e733d7e4c35a5444907319dacfb662e52b972`（解壓後） |
| `m2c-uboot-signtools-v3.tar` | 給原廠 SPL 用的 U-Boot 簽章工具 `fdl2_sign` 與 `libcrypto.so.1.1`（x86_64） | `578833debd625bd88521cbc8db8ccf6b0249c5e5acacec7ec65f9177997ecaf0` |
| `m2c-unisoc-gpu_1.0.0-m2c2_arm64.deb` | Mali-G57 使用者空間驅動（libmali r32p0），裝在 `/opt/unisoc/gpu` | `04b0dd99d5f60d416a4e93f1e7052f2ff0bf3b665e3b9d6ea90f201590fb76ee` |
| `m2c-unisoc-npu_1.1.0-m2c4_arm64.deb` | NPU（IMG NNA）使用者空間：UniAI 1.1.0 與 NNA DDK 3.14，裝在 `/opt/unisoc/npu` | `759e97d67af61f39116c76e8f6f7b5bb789e0c9beb84f6f5aad5e21816c7a948` |
| `m2c-npu-demo_1.1.0-m2c5_arm64.deb` | NPU Demo（姿態＋深蹲計數、手勢），裝在 `/opt/m2c-npu-demo`；服務預設不啟用 | `278bfdf9171d422cd00f97c945663f97f2ac5a5ac14de958123521db0ee80e1c` |
| `m2c-pro-v28.tar` | bookworm、jammy、noble、trixie 的相機（`m2c-camera`、`gstreamer1.0-m2c-camera`）與 modem（`m2c-unisoc-telephony`、`m2c-ofono`、`m2c-modem-manager`）套件，每個目錄附 `SHA256SUMS` | `2db41deb352f34d2c58c84d922ba929c016e448052164efb508c9367280146aa` |
| `m2c-rescue-initrd-v1.img` | BusyBox 救援 initrd（不含核心模組），`boot.scr` 的救援項目使用 | `3fc5cb31bb4157f2777d7e5a8349f1f7a749a8a70ec326d6ca840aaf285610a7` |
| `m2c-grub-bundle-v7.tar` | GRUB 版用的 GRUB 2.14 EFI、主題、開機管理範本與三份 initrd（USB 碟、NFS、救援） | `4bc4546d4c691f3d8be9df9603c14ba210b031c6074a55cf3c8f0d6ff844de30` |

## 建置映像

建置主機要 x86_64 Linux 與 Docker（Arm GNU 工具鏈與 `fdl2_sign` 只有 x86_64 版）：

```sh
./compile.sh build BOARD=bananapim2c BRANCH=vendor RELEASE=jammy BUILD_MINIMAL=yes BUILD_DESKTOP=no \
	KERNEL_CONFIGURE=no EXPERT=yes COMPRESS_OUTPUTIMAGE=sha,img
```

- `RELEASE` 可以是 `jammy`、`noble`、`bookworm`、`trixie`。XFCE 桌面版（noble、bookworm）把兩個 `BUILD_*` 參數換成
  `BUILD_MINIMAL=no BUILD_DESKTOP=yes DESKTOP_ENVIRONMENT=xfce DESKTOP_TIER=minimal DESKTOP_AUTOLOGIN=yes`。
- `M2C_BOOT_FLAVOR=grub` 建 GRUB 版（圖形開機選單）；預設 `scr` 由 `boot.scr` 直接開機。
- 映像寫到 **SD 卡**。要裝到 eMMC，先從 SD 卡開機再執行 `sudo m2c-emmc-install`；不要把映像直接寫進 eMMC（會蓋掉這塊板子的出廠 NV、授權與校準資料）。
