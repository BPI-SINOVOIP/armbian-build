#!/usr/bin/env python3
#
# SPDX-License-Identifier: GPL-2.0
#
# BPI-M2C（sprd-uis7885）映像版面工具，只在建置主機上執行。
#
# layout：把已實機驗證的 PMBR、主 GPT 與 p1–p40 開機鏈逐位元組寫入映像開頭，
#         再只調整 p41 結尾、p41 PARTUUID、PMBR 長度欄與主備 GPT 位置／CRC。
# verify：重新讀回映像，核對上述以外的開機鏈位元組未變、主備 GPT 一致且 CRC 正確。
#
# p41 必須保持 Linux filesystem 類型、名稱 m2c-rootfs、屬性 0：U-Boot 的 ext4 環境
# 與外部 initrd 的 m2c-find-root 都依此辨識根分割。
import argparse
import hashlib
import json
import os
import struct
import sys
import uuid
import zlib

SECTOR = 512
ROOT_INDEX = 41
ROOT_FIRST_LBA = 176128
BOOTCHAIN_BYTES = ROOT_FIRST_LBA * SECTOR
LINUX_FS = uuid.UUID('0fc63daf-8483-4772-8e79-3d69d8477de4').bytes_le
ENTRY_COUNT = 128
ENTRY_SIZE = 128
ENTRIES_BYTES = ENTRY_COUNT * ENTRY_SIZE


def fail(msg):
    print(f'sprd-uis7885-image：{msg}', file=sys.stderr)
    sys.exit(1)


def header_crc(h):
    size = struct.unpack_from('<I', h, 12)[0]
    tmp = bytearray(h[:size])
    struct.pack_into('<I', tmp, 16, 0)
    return zlib.crc32(tmp)


def parse_header(h):
    if h[:8] != b'EFI PART':
        fail('GPT 標頭簽章不符')
    if struct.unpack_from('<II', h, 8) != (0x10000, 92) or header_crc(h) != struct.unpack_from('<I', h, 16)[0]:
        fail('GPT 標頭版本、長度或 CRC 不符')
    my, alt, first, last = struct.unpack_from('<QQQQ', h, 24)
    ent_lba, count, size, ent_crc = struct.unpack_from('<QIII', h, 72)
    if (count, size) != (ENTRY_COUNT, ENTRY_SIZE):
        fail('GPT entry 數量或大小不符')
    return {'my': my, 'alt': alt, 'first': first, 'last': last, 'entries': ent_lba, 'entries_crc': ent_crc}


def root_entry(arr):
    e = arr[(ROOT_INDEX - 1) * ENTRY_SIZE:ROOT_INDEX * ENTRY_SIZE]
    name = e[56:128].decode('utf-16le').rstrip('\0')
    first, last, attr = struct.unpack_from('<QQQ', e, 32)
    return e, name, first, last, attr


def sha256_file(path, limit=None):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        left = limit
        while left is None or left > 0:
            b = f.read(1 << 20 if left is None else min(1 << 20, left))
            if not b:
                break
            h.update(b)
            if left is not None:
                left -= len(b)
    return h.hexdigest()


def load_bootchain(path, want_sha):
    data = open(path, 'rb').read()
    if len(data) != BOOTCHAIN_BYTES:
        fail(f'開機鏈區段長度 {len(data)} 不是 {BOOTCHAIN_BYTES}')
    if hashlib.sha256(data).hexdigest() != want_sha:
        fail('開機鏈區段 SHA256 與板族固定值不符')
    if data[510:512] != b'\x55\xaa' or data[450] != 0xee or struct.unpack_from('<I', data, 454)[0] != 1:
        fail('開機鏈區段的保護 MBR 不符')
    h = parse_header(data[SECTOR:2 * SECTOR])
    arr = data[2 * SECTOR:2 * SECTOR + ENTRIES_BYTES]
    if h['my'] != 1 or h['entries'] != 2 or zlib.crc32(arr) != h['entries_crc']:
        fail('開機鏈區段的主 GPT 位置或 entry CRC 不符')
    e, name, first, _, attr = root_entry(arr)
    if e[:16] != LINUX_FS or name != 'm2c-rootfs' or first != ROOT_FIRST_LBA or attr:
        fail('開機鏈區段的 p41 類型、名稱、起點或屬性不符')
    for i in range(ROOT_INDEX - 1):
        last = struct.unpack_from('<Q', arr, i * ENTRY_SIZE + 40)[0]
        if last >= ROOT_FIRST_LBA:
            fail(f'p{i + 1} 越過 p41 起點')
    for i in range(ROOT_INDEX, ENTRY_COUNT):
        if arr[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE] != bytes(ENTRY_SIZE):
            fail('p41 之後仍有非空 entry')
    return data, h


def expected_layout(data, h, sectors, partuuid):
    """依開機鏈區段算出目標映像的 PMBR、主備 GPT 標頭與 entry 陣列。"""
    pmbr = bytearray(data[:SECTOR])
    struct.pack_into('<I', pmbr, 458, min(sectors - 1, 0xffffffff))
    arr = bytearray(data[2 * SECTOR:2 * SECTOR + ENTRIES_BYTES])
    off = (ROOT_INDEX - 1) * ENTRY_SIZE
    arr[off + 16:off + 32] = uuid.UUID(partuuid).bytes_le
    last_usable = sectors - 34
    struct.pack_into('<Q', arr, off + 40, last_usable)
    for i in range(ENTRY_COUNT):
        if i != off // ENTRY_SIZE and arr[i * ENTRY_SIZE + 16:i * ENTRY_SIZE + 32] == arr[off + 16:off + 32]:
            fail('p41 PARTUUID 與其他分割重複')
    crc = zlib.crc32(arr)
    primary = bytearray(data[SECTOR:2 * SECTOR])
    struct.pack_into('<QQQQ', primary, 24, 1, sectors - 1, h['first'], last_usable)
    struct.pack_into('<Q', primary, 72, 2)
    struct.pack_into('<I', primary, 88, crc)
    struct.pack_into('<I', primary, 16, header_crc(primary))
    backup = bytearray(primary)
    struct.pack_into('<QQ', backup, 24, sectors - 1, 1)
    struct.pack_into('<Q', backup, 72, sectors - 33)
    struct.pack_into('<I', backup, 16, header_crc(backup))
    return bytes(pmbr), bytes(primary), bytes(backup), bytes(arr)


