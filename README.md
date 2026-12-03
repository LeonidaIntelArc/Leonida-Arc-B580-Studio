# Leonida Arc B580 Studio v2.0 (VI-Edition)

A standalone VI-style desktop launcher, pipeline/shader cache manager, and automated upstream build suite for [ProjectLeonida/mandy](https://github.com), tailored for **Intel Arc B580 (Battlemage / Xe2)** and **AMD Ryzen** systems running Windows DirectX 12.

---

## 1. Project Overview & Motivation
Running Xbox Series titles via `ProjectLeonida/mandy` on **Intel Arc (`Xe2` / Battlemage)** requires handling live compilation stutters, lighting buffer overflows (`NaN`/`+Infinity`), and complex PowerShell setups. **Leonida Arc B580 Studio v2.0** unifies the launcher, shader warming, and indoor rendering fixes while documenting remaining outdoor HDR saturation for community troubleshooting.

---

<img width="981" height="903" alt="Screenshot 2026-12-03 124116" src="https://github.com/user-attachments/assets/a6175d71-e2e7-431d-b163-7e94b3e52895" />


## 2. Summary of Engineering Work Completed

### A. Standalone VI-Style Desktop Application (`studio/`)
- **Local Control Backend (`studio/server.py`):** Multi-threaded Python HTTP server (`http://localhost:0000`) featuring real-time ANSI-stripped log streaming, process management, and persistent JSON settings (`studio_config.json`).
- **Native Desktop Wrapper (`studio/launcher.rs` & `studio/LaunchStudio.ps1`):** Opens a borderless application window (`1060x720`) without console clutter.
- **Four-Tab VI-Style Interface (`studio/index.html`):**
  1. **Launch & Graphics:** Xbox Series target selectors, dynamic resolutions (`540pâ€“720p` to `1080p`), FPS caps, Intel XeSS upscaler (`LEONIDA_OWN_UPSCALER=1`), FidelityFX 2x Frame Generation, NaN/Infinity scrub modes, worker threads, and live lighting sliders (`Sun Glare Cap`, `Indoor Floor`, `Air Dust`).
  2. **Cache & Build Locator:** Detects local shader caches (`cache-nan0`, `cache-2`, etc.), tracks disk sizes, translated counts, `known-pipelines.bin` readiness, and directory pickers for game executables and engine builds.
  3. **Upstream Patch Updater:** Queries the GitHub API for latest `ProjectLeonida/mandy` commits, downloads archives with `--noproxy *` fallback, unpacks updates, and triggers `cargo build --release` inside the console.
  4. **VI Diagnostics & Save Manager:** Crash/runtime log viewer (`crashes.log`), `-Capture` (`F9`) toggle, Windows GPU TDR registry helper (`TdrDelay=20`, `TdrDdiDelay=20`), and timestamped save backups/restores.

### B. Shader & D3D12 Pipeline Pre-Compilation (`25,783` Shaders / `88,569` Pipelines)
- **Two-Stage Pre-Launch Warming:** Runs `leonida.exe shaders` followed by `leonida.exe warm --jobs 6` to translate **25,783 shaders** and compile **88,569 D3D12 pipelines** into `host-pipelines.bin` to eliminate mid-game stutter.
- **Pipeline Book Recording & Script Override Protection:** Tracks gameplay pipelines (`LEONIDA_PIPELINE_BOOK=1`), runs fast incremental `--used` warming, and injects `LEONIDA_CACHE_DIR`, `LEONIDA_NAN_SCRUB`, `LEONIDA_NAN_SCRUB_INF`, and `LEONIDA_NAN_SCRUB_STORE_INF` directly into `-More @{ ... }`.

### C. Intel Arc B580 (`Xe2`) Indoor Rendering & Volumetric Fix (`~29.8 FPS`)
- **Non-Finite Value Scrubbing:** Configured `LEONIDA_NAN_SCRUB=2`, `LEONIDA_NAN_SCRUB_INF=0`, and `LEONIDA_NAN_SCRUB_STORE_INF=0` to neutralize `NaN` and `+Infinity` outputs across pixel shaders and image stores.
- **Exposure & Ambient Calibration:** Tuned ambient floors and reflection parameters (`LEONIDA_REFLECT_MOST=0.45`, `LEONIDA_AMBIENT_FLOOR=0.08`, `LEONIDA_AMBIENT_ALPHA=3.0`, etc.) for stable **`~29.8 FPS`** indoor gameplay.

---

## 3. Verified Hardware & Software Baseline
- **GPU:** Intel Arc B580 (`Xe2` / Battlemage, 32-wide hardware subgroups)
- **CPU:** AMD Ryzen 5 5600X (6-core / 12-thread)
- **OS & API:** Windows 11 + DirectX 12 (`d3d12` backend)
- **Target Profile:** Xbox Series S, Dynamic `540pâ€“720p`, Intel XeSS Quality

---

## 4. Remaining Open Issue: Outdoor Ocean & Daylight HDR Whiteout
- **Indoors:** Renders cleanly at `~29.8 FPS` without whiteouts.
- **Outdoors:** Transitioning to open water/daylight causes 3D scene buffers to saturate to solid white (`1.0`) while 2D UI elements remain normal, pointing to finite out-of-range HDR overflows in sky, water, or lighting passes.
- **Suspect Shader Leads (`shader_census.txt`):**
  - `ptfx_VS_waterfoam_*` / `ptfx_VS_watertopdownfoam_*` (`Vs`, `wave64=1`, `wave_op=1..2`)
  - `MST_DS_Cascade_AddWaterSurfaceDelta_*` / `MST_DS_Transform_AddWaterSurfaceDelta_*` (`Ms`, `wave64=1`, `wave_op=51..107`)

---

## 5. Roadmap & Contributor Action Plan
1. **Frame Capture & Render-Target Bisection:** Capture outdoor frames using `-Capture` / `LEONIDA_CAPTURE` (`F9`) and inspect intermediate render-target PNGs and `frame-<n>-ops.txt` logs.
2. **Wave64 Subgroup Audit (`leonida-shader`):** Audit lowered DXIL wave intrinsics for `wave64=1` vertex/pixel passes on Intel `Xe2` 32-wide subgroups.
3. **HDR / Exposure Clamp Testing:** Evaluate bounded HDR range clamping in `compose.rs` to stop finite HDR spikes above `1.0` from blowing out daylight scenes.

---

## 6. Quick Start (1-Minute Setup)

1. **Clone This Repository:**
   Open PowerShell or Command Prompt and run:
   ```powershell
   git clone https://github.com/LeonidaIntelArc/Leonida-Arc-B580-Studio.git
   cd Leonida-Arc-B580-Studio
   ```

2. **Prepare Your Local Folders:**
   - Place your legally owned Xbox title files in a local folder (e.g., `C:\LeonidaGame`).
   - Place or clone [ProjectLeonida/mandy](https://github.com) into a local build folder (e.g., `C:\Leonida\mandy`). *(Or let Studio download and compile it automatically in Step 4.)*

3. **Launch Studio:**
   - Run the PowerShell launcher directly:
     ```powershell
     powershell -ExecutionPolicy Bypass -File .\studio\LaunchStudio.ps1
     ```
   - *(Optional)* Build a standalone `.exe` wrapper with Rust (`rustc`):
     ```powershell
     rustc .\studio\launcher.rs -C link-args=/SUBSYSTEM:WINDOWS -o "Leonida Arc B580 Studio.exe"
     ```

4. **Configure Paths & Pre-Compile:**
   - Open the **Cache & Build Locator** tab and select your `game_scarlett_master.exe`, your `mandy` build folder, and your preferred cache folder.
   - *(Optional)* Click **1-Click Update & Build** to fetch the latest upstream `ProjectLeonida/mandy` source and compile `leonida.exe --release`.
   - Click **Pre-Compile Shaders & Pipelines**, then click **LAUNCH LEONIDA (ARC B580)**.

---



2. Place your legally owned Xbox title files and your compiled `ProjectLeonida/mandy` build in your local directories.
3. Run `studio/LaunchStudio.ps1` (or compile `studio/launcher.rs` into `Leonida Arc B580 Studio.exe`).
4. Open the **Cache & Build Locator** tab to configure your executable paths and cache folder.
5. Click **Pre-Compile Shaders & Pipelines**, then click **LAUNCH LEONIDA (ARC B580)**.

---

## Disclaimer
This repository contains **only** the standalone launcher UI, local Python server, Rust wrapper, and technical documentation. No copyrighted game assets, executables, SDK DLLs, or pre-compiled shader caches are included.
