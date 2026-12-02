#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
# BPI-M2C（sprd-uis7885）U-Boot 簽章與核對（v28：U-Boot 在 Armbian 裡從原始碼編）。
#
# sign：用原廠 fdl2_sign（內建 SDK 測試金鑰 rsa4096_1＝SD SPL p15 信任的下一級公鑰）
#       簽 u-boot.bin，核對後補零成 uboot 分割大小（3 MiB）的 p4 映像。fdl2_sign 只用文件上的 `<in> -o <out>`；
#       絕不加它未公開的 -v（img-version）：憑證版本大於 efuse 時 SPL 會燒 efuse（不可逆），版本必須維持 0。
# verify：離線核對簽名封裝符合 SD SPL 的載入與驗證條件（只讀公開資料：封裝內公鑰與簽章、p15 憑證裡的下一級公鑰雜湊）。
#   DHTB 512 bytes（+8 payload SHA256、+48 mImgSize）＋payload＋SIMGHDR＋keycert（type 1、RSA4096、hash_data、
#   hash_key、algorithm 1、version 0、RSA-PSS〔SHA256、MGF1-SHA256、salt 32〕）＋content cert。
#   SPL 由 p4+512 讀 mImgSize+1256 bytes，上限 3 MiB。RSA-PSS 每次簽章帶隨機 salt，簽名檔不會逐位元組相同；
#   U-Boot 本體（payload）必須與 u-boot.bin 相同。
import argparse
import hashlib
import os
import struct
import subprocess
import sys
import tempfile

SPL_LIMIT = 0x300000
SPL_EXTRA = 1256


def fail(msg):
    print(f'sprd-uis7885-uboot: {msg}', file=sys.stderr)
    sys.exit(1)


def gpt_parts(chain):
    h = chain[512:512 + 92]
    if h[:8] != b'EFI PART':
        fail('開機鏈沒有 GPT')
    lba, n, esz = struct.unpack_from('<QII', h, 72)
    parts = {}
    for i in range(n):
        e = chain[lba * 512 + i * esz:lba * 512 + (i + 1) * esz]
        st, en = struct.unpack_from('<QQ', e, 32)
        name = e[56:128].decode('utf-16le').rstrip('\0')
        if name:
            parts[name] = (st * 512, (en - st + 1) * 512)
    return parts


def p15_next_key_hash(chain):
    off, _ = gpt_parts(chain)['splloadersd']
    p = chain[off:off + 0x20000]
    if p[:8] != b'DHTB\x01\x00\x00\x00':
        fail('p15 不是 DHTB 封裝')
    n = struct.unpack_from('<I', p, 48)[0]
    if p[512 + n:520 + n] != b'SIMGHDR\x00':
        fail('p15 缺 SIMGHDR')
    _, coff = struct.unpack_from('<QQ', p, 512 + n + 32)
    return p[coff + 556:coff + 588]


def mgf1(seed, length):
    out = b''
    c = 0
    while len(out) < length:
        out += hashlib.sha256(seed + c.to_bytes(4, 'big')).digest()
        c += 1
    return out[:length]


def pss_ok(n, e, sig, msg, bits=4096, slen=32):
    # RFC 8017 EMSA-PSS-VERIFY（SHA256、MGF1-SHA256）
    k = (bits + 7) // 8
    s = int.from_bytes(sig, 'big')
    if len(sig) != k or s >= n:
        return False
    em_bits = bits - 1
    em_len = (em_bits + 7) // 8
    em = pow(s, e, n).to_bytes(k, 'big')[-em_len:]
    mhash = hashlib.sha256(msg).digest()
    if em[-1] != 0xbc:
        return False
    masked, h = em[:em_len - 33], em[em_len - 33:-1]
    if masked[0] >> (8 - (8 * em_len - em_bits)):
        return False
    db = bytearray(a ^ b for a, b in zip(masked, mgf1(h, em_len - 33)))
    db[0] &= 0xff >> (8 * em_len - em_bits)
    ps = em_len - 33 - slen - 1
    if any(db[:ps]) or db[ps] != 1:
        return False
    salt = bytes(db[-slen:])
    return hashlib.sha256(b'\0' * 8 + mhash + salt).digest() == h


