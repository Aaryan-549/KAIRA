/**
 * Push-to-talk client for the KAIRA voice service.
 *
 * Strictly additive: if the service is not running, `probe()` returns false and
 * nothing is ever rendered. The four-tile showcase must work unchanged without
 * it — KAIRA can never break the exhibit.
 *
 * Push-to-talk, not open-mic: a fair hall destroys voice-activity detection,
 * and a button also removes any need for a wake word.
 */

const SERVICE = 'http://127.0.0.1:8770';

// Screen tint per state, so the 3D robot reacts while you talk to it.
const STATE_COLOR = {
  idle:      0x4da6ff,
  listening: 0x4ade80,
  thinking:  0xf5a524,
  speaking:  0x4da6ff,
};

const STATE_LABEL = {
  idle:      'Hold to ask',
  listening: 'Listening — release to send',
  thinking:  'Thinking…',
  speaking:  'Speaking…',
};

export async function probe(timeoutMs = 1500) {
  try {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), timeoutMs);
    const res = await fetch(`${SERVICE}/health`, { signal: ctl.signal });
    clearTimeout(t);
    if (!res.ok) return null;
    const h = await res.json();
    return h.ready ? h : null;
  } catch {
    return null;   // service absent — expected, not an error
  }
}

export function createVoice({ kairaTile }) {
  let state = 'idle';
  let recorder = null;
  let chunks = [];
  let audioEl = null;

  // Find the tagged screen panel so we can tint it.
  let screenMat = null;
  kairaTile?.obj?.traverse?.(o => {
    if (o.userData?.role === 'kairaScreen') screenMat = o.material;
  });
  const baseEmissive = screenMat ? screenMat.emissive.getHex() : null;

  const els = {};

  function setState(next) {
    state = next;
    if (els.btn) {
      els.btn.dataset.state = next;
      els.btn.textContent = STATE_LABEL[next];
      els.btn.disabled = next === 'thinking';
    }
    if (screenMat) {
      screenMat.emissive.setHex(STATE_COLOR[next] ?? baseEmissive);
      screenMat.emissiveIntensity = next === 'idle' ? 0.62 : 0.95;
    }
  }

  function say(text, who) {
    if (!els.log) return;
    const p = document.createElement('p');
    p.className = `voice-line voice-${who}`;
    p.textContent = text;
    els.log.appendChild(p);
    els.log.scrollTop = els.log.scrollHeight;
  }

  async function start() {
    if (state !== 'idle') return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      chunks = [];
      recorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });
      recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      recorder.onstop = () => {
        stream.getTracks().forEach(t => t.stop());
        send(new Blob(chunks, { type: 'audio/webm' }));
      };
      recorder.start();
      setState('listening');
    } catch (e) {
      say('Microphone unavailable.', 'sys');
      setState('idle');
    }
  }

  function stop() {
    if (state !== 'listening' || !recorder) return;
    setState('thinking');
    recorder.stop();
    recorder = null;
  }

  async function send(blob) {
    // Too short to be speech — almost always an accidental tap.
    if (blob.size < 2000) { setState('idle'); return; }
    try {
      const res = await fetch(`${SERVICE}/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/octet-stream' },
        body: blob,
      });
      const data = await res.json();

      if (data.question) say(data.question, 'you');
      say(data.answer || 'Sorry, something went wrong.', 'kaira');

      if (data.audio) {
        setState('speaking');
        audioEl = new Audio(`data:${data.audio_mime || 'audio/wav'};base64,${data.audio}`);
        audioEl.onended = () => setState('idle');
        audioEl.onerror = () => setState('idle');
        await audioEl.play().catch(() => setState('idle'));
      } else {
        setState('idle');
      }
    } catch (e) {
      say('KAIRA is not responding.', 'sys');
      setState('idle');
    }
  }

  /** Stop any in-flight speech — called when the detail panel closes. */
  function cancel() {
    try { audioEl?.pause(); } catch {}
    audioEl = null;
    if (recorder) { try { recorder.stop(); } catch {} recorder = null; }
    setState('idle');
  }

  /** Build the UI into the detail panel. Called only for the KAIRA project. */
  function mount(container) {
    // mountDetail() rewrites innerHTML on every open, so a stale widget cannot
    // survive — but guard anyway: re-opening the tile must never stack copies.
    if (container.querySelector('#voice')) return;

    const wrap = document.createElement('div');
    wrap.id = 'voice';
    wrap.innerHTML = `
      <h2>Ask KAIRA</h2>
      <p class="voice-hint">Ask about Thapar Institute or about KAIRA.</p>
      <button id="voice-btn" type="button" data-state="idle">Hold to ask</button>
      <div id="voice-log"></div>`;
    container.prepend(wrap);

    els.btn = wrap.querySelector('#voice-btn');
    els.log = wrap.querySelector('#voice-log');

    // Pointer events cover mouse and touch with one path.
    els.btn.addEventListener('pointerdown', e => { e.preventDefault(); start(); });
    els.btn.addEventListener('pointerup', e => { e.preventDefault(); stop(); });
    els.btn.addEventListener('pointerleave', () => { if (state === 'listening') stop(); });
    els.btn.addEventListener('pointercancel', () => { if (state === 'listening') stop(); });

    setState('idle');
  }

  return { mount, cancel, get state() { return state; } };
}
