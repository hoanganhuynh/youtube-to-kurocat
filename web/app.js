'use strict';
const $ = (id) => document.getElementById(id);
const storage = {
  get(key, fallback = '') { try { return localStorage.getItem(`phim:${key}`) ?? fallback; } catch { return fallback; } },
  set(key, value) { try { localStorage.setItem(`phim:${key}`, value); } catch {} },
};
let server = 'http://127.0.0.1:8765';
let key = '';
let sharedMode = false, configurationReady = false;
let submitting = false;
let cachedJobs = [], autoJobs = new Set(), deliveryReceipts = {};
let connector = null, connectorReady = false, connectorProbeBusy = false, autoSending = false, receiptBusy = false;
const deliveredThisPage = new Set();
$('autoSync').checked = storage.get('autoSync','true') !== 'false';
let connected = false, sourceType = 'youtube', selectedJob = null, currentResult = null;
let pollTimer, historyTimer, toastTimer, audioUrl, lastRender = '', healthBusy = false;
if (location.hash) {
  history.replaceState(null, '', location.pathname + location.search);
}
try { localStorage.removeItem('phim:key'); } catch {}

function normalizeServer(value) {
  const url = new URL(value);
  const local = ['localhost', '127.0.0.1'].includes(url.hostname);
  if ((!local && url.protocol !== 'https:') || !['http:', 'https:'].includes(url.protocol)
      || url.username || url.password || url.pathname !== '/' || url.search || url.hash) {
    throw new Error('Địa chỉ server chưa hợp lệ.');
  }
  return url.origin;
}
try { server = normalizeServer(server); } catch { server = 'http://127.0.0.1:8765'; }