def image_sectors(path):
    size = os.path.getsize(path)
    if size % SECTOR or size < BOOTCHAIN_BYTES + 64 * 1024 * 1024:
        fail(f'映像長度 {size} 不足或未對齊 sector')
    return size // SECTOR


def cmd_layout(a):
    data, h = load_bootchain(a.bootchain, a.sha256)
    sectors = image_sectors(a.image)
    pmbr, primary, backup, arr = expected_layout(data, h, sectors, a.partuuid)
    with open(a.image, 'r+b') as f:
        f.write(data)
        f.seek(0)
        f.write(pmbr)
        f.seek(SECTOR)
        f.write(primary)
        f.seek(2 * SECTOR)
        f.write(arr)
        f.seek((sectors - 33) * SECTOR)
        f.write(arr)
        f.seek((sectors - 1) * SECTOR)
        f.write(backup)
        f.flush()
        os.fsync(f.fileno())
    cmd_verify(a)


def with_uboot(data, p4_path):
    """v28：U-Boot 從原始碼編、簽章後寫進 uboot／uboot_bak（p4／p8）；預期內容＝開機鏈基底換上這份 p4 映像。"""
    p4 = open(p4_path, 'rb').read()
    out = bytearray(data)
    arr = data[2 * SECTOR:2 * SECTOR + ENTRIES_BYTES]
    found = []
    for i in range(ENTRY_COUNT):
        e = arr[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE]
        name = e[56:128].decode('utf-16le').rstrip('\0')
        if name in ('uboot', 'uboot_bak'):
            first, last = struct.unpack_from('<QQ', e, 32)
            if (last - first + 1) * SECTOR != len(p4) or (last + 1) * SECTOR > BOOTCHAIN_BYTES:
                fail(f'{name} 分割大小與 p4 映像（{len(p4)} bytes）不符')
            out[first * SECTOR:(last + 1) * SECTOR] = p4
            found.append(name)
    if sorted(found) != ['uboot', 'uboot_bak']:
        fail('開機鏈區段找不到 uboot／uboot_bak 分割')
    return bytes(out), hashlib.sha256(p4).hexdigest()


def cmd_verify(a):
    data, h = load_bootchain(a.bootchain, a.sha256)
    p4_sha = None
    if getattr(a, 'uboot_p4', None):
        data, p4_sha = with_uboot(data, a.uboot_p4)
    sectors = image_sectors(a.image)
    pmbr, primary, backup, arr = expected_layout(data, h, sectors, a.partuuid)
    with open(a.image, 'rb') as f:
        head = f.read(BOOTCHAIN_BYTES)
        f.seek((sectors - 33) * SECTOR)
        tail = f.read(33 * SECTOR)
    if head[:SECTOR] != pmbr or head[SECTOR:2 * SECTOR] != primary or head[2 * SECTOR:2 * SECTOR + ENTRIES_BYTES] != arr:
        fail('讀回的 PMBR／主 GPT 與預期不符')
    if tail[:ENTRIES_BYTES] != arr or tail[32 * SECTOR:] != backup:
        fail('讀回的備份 GPT 與預期不符')
    gap = 2 * SECTOR + ENTRIES_BYTES
    if head[gap:] != data[gap:]:
        fail('p1–p40 開機鏈位元組與預期不同（基底開機鏈＋本次 U-Boot）' if p4_sha else 'p1–p40 開機鏈位元組與已驗區段不同')
    p = parse_header(head[SECTOR:2 * SECTOR])
    b = parse_header(tail[32 * SECTOR:])
    _, name, first, last, attr = root_entry(arr)
    result = {
        'image': a.image, 'sectors': sectors,
        'bootchain_sha256': a.sha256,
        'bootchain_payload_identical': True,
        'uboot_p4_sha256': p4_sha,
        'primary': {'my_lba': p['my'], 'alt_lba': p['alt'], 'last_usable': p['last']},
        'backup': {'my_lba': b['my'], 'alt_lba': b['alt'], 'entries_lba': b['entries']},
        'p41': {'name': name, 'first_lba': first, 'last_lba': last, 'attributes': attr,
                'partuuid': a.partuuid, 'bytes': (last - first + 1) * SECTOR},
    }
    if a.json:
        with open(a.json, 'w') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write('\n')
    print(json.dumps(result, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('command', choices=('layout', 'verify'))
    ap.add_argument('--image', required=True)
    ap.add_argument('--bootchain', required=True)
    ap.add_argument('--sha256', required=True)
    ap.add_argument('--partuuid', required=True)
    ap.add_argument('--json')
    ap.add_argument('--uboot-p4', help='v28：寫在 uboot／uboot_bak 的 U-Boot p4 映像（其餘 p1–p40 與基底相同）')
    a = ap.parse_args()
    a.partuuid = str(uuid.UUID(a.partuuid))
    {'layout': cmd_layout, 'verify': cmd_verify}[a.command](a)


if __name__ == '__main__':
    main()
