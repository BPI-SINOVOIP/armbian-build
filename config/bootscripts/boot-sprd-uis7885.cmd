# BPI-M2C（sprd-uis7885）Armbian 開機腳本；由 U-Boot 的 m2c_try 載入。
# 新 U-Boot（m2c_std_boot=1）：標準 booti，PMIC／CP／DT 交接由 U-Boot 依配對 DT 自動進行。
# 舊 U-Boot（只有 m2cboot）：改用 M2C 救援 initrd，設定 m2c_start 交給 m2cboot 固定位址交接。
# 檔名、長度與 SHA256 來自 /boot/m2c-boot.env；armbianEnv.txt 設 m2c_verify=size 可略過 SHA256。
# 在 U-Boot 提示符可預設 m2c_initrd_override=rescue 或 m2c_verbosity_override=7 再 run bootcmd_mmc1。
# 7 吋 MIPI 屏（v18，開機鏈 v4）：U-Boot 依 armbianEnv.txt 的 m2c_display（hdmi｜lcd｜auto，auto 偵測屏的觸控 IC）點亮其中一路，
# 結果在 m2c_lcd_name。點亮屏（dsi1）時這裡套 sprd-m2c-lcd7.dtbo，並把 lcd_name=<面板> 放在 bootargs 最前面（v19.3：JD9365 或 ILI9881C）
# （sprd-drm 取第一個 lcd_name=）；點亮 HDMI 時 DT 不變。偵測結果 m2c_detect 以 m2c.detect= 傳給核心（m2c-display 顯示）。
# 屏模式開不起來時：在 U-Boot 提示符 setenv m2c_display_override hdmi 再 run bootcmd_mmc1。
# 修改後須以 mkimage 重新產生 boot.scr。
if test -z "${devtype}"; then setenv devtype mmc; fi
if test -z "${devnum}"; then setenv devnum 1; fi
if test -z "${distro_bootpart}"; then setenv distro_bootpart 29; fi
setenv m2c_start
setenv m2c_ready
setenv load_addr 0xd8600000
setenv verbosity 1
setenv console serial
setenv earlycon on
setenv rootfstype ext4
setenv m2c_verify sha256
setenv m2c_initrd_mode initramfs
setenv rootdev
setenv m2c_partuuid
setenv boardargs
setenv extraargs
setenv extraboardargs
setenv overlay_prefix sprd
setenv overlays
setenv user_overlays
setenv m2c_display
setenv m2c_boot
setenv m2c_lcdargs
setenv m2c_detectargs
setenv m2c_kernel
setenv m2c_kernel_bytes
setenv m2c_kernel_sha256
setenv m2c_fdt
setenv m2c_fdt_bytes
setenv m2c_fdt_sha256
setenv m2c_initrd
setenv m2c_initrd_bytes
setenv m2c_initrd_sha256
setenv m2c_rescue
setenv m2c_rescue_bytes
setenv m2c_rescue_sha256

if size ${devtype} ${devnum}:${distro_bootpart} /boot/armbianEnv.txt; then true; else exit 1; fi
if itest.q ${filesize} -le 0 || itest.q ${filesize} -gt 0x10000; then exit 1; fi
if load ${devtype} ${devnum}:${distro_bootpart} ${load_addr} /boot/armbianEnv.txt ${filesize}; then true; else exit 1; fi
if env import -t ${load_addr} ${filesize} verbosity console earlycon rootdev rootfstype m2c_partuuid boardargs extraargs extraboardargs overlay_prefix overlays user_overlays m2c_verify m2c_initrd_mode m2c_display m2c_boot; then true; else exit 1; fi
if test -n "${m2c_initrd_override}"; then setenv m2c_initrd_mode ${m2c_initrd_override}; fi
if test -n "${m2c_verbosity_override}"; then setenv verbosity ${m2c_verbosity_override}; fi
if test -n "${m2c_display_override}"; then setenv m2c_display ${m2c_display_override}; fi
if test "${m2c_std_boot}" != "1"; then
    echo "M2C_ARMBIAN：U-Boot 沒有標準交接，改用救援 initrd 與 m2cboot。"
    setenv m2c_initrd_mode rescue
fi

if size ${devtype} ${devnum}:${distro_bootpart} /boot/m2c-boot.env; then true; else exit 1; fi
if itest.q ${filesize} -le 0 || itest.q ${filesize} -gt 0x10000; then exit 1; fi
if load ${devtype} ${devnum}:${distro_bootpart} ${load_addr} /boot/m2c-boot.env ${filesize}; then true; else exit 1; fi
if env import -t ${load_addr} ${filesize} m2c_kernel m2c_kernel_bytes m2c_kernel_sha256 m2c_fdt m2c_fdt_bytes m2c_fdt_sha256 m2c_initrd m2c_initrd_bytes m2c_initrd_sha256 m2c_rescue m2c_rescue_bytes m2c_rescue_sha256; then true; else exit 1; fi
if test "${m2c_initrd_mode}" != "rescue" && test -z "${m2c_initrd}"; then
    echo "M2C_ARMBIAN：缺 initramfs-tools initrd，改用救援 initrd。"
    setenv m2c_initrd_mode rescue
