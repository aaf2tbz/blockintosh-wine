# Changes

What each Blockintosh Wine release changed from the one before. The [releases](https://github.com/aaf2tbz/blockintosh-wine/releases) have the downloads.

## Unreleased

- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`), for MarkClient's launcher, whose page is a WebView2
  window of another process:
  - **The pointer shows over the page.** It stayed invisible there: a cursor's image can only be read in the process
    that made it, and winemac ignored one it couldn't read. It is now an arrow.
  - **The launcher no longer crashes as it opens**, always on x86_64 and now and then on arm64. `RevokeDragDrop` used the
    other process's drop target, a pointer that means nothing here. It now refuses, as `RegisterDragDrop` does. The app
    gets a patched `ole32.dll` for it.

## 10.0, from 9.0

- **Base**: MetalSharp Wine 18.0 (15.0 before). See the notes of
  [18.0](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v18.0),
  [17.0](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v17.0),
  [16.0](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v16.0) and
  [15.5](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v15.5). For Minecraft:
  - **A window opens without waiting for macOS to check the whole app's signature.** MoltenVK opened a video encoder to
    see whether there was one, and macOS checks the app before the first.
  - **Faster startup**, and services that wait no longer use the CPU.
  - **MetalVulkan 33a4d018** (from 3ae9e30d), **Mullion bc19ddf2** (from a0a4ddfc) and **WineMetalGL 4.10.0** (from
    726c9322). WineMetalGL's pipeline cache no longer takes gigabytes of memory, and large Minecraft: Java Edition
    resource packs load without a crash.
  - **FEX 9fba7a27** (from a30542b0): code that a program keeps rewriting runs much faster, and waits are cheaper.
  - **DualShock 4 and DualSense** work both as themselves and as an XInput pad. A game that reads both gets its input
    twice.
  - **Sound follows the default output device.**
- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`): the same Blockintosh changes on 18.0's sources. 18.0 keeps
  its own full screen windows at a normal level; Blockintosh's change, which does that for every full screen window
  that has not captured the display, stays in its place. The build string is `wine-12.0-rc1 (Blockintosh Wine 10.0)`.
