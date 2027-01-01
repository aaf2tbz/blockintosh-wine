#!/usr/bin/env python3
"""Build Blockintosh Wine (VERSION below): Blockintosh's patched MetalSharp Wine 18.0, cut down to what Minecraft Bedrock
needs, stripped of debug info, with the Blockintosh icon, signed locally. Two builds:

--arch arm64 (default): `Blockintosh Wine.app`, Wine 12.0-rc1 for Apple silicon with x86 code run by FEX. Input is
  the metalsharp-wine-18.0-arm64 release (the relocatable tar.xz), with ntdll.so, winemac.so, imm32.dll and ole32.dll
  built from MetalSharp Wine's src/wine (665478fef74) with patches/wine.patch swapped in. Graphics, as MetalSharp Wine 18.0
  ships them: MetalVulkan 33a4d018's one VKD3D / DXVK lane (VKD3D-Proton for D3D12, DXVK for D3D11 down to D3D3,
  MoltenVK and Metal Shader Converter), Mullion bc19ddf2, WineMetalGL 32df4af0, and on macOS 27 and later Apple's arm64
  D3DMetal (Game Porting Toolkit 4.0 beta 4, unmodified and Apple-signed). The VKD3D lane's own NGX core and NVAPI
  (DLSS on MetalFX) are in the release's lib/vkd3d-proton; the build checks nvngx.dll's signature against the Mullion
  NGX certificate (LANE_NGX).

--arch x86_64: `Blockintosh Wine x86_64.app`, MetalSharp's x86_64 Wine 12.0-rc1 (WineForge) under Rosetta 2.
  Input is the MetalSharp-Wine-x86_64.app of the MetalSharp-Wine-18.0-x86_64.zip release, with ntdll.so,
  winemac.so, imm32.dll and ole32.dll built from that source (055487c212) with patches/wine-x86_64.patch (the same Blockintosh
  changes, ported) swapped in. Graphics: Apple's D3DMetal (Game Porting Toolkit 3.0 and 4.0 beta 4, unmodified and
  Apple-signed), Mullion bc19ddf2, the VKD3D / DXVK lane (MetalVulkan 33a4d018, D3D12 down to D3D3, with DLSS on
  MetalFX) and WineMetalGL 32df4af0.

What MetalSharp Wine adds for other programs is left out of both: Zink and KosmicKrisp (the SharpGL_Switch and
SharpVK_Switch drivers), MetalVR, and the WebView2 installer.

The arm64 app follows MetalSharp-Wine's scripts/sign-app.sh: Mach-O tools in Contents/MacOS (bin links there), the
inner loader in its own wine.app, and the bundle ID com.metalsharp.wine, because the cross-architecture entitlement
FEX needs is granted only through the MetalSharp Wine provisioning profile, which is tied to that ID. The x86_64
app keeps MetalSharp-Wine-x86_64.app's layout and bundle ID (com.metalsharp.wine.x86_64) and needs no profile.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parent
# Checkouts this build reads, named by the environment (default: next to this repository):
#   BOM_METALSHARP_WINE  a MetalSharp Wine checkout: its llvm-mingw toolchain (llvm-strip) and signing/ (the profile)
#   BOM_BEDROCK          a BedrockOnMacOS checkout: the Blockintosh icon
#   BOM_LANE_CONFIGS     MetalVulkan's install folder: vkd3d.conf and dxvk.conf
#   BOM_SIGN_IDENTITY    the Developer ID Application identity to sign with (required)
METALSHARP_WINE = Path(os.environ.get('BOM_METALSHARP_WINE', WORK / 'MetalSharp-Wine'))
BEDROCK = Path(os.environ.get('BOM_BEDROCK', WORK / 'BedrockOnMacOS'))
# llvm-mingw built the arm64 build's PE files; MinGW GCC built the x86_64 build's, whose COFF symbol tables llvm-strip
# rejects, so that build uses GNU strip. Both keep every loaded section byte for byte.
STRIP = {'arm64': next(iter(sorted(METALSHARP_WINE.glob('toolchain/llvm-mingw-*/bin/llvm-strip'))),
                      METALSHARP_WINE / 'toolchain/llvm-mingw/bin/llvm-strip'),
         'x86_64': Path(shutil.which('x86_64-w64-mingw32-strip') or '/opt/homebrew/bin/x86_64-w64-mingw32-strip')}
VERSION = '10.0'
ICON = 'Blockintosh-Wine'
# The lanes' settings files for DLSS, ray tracing and MetalFX experiments: VKD3D-Proton's vkd3d.conf and its
# DXGI/D3D11 side's dxvk.conf (MetalVulkan's install files), put next to mullion.conf.
LANE_CONFIGS = ['vkd3d.conf', 'dxvk.conf']
LANE_CONFIG_SOURCE = Path(os.environ.get('BOM_LANE_CONFIGS', WORK / 'metalvulkan/install'))
# arm64: the folder with the certificate the VKD3D lane's NGX core (lib/vkd3d-proton/x86_64-windows/nvngx.dll, DLSS on
# MetalFX) must be signed with, mullion-ngx.pem: MetalVulkan's ngx/signing (BOM_LANE_NGX). NGX loads only a signed
# core, and 9.0's arm64 release shipped the lane without one (MetalSharp-Wine #104), so the build stops if it is
# missing or unsigned.
LANE_NGX = Path(os.environ.get('BOM_LANE_NGX', METALSHARP_WINE / 'src/metalvulkan/ngx/signing'))
BASE = {
    'metalsharpVersion': '18.0',
    'sourceCommit': 'e9d870f29229276fc9ccfaf3658a45118bbaf504',
    'release': 'https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v18.0',
    'mullionCommit': 'bc19ddf2aed5cee7818dace6d1c1494d101789d9',
    # MetalVulkan (VKD3D-Proton-MacOS, renamed, with DXVK-MacOS in it): the VKD3D / DXVK lane
    'vkd3dCommit': '33a4d0183fbe347dabbea552405c37aadf674de6',
    'vkd3dVersion': '33a4d018',
    'metalvulkanCommit': '33a4d0183fbe347dabbea552405c37aadf674de6',
    'metalvulkanVersion': '33a4d018',
    'winemetalglCommit': '32df4af008c59323f4996cf830c322634d383499',
}

# What each build removes. Everything here is either for other programs (Steam, .NET, Unity, FNA/XNA, web pages,
# launchers), for building Windows code, or documentation. The 32-bit side stays: wineboot sets up syswow64 and
# runs 32-bit helpers.
ARCHES = {
    'arm64': {
        'name': 'Blockintosh Wine',
        'bundle_id': 'com.metalsharp.wine',
        'unix': 'aarch64-unix',
        'windows': 'aarch64-windows',
        'wine_version': '12.0-rc1',
        'stage': WORK / 'stage/metalsharp-wine-18.0-arm64',
        'build': WORK / 'build/wine-driver-18.0',
        'source': WORK / 'src/wine-18.0',
        'patch': 'patches/wine.patch',
        'record': {**BASE, 'wineCommit': '665478fef74a9d5adcc8d4ff8709322cb7b6292c',
                   'fexCommit': '9fba7a27534fa31f1cd4ff11b912fd19f7b7be60',
                   'archive': 'metalsharp-wine-18.0-arm64.tar.xz',
                   'archiveSHA256': '57bfb7407c9f08dfa3e8f1bba2f674f85bab23307e352e9c84565840923bf947',
                   'd3dmetal': {'gptk4-beta4': 'share/metalsharp/runtime/d3dmetal-gptk4-beta4'}},
        'remove': [
            'include',                                   # C headers for building against Wine
            'share/man', 'share/doc',
            'share/wine/mono',                           # .NET; Minecraft disables mscoree
            'share/wine/gecko',                          # web pages (mshtml); Minecraft disables mshtml
            # share/wine/shadercompilers stays: MetalSharp's wine.inf copies Microsoft's d3dcompiler_47,
            # dxcompiler and dxil into every new prefix (prefix setup hangs without them), and D3D12 games
            # compile shaders with them at runtime, ray tracing ones included.
            'lib/wfdxcompat',                            # launcher compatibility shim (Rockstar, Battle.net)
            'lib/wine/aarch64-windows/lsteamclient.dll',  # Steam client bridge
            'lib/wine/i386-windows/lsteamclient.dll',
            'lib/wine/aarch64-unix/lsteamclient.so',
            'lib/wine/aarch64-windows/belauncher.exe',   # BattlEye launcher stand-in
            'lib/linuxhost',                             # Linux game hosts (Steam Linux Runtime tools)
            'share/proton',                              # per-game rules for programs Steam starts
            'share/wine/webview2',                       # WebView2 installer for launchers
            # MetalSharp Wine's other drivers and VR: Minecraft is Direct3D 12 on VKD3D-Proton and MoltenVK.
            'lib/zink', 'share/licenses/mesa',           # Zink (SharpGL_Switch) and its license
            'share/vulkan/icd.d/kosmickrisp_icd.json',   # KosmicKrisp (SharpVK_Switch)
            'lib/libvulkan_kosmickrisp.dylib',
            'lib/metalvr', 'share/licenses/metalvr',     # MetalVR (bin/metalvrd goes with bin)
        ],
        # share/metalsharp: MetalSharp's app assets, redistributables and Steam/CEF tools go; assets/wine/etc
        # stays: Wine's ntdll reads winemac.conf from there, and Mullion's mullion.conf sits beside it. So does Apple's
        # arm64 D3DMetal (GRAPHICS_BACKEND=d3dmetal, macOS 27 and later).
        'metalsharp_keep_many': ['assets/wine/etc', 'runtime/d3dmetal-gptk4-beta4'],
        # lib/dxvk stays whole: it is the VKD3D lane's DXGI and D3D11 down to D3D3 (MetalVulkan's DXVK), which ntdll
        # loads for the lane where lib/vkd3d-proton has no DLL of that name, and Blockintosh's launcher checks its
        # dxgi.dll and d3d11.dll.
        'dxvk_keep': None,
        # Only the launcher and wineserver are needed from bin; the rest build or inspect Windows code.
        'bin_keep': {'wine-launcher', 'wineserver'},
        'strip_pe': ['lib'],
        'graphics': ['lib/mullion', 'lib/vkd3d-proton', 'lib/dxvk', 'lib/wine-opengl', 'share/licenses'],
        'graphics_files': ['lib/libMoltenVK.dylib', 'lib/libvulkan.1.dylib', 'lib/libmetalirconverter.dylib',
                           'lib/libdxbcconverter.dylib', 'share/vulkan/icd.d/MoltenVK_icd.json',
                           'lib/wine/aarch64-unix/winemetal.so', 'lib/wine/aarch64-unix/win32u.so',
                           'lib/wine/aarch64-windows/winemetal.dll', 'lib/wine/aarch64-windows/nvapi64.dll',
                           'lib/wine/aarch64-windows/nvngx.dll', 'lib/wine/aarch64-windows/_nvngx.dll',
                           'lib/wine/aarch64-windows/libarm64ecfex.dll', 'lib/wine/aarch64-windows/libwow64fex.dll'],
    },
    'x86_64': {
        'name': 'Blockintosh Wine x86_64',
        'bundle_id': 'com.metalsharp.wine.x86_64',
        'unix': 'x86_64-unix',
        'windows': 'x86_64-windows',
        'wine_version': '12.0-rc1',
        'stage': WORK / 'stage/metalsharp-wine-18.0-x86_64/MetalSharp-Wine-x86_64.app',
        'build': WORK / 'build/wine-x86_64-18.0',
        'source': WORK / 'src/wine-x86_64-18.0',
        'patch': 'patches/wine-x86_64.patch',
        'record': {**BASE, 'wineCommit': '055487c21279c80a33a4bc5a266c0679cd1ba66e',
                   'archive': 'MetalSharp-Wine-18.0-x86_64.zip',
                   'archiveSHA256': '45d47231fedcd7d306bf4415249a571a57c15c7b9e15d153ed351fb02243b55b',
                   'd3dmetal': {'gptk3': 'share/metalsharp/runtime/d3dmetal-gptk3',
                                'gptk4-beta4': 'share/metalsharp/runtime/d3dmetal-gptk4-beta4'}},
        'remove': [
            'include', 'share/man',
            'share/mono', 'share/wine/mono',             # .NET; Minecraft disables mscoree
            'share/wine/webview2',                       # WebView2 installer for launchers
            # MetalSharp Wine's other drivers and VR: Minecraft is Direct3D 12 on D3DMetal, Mullion or VKD3D.
            'lib/zink',                                  # Zink (SharpGL_Switch)
            'lib/kosmickrisp',                           # KosmicKrisp and its Vulkan loader (SharpVK_Switch)
            'lib/metalvr', 'share/licenses/metalvr',     # MetalVR (MacOS/metalvrd goes with bin)
            'lib/dxvk',                                  # MetalSharp's own DXVK lane; the VKD3D / DXVK lane brings
                                                         # its own (share/metalsharp/vkd3d/dxvk, MetalVulkan)
        ],
        # share/metalsharp: the D3DMetal runtimes, the VKD3D / DXVK lane and the lane settings stay. Unity/Mono,
        # FNA/XNA, FAudio, Goldberg, Steam, the launcher shims (WFDXCompat), redistributables and MetalSharp's
        # tools go.
        'metalsharp_keep_many': ['runtime/d3dmetal-gptk3', 'runtime/d3dmetal-gptk4-beta4', 'vkd3d', 'etc',
                                 'SOURCES.txt'],
        'dxvk_keep': None,
        # wine, wineserver and x87sidecar (the x87 helper the loader starts next to a 32-bit program).
        'bin_keep': {'wine', 'wineserver', 'x87sidecar'},
        'strip_pe': ['lib', 'share/metalsharp/vkd3d'],
        'graphics': ['lib/dxmt', 'lib/winemetalgl', 'lib/moltenvk-vkmt', 'share/metalsharp/vkd3d', 'share/licenses'],
        'graphics_files': ['lib/wine/x86_64-unix/winemetal.so', 'lib/wine/x86_64-unix/win32u.so',
                           'lib/wine/x86_64-unix/winevulkan.so'],
    },
}


def run(*args, **kw):
    return subprocess.run(args, check=True, **kw)


def size(path):
    return int(subprocess.check_output(['du', '-sk', str(path)]).split()[0]) * 1024


def human(n):
    return f'{n / 1048576:.0f} MB' if n < 1 << 30 else f'{n / (1 << 30):.2f} GB'


def sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def is_pe(path):
    try:
        with open(path, 'rb') as f:
            return f.read(2) == b'MZ'
    except OSError:
        return False


def is_macho(path):
    if path.is_symlink() or not path.is_file():
        return False
    with open(path, 'rb') as f:
        magic = f.read(4)
    return magic in (b'\xcf\xfa\xed\xfe', b'\xfe\xed\xfa\xcf', b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca')


def apple_signed(path):
    out = subprocess.run(['codesign', '-dv', '--verbose=2', str(path)], capture_output=True, text=True).stderr
    return 'Authority=Software Signing' in out.splitlines()


def authenticode_signed(data):
    """Whether a PE carries an Authenticode signature (a security directory entry). Its certificate
    table is appended at the end of the file, which strip drops, and its digest covers the sections, so
    a signed file is left as it is: the NGX cores (nvngx.dll), whose signature DLSS games' NGX loader checks."""
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    magic = struct.unpack_from('<H', data, pe + 24)[0]
    directory = pe + 24 + (112 if magic == 0x20b else 96) + 4 * 8
    return len(data) >= directory + 8 and struct.unpack_from('<II', data, directory)[1] > 0


