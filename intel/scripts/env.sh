# Shared build environment. Source this file.
export WB="${WB:-$HOME/wine-build}"   # work directory (sources, tools, output)
export TOOLS="$WB/tools"        # host build tools (bison, pkgconf, mingw, ...)
export DEPS="$WB/deps"          # target libraries (freetype, gnutls, gstreamer, ...)
export SRC="$WB/src"
export OUT="$WB/out"            # final Wine install
export MACOSX_DEPLOYMENT_TARGET=10.15   # Catalina: oldest macOS that runs 64-bit-only Wine
# llvm-mingw last: its plain `clang` must not shadow Apple's for macOS-side code
export PATH="$TOOLS/bin:$WB/venv/bin:/usr/bin:/bin:/usr/sbin:/sbin:$TOOLS/llvm-mingw/bin"
export PKG_CONFIG_PATH="$DEPS/lib/pkgconfig:$DEPS/share/pkgconfig"
export PKG_CONFIG_LIBDIR="$PKG_CONFIG_PATH"
export CC="/usr/bin/clang -arch x86_64" CXX="/usr/bin/clang++ -arch x86_64"
export OBJC="$CC" OBJCXX="$CXX"
export CFLAGS="-O2 -mmacosx-version-min=$MACOSX_DEPLOYMENT_TARGET"
export CXXFLAGS="$CFLAGS"
export CPPFLAGS="-I$DEPS/include"
export LDFLAGS="-L$DEPS/lib -mmacosx-version-min=$MACOSX_DEPLOYMENT_TARGET -Wl,-headerpad_max_install_names"
export JOBS="${JOBS:-4}"
export SDKROOT="$(/usr/bin/xcrun --show-sdk-path)"
mkdir -p "$TOOLS" "$DEPS/lib" "$DEPS/include" "$SRC" "$OUT"
fetch() { # url [name]
  local f="$SRC/${2:-$(basename "$1")}"
  [ -s "$f" ] || curl -fL --retry 3 -o "$f" "$1"
  echo "$f"
}