- **The game shows as Minecraft, not "wine"** (aaf2tbz/blockintosh-wine#11):
  - On the x86_64 build, a process that Rosetta gave no AVX starts again with it, and it started again as the plain Wine
    loader. The game host now starts again as itself (`advertise_rosetta_avx`).
  - On both builds, a program that a hosted game starts now runs in the same host (`spawn_wineloader`): a 64-bit program
    with a user interface that isn't Wine's own, or only `BOM_GAME_HOST_TARGET` when that is set. Since 6.0 it ran in the
    plain loader. Console programs still do.
- **Known**, and the same in 9.0: on the x86_64 build, a window that leaves full screen can come back 32 pixels shorter.
- The patched gst-libav (`patches/gst-libav`) is the one 8.0 to 9.0 had: GStreamer is still 1.26.7.
- **Intel**: unchanged from 7.0.

## 9.0, from 8.1

- **Base**: MetalSharp Wine 15.0 (14.0 before). See the
  [MetalSharp Wine 15.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v15.0). For Minecraft:
  - **Mouse and trackpad**: MetalSharp Wine now fixes these itself, so Blockintosh's own versions are gone:
    - camera motion lost when the game re-centres the cursor (8.1's trackpad patch);
    - Shift + mouse wheel scrolling sideways, so the hotbar didn't move while sneaking (written for 8.2, which was
      never released).
  - **Clicks landing below the pointer in full screen** on a display with a camera housing (also written for 8.2):
    Windows now sees the area below the housing as the screen.
  - **Displays**: a resolution change is scaled by Wine and leaves the Mac's own mode alone; frames are paced by the
    display's refresh rate, except on D3DMetal.
  - **MetalVulkan 3ae9e30d** (from 8.1), **Mullion a0a4ddfc** (from 9d73e8ae) and **WineMetalGL 726c9322** (from
    4.6.0). Mullion's saved pipelines no longer fill the game's memory, and its converted shaders survive a restart.
  - **FEX a30542b0** (from 91e29ace): 95 changes, for speed and correctness.
  - **D3DMetal on arm64** for the first time (Game Porting Toolkit 4.0 beta 4, `GRAPHICS_BACKEND=d3dmetal`, macOS 27
    and later). On x86_64, beta 4 replaces beta 3: its folder is now `share/metalsharp/runtime/d3dmetal-gptk4-beta4`.
- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`): what is left of Blockintosh's changes, on 15.0's
  sources: the game host chain, ray tracing and feature level defaults, touch input, the Window menu and icon, saved
  resolutions, full-screen presentation and the FEX MetalFX scale. Both patches now use 15.0's own Metal layer class.
  The build string is `wine-12.0-rc1 (Blockintosh Wine 9.0)`.
- The patched gst-libav (`patches/gst-libav`) is the one 8.0 and 8.1 had: GStreamer is still 1.26.7.
- **Intel**: unchanged from 7.0.

## 8.1, from 8.0

- **Camera jiggle on a trackpad** (`patches/wine.patch`, `patches/wine-x86_64.patch`, `winemac`): raw mouse motion
  (`WM_INPUT`, which Minecraft reads through GameInput) now comes from the pointing device's own deltas when no
  `GCMouse` supplies it. A trackpad is not a `GCMouse`, so its raw motion used to be worked out from cursor positions:
  when the game re-centred the cursor, moves from before the warp were dropped and one already on its way was
  measured from the new centre. The cursor events now carry no raw motion at all, as with a `GCMouse`.
  - Built and checked to start; not yet tested in the game on a trackpad.
- Everything else is 8.0's: the same MetalSharp Wine 14.0 base, graphics and FEX. The Intel build is still 7.0's app.

## 8.0, from 7.0

- **Base**: MetalSharp Wine 14.0 (12.0 before). See the
  [MetalSharp Wine 14.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v14.0). For Minecraft:
  - **Wine 12.0-rc1 on both builds** (11.22 before).
  - **Hardware video decoding**: GStreamer's VideoToolbox decoder (`vtdec`) now takes H.264, HEVC, MPEG-2, JPEG and
    ProRes; VP9 and AV1 stay on FFmpeg. `GST_PLUGIN_FEATURE_RANK` turns it off. The patched gst-libav
    (`patches/gst-libav`) is still built in: GStreamer is still 1.26.7, and FFmpeg's decoders still handle the
    formats VideoToolbox doesn't, and any stream when `vtdec` is ranked down.
  - **Mullion 9d73e8ae** (from 6336fc32): DLSS scaler caching, among other fixes.
  - **MetalVulkan 8.1** (from f11586d1) and **WineMetalGL 4.6.0** (from 4.5.0): WineMetalGL's fixes include
    Minecraft shader detection, a shader cache for D3DMetal and pipeline cache pruning.
  - FEX is unchanged (91e29ace).
- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`): the same Blockintosh changes on 14.0's sources,
  including 7.0's later fixes (the x86_64 D3DMetal surfaces deadlock). 14.0 adds trace lines to `winemac`'s
  `toggleFullScreen:` and `windowWillEnterFullScreen:`; Blockintosh's hunks there were merged around them, with no
  change to what they do. The build string is `wine-12.0-rc1 (Blockintosh Wine 8.0)`.
- **To test** on top of the usual: 14.0's letterboxed virtual desktop (`WINEMAC_DESKTOP_FRAME`,
  `WINE_DESKTOP_SIZE`) touches the same `winemac` full-screen code as Blockintosh's patches, so check window,
  full-screen and mouse behaviour on both builds; and in-game video (Minecraft Dungeons' inventory video,
  BedrockOnMacOS #35) now that H.264 goes to VideoToolbox.
- **Intel**: unchanged from 7.0.

## 7.0, from 6.0

- **Base**: MetalSharp Wine 12.0 (11.0 before). See the
  [MetalSharp Wine 12.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v12.0). For Minecraft:
  - **Mullion 6336fc32** (from e2c7adc1): its shader converter is on LLVM 23, and its performance switches are on
    by default (a memory-pressure governor, thread QoS, more pipelines compiled at once, pipeline replay at start,
    and pixel shaders specialized on root constants). Each has its own switch; set it to `=0` to turn it off.
  - **A full-screen window fills the display below the notch.**
  - **WineMetalGL 4.5.0** (from 4.1.0), and MetalVulkan f11586d1 for the VKD3D / DXVK lane (from 7.0).
  - Wine is still 11.22 on both builds.
- **Left out** (new in MetalSharp Wine 12.0, for other programs): the arm64 build's Linux engine (`lib/linuxhost`,
  about 900 MB), which `remove` already named.
- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`): the same Blockintosh changes on 12.0's sources; both
  applied without changes. The build string is `wine-11.22 (Blockintosh Wine 7.0)`.
- **New: Blockintosh Wine Intel** (`intel/`), an experimental runtime for Intel Macs, which the MetalSharp-based
  builds can't run on. It is not MetalSharp Wine: upstream Wine 11.20 with DXVK 3.1.1 patched for MoltenVK, SDL2 for
  controllers, and Minecraft's Direct3D 11 renderer. It runs on macOS 10.15 and later. `intel/scripts/01-04` build
  it as before; the release adds:
  - `05-vkd3d.sh`: a Direct3D 12 lane, MetalSharp's VKD3D-Proton on MetalVulkan's MoltenVK, which
    `patches/moltenvk-amd-robustness2.patch` lets report `VK_EXT_robustness2` on AMD GPUs (Nicholai Vogel's fix;
    stock MoltenVK can't run VKD3D-Proton). It needs macOS 15 and an AMD Radeon; DXVK keeps Khronos MoltenVK, and
    `BLOCKINTOSH_MOLTENVK` (`patches/wine-11.20-moltenvk-path.patch`, Wine's one patch) picks the lane's;
  - `relocate-deps.sh`, run before Wine is configured: the libraries Wine loads by name get `@rpath` names, so the
    runtime runs from any folder;
  - `06-package.sh`: `Blockintosh Wine Intel.app`, with those libraries, signed with a Developer ID and hardened
    runtime, and notarized.
- **Build**: `build-blockintosh-wine.py` finds the NGX certificate in the MetalSharp Wine checkout's
  `src/metalvulkan/ngx/signing` (`BOM_LANE_NGX`), takes `--source` for the arm64 loader's Info.plist, and finds
  `llvm-strip` in any of the checkout's llvm-mingw toolchains.
- **Touchscreen input** (`patches/wine.patch`, `patches/wine-x86_64.patch`): on Macs with a touchscreen (macOS 27),
  a finger reaches Windows programs as a touch pointer (`WM_POINTER*`, `PT_TOUCH`) instead of as the mouse, as on a
  Windows touchscreen. Minecraft then switches to its touch controls when you touch the screen and back when you use
  the keyboard and mouse. AppKit gives a touch to views only through gesture recognizers, so `winemac` adds one to
  each window's content that passes direct touches on and keeps AppKit from also making mouse events of them;
  wineserver makes the mouse messages for the primary touch, so programs without touch support work as before.
  Trackpad input is unchanged.

## 6.0, from 5.0

- **Base**: MetalSharp Wine 11.0 (9.0 before). See the
  [MetalSharp Wine 11.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v11.0). For Minecraft:
  - **Wine 11.22 on both builds**. The x86_64 build moves up from 11.17, to the same Wine as arm64.
  - **FEX** (arm64): fixes for a race on FEX's thread list during code invalidation, a deadlock on its
    code-invalidation lock, null calls faulting with FEX's own registers, and the parity flag across exception
    handlers.
  - **No freezes when a program is started**: Wine starts programs with `posix_spawn` instead of forking twice.
  - **Mullion e2c7adc1** (from 2a311095), with its NGX cores signed by Mullion's signing workflow on both builds.
- **DLSS on the arm64 VKD3D lane comes with the base**: 11.0's arm64 release ships the lane's signed NGX core and
  NVAPI, so the build no longer adds them. It checks that the core is there and signed, and stops if it isn't.
- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`): the same Blockintosh changes on 11.0's sources.
  - The `winemac` hunk that stopped `GetDeviceCaps` doubling `HORZRES` / `VERTRES` on Retina displays is dropped:
    Wine 11.22 does that itself.
  - On x86_64, the build-string rule is ported to 11.0's `configure.ac`.
- **Signing**: the x86_64 game hosts are signed with the Developer ID too, with hardened runtime and the x86_64
  loader's entitlements (5.0 signed them ad hoc). `build-blockintosh-wine.py` requires a Developer ID.
