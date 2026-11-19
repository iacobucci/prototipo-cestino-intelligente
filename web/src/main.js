/**
 * Main Web Application Controller for Cestino Intelligente.
 * Handles Camera feed, client ML inference, Panic Buttons, and Arduino link.
 */

import { WasteClassifier } from './classifier.js';
import {
  fetchServerStatus,
  triggerSort,
  triggerPanic,
  sendServoCommand,
  setZeroAngle,
  fetchZeroAngle
} from './api.js';

// DOM Elements
const videoEl = document.getElementById('cameraFeed');
const camSuspendedOverlayEl = document.getElementById('camSuspendedOverlay');
const cameraSelectBtn = document.getElementById('btnSwitchCam');
const toggleCamBtn = document.getElementById('btnToggleCam');
const toggleAiBtn = document.getElementById('btnToggleAi');

const toggleArmBtn = document.getElementById('btnToggleArm');
const armIconEl = document.getElementById('armIcon');
const armStatusTextEl = document.getElementById('armStatusText');
const armDescriptionEl = document.getElementById('armDescription');

const btnPanicPaper = document.getElementById('btnPanicPaper');
const btnPanicPlastic = document.getElementById('btnPanicPlastic');
const btnPanicReset = document.getElementById('btnPanicReset');
const labelPanicPaper = document.getElementById('labelPanicPaper');
const labelPanicPlastic = document.getElementById('labelPanicPlastic');
const labelPanicReset = document.getElementById('labelPanicReset');

// Calibration DOM Elements
const badgeZeroAngle = document.getElementById('badgeZeroAngle');
const valZeroSlider = document.getElementById('valZeroSlider');
const sliderZero = document.getElementById('sliderZero');
const btnStepMinus5 = document.getElementById('btnStepMinus5');
const btnStepMinus1 = document.getElementById('btnStepMinus1');
const btnStepPlus1 = document.getElementById('btnStepPlus1');
const btnStepPlus5 = document.getElementById('btnStepPlus5');

const previewPaperAngle = document.getElementById('previewPaperAngle');
const previewZeroAngle = document.getElementById('previewZeroAngle');
const previewPlasticAngle = document.getElementById('previewPlasticAngle');

const btnTestZero = document.getElementById('btnTestZero');
const btnSaveZero = document.getElementById('btnSaveZero');
const btnResetDefaultZero = document.getElementById('btnResetDefaultZero');

const statusBadgeEl = document.getElementById('statusBadge');
const paperBarEl = document.getElementById('barPaper');
const plasticBarEl = document.getElementById('barPlastic');
const emptyBarEl = document.getElementById('barEmpty');
const paperValEl = document.getElementById('valPaper');
const plasticValEl = document.getElementById('valPlastic');
const emptyValEl = document.getElementById('valEmpty');

const thresholdSlider = document.getElementById('sliderThreshold');
const thresholdValEl = document.getElementById('valThreshold');

const arduinoStatusEl = document.getElementById('arduinoStatus');
const servoAngleEl = document.getElementById('servoAngle');
const logConsoleEl = document.getElementById('logConsole');

// App state
let isAiActive = true;
let isCameraSuspended = false;
let isMotorArmed = true;
let currentFacingMode = 'environment';
let isRunningInference = false;
let audioCtx = null;

// Zero and Rotation Reference (Default 90°, Delta 70°)
const ROTATION_DELTA = 70;
let currentZero = 90;
let previewZero = 90;
let hasSyncedInitialZero = false;

// Instantiate ML classifier
const classifier = new WasteClassifier({
  confidenceThreshold: 0.80,
  requiredStableFrames: 3,
  cooldownMs: 4000
});

// Sound feedback using Web Audio API
function playBeep(freq = 880, duration = 0.15) {
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === 'suspended') audioCtx.resume();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = 'sine';
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(0.2, audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + duration);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start();
    osc.stop(audioCtx.currentTime + duration);
  } catch (e) {
    // Audio context may require initial user click
  }
}

function appendLog(msg, type = 'info') {
  const time = new Date().toLocaleTimeString();
  const line = document.createElement('div');
  line.className = `log-line log-${type}`;
  line.textContent = `[${time}] ${msg}`;
  logConsoleEl.appendChild(line);
  logConsoleEl.scrollTop = logConsoleEl.scrollHeight;
}

// Zero angle mathematical derivations
function calcPaperAngle(zero) {
  return Math.max(0, Math.min(180, zero - ROTATION_DELTA));
}

