# Unisoc UIS7885 (T820) octa core 4/8GB RAM eMMC MicroSD USB-C HDMI GbE 40-pin; community supported (csc), vendor kernel 5.4
# BPI-M2C: boots from SD; m2c-emmc-install installs to eMMC without touching the factory NV. Open-source U-Boot v4.9.1 (boot menu, boot once from eMMC).
# Kernel and U-Boot are built from source (BPI-SINOVOIP/pi-linux uis7885-5.4, BPI-SINOVOIP/pi-u-boot uis7885-2023.01); prebuilt inputs are in packages/blobs/sprd-uis7885.
BOARD_NAME="BananaPi BPI-M2C"
BOARD_VENDOR="sinovoip"
BOARDFAMILY="sprd-uis7885"
BOARD_MAINTAINER=""
INTRODUCED="2026"
KERNEL_TARGET="vendor"
KERNEL_TEST_TARGET="vendor"
BOOT_FDT_FILE="sprd/m2c-0922.dtb"
BOOT_LOGO="no"
