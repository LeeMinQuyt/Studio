const $ = id => document.getElementById(id);
const categories = ['Hoạt hình','Phim ảnh','Tình cảm','Kinh dị','Hài hước','Giáo dục','Đời sống','Sản phẩm','Khác'];
let category = categories[0];
let mode = 'video';
const optionsPanel = document.createElement('div');
optionsPanel.innerHTML = `<section id="product-options" class="mode-panel" hidden>
<h2>Ảnh quảng bá từ sản phẩm thật</h2><p>Ảnh gốc sẽ được gửi tới AI bạn chọn khi bấm tạo. Hãy dùng ảnh bạn có quyền sử dụng.</p>
<label class="field" for="product-file">Ảnh sản phẩm PNG / JPEG · tối đa 10 MB</label><input type="file" id="product-file" accept="image/png,image/jpeg">
<img id="upload-preview" alt="Ảnh sản phẩm đã chọn" hidden style="max-width:100%;max-height:240px">
<label class="field" for="product-aspect">Kích thước quảng bá</label><select id="product-aspect"><option value="1:1">Vuông · 1080 × 1080</option><option value="9:16">Dọc · 1080 × 1920</option><option value="16:9">Ngang · 1920 × 1080</option></select>
<label class="field" for="product-style">Phong cách</label><select id="product-style"><option value="studio">Chụp studio</option><option value="lifestyle">Đời sống</option><option value="luxury">Sang trọng</option><option value="minimal">Tối giản</option></select>
<p class="note">AI thay bối cảnh và ánh sáng dựa trên ảnh gốc. Cần đối chiếu nhãn/logo và hình dáng trước khi dùng. Bản này chưa ghép lớp chữ, giá hoặc logo riêng.</p></section>
<section id="series-options" class="mode-panel" hidden><h2>Thiết lập bộ phim</h2>
<div class="voice-inputs"><div><label class="field" for="episode-count">Số tập (2–24)</label><input type="number" id="episode-count" min="2" max="24" value="6"></div>
<div><label class="field" for="episode-duration">Mục tiêu phút / tập (1–10)</label><input type="number" id="episode-duration" min="1" max="10" value="3"></div></div>
<p class="note">Thời lượng thực phụ thuộc lời đọc. Tạo và duyệt hồ sơ trước, sau đó bấm tạo từng tập; mỗi tập phát sinh phí riêng.</p>
<label class="field" for="narrator-voice">Giọng người kể chuyện</label><input type="text" id="narrator-voice" maxlength="100" placeholder="Để trống dùng giọng cấu hình trong .env">
<details><summary>Giọng riêng cho tối đa 4 nhân vật</summary><p class="note">Nhập voice ID ElevenLabs hoặc tên giọng Gemini theo AI giọng đã chọn. Để trống sẽ dùng giọng người kể. Studio gán theo thứ tự nhân vật trong hồ sơ và giữ qua mọi tập.</p><div id="character-voices" class="voice-inputs"></div></details></section>`;
$('brief').after(optionsPanel);
for (let index=1; index<=4; index++) {
  const box = document.createElement('div'), label = document.createElement('label'), input = document.createElement('input');
  label.className = 'field'; label.htmlFor = 'character-voice-'+index; label.textContent = 'Nhân vật '+index;
  input.id = label.htmlFor; input.type='text'; input.maxLength=100; input.placeholder='Dùng giọng người kể'; box.append(label,input); $('character-voices').append(box);
}
const videoNotes = [...$('form').querySelectorAll('p.note')].filter(p => !p.closest('.mode-panel') && p.id !== 'mode-note');
function chooseMode(value) {
  mode = value;
  document.querySelectorAll('[data-mode]').forEach(b => {b.classList.toggle('active',b.dataset.mode===mode);b.setAttribute('aria-selected',String(b.dataset.mode===mode));});
  $('create').hidden = mode !== 'video'; $('product-options').hidden = mode !== 'product'; $('series-options').hidden = mode !== 'series';
  $('product-file').required = mode === 'product';
  for (const id of ['episode-count','episode-duration']) $(id).disabled = mode !== 'series';
  $('voice_provider').hidden = mode === 'product'; $('voice_provider').previousElementSibling.hidden = mode === 'product';
  videoNotes.forEach(p => {p.hidden = mode !== 'video';});
  document.querySelector('label[for=title]').textContent = mode === 'product' ? 'Tên sản phẩm / chiến dịch' : mode === 'series' ? 'Tên bộ phim' : 'Tiêu đề video';
  $('form').querySelector('.submit').textContent = mode === 'product' ? 'Tạo ảnh quảng bá →' : mode === 'series' ? 'Tạo hồ sơ bộ phim →' : 'Tạo video →';
  $('mode-note').textContent = mode === 'product' ? 'Chỉ cần API nội dung và ảnh đã chọn; không cần key giọng nói.' : mode === 'series' ? 'Lưu ảnh chuẩn, giọng và model dùng chung. Video vẫn là ảnh kể chuyện có giọng, chưa có diễn xuất chuyển động.' : '';
  $('feedback').textContent = '';
}
document.querySelectorAll('[data-mode]').forEach(b => { b.onclick = () => chooseMode(b.dataset.mode); });
let previewUrl;
$('product-file').onchange = () => {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  const file = $('product-file').files[0]; $('upload-preview').hidden = !file;
  if (file) {previewUrl=URL.createObjectURL(file);$('upload-preview').src=previewUrl;}
};
chooseMode('video');
for (const value of categories) {
  const button = document.createElement('button');
  button.type = 'button'; button.className = 'chip' + (value === category ? ' active' : ''); button.textContent = value;
  button.onclick = () => { category = value; document.querySelectorAll('#chips .chip').forEach(el => el.classList.remove('active')); button.classList.add('active'); };
  $('chips').append(button);
}
function element(tag, text) { const el = document.createElement(tag); if (text) el.textContent = text; return el; }
function link(job, name, title) {
  const el = element('a', title); el.href = '/media/' + job.id + '/' + name; el.target = '_blank'; el.rel = 'noopener';
  el.style.cssText = 'display:inline-block;margin:8px 14px 8px 0'; return el;
}
function player(job, file) {
  const video = element('video'); video.controls = true; video.preload = 'metadata';
  video.style.cssText = 'display:block;width:100%;max-height:420px;margin:12px 0';
  video.src = '/media/' + job.id + '/' + file;
  const track = element('track'); track.kind = 'subtitles'; track.label = 'Tiếng Việt'; track.srclang = 'vi'; track.default = true;
  track.src = video.src.replace('.mp4', '.vtt'); video.append(track); return video;
}
function card(job) {
  const row = element('div'); row.className = 'jobs'; row.id = 'job-' + job.id;
  row.append(element('strong', job.title), element('p', job.status + ' — ' + (job.message || '')));
  row.append(element('small', [job.text_provider, job.image_provider, job.voice_provider].filter(Boolean).join(' / ')));
  if (job.image) {
    const pair = element('div'); pair.className='product-pair';
    for (const [file, title] of [[job.source_image,'Ảnh sản phẩm gốc'],[job.image,'Ảnh quảng bá']]) {
      const figure=element('figure'), img=element('img');img.src='/media/'+job.id+'/'+file;img.alt=title;
      figure.append(img,element('figcaption',title));pair.append(figure);
    }
    row.append(pair,link(job,job.image,'Mở / tải ảnh PNG'),link(job,'review_report.json','Báo cáo đối chiếu'));
  }
  if (job.bible) {
    row.append(element('p', `${job.episode_count} tập · mục tiêu ${job.duration_minutes} phút/tập`),element('p',job.bible.setting));
    const cast=element('details');cast.open=true;cast.append(element('summary','Nhân vật và giọng được giữ cố định'));
    cast.append(element('p','Người kể: '+job.bible.voice_profiles.narrator));
    for(const char of job.bible.characters) cast.append(element('p',(char.name||char.character_id)+' · '+job.bible.voice_profiles[char.character_id]+' — '+char.appearance));
    row.append(cast);
    const outline=element('details');outline.append(element('summary','Đề cương toàn bộ các tập'));
    for(const ep of job.bible.episodes) outline.append(element('p',`Tập ${ep.number}: ${ep.title} — ${ep.outline}`));
    row.append(outline,link(job,'series-bible.json','Hồ sơ bộ phim JSON'));
  }
  if (job.api_calls) row.append(element('p', 'Lượt gọi API: ' + job.api_calls + '. Chi phí: chưa đối soát hóa đơn.'));
  if (job.video) {
    row.append(player(job, 'episode.mp4'), link(job, 'episode.mp4', 'Mở / tải video'), link(job, 'episode.srt', 'Phụ đề SRT'));
    for (const [index, file] of (job.clips || []).entries()) {
      const cut = (job.cut_plan || [])[index]; const details = element('details');
      details.append(element('summary', cut ? cut.title + ' · ' + (cut.end_s-cut.start_s).toFixed(1) + ' giây' : 'Đoạn ngắn ' + (index+1)));
      if (cut) details.append(element('p', cut.selection_reason));
      details.append(player(job, file), link(job, file, 'Mở / tải đoạn'), link(job, file.replace('.mp4', '.srt'), 'Phụ đề đoạn'));
      row.append(details);
    }
  }
  if (job.references?.length) {
    const details = element('details'); details.append(element('summary', 'Ảnh chuẩn nhân vật'));
    for (const file of job.references) {
      const img = element('img'); img.src = '/media/' + job.id + '/' + file; img.alt = file; img.loading = 'lazy';
      img.style.cssText = 'max-width:180px;max-height:240px;margin:8px'; details.append(img);
    } row.append(details);
  }
  if (job.review) {
    const details = element('details'); details.open = true; details.append(element('summary', 'Báo cáo trước khi duyệt'));
    const quality = job.review.quality;
    if (quality) {
      details.append(element('p', `${quality.width}×${quality.height} · ${quality.fps} FPS · ${quality.duration_s.toFixed(1)} giây`));
      const findings = [...quality.failures, ...quality.warnings];
      for (const clip of quality.clips || []) findings.push(...clip.failures.map(x => clip.file + ': ' + x), ...clip.warnings.map(x => clip.file + ': ' + x));
      for (const scene of job.review.visual || []) if (scene.needs_revision || scene.findings.length) findings.push(scene.scene_id + ': ' + (scene.findings.join('; ') || 'Cần xem lại hình.'));
      for (const finding of findings) details.append(element('p', '⚠ ' + finding));
    }
    for (const finding of job.review.text?.findings || job.review.findings || []) details.append(element('p', typeof finding === 'string' ? finding : JSON.stringify(finding)));
    for (const item of job.review.unverified || []) details.append(element('p', 'Chưa xác minh: ' + item));
    if (quality) details.append(link(job, 'review_report.json', 'Báo cáo JSON'), link(job, 'api-ledger.jsonl', 'Nhật ký API'));
    row.append(details);
  }
  if (job.status === 'Chờ duyệt') {
    const label = element('label'); label.style.display = 'block'; const check = element('input'); check.type = 'checkbox';
    label.append(check, document.createTextNode(job.kind==='product' ? ' Tôi đã đối chiếu ảnh gốc, nhãn/logo và cảnh báo.' : job.kind==='series' ? ' Tôi đã xem đề cương, ảnh chuẩn và mã giọng của các vai.' : ' Tôi đã xem video, các đoạn ngắn và các cảnh báo.'));
    const approve = element('button', job.kind==='product'?'Duyệt ảnh':job.kind==='series'?'Duyệt hồ sơ':'Duyệt video'); approve.type = 'button'; approve.className = 'chip'; approve.disabled = true;
    check.onchange = () => { approve.disabled = !check.checked; };
    approve.onclick = async () => { approve.disabled = true; try { const response = await fetch('/api/jobs/' + job.id + '/approve', {method:'POST'}); const result = await response.json(); if (!response.ok) throw Error(result.error); await load(); } catch (err) { alert(err.message); approve.disabled = false; } };
    row.append(label, approve);
  }
  return row;
}
const snapshots = new Map();
const seriesSnapshots = new Map();
async function loadSeries() {
  const response=await fetch('/api/series');if(!response.ok)throw Error('Không đọc được bộ phim');const series=await response.json();
  if(!series.length){$('series-list').textContent='Chưa có bộ phim nào.';return;}
  if(!seriesSnapshots.size)$('series-list').replaceChildren();
  for(const job of series){
    const signature=JSON.stringify(job);if(seriesSnapshots.get(job.id)===signature)continue;
    const row=card(job);row.id='series-'+job.id;
    for(const ep of [...job.episode_jobs].sort((a,b)=>a.episode_number-b.episode_number)){
      const line=element('div');line.className='series-episode';line.append(element('p',`Tập ${ep.episode_number}: ${ep.title} · ${ep.status}`));
      const view=element('button','Xem dự án tập');view.type='button';view.className='chip';
      view.onclick=async()=>{try{const r=await fetch('/api/jobs/'+ep.id);if(!r.ok)throw Error('Không đọc được tập');const data=await r.json();const current=$('job-'+ep.id);if(!current)$('jobs').prepend(card(data));$('job-'+ep.id).scrollIntoView({behavior:'smooth'});}catch(e){alert(e.message);}};
      line.append(view);row.append(line);
    }
    if(job.status==='Đã duyệt'){
      const approved=new Set(job.episode_jobs.filter(e=>e.status==='Đã duyệt').map(e=>e.episode_number));
      let next=1;while(approved.has(next))next++;
      if(next>job.episode_count)row.append(element('p','Đã hoàn thành và duyệt đủ bộ phim.'));
      else {
        const attempts=job.episode_jobs.filter(e=>e.episode_number===next), failed=['Lỗi','Bị gián đoạn','Cần sửa nội dung','Cần sửa chất lượng'];
        const pending=attempts.some(e=>!failed.includes(e.status));
        if(pending)row.append(element('p',`Tập ${next} đang xử lý hoặc chờ bạn duyệt.`));
        else{
          const retry=attempts.length>0, button=element('button',retry?`Tạo lại tập ${next} (có phí)`:`Tạo tập ${next}`);button.className='submit';button.type='button';
          button.onclick=async()=>{button.disabled=true;try{const r=await fetch('/api/series/'+job.id+'/episodes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({retry})});const data=await r.json();if(!r.ok)throw Error(data.error);await load();}catch(e){alert(e.message);button.disabled=false;}};
          row.append(button);
        }
      }
    }
    const current=$('series-'+job.id);if(current)current.replaceWith(row);else $('series-list').append(row);
    seriesSnapshots.set(job.id,signature);
  }
}
let loading = false;
async function load() {
  if (loading) return; loading = true;
  try {
    await loadSeries();
    const response = await fetch('/api/jobs'); if (!response.ok) throw Error('Không đọc được dự án'); const jobs = (await response.json()).filter(j=>j.kind!=='series');
    if (!jobs.length) { $('jobs').textContent = 'Chưa có dự án nào.'; return; }
    if (!snapshots.size) $('jobs').replaceChildren();
    for (let i = 0; i < jobs.length; i++) {
      const job = jobs[i], signature = JSON.stringify(job);
      if (snapshots.get(job.id) === signature) continue; // Preserve playback during polling.
      const existing = $('job-' + job.id), replacement = card(job);
      if (existing) existing.replaceWith(replacement); else $('jobs').insertBefore(replacement, $('jobs').children[i] || null);
      snapshots.set(job.id, signature);
    }
  } catch (err) { $('feedback').textContent = err.message; } finally { loading = false; }
}
fetch('/api/status').then(r => r.json()).then(status => {
  $('status').replaceChildren();
  for (const [key, name] of [['gemini','GEMINI_API_KEY'],['openai','OPENAI_API_KEY'],['elevenlabs','ELEVENLABS_API_KEY'],['elevenlabs_voice','ELEVENLABS_VOICE_ID'],['ffmpeg','FFmpeg']]) $('status').append(element('p', name + ': ' + (status[key] ? 'đã cấu hình' : 'chưa cấu hình')));
  $('status').append(element('p', 'Chỉ cần key của AI đã chọn. ElevenLabs dùng cho phụ đề ở cả hai lựa chọn giọng. Lưu key trong .env, sau đó khởi động lại Docker.'));
  $('status').append(element('p', 'Skill nội bộ: ' + (status.skills || []).join(', ')));
}).catch(() => { $('status').textContent = 'Chưa kết nối được Studio.'; });
$('form').onsubmit = async event => {
  event.preventDefault(); const button = event.currentTarget.querySelector('.submit'); button.disabled = true;
  try {
    const data = {kind:mode,title:$('title').value, brief:$('brief').value, format:document.querySelector('[name=format]:checked').value, category};
    for (const field of ['text_provider','image_provider','voice_provider']) data[field] = $(field).value;
    if(mode==='product'){
      const file=$('product-file').files[0];if(!file||file.size>10*1024*1024||!['image/png','image/jpeg'].includes(file.type))throw Error('Chọn ảnh PNG/JPEG tối đa 10 MB.');
      $('feedback').textContent='Đang tải và kiểm tra ảnh sản phẩm…';
      const upload=await fetch('/api/uploads',{method:'POST',headers:{'Content-Type':file.type},body:file});const asset=await upload.json();if(!upload.ok)throw Error(asset.error);
      Object.assign(data,{upload_id:asset.upload_id,aspect:$('product-aspect').value,style:$('product-style').value});
    }
    if(mode==='series')Object.assign(data,{episode_count:Number($('episode-count').value),duration_minutes:Number($('episode-duration').value),narrator_voice:$('narrator-voice').value.trim(),character_voices:[1,2,3,4].map(i=>$('character-voice-'+i).value.trim())});
    const response = await fetch('/api/jobs', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
    const result = await response.json(); if (!response.ok) throw Error(result.error);
    $('feedback').textContent = 'Đã bắt đầu. Theo dõi tiến trình bên dưới.'; await load();
  } catch (err) { $('feedback').textContent = 'Không thể bắt đầu: ' + err.message; } finally { button.disabled = false; }
};
load(); setInterval(load, 5000);