def strip_pe(root, skip, strip):
    """Drop DWARF debug sections. Code, data, resources, the ARM64X metadata and Wine's builtin
    stamp are left byte for byte (checked for every file); signed files are not stripped, nor any file in skip
    (SHA-256s of Apple's D3DMetal files, which ship unmodified)."""
    count = 0
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not path.is_file() or not is_pe(path):
            continue
        before = path.read_bytes()
        if authenticode_signed(before) or hashlib.sha256(before).hexdigest() in skip:
            continue
        stamp = before[64:80]
        out = path.with_name(path.name + '.stripped')
        if subprocess.run([str(strip), '--strip-debug', '-o', str(out), str(path)],
                          capture_output=True).returncode:
            out.unlink(missing_ok=True)
            print('not stripped (strip failed):', path)
            continue
        after = out.read_bytes()
        if after[64:80] != stamp:
            out.unlink()
            raise RuntimeError('strip changed the DOS stub of ' + str(path))
        if len(after) < len(before):
            out.replace(path)
            count += 1
        else:
            out.unlink()
    return count


def dylib_closure(root):
    """lib/*.dylib reachable from what stays: linked (otool -L) or loaded by name (dlopen strings,
    the MoltenVK ICD manifest)."""
    lib = root / 'lib'
    dylibs = {p.name: p for p in lib.glob('*.dylib')}
    resolve = lambda name: dylibs[name].resolve().name if name in dylibs else None
    roots = [p for p in root.rglob('*') if is_macho(p) and p.parent != lib]
    roots += [p for p in root.rglob('MoltenVK_icd.json')]
    keep, queue = set(), list(roots)
    names = sorted(dylibs, key=len, reverse=True)
    while queue:
        path = queue.pop()
        data = path.read_bytes()
        for name in names:
            if name.encode() in data:
                target = resolve(name)
                for candidate in {name, target}:
                    if candidate and candidate not in keep:
                        keep.add(candidate)
                        queue.append(dylibs[candidate].resolve())
    return dylibs, keep


