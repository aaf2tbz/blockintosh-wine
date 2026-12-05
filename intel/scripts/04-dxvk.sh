#!/bin/bash
# DXVK 3.1.1 (Direct3D 9/10/11 -> Vulkan), patched for MoltenVK on macOS 13, built with llvm-mingw
# and installed into the Wine build as *builtin* DLLs (d3d9, d3d10core, d3d11, dxgi).
set -euxo pipefail
. "$(dirname "$0")/env.sh"
PATCH="$(cd "$(dirname "$0")/.." && pwd)/patches/dxvk-3.1.1-moltenvk-macos13.patch"
cd "$SRC"
V=3.1.1
if [ ! -d dxvk-$V ]; then
  git clone --depth 1 --branch v$V --recurse-submodules --shallow-submodules https://github.com/doitsujin/dxvk.git dxvk-$V
fi
git -C dxvk-$V apply --reverse --check "$PATCH" 2>/dev/null || git -C dxvk-$V apply "$PATCH"

cat > cross-x86_64.txt <<EOF
[binaries]
c = 'x86_64-w64-mingw32-clang'
cpp = 'x86_64-w64-mingw32-clang++'
ar = 'x86_64-w64-mingw32-ar'
strip = 'x86_64-w64-mingw32-strip'
windres = 'x86_64-w64-mingw32-windres'
widl = 'x86_64-w64-mingw32-widl'
[host_machine]
system = 'windows'
cpu_family = 'x86_64'
cpu = 'x86_64'
endian = 'little'
EOF
# keep the macOS host flags out of the Windows cross build
NOHOST=(env -u CC -u CXX -u CFLAGS -u CXXFLAGS -u CPPFLAGS -u LDFLAGS -u OBJC -u OBJCXX)
[ -f dxvk-build-x86_64/build.ninja ] || "${NOHOST[@]}" meson setup dxvk-build-x86_64 dxvk-$V \
  --cross-file cross-x86_64.txt --buildtype=release --prefix="$WB/dxvk-x86_64" --bindir=bin --libdir=lib -Dbuild_id=false
"${NOHOST[@]}" ninja -C dxvk-build-x86_64 install

# Install over Wine's own d3d DLLs as builtins (Wine's originals are kept in $WB/wine-d3d-originals).
W="$OUT/lib/wine/x86_64-windows"
mkdir -p "$WB/wine-d3d-originals"
for d in d3d9 d3d10core d3d11 dxgi; do
  [ -f "$WB/wine-d3d-originals/$d.dll" ] || cp "$W/$d.dll" "$WB/wine-d3d-originals/"
  cp "$WB/dxvk-x86_64/bin/$d.dll" "$W/$d.dll"
  "$OUT/bin/winebuild" --builtin "$W/$d.dll"
done
echo DXVK-OK
