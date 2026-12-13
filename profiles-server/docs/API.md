# Profiles Server API

Base URL: `https://<username>.pythonanywhere.com` · JSON · errors are always `{"error": "..."}`

Authorized endpoints need the header `Authorization: Bearer <token>`.

## Auth

### `POST /api/auth/register`
```json
{ "email": "anna@example.com", "display_name": "Anna", "password": "secret123" }
```
`201`
```json
{ "token": "…", "user": { "id": 1, "email": "anna@example.com", "display_name": "Anna", "created_at": "2026-12-13T10:00:00+00:00" } }
```
Errors: `400` invalid email / password shorter than 8 / empty name, `409` email already used

### `POST /api/auth/login`
```json
{ "email": "anna@example.com", "password": "secret123" }
```
`200` same as register. Errors: `401` wrong email or password

### `POST /api/auth/logout`
`200 { "message": "Logged out" }`. The token stops working.

### `GET /api/auth/me`
`200`
```json
{
  "user": { "id": 1, "email": "anna@example.com", "display_name": "Anna", "created_at": "…" },
  "backup": { "revision": 12, "updated_at": "…", "persons": 5, "groups": 3, "fields": 4 }
}
```

## Sync

### `GET /api/sync/status`
`200 { "revision": 12, "updated_at": "2026-12-13T10:05:00+00:00" }`

### `POST /api/sync/push`
```json
{
  "blocks": [
    {
      "id": "6f1c…-uuid",
      "device_id": "pixel-7-abc",
      "last_change_at": 1765620300000,
      "ops": [
        { "op": "upsert", "kind": "person", "id": "a3e9…-uuid", "data": { "first_name": "Anna", "surname": "Ivanova", "group_id": "…" } },
        { "op": "delete", "kind": "group", "id": "b71d…-uuid" }
      ]
    }
  ]
}
```
* `id` – block UUID made by the phone. Sending the same block again is ignored
* `last_change_at` – time of the block's last change, milliseconds since 1970
* `kind` – `group`, `field` or `person`
* `upsert` replaces the whole record with `data`; `delete` removes it

`200 { "revision": 13, "updated_at": "…", "accepted": 1 }`. Errors: `400` malformed block

### `GET /api/sync/pull?since=<revision>`
If `since` equals the current revision: `200 { "revision": 13, "updated_at": "…", "changed": false }`

Otherwise:
```json
{
  "revision": 13, "updated_at": "…", "changed": true,
  "groups":  [ { "id": "…", "name": "Friends", "is_default": false } ],
  "fields":  [ { "id": "…", "name": "Facts", "type": "TEXT", "deletable": false, "position": 0 } ],
  "persons": [ { "id": "…", "first_name": "Anna", "surname": "Ivanova", "photo": "<sha256>", "values": { "<field id>": "Loves cats" } } ]
}
```
The server stores records exactly as the phone sends them.

## Photos

### `POST /api/photos/missing`
`{ "hashes": ["<sha256>", …] }` → `200 { "missing": ["<sha256>"] }`

### `PUT /api/photos/<sha256>`
Body: the JPEG bytes (`Content-Type: image/jpeg`), max 1 MB, sha256 of the bytes must equal the URL.
`201 { "id": "<sha256>" }`. Errors: `400` not a JPEG / hash mismatch, `413` too large

### `GET /api/photos/<sha256>`
`200` JPEG. Errors: `404` not found

## Status codes

* `200` OK
* `201` Created
* `400` Invalid data
* `401` Missing, invalid or ended session / wrong email or password
* `404` Not found
* `405` Method not allowed
* `409` Email already used
* `413` Too large
* `500` Server error
* `503` Database unavailable