def strip_macho(root):
    """Debug symbols off native code (strip -S); Apple-signed libraries are left alone."""
    count = 0
    for path in sorted(root.rglob('*')):
        if is_macho(path) and not apple_signed(path):
            before = path.stat().st_size
            run('strip', '-S', str(path), stderr=subprocess.DEVNULL)
            count += path.stat().st_size < before
    return count


def make_icns(png, resources):
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / (ICON + '.iconset')
        iconset.mkdir()
        for px in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                out = iconset / (f'icon_{px}x{px}' + ('@2x' if scale == 2 else '') + '.png')
                run('sips', '-z', str(px * scale), str(px * scale), str(png), '--out', str(out),
                    stdout=subprocess.DEVNULL)
        run('iconutil', '-c', 'icns', str(iconset), '-o', str(resources / (ICON + '.icns')))


def info_plist(path, arch, cfg):
    plist = {
        'CFBundleIdentifier': cfg['bundle_id'], 'CFBundleExecutable': 'wine',
        'CFBundleIconFile': ICON, 'CFBundleName': cfg['name'], 'CFBundleDisplayName': cfg['name'],
        'CFBundlePackageType': 'APPL', 'CFBundleShortVersionString': VERSION,
        'CFBundleVersion': VERSION, 'LSMinimumSystemVersion': '15.0',
        'CFBundleGetInfoString': f"{cfg['name']} {VERSION} (Wine {cfg['wine_version']}, "
                                 + ('arm64, FEX' if arch == 'arm64' else 'x86_64, Rosetta')
                                 + '; based on MetalSharp Wine ' + BASE['metalsharpVersion'] + ')',
        'LSApplicationCategoryType': 'public.app-category.games',
    }
    if arch == 'x86_64':
        plist['LSArchitecturePriority'] = ['x86_64']
    with open(path, 'wb') as f:
        plistlib.dump(plist, f)


