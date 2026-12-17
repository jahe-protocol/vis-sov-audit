# Visual Sovereignty Compliance Wire Format Specification (v1.0)

> **Status**: Public Draft v1.0 (Open Wire Format Only — Reference Prover / Remediation Engine Not Included)  
> **Scope**: Defines container encapsulation (H.264/H.265 Annex-B SEI NALU, ISO-BMFF MP4 JUMBF `uuid` box), lossy-tolerant commitment packet layout (`P3VP`), and generative-anonymization zero-knowledge proof packet offsets (`P6ZK`, 928 B core / 1,024 B quintuple).

---

## 1. Assigned Namespace UUID

All in-band and container-level compliance manifests share the registered 16-byte namespace UUID:

```text
VIS_SOV_UUID = 7a3c9e12-4b5d-4f88-a1c6-e904d2f7b303
Raw Hex      = 7a 3c 9e 12 4b 5d 4f 88 a1 c6 e9 04 d2 f7 b3 03
```

---

## 2. Container Encapsulation

### 2.1 H.264 / H.265 Annex-B SEI NALU (In-Band)

Encapsulated as ITU-T H.264/H.265 `user_data_unregistered` SEI (`payloadType = 5`) with RBSP emulation-prevention (`0x00 0x00 0x03`):

| Field | Size (Bytes) | Value / Description |
|---|---:|---|
| Start Code | 4 | `0x00 0x00 0x00 0x01` |
| NAL Header | 1 (H.264) / 2 (H.265) | H.264: `0x06` (`nal_unit_type = 6`); H.265: `0x4E 0x01` (`PREFIX_SEI_NUT = 39`, `tid = 1`) |
| `payloadType` | 1 | `0x05` (`user_data_unregistered`) |
| `payloadSize` | var (`0xFF` run + rem) | `16 + len(packet_bytes)` |
| `uuid_iso_iec_11578` | 16 | `VIS_SOV_UUID` |
| `packet_bytes` | N | `P3VP` or `P6ZK` binary packet |
| `rbsp_trailing_bits` | 1 | `0x80` |

### 2.2 ISO-BMFF MP4 JUMBF `uuid` Superbox (Container-Level)

Compatible with ISO/IEC 19566-5 (JUMBF) and C2PA top-level `uuid` box traversal:

```text
[uuid Box] (size: uint32 BE, type: 'uuid', usertype: VIS_SOV_UUID [16B])
 └── [jumb Superbox] (size: uint32 BE, type: 'jumb')
      ├── [jumd Description Box]
      │    ├── type_uuid : VIS_SOV_UUID (16B)
      │    ├── toggles   : 0x03 (requestable + label present)
      │    └── label     : "p3.integrity.manifest\0" or "p6.genswap.zkproof\0"
      └── [p3vp / p6zk Content Box]
           ├── packet_count : uint32 BE
           └── repeated packet_count times:
                ├── packet_len   : uint32 BE
                └── packet_bytes : raw binary packet
```

---

## 3. Lossy-Tolerant Integrity Packet (`P3VP` — Median 752 B with BCH + TEE)

Struct format (little-endian): `<4sBBBBBBIIQQQ32s32s16s` (fixed header = **122 bytes**).

