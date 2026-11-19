/**
 * API client to communicate with the Python server running on the BlackBerry Key2 / Host.
 */

const API_BASE = ''; // Same origin

export async function fetchServerStatus() {
  try {
    const res = await fetch(`${API_BASE}/api/status`, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    return {
      connected: false,
      backend: 'unreachable',
      port_info: 'Server non raggiungibile',
      error: err.message
    };
  }
}

export async function fetchZeroAngle() {
  try {
    const res = await fetch(`${API_BASE}/api/zero`, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    return { success: false, error: err.message };
  }
}

export async function setZeroAngle(zeroAngle) {
  try {
    const res = await fetch(`${API_BASE}/api/zero`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ zero: Number(zeroAngle) })
    });
    return await res.json();
  } catch (err) {
    return { success: false, error: err.message };
  }
}

export async function triggerSort(wasteType, confidence) {
  try {
    const res = await fetch(`${API_BASE}/api/sort`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ type: wasteType, confidence })
    });
    return await res.json();
  } catch (err) {
    return { success: false, error: err.message };
  }
}

export async function triggerPanic(overrideType) {
  try {
    const res = await fetch(`${API_BASE}/api/panic`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ override: overrideType })
    });
    return await res.json();
  } catch (err) {
    return { success: false, error: err.message };
  }
}

export async function sendServoCommand(command, angle = null) {
  try {
    const payload = angle !== null ? { angle } : { command };
    const res = await fetch(`${API_BASE}/api/servo`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    return await res.json();
  } catch (err) {
    return { success: false, error: err.message };
  }
}
