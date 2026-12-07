// app.js — vanilla JS SPA с tabs этапов и state machine по stage
// SPEC §5: клавиатура, batch (A), undo (U), freeze, merge 5.73

(function() {
    // DOM
    const overlay = document.getElementById('overlay');
    const queueEl = document.getElementById('queue');
    const statusEl = document.getElementById('status');
    const btnPrev = document.getElementById('btn-prev');
    const btnNext = document.getElementById('btn-next');
    const btnBatch = document.getElementById('btn-batch');
    const btnUndo = document.getElementById('btn-undo');
    const btnFreeze = document.getElementById('btn-freeze');
    const currentEl = document.getElementById('current');

    // --- state machine ---
    const state = {
        stage: 1,
        queue: [],        // элементы текущего stage
        current: null,    // текущий элемент
        decided: new Set(),
        undoStack: [],    // для undo
        batchMode: false,
    };

    // subject kind per stage
    function stageKind(stage) {
        if (stage === 1) return 'flag';
        if (stage === 3) return 'opening';
        if (stage === 4 || stage === 5) return 'room';
        return null;
    }

    // --- bootstrap ---
    async function loadStage(n) {
        state.stage = n;
        document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', +t.dataset.stage === n));
        const r = await fetch(`/api/stage/${n}`);
        const d = await r.json();
        state.queue = d.queue || [];
        state.decided = new Set();
        updateStatus(d);
        updateQueue();
        updateCurrent();
        await drawOverlay(n);
    }

    // --- tabs ---
    document.querySelectorAll('.tab').forEach(t => {
        t.addEventListener('click', () => loadStage(+t.dataset.stage));
    });

    // --- queue render ---
    function updateQueue() {
        const q = state.queue;
        queueEl.innerHTML = q.slice(0, 50).map(item =>
            `<div class="q-item ${item.id===state.current?.id?'active':''}" data-id="${item.id}">
             <span class="q-id">${item.id}</span>
             <span class="q-type">${item.type || item.status || item.kind || ''}</span>
           </div>`
        ).join('');
        queueEl.querySelectorAll('.q-item').forEach(qi =>
            qi.addEventListener('click', () => selectItem(qi.dataset.id))
        );
    }

    // --- current item render (per stage) ---
    function updateCurrent() {
        const c = state.current;
        if (!c) {
            currentEl.innerHTML = '<p>все элементы разобраны</p>';
            return;
        }
        if (state.stage === 1) return renderStage1(c);
        if (state.stage === 3) return renderStage3(c);
        if (state.stage === 4) return renderStage4(c);
        if (state.stage === 5) return renderStage5(c);
        if (state.stage === 6) return renderStage6();
        if (state.stage === 7) return renderStage7();
        currentEl.innerHTML = `<p>stage ${state.stage}: ${c.id}</p>`;
    }

    function renderStage1(c) {
        currentEl.innerHTML = `
        <h3>${c.id} · ${c.type || 'флаг'} · ${c.mm || ''}</h3>
        <p>${c.text || ''}</p>
        <button onclick="decide('keep')">1 · верна</button>
        <button onclick="decide('not_wall')">2 · не стена</button>
        <button onclick="decide('add_wall')">3 · добавить</button>
        <button onclick="decide('thickness')">4 · толщина</button>
        <button onclick="decide('defer')">S · отложить</button>`;
    }

    function renderStage3(c) {
        currentEl.innerHTML = `
        <h3>${c.id} · ${c.status || ''} · ${c.gap_mm||''} мм</h3>
        <p>passage: ${c.passage ? 'да' : 'нет'}</p>
        <button onclick="decide('passage')">O · открытый проход</button>
        <button onclick="decide('keep')">пропустить</button>
        <button onclick="decide('defer')">S · отложить</button>`;
    }

    function renderStage4(c) {
        currentEl.innerHTML = `
        <h3>${c.id} · ${c.area_m2||''} м²</h3>
        <p>${c.why ? c.why.join('; ') : ''}</p>
        <button onclick="decide('confirm')">Space · подтвердить</button>
        <button onclick="decide('exclude')">X · исключить</button>
        <button onclick="startMerge('${c.id}')">M · объединить…</button>
        <button onclick="decide('defer')">S · отложить</button>`;
    }

    function renderStage5(c) {
        const types = ['Гостиничный номер','Санузел','Прихожая','Коридор','Лестница',
                       'Лифтовый холл','Шахта','Вентканал','Техпомещение','не определён'];
        const sel = types.map(t => `<option ${t===c.type?'selected':''}>${t}</option>`).join('');
        let mergeBtn = '';
        // 5.73 merge UI: если это маленькая лестница (<10 м²), предложить объединить
        if (c.type === 'Лестница' && c.area_m2 && c.area_m2 < 10) {
            mergeBtn = `<button onclick="startMerge('${c.id}')">M · объединить с 53.03 м²</button>`;
        }
        currentEl.innerHTML = `
        <h3>${c.id} · ${c.area_m2||''} м²</h3>
        <p>${c.why ? c.why.join('; ') : ''}</p>
        <select id="type-select">${sel}</select>
        <button onclick="decideType(document.getElementById('type-select').value)">подтвердить тип</button>
        <button onclick="decide('exclude')">X · исключить</button>
        ${mergeBtn}
        <button onclick="decide('defer')">S · отложить</button>`;
    }

    function renderStage6() {
        currentEl.innerHTML = `
        <h3>Этап 6 · сборка</h3>
        <p>rooms_final: <span id="cnt-final">?</span>, Excel + PNG</p>
        <button onclick="rebuild()">R · пересобрать</button>
        <button onclick="freezeStage(6)">F · зафиксировать этап 6</button>`;
        // загрузить count
        fetch('/api/state').then(r=>r.json()).then(d => {
            const el = document.getElementById('cnt-final');
            if (el && d.rooms_final) el.textContent = d.rooms_final;
        }).catch(()=>{});
    }

    function renderStage7() {
        currentEl.innerHTML = `
        <h3>Этап 7 · выпуск</h3>
        <p>MANIFEST + verify_release R1-R8 + подпись</p>
        <button onclick="buildManifest()">M · собрать MANIFEST</button>
        <button onclick="verifyRelease()">V · проверить release</button>
        <button onclick="openRelease()">O · открыть out/release/</button>
        <button onclick="freezeStage(7)">F · выпустить (v1.4-ux-complete)</button>`;
    }

    // --- selectItem: сделать item передним в очереди ---
    function selectItem(id) {
        const i = state.queue.findIndex(x => x.id === id);
        if (i > 0) {
            state.queue.unshift(...state.queue.splice(0, i));
            updateQueue();
            updateCurrent();
        }
    }

    // --- decide ---
    async function decide(action, payload = {}) {
        if (!state.current) return;
        const sid = state.current.id;
        const body = {
            schema: 1,
            stage: state.stage,
            user: 'web',
            ts: new Date().toISOString(),
            subject: {
                kind: stageKind(state.stage),
                id: sid,
                wall_ids: state.current.wall_ids || []
            },
            action: action,
            payload: payload || {},
            session: getSession()
        };
        let ok = true;
        try {
            const r = await fetch('/api/decision', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body),
            });
            if (!r.ok) ok = false;
        } catch (e) { ok = false; }
        if (!ok) { alert('ошибка: ' + action); return; }
        state.undoStack.push({action, id: sid});
        state.queue.shift();
        state.current = state.queue[0] || null;
        updateQueue(); updateCurrent();
    }

    function decideType(type) { return decide('select_type', {type: type}); }

    // --- merge ---
    function startMerge(id) {
        const other = prompt('ID для объединения (например, R036):');
        if (!other) return;
        decide('merge', {merge_with: other});
    }

    // --- batch ---
    function toggleBatch() {
        state.batchMode = !state.batchMode;
        btnBatch.classList.toggle('active', state.batchMode);
        if (state.batchMode) applyBatch();
    }

    async function applyBatch() {
        if (!state.current) return;
        const key = state.current.type || state.current.status;
        const batch = state.queue.filter(x => (x.type || x.status) === key);
        if (!confirm(`Batch: применить "${state.current.type || state.current.status}" к ${batch.length} элементам?`)) {
            state.batchMode = false;
            btnBatch.classList.remove('active');
            return;
        }
        for (const item of batch) {
            await decide('not_wall', {});
        }
        state.batchMode = false;
        btnBatch.classList.remove('active');
    }

    // --- undo (real API call) ---
    async function undo() {
        if (!state.undoStack.length && !state.current) return;
        const id = state.undoStack.length ? state.undoStack.pop().id : state.current.id;
        const r = await fetch('/api/undo', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({stage: state.stage, subject_id: id, user: 'web', session: getSession()})
        });
        if (!r.ok) { alert('undo: ' + (await r.text())); return; }
        await loadStage(state.stage);
    }

    // --- keyboard ---
    document.addEventListener('keydown', (e) => {
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
        const k = e.key.toLowerCase();
        if (k === 'j') next();
        else if (k === 'k') prev();
        else if (k === '1') decide('keep');
        else if (k === '2') decide('not_wall');
        else if (k === '3') decide('add_wall');
        else if (k === '4') decide('thickness');
        else if (k === 's') decide('defer');
        else if (k === 'o') decide('passage');
        else if (k === 'a') toggleBatch();
        else if (k === 'u') undo();
        else if (k === ' ') { e.preventDefault(); decide('confirm'); }
    });

    function next() {
        if (state.queue.length > 1) {
            state.queue.push(state.queue.shift());
            updateQueue(); updateCurrent();
        }
    }
    function prev() {
        if (state.queue.length > 1) {
            state.queue.unshift(state.queue.pop());
            updateQueue(); updateCurrent();
        }
    }

    // --- overlay ---
    async function drawOverlay(n) {
        try {
            const r = await fetch(`/api/overlay?stage=${n}`);
            const d = await r.json();
            drawOverlayData(d);
        } catch (e) { /* без overlay — пустой canvas */ }
    }

    function drawOverlayData(data) {
        if (!overlay || !data) return;
        const ctx = overlay.getContext('2d');
        const img = document.getElementById('plan');
        const w = img.naturalWidth || 1000;
        const h = img.naturalHeight || 800;
        overlay.width = w;
        overlay.height = h;
        ctx.clearRect(0, 0, w, h);
        const bbox = data.bbox || [0, 0, w, h];
        const [x0, y1_] = [bbox[0], bbox[1]];
        // простая отрисовка: считаем scale из bbox
        const scale = w / Math.max(1, bbox[2] - bbox[0]);
        // стены
        (data.walls || []).forEach(wall => {
            if (!wall.vertices || wall.vertices.length < 2) return;
            ctx.strokeStyle = 'rgba(0,0,0,0.6)';
            ctx.lineWidth = 1;
            ctx.beginPath();
            wall.vertices.forEach((v, i) => {
                const px = (v[0] - bbox[0]) * scale;
                const py = (v[1] - bbox[1]) * scale;
                if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
            });
            ctx.stroke();
        });
        // открытое пространство (открытые проёмы) — красные точки
        ((data.openings || data.rooms || []) || []).forEach(o => {
            if (!o.id) return;
            const px = (o.x || bbox[0]) * scale;
            const py = (o.y || bbox[1]) * scale;
            ctx.fillStyle = 'red';
            ctx.beginPath();
            ctx.arc(px, py, 4, 0, Math.PI * 2);
            ctx.fill();
        });
    }

    // --- freeze ---
    async function freezeStage(stage) {
        const comment = prompt('Комментарий к фиксации (≥20 символов):') || '';
        if (!comment || comment.length < 20) {
            alert('Комментарий должен быть ≥20 символов');
            return;
        }
        const r = await fetch('/api/freeze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ force: true, comment: comment, stage: stage }),
        });
        if (!r.ok) {
            const err = await r.json();
            alert('Ошибка: ' + (err.detail || err.error || JSON.stringify(err)));
        } else {
            alert('зафиксировано');
        }
    }

    // --- stage 6/7 helpers ---
    async function rebuild() {
        const r = await fetch('/api/rebuild', {method: 'POST'});
        if (!r.ok) { alert('rebuild: ' + (await r.text())); return; }
        const d = await r.json();
        alert(`пересобрано: rooms_final=${d.rooms_final}`);
        loadStage(6);
    }

    async function buildManifest() {
        const r = await fetch('/api/build-manifest', {method: 'POST'});
        if (!r.ok) { alert('manifest: ' + (await r.text())); return; }
        alert('MANIFEST собран');
    }

    async function verifyRelease() {
        const r = await fetch('/api/verify-release');
        const d = await r.json();
        alert(d.ok ? 'R1-R8 PASS' : 'R1-R8 FAIL: ' + (d.errors||[]).join('; '));
    }

    async function openRelease() {
        const r = await fetch('/api/release-files');
        const d = await r.json();
        if (d.files) {
            alert('Файлы в out/release/:\n' + d.files.join('\n'));
        }
    }

    // --- helpers ---
    function getSession() {
        return sessionStorage.getItem('sid') || (sessionStorage.setItem('sid', crypto.randomUUID()), sessionStorage.getItem('sid'));
    }

    function updateStatus(d) {
        if (statusEl) {
            const solved = d.decisions ? d.decisions.length : 0;
            statusEl.textContent = `этап ${state.stage}: ${solved} решено, ${state.queue.length} осталось`;
        }
    }

    // bootstrap
    loadStage(1);

    if (btnPrev) btnPrev.addEventListener('click', prev);
    if (btnNext) btnNext.addEventListener('click', next);
    if (btnBatch) btnBatch.addEventListener('click', toggleBatch);
    if (btnUndo) btnUndo.addEventListener('click', undo);
    if (btnFreeze) btnFreeze.addEventListener('click', () => freezeStage(state.stage));
})();