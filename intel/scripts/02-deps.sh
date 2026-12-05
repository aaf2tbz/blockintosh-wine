#!/bin/bash
# Target libraries for Wine, all x86_64, macOS 10.15+, installed into $DEPS.
set -euxo pipefail
. "$(dirname "$0")/env.sh"
cd "$SRC"
AC="--prefix=$DEPS --host=x86_64-apple-darwin --enable-shared --disable-static"

# ---- FreeType ----
if [ ! -f "$DEPS/lib/libfreetype.dylib" ]; then
  tar xf "$(fetch https://download.savannah.gnu.org/releases/freetype/freetype-2.15.0.tar.xz)"
  (cd freetype-2.15.0 && ./configure $AC --with-zlib --with-bzip2 \
     --without-png --without-harfbuzz --without-brotli && make -j$JOBS && make install)
fi

# ---- GnuTLS: gmp -> nettle -> gnutls ----
if [ ! -f "$DEPS/lib/libgmp.dylib" ]; then
  tar xf "$(fetch https://ftp.gnu.org/gnu/gmp/gmp-6.3.0.tar.xz)"
  # generic x86_64 code so it runs on every Intel Mac, not just this CPU
  (cd gmp-6.3.0 && ./configure $AC --build=x86_64-apple-darwin --with-pic && make -j$JOBS && make install)
fi
if [ ! -f "$DEPS/lib/libnettle.dylib" ]; then
  tar xf "$(fetch https://ftp.gnu.org/gnu/nettle/nettle-3.10.2.tar.gz)"
  (cd nettle-3.10.2 && ./configure $AC --enable-fat --disable-documentation && make -j$JOBS && make install)
fi
if [ ! -f "$DEPS/lib/libgnutls.dylib" ]; then
  tar xf "$(fetch https://www.gnupg.org/ftp/gcrypt/gnutls/v3.8/gnutls-3.8.13.tar.xz)"
  (cd gnutls-3.8.13 && ./configure $AC --disable-nls --disable-doc --disable-tests --disable-tools \
     --disable-cxx --without-p11-kit --without-tpm --without-tpm2 --without-zstd --without-brotli \
     --with-included-libtasn1 --with-included-unistring && make -j$JOBS && make install)
fi

# ---- GStreamer core + base plugins (+ good), GLib built as a Meson subproject ----
MS=(--prefix="$DEPS" --libdir=lib --buildtype=release -Ddefault_library=shared --wrap-mode=default
    -Dc_args="$CFLAGS" -Dc_link_args="$LDFLAGS" -Dcpp_args="$CXXFLAGS" -Dcpp_link_args="$LDFLAGS")
GV=1.28.9
if [ ! -f "$DEPS/lib/libglib-2.0.dylib" ]; then
  tar xf "$(fetch https://download.gnome.org/sources/glib/2.90/glib-2.90.1.tar.xz)"
  # libffi/pcre2/libintl come from GLib's own Meson wraps
  meson setup glib-build glib-2.90.1 "${MS[@]}" --force-fallback-for=libffi,libpcre2-8,proxy-libintl \
    -Dtests=false -Dintrospection=disabled -Ddocumentation=false -Dman-pages=disabled -Dnls=disabled
  meson install -C glib-build
fi
if [ ! -f "$DEPS/lib/libgstreamer-1.0.dylib" ]; then
  tar xf "$(fetch https://gstreamer.freedesktop.org/src/gstreamer/gstreamer-$GV.tar.xz)"
  meson setup gst-build gstreamer-$GV "${MS[@]}" \
    -Dtests=disabled -Dexamples=disabled -Dbenchmarks=disabled -Ddoc=disabled -Dintrospection=disabled \
    -Dnls=disabled -Dtools=enabled -Dlibdw=disabled -Ddbghelp=disabled -Dgst_debug=true
  meson install -C gst-build
fi
if [ ! -f "$DEPS/lib/libgstvideo-1.0.dylib" ]; then
  tar xf "$(fetch https://gstreamer.freedesktop.org/src/gst-plugins-base/gst-plugins-base-$GV.tar.xz)"
  meson setup gstbase-build gst-plugins-base-$GV "${MS[@]}" -Dauto_features=disabled \
    -Dtests=disabled -Dexamples=disabled -Ddoc=disabled -Dintrospection=disabled -Dnls=disabled -Dtools=disabled \
    -Dapp=enabled -Daudioconvert=enabled -Daudioresample=enabled -Dvideoconvertscale=enabled \
    -Dtypefind=enabled -Dplayback=enabled -Dvolume=enabled -Daudiotestsrc=enabled -Dvideotestsrc=enabled \
    -Dsubparse=enabled -Drawparse=enabled -Dcompositor=enabled -Dadder=enabled -Doverlaycomposition=enabled -Dpbtypes=enabled
  meson install -C gstbase-build
fi
if [ ! -f "$DEPS/lib/gstreamer-1.0/libgstisomp4.dylib" ]; then
  tar xf "$(fetch https://gstreamer.freedesktop.org/src/gst-plugins-good/gst-plugins-good-$GV.tar.xz)"
  meson setup gstgood-build gst-plugins-good-$GV "${MS[@]}" -Dauto_features=disabled \
    -Dtests=disabled -Dexamples=disabled -Ddoc=disabled -Dnls=disabled \
    -Disomp4=enabled -Dmatroska=enabled -Davi=enabled -Dwavparse=enabled -Dmultifile=enabled \
    -Daudioparsers=enabled -Did3demux=enabled -Dautodetect=enabled -Dvideofilter=enabled -Ddeinterlace=enabled
  meson install -C gstgood-build
fi

# ---- SDL2: Wine's winebus SDL backend (game controllers); built before Wine so configure finds it ----
if [ ! -f "$DEPS/lib/libSDL2-2.0.0.dylib" ]; then
  tar xzf "$(fetch https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-2.32.10.tar.gz)"
  cmake -S SDL2-2.32.10 -B sdl2-build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$DEPS" \
    -DCMAKE_OSX_ARCHITECTURES=x86_64 -DCMAKE_OSX_DEPLOYMENT_TARGET="$MACOSX_DEPLOYMENT_TARGET" -DSDL_STATIC=OFF -DSDL_TEST=OFF
  ninja -C sdl2-build install
fi

# ---- MoltenVK: Vulkan driver Wine/DXVK need on macOS (prebuilt Khronos release) ----
if [ ! -f "$DEPS/lib/libMoltenVK.dylib" ]; then
  f=$(fetch https://github.com/KhronosGroup/MoltenVK/releases/download/v1.4.2/MoltenVK-macos.tar MoltenVK-1.4.2-macos.tar)
  rm -rf mvk && mkdir mvk && tar xf "$f" -C mvk
  d=$(find mvk -path '*dynamic/dylib/macOS/libMoltenVK.dylib' | head -1)
  cp "$d" "$DEPS/lib/" && install_name_tool -id @rpath/libMoltenVK.dylib "$DEPS/lib/libMoltenVK.dylib"
  cp -R "$(dirname "$(find mvk -name vulkan -type d -path '*include*' | head -1)")"/* "$DEPS/include/" || true
fi

pkg-config --modversion freetype2 gnutls sdl2 gstreamer-1.0 gstreamer-video-1.0 gstreamer-audio-1.0
echo DEPS-OK