fi
if test "${m2c_initrd_mode}" = "rescue"; then
    setenv m2c_initrd ${m2c_rescue}
    setenv m2c_initrd_bytes ${m2c_rescue_bytes}
    setenv m2c_initrd_sha256 ${m2c_rescue_sha256}
fi

# 逐檔：長度須等於清單且不超過上限，完整載入後再核 SHA256（m2c_verify=size 時略過）。
setenv m2c_load_file 'setenv m2c_ok; if size ${devtype} ${devnum}:${distro_bootpart} /boot/${m2c_f}; then if itest.q ${filesize} -eq ${m2c_b} && itest.q ${filesize} -le ${m2c_max}; then if load ${devtype} ${devnum}:${distro_bootpart} ${m2c_a} /boot/${m2c_f} ${m2c_b}; then if itest.q ${filesize} -eq ${m2c_b}; then if test "${m2c_verify}" = "size"; then setenv m2c_ok 1; elif hash sha256 ${m2c_a} ${filesize} m2c_hash; then if test "${m2c_hash}" = "${m2c_s}"; then setenv m2c_ok 1; fi; fi; fi; fi; fi; fi'
setenv m2c_f ${m2c_fdt}; setenv m2c_b ${m2c_fdt_bytes}; setenv m2c_s ${m2c_fdt_sha256}; setenv m2c_a ${fdt_addr_r}; setenv m2c_max 0x100000
run m2c_load_file
if test "${m2c_ok}" != "1"; then echo "M2C_ARMBIAN_FAIL：DT ${m2c_fdt}"; exit 1; fi

if test "${m2c_std_boot}" = "1"; then
    # 預留 DT 修正空間；overlay 沿用 Armbian 欄位，任一失敗即停止，不帶半套 DT 開機。
    fdt addr ${fdt_addr_r}
    fdt resize 65536
    for overlay_file in ${overlays}; do
        setenv m2c_f dtb/sprd/overlay/${overlay_prefix}-${overlay_file}.dtbo
        if load ${devtype} ${devnum}:${distro_bootpart} ${fdtoverlay_addr_r} /boot/${m2c_f}; then
            if fdt apply ${fdtoverlay_addr_r}; then echo "已套用 ${m2c_f}"; else echo "M2C_ARMBIAN_FAIL：overlay ${m2c_f}"; exit 1; fi
        else
            echo "M2C_ARMBIAN_FAIL：缺 overlay ${m2c_f}"; exit 1
        fi
    done
    for overlay_file in ${user_overlays}; do
        setenv m2c_f overlay-user/${overlay_file}.dtbo
        if load ${devtype} ${devnum}:${distro_bootpart} ${fdtoverlay_addr_r} /boot/${m2c_f}; then
            if fdt apply ${fdtoverlay_addr_r}; then echo "已套用 ${m2c_f}"; else echo "M2C_ARMBIAN_FAIL：overlay ${m2c_f}"; exit 1; fi
        else
            echo "M2C_ARMBIAN_FAIL：缺 overlay ${m2c_f}"; exit 1
        fi
    done
    # U-Boot（m2cboot stdenv）點亮哪個 DSI 記在 m2c_lcd_name，核心照它走，不讓核心與 U-Boot 不一致。
    # v19.3：7 吋屏有兩種——嘉中 JD9365、恒泰诚 ILI9881C（U-Boot v4.3 讀 ID 選），overlay 兩個面板節點都有，lcd_name 照 U-Boot。
    if test "${m2c_lcd_name}" = "lcd_jd9365_mipi_wxga" || test "${m2c_lcd_name}" = "lcd_ili9881c_truly_mipi_wxga"; then
        setenv m2c_f dtb/sprd/overlay/sprd-m2c-lcd7.dtbo
        if load ${devtype} ${devnum}:${distro_bootpart} ${fdtoverlay_addr_r} /boot/${m2c_f}; then
            if fdt apply ${fdtoverlay_addr_r}; then echo "已套用 ${m2c_f}"; else echo "M2C_ARMBIAN_FAIL：overlay ${m2c_f}"; exit 1; fi
            setenv m2c_lcdargs "lcd_name=${m2c_lcd_name}"
        else
            echo "M2C_ARMBIAN：缺 ${m2c_f}（核心套件要 m2c11 以上），核心照 HDMI 設定。"
        fi
    elif test "${m2c_display}" = "lcd"; then
        echo "M2C_ARMBIAN：U-Boot 沒有點亮 7 吋屏（要開機鏈 v4），維持 HDMI。"
    fi
    if test -n "${m2c_detect}"; then setenv m2c_detectargs "m2c.detect=${m2c_detect}"; fi
fi

setenv consoleargs "console=ttyS1,921600n8"
if test "${console}" = "display"; then setenv consoleargs "console=tty1"; fi
if test "${console}" = "both"; then setenv consoleargs "console=ttyS1,921600n8 console=tty1"; fi
if test "${earlycon}" = "on"; then setenv consoleargs "earlycon ${consoleargs}"; fi

