# Banana Pi BPI-M2C (sprd-uis7885) prebuilt inputs

[繁體中文](README_zh-TW.md) | [简体中文](README_zh-CN.md)

Binary-only components used by the `sprd-uis7885` board family (board `bananapim2c`, Unisoc UIS7885 / T820).
No source code is included. The kernel and U-Boot are built from source:

| Part | Source |
|---|---|
| Linux 5.4.180 | [BPI-SINOVOIP/pi-linux](https://github.com/BPI-SINOVOIP/pi-linux), branch `uis7885-5.4` |
| U-Boot 2023.01 (v4.9.1) | [BPI-SINOVOIP/pi-u-boot](https://github.com/BPI-SINOVOIP/pi-u-boot), branch `uis7885-2023.01` |

At build time `fetch_sources_tools__sprd_uis7885_inputs` (in `config/sources/families/sprd-uis7885.conf`) copies these files,
decompressing the `.xz` one, into `cache/sprd-uis7885-inputs/` and unpacks `m2c-pro-v28.tar`. Each file is checked against the
SHA256 below when it is used; the build stops on a mismatch.

| File | Contents | SHA256 |
|---|---|---|
| `m2c-bootchain-p1-p40-armbian-v15.bin.xz` | First 90 MiB of the SD card: protective MBR, GPT and the vendor partitions p1–p40 (SPL, SML/TEE, logo…). p4/p8 are replaced with the U-Boot built from source | `cc513c2a11790ea68e2cededf93e733d7e4c35a5444907319dacfb662e52b972` (decompressed) |
| `m2c-uboot-signtools-v3.tar` | `fdl2_sign` and `libcrypto.so.1.1` (x86_64) that sign U-Boot for the vendor SPL | `578833debd625bd88521cbc8db8ccf6b0249c5e5acacec7ec65f9177997ecaf0` |
| `m2c-unisoc-gpu_1.0.0-m2c2_arm64.deb` | Mali-G57 userspace driver (libmali r32p0) under `/opt/unisoc/gpu` | `04b0dd99d5f60d416a4e93f1e7052f2ff0bf3b665e3b9d6ea90f201590fb76ee` |
| `m2c-unisoc-npu_1.1.0-m2c4_arm64.deb` | NPU (IMG NNA) userspace: UniAI 1.1.0 and NNA DDK 3.14 under `/opt/unisoc/npu` | `759e97d67af61f39116c76e8f6f7b5bb789e0c9beb84f6f5aad5e21816c7a948` |
| `m2c-npu-demo_1.1.0-m2c5_arm64.deb` | NPU demos (pose with squat counter, gesture) under `/opt/m2c-npu-demo`; services disabled by default | `278bfdf9171d422cd00f97c945663f97f2ac5a5ac14de958123521db0ee80e1c` |
| `m2c-pro-v28.tar` | Camera (`m2c-camera`, `gstreamer1.0-m2c-camera`) and modem (`m2c-unisoc-telephony`, `m2c-ofono`, `m2c-modem-manager`) packages for bookworm, jammy, noble and trixie, each directory with a `SHA256SUMS` | `2db41deb352f34d2c58c84d922ba929c016e448052164efb508c9367280146aa` |
| `m2c-rescue-initrd-v1.img` | BusyBox rescue initrd (no kernel modules), used by the rescue entry of `boot.scr` | `3fc5cb31bb4157f2777d7e5a8349f1f7a749a8a70ec326d6ca840aaf285610a7` |
| `m2c-grub-bundle-v7.tar` | GRUB 2.14 EFI binary, theme, boot manager template and three initrds (USB disk, NFS, rescue) for the GRUB flavor | `4bc4546d4c691f3d8be9df9603c14ba210b031c6074a55cf3c8f0d6ff844de30` |

## Building an image

x86_64 Linux build host with Docker (the Arm GNU toolchains and `fdl2_sign` are x86_64 only):

```sh
./compile.sh build BOARD=bananapim2c BRANCH=vendor RELEASE=jammy BUILD_MINIMAL=yes BUILD_DESKTOP=no \
	KERNEL_CONFIGURE=no EXPERT=yes COMPRESS_OUTPUTIMAGE=sha,img
```

- `RELEASE` can be `jammy`, `noble`, `bookworm` or `trixie`. For the XFCE desktop (noble, bookworm) replace the two `BUILD_*` options with
  `BUILD_MINIMAL=no BUILD_DESKTOP=yes DESKTOP_ENVIRONMENT=xfce DESKTOP_TIER=minimal DESKTOP_AUTOLOGIN=yes`.
- `M2C_BOOT_FLAVOR=grub` builds the GRUB flavor (graphical boot menu); the default `scr` boots the kernel from `boot.scr`.
- Write the image to an **SD card**. To install to eMMC, boot from the SD card and run `sudo m2c-emmc-install`; never write the image
  directly to eMMC (that would overwrite the board's factory NV, license and calibration data).