def entitlements(path, team, bundle_id):
    # allow-dyld-environment-variables: under the hardened runtime macOS otherwise drops DYLD_INSERT_LIBRARIES,
    # which Blockintosh uses to give the game its Metal frame-pacing and attachment helpers.
    ents = {k: True for k in ('com.apple.security.cs.allow-jit',
                              'com.apple.security.cs.allow-unsigned-executable-memory',
                              'com.apple.security.cs.disable-executable-page-protection',
                              'com.apple.security.cs.disable-library-validation',
                              'com.apple.security.cs.allow-dyld-environment-variables')}
    if team:
        ents.update({'com.apple.application-identifier': f'{team}.{bundle_id}',
                     'com.apple.developer.team-identifier': team,
                     'com.apple.developer.cross-architecture-support': True})
    with open(path, 'wb') as f:
        plistlib.dump(ents, f)


def sign(app, cfg, identity, profile, loaders, before_seal=None):
    """Inside out: every library and helper, then before_seal() (records that hash signed files), then the
    loaders and the app, whose seal covers what before_seal wrote. Every executable gets the runtime's
    entitlements (allow-jit and the rest; the loaders also the provisioning profile's, on arm64)."""
    team = None
    if profile:
        decoded = plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(profile)]))
        appid = decoded['Entitlements']['com.apple.application-identifier']
        if not appid.endswith('.' + cfg['bundle_id']):
            raise RuntimeError(f"profile App ID {appid} does not match {cfg['bundle_id']}")
        team = appid.split('.', 1)[0]
    work = app.parent
    # named per build, so the two builds can run side by side in one folder
    ent, base = work / (cfg['unix'] + '.entitlements'), work / (cfg['unix'] + '-base.entitlements')
    entitlements(ent, team, cfg['bundle_id'])
    entitlements(base, None, cfg['bundle_id'])
    opts = ['-f', '-s', identity]
    if identity != '-':
        opts += ['--timestamp', '-o', 'runtime']
    contents = app / 'Contents'
    for path in sorted(contents.rglob('*'), key=lambda p: -len(p.parts)):
        if path.suffix == '.framework' and path.is_dir() and not path.is_symlink():
            continue
        if not is_macho(path) or any(path == l or l in path.parents for l in loaders):
            continue
        if apple_signed(path):
            continue
        kind = subprocess.check_output(['file', '-b', str(path)], text=True)
        extra = ['--entitlements', str(base)] if 'executable' in kind else []
        run('codesign', *opts, *extra, str(path), stderr=subprocess.DEVNULL)
    if before_seal:
        before_seal()
    for target in loaders + [app]:
        run('codesign', *opts, '--entitlements', str(ent), str(target), stderr=subprocess.DEVNULL)
    run('codesign', '--verify', '--strict', '--deep', str(app))
    ent.unlink()
    base.unlink()


