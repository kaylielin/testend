# TKU SignBridge integration

This project can serve the Claude-generated TKU SignBridge frontend through the
same SignAvatar backend API. The integration keeps the existing SignAvatar
recording format as the contract between the database, Google Drive, and the
3D avatar player.

## Run SignAvatar as the API server

For the TKU page opened directly from Finder (`file://`), allow the browser's
`Origin: null` requests:

```bash
uv run signavatar view recordings/caishen_dao.json --port 8000 --cors-origin "*"
```

`--cors-origin null` also works for direct double-click testing. Use
`--cors-origin "*"` only for local prototypes. For a deployed frontend or a dev
server, set it to the exact frontend origin, for example
`http://localhost:5173`.

Open the integrated page from the SignAvatar server:

```text
http://127.0.0.1:8000/signbridge.html
```

The original TKU static frontend can call the same API base:

```js
window.SIGNAVATAR_API_BASE = "http://127.0.0.1:8000/api";
```

## API routes

The original routes still work. The `/api/*` aliases are for external frontends:

| Route | Purpose |
|---|---|
| `GET /api/config` | API metadata and route map |
| `GET /api/lexicon` | word-level sign lexicon |
| `POST /api/translate` | Chinese text to TSL glosses |
| `GET /api/recordings/<name>` | local SignAvatar recording JSON |
| `GET /api/library` | analyzed local recordings |
| `POST /api/upload` | upload video and run MediaPipe extraction |
| `GET /api/extract/status` | extraction progress |
| `GET /api/drive/recordings/<file_id>` | fetch a public/shared Google Drive recording JSON and cache it |

## Database shape

Store large files in Google Drive or object storage. Store searchable metadata
in the cloud database.

```json
{
  "gloss": "謝謝",
  "text": "謝謝",
  "start": 1.23,
  "end": 2.4,
  "recording": "thanks.json",
  "recording_drive_file_id": "1abcDEF...",
  "video_drive_file_id": "1xyzUVW...",
  "source": "tku",
  "license": "..."
}
```

For 3D avatar generation, `recording_drive_file_id` should point to the
extracted SignAvatar recording JSON, not the raw sign-language video. Raw videos
can still live in Drive, but they must be extracted first with `signavatar
extract` or `POST /api/upload`.

## Frontend replacement points

In `manmanliang0622/TKU-TSL-Avatar-Project`, the current generation flow is in
`script.js`:

- `convertToSignOrder(sentence)`
- `updateGeneration()`
- `playAvatarSequence()`

Replace the sample lookup with:

```js
async function convertToSignOrder(sentence) {
  const res = await fetch(`${window.SIGNAVATAR_API_BASE}/translate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: sentence }),
  });
  if (!res.ok) throw new Error((await res.json()).error || "translate failed");
  return res.json();
}
```

For full 3D playback, reuse `web/composer.js` and `web/avatar3d.js`, or open the
integrated `signbridge.html` page and keep the TKU site as the public landing
page.