if test "${m2c_initrd_mode}" = "rescue"; then
    # 救援 initrd 只接受 root=PARTUUID 與 rdinit=/init，並核 SD/GPT 身分後才切根。
    if test -z "${m2c_partuuid}"; then echo "M2C_ARMBIAN_FAIL：缺 m2c_partuuid"; exit 1; fi
    setenv bootargs "${consoleargs} loglevel=${verbosity} panic=10 ${m2c_lcdargs} ${boardargs} rdinit=/init root=PARTUUID=${m2c_partuuid} rootfstype=ext4 rootwait rw m2c.rootfs=disk m2c.test=armbian-rescue-initrd ${m2c_detectargs} ${extraargs} ${extraboardargs}"
else
    if test -z "${rootdev}"; then echo "M2C_ARMBIAN_FAIL：缺 rootdev"; exit 1; fi
    setenv bootargs "root=${rootdev} rootwait rootfstype=${rootfstype} ${consoleargs} consoleblank=0 loglevel=${verbosity} panic=10 ${m2c_lcdargs} ${boardargs} ${m2c_detectargs} ${extraargs} ${extraboardargs}"
fi
printenv bootargs

# v21 GRUB 版（armbianEnv.txt 的 m2c_boot=grub，且映像有 /EFI/BOOT/BOOTAA64.EFI）：上面已依 armbianEnv.txt 套好 overlay、決定
# HDMI／7 吋屏，這裡把板級參數（不含 root、loglevel、extraargs）寫進 DT /chosen m2c,bootargs（核心 m2c32 起接在 GRUB 命令列
# 後面），再用這份 DT bootefi GRUB（GRUB 選單：Armbian 一般／verbose／recovery／emergency、救援系統、NFS、其他裝置）。
# 核心與 initrd 交給 GRUB 載入，這裡不讀；GRUB 載不到或返回就照傳統方式直接開機。救援 initrd 模式不經 GRUB。
# 傳統版（沒有 m2c_boot 或不是 grub、或沒有 GRUB）直接走下面的 booti。GRUB 載入位址在核心（最多 64 MiB）與 initrd 之間。
if test "${m2c_boot}" = "grub" && test "${m2c_std_boot}" = "1" && test "${m2c_initrd_mode}" != "rescue"; then
    if size ${devtype} ${devnum}:${distro_bootpart} /EFI/BOOT/BOOTAA64.EFI && load ${devtype} ${devnum}:${distro_bootpart} 0xc9000000 /EFI/BOOT/BOOTAA64.EFI; then
        fdt addr ${fdt_addr_r}
        fdt set /chosen m2c,bootargs "${consoleargs} consoleblank=0 panic=10 ${m2c_lcdargs} ${boardargs} ${m2c_detectargs} ${extraboardargs}"
        echo "M2C_ARMBIAN_GRUB：DT 與板級參數已備好，交給 GRUB。"
        bootefi 0xc9000000 ${fdt_addr_r}
        echo "M2C_ARMBIAN：GRUB 返回，改用傳統方式直接開機。"
    else
        echo "M2C_ARMBIAN：m2c_boot=grub 但找不到 /EFI/BOOT/BOOTAA64.EFI，直接開機。"
    fi
fi

setenv m2c_f ${m2c_kernel}; setenv m2c_b ${m2c_kernel_bytes}; setenv m2c_s ${m2c_kernel_sha256}; setenv m2c_a ${kernel_addr_r}; setenv m2c_max 0x4000000
run m2c_load_file
if test "${m2c_ok}" != "1"; then echo "M2C_ARMBIAN_FAIL：核心 ${m2c_kernel}"; exit 1; fi
setenv m2c_f ${m2c_initrd}; setenv m2c_b ${m2c_initrd_bytes}; setenv m2c_s ${m2c_initrd_sha256}; setenv m2c_a ${ramdisk_addr_r}; setenv m2c_max 0x8000000
run m2c_load_file
if test "${m2c_ok}" != "1"; then echo "M2C_ARMBIAN_FAIL：initrd ${m2c_initrd}"; exit 1; fi

if test "${m2c_std_boot}" = "1"; then
    echo "M2C_ARMBIAN_BOOTI：${m2c_initrd_mode} initrd，標準 booti。"
    booti ${kernel_addr_r} ${ramdisk_addr_r}:${m2c_initrd_bytes} ${fdt_addr_r}
    echo "M2C_ARMBIAN_FAIL：booti 返回。"
    exit 1
fi
# 舊 U-Boot：m2cboot check 另核固定位址、gzip initrd 與 bootargs；交接由 m2c_try 執行 m2c_start。
if m2cboot check ${m2c_kernel_bytes} ${m2c_initrd_bytes} ${m2c_fdt_bytes}; then true; else exit 1; fi
setenv m2c_start "m2cboot boot ${m2c_kernel_bytes} ${m2c_initrd_bytes} ${m2c_fdt_bytes}"
setenv m2c_ready 1
echo "M2C_ARMBIAN_FILES_VERIFIED：舊 U-Boot 路徑，交由 m2c_start。"
