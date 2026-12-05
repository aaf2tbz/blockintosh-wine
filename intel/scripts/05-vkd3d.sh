#!/bin/bash
# Adds a Direct3D 12 lane to $OUT: MetalSharp's VKD3D-Proton, and the MoltenVK it is built for, from MetalVulkan
# (MetalSharp Wine 12.0's revision) with patches/moltenvk-amd-robustness2.patch.
#
#   intel/scripts/05-vkd3d.sh
#
# The lane is separate from DXVK, which stays on Khronos MoltenVK and macOS 10.15:
#   $OUT/lib/moltenvk-vkmt/libMoltenVK.dylib            MetalVulkan's MoltenVK (macOS 15 and later)
#   $OUT/share/blockintosh/vkd3d/x86_64-windows/*.dll   d3d12, d3d12core, and the dxgi, d3d11 and d3d10core
#                                                       built with them, from MetalSharp Wine 12.0's x86_64 release
# A program uses the lane with those DLLs next to it as native, and MetalVulkan's MoltenVK
# loaded in place of the Khronos one (patches/wine-11.20-moltenvk-path.patch):
#   WINEDLLOVERRIDES="d3d12,d3d12core,dxgi,d3d11,d3d10core=n"
#   BLOCKINTOSH_MOLTENVK=<app>/Contents/lib/moltenvk-vkmt/libMoltenVK.dylib
#
# Stock MoltenVK can't run VKD3D-Proton, which needs robustBufferAccess2 and nullDescriptor (VK_EXT_robustness2).
# MetalVulkan reports them on Apple GPUs; the patch adds AMD's, which also return zero for out-of-bounds and null
# reads (tested on a Radeon Pro 5500M: Minecraft Bedrock on D3D12 feature level 12_2). Intel GPUs still don't get
# them, so on a Mac with only an Intel GPU, VKD3D-Proton finds no adapter.
#
# Inputs (fetched if missing): MetalVulkan at $METALVULKAN_REV in $SRC/metalvulkan, with its MoltenVK sources
# (scripts/fetch-sources.sh moltenvk), and MetalSharp-Wine-12.0-x86_64.zip in $SRC. Needs Xcode (MoltenVK is built
# with xcodebuild, natively); run it on the machine, not under `arch -x86_64`.
set -euo pipefail
. "$(dirname "$0")/env.sh"
here="$(cd "$(dirname "$0")/.." && pwd)"
METALVULKAN_REV=f11586d1121b6fad84db1fab2fcc0c1d2b0f5a5f
MSW_ZIP_URL=https://github.com/metalsharp/MetalSharp-Wine/releases/download/v12.0/MetalSharp-Wine-12.0-x86_64.zip
MSW_ZIP_SHA256=e52e26f08057c6181454b6105dee6ad74e9e38ec5377ebf00ae52033ff4e22c5
mv="$SRC/metalvulkan"
patch="$here/patches/moltenvk-amd-robustness2.patch"

# MetalVulkan's MoltenVK, patched
if [ ! -d "$mv/.git" ]; then
  git clone https://github.com/metalsharp/MetalVulkan.git "$mv"
  git -C "$mv" checkout -q "$METALVULKAN_REV"
fi
[ "$(git -C "$mv" rev-parse HEAD)" = "$METALVULKAN_REV" ] || { echo "$mv is not at $METALVULKAN_REV" >&2; exit 1; }
[ -d "$mv/sources/MoltenVK/.git" ] || "$mv/scripts/fetch-sources.sh" moltenvk
m="$mv/sources/MoltenVK"
git -C "$m" apply --reverse --check "$patch" 2>/dev/null || git -C "$m" apply "$patch"
# Xcode, not this file's x86_64 cross environment; build-moltenvk.sh sets macOS 15 itself
env -u CC -u CXX -u OBJC -u OBJCXX -u CFLAGS -u CXXFLAGS -u CPPFLAGS -u LDFLAGS -u SDKROOT \
  -u MACOSX_DEPLOYMENT_TARGET -u PKG_CONFIG_PATH -u PKG_CONFIG_LIBDIR PATH=/usr/bin:/bin:/usr/sbin:/sbin \
  "$mv/scripts/build-moltenvk.sh"