function calcPlasticAngle(zero) {
  return Math.max(0, Math.min(180, zero + ROTATION_DELTA));
}

function updateZeroPreview(val) {
  previewZero = Math.max(50, Math.min(130, val));
  if (sliderZero) sliderZero.value = previewZero;
  if (valZeroSlider) valZeroSlider.textContent = `${previewZero}°`;
  if (previewZeroAngle) previewZeroAngle.textContent = `${previewZero}°`;
  if (previewPaperAngle) previewPaperAngle.textContent = `${calcPaperAngle(previewZero)}°`;
  if (previewPlasticAngle) previewPlasticAngle.textContent = `${calcPlasticAngle(previewZero)}°`;
}

function applyZeroConfiguration(val, notify = false) {
  currentZero = Math.max(50, Math.min(130, val));
  updateZeroPreview(currentZero);
  if (badgeZeroAngle) badgeZeroAngle.textContent = `${currentZero}°`;
  if (labelPanicPaper) labelPanicPaper.textContent = `Inclina Sinistra (${calcPaperAngle(currentZero)}°)`;
  if (labelPanicPlastic) labelPanicPlastic.textContent = `Inclina Destra (${calcPlasticAngle(currentZero)}°)`;
  if (labelPanicReset) labelPanicReset.textContent = `🔄 CENTRA PIATTO (${currentZero}°)`;

  try {
    localStorage.setItem('cestino_zero_angle', currentZero.toString());
  } catch (e) {}

  if (notify) {
    appendLog(`✅ Riferimento Zero salvato a ${currentZero}°. Rotazione Carta: ${calcPaperAngle(currentZero)}°, Plastica: ${calcPlasticAngle(currentZero)}°`, 'success');
  }
}

// Calibration Slider & Buttons Listeners
if (sliderZero) {
  sliderZero.addEventListener('input', (e) => {
    updateZeroPreview(Number(e.target.value));
  });
}

function adjustZeroStep(delta) {
  updateZeroPreview(previewZero + delta);
}

if (btnStepMinus5) btnStepMinus5.addEventListener('click', () => adjustZeroStep(-5));
if (btnStepMinus1) btnStepMinus1.addEventListener('click', () => adjustZeroStep(-1));
if (btnStepPlus1) btnStepPlus1.addEventListener('click', () => adjustZeroStep(1));
if (btnStepPlus5) btnStepPlus5.addEventListener('click', () => adjustZeroStep(5));

if (btnTestZero) {
  btnTestZero.addEventListener('click', async () => {
    if (!isMotorArmed) {
      playBeep(330, 0.2);
      appendLog('⚠️ Test bloccato: Attuazione motore DISARMATA. Riattiva "MOTORE: ARMATO" per muovere il piatto.', 'warn');
      return;
    }
    playBeep(700, 0.15);
    appendLog(`🎯 Allineamento piatto a ${previewZero}° per verifica visiva...`, 'info');
    const res = await sendServoCommand('ANGLE', previewZero);
    appendLog(`Risposta allineamento (${previewZero}°): ${JSON.stringify(res)}`, res.success ? 'success' : 'error');
  });
}

if (btnSaveZero) {
  btnSaveZero.addEventListener('click', async () => {
    playBeep(880, 0.2);
    appendLog(`💾 Invio e salvataggio riferimento zero (${previewZero}°)...`, 'info');
    const res = await setZeroAngle(previewZero);
    if (res.success) {
      applyZeroConfiguration(previewZero, true);
    } else {
      appendLog(`[-] Errore salvataggio zero: ${res.error || 'Server error'}`, 'error');
    }
  });
}

if (btnResetDefaultZero) {
  btnResetDefaultZero.addEventListener('click', async () => {
    playBeep(520, 0.15);
    appendLog('↺ Ripristino riferimento zero predefinito a 90°...', 'info');
    const res = await setZeroAngle(90);
    if (res.success) {
      applyZeroConfiguration(90, true);
    } else {
      appendLog(`[-] Errore ripristino default zero: ${res.error || 'Server error'}`, 'error');
    }
  });
}

// Camera Management
async function initCamera() {
  try {
    if (videoEl.srcObject) {
      videoEl.srcObject.getTracks().forEach(track => track.stop());
    }

    const stream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: { ideal: currentFacingMode },
        width: { ideal: 1280 },
        height: { ideal: 720 }
      },
      audio: false
    });

    videoEl.srcObject = stream;
    await videoEl.play();
    appendLog(`Fotocamera attivata (${currentFacingMode})`, 'success');
  } catch (err) {
    appendLog(`Errore accesso fotocamera: ${err.message}`, 'error');
    console.error('Camera error:', err);
  }
}