def pubkey(cert):
    bits = struct.unpack_from('<I', cert, 4)[0]
    return bits, int.from_bytes(cert[12:12 + bits // 8], 'big'), int.from_bytes(cert[8:12], 'big')


def verify(raw, signed, trusted, p4_span):
    c = {}
    size = struct.unpack_from('<I', signed, 48)[0]
    body = signed[512:512 + size]
    c['dhtb_magic_version'] = signed[:8] == b'DHTB\x01\x00\x00\x00'
    c['payload_is_u-boot.bin'] = body[:len(raw)] == raw and body[len(raw):] == bytes(size - len(raw))
    c['dhtb_payload_sha256'] = signed[8:40] == hashlib.sha256(body).digest()
    s = signed[512 + size:]
    c['simghdr'] = s[:8] == b'SIMGHDR\x00'
    psize, poff, csize, coff = struct.unpack_from('<QQQQ', s, 16)
    c['simghdr_payload_range'] = (poff, psize) == (512, size)
    cert = signed[coff:coff + csize]
    c['keycert_type1'] = struct.unpack_from('<I', cert, 0)[0] == 1
    bits, n, e = pubkey(cert)
    c['keycert_rsa4096'] = bits == 4096
    c['keycert_pubkey_trusted_by_p15'] = hashlib.sha256(cert[4:524]).digest() == trusted
    c['keycert_hash_data'] = cert[524:556] == hashlib.sha256(signed[poff:poff + psize]).digest()
    c['keycert_alg1_version0'] = struct.unpack_from('<IQ', cert, 588) == (1, 0)
    c['keycert_rsa_pss'] = pss_ok(n, e, cert[600:1112], cert[524:600], bits)
    # fdl2_sign 另附 content cert（type 0、同一把公鑰）；SPL 不讀，但封裝要完整一致
    cc = cert[1112:1112 + 1080]
    c['contentcert_same_key'] = len(cc) == 1080 and cc[4:524] == cert[4:524]
    c['contentcert_hash_data'] = cc[524:556] == cert[524:556]
    c['contentcert_rsa_pss'] = len(cc) == 1080 and pss_ok(n, e, cc[568:1080], cc[524:568], bits)
    c['spl_read_limit'] = size + SPL_EXTRA <= SPL_LIMIT and coff + 1112 <= 512 + size + SPL_EXTRA
    c['fits_uboot_partition'] = len(signed) <= p4_span
    return c


def cmd_sign(a):
    raw = open(a.raw, 'rb').read()
    chain = open(a.bootchain, 'rb').read()
    if hashlib.sha256(chain).hexdigest() != a.sha256:
        fail('基底開機鏈 SHA256 不符')
    parts = gpt_parts(chain)
    _, span = parts['uboot']
    if parts['uboot_bak'][1] != span:
        fail('uboot 與 uboot_bak 大小不同')
    tool = os.path.join(a.tools, 'fdl2_sign')
    with tempfile.TemporaryDirectory() as t:
        src, dst = os.path.join(t, 'u-boot.bin'), os.path.join(t, 'u-boot-sign.bin')
        open(src, 'wb').write(raw)
        env = dict(os.environ, LD_LIBRARY_PATH=os.path.join(a.tools, 'lib'))
        r = subprocess.run([tool, src, '-o', dst], env=env, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.isfile(dst):
            fail(f'fdl2_sign 失敗（{r.returncode}）：{r.stdout[-400:]} {r.stderr[-400:]}')
        signed = open(dst, 'rb').read()
    checks = verify(raw, signed, p15_next_key_hash(chain), span)
    bad = [k for k, v in checks.items() if not v]
    if bad:
        fail('簽名封裝核對失敗：' + ', '.join(bad))
    open(a.out, 'wb').write(signed + bytes(span - len(signed)))
    print(f'signed u-boot: {len(raw)} -> {len(signed)} bytes, p4 image {span} bytes, sha256 '
          f'{hashlib.sha256(open(a.out, "rb").read()).hexdigest()}; checks: {len(checks)} ok')


def cmd_verify(a):
    raw = open(a.raw, 'rb').read()
    chain = open(a.bootchain, 'rb').read()
    p4 = open(a.p4, 'rb').read()
    _, span = gpt_parts(chain)['uboot']
    if len(p4) != span:
        fail('p4 映像大小不是 uboot 分割大小')
    checks = verify(raw, p4, p15_next_key_hash(chain), span)
    bad = [k for k, v in checks.items() if not v]
    if bad:
        fail('簽名封裝核對失敗：' + ', '.join(bad))
    print(f'p4 image verified ({len(checks)} checks)')


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest='cmd', required=True)
    s = sp.add_parser('sign')
    s.add_argument('--tools', required=True, help='fdl2_sign 與 lib/libcrypto.so.1.1 所在目錄')
    s.add_argument('--raw', required=True)
    s.add_argument('--bootchain', required=True)
    s.add_argument('--sha256', required=True)
    s.add_argument('--out', required=True)
    v = sp.add_parser('verify')
    v.add_argument('--raw', required=True)
    v.add_argument('--bootchain', required=True)
    v.add_argument('--p4', required=True)
    a = ap.parse_args()
    {'sign': cmd_sign, 'verify': cmd_verify}[a.cmd](a)


if __name__ == '__main__':
    main()
