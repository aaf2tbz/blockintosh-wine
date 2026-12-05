# Blockintosh Wine for Intel Macs (experimental)

A separate, experimental runtime for running Minecraft Bedrock (Windows/GDK) on **Intel Macs**, where the
MetalSharp-based builds in this repository can't run (they need Apple silicon and macOS 15).

| | |
|---|---|
| Wine | Upstream WineHQ 11.20, no MetalSharp code, x86_64 only (`--enable-archs=x86_64`); one patch, `BLOCKINTOSH_MOLTENVK` |
| Target | macOS 10.15 (`MACOSX_DEPLOYMENT_TARGET`), Intel Macs |
| Graphics | DXVK 3.1.1 (Direct3D 9/10/11 → Vulkan), patched for MoltenVK, on MoltenVK 1.4.2 |
| Direct3D 12 lane | MetalSharp's VKD3D-Proton on MetalVulkan's MoltenVK, patched for AMD GPUs (`05-vkd3d.sh`): macOS 15 and an AMD Radeon |
| Libraries | SDL2 2.32.10 (winebus controller backend), FreeType 2.15.0, GnuTLS 3.8.13 (GMP 6.3.0, Nettle 3.10.2), GStreamer 1.28.9 (core, base, good) with GLib 2.90.1 |
| Minecraft | DirectX 11 by default (`--disable-d3d12`); DirectX 12 on the VKD3D lane |

**Tested:** one 2017 13" MacBook Pro (Intel Iris Plus 640) on macOS 13.7.8. Minecraft Bedrock reaches the main
menu and loads into a world without crashing; an Xbox Wireless Controller (Bluetooth) works in-game through
winebus's SDL backend. Sustained play, other GPUs and other macOS versions are untested.

## Why DXVK, and the patch

On this hardware every other Direct3D 11 route failed:

- **Unpatched DXVK** rejects the GPU: MoltenVK has no geometry shaders (Metal has none).
- **DXMT v0.80** (prebuilt) emits Metal 3.1 shaders, which need macOS 14; on macOS 13 they fail to compile and the
  GPU hung hard enough to need a reboot.
- **wined3d** can't reach Direct3D 10 on macOS's OpenGL 4.1, and its Vulkan renderer fails on MoltenVK.

`patches/dxvk-3.1.1-moltenvk-macos13.patch` makes two changes:

1. DXVK keeps a device that lacks required features, logging each one instead of rejecting it. On the Iris Plus
   640 that is `geometryShader`, `shaderCullDistance`, `depthClipEnable` and `VK_EXT_robustness2`
   (`robustBufferAccess2`, `nullDescriptor`). Content that relies on them may render wrongly or fault.
2. Vertex strides are always baked into pipelines. MoltenVK supports `VK_DYNAMIC_STATE_VERTEX_INPUT_BINDING_STRIDE`
   only on macOS 14 and later; without this every pipeline using it fails with `VK_ERROR_FEATURE_NOT_PRESENT`.

## Building

No Homebrew (Homebrew no longer supports Intel Macs). The scripts need only Apple's Command Line Tools and network
access; everything else is built or downloaded into a work directory, `~/wine-build` by default (`WB=...` to
change it):

```bash
intel/scripts/01-tools.sh   # bison 3.8.2, pkgconf, llvm-mingw, glslang; meson/ninja/cmake in a venv
intel/scripts/02-deps.sh    # FreeType, GnuTLS, SDL2, GLib, GStreamer, MoltenVK (Khronos release)
intel/scripts/03-wine.sh    # Wine 11.20 into $WB/out
intel/scripts/04-dxvk.sh    # patched DXVK, installed into $WB/out as builtin d3d9/d3d10core/d3d11/dxgi
intel/scripts/05-vkd3d.sh   # the Direct3D 12 lane: MetalVulkan's MoltenVK (patched) and VKD3D-Proton (needs Xcode)
intel/scripts/06-package.sh # Blockintosh Wine Intel.app, signed (BOM_SIGN_IDENTITY, optional BOM_ICON)
```

`03-wine.sh` first runs `relocate-deps.sh`, which gives the libraries in `$WB/deps` `@rpath` install names, so Wine
records those and the runtime runs from any folder. `06-package.sh` copies Wine and those libraries into the app,
drops this machine's paths from every rpath (and stops if any absolute reference into `$WB` is left), and signs it
with a Developer ID and hardened runtime. The Blockintosh Wine releases ship that app, notarized, from 7.0.