// Toggle Camera facing mode
cameraSelectBtn.addEventListener('click', async () => {
  if (isCameraSuspended) {
    appendLog('La fotocamera è attualmente sospesa. Riattivala prima di cambiare fotocamera.', 'warn');
    return;
  }
  currentFacingMode = currentFacingMode === 'environment' ? 'user' : 'environment';
  await initCamera();
});

async function suspendCamera() {
  isCameraSuspended = true;
  if (videoEl.srcObject) {
    const stream = videoEl.srcObject;
    stream.getVideoTracks().forEach(track => {
      track.enabled = false;
    });
    try { videoEl.pause(); } catch (e) {}
  }
  toggleCamBtn.textContent = '▶️ Riavvia Cam';
  toggleCamBtn.classList.add('btn-warning');
  camSuspendedOverlayEl.classList.remove('hidden');
  appendLog('Fotocamera SOSPESA dall\'utente.', 'warn');
}

async function resumeCamera() {
  isCameraSuspended = false;
  toggleCamBtn.textContent = '⏸️ Sospendi Cam';
  toggleCamBtn.classList.remove('btn-warning');
  camSuspendedOverlayEl.classList.add('hidden');

  try {
    if (videoEl.srcObject && videoEl.srcObject.active) {
      videoEl.srcObject.getVideoTracks().forEach(track => {
        track.enabled = true;
      });
      await videoEl.play();
      appendLog('Fotocamera RIATTIVATA.', 'success');
    } else {
      await initCamera();
    }
  } catch (err) {
    appendLog(`Ripristino fotocamera: ${err.message}. Riconnessione hardware...`, 'warn');
    await initCamera();
  }
}

// Toggle Camera Suspend / Resume
toggleCamBtn.addEventListener('click', async () => {
  if (isCameraSuspended) {
    await resumeCamera();
  } else {
    await suspendCamera();
  }
});

// Also allow clicking the overlay directly to resume
camSuspendedOverlayEl.addEventListener('click', async () => {
  if (isCameraSuspended) {
    await resumeCamera();
  }
});

// Toggle Motor Arm / Disarm
toggleArmBtn.addEventListener('click', () => {
  isMotorArmed = !isMotorArmed;
  playBeep(isMotorArmed ? 880 : 440, 0.15);
  if (isMotorArmed) {
    toggleArmBtn.className = 'btn-arm btn-armed';
    armIconEl.textContent = '🛡️';
    armStatusTextEl.textContent = 'ATTUAZIONE MOTORE: ARMATO';
    armDescriptionEl.textContent = 'Inclinazione fisica abilitata: il piatto si muoverà al rilevamento';
    appendLog('Attuazione SG90 ARMATO: scatto fisico abilitato.', 'success');
  } else {
    toggleArmBtn.className = 'btn-arm btn-disarmed';
    armIconEl.textContent = '⚠️';
    armStatusTextEl.textContent = 'ATTUAZIONE MOTORE: DISARMATO';
    armDescriptionEl.textContent = 'Modalità sicura: classificazione attiva, movimento piatto bloccato';
    appendLog('Attuazione SG90 DISARMATO: movimento piatto inibito.', 'warn');
  }
});

// Toggle AI Automatic sorting
toggleAiBtn.addEventListener('click', () => {
  isAiActive = !isAiActive;
  toggleAiBtn.textContent = isAiActive ? '⏸️ Sospendi AI' : '▶️ Riattiva AI';
  toggleAiBtn.classList.toggle('btn-secondary', isAiActive);
  toggleAiBtn.classList.toggle('btn-warning', !isAiActive);
  appendLog(`Riconoscimento automatico ${isAiActive ? 'ATTIVO' : 'SOSPESO'}`, isAiActive ? 'info' : 'warn');
});

// Confidence Threshold Slider
thresholdSlider.addEventListener('input', (e) => {
  const val = Number(e.target.value) / 100;
  classifier.setThreshold(val);
  thresholdValEl.textContent = `${Math.round(val * 100)}%`;
});

