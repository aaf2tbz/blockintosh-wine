# Blockintosh Wine

The Wine runtimes for [Blockintosh](https://github.com/multision/BedrockOnMacOS), which runs Minecraft: Bedrock
Edition on Apple silicon Macs. Blockintosh Wine is [MetalSharp Wine](https://github.com/metalsharp/MetalSharp-Wine)
with Blockintosh's window, input and game host patches, cut down to what Minecraft Bedrock needs.

Players don't install it: Blockintosh's app bundles it. This repository has the patches and the scripts that build
the runtimes, for anyone working on Blockintosh or curious how it runs.

## The builds

- **arm64 (FEX)**, `Blockintosh Wine.app`: Wine 12.0-rc1 for Apple silicon, running x86-64 Minecraft through FEX.
  - **DirectX 12 ray tracing** (Minecraft's Ray Traced mode and RTX resource packs) on
    [MetalVulkan](https://github.com/metalsharp/MetalVulkan)'s VKD3D / DXVK lane: VKD3D-Proton for Direct3D
    12, DXVK for Direct3D 11 down to 3, on MoltenVK.
  - **DLSS** through MetalFX's temporal scaler, at the scale `METALSHARP_DLSS_SCALE` names (Performance,
    Balanced, Quality, ...), on the VKD3D lane and on Mullion.
  - **D3DMetal**: Apple's Direct3D 12 and 11 from Game Porting Toolkit 4.0 beta 4, unmodified and Apple-signed, for
    64-bit programs on macOS 27 and later (`GRAPHICS_BACKEND=d3dmetal`).
  - Mullion bc19ddf2 (LLVM 23, its performance switches on) and WineMetalGL 4.10.0.
- **x86_64 (Rosetta)**, `Blockintosh Wine x86_64.app`: MetalSharp Wine's x86_64 Wine 12.0-rc1 under Rosetta 2.
  - **D3DMetal**: Apple's Direct3D 12 and 11 from Game Porting Toolkit 3.0 and 4.0 beta 4, unmodified and
    Apple-signed, with Apple's `nvngx-on-metalfx` for DLSS.
  - Mullion bc19ddf2 (Direct3D 12, 11 and 10, with ray tracing and DLSS on MetalFX), the VKD3D / DXVK lane
    (MetalVulkan, Direct3D 12 down to 3) and WineMetalGL 4.10.0.
- **Intel (experimental)**, `Blockintosh Wine Intel.app`: for Intel Macs, which the two builds above can't run on.
  It is not MetalSharp Wine: upstream Wine 11.20 with DXVK 3.1.1 patched for MoltenVK, SDL2 for controllers, and
  Minecraft's Direct3D 11 renderer. macOS 10.15 or later. A Direct3D 12 lane (VKD3D-Proton on MetalVulkan's
  MoltenVK) needs macOS 15 and an AMD Radeon.
  [intel/README.md](intel/README.md) has how it's built and how to play on older Intel GPUs.

The arm64 and x86_64 builds need macOS 15 or later on Apple silicon. On the arm64 build, 32-bit x86 programs need
macOS 26.4 or later. The x86_64 build needs Rosetta 2.

## Releases

| Release | Base | Graphics | Blockintosh |
|---|---|---|---|
| [10.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v10.0) (latest) | MetalSharp Wine 18.0; Intel: as 7.0 | MetalVulkan 33a4d018 (after 14.1), Mullion bc19ddf2, WineMetalGL 4.10.0 | |
| [9.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v9.0) | MetalSharp Wine 15.0; Intel: as 7.0 | MetalVulkan 3ae9e30d (after 12.0), Mullion a0a4ddfc, WineMetalGL 726c9322 (after 4.8.0); arm64 D3DMetal | Mouse, wheel and full-screen fixes now come from MetalSharp Wine |
| [8.1](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v8.1) | MetalSharp Wine 14.0; Intel: as 7.0 | as 8.0 | Raw mouse motion from a trackpad's own deltas |
| [8.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v8.0) | MetalSharp Wine 14.0; Intel: as 7.0 | MetalVulkan 8.1, Mullion 9d73e8ae, WineMetalGL 4.6.0 | |
| [7.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v7.0) | MetalSharp Wine 12.0; Intel: Wine 11.20 + DXVK 3.1.1 + VKD3D-Proton | MetalVulkan f11586d1, Mullion 6336fc32, WineMetalGL 4.5.0 | |
| [6.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v6.0) | MetalSharp Wine 11.0 | MetalVulkan 7.0, Mullion e2c7adc1, WineMetalGL 4.1.0 | |
| [5.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v5.0) | MetalSharp Wine 9.0 | MetalVulkan 7.0, Mullion 2a311095, WineMetalGL 4.1.0 | |
| [4.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v4.0) | MetalSharp Wine 8.0 | VKD3D-Proton-MacOS 6.0, Mullion alpha 4 (f62d816a), WineMetalGL 4.0.0 | |
| [3.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v3.0) | MetalSharp Wine 6.0 | VKD3D-Proton-MacOS 5.4, Mullion 5b9d0fd7 | bundled from 0.6.7 build 79.5 |
| [2.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v2.0) | MetalSharp Wine 6.0 | VKD3D-Proton-MacOS 5.3, Mullion f5dad40e | |
| [1.0](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v1.0) | MetalSharp Wine 5.0 | VKD3D-Proton-MacOS 5.0, with Blockintosh's patches | 0.6.6 builds 72 and 73 |

Each release has:

| | |
|---|---|
| `Blockintosh-Wine-<version>-arm64.zip` | `Blockintosh Wine.app`, and Blockintosh's arm64 game hosts `MinecraftFEXGameHost.app` and `MinecraftPreviewFEXGameHost.app`. All signed with a Developer ID and the provisioning profile that grants FEX's cross-architecture entitlement: the runtime's loader starts a host with 4K pages, which macOS allows only for an entitled binary |
| `Blockintosh-Wine-<version>-x86_64.zip` | `Blockintosh Wine x86_64.app`, and the x86_64 game hosts `MinecraftGameHost.app` and `MinecraftPreviewGameHost.app`. All signed with a Developer ID (the hosts from 6.0) |
| `Blockintosh-Wine-<version>-intel.zip` | `Blockintosh Wine Intel.app` (from 7.0), signed with a Developer ID and notarized |
| `SHA256SUMS` | checksums of all of them |

Each release's patches and scripts are on its `release/<version>` branch; `main` follows the latest.
[docs/CHANGES.md](docs/CHANGES.md) has what changed in each.

## Using it with Blockintosh

In a [BedrockOnMacOS](https://github.com/multision/BedrockOnMacOS) checkout, `sources.lock.json` pins a release
(`blockintosh_wine_release`). Install it with:

```bash
python3 scripts/install-metalsharp.py
```

This downloads the arm64 release with the GitHub CLI (`gh`). Or install a zip you downloaded:

```bash
python3 scripts/install-metalsharp.py --archive ~/Downloads/Blockintosh-Wine-6.0-arm64.zip
```

It checks the zip's SHA-256, then:
- puts the runtime in `artifacts/runtime/engines/blockintosh-wine-<version>-arm64`: the app, with `bin`, `lib`,
  `share`, `libexec` and its record linked relative to it;
- puts the game hosts in `artifacts/`, where they find the runtime by a relative path and check its `ntdll.so`.

The x86_64 build is installed the same way (`build_runtime.install_runtime_app`) in
`artifacts/runtime/engines/blockintosh-wine-<version>-x86_64`, its hosts in `artifacts/`.

### Picking a renderer

On the x86_64 build, Blockintosh's Rosetta lanes pick the renderer with:
- `CX_ACTIVE_GRAPHICS_BACKEND=d3dmetal`, with `WINE_GPTK_LIBD3DSHARED_PATH` naming a D3DMetal's
  `external/libd3dshared.dylib` (in `share/metalsharp/runtime/d3dmetal-gptk3` or `d3dmetal-gptk4-beta4`; before 9.0, `d3dmetal-gptk4-beta3`);
- `CX_ACTIVE_GRAPHICS_BACKEND=dxmt`, for Mullion.

`GRAPHICS_BACKEND=vkd3d` selects the VKD3D / DXVK lane.

## What's here

| | |
|---|---|
| `patches/wine.patch` | Blockintosh's changes to the arm64 Wine |
| `patches/wine-x86_64.patch` | the same changes, ported to the x86_64 Wine |
| `patches/0001-default-vkd3d-feature-level-12_2.patch` | VKD3D-Proton at feature level 12_2 by default (in both patches above) |
| `patches/BASES.txt` | the commit each patch applies to, and the graphics each release ships |
| `scripts/build-blockintosh-wine.py` | builds an app from a MetalSharp Wine release and the patched Wine |
| `scripts/update-graphics.py` | puts newer graphics into a built app |
| `scripts/test-wineboot.sh`, `scripts/run-probe.sh` | create a prefix, or run a program, with a time limit |

[docs/BUILDING.md](docs/BUILDING.md) has how to build the apps.

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) has where each kind of change goes.
Report security issues privately, as [SECURITY.md](SECURITY.md) describes.

## License

Blockintosh Wine's own material (its scripts and documentation) is under the [AGPL-3.0](LICENSE). The Wine patches
are changes to Wine and keep Wine's license, the LGPL 2.1 or later. In the apps:
- Wine and VKD3D-Proton are LGPL 2.1;
- DXVK is zlib;
- MoltenVK is Apache 2.0;
- FEX is MIT;
- D3DMetal is under Apple's license.

Each component's license is in the app's `Contents/share/licenses`.

## Credits

Blockintosh Wine is built on [MetalSharp Wine](https://github.com/metalsharp/MetalSharp-Wine) and the projects it
carries: [Wine](https://www.winehq.org), [FEX](https://github.com/FEX-Emu/FEX),
[MetalVulkan](https://github.com/metalsharp/MetalVulkan), [Mullion](https://github.com/dttdrv/mullion) and
[WineMetalGL](https://github.com/metalsharp/WineMetalGL). Thanks to [@riadbelu](https://github.com/RIADBELU) for Intel-based Wine. 