On Apple silicon, run the scripts under Rosetta (`WB=... arch -x86_64 /bin/bash intel/scripts/01-tools.sh`, and so on),
except `05-vkd3d.sh`, which runs Xcode natively.

## Direct3D 12 (VKD3D lane)

Stock MoltenVK can't run VKD3D-Proton: it needs `robustBufferAccess2` and `nullDescriptor` (`VK_EXT_robustness2`),
which Khronos MoltenVK doesn't report. MetalSharp's MoltenVK (MetalVulkan) reports them on Apple GPUs, and
`patches/moltenvk-amd-robustness2.patch` adds AMD's, which also return zero for out-of-bounds and null reads.
`05-vkd3d.sh` builds that MoltenVK from MetalVulkan f11586d1 (MetalSharp Wine 12.0's) into `lib/moltenvk-vkmt`, and
takes the VKD3D-Proton `d3d12`, `d3d12core` and the `dxgi`, `d3d11` and `d3d10core` built with it from MetalSharp
Wine 12.0's x86_64 release into `share/blockintosh/vkd3d/x86_64-windows`. DXVK keeps Khronos MoltenVK; a program
uses the lane with those DLLs next to it and:

```bash
WINEDLLOVERRIDES="d3d12,d3d12core,dxgi,d3d11,d3d10core=n" \
BLOCKINTOSH_MOLTENVK="/path/to/Blockintosh Wine Intel.app/Contents/lib/moltenvk-vkmt/libMoltenVK.dylib"
```

`BLOCKINTOSH_MOLTENVK` is the runtime's one change to Wine (`patches/wine-11.20-moltenvk-path.patch`): it names the
Vulkan library Wine loads. (`DYLD_LIBRARY_PATH` would do the same, but macOS drops it whenever Wine is started
through a system program such as `sh`, `env` or `arch`.) The lane needs macOS 15 (MetalVulkan's
MoltenVK targets it) and an AMD Radeon: Intel GPUs don't get the robustness2 features, so VKD3D-Proton finds no
adapter on a Mac with only an Intel GPU. Tested by Nicholai Vogel on a MacBookPro16,1 (i9-9980HK, Radeon Pro 5500M,
macOS 26.5): Minecraft Bedrock 1.26.65 on D3D12 feature level 12_2 renders correctly, at about 13 FPS in a world
against about 3 on wined3d, limited by the CPU.

On a 2017 dual-core i5 the whole build takes about 1.5–2 hours, most of it Wine.

## Playing on older Intel GPUs

- **Lower Minecraft's graphics.** On the Iris Plus 640, camera and movement felt badly delayed at the default
  settings (16-chunk render distance, MSAA, smooth lighting, fancy skies). Render distance 6 chunks with MSAA,
  smooth lighting, fancy skies, transparent leaves and clouds off fixed most of it. In `minecraftpe/options.txt`:
  `gfx_viewdistance:96`, `gfx_msaa:1`, `gfx_smoothlighting:0`, `gfx_fancyskies:0`, `gfx_transparentleaves:0`,
  `gfx_toggleclouds:0`.
- **Keep V-Sync on, and don't shorten DXVK's frame queue.** `DXVK_CONFIG="dxgi.syncInterval = 0;
  dxgi.maxFrameLatency = 1"` (to cut input lag) caused a **kernel panic** on that Mac: the GPU hung
  (`AppleIntelKBLGraphics: [IGPU] sendHostToGucMessage: Firmware communication error`).
- `DXVK_HUD` draws nothing there.

## Running Minecraft with BedrockOnMacOS

With a BedrockOnMacOS checkout (game downloaded with its Xodus CLI, GDK/WinRT/GameInput modules built against
`$WB/out`):

```bash
python3 scripts/launch-experiment.py --wine ~/wine-build/out/bin/wine --prefix ~/wine-build/bedrock-prefix \
  --game-dir /path/to/Minecraft --graphics builtin --disable-d3d12 --winrt --native-gameinput
```

Building BedrockOnMacOS's modules with llvm-mingw against Wine 11.20's headers currently needs workarounds in
BedrockOnMacOS (header conflicts with WineGDK's `minwinbase.h`, `_wcstold_l` from Wine's `ucrtbase`); those belong
in that repository.
