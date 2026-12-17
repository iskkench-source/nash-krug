/* НАШ КРУГ — фронтенд. Всё общение с сервером через /api. */
(() => {
  const $ = (id) => document.getElementById(id);
  const api = async (path, options = {}) => {
    const res = await fetch(path, { credentials: 'same-origin', ...options });
    if (!res.ok) {
      let msg = 'Что-то пошло не так';
      try { msg = (await res.json()).error || msg; } catch (_) {}
      throw new Error(msg);
    }
    return res.json();
  };
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const toast = (msg) => {
    const el = document.createElement('div');
    el.className = 'toast'; el.textContent = msg;
    $('toasts').appendChild(el);
    setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 250); }, 2600);
  };

  let photos = [], quotes = [], currentCat = 'all', query = '', lbIndex = 0, uploadedBlob = null;
  let isAdmin = false;

  /* ---------- ВХОД ---------- */
  const openApp = (role) => {
    isAdmin = role === 'admin';
    $('roleLabel').textContent = isAdmin ? 'админ' : 'свой';
    $('adminLink').hidden = !isAdmin;
    $('gate').hidden = true;
    $('app').hidden = false;
    loadData();
  };
  // Если уже заходил — просто пускаем по cookie
  api('/api/me').then(r => { if (r.role) openApp(r.role); }).catch(() => {});
  $('gateForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData(); fd.append('code', $('codeInput').value.trim());
    try {
      const r = await api('/api/gate', { method: 'POST', body: fd });
      openApp(r.role);
      toast(r.role === 'admin' ? 'Привет, админ' : 'Добро пожаловать в круг');
    } catch (err) {
      $('gateError').hidden = false;
    }
  });

  /* ---------- ДАННЫЕ ---------- */
  async function loadData() {
    try {
      [photos, quotes] = await Promise.all([api('/api/photos'), api('/api/quotes')]);
      $('statusCount').textContent = photos.length;
      renderFeed(); renderQuotes();
    } catch (err) { toast(err.message); }
  }
  const visible = () => photos.filter(p => {
    const cat = currentCat === 'all' || p.category === currentCat;
    const q = query.toLowerCase();
    const text = `${p.title} ${p.note} ${p.tags.join(' ')}`.toLowerCase();
    return cat && (!q || text.includes(q));
  });

  function renderFeed() {
    const list = visible(), grid = $('grid');
    $('empty').hidden = list.length > 0;
    grid.innerHTML = list.map((p, i) => `
      <article class="card">
        <div class="card-photo" data-open="${i}">
          <img src="${esc(p.image)}" alt="${esc(p.title)}" loading="lazy"
               onerror="this.style.opacity='.25'" />
          <div class="card-tags">${p.tags.map(t => `<span class="tag">${esc(t)}</span>`).join('')}</div>
        </div>
        <div class="card-body">
          <h3 class="card-title" data-open="${i}">${esc(p.title) || 'Без названия'}</h3>
          <p class="card-note">«${esc(p.note) || ' moment для своих'}»</p>
          <div class="card-foot">
            <div class="card-actions">
              <button class="mini-btn ${p.liked ? 'liked' : ''}" data-like="${p.id}">🔥 ${p.likes}</button>
              <button class="mini-btn" data-open="${i}">💬 ${p.comments.length}</button>
              ${isAdmin ? `<button class="mini-btn" data-delphoto="${p.id}">✕</button>` : ''}
            </div>
            <button class="open-link" data-open="${i}">Открыть →</button>
          </div>
        </div>
      </article>`).join('');

    grid.querySelectorAll('[data-open]').forEach(el => el.addEventListener('click', () => openLightbox(+el.dataset.open)));
    grid.querySelectorAll('[data-like]').forEach(el => el.addEventListener('click', async () => {
      try { const r = await api(`/api/photos/${el.dataset.like}/like`, { method: 'POST' });
        const p = photos.find(x => x.id === +el.dataset.like); if (p) { p.likes = r.likes; p.liked = r.liked; } renderFeed();
      } catch (err) { toast(err.message); }
    }));
    grid.querySelectorAll('[data-delphoto]').forEach(el => el.addEventListener('click', async (e) => {
      e.stopPropagation();
      if (!confirm('Удалить кадр?')) return;
      try { await api(`/api/photos/${el.dataset.delphoto}`, { method: 'DELETE' });
        await loadData(); toast('Кадр удалён');
      } catch (err) { toast(err.message); }
    }));
  }

  function renderQuotes() {
    $('quotesList').innerHTML = quotes.map(q => `
      <div class="quote-card">
        <button class="del" data-delq="${q.id}">удалить</button>
        <p>«${esc(q.text)}»</p>
        <div class="who">— ${esc(q.author)}</div>
      </div>`).join('') || '<p class="empty">Пока ни одной цитаты. Добавь первую.</p>';
    $('quotesList').querySelectorAll('[data-delq]').forEach(b => b.addEventListener('click', async () => {
      await api(`/api/quotes/${b.dataset.delq}`, { method: 'DELETE' });
      quotes = quotes.filter(q => q.id !== +b.dataset.delq); renderQuotes();
    }));
  }

  /* ---------- ФИЛЬТРЫ И ПОИСК ---------- */
  $('pills').addEventListener('click', (e) => {
    const btn = e.target.closest('.pill'); if (!btn) return;
    currentCat = btn.dataset.cat;
    $('pills').querySelectorAll('.pill').forEach(p => p.classList.toggle('is-active', p === btn));
    renderFeed();
  });
  $('searchToggle').addEventListener('click', () => {
    $('searchWrap').hidden = !$('searchWrap').hidden;
    if (!$('searchWrap').hidden) $('searchInput').focus();
  });
  $('searchInput').addEventListener('input', (e) => { query = e.target.value.trim(); renderFeed(); });

  /* ---------- ТАБЫ ---------- */
  const switchTab = (name) => {
    ['feed', 'quotes', 'track', 'invite'].forEach(t => { $('tab-' + t).hidden = t !== name; });
    document.querySelectorAll('.nav-item').forEach(b => b.classList.toggle('is-active', b.dataset.tab === name));
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };
  document.querySelectorAll('.nav-item').forEach(b => b.addEventListener('click', () => switchTab(b.dataset.tab)));

  /* ---------- ЗАГРУЗКА ФОТО ---------- */
  const openUpload = () => { $('uploadSheet').hidden = false; };
  const closeUpload = () => { $('uploadSheet').hidden = true; };
  $('addBtn').addEventListener('click', openUpload);
  $('emptyAdd').addEventListener('click', openUpload);
  $('uploadClose').addEventListener('click', closeUpload);
  $('uploadSheet').addEventListener('click', (e) => { if (e.target === $('uploadSheet')) closeUpload(); });

  $('fileInput').addEventListener('change', async (e) => {
    const file = e.target.files[0]; if (!file) return;
    $('dropHint').hidden = true; $('converting').hidden = false;
    try { uploadedBlob = await processImage(file);
      $('preview').src = URL.createObjectURL(uploadedBlob); $('preview').hidden = false;
    } catch (err) { toast('Не вышло обработать фото'); $('dropHint').hidden = false; }
    $('converting').hidden = true;
  });

  async function processImage(file) {
    let blob = file;
    const name = (file.name || '').toLowerCase();
    if (name.endsWith('.heic') || name.endsWith('.heif') || /heic|heif/.test(file.type)) {
      if (window.heic2any) {
        const out = await heic2any({ blob: file, toType: 'image/jpeg', quality: .85 });
        blob = Array.isArray(out) ? out[0] : out;
      }
    }
    const dataUrl = await new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = ev => { const img = new Image();
        img.onload = () => {
          const max = 1400; let w = img.width, h = img.height;
          if (w > max || h > max) { if (w > h) { h = Math.round(h * max / w); w = max; } else { w = Math.round(w * max / h); h = max; } }
          const c = document.createElement('canvas'); c.width = w; c.height = h;
          c.getContext('2d').drawImage(img, 0, 0, w, h);
          resolve(c.toDataURL('image/jpeg', .82));
        };
        img.onerror = reject; img.src = ev.target.result;
      };
      r.onerror = reject; r.readAsDataURL(blob);
    });
    const res = await fetch(dataUrl); return await res.blob();
  }

  $('uploadForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!uploadedBlob) { toast('Сначала выбери фото'); return; }
    const fd = new FormData();
    fd.append('file', uploadedBlob, 'photo.jpg');
    fd.append('title', $('upTitle').value.trim() || 'Момент для своих');
    fd.append('category', $('upCategory').value);
    fd.append('tags', $('upTags').value.trim());
    fd.append('note', $('upNote').value.trim());
    fd.append('author', $('upAuthor').value.trim() || 'Свой');
    const btn = e.submitter; if (btn) btn.disabled = true;
    try {
      await api('/api/photos/upload', { method: 'POST', body: fd });
      closeUpload(); e.target.reset(); uploadedBlob = null;
      $('preview').hidden = true; $('dropHint').hidden = false;
      switchTab('feed'); await loadData(); toast('Кадр в круге');
    } catch (err) { toast(err.message); }
    if (btn) btn.disabled = false;
  });

  /* ---------- ЦИТАТЫ ---------- */
  $('quoteForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData();
    fd.append('text', $('quoteText').value.trim()); fd.append('author', $('quoteAuthor').value.trim());
    try { await api('/api/quotes', { method: 'POST', body: fd });
      e.target.reset(); await loadData(); toast('Цитата в фонде');
    } catch (err) { toast(err.message); }
  });

  /* ---------- ЛАЙТБОКС ---------- */
  function openLightbox(i) {
    lbIndex = i; updateLightbox(); $('lightbox').hidden = false;
  }
  const closeLightbox = () => { $('lightbox').hidden = true; };
  $('lbClose').addEventListener('click', closeLightbox);
  $('lbPrev').addEventListener('click', () => navigate(-1));
  $('lbNext').addEventListener('click', () => navigate(1));
  const navigate = (step) => { const l = visible(); if (!l.length) return;
    lbIndex = (lbIndex + step + l.length) % l.length; updateLightbox(); };

  function updateLightbox() {
    const p = visible()[lbIndex]; if (!p) return;
    const l = visible();
    $('lbCounter').textContent = `${lbIndex + 1} / ${l.length}`;
    $('lbImage').src = p.image;
    $('lbDownload').href = p.image;
    $('lbTitle').textContent = p.title || 'Момент для своих';
    $('lbNote').textContent = p.note ? `«${p.note}»` : '';
    $('lbLikeCount').textContent = p.likes;
    $('lbLike').classList.toggle('liked', !!p.liked);
    $('lbDelete').hidden = !isAdmin;
    $('lbComments').innerHTML = p.comments.length
      ? p.comments.map(c => `<div class="comment"><b>${esc(c.author)}:</b> ${esc(c.text)}${isAdmin ? ` <button class="del-comment" data-delc="${c.id}">✕</button>` : ''}</div>`).join('')
      : '<p class="none">Комментов пока нет — напиши первым</p>';
    $('lbComments').querySelectorAll('[data-delc]').forEach(b => b.addEventListener('click', async () => {
      await api(`/api/comments/${b.dataset.delc}`, { method: 'DELETE' });
      p.comments = p.comments.filter(c => c.id !== +b.dataset.delc);
      updateLightbox(); renderFeed();
    }));
  }
  $('lbDelete').addEventListener('click', async () => {
    const p = visible()[lbIndex]; if (!p) return;
    if (!confirm('Удалить кадр из архива?')) return;
    try { await api(`/api/photos/${p.id}`, { method: 'DELETE' });
      closeLightbox(); await loadData(); toast('Кадр удалён');
    } catch (err) { toast(err.message); }
  });
  $('lbLike').addEventListener('click', async () => {
    const p = visible()[lbIndex]; if (!p) return;
    try { const r = await api(`/api/photos/${p.id}/like`, { method: 'POST' });
      p.likes = r.likes; p.liked = r.liked; updateLightbox(); renderFeed();
    } catch (err) { toast(err.message); }
  });
  $('lbCommentForm').addEventListener('submit', async (e) => {
    e.preventDefault(); const p = visible()[lbIndex]; if (!p) return;
    const fd = new FormData(); fd.append('text', $('lbCommentInput').value.trim());
    try { const c = await api(`/api/photos/${p.id}/comments`, { method: 'POST', body: fd });
      p.comments.push(c); $('lbCommentInput').value = ''; updateLightbox(); renderFeed();
    } catch (err) { toast(err.message); }
  });

  // Жесты: свайп и двойной тап
  const stage = $('lbStage'); let sx = 0, sy = 0, lastTap = 0;
  stage.addEventListener('touchstart', e => { if (e.touches.length === 1) { sx = e.touches[0].clientX; sy = e.touches[0].clientY; } }, { passive: true });
  stage.addEventListener('touchend', e => {
    if (!e.changedTouches.length) return;
    const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy)) { navigate(dx < 0 ? 1 : -1); return; }
    const now = Date.now();
    if (now - lastTap < 300 && Math.abs(dx) < 15) {
      $('lbLike').click();
      const h = $('heartBurst'); h.classList.remove('burst'); void h.offsetWidth; h.classList.add('burst');
    }
    lastTap = now;
  });

  /* ---------- ИНВАЙТ ---------- */
  $('copyInvite').addEventListener('click', async () => {
    const text = `Наш Круг — закрытый архив однокашников. Код доступа: 2026. Заходи: ${location.href}`;
    try { await navigator.clipboard.writeText(text); } catch (_) {}
    toast('Приглашение скопировано');
  });

  /* ---------- ВАЙБ ---------- */
  let audioCtx = null, playing = false, timer = null;
  $('synthBtn').addEventListener('click', () => {
    const btn = $('synthBtn');
    if (!playing) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!audioCtx) audioCtx = new AC();
      if (audioCtx.state === 'suspended') audioCtx.resume();
      const chords = [[174.61,220,261.63,329.63],[164.81,196,246.94,293.66],[146.83,174.61,220,261.63],[130.81,164.81,196,246.94]];
      let step = 0;
      const play = () => { if (!playing) return; const now = audioCtx.currentTime;
        chords[step++ % chords.length].forEach(f => {
          const o = audioCtx.createOscillator(), g = audioCtx.createGain();
          o.type = 'sine'; o.frequency.setValueAtTime(f, now);
          g.gain.setValueAtTime(.0001, now);
          g.gain.exponentialRampToValueAtTime(.035, now + .5);
          g.gain.exponentialRampToValueAtTime(.0001, now + 2.6);
          o.connect(g); g.connect(audioCtx.destination); o.start(now); o.stop(now + 2.7);
        });
      };
      playing = true; play(); timer = setInterval(play, 2800);
      btn.textContent = '⏸ Пауза'; $('eq').classList.add('on'); document.querySelector('.vinyl').classList.add('playing');
    } else {
      playing = false; clearInterval(timer);
      btn.textContent = '▶ Включить вайб'; $('eq').classList.remove('on'); document.querySelector('.vinyl').classList.remove('playing');
    }
  });

  /* ---------- PWA ---------- */
  const manifest = { name: 'НАШ КРУГ — только для своих', short_name: 'Наш Круг', start_url: '.', display: 'standalone',
    background_color: '#100e0b', theme_color: '#100e0b', description: 'Закрытый фотоархив однокашников' };
  const link = document.createElement('link'); link.rel = 'manifest';
  link.href = URL.createObjectURL(new Blob([JSON.stringify(manifest)], { type: 'application/json' }));
  document.head.appendChild(link);
})();
