const el = id => document.getElementById(id);

function displayKey(value) {
  return JSON.stringify(value).replace(/\p{Cf}/gu, character =>
    character.split('').map(unit => '\\u' + unit.charCodeAt(0).toString(16).padStart(4, '0')).join(''));
}

async function showDecision() {
  const details = await chrome.runtime.sendMessage({ action: 'details' });
  if (!details) return;
  const { origin, label, code, target } = details;
  el('site').textContent = origin;
  el('client').textContent = 'Client · ' + label + ' · ' + code;
  const [kind, index, path] = target;
  el('target').textContent = kind === 'hidden' ? 'Hidden field · ' + displayKey(index) :
    'JSON [' + index + '] · ' + (path.length ? 'path ' + displayKey(path) + ' (including all nested data)' : 'ENTIRE BLOCK');

  let timer;
  let submitted = false;
  const disable = () => {
    clearTimeout(timer);
    el('deny').disabled = el('allow').disabled = true;
  };
  const arm = () => {
    disable();
    timer = setTimeout(() => {
      if (!submitted && document.hasFocus()) el('deny').disabled = el('allow').disabled = false;
    }, 400);
  };
  window.addEventListener('blur', disable);
  window.addEventListener('focus', arm);
  arm();
  for (const id of ['deny', 'allow']) {
    el(id).onclick = async () => {
      if (submitted || !document.hasFocus() || el(id).disabled) return;
      submitted = true;
      disable();
      try {
        const accepted = await chrome.runtime.sendMessage({ action: 'choose', allow: id === 'allow' });
        if (accepted !== true) window.close();
      } catch {
        window.close();
      }
    };
  }
  await chrome.runtime.sendMessage({ action: 'dismiss' });
}

try {
  await showDecision();
} catch {
  console.warn('Hawk Browser Extension: lost connection to the confirmation window.');
} finally {
  window.close();
}