// Panic Buttons Handlers
btnPanicPaper.addEventListener('click', async () => {
  if (!isMotorArmed) {
    playBeep(330, 0.2);
    appendLog('⚠️ Override bloccato: Attuazione motore DISARMATA. Riattiva "MOTORE: ARMATO" per abilitare il movimento.', 'warn');
    statusBadgeEl.className = 'state-badge badge-uncertain';
    statusBadgeEl.textContent = '⚠️ COMANDO BLOCCATO: MOTORE DISARMATO';
    return;
  }
  playBeep(987, 0.2);
  appendLog(`🚨 PANIC OVERRIDE: CARTA premuto! (Inclinazione a ${calcPaperAngle(currentZero)}°)`, 'warn');
  btnPanicPaper.disabled = true;
  const res = await triggerPanic('paper');
  appendLog(`Risposta Arduino: ${JSON.stringify(res)}`, res.success ? 'success' : 'error');
  setTimeout(() => { btnPanicPaper.disabled = false; }, 3000);
});

btnPanicPlastic.addEventListener('click', async () => {
  if (!isMotorArmed) {
    playBeep(330, 0.2);
    appendLog('⚠️ Override bloccato: Attuazione motore DISARMATA. Riattiva "MOTORE: ARMATO" per abilitare il movimento.', 'warn');
    statusBadgeEl.className = 'state-badge badge-uncertain';
    statusBadgeEl.textContent = '⚠️ COMANDO BLOCCATO: MOTORE DISARMATO';
    return;
  }
  playBeep(659, 0.2);
  appendLog(`🚨 PANIC OVERRIDE: PLASTICA premuto! (Inclinazione a ${calcPlasticAngle(currentZero)}°)`, 'warn');
  btnPanicPlastic.disabled = true;
  const res = await triggerPanic('plastic');
  appendLog(`Risposta Arduino: ${JSON.stringify(res)}`, res.success ? 'success' : 'error');
  setTimeout(() => { btnPanicPlastic.disabled = false; }, 3000);
});

btnPanicReset.addEventListener('click', async () => {
  if (!isMotorArmed) {
    playBeep(330, 0.2);
    appendLog('⚠️ Reset bloccato: Attuazione motore DISARMATA. Riattiva "MOTORE: ARMATO" per centrare il piatto.', 'warn');
    statusBadgeEl.className = 'state-badge badge-uncertain';
    statusBadgeEl.textContent = '⚠️ RESET BLOCCATO: MOTORE DISARMATO';
    return;
  }
  playBeep(523, 0.1);
  appendLog(`🔄 RESET / CENTRATURA Piatto richiesta (Zero: ${currentZero}°)`, 'info');
  const res = await sendServoCommand('RESET');
  appendLog(`Piatto centrato allo zero (${currentZero}°): ${JSON.stringify(res)}`, 'success');
});

// Periodic Arduino status polling
async function updateServerStatus() {
  const status = await fetchServerStatus();
  if (status.connected) {
    arduinoStatusEl.className = 'status-pill status-online';
    arduinoStatusEl.textContent = `Arduino Connesso (${status.backend.toUpperCase()} - ${status.port_info})`;
    const sZero = status.zero_angle ?? currentZero;
    servoAngleEl.textContent = `${status.current_angle ?? sZero}° (Zero: ${sZero}°)`;

    if (!hasSyncedInitialZero && status.zero_angle !== undefined) {
      hasSyncedInitialZero = true;
      const storedZero = localStorage.getItem('cestino_zero_angle');
      if (storedZero && Number(storedZero) !== status.zero_angle) {
        // Synchronize hardware to saved client preference if exists
        setZeroAngle(Number(storedZero)).then(() => {
          applyZeroConfiguration(Number(storedZero));
        });
      } else {
        applyZeroConfiguration(status.zero_angle);
      }
    }
  } else {
    arduinoStatusEl.className = 'status-pill status-offline';
    arduinoStatusEl.textContent = `Disconnesso (${status.port_info})`;
    servoAngleEl.textContent = '---';
  }
}

