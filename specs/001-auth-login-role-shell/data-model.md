# Data Model: BL-001 (Auth, Roles & Wave 1 Preview Shell)

Wave 1 persists no relational database tables (PostgreSQL/Alembic begins in `BL-002`/`BL-003`). All entities below are strongly typed in-memory / Pydantic / frontend models.

## 1. `Role` (Enum)

| Value | Display Name | Landing Route | Allowed Primary Routes |
| --- | --- | --- | --- |
| `design_engineer` | Design Engineer (Creator) | `/design-engineer/dashboard` | `/design-engineer/*` |
| `engineering_manager` | Engineering Manager / Lead Reviewer | `/manager/dashboard` | `/manager/*` |
| `chief_engineer` | Chief Engineer / CCB Approver | `/ccb/dashboard` | `/ccb/*` |

- **Validation**: Any account record containing a role outside this enum MUST be rejected during provider load.

## 2. `AccountRecord` (Backend Internal — never serialized with `password_hash`)

| Field | Type | Constraints | Notes |
| --- | --- | --- | --- |
| `username` | `str` | required, trimmed lowercase match, non-empty | Unique within provider directory |
| `password_hash` | `str` | Argon2id PHC string (`$argon2id$...`) | Never returned in API responses or logs |
| `role` | `Role` | enum value | Determines landing route & RBAC |
| `display_name` | `str` | derived from role/username if omitted | Displayed in app header |

- **Secret Manager JSON shape (`tarun-accounts`)**:
  ```json
  {
    "accounts": [
      { "username": "<username>", "password_hash": "<Argon2id hash>", "role": "<approved role>" }
    ]
  }
  ```

## 3. `UserProfile` (Public API Response)

| Field | Type | Notes |
| --- | --- | --- |
| `username` | `str` | Authenticated account username |
| `role` | `Role` | `design_engineer` \| `engineering_manager` \| `chief_engineer` |
| `display_name` | `str` | Human-readable name |
| `role_label` | `str` | Human-readable role title |
| `landing_route` | `str` | Default dashboard URL |
| `permissions` | `list[str]` | Capability flags (e.g., `ecr:upload`, `ecr:review`, `ccb:approve`, `rag:chat`, `cad:view`) |

## 4. `SessionToken` (Signed Cookie Payload)

| Field | Type | Constraints |
| --- | --- | --- |
| `jti` | `str` | UUIDv4 for logout revocation tracking |
| `sub` | `str` | Username |
| `role` | `Role` | Verified role at login time |
| `iat` | `int` | Issued-at Unix timestamp |
| `exp` | `int` | Expiry Unix timestamp (`iat + AUTH_SESSION_TTL_SECONDS`, default `28800`) |

- Cookie flags: `name="eca_session"`, `HttpOnly=True`, `SameSite="lax"`, `Secure=(APP_ENV=="development")`, `Path="/"`.

## 5. `LoginAttemptWindow` (In-Memory Throttler)

- Key: `(username.strip().lower(), client_ip)`
- Fields: `failures: list[float]` (timestamps within 300s), `cooldown_until: float | None`
- State transition:
  - 5th failure within 300s → set `cooldown_until = now + 60`, clear old timestamps.
  - While `now < cooldown_until` → reject immediately with `429`.
  - On successful login → delete key entry.

## 6. `InScopePart` (Canonical 6-Part Constant)

| `part_id` | `part_name` |
| --- | --- |
| `PART-AID-001` | Air Intake Duct |
| `PART-RSP-002` | Rear Spoiler |
| `PART-FSP-003` | Front Splitter |
| `PART-SSH-004` | Splash Shield |
| `PART-FGR-005` | Front Grille |
| `PART-SSK-006` | Side Skirt |

## 7. `LocalUploadReceipt` (Frontend Wave 1 Preview Only)

| Field | Type | Notes |
| --- | --- | --- |
| `id` | `str` | Client UUID |
| `file_name` | `str` | Original filename |
| `size_bytes` | `int` | Validated against 25 MB (50 MB for CAD) |
| `category` | `enum` | `ECR Document` \| `BOM File` \| `CAD Model` \| `Reference Doc` |
| `part_id` | `str` | Restricted to the 6 `InScopePart` IDs |
| `part_name` | `str` | Display label |
| `uploaded_at` | `str` | ISO timestamp |
| `status` | `str` | `"READY_LOCAL_PREVIEW"` (replaced by Wave 2 server status) |
