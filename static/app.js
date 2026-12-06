// app.js — vanilla JS SPA для Rooms PDF Extractor
// SPEC §5: один экран, клавиатура первична, автосохранение, state.json

(function() {
    // DOM
    const svg = document.getElementById('plan-svg');
    const group = document.getElementById('zoom-pan-group');
    const queue = document.getElementById('flag-queue');
    const countEl = document.getElementById('queue-count');
    const diffView = document.getElementById('diff-view');
    const diffContent = document.getElementById('diff-content');
    const btnConfirm = document.getElementById('confirm-diff');
    const btnCancel = document.getElementById('cancel-diff');

    // Состояние
    let walls = window.__INITIAL_WALLS__ || [];
    let flags = window.__INITIAL_FLAGS__ || [];
    let cursor = window.__INITIAL_STATE__?.cursor || 0;
    let transform = { x: 0, y: 0, scale: 1 };
    let isPanning = false;
    let lastMouse = { x: 0, y: 0 };
    let currentFlagId = null;

    // Zoom/pan
    svg.addEventListener('wheel', (e) => {
        e.preventDefault();
        const rect = svg.getBoundingClientRect();
        const mouseX = e.clientX - rect.left;
        const mouseY = e.clientY - rect.top;
        const factor = e.deltaY > 0 ? 0.9 : 1.1;
        transform.scale = Math.min(Math.max(transform.scale * factor, 0.1), 10);
        transform.x = mouseX - (mouseX - transform.x) * factor;
        transform.y = mouseY - (mouseY - transform.y) * factor;
        applyTransform();
    }, { passive: false });

    svg.addEventListener('mousedown', (e) => {
        if (e.button !== 1 && e.button !== 0) return;
        isPanning = true;
        lastMouse = { x: e.clientX, y: e.clientY };
        svg.style.cursor = 'grabbing';
    });

    window.addEventListener('mousemove', (e) => {
        if (!isPanning) return;
        transform.x += e.clientX - lastMouse.x;
        transform.y += e.clientY - lastMouse.y;
        lastMouse = { x: e.clientX, y: e.clientY };
        applyTransform();
    });

    window.addEventListener('mouseup', () => {
        isPanning = false;
        svg.style.cursor = '';
    });

    function applyTransform() {
        group.setAttribute('transform',
            `translate(${transform.x}, ${transform.y}) scale(${transform.scale})`);
    }

    // Отрисовка стен
    function renderWalls() {
        group.innerHTML = '';
        walls.forEach(w => {
            if (!w.vertices || w.vertices.length < 2) return;
            const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
            const d = w.vertices.map((v, i) => `${i === 0 ? 'M' : 'L'} ${v[0]} ${v[1]}`).join(' ') + ' Z';
            path.setAttribute('d', d);
            path.setAttribute('fill', 'none');
            path.setAttribute('stroke', '#333');
            path.setAttribute('stroke-width', '1');
            path.setAttribute('data-id', w.id);
            const title = document.createElementNS('http://www.w3.org/2000/svg', 'title');
            title.textContent = w.id;
            path.appendChild(title);
            group.appendChild(path);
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
        // Показываем diff того, что изменится
        const flag = flags.find(f => f.id === flagId);
        if (!flag) return;
        diffContent.textContent = JSON.stringify({
            flag: flag.id,
            type: flag.type,
            priority: flag.priority,
            wall_ids: flag.wall_ids,
            action: 'keep | not_wall | defer | open_passage',
        }, null, 2);
        diffView.style.display = 'block';
    }

    // Клавиатура
    window.addEventListener('keydown', (e) => {
        if (e.target.tagName === 'INPUT') return;
        switch (e.key) {
            case 'Enter': nextFlag(); break;
            case ' ': confirmDecision(); e.preventDefault(); break;
            case 'd': case 'D': deferFlag(); break;
            case 'o': case 'O': openPassage(); break;
        }
    });

    function nextFlag() {
        cursor = (cursor + 1) % Math.max(flags.length, 1);
        saveState({ cursor });
        renderQueue();
        if (flags[cursor]) selectFlag(flags[cursor].id);
    }

    async function confirmDecision() {
        if (!currentFlagId) return;
        await fetch('/api/decision', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                action: 'keep',
                subject: { kind: 'flag', id: currentFlagId, wall_ids: [] },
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
            body: JSON.stringify({ flag_id: currentFlagId }),
        });
        nextFlag();
    }

    async function openPassage() {
        if (!currentFlagId) return;
        // O — пометить как открытый проход
        await fetch('/api/decision', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                action: 'open_passage',
                subject: { kind: 'flag', id: currentFlagId, wall_ids: [] },
                payload: { passage: true },
                session: 'ui',
            }),
        });
        nextFlag();
    }

    async function saveState(state) {
        await fetch('/api/state', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(state),
        });
    }

    btnConfirm.addEventListener('click', confirmDecision);
    btnCancel.addEventListener('click', () => { diffView.style.display = 'none'; });

    // Init
    renderWalls();
    renderQueue();
    if (flags[cursor]) selectFlag(flags[cursor].id);
})();