// Inference Loop
async function runInferenceLoop() {
  if (isRunningInference || isCameraSuspended) return;
  isRunningInference = true;

  try {
    if (isAiActive && videoEl.readyState >= 2) {
      const result = await classifier.predictFrame(videoEl);

      if (result) {
        // Update Confidence Bars
        const pPaper = Math.round((result.paperScore || 0) * 100);
        const pPlastic = Math.round((result.plasticScore || 0) * 100);
        const pEmpty = Math.round((result.emptyScore || 0) * 100);

        paperBarEl.style.width = `${pPaper}%`;
        paperValEl.textContent = `${pPaper}%`;

        plasticBarEl.style.width = `${pPlastic}%`;
        plasticValEl.textContent = `${pPlastic}%`;

        emptyBarEl.style.width = `${pEmpty}%`;
        emptyValEl.textContent = `${pEmpty}%`;

        // Update Status Badge
        if (result.inCooldown) {
          statusBadgeEl.className = 'state-badge badge-cooldown';
          statusBadgeEl.textContent = '⏳ SCARICO IN CORSO / ATTESA PIATTO...';
        } else if (result.state === 'EMPTY') {
          statusBadgeEl.className = 'state-badge badge-empty';
          statusBadgeEl.textContent = '🍽️ PIATTO VUOTO - In attesa di rifiuto...';
        } else if (result.state === 'UNCERTAIN') {
          statusBadgeEl.className = 'state-badge badge-uncertain';
          statusBadgeEl.textContent = `⚠️ INCERTO (< ${Math.round(result.threshold * 100)}%) - NESSUNA AZIONE`;
        } else if (result.state === 'STABILIZING') {
          const typeLabel = result.detectedClass === 'paper' ? 'CARTA' : 'PLASTICA';
          statusBadgeEl.className = 'state-badge badge-stabilizing';
          statusBadgeEl.textContent = `🔍 RILEVATO ${typeLabel} (${result.stableFrames}/${result.requiredFrames})`;
        } else if (result.state === 'CONFIRMED' && result.shouldTrigger) {
          const typeLabel = result.detectedClass === 'paper' ? 'CARTA' : 'PLASTICA';
          const targetDeg = result.detectedClass === 'paper' ? calcPaperAngle(currentZero) : calcPlasticAngle(currentZero);

          if (!isMotorArmed) {
            statusBadgeEl.className = 'state-badge badge-stabilizing';
            statusBadgeEl.textContent = `⚠️ ${typeLabel} CONFERMATO (MOTORE DISARMATO - MOVIMENTO BLOCCATO)`;

            playBeep(result.detectedClass === 'paper' ? 880 : 587, 0.2);
            appendLog(`Decisione AI: ${typeLabel} (${Math.round(result.maxScore * 100)}%), ma ATTUAZIONE MOTORE DISARMATA. Piatto fermo.`, 'warn');

            setTimeout(() => {
              classifier.notifyDumpCompleted();
            }, 3500);
          } else {
            statusBadgeEl.className = 'state-badge badge-confirmed';
            statusBadgeEl.textContent = `✅ CONFERMATO: ${typeLabel}! SCARICO IN CORSO (${targetDeg}°)`;

            playBeep(result.detectedClass === 'paper' ? 880 : 587, 0.3);
            appendLog(`Decisione AI confermata: ${typeLabel} (conf: ${Math.round(result.maxScore * 100)}%, rotazione target: ${targetDeg}°)`, 'success');

            // Send request to server
            const sortRes = await triggerSort(result.detectedClass, result.maxScore);
            appendLog(`Server sort response: ${JSON.stringify(sortRes)}`, sortRes.success ? 'success' : 'error');

            setTimeout(() => {
              classifier.notifyDumpCompleted();
            }, 4000);
          }
        }
      }
    }
  } catch (err) {
    console.error('Inference error:', err);
  } finally {
    isRunningInference = false;
  }
}

// Initialization
async function initApp() {
  appendLog('Inizializzazione Cestino Intelligente Client Web...', 'info');

  // Load initial zero from localStorage if present
  try {
    const savedZero = localStorage.getItem('cestino_zero_angle');
    if (savedZero) {
      applyZeroConfiguration(Number(savedZero));
    } else {
      applyZeroConfiguration(90);
    }
  } catch (e) {
    applyZeroConfiguration(90);
  }

  // Start polling Arduino link
  updateServerStatus();
  setInterval(updateServerStatus, 1500);

  // Initialize camera
  await initCamera();

  // Load ML Model
  try {
    statusBadgeEl.textContent = 'Caricamento Modello AI...';
    await classifier.loadModel();
    statusBadgeEl.className = 'state-badge badge-ready';
    statusBadgeEl.textContent = 'PRONTO - Inquadra il piatto rotante';
    appendLog('Modello Machine Learning caricato e pronto per inferenza.', 'success');
  } catch (e) {
    statusBadgeEl.className = 'state-badge badge-uncertain';
    statusBadgeEl.textContent = 'Errore caricamento modello AI';
    appendLog(`Errore modello: ${e.message}`, 'error');
  }

  // Start inference timer (every 180ms)
  setInterval(runInferenceLoop, 180);
}

window.addEventListener('DOMContentLoaded', initApp);
