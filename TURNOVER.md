# WM-HRIS-01 · release verification · 16 December 2026

**PASS_SCOPED for private Owner UAT. Live HRIS HOLD.**

[Full qualification, review and limitations](QUALIFICATION.md) · [Owner PowerShell instructions and field scorecard](STAFF.md) · [AR webcam starters](WEBCAMS.md)

| Local artifact | Files | Bytes | SHA-256 |
|---|---:|---:|---|
| [WM-HRIS-01-Staff.zip](WM-HRIS-01-Staff.zip) | 27 | 131269 | `d91fb1e3c57d4010d420d84f36178bf7fa3b0906de8014d20ec440f2d1d1cc77` |
| [WM-AR-02-Webcam.zip](WM-AR-02-Webcam.zip) | 32 | 316290 | `dafba959c18564bcfe59ca281619e6519ecb4e5a88769f0895f8ad1c7115521d` |

Verify the delivered files before extraction with `Get-FileHash .\WM-HRIS-01-Staff.zip, .\WM-AR-02-Webcam.zip -Algorithm SHA256`. Keep the staff archive private. Do not distribute the development tree. These hashes identify this specific delivery; rebuilding after a timestamp or content change can produce a different hash.

## Post-build checks on Windows

**Camera prompt hotfix:** The staff ZIP above supersedes the original. Windows console prompts verified through the password prompt without submitting credentials. The 12 targeted checks passed and the added CLI regression passed again in a new extraction using the provisioned staff interpreter. The original full qualification results follow.

* CRC, explicit membership, unpacked bytes versus source, extension inventory and package separation passed. Both exclude fixtures, photos, probes, databases, caches, venvs, credentials, saved preferences and local run artifacts. Staff carries no weights. AR includes only the existing bundled YuNet weight and has no staff scripts.
* Extracted each ZIP to a new folder containing spaces, launched from PowerShell. Staff created its own environment. Help fetched no models, anonymous setup fetched Nano alone, staff setup added YuNet and SFace. Both setup calls passed again with Python socket connections blocked. The extracted package passed **25/25** staff tests with the approved external pose fixture. `--list-enrolled`, `--review` and `--replay` returned empty/zero in a disposable profile. Webcam wrapper `--device 1 --setup --staff-demo` passed.
* Fresh AR installation verified Nano via the Object webcam wrapper, verified both optional Body tasks and reached Mirror/Body webcam help with device 1. Both startup Mirror test runs passed 5/5. Extracted Object+Mirror suite: 24 passed, one optional external fixture comparison skipped without Tiny and fixture configuration. The fully provisioned development run included this comparison and passed **50/50** across all suites.
* No hardware or volunteers were used. Independent checks were automated; no external reviewer signed off. The exact Owner field, consent, deletion, accuracy, calibration, presentation-attack, rights and governance requirements remain in the linked documents.
