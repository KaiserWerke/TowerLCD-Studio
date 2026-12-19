# Security

Prior builds were tested on one Windows 11 development PC. The app has not received an independent security audit. Advanced sensor installation can request administrator approval for the protected native reader or missing .NET SDK. Studio, the playback engine and supervisor run as per-user processes. Never grant elevated privileges to a downloaded, modified or unverified build unnecessarily.

## Report a vulnerability

Once the official GitHub repository exists, use GitHub's private vulnerability reporting feature if enabled, or contact the maintainer privately. Do not post exploit details, personal paths, full configuration, or raw logs in a public issue. Provide the affected version, operating system, reproducible steps against your own installation, and a redacted explanation of the impact. The public maintainer contact will be set at launch.

Only test systems you own or are authorized to test. Avoid USB firmware changes, unsafe driver workarounds, and disruptive proof-of-concept behavior. Security reviews should include protected task principals, fixed executable paths, protected directory ACLs, import validation, source and binary integrity, and the installed dependency versions.

Portable packages block external file paths and verify contained asset digests, but media/font decoders still process selected files. Import files only from trusted sources. Local JSON layout imports may refer to existing local files and are trusted-only. No file inspection or integrity hash guarantees a file is safe.
