#!/bin/bash
set -euxo pipefail
. "$(dirname "$0")/env.sh"
# host tools are built for this machine only; no deployment-target concerns
cd "$SRC"

# Python build tools in an isolated venv
[ -x "$WB/venv/bin/meson" ] || { /usr/bin/python3 -m venv "$WB/venv"; "$WB/venv/bin/pip" install -q --upgrade pip; "$WB/venv/bin/pip" install -q meson ninja cmake packaging; }

# bison 3 (Wine needs >= 3.0)
if [ ! -x "$TOOLS/bin/bison" ]; then
  tar xf "$(fetch https://ftp.gnu.org/gnu/bison/bison-3.8.2.tar.xz)"
  (cd bison-3.8.2 && ./configure --prefix="$TOOLS" --disable-nls && make -j$JOBS && make install)
fi

# pkgconf (pkg-config)
if [ ! -x "$TOOLS/bin/pkg-config" ]; then
  tar xf "$(fetch https://distfiles.ariadne.space/pkgconf/pkgconf-2.3.0.tar.xz)"
  (cd pkgconf-2.3.0 && ./configure --prefix="$TOOLS" && make -j$JOBS && make install && ln -sf pkgconf "$TOOLS/bin/pkg-config")
fi

# llvm-mingw: PE cross compiler for Wine's Windows-side modules and DXVK
if [ ! -x "$TOOLS/llvm-mingw/bin/x86_64-w64-mingw32-clang" ]; then
  f=$(fetch https://github.com/mstorsjo/llvm-mingw/releases/download/20261104/llvm-mingw-20261104-ucrt-macos-universal.tar.xz)
  mkdir -p "$TOOLS/llvm-mingw" && tar xf "$f" -C "$TOOLS/llvm-mingw" --strip-components=1
fi

# glslang (DXVK shader compiler)
if [ ! -x "$TOOLS/bin/glslangValidator" ]; then
  f=$(fetch https://github.com/KhronosGroup/glslang/archive/refs/tags/16.6.0.tar.gz glslang-16.6.0.tar.gz)
  tar xf "$f"
  cmake -S glslang-16.6.0 -B glslang-build -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$TOOLS" -DENABLE_OPT=OFF -DGLSLANG_TESTS=OFF
  ninja -C glslang-build install
fi

for t in bison pkg-config meson ninja cmake glslangValidator x86_64-w64-mingw32-clang; do command -v $t; done
bison --version | head -1
echo TOOLS-OK
