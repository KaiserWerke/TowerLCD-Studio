# TowerLCD Studio — privacy notes

TowerLCD works locally for LCD output, clocks, presets, media, Windows metrics, and automatic profile rules. No TowerLCD account, cloud-sync service or analytics endpoint is implemented in the reviewed source.

- User settings, media references, saved presets, playlists, application rules, logs and backups remain in the user's TowerLCD folder. Imported media is processed locally.
- Optional advanced hardware monitoring uses an administrator-approved local protected reader, read-only snapshots and a signaling event. It does not start an integrated web server. Explicit legacy monitoring reads only `http://127.0.0.1:8085/data.json`; the settings of a separately installed LibreHardwareMonitor server are outside Studio's control.
- When enabled, Windows media-session access reads locally exposed track metadata and artwork. Audio visualizers capture local system audio; they do not send it to a TowerLCD service. Application detection reads local program and window information to select profiles.
- Optional weather sends the user-configured approximate coordinates to [Open-Meteo](https://open-meteo.com/); there is no automatic location detection. Disable weather to stop those requests.
- Online setup and private development builds acquire external dependencies directly from their providers. The source ZIP contains no prebuilt third-party runtime. Official utility/driver links open independently. A built standalone installer contains its runtime and does not need to fetch these dependencies. Third-party software and Windows have their own network behavior and policies.
- Portable exports contain referenced artwork, which may be personal or copyrighted; custom font files are optional, and missing paths are omitted. Review packages before sharing. Local JSON layouts may contain absolute paths and should not be published without review.
- The private-safe diagnostic report exports an allowlisted local summary; it omits file paths, usernames, profile/song names, process IDs and raw error text. Logs, backups and private build evidence may still include paths or app/hardware details. Nothing is automatically uploaded by Studio.

Uninstall preserves personal data by design; users may remove retained data separately. These are candidate disclosures based on source review, not an independent security guarantee. The project is not affiliated with manufacturers or media services.
