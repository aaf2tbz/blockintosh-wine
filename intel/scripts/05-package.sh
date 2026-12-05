#!/bin/bash
# Packages the Intel build ($OUT, with the libraries from $DEPS it loads) as `Blockintosh Wine Intel.app`, signed with a
# Developer ID and hardened runtime, as the release ships it:
#
#   BOM_SIGN_IDENTITY="Developer ID Application: ..." [BOM_ICON=<png>] intel/scripts/05-package.sh [<output dir>]
#
# Layout, as Blockintosh Wine x86_64.app: Contents/MacOS has the Wine tools (bin links to it), Contents/lib, share and
# include are Wine's, and Contents/lib also has FreeType, GnuTLS, SDL2, GStreamer and MoltenVK (relocate-deps.sh gave
# them @rpath names). The headers, widl and winebuild stay: Blockintosh builds its GDK, WinRT and GameInput modules
# against this engine.
set -euo pipefail
. "$(dirname "$0")/env.sh"
here="$(cd "$(dirname "$0")/.." && pwd)"
version="$(sed -n 's/^VERSION *= *.\([0-9.]*\).*/\1/p' "$here/../scripts/build-blockintosh-wine.py")"
identity="${BOM_SIGN_IDENTITY:?set BOM_SIGN_IDENTITY to a Developer ID Application identity}"
dist="${1:-$WB/dist}"
name="Blockintosh Wine Intel"
app="$dist/$name.app"
c="$app/Contents"
wine_version="$("$OUT/bin/wine" --version | sed 's/^wine-//')"

rm -rf "$app"
mkdir -p "$c/Resources"
cp -cR "$OUT/bin" "$c/MacOS"
ln -s MacOS "$c/bin"
for d in lib share include; do cp -cR "$OUT/$d" "$c/$d"; done
# the dependencies, with their symlinks, and GStreamer's plugins
cp -cRP "$DEPS"/lib/*.dylib "$c/lib/"
[ -d "$DEPS/lib/gstreamer-1.0" ] && cp -cR "$DEPS/lib/gstreamer-1.0" "$c/lib/gstreamer-1.0"
# nothing of this machine's folders left in the binaries' rpaths
find "$c" -type f | while read -r f; do
  file -b "$f" | grep -q 'Mach-O' || continue
  for rp in $(otool -l "$f" | awk '/LC_RPATH/{getline; getline; print $2}'); do
    case "$rp" in /*) install_name_tool -delete_rpath "$rp" "$f" 2>/dev/null || true ;; esac
  done
done
left=$(find "$c" -type f -perm -u+x -o -type f -name '*.dylib' -o -type f -name '*.so' | while read -r f; do
  otool -L "$f" 2>/dev/null | grep "^	" | awk '{print $1}' | grep "^$WB/" || true; done | sort -u)
[ -z "$left" ] || { echo "absolute references into $WB left:" >&2; echo "$left" >&2; exit 1; }

if [ -n "${BOM_ICON:-}" ]; then
  iconset="$(mktemp -d)/Blockintosh-Wine.iconset"; mkdir -p "$iconset"
  for px in 16 32 128 256 512; do
    sips -z $px $px "$BOM_ICON" --out "$iconset/icon_${px}x${px}.png" >/dev/null
    sips -z $((px * 2)) $((px * 2)) "$BOM_ICON" --out "$iconset/icon_${px}x${px}@2x.png" >/dev/null
  done
  iconutil -c icns "$iconset" -o "$c/Resources/Blockintosh-Wine.icns"
  cp "$c/Resources/Blockintosh-Wine.icns" "$c/share/wine/wine.icns" 2>/dev/null || true
fi

/usr/libexec/PlistBuddy -c "Add :CFBundleIdentifier string com.blockintosh.wine.intel" \
  -c "Add :CFBundleExecutable string wine" -c "Add :CFBundleName string $name" \
  -c "Add :CFBundleDisplayName string $name" -c "Add :CFBundlePackageType string APPL" \
  -c "Add :CFBundleShortVersionString string $version" -c "Add :CFBundleVersion string $version" \
  -c "Add :CFBundleIconFile string Blockintosh-Wine" -c "Add :LSMinimumSystemVersion string $MACOSX_DEPLOYMENT_TARGET" \
  -c "Add :CFBundleGetInfoString string $name $version (Wine $wine_version, x86_64, Intel Macs; DXVK for MoltenVK)" \
  -c "Add :LSApplicationCategoryType string public.app-category.games" \
  -c "Add :LSArchitecturePriority array" -c "Add :LSArchitecturePriority:0 string x86_64" "$c/Info.plist" >/dev/null

# what the runtime was built from, for Blockintosh's launcher and for anyone checking a download
dxvk_patch="$here/patches/dxvk-3.1.1-moltenvk-macos13.patch"
cat > "$c/Resources/.blockintosh-runtime.json" <<EOF
{
  "integration": "blockintosh-wine-$version",
  "blockintoshWine": "$version",
  "architecture": "intel",
  "name": "$name",
  "recipe": "Blockintosh-Wine/intel/scripts/01-tools.sh .. 05-package.sh",
  "wineVersion": "$wine_version",
  "wineSource": "https://dl.winehq.org/wine/source/11.x/wine-11.20.tar.xz",
  "dxvkVersion": "3.1.1",
  "dxvkPatch": "intel/patches/dxvk-3.1.1-moltenvk-macos13.patch",
  "dxvkPatchSHA256": "$(shasum -a 256 "$dxvk_patch" | cut -d' ' -f1)",
  "moltenvkVersion": "1.4.2",
  "minimumMacOS": "$MACOSX_DEPLOYMENT_TARGET"
}
EOF

# sign inside out: every library and tool (the scripts in MacOS too, which the app's seal requires), then the app,
# which signs the loader as its main executable, all with Wine's entitlements
ent="$(mktemp -d)/wine.entitlements"
/usr/libexec/PlistBuddy -c "Add :com.apple.security.cs.allow-jit bool true" \
  -c "Add :com.apple.security.cs.allow-unsigned-executable-memory bool true" \
  -c "Add :com.apple.security.cs.disable-executable-page-protection bool true" \
  -c "Add :com.apple.security.cs.disable-library-validation bool true" \
  -c "Add :com.apple.security.cs.allow-dyld-environment-variables bool true" "$ent" >/dev/null
opts=(-f -s "$identity" --timestamp -o runtime)
find "$c" -type f | awk '{print length, $0}' | sort -rn | cut -d' ' -f2- | while read -r f; do
  [ "$f" = "$c/MacOS/wine" ] && continue
  if ! file -b "$f" | grep -q 'Mach-O'; then
    case "$f" in "$c/MacOS/"*) codesign "${opts[@]}" "$f" ;; esac
    continue
  fi
  if file -b "$f" | grep -q executable; then
    codesign "${opts[@]}" --entitlements "$ent" "$f"
  else
    codesign "${opts[@]}" "$f"
  fi
done
codesign "${opts[@]}" --entitlements "$ent" "$app"
codesign --verify --strict --deep "$app"
echo "$app"
echo PACKAGE-OK
