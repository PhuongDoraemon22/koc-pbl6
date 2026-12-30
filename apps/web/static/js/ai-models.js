import { api, escape as e, icons, toast } from './ui.js';

const labels = { content_category: 'Phân loại ngành nội dung', sentiment: 'Cảm xúc tiếng Việt', er_forecast: 'Dự báo ER sau 7 ngày' };
const percent = value => value == null ? 'Chưa có' : new Intl.NumberFormat('vi-VN', { style: 'percent', maximumFractionDigits: 1 }).format(value);

function modelMetrics(model) {
  const test = model.manifest.evaluation?.test || {};
  const metric = value => value == null ? 'Chưa có' : new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 3 }).format(value);
  const entries = model.task === 'er_forecast'
    ? [['MAE test (điểm % ER)', metric(test.mae)], ['RMSE test', metric(test.rmse)]]
    : [['Macro-F1 test', percent(test.macro_f1)], ['Accuracy test', percent(test.accuracy)]];
  if (model.task !== 'er_forecast') entries.unshift(['Macro-F1 validation', percent(model.manifest.evaluation?.validation?.macro_f1)]);
  entries.push(['Mức đánh giá', model.manifest.quality_tier === 'validated' ? 'Đã kiểm chứng' : 'Thử nghiệm']);
  return `<dl class="ai-model-metrics">${entries.map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`).join('')}</dl>`;
}

export function modelCatalog(data) {
  const revoked = data.models.filter(model => model.sources_ready === false);
  const activeModels = data.models.filter(model => model.status === 'active');
  const historyModels = data.models.filter(model => model.status !== 'active');
  const card = model => {
    const m = model.manifest, pilot = m.quality_tier !== 'validated';
    const active = model.status === 'active';
    return `<article class="card ai-model-card"><div class="studio-section-title"><h3>${e(labels[model.task] || model.task)}</h3><span class="chip ${active ? 'tint-c' : 'tint-a'}">${active ? 'Đang sử dụng' : 'Chưa kích hoạt'}</span></div><p class="studio-muted">${e(model.version)} · ${m.training_environment === 'google_colab' ? 'Huấn luyện trên Colab' : 'Huấn luyện local'}</p>${modelMetrics(model)}<p>${e(m.algorithm || '')}</p>${!model.local_ready ? '<p class="wb tint-d">Thiếu tệp model trên máy chủ này. Hãy nhập lại gói trước khi kích hoạt.</p>' : ''}<details><summary>Nguồn dữ liệu và giới hạn</summary><ul>${(m.limitations || []).map(text => `<li>${e(text)}</li>`).join('')}</ul>${(m.datasets || []).map(source => `<p class="studio-muted">${e(source.kind === 'approved_snapshot' ? 'Snapshot được Admin duyệt: ' + source.id : 'Dataset nghiên cứu công khai: ' + source.source_url)}${source.license_note ? '<br>' + e(source.license_note) : ''}</p>`).join('')}</details><div class="ai-model-controls">${pilot && !active ? `<label class="ai-model-pilot"><input type="checkbox" data-model-pilot="${e(model.id)}">Tôi đã xem giới hạn và dùng ở chế độ thử nghiệm</label>` : ''}<button type="button" class="btn ${active ? 'o' : ''} s" data-model-action="activate" data-model-id="${e(model.id)}" data-model-active="${active ? 'false' : 'true'}" ${!model.local_ready && !active ? 'disabled' : ''}>${active ? 'Tắt model' : 'Kích hoạt model'}</button></div></article>`;
  };
  return `${revoked.length ? `<p class="wb tint-d">Nguồn của ${revoked.map(model => e(model.version)).join(', ')} đã bị thu hồi hoặc thay đổi. Các model này không phục vụ suy luận; hãy tắt hoặc chọn phiên bản còn hiệu lực.</p>` : ''}
  <details class="card ai-model-tools"><summary><span><b>Huấn luyện và nhập model</b><small>Tải notebook, nạp model đã huấn luyện hoặc checkpoint GPU.</small></span><i data-lucide="chevron-down" aria-hidden="true"></i></summary><div class="ai-model-tools-body">
  <section class="card ai-model-intro"><div><p class="studio-eyebrow">HUẤN LUYỆN VÀ TRIỂN KHAI</p><h2>Model & Google Colab</h2><p>Mở dataset đã duyệt để tải gói Colab GPU. Chạy trên T4, tải checkpoint và nhập lại bên dưới trước khi kích hoạt.</p></div><a class="btn o s" href="/api/v1/ai/colab"><i data-lucide="notebook-pen"></i>Tải baseline CPU</a></section>
  <section class="card ai-model-import"><h3>Nhập model đã huấn luyện</h3><form data-model-import><div><p>Gói model từ notebook (.zip, tối đa 18 MB)</p><div class="ai-model-file"><label class="btn o s ai-model-file-choice"><input type="file" name="file" accept=".zip,application/zip" required aria-label="Chọn gói model từ notebook"><span>Chọn gói model</span></label><span data-model-file-name>Chưa chọn tệp</span></div></div><button class="btn s" type="submit"><i data-lucide="upload"></i>Nhập model</button></form><p class="studio-muted">Ứng dụng nhận trọng số JSON có SHA-256. Nhập gói xong, xem đánh giá bên dưới rồi chọn model phục vụ dự đoán.</p></section>
  <section class="card ai-model-import"><h3>Nhập checkpoint GPU · phân loại ngành</h3><form data-gpu-model-import><div><p>ZIP ViSoBERT từ Colab (tối đa 450 MB). Máy chủ đối chiếu snapshot đã duyệt và suy luận trước khi nhận.</p><div class="ai-model-file"><label class="btn o s ai-model-file-choice"><input type="file" name="file" accept=".zip,application/zip" required aria-label="Chọn checkpoint GPU"><span>Chọn checkpoint GPU</span></label><span data-model-file-name>Chưa chọn tệp</span></div><label>SHA-256 được Colab in ra<input class="inp" name="sha256" required minlength="64" maxlength="64" pattern="[a-fA-F0-9]{64}" autocomplete="off"></label></div><button class="btn s" type="submit">Kiểm tra và nhập GPU</button></form><p class="studio-muted">Giữ nguyên các tập đã duyệt, so sánh baseline trên cùng dữ liệu và chọn bằng validation. Nhập model chưa tự kích hoạt.</p></section></div></details>
  <p class="ai-encoder-state"><i data-lucide="${data.encoder.ready ? 'circle-check' : 'circle-dashed'}"></i>Tìm theo nghĩa tiếng Việt: ${data.encoder.ready ? 'Đã sẵn sàng' : 'Chưa chuẩn bị encoder trên máy chủ'} · ${e(data.encoder.model)}</p>
  <section class="ai-model-section"><div class="studio-section-title"><h2>Model đang phục vụ</h2><span class="chip tint-c">${activeModels.length}</span></div><div class="ai-model-grid">${activeModels.map(card).join('') || '<p class="card">Chưa có model đang phục vụ.</p>'}</div></section>
  ${historyModels.length ? `<details class="card ai-model-history"><summary><span><b>Phiên bản thử nghiệm và lịch sử</b><small>${historyModels.length} phiên bản chưa kích hoạt</small></span><i data-lucide="chevron-down" aria-hidden="true"></i></summary><div class="ai-model-grid">${historyModels.map(card).join('')}</div></details>` : ''}`;
}

export function bindModelActions(owner) {
  owner.main.addEventListener('change', event => {
    if (!event.target.matches('[data-model-import] input[type=file], [data-gpu-model-import] input[type=file]')) return;
    const name = event.target.closest('form').querySelector('[data-model-file-name]');
    name.textContent = event.target.files[0]?.name || 'Chưa chọn tệp';
  });
  owner.main.addEventListener('submit', async event => {
    if (!owner.active || owner.tab !== 'models' || !event.target.matches('[data-model-import], [data-gpu-model-import]')) return;
    event.preventDefault();
    if (owner.busy) return;
    const form = event.target;
    if (!form.reportValidity()) return;
    const data = new FormData(form), file = data.get('file'), gpu = form.matches('[data-gpu-model-import]');
    if (file.size > (gpu ? 450 : 18) * 1024 * 1024) { owner.error({ message: `Gói model tối đa ${gpu ? 450 : 18} MB.` }); return; }
    owner.busy = true;
    owner.saving = true;
    form.inert = true;
    try {
      if (gpu) {
        const csrf=decodeURIComponent(document.cookie.split('; ').find(row=>row.startsWith('koc_csrf='))?.split('=').slice(1).join('=') || '');
        const response=await fetch('/api/v1/ai/models/import-gpu',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/zip','X-CSRF-Token':csrf,'X-Model-SHA256':String(data.get('sha256')).trim()},body:file});
        const result=await response.json();if(!response.ok)throw new Error(result.message || 'Chưa nhập được checkpoint GPU.');
      } else await api('/api/v1/ai/models/import', { method: 'POST', form: data });
      await owner.loadModels();
      toast('Đã nhập model và báo cáo đánh giá.');
    } catch (error) { owner.error(error); }
    finally { owner.busy = false; owner.saving = false; form.inert = false; }
  });
  owner.main.addEventListener('click', async event => {
    const button = event.target.closest('[data-model-action="activate"]');
    if (!button || !owner.active || owner.tab !== 'models' || owner.busy) return;
    const id = button.dataset.modelId, active = button.dataset.modelActive === 'true';
    const checkbox = [...owner.main.querySelectorAll('[data-model-pilot]')].find(input => input.dataset.modelPilot === id);
    if (active && checkbox && !checkbox.checked) { owner.error({ message: 'Hãy xem giới hạn và xác nhận chế độ thử nghiệm trước khi kích hoạt.' }); return; }
    owner.busy = true;
    owner.saving = true;
    button.disabled = true;
    try {
      await api(`/api/v1/ai/models/${encodeURIComponent(id)}/activate`, { method: 'POST', data: { active, allow_pilot: !!checkbox?.checked } });
      await owner.loadModels();
      toast(active ? 'Đã kích hoạt model.' : 'Đã tắt model.');
    } catch (error) { owner.error(error); }
    finally { owner.busy = false; owner.saving = false; button.disabled = false; }
  });
}
