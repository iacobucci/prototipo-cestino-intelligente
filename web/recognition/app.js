const cameraButton = document.querySelector('#camera');
const sampleButton = document.querySelector('#sample');
const photoInput = document.querySelector('#photo');
const video = document.querySelector('#video');
const canvas = document.querySelector('#preview');
const placeholder = document.querySelector('#placeholder');
const status = document.querySelector('#status');
const list = document.querySelector('#detections');
const frame = document.createElement('canvas');

const objectNames = {
  bag: 'Sacchetto', bottle: 'Bottiglia', can: 'Lattina', cap: 'Tappo',
  cup: 'Bicchiere', film: 'Pellicola', 'other plastic': 'Oggetto in plastica',
  paper: 'Pezzo di carta', receipt: 'Scontrino',
};
const materialNames = { paper: 'carta', plastic: 'plastica', glass: 'vetro', metal: 'metallo' };
const frameInterval = 350;
let generation = 0;
let cameraRunning = false;
let timer;
let pending = Promise.resolve();

function stopCamera() {
  cameraRunning = false;
  clearTimeout(timer);
  video.srcObject?.getTracks().forEach(track => track.stop());
  video.srcObject = null;
  cameraButton.textContent = 'Avvia fotocamera';
  return ++generation;
}

function draw(detections) {
  canvas.width = frame.width;
  canvas.height = frame.height;
  canvas.getContext('2d').drawImage(frame, 0, 0);
  canvas.hidden = false;
  placeholder.hidden = true;
  const context = canvas.getContext('2d');
  const fontSize = Math.max(12, Math.round(canvas.width / 42));
  context.font = `600 ${fontSize}px "Segoe UI", sans-serif`;
  context.lineWidth = Math.max(2, fontSize / 6);
  list.replaceChildren();

  for (const { obj, mat, box, score } of detections) {
    const [left, top, right, bottom] = box;
    const x = left * canvas.width;
    const y = top * canvas.height;
    const color = mat === 'paper' ? '#7dd3fc' : mat === 'plastic' ? '#fde047' : '#76ddcd';
    const title = `${objectNames[obj] ?? obj} · ${materialNames[mat] ?? mat}`;
    const labelWidth = Math.min(canvas.width, context.measureText(title).width + 12);
    const labelX = Math.min(x, canvas.width - labelWidth);
    const labelY = Math.max(0, y - fontSize - 8);
    context.strokeStyle = color;
    context.strokeRect(x, y, (right - left) * canvas.width, (bottom - top) * canvas.height);
    context.fillStyle = color;
    context.fillRect(labelX, labelY, labelWidth, fontSize + 8);
    context.fillStyle = '#08111d';
    context.fillText(title, labelX + 6, labelY + fontSize, labelWidth - 12);

    const row = document.createElement('li');
    const name = document.createElement('span');
    const confidence = document.createElement('span');
    name.textContent = title;
    confidence.className = 'score';
    confidence.textContent = `${Math.round(score * 100)}%`;
    row.append(name, confidence);
    list.append(row);
  }
}

function showStatus(message) {
  if (status.textContent !== message) status.textContent = message;
}

function clearPreview() {
  canvas.hidden = true;
  placeholder.hidden = false;
  list.replaceChildren();
}

async function analyze(source, width, height, session) {
  const run = pending.then(async () => {
    if (session !== generation) return;
    const scale = Math.min(1, 960 / Math.max(width, height));
    frame.width = Math.max(1, Math.round(width * scale));
    frame.height = Math.max(1, Math.round(height * scale));
    frame.getContext('2d').drawImage(source, 0, 0, frame.width, frame.height);
    const blob = await new Promise(resolve => frame.toBlob(resolve, 'image/jpeg', 0.9));
    if (!blob) throw new Error('Impossibile preparare l’immagine.');
    if (session !== generation) return;
    const response = await fetch('/api/recognize', {
      method: 'POST', body: blob, signal: AbortSignal.timeout(10_000),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    if (session !== generation) return;
    draw(result.detections);
    const count = result.detections.length;
    showStatus(count === 0 ? 'Nessun oggetto rilevato' : count === 1 ? '1 rilevamento' : `${count} rilevamenti`);
  });
  pending = run.catch(() => {});
  return run;
}

async function analyzePhoto(load) {
  const session = stopCamera();
  clearPreview();
  showStatus('Analisi in corso…');
  try {
    const bitmap = await createImageBitmap(await load());
    try {
      await analyze(bitmap, bitmap.width, bitmap.height, session);
    } finally {
      bitmap.close();
    }
  } catch (error) {
    if (session === generation) showStatus(`Errore foto · ${error.message}`);
  }
}

async function capture(session, previousTime = -1) {
  if (session !== generation) return;
  const mediaTime = video.currentTime;
  try {
    if (video.readyState >= 2 && mediaTime !== previousTime) {
      await analyze(video, video.videoWidth, video.videoHeight, session);
      previousTime = mediaTime;
    }
  } catch (error) {
    if (session === generation) showStatus(`Errore analisi · ${error.message}`);
  }
  if (session === generation) timer = setTimeout(() => capture(session, previousTime), frameInterval);
}

cameraButton.addEventListener('click', async () => {
  const wasRunning = cameraRunning;
  const session = stopCamera();
  if (wasRunning) {
    showStatus('Fotocamera ferma');
    return;
  }
  cameraRunning = true;
  clearPreview();
  cameraButton.textContent = 'Ferma fotocamera';
  showStatus('Apertura fotocamera…');
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: 'environment' }, width: { ideal: 960 } },
      audio: false,
    });
    if (session !== generation) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    stream.getVideoTracks()[0].addEventListener('ended', () => {
      if (session === generation) {
        stopCamera();
        showStatus('Connessione alla fotocamera interrotta');
      }
    }, { once: true });
    video.srcObject = stream;
    await video.play();
    capture(session);
  } catch (error) {
    if (session === generation) {
      stopCamera();
      showStatus(`Errore fotocamera · ${error.message}`);
    }
  }
});

photoInput.addEventListener('change', () => {
  const [file] = photoInput.files;
  if (file) analyzePhoto(() => file);
  photoInput.value = '';
});

sampleButton.addEventListener('click', () => analyzePhoto(async () => {
  const response = await fetch('/sample');
  if (!response.ok) throw new Error('Immagine di esempio non disponibile.');
  return response.blob();
}));

window.addEventListener('pagehide', stopCamera);
