# Display device boundary — Precision

`tower.engine` owns a single primary playback session; in Adaptive and Gaming saver it retains a healthy session across design changes and releases it on pause, target switch, or failure; `tower.play` and `lcd_trial.Trial` use the device adapter contract in `display_devices.py`. The retained Thermaltake driver is byte-for-byte unchanged and supports only native 480 × 128 JPEG. Its adapter validates native JPEG dimensions before sending, and remembers the most recent heartbeat to preserve its cadence across scene changes. Virtual adapters validate JPEG dimensions, retain only the latest frame and never import/open HID. Diagnostics records virtual delivery separately from acknowledged USB frames.

## Geometry

A device spec provides native width/height. `display_geometry.py` validates supported dimensions (64–1920 px per side, ≤1,048,576 total). Logical canvas size swaps dimensions for 90/270-degree orientation; `usb_image` converts upright composed pixels to native output geometry. `display_size` is selected by the output, not a preset. `layout_resolution` describes editable layer coordinate space; legacy designs default to original 480 × 128 or 128 × 480. Saved orientation variants store coordinate metadata.

`projected` adapts the design, not a bitmap: it changes widget rectangles and pixel styling, optionally regroups wide layouts for square output, and maintains aspect of round widgets. Native decoding, composition, caching, JPEG and auditions share the same dimensions. FFmpeg frame length and cache keys are resolution-aware. Only thumbnail presentation is downscaled to bound UI memory. Original design source is never mutated.

## Workspaces and independent displays

`device-output.json` stores active target ID. `settings.json` remains the primary worker's authoritative configuration. `device-workspaces.json` stores up to 32 applied configurations and editor drafts for switchable outputs; the active configuration is refreshed when switching away. Only applied designs are sent. The primary worker always enforces actual selected device geometry even during configuration changes. A missing selection defaults to physical; invalid explicit selectors fail closed to virtual.

The Qt Devices page enumerates Windows-recognized displays. `AuxiliaryRenderer` and `AuxiliaryDisplay` provide up to two independent native RGB renderers in modeless fullscreen windows, using shared monitor snapshots and local music/audio status. Each uses a bounded decoder, current frame, and maximum eight FPS. They load the saved manual workspace, and never open HID or affect the primary target. Windows mirrors display the primary acknowledged/virtual frame demand stream. These windows close with Studio and do not auto-start on their own.

## Remaining work

New proprietary USB LCDs require protocol-specific adapters, device detection and hardware tests. Multiple simultaneous native HID adapters and separate per-display automatic activity rules/schedules are not yet implemented. Generic Windows monitor output requires a display recognized by Windows. The existing read-only Thermaltake enumeration never resets a USB device or changes firmware.
