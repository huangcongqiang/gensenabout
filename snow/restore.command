#!/bin/sh
# Rebuild the original SnowIdle ZIP. Existing files are never overwritten.
set -eu
cd "$(dirname "$0")"
archive=Snow-Windbell-20261218-0032.zip
expected=2a8ebcdb4075bd91cd5055ad95b524c6eaacb1771d87992e2ae89cea0946c34b
base=https://raw.githubusercontent.com/huangcongqiang/gensenabout/main/snow/parts
digest() {
    if command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        sha256sum "$1" | awk '{print $1}'
    fi
}
if [ -e "$archive" ] || [ -L "$archive" ]; then
    if [ -f "$archive" ] && [ "$(digest "$archive")" = "$expected" ]; then
        echo "已存在完整存档，校验通过。$PWD/$archive"
        exit 0
    fi
    echo "同名文件校验不符，已保留原文件。请先将它移走。" >&2
    exit 1
fi
mkdir -p parts
stage=$(mktemp -d ./.snow-restore.XXXXXXXX)
trap 'rm -f "$stage/download" "$stage/joined"; rmdir "$stage"' EXIT
trap 'exit 1' HUP INT TERM
i=0
while read -r sum; do
    i=$((i+1))
    file=$(printf '%s.%03d' "$archive" "$i")
    part="parts/$file"
    printf '正在核对 %02d/31  %s\n' "$i" "$file"
    if [ ! -e "$part" ] && [ ! -L "$part" ]; then
        curl -fLsS --proto '=https' --proto-redir '=https' --retry 4 --connect-timeout 20 -o "$stage/download" "$base/$file" </dev/null
        if [ "$(digest "$stage/download")" != "$sum" ]; then
            echo "下载内容校验失败。$file" >&2
            exit 1
        fi
        mv -n "$stage/download" "$part"
    fi
    if [ ! -f "$part" ] || [ "$(digest "$part")" != "$sum" ]; then
        echo "分卷校验失败。请移走 $part 后重试。" >&2
        exit 1
    fi
    cat "$part" >> "$stage/joined"
done <<'HASHES'
25f55e6e6a193ec3d103a5aadbc7298772dc2d97a5d45c401af2b33c40df0088
d4b5503ce17983201fd8b207dd766d706850b6d0945ab87b19c2f401c9eb92b5
eabaa5fbdb471ca1cc33d1b0bf0f3e20c03b450824abb2970474829f239d982f
5f090ff653a0b687219b23c66764e4fa7be1a007f83987812ecacd1c0dbd458e
31cf494936046703c3293c03e7e4bd5ef0c134d2c05c7c83c952b0643a3d1448
d06e1bacfe8e29ccdd6f8d8dbedb63b14a9191abe2b5dfd85d481c6fc042265d
b9dac2254f0dbc465b3edd481e844de4a301aabfc361c12bea4288dea9ff356e
3c8e3c10fb075e6c0d765d507c8527d6504e749a8f58ceb4d3d35b06d48f732b
dc4026c1e334171a3f1c6632170df0b3b52b47267bd09315d43e08ab4d5adc0f
1d7548148e685a6286833b3bbdef285d865f163c37b2c93c0fd0ad5e193960ff
38ca55c98de7f3d3645abde428dbc2b002654ca72e36d06896b7d9b84f859da0
d2b4365bb077a1c6c96f98babcf2adb0a8d328612046ca17c1122731247a50ef
bbac34ddf6936c55bcc646782bc7995a72cfc2d2f47af280d9f0b988e2aa9e78
6a9dfb6f0ad570876e206f9a3e835976a145d447f92555e32d3e61e529b70a69
9eb08c3a937672000b7b92fc54895a3b8fd8cebc72c3bc4635933f8e80f4378e
bb7f6945ced3b366da92029c39810235996fe24c4a84d1e21a210cffbe3f6283
fa6008b1a912fe49c10c46166dd66a43ea51a7422faab3fa697b3c79ab3576c2
f344ceddb391076798d5683863179b7c84fa207f60f07ea2ffd8c2e2d8dbb4ca
ddacff7e9648b0811b086f9ac2299c1f6aa97ddb7370e5e138f6be21fb9ea9c7
69ba3e4fe483fde3590d4ae9b737106f9ed5390ddca049f2d113f50b5ebe5c72
80ecb24c5c8e8ec6ac9e245ca0ea741e5eb1b14d1beff7a2138e94f51dee4481
d2616da5a1f84eebad37f6e4f0ed38346657161c98b33133b953ac95ae2e3014
830866eea27bee205579ce8e649a4e7fb71daf8dd057a6afcb71c3f589b25204
d7053fb9ff77200244c182ed3d805ee4582b82acb364cd4d6ae912249f03a949
2c1fe0eb4ba7fe664f47270ebf27826c1df0cfe4493d0f75aa56f33247172100
5b19bbd642db7e3223cfc151591fcb88d39976d59c1007f2e04816ad16bcc559
2d2466fd35983653a8b5df88ab1996e9c6ca6ddc8e060d42071fe35a588f5666
5a53ec0e2a28c5c3b923ad51927899242ecc3c79462fad0af41dea098b4041bc
3c9e1feaf508e2222bc565ed45c4f4a24d5df7bf5e01969b89fc437d6fedb501
9afdd2939f1950b4462cb96f226281c7798bbe52b9c61d8b95d9172e5589e46a
262c1185efaf2ce28c55e51e0dd29014cef35d6c6e95784c2bfcc67a4fa58211
HASHES
if [ "$i" -ne 31 ] || [ "$(digest "$stage/joined")" != "$expected" ]; then
    echo "完整存档的 SHA-256 校验失败。" >&2
    exit 1
fi
ln "$stage/joined" "$archive" || exit 1
echo "已还原雪团完整存档，SHA-256 校验通过。$PWD/$archive"
