// Debounced autosave with one request at a time.
let saveTimer = null;
let saveInProgress = false;
let editVersion = 0;
const MAX_RETRIES = 3;

const SAVE_MESSAGES = {
  ok: ['save-ok', 'Salvo'],
  pending: ['save-pending', 'Salvando… Aguarde antes de fechar.'],
  retrying: ['save-pending', 'Tentando salvar novamente… Mantenha a página aberta.'],
  error: ['save-error', 'Falha ao salvar. Mantenha a página aberta.'],
};

function showSaveStatus(state) {
  const el = document.getElementById('save-status');
  if (!el) return;
  const [className, message] = SAVE_MESSAGES[state];
  if (el.textContent === message) return;
  el.className = `save-status ${className}`;
  el.textContent = message;
}

function warnBeforeLeaving(event) {
  event.preventDefault();
  event.returnValue = true;
}

function scheduleSave(delay, retry = 0) {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    saveTimer = null;
    performSave(retry);
  }, delay);
}

async function performSave(retry) {
  if (saveInProgress) return;
  saveInProgress = true;
  const savingVersion = editVersion;

  try {
    const res = await fetch(`/api/character/${char.id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(char),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (data.updated_at) char.updated_at = data.updated_at;
    if (savingVersion === editVersion) {
      window.removeEventListener('beforeunload', warnBeforeLeaving);
      showSaveStatus('ok');
    }
  } catch (err) {
    console.error('Auto-save failed:', err);
    if (savingVersion === editVersion) {
      if (retry < MAX_RETRIES) {
        showSaveStatus('retrying');
        scheduleSave(3000 * (retry + 1), retry + 1);
      } else {
        showSaveStatus('error');
      }
    }
  } finally {
    saveInProgress = false;
    // The debounce may have expired while the previous request was in flight.
    if (savingVersion !== editVersion && saveTimer === null) performSave(0);
  }
}

function triggerAutosave(delay = 1800) {
  editVersion += 1;
  window.addEventListener('beforeunload', warnBeforeLeaving);
  showSaveStatus('pending');
  scheduleSave(delay);
}
