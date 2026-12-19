# Credits and provenance

## Kraken LCD Studio

- Original project: [Kraken LCD Studio](https://github.com/krakenunbound/kraken-lcd-studio), version 0.3.1, Kraken LCD contributors (as identified in the supplied upstream `pyproject.toml`).
- License: GPL-3.0-or-later. The original GPL license document is retained unchanged.
- Directly retained source: `thermaltake_lcd.py`. December 2026 changes by TowerLCD Studio bound the receive queue to 64 reports and add nonblocking overflow handling. v0.28 adds this visible authorship/modification notice; protocol commands, HID IDs, packetization, handshake and transport behavior otherwise match the supplied upstream.
- See [source audit](docs/source-audit.md) and [exact transport patch](docs/kraken-transport.patch). The original CLI includes legacy Kraken demo text; it is not a Studio preset.

## ttlcd

The Kraken transport credits protocol validation against [ttlcd](https://github.com/bekindpleaserewind/ttlcd) by bekindpleaserewind, GPL-3.0. The original notice is retained. TowerLCD does not bundle a separate ttlcd binary.

## TowerLCD Studio

Design direction, integration requirements and physical hardware acceptance testing by the project maintainer, [KaiserWerke](https://github.com/KaiserWerke); development with ChatGPT assistance.

The visual Designer, preset libraries, monitoring, media, audio, activity rules, background supervision, Windows installer and recovery code are TowerLCD's additions around the upstream transport. This record describes the supplied files; it does not assert an independently certified history of every line or assign ownership to third-party dependencies.

The Obsidian logo and prism and tube graphics are original geometric illustrations regenerated from `build_tools/generate-assets.py` for this candidate. No external images are inputs. The documentation preview generator uses these original assets, original geometric sample art and the native render engine. Original media selected by users belongs to its respective rights holders.
