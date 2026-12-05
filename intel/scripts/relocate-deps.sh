#!/bin/bash
# Makes the libraries in $DEPS relocatable, before Wine is configured against them: each library's install name
# becomes @rpath/<file>, references between them follow, and they find each other through @loader_path. Wine's
# configure then records @rpath names for the libraries it loads at run time (FreeType, GnuTLS, SDL2, MoltenVK,
# GStreamer), which its modules resolve through their own rpath (@loader_path/../../, the runtime's lib), so the
# runtime runs from any folder, as in the app package-intel.sh makes.
set -euo pipefail
. "$(dirname "$0")/env.sh"
lib="$DEPS/lib"

is_macho() { file -b "$1" | grep -q 'Mach-O'; }

relocate() { # file, rpath to add
  local f="$1" rp="$2" dep
  [ -L "$f" ] && return 0
  is_macho "$f" || return 0
  chmod u+w "$f"
  case "$(file -b "$f")" in
    *"dynamically linked shared library"*|*"bundle"*)
      install_name_tool -id "@rpath/$(basename "$f")" "$f" 2>/dev/null ;;
  esac
  otool -L "$f" | tail -n +2 | awk '{print $1}' | while read -r dep; do
    case "$dep" in
      "$lib"/*) install_name_tool -change "$dep" "@rpath/$(basename "$dep")" "$f" 2>/dev/null ;;
    esac
  done
  otool -l "$f" | grep -A2 LC_RPATH | grep -q " path $rp " || install_name_tool -add_rpath "$rp" "$f" 2>/dev/null || true
}

for f in "$lib"/*.dylib; do relocate "$f" @loader_path; done
if [ -d "$lib/gstreamer-1.0" ]; then
  for f in "$lib"/gstreamer-1.0/*.dylib; do relocate "$f" @loader_path/..; done
fi
# what's left pointing into $DEPS by absolute path
left=$(for f in "$lib"/*.dylib "$lib"/gstreamer-1.0/*.dylib; do [ -L "$f" ] || otool -L "$f" 2>/dev/null | grep "^	"; done | grep -c "$lib/" || true)
echo "RELOCATE-OK ($left absolute references left)"