| Offset | Size (B) | Type | Field | Description |
|---:|---:|---|---|---|
| `0x00` | 4 | `char[4]` | `magic` | ASCII `"P3VP"` (`0x50 0x33 0x56 0x50`) |
| `0x04` | 1 | `uint8` | `version` | Protocol version (`0x01`) |
| `0x05` | 1 | `uint8` | `flags` | Bit 0: `has_tee`; Bits 1–2: `helper_zero_mode` (`1=ZEROED_FULL`, `2=BITMAP_PRUNED`; `0=UNZEROED` **MUST BE REJECTED**) |
| `0x06` | 1 | `uint8` | `backend_id` | `1=BCH(63,36,t=5)`, `2=RS(15,7,t=4)`, `3=DCT-LSH` |
| `0x07` | 1 | `uint8` | `policy_level` | Monotonic compliance policy lattice level (`>= prev_policy_level`) |
| `0x08` | 1 | `uint8` | `prev_policy_level` | Previous hop policy level |
| `0x09` | 1 | `uint8` | `mask_mode` | `0=SolidBlack`, `1=Mosaic`, `2=GaussianBlur`, `3=GenSwap` |
| `0x0A` | 4 | `uint32` | `seq` | Frame sequence index |
| `0x0E` | 4 | `uint32` | `gop_id` | GOP identifier |
| `0x12` | 8 | `uint64` | `mask_bm` | 64-block sensitive redaction bitmap (monotonic: `prev_mask_bm ⊆ mask_bm`) |
| `0x1A` | 8 | `uint64` | `prev_mask_bm` | Previous hop mask bitmap |
| `0x22` | 8 | `uint64` | `protected_bm` | Safety-critical obstacle protection bitmap (`mask_bm & protected_bm == 0`) |
| `0x2A` | 32 | `bytes[32]` | `root_hash` | Redactable Merkle tree root (SHA-256) |
| `0x4A` | 32 | `bytes[32]` | `gop_chain_hash` | `SHA256("P3GOP" || prev_chain || root_hash || seq || gop_id)` |
| `0x6A` | 16 | `bytes[16]` | `salts_seed` | Per-frame cryptographic salt seed |
| `0x7A` | 6 | `uint16[3]` | `counts` | `(n_helpers, helper_len_each, n_masked_leaves)` |
| `0x80` | var | `bytes[]` | `helpers` | Unmasked-only helper data (or strictly `0x00`-zeroed masked slots) |
| var | `32*M` | `bytes[]` | `masked_leaves` | Redacted Merkle leaf digests (`32 B` each) |
| var | 64 | `bytes[64]` | `content_sig` | Ed25519 signature over commitment header |
| var | 0 or 80 | `bytes[80]` | `tee_quote` | Optional (`16 B dev_id + 64 B Ed25519 TEE quote`); content blind-verify has veto power |

---

## 4. Generative Anonymization Zero-Knowledge Packet (`P6ZK` — 928 B Core / 1,024 B Quintuple)

Used for clear generative anonymization (AI face-swap / license-plate swap) over Ed25519 prime-order subgroup (`k = 32`, `L = 16`-bit range, `N = 64` unified Bulletproofs IPA).

### 4.1 Core Cryptographic Overhead (**Exact 928 Bytes**, `< 1 KB`)

| Offset | Size (B) | Field | Cryptographic Object |
|---:|---:|---|---|
| `0x000` | 32 | `C0` | Compressed Ed25519 Pedersen vector commitment to hidden original identity embedding `v0` |
| `0x020` | 832 | `pi_id` | Unified 64D Bulletproofs IPA proof (`log2(64) = 6` folding rounds: `L_i, R_i` curve points + blinded scalars) proving `<v0, v2> <= T_id` and `Delta = T_id - <v0, v2> in [0, 2^16 - 1]` |
| `0x360` | 64 | `sig_src` | Source-side Ed25519 root signature binding `(C0 || R_bg || mask_hash || seq || T_id)` |
| **Total** | **928 B** | **Core Crypto Packet** | **Zero original image & zero `v0` leakage** |

### 4.2 Complete Verifiable Quintuple (**Exact 1,024 Bytes**)

Appending the public target embedding and background Merkle root yields an exact 1 KB wire frame:

| Offset | Size (B) | Field | Description |
|---:|---:|---|---|
| `0x000` | 928 | `core_crypto` | `C0 (32 B) + pi_id (832 B) + sig_src (64 B)` |
| `0x3A0` | 64 | `v2_int16` | Public 32-D quantized target face embedding (`int16[32]`, little-endian) |
| `0x3E0` | 32 | `R_bg` | Redactable background Merkle root (SHA-256) |
| **Total** | **1,024 B** | **Full Quintuple** | Verifier re-extracts `u2_hat` from lossy payload and enforces Cauchy-Schwarz bound `||u2_hat - u2||_2 <= delta_enc` (`0.57`) |

---

## 5. Slotless Feature-Gateway Audit Packet (`P5SG` — 260 Bytes)

For edge-cloud split inference without transmitting 2D bounding boxes or placeholder slots (`0-Byte Slot`):

| Offset | Size (B) | Field | Description |
|---:|---:|---|---|
| `0x00` | 4 | `header` | Magic `"P5SG"` (`2 B`) + `version (1 B)` + `policy_id (1 B)` |
| `0x04` | 256 | `z_hat_fp16` | 128-D compressed split-inference feature vector (`float16[128]`), audited via deterministic 4-bound orthogonal-complement gate |
| **Total** | **260 B** | **Wire Payload** | **-94.31%** vs. slot-carrying feature packets (`4,568 B`) |
