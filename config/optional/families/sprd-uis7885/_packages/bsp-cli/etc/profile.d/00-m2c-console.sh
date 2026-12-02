# BPI-M2C：螢幕（HDMI／7 吋屏）上的 tty 登入時顯示 USB 鍵盤滑鼠狀態（v19 第五輪，2026-11-12）。
# 核心 m2c14 起 fbcon 把 tty1 畫在螢幕上，客戶不接 UART 也能在螢幕上做 Armbian 首次設定；這裡在首次設定的提示前
# 補一行說明，USB-A 上電被延後或關掉時（m2c-usba-host 的分級防迴圈）照實說原因。console 字型沒有中文字形，所以用英文。
# 首次設定的提示出現時間記到 journal（m2c-console），驗收量測「HDMI 首次提示 → USB HID 可用」用。
# 螢幕的 tty（TERM=linux）沒有中日韓字形：首次設定依位置選了 zh_TW 等語系時，訊息會變成方塊，這裡在 tty 上改用 C.UTF-8
# （英文）；桌面與 SSH 不受影響（作法同 Fedora 的 lang.sh）。
case $(tty 2> /dev/null) in
/dev/tty[1-6])
	if [ "${TERM:-}" = linux ]; then
		case ${LC_ALL:-${LC_MESSAGES:-${LANG:-}}} in
		zh* | ja* | ko*) export LC_ALL=C.UTF-8 ;;
		esac
	fi
	if [ -f /root/.not_logged_in_yet ] && [ "$(id -u)" = 0 ]; then
		logger -t m2c-console "first-login prompt on $(tty) at uptime $(cut -d' ' -f1 /proc/uptime)s" 2> /dev/null
		printf '\nBPI-M2C first boot: use the USB keyboard on this screen to finish the setup below.\n'
	fi
	if [ -r /run/m2c/usba-status ]; then
		case $(cat /run/m2c/usba-status) in
		*powered*) ;;
		*) printf '%s\n' "$(cat /run/m2c/usba-status)" ;;
		esac
	fi
	;;
esac
