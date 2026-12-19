---
title: "Installation"
description: "Install the OGC 3D Tiles add-on in Blender 4.2 or newer, and its cesium-native backend"
---

The add-on is a Blender extension, for Blender 4.2 or newer. It is tested on 5.3 and has been used
on 4.5 LTS, 5.1 and 5.2 LTS. Gaussian splats need 5.3.

## Install the extension, with updates from Blender

The releases are also a repository Blender can read, so Blender installs the add-on and offers each new
version itself.

**The quick way:** drag the link for your Blender from the browser and drop it on a Blender window (online
access allowed in Preferences > System > Network). Blender offers to add the repository and installs the
add-on from it.

- Blender 5.1 and later: [Windows](https://github.com/Iconem/blender_ogc3dtiles/releases/latest/download/ogc_3dtiles_streaming-0.6.19-cp313-windows_x64.zip?repository=https%3A%2F%2Fgithub.com%2FIconem%2Fblender_ogc3dtiles%2Freleases%2Flatest%2Fdownload%2Findex.json&blender_version_min=5.1.0&platforms=windows-x64) · [Linux](https://github.com/Iconem/blender_ogc3dtiles/releases/latest/download/ogc_3dtiles_streaming-0.6.19-cp313-linux_x64.zip?repository=https%3A%2F%2Fgithub.com%2FIconem%2Fblender_ogc3dtiles%2Freleases%2Flatest%2Fdownload%2Findex.json&blender_version_min=5.1.0&platforms=linux-x64) · [macOS (Apple Silicon)](https://github.com/Iconem/blender_ogc3dtiles/releases/latest/download/ogc_3dtiles_streaming-0.6.19-cp313-macos_arm64.zip?repository=https%3A%2F%2Fgithub.com%2FIconem%2Fblender_ogc3dtiles%2Freleases%2Flatest%2Fdownload%2Findex.json&blender_version_min=5.1.0&platforms=macos-arm64)
- Blender 5.0: [Windows](https://github.com/Iconem/blender_ogc3dtiles/releases/latest/download/ogc_3dtiles_streaming-0.6.19-cp311-windows_x64.zip?repository=https%3A%2F%2Fgithub.com%2FIconem%2Fblender_ogc3dtiles%2Freleases%2Flatest%2Fdownload%2Findex.json&blender_version_min=5.0.0&blender_version_max=5.1.0&platforms=windows-x64) · [Linux](https://github.com/Iconem/blender_ogc3dtiles/releases/latest/download/ogc_3dtiles_streaming-0.6.19-cp311-linux_x64.zip?repository=https%3A%2F%2Fgithub.com%2FIconem%2Fblender_ogc3dtiles%2Freleases%2Flatest%2Fdownload%2Findex.json&blender_version_min=5.0.0&blender_version_max=5.1.0&platforms=linux-x64) · [macOS (Apple Silicon)](https://github.com/Iconem/blender_ogc3dtiles/releases/latest/download/ogc_3dtiles_streaming-0.6.19-cp311-macos_arm64.zip?repository=https%3A%2F%2Fgithub.com%2FIconem%2Fblender_ogc3dtiles%2Freleases%2Flatest%2Fdownload%2Findex.json&blender_version_min=5.0.0&blender_version_max=5.1.0&platforms=macos-arm64)
- Blender 4.2 to 4.5: [any system](https://github.com/Iconem/blender_ogc3dtiles/releases/latest/download/ogc_3dtiles_streaming-0.6.19.zip?repository=https%3A%2F%2Fgithub.com%2FIconem%2Fblender_ogc3dtiles%2Freleases%2Flatest%2Fdownload%2Findex.json&blender_version_min=4.2.0&blender_version_max=5.0.0)

The links differ because the repository serves one zip per system and Blender version, see below. Blender
refuses a link that is not for it and says why; on another system, add the repository by hand.

By hand, the same result:

1. In Blender: Preferences, Get Extensions, the drop-down arrow at the top right, *Repositories*.
2. Press **+**, *Add Remote Repository*, and paste this URL. Tick *Check for Updates on Startup*.

   ```text
   https://github.com/Iconem/blender_ogc3dtiles/releases/latest/download/index.json
   ```
3. Back in Get Extensions, search *OGC 3D Tiles* and press **Install**.
4. Open the sidebar of the 3D viewport (**N**): there is a **3D Tiles** tab.

A new release then shows an **Update** button in Get Extensions, and in the status bar when Blender starts.
From a terminal: `blender --command extension update`.

**The cesium-native backend comes with it** (since 0.6.19) on Blender 5.0 and later for Windows x64, Linux x64
and macOS on Apple Silicon: the repository lists, for each of them, the zip that carries the backend, and Blender
takes the one that fits. There is nothing else to install, and each update of the add-on brings the backend that
goes with it. The preferences then show *Packaged build* and no install button. On Blender 4.2 to 4.5, and on
other systems (macOS Intel, Windows or Linux on ARM), the repository serves the plain add-on: install the backend
[from the preferences](#install-the-cesium-native-backend), once; an update of the add-on keeps it, and says so
when a newer one is needed.

An add-on installed from the repository before 0.6.19 is the plain one, with the backend installed from the
preferences. Its next update brings the zip with the backend inside, and that backend is the one used from then
on; the older copy stays on disk, unused. Restart Blender after that update: a backend already loaded cannot
be replaced in a running session.

## Install the extension from a zip

[Download the latest release](https://github.com/Iconem/blender_ogc3dtiles/releases/latest)

Installed this way, the add-on is updated by installing a newer zip over it.

1. Download a zip from the [Releases](https://github.com/Iconem/blender_ogc3dtiles/releases) page: one
   [with the backend inside](#a-zip-with-the-backend-inside) when there is one for your Blender and system,
   else the plain `ogc_3dtiles_streaming-<version>.zip`.
2. In Blender: Preferences, Get Extensions, the drop-down arrow at the top right, *Install from Disk*.
3. Open the sidebar of the 3D viewport (**N**): there is a **3D Tiles** tab.

### A zip with the backend inside

Each release has six zips that carry the cesium-native backend, so there is nothing to install after the
add-on. They are the ones the repository above serves: `ogc_3dtiles_streaming-<version>-cp313-<platform>.zip` for Blender 5.1 and later, and `-cp311-` for
Blender 5.0, each for Windows x64, Linux x64 and macOS on Apple Silicon. Install one the same way, with *Install
from Disk*. The backend in it is the one of that release: a newer one comes with the next zip, not from the
preferences. On other Blender versions and platforms, take the plain zip and install the backend as below.

## Allow Online Access

Blender has one switch for every add-on that uses the internet: *Preferences > System > Network > Allow
Online Access*. While it is off, the add-on asks no server on the internet: **Start** refuses the entries
that need one and says which, *Search place* and the library's dataset counts are not asked, and the first
panel shows *Online access is off: local files only* in red, with an **Allow Online Access** button under
it. The button turns that same Blender switch on, as its tooltip says; it is not a setting of the add-on,
and you turn it off again in the preferences. Tilesets on disk and servers on this computer (`localhost`) work either way. From a terminal,
`blender --online-mode` and `--offline-mode` set it for one session.

## Install the cesium-native backend

Only for the plain add-on: Blender 4.2 to 4.5, a system without a packaged zip, or the plain zip installed
from disk. The zips with the backend inside need none of this.

The plain add-on works at once with its pure Python backend, which streams mesh tilesets. The cesium-native
backend is faster, and raster overlays, point clouds, splats, voxels, Cesium ion, the globe and
terrain need it.

1. Open the add-on preferences: Preferences, Add-ons, OGC 3D Tiles. The same button is offered in red
   at the top of the sidebar while the backend is missing.
2. Press **Install cesium-native-python library**, at the top.
3. Restart Blender.

![The add-on preferences: the cesium-native-python row with its version and Reinstall button on top, then the cache and library files, the place search services, and the beta features](/img/preferences.jpg)

No compiler is needed: the button downloads the build that matches your Blender and your system
(Linux x86_64, Windows x64, macOS arm64) and installs it into Blender's own Python.

## From a terminal, or from a checkout

Install a zip from a terminal:

```text
blender --command extension install-file -r user_default -e ogc_3dtiles_streaming-0.6.19.zip
```

Build the zip from a checkout with Blender's own packager:

```text
blender --command extension build --source-dir src/blender_ogc3dtiles --output-dir dist
blender --command extension validate dist/ogc_3dtiles_streaming-0.6.19.zip
```

## Details

- The backend is the `cesium-python` wheel, built from
  [cesium-native-python](https://github.com/calebbuffa/cesium-native-python). By default the add-on
  takes it from the latest release of the
  [jo-chemla fork](https://github.com/jo-chemla/cesium-native-python/releases), whose CI builds
  wheels for CPython 3.11 to 3.13. The repository can be changed in the preferences' folded *Developer* section,
  with *Build* next to a source folder for a local checkout.
- When Blender's own folder cannot be written to (installed under Program Files, or by a system
  package), the wheel goes to your Blender user folder, `scripts/modules`, which Blender reads at
  start. Before, pip put it in a per-user Python folder Blender never reads: the install reported a
  success and the backend was still missing after a restart.
- Windows: Blender 4.2 to 4.5 bundle an old Microsoft C++ runtime. The released Windows wheels are
  built to work with it, on 4.5 and 5.x alike. A wheel built differently is refused on Blender older
  than 5.0, with a message, instead of crashing.