- **Build**: the build string is `wine-11.22 (Blockintosh Wine 6.0)`.

## 5.0, from 4.0

- **Base**: MetalSharp Wine 9.0 (8.0 before). See the
  [MetalSharp Wine 9.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v9.0). For Minecraft:
  - **MetalVulkan 7.0**: VKD3D-Proton-MacOS renamed, with DXVK in it. On arm64 it is one lane from Direct3D 12
    down to 3 (VKD3D-Proton for D3D12; DXVK, ARM64X and i386, for DXGI and D3D11 down to D3D3), as on x86_64. Its
    hot CPU paths run on NEON on arm64 (CopyDescriptors up to 4.6x faster).
  - **Mullion 2a311095** (from f62d816a): Shader Model 6.8, Direct3D 11 tessellation on Metal's tessellator,
    DLSS hands MetalFX the reactive mask and jittered and display-resolution motion vectors, and MetalFX
    upscaling no longer holds a 144 Hz display to 48 fps.
  - **WineMetalGL 4.1.0** (from 4.0.0), the builtin `opengl32` on arm64 (`lib/wine-opengl`).
  - **FEX** (arm64): a 1 GiB JIT code buffer (`FEX_MAXCODEBUFFERSIZE`), TSO emulation off by default
    (`FEX_TSOENABLED=1` turns it on), MAP_JIT code buffers, and RDTSCP / RDPID.
  - **NEON in Wine** (arm64): `memcpy`, string, UTF-8 and GDI paths that ARM64EC ran without SIMD.
- **DLSS on the arm64 VKD3D lane**: MetalSharp Wine 9.0's arm64 release left the lane's NGX core and NVAPI
  (`lib/vkd3d-proton/x86_64-windows/nvngx.dll`, `nvapi64.dll`) out, so DLSS on that lane had no core. This build
  adds them from MetalVulkan 7.0's `vkd3d-proton-v7.0-arm64` release, with `nvngx.dll` signed with the Mullion NGX
  key (checked when building). MetalSharp-Wine #104 fixes the staging for its next release.
