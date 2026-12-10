# ADR 0010 — Physical frames and private Immich references

Status: Accepted for M5.1

Frames have stable UUIDs and explicit position labels unique within a roll. Nonsequential positions are supported. Registering a frame never assumes a frame count. Optional format, orientation, structured exposure, primary project and physical negative association stay unknown until supplied. The archive association must belong to the same roll.

Media records reference exactly one frame or calibration object. Multiple assets can belong to a frame. Immich owns permanent media. Argent stores references, filenames, MIME types, known SHA-1 checksums, status and selected metadata.

## Verified contract

The adapter targets exactly Immich v3.4.2 and checks the running version before media operations. A mismatch fails closed. Operations use the official versioned contract for server version, current account, asset details, thumbnails/previews, checksum preflight and multipart upload. Creation and modification timestamps are explicitly reported. The v3 upload uses no legacy device fields.

- [OpenAPI v3.4.2](https://github.com/immich-app/immich/blob/v3.4.2/open-api/immich-openapi-specs.json)
- [Media service and duplicate handling](https://github.com/immich-app/immich/blob/v3.4.2/server/src/services/asset-media.service.ts)
- [Checksum decoding](https://github.com/immich-app/immich/blob/v3.4.2/server/src/utils/request.ts)

IMMICH_API_KEY is a backend secret. ARGENT_IMMICH_URL contains the canonical server origin. Redirects are rejected. Raster preview types are allowlisted and responses use private, no-store caching. Connection diagnostics verify the version and account authentication without returning account data.

## Access boundary

Every photography API route requires a separate bearer token. Frontend server code forwards it. The operator password creates an eight-hour signed HttpOnly SameSite cookie. HTTPS enables Secure cookies. Token rotation invalidates sessions. Preview routes accept local association UUIDs and recheck access upstream.

This boundary covers the photographic workspace. Earlier modules retain their trusted-development access model and need application-wide authentication before external exposure.

## Integrity and recovery

Ingestion records pending, uploaded, verified and failed states. A client UUID binds an attempt to its target and metadata. Originals stream into bounded staging under generated names. Partial writes are separate from complete files. A private temporary volume retains failed attempts across container recreation.

Checksum preflight reconciles already-uploaded originals before sending bytes. Upload acknowledgement is persisted before verification. Immich must confirm the original SHA-1 checksum before verified is committed and the staged original is deleted. A lost acknowledgement can be recovered through checksum preflight. Row locks serialize retries. Failure and checksum mismatches retain the original.

One remote asset has one canonical physical association. Duplicate ingestion for the same target and role records reconciliation to that association. Conflicting associations fail with the original retained. Detaching preserves the frame and remote asset. Failed staging is never automatically pruned.

## Migration and limits

Migration 0009 adds frames, calibration objects and media references with foreign keys and uniqueness constraints. Existing rolls and archive positions carry forward.

The UI records one primary project and exposure index. Additional typed exposure fields are available through the API. Frame metadata is currently registered at creation. Calibration workflows are available through the private API. Ingestion is operator-driven. Browser uploads default to 512 MiB. The per-file staging limit does not replace operator monitoring of free disk space.

Live verification covers server version and account authentication. Uploads, previews, retries and reconciliation were tested with mocks and isolated synthetic fixtures. No synthetic images were uploaded to the live archive.
