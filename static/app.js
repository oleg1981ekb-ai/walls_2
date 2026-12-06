// app.js — vanilla JS SPA для Rooms PDF Extractor
// SPEC §5: один экран, клавиатура первична, автосохранение, state.json

(function() {
    // DOM
    const overlay = document.getElementById('overlay');
    const queue = document.getElementById('flag-queue');
    const countEl = document.getElementById('queue-count');
    const diffView = document.getElementById('diff-view');
    const diffContent = document.getElementById('diff-content');
    const btnConfirm = document.getElementById('confirm-diff');
    const btnCancel = document.getElementById('cancel-diff');
    const planImg = document.getElementById('plan');

    // Состояние
    let walls = window.__INITIAL_WALLS__ || [];
    let flags = window.__INITIAL_FLAGS__ || [];
    let cursor = window.__INITIAL_STATE__?.cursor || 0;
    let currentFlagId = null;
    let overlayData = null;

    // Загрузка overlay: стены + флаги + bbox + мм/пт
    async function loadOverlay() {
        try {
            const r = await fetch('/api/overlay');
            overlayData = await r.json();
            drawOverlay(overlayData);
        } catch (e) {
            // если нет overlay — рисуем на пустом canvas
            drawOverlay(null);
        }
    }

    // Отрисовка overlay на canvas
    function drawOverlay(data) {
        const canvas = overlay;
        const ctx = canvas.getContext('2d');
        canvas.width = planImg.naturalWidth || 1000;
        canvas.height = planImg.naturalHeight || 800;

        if (!data) {
            // без данных — просто пустой холст
            return;
        }

        const bbox = data.bbox || [0, 0, 1000, 800];
        const [x0, y0, x1, y1] = bbox;
        const w = x1 - x0;
        const h = y1 - y0;
        const scale = canvas.width / (w || 1);

        // стены
        ctx.strokeStyle = 'rgba(0,0,0,0.6)';
        ctx.lineWidth = 1;
        (data.walls || []).forEach(wall => {
            if (!wall.vertices || wall.vertices.length < 2) return;
            ctx.beginPath();
            wall.vertices.forEach((v, i) => {
                const px = (v[0] - x0) * scale;
                const py = (v[1] - y0) * scale;
                if (i === 0) ctx.moveTo(px, py);
                else ctx.lineTo(px, py);
            });
            ctx.stroke();
        });

        // флаги
        (data.flags || []).forEach(f => {
            if (!f.x || !f.y) return;
            const px = (f.x - x0) * scale;
            const py = (f.y - y0) * scale;
            ctx.fillStyle = 'red';
            ctx.beginPath();
            ctx.arc(px, py, 4, 0, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = '#333';
            ctx.font = '12px sans-serif';
            ctx.fillText(f.id, px + 6, py);
        });
    }

    // Отрисовка флагов в очереди
    function renderQueue() {
        queue.innerHTML = '';
        flags.forEach(f => {
            const div = document.createElement('div');
            div.className = 'flag-item';
            div.dataset.flagId = f.id;
            div.textContent = `${f.id} [${f.type}] p${f.priority} (${f.x.toFixed(1)}, ${f.y.toFixed(1)})`;
            if (f.id === flags[cursor]?.id) div.style.borderLeft = '3px solid #1890ff';
            div.addEventListener('click', () => selectFlag(f.id));
            queue.appendChild(div);
        });
        countEl.textContent = `(${flags.length})`;
    }

    function selectFlag(flagId) {
        currentFlagId = flagId;
        cursor = flags.findIndex(f => f.id === flagId);
        renderQueue();
        showDiff(flagId);
    }

    function showDiff(flagId) {
        const flag = flags.find(f => f.id === flagId);
        if (!flag) return;
        diffContent.textContent = JSON.stringify({
            flag: flag.id,
            type: flag.type,
            priority: flag.priority,
            wall_ids: flag.wall_ids,
            action: '1 keep | 2 not_wall | 3 add_wall | 4 thickness',
        }, null, 2);
        diffView.style.display = 'block';
    }

    // Клавиатура (SPEC §5: клавиатура первична)
    window.addEventListener('keydown', (e) => {
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
        switch (e.key) {
            case '1': confirmDecision('keep'); break;
            case '2': confirmDecision('not_wall'); break;
            case '3': confirmDecision('add_wall'); break;
            case '4': confirmDecision('thickness'); break;
            case 'j': case 'J': nextFlag(); break;
            case 'k': case 'K': prevFlag(); break;
            case 's': case 'S': deferFlag(); break;
            case 'f': case 'F': freezeStage(); break;
            case 'Enter': nextFlag(); break;
            case ' ': confirmDecision('keep'); e.preventDefault(); break;
            case 'd': case 'D': deferFlag(); break;
            case 'o': case 'O': openPassage(); break;
        }
    });

    function nextFlag() {
        cursor = (cursor + 1) % Math.max(flags.length, 1);
        renderQueue();
        if (flags[cursor]) selectFlag(flags[cursor].id);
    }

    function prevFlag() {
        cursor = (cursor - 1 + Math.max(flags.length, 1)) % Math.max(flags.length, 1);
        renderQueue();
        if (flags[cursor]) selectFlag(flags[cursor].id);
    }

    async function confirmDecision(action) {
        if (!currentFlagId) return;
        await fetch('/api/decision', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                schema: 1,
                ts: new Date().toISOString(),
                stage: 1,
                user: 'ui',
                subject: { kind: 'flag', id: currentFlagId, wall_ids: [] },
                action: action,
                payload: {},
                session: 'ui',
            }),
        });
        nextFlag();
    }

    async function deferFlag() {
        if (!currentFlagId) return;
        await fetch('/api/defer', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ flag_id: currentFlagId, user: 'ui', session: 'ui' }),
        });
        nextFlag();
    }

    async function openPassage() {
        if (!currentFlagId) return;
        // TODO TASK 5: send to /api/passage → openings.json §3.4
        await fetch('/api/decision', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                schema: 1,
                ts: new Date().toISOString(),
                stage: 1,
                user: 'ui',
                subject: { kind: 'flag', id: currentFlagId, wall_ids: [] },
                action: 'passage_pending',
                payload: { passage: true },
                session: 'ui',
            }),
        });
        nextFlag();
    }

    async function freezeStage() {
        const comment = window.prompt('Комментарий к фиксации (≥20 символов):') || '';
        if (comment.length < 20) {
            alert('Комментарий должен быть ≥20 символов');
            return;
        }
        try {
            const r = await fetch('/api/freeze', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ force: true, comment: comment }),
            });
            if (r.ok) {
                const data = await r.json();
                alert('Этап 1 зафиксирован: ' + JSON.stringify(data));
            } else {
                const err = await r.json();
                alert('Ошибка: ' + (err.detail || err.error || JSON.stringify(err)));
            }
        } catch (e) {
            alert('Ошибка сети: ' + e.message);
        }
    }

    btnConfirm.addEventListener('click', () => confirmDecision('keep'));
    btnCancel.addEventListener('click', () => { diffView.style.display = 'none'; });

    // Init
    renderQueue();
    if (flags[cursor]) selectFlag(flags[cursor].id);
    loadOverlay();
})();