function toast(message) {
  $('toast').textContent = message; $('toast').hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { $('toast').hidden = true; }, 5000);
}
function showError(id, message) { $(id).textContent = message; $(id).hidden = !message; }
function formatTime(seconds) {
  seconds = Math.max(0, Math.round(seconds));
  const h = Math.floor(seconds / 3600), m = Math.floor(seconds / 60) % 60, s = seconds % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`;
}
function parseTime(value) {
  const parts = value.trim().split(':');
  if (!parts.length || parts.length > 3 || parts.some(p => !/^\d+$/.test(p))) throw new Error('Mốc bắt đầu dùng dạng 0:00 hoặc 1:02:30.');
  if (parts.length > 1 && parts.slice(1).some(p => Number(p) > 59)) throw new Error('Phút và giây sau dấu : phải từ 00 đến 59.');
  const seconds = parts.reduce((sum, part) => sum * 60 + Number(part), 0);
  if (seconds > 43200) throw new Error('Mốc bắt đầu tối đa 12 giờ.');
  return seconds;
}
async function api(path, options = {}) {
  const {timeout = 20000, ...fetchOptions} = options;
  let response;
  try {
    response = await fetch(server + path, { ...fetchOptions, signal: AbortSignal.timeout(timeout),
      headers: {'X-Phim-Token': key, ...(sharedMode ? {'ngrok-skip-browser-warning': '1'} : {}), ...fetchOptions.headers} });
  } catch {
    throw new Error(sharedMode ? 'Server chia sẻ đang tắt hoặc mất kết nối. Chủ trang cần bật lại server trên máy của họ.' : 'Chưa kết nối máy xử lý. Mở Mở Phím.command và cho phép trình duyệt truy cập mạng cục bộ nếu được hỏi.');
  }
  if (!response.ok) {
    let message;
    try {
      const data = await response.json();
      message = Array.isArray(data.detail) ? data.detail.map(e => e.msg).join('; ') : data.detail;
    } catch {}
    if (response.status === 401) setConnected(false);
    throw new Error(message || `Yêu cầu chưa thành công (${response.status}).`);
  }
  return response;
}
function setConnected(value) {
  connected = value;
  $('statusDot').classList.toggle('online', value);
  $('statusDot').classList.toggle('offline', !value);
  $('connectionButton').dataset.state = value ? 'online' : 'offline';
  $('connectionText').textContent = value ? 'Server: Live' : 'Server: Offline';
  $('lastChecked').textContent = 'Kiểm tra lúc ' + new Date().toLocaleTimeString('vi-VN', {hour:'2-digit', minute:'2-digit', second:'2-digit'});
  $('convertButton').disabled = !value || submitting;
  $('offlineNotice').hidden = value;
}
async function checkConnection() {
  if (healthBusy || !configurationReady) return;
  healthBusy = true;
  try {
    const healthHeaders = sharedMode ? {'ngrok-skip-browser-warning': '1'} : {};
    const response = await fetch(server + '/api/health', {headers: healthHeaders, signal: AbortSignal.timeout(4500), cache: 'no-store'});
    if (!response.ok || (await response.json()).name !== 'Phím') throw new Error('Server chưa sẵn sàng.');
    if (sharedMode && key && connected) {
      setConnected(true); await flushDeliveryReceipts();
      if (autoJobs.size) await loadHistory();
      return;
    }
    const headers = sharedMode ? {'ngrok-skip-browser-warning': '1', 'X-Phim-Token': key} : {};
    const pairing = await (await fetch(server + '/api/pair', {headers, signal: AbortSignal.timeout(7000), cache: 'no-store'})).json();
    if (!pairing.token) throw new Error('Chưa ghép nối được máy xử lý.');
    key = pairing.token;
    if (sharedMode) storage.set('guest:' + server, key);
    await api('/api/connection', {timeout: 5000}); setConnected(true);
    await loadHistory();
  } catch { setConnected(false); }
  finally { healthBusy = false; }
}
function openConnection() {
  showError('connectionError', '');
  $('connectionDialog').showModal();
}
$('connectionButton').onclick = openConnection;
$('setupButton').onclick = openConnection;
$('connectionForm').onsubmit = async (event) => {
  event.preventDefault();
  const submit = event.submitter; submit.disabled = true;
  try {
    await checkConnection();
    if (!connected) throw new Error(sharedMode ? 'Chủ trang cần bật server trên máy của họ. Bạn không cần cài đặt hay nhập mã.' : 'Máy xử lý chưa mở hoặc trình duyệt chưa cho phép truy cập mạng cục bộ. Anh mở Mở Phím.command rồi thử lại nhé.');
    $('connectionDialog').close(); toast('Đã tự kết nối máy xử lý.');
  } catch (error) { showError('connectionError', error.message); }
  finally { submit.disabled = false; }
};
function setSource(type) {
  sourceType = type;
  for (const name of ['youtube', 'file']) {
    const active = type === name;
    $(name + 'Tab').classList.toggle('active', active);
    $(name + 'Tab').setAttribute('aria-selected', String(active));
    $(name + 'Tab').tabIndex = active ? 0 : -1;
    $(name + 'Source').hidden = !active;
  }
  $('youtubeUrl').required = type === 'youtube';
  $('audioFile').required = type === 'file';
  showError('formError', '');
}
$('youtubeTab').onclick = () => setSource('youtube');
$('fileTab').onclick = () => setSource('file');
for (const tab of [$('youtubeTab'), $('fileTab')]) tab.onkeydown = (event) => {
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
    event.preventDefault(); setSource(sourceType === 'youtube' ? 'file' : 'youtube');
    $(sourceType + 'Tab').focus();
  }
};
$('youtubeUrl').value = storage.get('url');
$('youtubeUrl').onchange = () => storage.set('url', $('youtubeUrl').value);
$('exampleButton').onclick = () => { $('youtubeUrl').value = 'https://youtu.be/iFwijxRbgTA'; $('youtubeUrl').focus(); };
$('audioFile').onchange = () => { $('fileName').textContent = $('audioFile').files[0]?.name || 'Chọn tệp âm thanh'; };
const drop = document.querySelector('.file-drop');
drop.ondragover = (event) => { event.preventDefault(); drop.classList.add('dragging'); };
drop.ondragleave = () => drop.classList.remove('dragging');
drop.ondrop = (event) => {
  event.preventDefault(); drop.classList.remove('dragging');
  if (event.dataTransfer.files.length) { $('audioFile').files = event.dataTransfer.files; $('audioFile').onchange(); }
};
$('threshold').oninput = () => { $('thresholdValue').value = Number($('threshold').value).toFixed(2); };
$('convertForm').onsubmit = async (event) => {
  event.preventDefault(); showError('formError', '');
  if (!connected) { openConnection(); return; }
  submitting = true;
  const submit = $('convertButton'); submit.disabled = true;
  try {
    const settings = {start: parseTime($('startTime').value), duration: Number($('duration').value),
      mode: document.querySelector('input[name=mode]:checked').value, threshold: Number($('threshold').value)};
    let response;
    if (sourceType === 'youtube') {
      settings.url = $('youtubeUrl').value.trim(); storage.set('url', settings.url);
      response = await api('/api/jobs', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(settings)});
    } else {
      const file = $('audioFile').files[0];
      if (!file) throw new Error('Anh chọn tệp âm thanh trước nhé.');
      if (file.size > 200 * 1024 * 1024) throw new Error('Tệp lớn hơn 200 MB. Hãy chọn đoạn ngắn hơn.');
      const data = new FormData(); data.append('file', file);
      Object.entries(settings).forEach(([name, value]) => data.append(name, value));
      response = await api('/api/upload', {method: 'POST', body: data, timeout: 120000});
    }
    const job = await response.json();
    if ($('autoSync').checked) { autoJobs.add(job.id); saveAutoJobs(); }
    selectJob(job.id); loadHistory();
    if (matchMedia('(max-width:680px)').matches) $('outputTitle').scrollIntoView({block: 'start'});
  } catch (error) { showError('formError', error.message); }
  finally { submitting = false; submit.disabled = !connected; }
};

function showOutput(state) {
  for (const name of ['empty', 'progress', 'result', 'failed']) $(name + 'State').hidden = state !== name;
}
const stageNames = {queued: 'Đang chờ', downloading: 'Đang tải âm thanh', preparing: 'Đang chuẩn bị',
  transcribing: 'Đang nhận diện nốt', exporting: 'Đang xuất bản nhạc', paused: 'Tạm dừng · chờ server', completed: 'Đã hoàn tất', failed: 'Chưa hoàn tất', cancelled: 'Đã dừng'};
function selectJob(id) {
  stopPreview(); $('originalAudio').pause(); $('originalAudio').hidden = true;
  if (audioUrl) { URL.revokeObjectURL(audioUrl); audioUrl = null; }
  selectedJob = id; currentResult = null; lastRender = ''; storage.set('selectedJob:' + server, id);
  showOutput('progress'); $('stageLabel').textContent = 'Đang mở bản nhạc';
  $('progressMessage').textContent = connected ? 'Đang tải thông tin bài đã giữ…' : 'Bài vẫn được giữ. Đang chờ server kết nối lại…';
  clearTimeout(pollTimer); pollJob();
}
async function pollJob() {
  const id = selectedJob;
  if (!id) return;
  try {
    const job = await (await api(`/api/jobs/${id}`)).json();
    if (id !== selectedJob) return;
    const signature = JSON.stringify([job.stage, job.progress, job.message]);
    if (signature !== lastRender) {
      lastRender = signature;
      $('outputBadge').textContent = stageNames[job.stage] || job.stage;
      if (job.stage === 'completed') {
        const score = await (await api(`/api/jobs/${id}/files/json`)).json();
        if (id !== selectedJob) return;
        currentResult = {job, score}; renderResult();
        await processAutoSync([job]);
      } else if (job.stage === 'failed' || job.stage === 'cancelled') {
        showOutput('failed'); $('failedTitle').textContent = job.stage === 'cancelled' ? 'Đã dừng chuyển đổi.' : 'Chưa chuyển được bài này.';
        $('failedMessage').textContent = job.message;
      } else {
        showOutput('progress'); $('stageLabel').textContent = stageNames[job.stage];
        $('progressNumber').replaceChildren(document.createTextNode(String(job.progress)), Object.assign(document.createElement('span'), {textContent: '%'}));
        $('progressBar').value = job.progress; $('progressMessage').textContent = job.message;
      }
    }
    if (!['completed', 'failed', 'cancelled'].includes(job.stage)) pollTimer = setTimeout(pollJob, 1500);
    else loadHistory();
  } catch (error) {
    if (id !== selectedJob) return;
    setConnected(false); $('progressMessage').textContent = error.message;
    pollTimer = setTimeout(pollJob, 5000);
  }
}
function renderResult() {
  const {job, score} = currentResult;
  showOutput('result'); $('resultTitle').textContent = job.result.title;
  $('resultMeta').textContent = `${formatTime(job.result.duration)} · ${job.result.note_count.toLocaleString('vi-VN')} nốt · ${job.mode === 'melody' ? 'Giai điệu gọn' : 'Giữ nhiều nốt'}`;
  $('resultWarnings').replaceChildren(...job.result.warnings.map(text => Object.assign(document.createElement('li'), {textContent: text})));
  $('downloadJson').disabled = !job.result.json_compatible;
  $('previewTime').textContent = `0:00 / ${formatTime(job.result.duration)}`;
  drawRoll(score.notes);
}
function drawRoll(notes, currentTime = 0) {
  const canvas = $('pianoRoll'), ctx = canvas.getContext('2d'), w = canvas.width, h = canvas.height;
  ctx.fillStyle = '#f2f1fa'; ctx.fillRect(0, 0, w, h);
  if (!notes.length) return;
  let low = 108, high = 21;
  for (const note of notes) { low = Math.min(low, note.midi); high = Math.max(high, note.midi); }
  low -= 2; high += 3;
  const duration = currentResult.job.result.duration;
  const span = Math.min(30, duration), start = Math.max(0, currentTime - 4), scale = w / span;
  for (let i = 0; i < 8; i++) { ctx.strokeStyle = '#e6e2f1'; ctx.beginPath(); ctx.moveTo(0, i * h / 8); ctx.lineTo(w, i * h / 8); ctx.stroke(); }
  for (const note of notes) {
    if (note.end < start || note.start > start + span) continue;
    const active = note.start <= currentTime && note.end >= currentTime;
    ctx.fillStyle = active ? '#332673' : note.midi >= 60 ? '#8f81c9' : '#beb3de';
    const x = (note.start - start) * scale, y = h - ((note.midi - low) / (high - low)) * (h - 20) - 12;
    ctx.fillRect(x, y, Math.max(3, (note.end - note.start) * scale - 1), Math.max(4, Math.min(10, (h - 20) / (high - low) - 1)));
  }
  if (playing) { ctx.strokeStyle = '#5145b5'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo((currentTime - start) * scale, 0); ctx.lineTo((currentTime - start) * scale, h); ctx.stroke(); }
}
let context, master, playing = false, playbackTimer, frame, playbackStart = 0, noteCursor = 0;
function stopPreview() {
  playing = false; clearInterval(playbackTimer); cancelAnimationFrame(frame);
  if (master && context) { master.gain.cancelScheduledValues(context.currentTime); master.gain.setTargetAtTime(0, context.currentTime, 0.015); }
  $('playLabel').textContent = 'Nghe thử piano'; $('playButton').setAttribute('aria-label', 'Nghe thử bản piano');
  if (currentResult) { drawRoll(currentResult.score.notes); $('previewTime').textContent = `0:00 / ${formatTime(currentResult.job.result.duration)}`; }
}
function playNote(note, when) {
  const amp = context.createGain(), tone = context.createBiquadFilter();
  const frequency = 440 * 2 ** ((note.midi - 69) / 12), duration = Math.min(8, Math.max(0.1, note.end - note.start));
  tone.type = 'lowpass'; tone.frequency.value = Math.min(11000, frequency * 6); tone.connect(amp); amp.connect(master);
  const volume = Math.min(0.17, note.velocity / 127 * 0.17);
  amp.gain.setValueAtTime(0, when); amp.gain.linearRampToValueAtTime(volume, when + 0.008);
  amp.gain.exponentialRampToValueAtTime(Math.max(0.001, volume * 0.18), when + duration);
  amp.gain.exponentialRampToValueAtTime(0.0001, when + duration + 0.25);
  for (const [wave, multiplier, gain] of [['triangle', 1, 0.7], ['sine', 2, 0.2]]) {
    const osc = context.createOscillator(), level = context.createGain();
    osc.type = wave; osc.frequency.value = frequency * multiplier; level.gain.value = gain;
    osc.connect(level); level.connect(tone); osc.start(when); osc.stop(when + duration + 0.3);
    osc.onended = () => { osc.disconnect(); level.disconnect(); };
  }
  setTimeout(() => { amp.disconnect(); tone.disconnect(); }, Math.max(0, (when - context.currentTime + duration + 0.5) * 1000));
}
$('playButton').onclick = async () => {
  if (playing) { stopPreview(); return; }
  if (!currentResult) return;
  try {
    $('originalAudio').pause();
    context ||= new (window.AudioContext || window.webkitAudioContext)(); await context.resume();
    master = context.createGain(); master.gain.value = 0.75;
    const compressor = context.createDynamicsCompressor(); master.connect(compressor); compressor.connect(context.destination);
    playing = true; playbackStart = context.currentTime + 0.05; noteCursor = 0;
    $('playLabel').textContent = 'Đang nghe · bấm để dừng'; $('playButton').setAttribute('aria-label', 'Dừng nghe thử');
    const notes = currentResult.score.notes, duration = currentResult.job.result.duration;
    playbackTimer = setInterval(() => {
      const position = context.currentTime - playbackStart;
      while (noteCursor < notes.length && notes[noteCursor].start < position + 0.3) {
        const note = notes[noteCursor++]; playNote(note, Math.max(context.currentTime, playbackStart + note.start));
      }
      if (position > duration + 0.5) { stopPreview(); compressor.disconnect(); }
    }, 80);
    function animate() {
      if (!playing) return;
      const position = Math.max(0, context.currentTime - playbackStart);
      $('previewTime').textContent = `${formatTime(position)} / ${formatTime(duration)}`;
      drawRoll(notes, position); frame = requestAnimationFrame(animate);
    }
    animate();
  } catch { stopPreview(); toast('Trình duyệt chưa mở được âm thanh. Anh thử tải MIDI để nghe nhé.'); }
};
async function downloadFile(kind, button) {
  if (!selectedJob || !currentResult) return;
  const id = selectedJob, job = currentResult.job;
  button.disabled = true;
  try {
    const response = await api(`/api/jobs/${id}/files/${kind}`);
    const blob = await response.blob(), url = URL.createObjectURL(blob), anchor = document.createElement('a');
    anchor.href = url; anchor.download = `${job.result.title.replace(/[\\/:*?"<>|]/g, '')}.${kind === 'midi' ? 'mid' : 'json'}`;
    anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 10000);
    await finishDelivery(id,kind);
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; }
}
$('downloadMidi').onclick = () => downloadFile('midi', $('downloadMidi'));
$('downloadJson').onclick = () => downloadFile('json', $('downloadJson'));
$('originalButton').onclick = async () => {
  if (!selectedJob) return;
  try {
    stopPreview();
    if (!audioUrl) {
      audioUrl = URL.createObjectURL(await (await api(`/api/jobs/${selectedJob}/files/audio`)).blob());
      $('originalAudio').src = audioUrl;
    }
    $('originalAudio').hidden = false; await $('originalAudio').play();
  } catch (error) { toast(error.message); }
};
async function probeKurocatConnection() {
  if (connectorProbeBusy || !configurationReady) return;
  connectorProbeBusy = true;
  const bases = [...new Set([connector?.base,'http://127.0.0.1:8765','http://127.0.0.1:8767'].filter(Boolean))];
  try { for (const base of bases) {
    try {
      let candidate = connector?.base === base ? connector : null;
      if (!candidate) {
        const response = await fetch(base + '/api/pair', {signal:AbortSignal.timeout(1500),cache:'no-store'});
        const pairing = await response.json();
        if (!response.ok || !pairing.token || pairing.shared) continue;
        candidate = {base,token:pairing.token};
      }
      const response = await fetch(base + '/api/kurocat/status', {headers:{'X-Phim-Token':candidate.token},
        signal:AbortSignal.timeout(2000),cache:'no-store'});
      if (!response.ok) { connector = null; continue; }
      const state = await response.json();
      connector = candidate; connectorReady = !!state.connected;
      $('installKurocat').hidden = true;
      $('kurocatConnectionText').textContent = connectorReady ? 'Đã kết nối KuroCat trên máy bạn' : 'Đã có kết nối · mở KuroCat để nhận nhạc';
      $('kurocatConnectionText').dataset.connected = String(connectorReady);
      if (connectorReady) await processAutoSync(cachedJobs);
      return;
    } catch {}
  }
  connector = null; connectorReady = false;
  $('installKurocat').hidden = false;
  $('kurocatConnectionText').textContent = 'Chưa có kết nối KuroCat trên máy này';
  $('kurocatConnectionText').dataset.connected = 'false';
  } finally { connectorProbeBusy = false; }
}
$('installKurocat').onclick = () => $('kurocatSetup').showModal();
async function sendToThisComputer(payload, interactive=true) {
  if (!connector) await probeKurocatConnection();
  if (!connector) { if (interactive) $('kurocatSetup').showModal(); return false; }
  let response;
  try {
    response = await fetch(connector.base + '/api/kurocat/import', {method:'POST',
      headers:{'Content-Type':'application/json', 'X-Phim-Token':connector.token},
      body:JSON.stringify(payload), signal:AbortSignal.timeout(15000)});
  } catch { throw new Error('Kết nối local bị ngắt. Anh mở KuroCat và bộ kết nối rồi thử lại nhé.'); }
  const result = await response.json();
  if (!response.ok) throw new Error(result.detail || 'KuroCat chưa nhận được bản nhạc.');
  return true;
}
function saveAutoJobs() { storage.set('auto-jobs:' + server, JSON.stringify([...autoJobs])); }
function saveReceipts() { storage.set('receipts:' + server, JSON.stringify(deliveryReceipts)); }
async function flushDeliveryReceipts() {
  if (!connected || receiptBusy) return;
  receiptBusy = true;
  try { for (const [id,kind] of Object.entries(deliveryReceipts)) {
    try {
      await api(`/api/jobs/${id}/delivered`, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({kind})});
      delete deliveryReceipts[id]; saveReceipts();
    } catch { break; }
  }} finally { receiptBusy = false; }
}
async function finishDelivery(id, kind) {
  deliveredThisPage.add(id);
  deliveryReceipts[id] = kind; saveReceipts();
  autoJobs.delete(id); saveAutoJobs();
  cachedJobs = cachedJobs.filter(job => job.id !== id);
  storage.set('history:' + server, JSON.stringify(cachedJobs));
  if (selectedJob === id) {
    stopPreview(); $('originalAudio').pause(); $('originalAudio').hidden = true;
    if (audioUrl) { URL.revokeObjectURL(audioUrl); audioUrl = null; }
    clearTimeout(pollTimer); selectedJob = null; currentResult = null;
    storage.set('selectedJob:' + server,''); storage.set('selectedJob','');
    showOutput('empty'); $('outputBadge').textContent = 'Đã nhận bản nhạc';
  }
  renderHistory(cachedJobs);
  await flushDeliveryReceipts();
}
async function performKurocatDelivery(job, interactive=true) {
  if (sharedMode) {
    const bytes = new Uint8Array(await (await api(`/api/jobs/${job.id}/files/midi`)).arrayBuffer());
    let binary = '';
    for (let i=0;i<bytes.length;i+=8192) binary += String.fromCharCode(...bytes.subarray(i,i+8192));
    if (!await sendToThisComputer({id:`phim-${job.id}`,midiBase64:btoa(binary),
        title:job.result.title,composer:job.result.composer},interactive)) return false;
  } else await api(`/api/jobs/${job.id}/kurocat`, {method:'POST'});
  await finishDelivery(job.id,'kurocat');
  toast('Đã gửi bản MIDI sang KuroCat trên máy của bạn.');
  return true;
}
async function processAutoSync(jobs) {
  if (autoSending || !connected || !connectorReady || !$('autoSync').checked) return;
  const job = jobs.find(job => autoJobs.has(job.id) && job.stage === 'completed' && !deliveryReceipts[job.id] && !deliveredThisPage.has(job.id));
  if (!job) return;
  autoSending = true; $('kurocatButton').disabled = true;
  try { await performKurocatDelivery(job,false); }
  catch (error) { $('kurocatConnectionText').textContent = error.message; }
  finally { autoSending = false; $('kurocatButton').disabled = false; }
}
$('autoSync').onchange = () => {
  storage.set('autoSync',String($('autoSync').checked));
  if ($('autoSync').checked) {
    cachedJobs.filter(job => !['failed','cancelled'].includes(job.stage)).forEach(job => autoJobs.add(job.id));
    saveAutoJobs(); processAutoSync(cachedJobs);
  }
};
$('kurocatButton').onclick = async () => {
  if (autoSending || !currentResult) return;
  autoSending = true;
  const button = $('kurocatButton'); button.disabled = true;
  try {
    await performKurocatDelivery(currentResult.job);
  }
  catch (error) { toast(error.message); }
  finally { autoSending = false; button.disabled = false; }
};
$('retryKurocat').onclick = async () => {
  $('kurocatSetup').close();
  await probeKurocatConnection();
  if (!connector) { $('kurocatSetup').showModal(); return; }
  if (!connectorReady) { toast('Anh mở KuroCat để nhận nhạc nhé.'); return; }
  toast('Đã kết nối KuroCat. Tự gửi sẽ tiếp tục cho các bài đang chờ.');
};
$('cancelButton').onclick = async () => {
  try { await api(`/api/jobs/${selectedJob}/cancel`, {method: 'POST'}); clearTimeout(pollTimer); pollJob(); }
  catch (error) { toast(error.message); }
};
$('retryButton').onclick = () => { $('convertForm').requestSubmit(); };
async function loadHistory() {
  if (!connected) return;
  try {
    const jobs = await (await api('/api/jobs')).json();
    cachedJobs = jobs.filter(job => !deliveryReceipts[job.id] && !deliveredThisPage.has(job.id));
    storage.set('history:' + server,JSON.stringify(cachedJobs));
    renderHistory(cachedJobs);
    await flushDeliveryReceipts();
    await processAutoSync(cachedJobs);
  } catch {}
}
function renderHistory(jobs, restoreSelection=true) {
    $('historyEmpty').hidden = !!jobs.length;
    $('historyList').replaceChildren(...jobs.map(job => {
      const button = document.createElement('button'); button.className = 'history-item';
      const info = document.createElement('span'), title = document.createElement('span'), meta = document.createElement('span'), state = document.createElement('span');
      title.className = 'history-title'; title.textContent = job.result?.title || job.url || 'Tệp âm thanh trên máy';
      meta.className = 'history-meta'; meta.textContent = `${new Date(job.created * 1000).toLocaleString('vi-VN', {day:'numeric', month:'numeric', hour:'2-digit', minute:'2-digit'})}${job.result ? ` · ${job.result.note_count.toLocaleString('vi-VN')} nốt` : ''}`;
      state.className = `history-state${job.stage === 'completed' ? ' done' : ''}`; state.textContent = stageNames[job.stage] || job.stage;
      info.append(title, meta); button.append(info, state); button.onclick = () => selectJob(job.id); return button;
    }));
    if (!selectedJob && restoreSelection) {
      const previous = storage.get('selectedJob:' + server,storage.get('selectedJob'));
      if (jobs.some(j => j.id === previous)) selectJob(previous);
      else if (jobs.length) selectJob(jobs[0].id);
    }
}
$('refreshHistory').onclick = async () => { await checkConnection(); if (connected) await loadHistory(); else toast('Máy xử lý chưa kết nối.'); };
async function initializeConnection() {
  if (!['127.0.0.1', 'localhost'].includes(location.hostname)) {
    try {
      const config = await (await fetch('./runtime.json', {cache: 'no-store', signal: AbortSignal.timeout(7000)})).json();
      if (config.shared_server) {
        server = normalizeServer(config.shared_server); sharedMode = true;
        key = storage.get('guest:' + server);
      }
    } catch {}
  }
  if (sharedMode) {
    $('fileTab').hidden = true;
    $('kurocatButton').textContent = 'Gửi sang KuroCat & phát';
    $('processingLocation').textContent = 'Xử lý trên server chia sẻ';
    $('processingHint').textContent = 'Bài đang chuyển/chờ nhận được giữ lại. Gửi hoặc tải xong sẽ rời danh sách.';
    $('offlineText').textContent = 'Server chia sẻ đang tắt hoặc mất kết nối. Chủ trang cần bật lại server; bạn không cần cài đặt gì.';
    $('connectionInstructions').textContent = 'Trang tự kết nối server do chủ trang cung cấp. Khi server tắt, hãy thử lại sau. Nếu bạn là chủ trang, mở Bật chia sẻ.command trên máy Mac.';
    $('localPermissionHint').hidden = true; $('localFallback').hidden = true;
  }
  configurationReady = true;
  try { autoJobs = new Set(JSON.parse(storage.get('auto-jobs:' + server,'[]'))); } catch {}
  try { deliveryReceipts = JSON.parse(storage.get('receipts:' + server,'{}')); } catch {}
  try { cachedJobs = JSON.parse(storage.get('history:' + server,'[]')).filter(job => !deliveryReceipts[job.id]); } catch {}
  renderHistory(cachedJobs,false);
  await checkConnection();
  if (!connected) renderHistory(cachedJobs);
  await probeKurocatConnection();
}
initializeConnection();
historyTimer = setInterval(() => { if (!document.hidden) { checkConnection(); probeKurocatConnection(); } }, 10000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) { checkConnection(); probeKurocatConnection(); } });
window.addEventListener('pagehide', () => { stopPreview(); $('originalAudio').pause(); });
