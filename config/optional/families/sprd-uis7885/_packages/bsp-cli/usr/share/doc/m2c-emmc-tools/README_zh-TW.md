# BPI-M2C：SD 卡與 eMMC

BPI-M2C 的映像都可以從 **microSD 卡** 或 **板上 eMMC** 開機。

## 先知道：eMMC 上有這塊板子自己的出廠資料

板上 eMMC 出廠就存著這塊板子的 **NV**（IMEI、授權、4G／5G 射頻校準、產線資料）與分區表。
這些資料每塊板子都不一樣，**蓋掉就無法復原**，modem 會無法使用。所以：

- **不要**把 SD 卡映像（`.img`）直接寫進 eMMC（dd、balenaEtcher、任何 USB 燒錄工具都一樣）：
  SD 映像的分區表與 eMMC 不同，寫進去會換掉整個 eMMC 分區表，NV 全部消失。
- 系統開機時會自動把 eMMC 的分區表、NV、開機鏈設成唯讀（`m2c-emmc-guard`），上面那些寫法都會直接失敗。
- 要把系統裝到 eMMC，**只用 `m2c-emmc-install`**。

## 把系統裝到 eMMC

1. 用 SD 卡開機（映像照一般方式寫到 SD 卡）。
2. 執行：
   ```
   sudo m2c-emmc-install --check     # 先只檢查，不寫
   sudo m2c-emmc-install             # 安裝；輸入 yes 確認
   ```
   它會：
   - 核對 eMMC 是出廠分區表、要寫的分割不和 NV 重疊；
   - 先把 NV 與分區表備份到 SD 卡的 `/var/backups/m2c-emmc-nv/<日期>/`（OpenWrt 是 `/root/m2c-emmc-nv/<日期>/`；請之後複製到電腦保存）；
   - 只寫開機鏈（sml、trustos、teecfg、uboot 與備份、logo）和 `userdata`（放系統）；
   - 寫完核對：NV、校準、產線資料、分區表、SPL 和安裝前**完全相同**。
3. 關機，拔掉 SD 卡（或把板上開機開關撥到 eMMC），開機就從 eMMC 開機。

開機順序：USB 隨身碟 → SD 卡 → eMMC → 網路。所以插著有系統的 SD 卡時會先從 SD 卡開機。

eMMC 原本 `userdata`（出廠系統的資料區）會被清除；NV 不在那裡，不受影響。

## 查看保護狀態

```
m2c-emmc-guard status
```
列出每個 eMMC 分割是唯讀還是可寫。可寫的只有 `nr_runtimenv1`／`nr_runtimenv2`（modem 執行時要寫）與 `userdata`。

## 用原廠工具（ResearchDownload＋PAC）燒 eMMC 時

原廠 PAC 預設會寫 NV。燒之前在 ResearchDownload 裡：
- 保持 **Backup NV** 開啟；
- **取消勾選** `ProdNV`、`PhaseCheck`、`EreaseRunTimeNV_WLTE`（以及 `NV_NR`，除非原廠要求更新 NV）；
- 先用板上 Linux 或 ResearchDownload 把整顆 eMMC 備份到電腦。

## U-Boot

U-Boot 不會寫 eMMC：所有 eMMC 寫入／抹除都會被拒絕（`M2C_EMMC_READONLY`），沒有 fastboot，USB 大容量模式（`ums`）只開放 SD 卡。
