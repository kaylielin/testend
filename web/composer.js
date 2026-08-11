/* Sign composer core: text → gloss tokens → stitched recording frames.
 *
 * Shared by viewer.html (compose panel) and generate.html (dedicated page).
 * Plain script exposing window.Composer; no DOM access in here.
 */
"use strict";

(() => {
  const COMPOSE_FPS = 30;
  const recordingCache = {}; // recording URL → parsed json
  let apiBase = (window.SIGNAVATAR_API_BASE || "").replace(/\/+$/, "");

  function setApiBase(base) {
    apiBase = String(base || "").replace(/\/+$/, "");
  }

  function apiUrl(path) {
    if (/^https?:\/\//.test(path)) return path;
    const clean = path.replace(/^\/+/, "");
    return apiBase ? `${apiBase}/${clean}` : clean;
  }

  async function loadLexicon() {
    const res = await fetch(apiUrl("lexicon"), { cache: "no-store" });
    return res.ok ? res.json() : {};
  }

  async function translate(text) {
    const res = await fetch(apiUrl("translate"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    if (!res.ok) throw new Error((await res.json()).error || `translate ${res.status}`);
    return res.json();
  }

  /* greedy longest-match segmentation against lexicon keys (spaces also split) */
  function tokenize(text, lexicon) {
    const tokens = [], unknown = [];
    for (const chunk of text.trim().split(/[\s,，。.!！?？]+/).filter(Boolean)) {
      let i = 0;
      while (i < chunk.length) {
        let matched = null;
        for (let len = chunk.length - i; len >= 1; len--) {
          const cand = chunk.slice(i, i + len);
          if (lexicon[cand]) { matched = cand; break; }
        }
        if (matched) { tokens.push(matched); i += matched.length; }
        else { unknown.push(chunk[i]); i += 1; }
      }
    }
    return { tokens, unknown };
  }

  function recordingUrlForEntry(entry) {
    if (typeof entry === "string") return apiUrl(`recordings/${encodeURIComponent(entry)}`);
    if (entry.recording_url) return apiUrl(entry.recording_url);
    const driveId =
      entry.recording_drive_file_id || entry.recordingDriveFileId || entry.drive_file_id;
    if (driveId) return apiUrl(`drive/recordings/${encodeURIComponent(driveId)}`);
    return apiUrl(`recordings/${encodeURIComponent(entry.recording)}`);
  }

  async function fetchRecordingByName(name) {
    return fetchRecordingForEntry(name);
  }

  async function fetchRecordingForEntry(entry) {
    const url = recordingUrlForEntry(entry);
    if (recordingCache[url]) return recordingCache[url];
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error(`recording ${url} not found`);
    return (recordingCache[url] = await res.json());
  }

  function sliceSegment(recording, start, end) {
    return recording.frames.filter(f => f.timestamp >= start && f.timestamp <= end);
  }

  function lerp3(a, b, k) {
    return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
  }

  /* interpolate two frames (for the cross-fade between stitched signs) */
  function blendFrame(a, b, k) {
    const hands = [];
    for (const side of ["Left", "Right"]) {
      const ha = a.hands.find(h => h.handedness === side);
      const hb = b.hands.find(h => h.handedness === side);
      if (ha && hb)
        hands.push({
          handedness: side,
          score: Math.min(ha.score, hb.score),
          landmarks: ha.landmarks.map((p, i) => lerp3(p, hb.landmarks[i], k)),
          world_landmarks: ha.world_landmarks.map((p, i) => lerp3(p, hb.world_landmarks[i], k)),
        });
      else if (ha || hb) {
        const h = k < 0.5 ? ha : hb;
        if (h) hands.push(h);
      }
    }
    let pose = null;
    if (a.pose && b.pose)
      pose = {
        landmarks: a.pose.landmarks.map((p, i) => lerp3(p, b.pose.landmarks[i], k)),
        world_landmarks: a.pose.world_landmarks.map((p, i) => lerp3(p, b.pose.world_landmarks[i], k)),
        visibility: a.pose.visibility.map((v, i) => Math.min(v, b.pose.visibility[i])),
      };
    else pose = k < 0.5 ? a.pose : b.pose;
    let face = null;
    if (a.face && b.face) {
      const keys = new Set([...Object.keys(a.face.blendshapes), ...Object.keys(b.face.blendshapes)]);
      face = { blendshapes: {} };
      for (const key of keys) {
        const va = a.face.blendshapes[key] || 0, vb = b.face.blendshapes[key] || 0;
        face.blendshapes[key] = va + (vb - va) * k;
      }
    } else face = k < 0.5 ? a.face : b.face;
    return { hands, pose, face };
  }

  /* trim leading/trailing low-motion (neutral/idle) frames from a segment.
     Wrist speed in normalized image units/sec; a hand appearing or vanishing
     counts as activity so we never cut into the actual sign. Trim is capped
     at 25% of the segment (max 0.8s) per side and keeps ≥5 frames. */
  function trimNeutral(seg) {
    if (seg.length < 8) return seg;
    const activity = [];
    for (let i = 1; i < seg.length; i++) {
      let a = 0;
      const dt = Math.max(1e-3, seg[i].timestamp - seg[i - 1].timestamp);
      for (const side of ["Left", "Right"]) {
        const h1 = seg[i - 1].hands.find(h => h.handedness === side);
        const h2 = seg[i].hands.find(h => h.handedness === side);
        if (h1 && h2) {
          const [x1, y1] = h1.landmarks[0], [x2, y2] = h2.landmarks[0];
          a = Math.max(a, Math.hypot(x2 - x1, y2 - y1) / dt);
        } else if (h1 || h2) {
          a = Math.max(a, 1);  // hand entering/leaving frame = activity
        }
      }
      activity.push(a);
    }
    const THRESH = 0.12;
    const dur = seg[seg.length - 1].timestamp - seg[0].timestamp;
    const maxTrim = Math.min(0.8, dur * 0.25);
    let s = 0;
    while (s < activity.length && activity[s] < THRESH &&
           seg[s + 1].timestamp - seg[0].timestamp <= maxTrim) s++;
    let e = seg.length - 1;
    while (e > s + 1 && activity[e - 1] < THRESH &&
           seg[seg.length - 1].timestamp - seg[e - 1].timestamp <= maxTrim) e--;
    const out = seg.slice(s, e + 1);
    return out.length >= 5 ? out : seg;
  }

  /* transition length scales with how far the hands must travel (epenthesis) */
  function wristDistance(a, b) {
    let sum = 0, n = 0;
    for (const side of ["Left", "Right"]) {
      const ha = a.hands.find(h => h.handedness === side);
      const hb = b.hands.find(h => h.handedness === side);
      if (ha && hb) {
        const [ax, ay] = ha.landmarks[0], [bx, by] = hb.landmarks[0];
        sum += Math.hypot(bx - ax, by - ay);
        n++;
      }
    }
    return n ? sum / n : 0.25;
  }

  function blendSeconds(a, b) {
    return Math.min(0.55, Math.max(0.12, 0.12 + wristDistance(a, b) * 0.9));
  }

  /* non-manual markers: brows carry the question, a headshake carries negation */
  const NEG_GLOSSES = new Set(["沒辦法", "沒有", "不要", "別", "不會", "不能", "不行", "不"]);

  function applyNMM(frames, tags, tokens) {
    if (!tags || !frames.length) return;
    const lastTok = tokens[tokens.length - 1];
    if (tags.question === "yesno" || tags.question === "wh") {
      for (const f of frames) {
        if (f._tok !== lastTok) continue;
        const bs = { ...((f.face && f.face.blendshapes) || {}) };  // copy: frames share cached objects
        if (tags.question === "yesno") {
          bs.browInnerUp = Math.max(bs.browInnerUp || 0, 0.7);
          bs.browOuterUpLeft = Math.max(bs.browOuterUpLeft || 0, 0.5);
          bs.browOuterUpRight = Math.max(bs.browOuterUpRight || 0, 0.5);
        } else {
          bs.browDownLeft = Math.max(bs.browDownLeft || 0, 0.7);
          bs.browDownRight = Math.max(bs.browDownRight || 0, 0.7);
        }
        f.face = { blendshapes: bs };
      }
    }
    if (tags.negation) {
      const negTok = tokens.filter(tok => NEG_GLOSSES.has(tok)).pop() || lastTok;
      for (const f of frames) {
        if (f._tok !== negTok || !f.pose) continue;
        const dx = 0.03 * Math.sin(2 * Math.PI * 3 * f.timestamp);  // ~3Hz headshake
        const pose = {  // copy before mutating: pose arrays are shared with the cache
          landmarks: f.pose.landmarks.map(p => [...p]),
          world_landmarks: f.pose.world_landmarks.map(p => [...p]),
          visibility: f.pose.visibility,
        };
        for (const idx of [0, 7, 8]) {  // nose + both ears → head yaw
          if (pose.landmarks[idx]) pose.landmarks[idx][0] += dx;
          if (pose.world_landmarks[idx]) pose.world_landmarks[idx][0] += dx;
        }
        f.pose = pose;
      }
    }
  }

  /* tokens (+ NMM tags) → a composed recording object, ready for playback */
  async function build(tokens, lexicon, tags = null) {
    const frames = [];
    let t = 0;
    let src = null;
    let prevLast = null;

    for (const name of tokens) {
      const entry = lexicon[name];
      if (!entry) continue;
      const recording = await fetchRecordingForEntry(entry);
      if (!src) src = recording;
      const seg = trimNeutral(sliceSegment(recording, entry.start, entry.end));
      if (!seg.length) continue;

      if (prevLast) {  // cross-fade into this sign, longer when hands travel farther
        const n = Math.round(blendSeconds(prevLast, seg[0]) * COMPOSE_FPS);
        for (let i = 1; i <= n; i++) {
          const k = i / (n + 1);
          const bf = blendFrame(prevLast, seg[0], k);
          frames.push({ index: frames.length, timestamp: t, _tok: name, ...bf });
          t += 1 / COMPOSE_FPS;
        }
      }
      const t0 = seg[0].timestamp;
      for (const f of seg) {
        frames.push({ ...f, index: frames.length, timestamp: t + (f.timestamp - t0), _tok: name });
      }
      t += seg[seg.length - 1].timestamp - t0 + 1 / COMPOSE_FPS;
      prevLast = seg[seg.length - 1];
    }

    if (!frames.length) return null;
    applyNMM(frames, tags, tokens);
    for (const f of frames) delete f._tok;
    return {
      version: src.version,
      label: tokens.join(" "),
      fps: COMPOSE_FPS,
      source_width: src.source_width,
      source_height: src.source_height,
      created_at: src.created_at,
      frames,
    };
  }

  window.Composer = {
    COMPOSE_FPS,
    setApiBase,
    apiUrl,
    loadLexicon,
    translate,
    tokenize,
    fetchRecordingByName,
    fetchRecordingForEntry,
    recordingUrlForEntry,
    sliceSegment,
    blendFrame,
    blendSeconds,
    applyNMM,
    build,
  };
})();
