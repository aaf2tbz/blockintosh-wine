# Building Blockintosh Wine

A Blockintosh Wine app is a MetalSharp Wine release with Blockintosh's Wine patches built in, cut down to what
Minecraft Bedrock needs and signed. Nothing here builds Wine from scratch. You build four modules from the patched
source, and `scripts/build-blockintosh-wine.py` assembles the app around them.

## What you need

- macOS 15 or later on Apple silicon, with the Xcode command line tools.
- The MetalSharp Wine release this branch is based on (18.0 on `main`; `patches/BASES.txt` names it):
  - arm64: the relocatable folder from `metalsharp-wine-18.0-arm64.tar.xz`;
  - x86_64: `MetalSharp-Wine-x86_64.app` from `MetalSharp-Wine-18.0-x86_64.zip` (the notarized release asset).
- A Wine build tree of the matching source, with the patch applied:
  - arm64: [MetalSharp Wine](https://github.com/metalsharp/MetalSharp-Wine)'s `src/wine` at the commit
    `patches/BASES.txt` names, with `patches/wine.patch`;
  - x86_64: its `src/wine-x86_64` at the commit named there, with `patches/wine-x86_64.patch`.

  Build `dlls/ntdll/ntdll.so`, `dlls/winemac.drv/winemac.so`, `dlls/imm32` and `dlls/ole32`, including the Windows side
  of the last two (`aarch64-windows` on arm64, configured with `--enable-archs=arm64ec,aarch64`, as x86_64 programs use
  the ARM64EC half; `x86_64-windows` on x86_64). MetalSharp Wine's `docs/BUILDING.md` and
  `docs/X86_64.md` describe configuring those trees.
- A MetalSharp Wine checkout, for its llvm-mingw toolchain (`llvm-strip`) and, to sign the arm64 app with a
  Developer ID, its provisioning profile. On x86_64, MinGW's `x86_64-w64-mingw32-strip` (Homebrew `mingw-w64`).
- arm64: `mullion-ngx.pem`, the certificate the VKD3D lane's NGX core is signed with, in the MetalSharp Wine
  checkout's `src/metalvulkan/ngx/signing` (`BOM_LANE_NGX` names another folder). The release ships the core; `osslsigncode` checks that
  it's there and signed, and the build stops if it isn't.

## Settings

The script finds those inputs next to this repository by default. The environment can name them elsewhere:

| Variable | What | Default |
|---|---|---|
| `BOM_METALSHARP_WINE` | the MetalSharp Wine checkout | `../MetalSharp-Wine` |
| `BOM_BEDROCK` | a [BedrockOnMacOS](https://github.com/multision/BedrockOnMacOS) checkout, for the app icon (`--icon` names another) | `../BedrockOnMacOS` |
| `BOM_LANE_CONFIGS` | MetalVulkan's install folder, with `vkd3d.conf` and `dxvk.conf` | `../metalvulkan/install` |
| `BOM_SIGN_IDENTITY` | the Developer ID Application identity (`--identity`) | none: required |

`--stage` names the unpacked release, `--build` the Wine build tree, `--source` the patched source (arm64, for the
loader's Info.plist), and `--output` the app to write (default `../dist/<name>.app`).

## Build

```bash
python3 scripts/build-blockintosh-wine.py --arch arm64 --stage <release folder> --build <wine build tree>
python3 scripts/build-blockintosh-wine.py --arch x86_64 --stage <MetalSharp-Wine-x86_64.app> --build <wine build tree>
```

The script:
- copies the release and swaps in the patched `ntdll.so`, `winemac.so`, `imm32.dll` and `ole32.dll`;
- removes what Minecraft doesn't use: .NET, web pages, Steam, Unity/FNA/XNA, launcher shims, MetalSharp's tools,
  the compilers, Zink, KosmicKrisp and MetalVR;
- strips debug info, leaving D3DMetal and the signed NGX cores as they are;
- on arm64, checks the VKD3D lane's NGX core and NVAPI;
- adds the icon, writes the app's record of what it was built from, and signs it.

`--help` lists the options for bisecting a problem build, such as keeping the files the script would remove.

## Signing

Both apps are signed with a Developer ID, hardened runtime and secure timestamps. The script stops before building
without one: Blockintosh runs only Developer ID signed runtimes.

- **arm64** also needs a provisioning profile that grants FEX's cross-architecture entitlement for the bundle ID
  `com.metalsharp.wine` (`--profile`; default `signing/MetalSharp_Wine.provisionprofile` in the MetalSharp Wine
  checkout). The app keeps MetalSharp Wine's bundle ID because the entitlement is granted only to it. Without the
  entitlement FEX can't run x86 programs.
- **x86_64** needs no profile.

## Newer graphics

`scripts/update-graphics.py --app <app> --arch arm64|x86_64` puts newer graphics than the base's into a built
app. `BOM_MULLION` names a Mullion checkout with `build-arm64ec` and `build-x86mac-win64` built, and
`BOM_SIGN_IDENTITY` the identity. `--vkd3d-arm64`, `--vkd3d-x86_64` and `--moltenvk` name the release packages,
and `--mullion-commit` names Mullion's commit. Only 3.0 needed it; later releases ship their base's graphics.

## Game hosts

Blockintosh's game hosts (`MinecraftFEXGameHost.app` and the others) are built by BedrockOnMacOS's
`scripts/build-game-host.py`, against the runtime installed at its final path. With `BOM_FEX_HOST_SIGN_IDENTITY`,
`BOM_FEX_HOST_PROFILE` and `BOM_FEX_HOST_BUNDLE_ID` set, it signs the arm64 hosts with a Developer ID and the
profile. It signs the x86_64 hosts ad hoc, so re-sign those with the Developer ID, hardened runtime, a timestamp,
and the entitlements of the x86_64 runtime's loader (`lib/wine/x86_64-unix/wine`).

## Testing

- `scripts/test-wineboot.sh "<app>.app" <prefix> [seconds]` creates a fresh prefix with a time limit, then stops
  everything still using it.
- `scripts/run-probe.sh "<app>.app" <prefix> <seconds> <program.exe> [args...]` runs one program in a prefix the
  same way.

## Intel

`Blockintosh Wine Intel.app` is built from upstream Wine, not from a MetalSharp Wine release. On an Intel Mac, or on
Apple silicon under Rosetta (`arch -x86_64 /bin/bash intel/scripts/...`):

```bash
intel/scripts/01-tools.sh && intel/scripts/02-deps.sh && intel/scripts/03-wine.sh && intel/scripts/04-dxvk.sh
BOM_SIGN_IDENTITY="Developer ID Application: ..." BOM_ICON=<png> intel/scripts/06-package.sh
```

Between them, run `intel/scripts/05-vkd3d.sh` natively (not under `arch -x86_64`; it builds MoltenVK with Xcode): it
adds the Direct3D 12 lane, MetalVulkan's MoltenVK with `intel/patches/moltenvk-amd-robustness2.patch` and the
VKD3D-Proton DLLs from MetalSharp Wine 12.0's x86_64 release.

`WB` names the work folder (default `~/wine-build`) and `JOBS` the parallel jobs. [intel/README.md](../intel/README.md)
has the details.
