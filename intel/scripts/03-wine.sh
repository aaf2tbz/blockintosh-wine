#!/bin/bash
# Upstream Wine 11.20 (WineHQ source, no MetalSharp patches), x86_64 host,
# new WoW64 (64-bit Unix side; i386 + x86_64 PE modules).
set -euxo pipefail
. "$(dirname "$0")/env.sh"
# the libraries Wine loads by name are recorded as @rpath names, so the runtime can move
"$(dirname "$0")/relocate-deps.sh"
cd "$SRC"
V=11.20
f=$(fetch https://dl.winehq.org/wine/source/11.x/wine-$V.tar.xz)
[ -d wine-$V ] || tar xf "$f"
mkdir -p wine-build && cd wine-build
[ -f Makefile ] || ../wine-$V/configure --prefix="$OUT" \
  --enable-archs=x86_64 --with-mingw \
  --without-x --without-wayland --without-alsa --without-pulse --without-oss \
  --with-freetype --with-gnutls --with-gstreamer --with-sdl --with-vulkan --with-coreaudio \
  CROSSCFLAGS="-O2" \
  LDFLAGS="$LDFLAGS -Wl,-rpath,@loader_path/../../ -Wl,-rpath,$DEPS/lib"
make -j$JOBS
make install
# winebus loads SDL by bare name; BedrockOnMacOS looks for it in the engine's lib/
cp "$DEPS/lib/libSDL2-2.0.0.dylib" "$OUT/lib/"
"$OUT/bin/wine" --version
echo WINE-OK
