Phase 6 archive — Dynabook G83/HR GPE 0x6F research freeze
============================================================
Initial archive time (UTC): 2026-11-29T00:45:58Z
Final archive build (UTC):  2026-11-29T01:57:24Z (tar), 2026-11-29T01:56:19Z (manifest)
Archive root (local): <ARCHIVE>/
Archive root (SD):    <SD_VOLUME>/gpe-diag/archive/20261129T004558Z/
Snapshot roots:
  snapshot/Hackintosh-Diagnostics/   project tree (original structure)
  snapshot/SD-gpe-diag/              SD <SD_VOLUME>/gpe-diag/ (archive/ excluded)

Version history
---------------
v1 (00:45:58Z, 7181 files): manifest 7d144ef0…; tar 934f082c… — superseded.
v2 (01:05–01:06:58Z, 7594 files): added SD research tree — superseded.
v3 (this, 7595 files): added E3B-INVESTIGATION/ERRATA-20261129.md and metadata fixes.
v1/v2 are strict subsets of v3; no data was lost.

Inventory
---------
Project source regular files (excl .DS_Store/._*): 7183
  archived: 7182
  not archived (root-only): 1
    Backups/internal-pre-l6fmask-20261127-1827.plist (root:staff, mode 700)
SD research tree regular files: 413
Total archived regular files: 7595
Archived apparent bytes: 2,417,558,248
Snapshot size (du): 2.3G

Exclusions (non-destructive; source untouched)
----------------------------------------------
.DS_Store, ._* AppleDouble, __pycache__/ *.pyc (none present)
SD archive/ directory (this archive itself)
The single root-only plist above (permission denied; sudo required)

Manifest
--------
SHA256SUMS.txt:  b5a3d6ac7cab38fcfe5b3980648c47fc76488b2f9b85f409b0a41a35dc8947fd
  entries: 7595 (excludes itself); verification: 7595/7595 OK, 0 failures
SYMLINKS.txt:
  entries: 4. NOTE: Sources/LiluDev/Lilu.kext/Contents/Resources is an ABSOLUTE link
  into the live project; the archive is not fully self-contained for that link.

Compressed archive
------------------
Hackintosh-Diagnostics-snapshot-20261129T004558Z.tar.gz
  bytes:  2170224828
  sha256: 0d345e99f586a912c8b80292dee1e03127c03ebeca04de010440ee43aa92a3bb
  gzip -t: OK
  member verification: 7595/7595 regular files match manifest; 4 symlinks; 0 missing/extra/mismatch

Verification commands
---------------------
  cd <archive-root>
  shasum -a 256 -c SHA256SUMS.txt
  gzip -t Hackintosh-Diagnostics-snapshot-20261129T004558Z.tar.gz
  shasum -a 256 Hackintosh-Diagnostics-snapshot-20261129T004558Z.tar.gz

Notes
-----
- No source file was moved, deleted, or overwritten.
- No hardware register/EFI/ACPI/BIOS/EC/NVRAM change was made.
- The archive is research material only; it is NOT a bootable C recovery medium.
- SD original EFI/Backups/history were not touched; this is a new archive/ subdirectory.
- Credential scan: no private keys / API keys / tokens found in the snapshot.
- Superseded/erroneous conclusions are marked in E3B-INVESTIGATION/ERRATA-20261129.md
  (PIN-IDENTITY.md: 5 errors + 2 wording issues); raw files were NOT edited, to keep
  the 66/66 raw manifest valid.

Known archive gaps
------------------
- Intel TGL-LP Vol1/Vol2 PDFs are not present on this machine; the archive keeps the
  exact citations (e.g. Vol2 §27.4.3 p.1106) and decoded values, not the PDFs.
- 1 root-only plist is unreadable without sudo (listed above; not faked, not deleted).
- No bootable C recovery medium is included. This archive is research material only.
- Boardview / FFC pinout / continuity / same-SKU comparison remain external unknowns.


Dual-copy verification (2026-11-29T02:06:45Z)
-----------------------------
Local SHA256SUMS.txt check: 7595/7595 OK, 0 failures
SD    SHA256SUMS.txt check: 7595/7595 OK, 0 failures
SHA256SUMS.txt sha256 (both): b5a3d6ac7cab38fcfe5b3980648c47fc76488b2f9b85f409b0a41a35dc8947fd
tar.gz sha256 (both):         0d345e99f586a912c8b80292dee1e03127c03ebeca04de010440ee43aa92a3bb
SD free after copy:           23 GiB
Note: the two archive trees are content-identical (same manifest + same tar hash).