mkdir -p "$OUT/lib/moltenvk-vkmt"
cp "$mv/artifacts/mvk-new/libMoltenVK.dylib" "$OUT/lib/moltenvk-vkmt/libMoltenVK.dylib"
ln -sf libMoltenVK.dylib "$OUT/lib/moltenvk-vkmt/libMoltenVK.1.dylib"
install_name_tool -id @rpath/libMoltenVK.dylib "$OUT/lib/moltenvk-vkmt/libMoltenVK.dylib" 2>/dev/null

# VKD3D-Proton and its DXGI, from the release
zip="$SRC/MetalSharp-Wine-12.0-x86_64.zip"
[ -s "$zip" ] || curl -fL --retry 3 -o "$zip" "$MSW_ZIP_URL"
[ "$(shasum -a 256 "$zip" | cut -d' ' -f1)" = "$MSW_ZIP_SHA256" ] || { echo "$zip: wrong SHA-256" >&2; exit 1; }
tmp="$(mktemp -d)"
lane=MetalSharp-Wine-x86_64.app/Contents/share/metalsharp/vkd3d/vkd3d-proton
unzip -q "$zip" "$lane/*" -d "$tmp"
# (the zip's SHA-256 covers them; the lane's own SHA256SUMS is of the DLLs before MetalSharp marked them builtin)
dst="$OUT/share/blockintosh/vkd3d"
rm -rf "$dst"; mkdir -p "$dst/x86_64-windows"
for d in d3d12 d3d12core dxgi d3d11 d3d10core; do cp "$tmp/$lane/x86_64-windows/$d.dll" "$dst/x86_64-windows/"; done
# MetalSharp Wine marks them builtin ("Wine builtin DLL" over the first 32 bytes of the DOS stub), and its ntdll keeps
# a builtin found next to a program. Upstream Wine loads its own builtin of that name instead (here, Wine's d3d12 and
# DXVK's dxgi), so the lane puts back the DOS stub: they load as the native DLLs they are.
for f in "$dst"/x86_64-windows/*.dll; do
  python3 -I - "$f" <<'PY'
import sys
p = sys.argv[1]; b = bytearray(open(p, "rb").read())
stub = bytes.fromhex("0e1fba0e00b409cd21b8014ccd21") + b"This program canno"
if b[0x40:0x50] == b"Wine builtin DLL":
    assert b[0x60:0x75] == b"t be run in DOS mode.", p
    b[0x40:0x60] = stub
    open(p, "wb").write(b)
assert b[0x40:0x60] == stub, p
PY
done
cp "$tmp/$lane"/LICENSE* "$dst/"
cat > "$dst/README" <<EOF
VKD3D-Proton (Direct3D 12) from MetalVulkan $METALVULKAN_REV, as MetalSharp Wine 12.0 ships it, for
lib/moltenvk-vkmt/libMoltenVK.dylib (MetalVulkan's MoltenVK, with intel/patches/moltenvk-amd-robustness2.patch).
Use: the DLLs next to the program, WINEDLLOVERRIDES="d3d12,d3d12core,dxgi,d3d11,d3d10core=n",
BLOCKINTOSH_MOLTENVK=<Blockintosh Wine Intel.app>/Contents/lib/moltenvk-vkmt/libMoltenVK.dylib.
Needs macOS 15 and an AMD GPU.
EOF
rm -rf "$tmp"
shasum -a 256 "$OUT/lib/moltenvk-vkmt/libMoltenVK.dylib" "$dst"/x86_64-windows/*.dll
echo VKD3D-OK