- **`lib/dxvk` stays whole** on arm64: it is the lane's DXGI and Direct3D 11 to 3 now (4.0 kept DXGI and D3D11).
- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`): the same Blockintosh changes on 9.0's sources;
  both applied without changes.
- **Build**: the build string is `wine-... (Blockintosh Wine 5.0)`.

## 4.0, from 3.0

- **Base**: MetalSharp Wine 8.0 (6.0 before), which takes in 7.0 as well. See the
  [MetalSharp Wine 8.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v8.0). For Minecraft that
  is mostly graphics:
  - **Mullion alpha 4** (f62d816a, from 5b9d0fd7): faster loading (stored shaders made without parsing, a shader
    cache that doesn't wait on itself), ray tracing shaders converted once and kept, pipelines compiled off the
    draw path, and Direct3D-exact DXIL results.
  - **VKD3D-Proton-MacOS 6.0** (from 5.4): pipelines compile without blocking, converted shaders are kept on disk,
    ExecuteIndirect no longer ends a render pass, and DLSS passes its bias mask and jittered motion vectors to
    MetalFX. **DXVK-MacOS 3.1.1-macos.4** shares its MoltenVK.
  - **WineMetalGL 4.0.0** (from 3.9.0).
  - Mullion's NGX cores are signed by the fork's CI.
- **Graphics come with the base**: 3.0 added newer graphics to MetalSharp Wine 6.0 with
  `scripts/update-graphics.py`; 4.0 ships MetalSharp Wine 8.0's as they are.
- **Left out**, new in MetalSharp Wine 8.0 and for other programs: Zink and KosmicKrisp (`SharpGL_Switch`,
  `SharpVK_Switch`), MetalVR, the WebView2 installer, the Linux game host, and Steam's per-game rules.
- **Wine** (`patches/wine.patch`, `patches/wine-x86_64.patch`): the same Blockintosh changes on 8.0's sources.
  MetalSharp Wine 8.0 decides once, at start, whether a process is a launched game (a launcher's games are set
  up as the game is); Blockintosh's host check is part of that decision now, so a host's game gets the display,
  GPU and DLSS setup without launch files in the game's folder, as before.
- **Input methods**: `imm32.dll` honors `ImmDisableLegacyIME` (in `main` since 3.0, first released here). With
  a macOS input method selected (Japanese, Chinese, Korean), Minecraft's keys arrived as `VK_PROCESSKEY`: key
  bindings showed "Button 229" and movement keys did nothing.
- **Wine Mono** (x86_64): MetalSharp Wine 8.0 installs its bundled Mono 11.3.99 into a new prefix; this build
  leaves Mono out, so create prefixes with `mscoree` disabled (`WINEDLLOVERRIDES=mscoree,mshtml=d`), as
  Blockintosh does. Without it prefix setup waits on Wine's offer to download Mono.
- **Build**: the build string is `wine-... (Blockintosh Wine 4.0)`.

## 3.0, from 2.0

- **Mullion 5b9d0fd7** (from f5dad40e) on both builds:
  - DXGI reports a Windows driver version (32.0.65535.65535). All ones read as driver 65535.65535.65535.65535,
    which Minecraft's ray tracing check turned down: RTX was greyed out on Mullion.
  - Its NGX core reads `METALSHARP_DLSS_SCALE`, so DLSS renders at the scale Blockintosh's DLSS quality setting
    picks, as VKD3D-Proton's NGX core does.
  - Plus Mullion's present pacing, pipeline archive and capture fixes since f5dad40e.
- **VKD3D-Proton-MacOS 5.4** (from 5.3) and its MoltenVK, on both builds: ExecuteIndirect root CBVs through
  MoltenVK's device-generated commands, sparse BC textures (CONTROL), ray tracing shader tables with a stride of 0.
- **x86_64 Wine** (`patches/wine-x86_64.patch`): D3DMetal takes a MetalFX factor from `D3DMETAL_METALFX_CONFIG`
  (written as `mullion.conf`'s lines), so a GPTK game is shown the display divided by it and renders smaller, for
  Blockintosh's MetalFX spatial upscaling of D3DMetal.
- **Build**: the build string is `wine-... (Blockintosh Wine 3.0)`; `scripts/update-graphics.py --app` puts the
  graphics above into a built app (Mullion, VKD3D-Proton, MoltenVK), updates its record and signs it.

## 2.0, from 1.0

- **Base**: MetalSharp Wine 6.0 (5.0 before). On the arm64 build that brings FEX's x86 accuracy work
  (undefined flags as Intel leaves them, x87 state across exceptions, debug-register breakpoints, execute faults
  at the first unfetchable byte, re-translation of code rewritten through another view, a suspend that reaches
  threads spinning in conditional loops), faster x86 callbacks through FEX's call-ret stack and faster cold
  starts. See the [MetalSharp Wine 6.0 notes](https://github.com/metalsharp/MetalSharp-Wine/releases/tag/v6.0).
- **Graphics**: VKD3D-Proton-MacOS 5.3 (from 5.0) with the Metal Shader Converter bridge, Mullion f5dad40e and
  WineMetalGL 3.9.0, as MetalSharp Wine 6.0 ships them. Blockintosh 1.0's MoltenVK, VKD3D-Proton, NGX core and
  WineMetalGL patches are part of those releases now (VKD3D-Proton-MacOS 157453a, WineMetalGL #87), so this
  repository no longer carries them.
- **The x86_64 build** is new.
- **Wine** (`patches/wine.patch`, arm64; `patches/wine-x86_64.patch`, x86_64): Blockintosh's window/input parity
  and host/MetalFX loader patches (BedrockOnMacOS `patches/metalsharp5`), VKD3D-Proton at feature level 12_2 by
  default (`patches/0001-default-vkd3d-feature-level-12_2.patch`) and the build string
  `wine-… (Blockintosh Wine 2.0)`. Ported to the x86_64 Wine:
  - its D3DMetal code already defines `WineMetalLayer`, so the patch uses that one
  - the host chain through `start.exe` is arm64's; under Rosetta Blockintosh runs its host directly, so a process
    with `BOM_GAME_HOST_EXEC` is the launched game (its GPU, DLSS and saved resolution)
  - `CX_ACTIVE_GRAPHICS_BACKEND` and `WINE_GPTK_LIBD3DSHARED_PATH` stand in for `GRAPHICS_BACKEND` and
    `D3DMETAL_RUNTIME_DIR`

`patches/BASES.txt` lists the commit each patch applies to.