def developer_id(identity):
    """Whether identity is a Developer ID Application identity: its name, or its certificate's SHA-1 hash as
    `security find-identity` lists it. The hash is for a Mac with two certificates of the same name (one in the
    login keychain, one in the System keychain), where codesign refuses the name as ambiguous."""
    if identity.startswith('Developer ID Application:'):
        return True
    if len(identity) != 40 or any(c not in '0123456789abcdefABCDEF' for c in identity):
        return False
    listed = subprocess.run(['security', 'find-identity', '-v', '-p', 'codesigning'],
                            capture_output=True, text=True).stdout
    return any(line.split()[1:2] == [identity.upper()] and '"Developer ID Application:' in line
               for line in listed.splitlines())


def remove(path):
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--arch', choices=sorted(ARCHES), default='arm64')
    p.add_argument('--stage', type=Path, help='The MetalSharp Wine 18.0 release, unpacked (default per --arch)')
    p.add_argument('--build', type=Path, help="Wine build tree with the patched ntdll.so, winemac.so, imm32.dll and ole32.dll")
    p.add_argument('--source', type=Path, help="arm64: the patched Wine source, for the loader's Info.plist (default per --arch)")
    p.add_argument('--gst-libav', type=Path,
                   help='libgstlibav.dylib from scripts/build-gst-libav.py (default WORK/gst-libav/<arch>)')
    p.add_argument('--icon', type=Path,
                   default=BEDROCK / 'sites/blockintosh/dist/assets/blockintosh-icon.png')
    p.add_argument('--output', type=Path, help='The app to write (default dist/<name>.app)')
    p.add_argument('--identity', default=os.environ.get('BOM_SIGN_IDENTITY'),
                   help='Developer ID Application identity (default: $BOM_SIGN_IDENTITY)')
    p.add_argument('--profile', type=Path, default=METALSHARP_WINE / 'signing/MetalSharp_Wine.provisionprofile',
                   help='arm64 only: the profile granting the cross-architecture entitlement')
    p.add_argument('--skip-removals', action='store_true', help='Keep every file (for bisecting)')
    p.add_argument('--skip-strip', action='store_true', help='Keep debug info (for bisecting)')
    p.add_argument('--keep', action='append', default=[], help='A removal to keep (for bisecting)')
    p.add_argument('--skip-dylib-prune', action='store_true', help='Keep every lib/*.dylib (for bisecting)')
    p.add_argument('--keep-metalsharp-share', action='store_true', help='Keep all of share/metalsharp (for bisecting)')
    args = p.parse_args()
    # Blockintosh runs only Developer ID signed runtimes, and FEX's cross-architecture entitlement needs the profile
    if not developer_id(args.identity or ''):
        p.error('--identity or BOM_SIGN_IDENTITY must name a Developer ID Application identity')
    if args.arch == 'arm64' and not args.profile.is_file():
        p.error(f'arm64 needs the provisioning profile with the cross-architecture entitlement: {args.profile}')
    arch, cfg = args.arch, ARCHES[args.arch]
    stage, build = args.stage or cfg['stage'], args.build or cfg['build']
    app = (args.output or ROOT.parent / 'dist' / (cfg['name'] + '.app')).resolve()
    if app.exists():
        shutil.rmtree(app)
    app.parent.mkdir(parents=True, exist_ok=True)
    original = size(stage)
    contents = app / 'Contents'
    core_built = {'ntdll.so': build / 'dlls/ntdll/ntdll.so', 'winemac.so': build / 'dlls/winemac.drv/winemac.so'}
    # imm32 honours ImmDisableLegacyIME, so a macOS input method can't turn Minecraft's keys into VK_PROCESSKEY.
    ime_built = build / 'dlls/imm32' / cfg['windows'] / 'imm32.dll'
    # ole32 leaves another process's drop target alone, so MarkClient's launcher doesn't crash as it opens its page.
    ole_built = build / 'dlls/ole32' / cfg['windows'] / 'ole32.dll'
    # gst-libav with patches/gst-libav: its video decoder copies a frame instead of aborting (g_error) when Wine's
    # winegstreamer pool pads the video meta (Minecraft Dungeons' inventory video, BedrockOnMacOS #35).
    gst_libav_built = args.gst_libav or WORK / 'gst-libav' / arch / 'libgstlibav.dylib'
    if not gst_libav_built.is_file():
        raise SystemExit(f'{gst_libav_built} is missing: run scripts/build-gst-libav.py --arch {arch} first')
    with tempfile.TemporaryDirectory(prefix='.blockintosh-wine-', dir=app.parent) as tmp:
        # work: the runtime's root (bin, lib, share, libexec), as the arm64 release and the x86_64 app's Contents lay it out
        if arch == 'arm64':
            work = Path(tmp) / 'runtime'
            run('cp', '-cR', str(stage), str(work))
        else:
            run('cp', '-cR', str(stage), str(app))
            for leftover in ('_CodeSignature', 'CodeResources'):
                remove(contents / leftover)
            work = contents
        unix = work / 'lib/wine' / cfg['unix']
        original_core = {name: sha(unix / name) for name in core_built}
        for name, built in core_built.items():
            shutil.copy2(built, unix / name)
        ime = work / 'lib/wine' / cfg['windows'] / 'imm32.dll'
        original_ime = sha(ime)
        shutil.copy2(ime_built, ime)
        ole = work / 'lib/wine' / cfg['windows'] / 'ole32.dll'
        original_ole = sha(ole)
        shutil.copy2(ole_built, ole)
        gst_libav = work / 'lib/gstreamer-1.0/libgstlibav.dylib'
        original_gst_libav = sha(gst_libav)
        gst_libav.unlink()  # a new file, not one rewritten in place: macOS caches a dylib's signature by vnode
        shutil.copy2(gst_libav_built, gst_libav)

        removals = [] if args.skip_removals else [r for r in cfg['remove'] if r not in args.keep]
        for rel in removals:
            remove(work / rel)
        share = work / 'share/metalsharp'
        kept = cfg.get('metalsharp_keep_many') or [cfg['metalsharp_keep']]
        if not args.skip_removals and not args.keep_metalsharp_share:
            # Libraries linked into share/metalsharp (the x86_64 lib/libSDL2-2.0.0.dylib, Wine's SDL controller
            # backend, is MetalSharp's shims copy) become files of their own before it goes.
            for link in [p for p in (work / 'lib').iterdir() if p.is_symlink()]:
                target = link.resolve()
                if share.resolve() in target.parents and not any(
                        (share / rel).resolve() == target or (share / rel).resolve() in target.parents for rel in kept):
                    link.unlink()
                    shutil.copy2(target, link)
            holding = Path(tmp) / 'metalsharp-keep'
            for rel in kept:
                (holding / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(share / rel), str(holding / rel))
            shutil.rmtree(share)
            shutil.move(str(holding), str(share))
        if arch == 'arm64':
            # The x86_64 app's share/metalsharp/etc already holds the lanes' settings files MetalSharp starts from.
            for name in LANE_CONFIGS:
                shutil.copy2(LANE_CONFIG_SOURCE / name, share / 'assets/wine/etc' / name)
            lane = work / 'lib/vkd3d-proton/x86_64-windows'
            for name in ('nvngx.dll', 'nvapi64.dll'):
                if (lane / name).read_bytes()[64:80] != b'Wine builtin DLL':
                    raise RuntimeError(f'{lane / name}: missing, or without the Wine builtin marker')
            run('osslsigncode', 'verify', '-CAfile', str(LANE_NGX / 'mullion-ngx.pem'), '-in', str(lane / 'nvngx.dll'),
                stdout=subprocess.DEVNULL)
        dxvk = work / 'lib/dxvk'
        if cfg['dxvk_keep'] is not None and not args.skip_removals:
            for path in sorted(dxvk.rglob('*'), reverse=True):
                rel = path.relative_to(dxvk).as_posix()
                if path.is_file() and rel not in cfg['dxvk_keep']:
                    path.unlink()
                elif path.is_dir() and not any(path.iterdir()):
                    path.rmdir()
        for path in (work / 'bin').iterdir():
            if path.name not in cfg['bin_keep']:
                path.unlink()
        pruned = size(work)
        dylibs, keep = dylib_closure(work)
        dropped = [] if args.skip_removals or args.skip_dylib_prune else sorted(n for n in dylibs if n not in keep)
        for name in dropped:
            (work / 'lib' / name).unlink()
        apple = {sha(path) for rel in (cfg['record'].get('d3dmetal') or {}).values()
                 for path in (work / rel).rglob('*') if path.is_file() and not path.is_symlink()}
        stripped_pe = 0 if args.skip_strip else sum(strip_pe(work / rel, apple, STRIP[arch]) for rel in cfg['strip_pe'])
        stripped_macho = 0 if args.skip_strip else strip_macho(work)
        runtime = size(work)

        if arch == 'arm64':
            # App layout, as MetalSharp-Wine's scripts/sign-app.sh.
            (contents / 'MacOS').mkdir(parents=True)
            for name in ('lib', 'share', 'libexec'):
                shutil.move(str(work / name), str(contents / name))
            shutil.move(str(work / 'bin/wine-launcher'), str(contents / 'MacOS/wine'))
            shutil.move(str(work / 'bin/wineserver'), str(contents / 'MacOS/wineserver'))
            (contents / 'bin').symlink_to('MacOS')
            unix = contents / 'lib/wine/aarch64-unix'
            loader_app = unix / 'wine.app'
            (loader_app / 'Contents/MacOS').mkdir(parents=True)
            shutil.move(str(unix / 'wine'), str(loader_app / 'Contents/MacOS/wine'))
            subprocess.run(['install_name_tool', '-add_rpath', '@executable_path/../../../../..',
                            str(loader_app / 'Contents/MacOS/wine')], stderr=subprocess.DEVNULL)
            (unix / 'wine').symlink_to('wine.app/Contents/MacOS/wine')
            template = ((args.source or cfg['source']) / 'loader/wine_info.plist.in').read_text()
            (loader_app / 'Contents/Info.plist').write_text(
                template.replace('org.winehq.wine', cfg['bundle_id']).replace('@PACKAGE_VERSION@', cfg['wine_version'])
                # The loader's name, which macOS shows for the running game (Activity Monitor, dialogs, crash reports)
                .replace('<string>MetalSharp Wine</string>', '<string>' + cfg['name'] + '</string>'))
            loaders = [loader_app, contents / 'MacOS/wine']
            resources_dirs = [contents / 'Resources', loader_app / 'Contents/Resources']
        else:
            # MetalSharp-Wine-x86_64.app's layout stays: Contents/MacOS (bin links there), Contents/lib/wine/x86_64-unix/wine
            loaders = [contents / 'lib/wine/x86_64-unix/wine', contents / 'MacOS/wine']
            for old in (contents / 'Resources').glob('*.icns'):
                old.unlink()
            for old in (contents / 'share/wine').glob('*.icns'):
                old.unlink()
            resources_dirs = [contents / 'Resources']
        for resources in resources_dirs:
            resources.mkdir(parents=True, exist_ok=True)
        make_icns(args.icon, contents / 'Resources')
        if arch == 'arm64':
            shutil.copy2(contents / 'Resources' / (ICON + '.icns'), loader_app / 'Contents/Resources')
            run('plutil', '-insert', 'CFBundleIconFile', '-string', ICON, str(loader_app / 'Contents/Info.plist'))
        else:
            # A Wine run outside an app bundle shows share/wine/<icon>.icns (cocoa_app.m defaultApplicationIcon)
            shutil.copy2(contents / 'Resources' / (ICON + '.icns'), contents / 'share/wine/MetalSharp-Wine.icns')
        info_plist(contents / 'Info.plist', arch, cfg)
        profile = args.profile if arch == 'arm64' and args.identity != '-' else None
        if profile:
            shutil.copy2(profile, contents / 'embedded.provisionprofile')
            shutil.copy2(profile, loader_app / 'Contents/embedded.provisionprofile')

    def write_record():
        # The record Blockintosh's launcher checks (sources.lock.json: metalsharp_blockintosh, or
        # metalsharp_blockintosh_x86_64): this runtime's base, patches, core, driver and every graphics file, after
        # stripping. In Resources (codesign allows no loose files directly in Contents); a runtime folder for
        # Blockintosh links bin, lib, share and libexec here and .blockintosh-runtime.json to this file. Written
        # before the app is sealed, so the seal covers it.
        unix_rel = 'lib/wine/' + cfg['unix']
        graphics = {}
        for name in cfg['graphics']:
            for path in sorted((contents / name).rglob('*')):
                if path.is_file() and not path.is_symlink():
                    graphics[path.relative_to(contents).as_posix()] = sha(path)
        for name in cfg['graphics_files']:
            if (contents / name).is_file():
                graphics[name] = sha(contents / name)
        record = dict(cfg['record'], integration='blockintosh-wine-' + VERSION, blockintoshWine=VERSION,
                      architecture=arch, name=cfg['name'],
                      recipe='Blockintosh-Wine/scripts/build-blockintosh-wine.py --arch ' + arch,
                      patch=cfg['patch'], patchSHA256=sha(ROOT / cfg['patch']),
                      coreSHA256=sha(contents / unix_rel / 'ntdll.so'),
                      driverSHA256=sha(contents / unix_rel / 'winemac.so'),
                      originalCoreSHA256=original_core['ntdll.so'], originalDriverSHA256=original_core['winemac.so'],
                      imeSHA256=sha(contents / 'lib/wine' / cfg['windows'] / 'imm32.dll'), originalImeSHA256=original_ime,
                      oleSHA256=sha(contents / 'lib/wine' / cfg['windows'] / 'ole32.dll'), originalOleSHA256=original_ole,
                      gstLibavPatches=sorted(p.name for p in (ROOT / 'patches/gst-libav').glob('*.patch')),
                      gstLibavSHA256=sha(contents / 'lib/gstreamer-1.0/libgstlibav.dylib'),
                      originalGstLibavSHA256=original_gst_libav,
                      removed=cfg['remove'] + ['share/metalsharp (except ' + ', '.join(kept) + ')'],
                      dylibsRemoved=dropped, graphicsSHA256=graphics)
        (contents / 'Resources/.blockintosh-runtime.json').write_text(json.dumps(record, indent=2) + '\n')

    sign(app, cfg, args.identity, profile, loaders, before_seal=write_record)
    print(f'release: {human(original)}  after removals: {human(pruned)}  after stripping: {human(runtime)}'
          f'  app: {human(size(app))}')
    print(f'stripped {stripped_pe} PE files and {stripped_macho} Mach-O files; removed {len(dropped)} unused dylibs:',
          ', '.join(dropped))
    print(app)


if __name__ == '__main__':
    main()
