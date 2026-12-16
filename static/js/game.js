function mergeHistory(key, serverList) {
    const storeKey = 'hdx_hist_' + key;
    let local = [];
    try { local = JSON.parse(localStorage.getItem(storeKey) || '[]'); } catch (e) {}
    const map = new Map();
    const put = (h) => {
        if (!h || h.id === null || h.id === undefined) return;
        const id = h.id;
        const prev = map.get(id);
        if (!prev) { map.set(id, { ...h }); return; }
        const merged = { ...prev, ...h };
        const prevDices = Array.isArray(prev.xuc_xac) ? prev.xuc_xac : [];
        const newDices = Array.isArray(h.xuc_xac) ? h.xuc_xac : [];
        if (!newDices.length && prevDices.length) merged.xuc_xac = prevDices;
        if (newDices.length) merged.xuc_xac = newDices;
        if (merged.tong_xuc_xac === undefined || merged.tong_xuc_xac === null)
            merged.tong_xuc_xac = prev.tong_xuc_xac ?? h.tong_xuc_xac ?? 0;
        merged.ket_qua = merged.ket_qua || prev.ket_qua || h.ket_qua || '';
        merged.ket_qua_vn = merged.ket_qua_vn || prev.ket_qua_vn || h.ket_qua_vn || '';
        merged.thoi_gian = merged.thoi_gian || prev.thoi_gian || h.thoi_gian || 0;
        map.set(id, merged);
    };
    (Array.isArray(serverList) ? serverList : []).forEach(put);
    local.forEach(put);
    const mergedList = [...map.values()].sort((a, b) => Number(b.id) - Number(a.id)).slice(0, 100);
    try { localStorage.setItem(storeKey, JSON.stringify(mergedList)); } catch (e) {}
    return mergedList;
}

function loadLocalHistory(key) {
    try { return JSON.parse(localStorage.getItem('hdx_hist_' + key) || '[]'); } catch (e) { return []; }
}

function renderHistoryList(elId, list) {
    const el = document.getElementById(elId);
    if (!el) return;
    if (!Array.isArray(list) || list.length === 0) {
        el.innerHTML = `<div class="stat p-4 text-center text-[11px] text-slate-500">Chưa có lịch sử phiên</div>`;
        return;
    }
    el.innerHTML = list.map(h => {
        const raw = String(h.ket_qua || '').toUpperCase();
        const cls = raw === 'TAI' ? 'tai' : (raw === 'XIU' ? 'xiu' : '');
        const badgeCls = raw === 'TAI' ? 'badge-tai' : (raw === 'XIU' ? 'badge-xiu' : 'badge-neutral');
        const label = h.ket_qua_vn || raw || '?';
        const dices = Array.isArray(h.xuc_xac) ? h.xuc_xac : [];
        const diceHtml = [0, 1, 2].map(i => `<span class="dice-sm">${dices[i] ?? '·'}</span>`).join('');
        const ts = Number(h.thoi_gian || 0);
        const timeStr = ts > 0 ? new Date(ts * 1000).toLocaleTimeString('vi-VN', { hour12: false }) : '';
        const taiCount = h.tongsonguoidattai ?? 0;
        const xiuCount = h.tongsonguoidatxiu ?? 0;
        return `<div class="hist-row ${cls}">
            <div class="leading-tight">
                <div class="text-[11px] font-extrabold text-slate-900 mono">#${h.id ?? '?'}</div>
                <div class="text-[9px] text-slate-400 mono mt-0.5">${timeStr}</div>
            </div>
            <div class="flex items-center gap-1">${diceHtml}
                <span class="ml-2 text-[10px] font-bold text-slate-600 mono">T:${h.tong_xuc_xac ?? '?'}</span>
            </div>
            <div class="text-right leading-tight">
                <span class="inline-block px-2 py-0.5 rounded text-[10px] font-extrabold ${badgeCls}">${label}</span>
                <div class="text-[9px] text-slate-500 mono mt-1">T:${taiCount} · X:${xiuCount}</div>
            </div>
        </div>`;
    }).join('');
}

function renderLocalHistory(key, elId) {
    renderHistoryList(elId, loadLocalHistory(key));
}

function setDice(elId, val) {
    const el = document.getElementById(elId);
    if (!el) return;
    el.textContent = val ?? '?';
    el.classList.remove('pop');
    void el.offsetWidth;
    el.classList.add('pop');
}
function setResultBadge(elId, raw, vn) {
    const el = document.getElementById(elId);
    if (!el) return;
    el.textContent = vn || raw || '---';
    el.classList.remove('badge-tai', 'badge-xiu', 'badge-neutral', 'badge-betting');
    const up = String(raw || '').toUpperCase();
    if (up === 'TAI' || up === 'TÀI') el.classList.add('badge-tai');
    else if (up === 'XIU' || up === 'XỈU') el.classList.add('badge-xiu');
    else el.classList.add('badge-neutral');
}
function setStateBadge(elId, state) {
    const el = document.getElementById(elId);
    if (!el) return;
    const s = String(state || '').toUpperCase();
    el.textContent = s || '---';
    el.classList.remove('badge-tai', 'badge-xiu', 'badge-neutral', 'badge-betting');
    if (s === 'BETTING') el.classList.add('badge-betting');
    else el.classList.add('badge-neutral');
}

async function fetchTaixiuSession() {
    const token = currentSessionData?.hdxToken;
    if (!token) { Toast.fire({ icon: 'warning', title: 'Chưa đăng nhập' }); return; }
    const loadingBox = document.getElementById('taixiuLoadingBox');
    const resultBox = document.getElementById('taixiuResultBox');
    const btn = document.getElementById('taixiuRefreshBtn');
    loadingBox.classList.remove('hidden'); loadingBox.textContent = 'Đang kết nối WebSocket (chờ tối đa 15s)...';
    resultBox.classList.add('hidden'); btn.disabled = true; btn.classList.add('opacity-60');
    try {
        const res = await fetch(`${getAutoOrigin()}/api/huydaixuvn/lc79/taixiu?token=${encodeURIComponent(token)}`);
        const data = await res.json();
        if (!res.ok || !data.trang_thai) { loadingBox.textContent = data.loi || 'Không lấy được phiên.'; return; }

        loadingBox.classList.add('hidden'); resultBox.classList.remove('hidden');

        document.getElementById('txLatestPhien').textContent = data.phien ?? '---';
        setDice('txLatestDice1', data.xuc_xac_1);
        setDice('txLatestDice2', data.xuc_xac_2);
        setDice('txLatestDice3', data.xuc_xac_3);
        document.getElementById('txLatestTong').textContent = data.tong ?? 0;
        setResultBadge('txLatestKetQua', data.ket_qua, data.ket_qua);
        document.getElementById('txLatestNguoiTai').textContent = formatNumber(data.tongsonguoidattai, 0);
        document.getElementById('txLatestNguoiXiu').textContent = formatNumber(data.tongsonguoidatxiu, 0);

        const cur = data.phien_hien_tai || {};
        document.getElementById('txCurrentId').textContent = cur.id ?? '---';
        setStateBadge('txCurrentState', cur.trang_thai_phien);
        document.getElementById('txCurrentTongCuoc').textContent = formatNumber(cur.tong_cuoc, 0);
        document.getElementById('txCurrentCuocTai').textContent = formatNumber(cur.tong_dat_tai, 0);
        document.getElementById('txCurrentCuocXiu').textContent = formatNumber(cur.tong_dat_xiu, 0);
        document.getElementById('txCurrentNguoiTai').textContent = formatNumber(cur.tongsonguoidattai, 0);
        document.getElementById('txCurrentNguoiXiu').textContent = formatNumber(cur.tongsonguoidatxiu, 0);

        const tk = data.tai_khoan || {};
        document.getElementById('txYourBalance').textContent = formatNumber(tk.balance, 0);
        document.getElementById('txJackpot').textContent = cur.jackpot ? 'CÓ' : 'Không';

        const merged = mergeHistory('tx', data.lich_su || []);
        renderHistoryList('txHistoryList', merged);
    } catch (err) { loadingBox.textContent = 'Lỗi kết nối.'; }
    finally { btn.disabled = false; btn.classList.remove('opacity-60'); }
}
document.getElementById('taixiuRefreshBtn').addEventListener('click', fetchTaixiuSession);

function stopTxAuto() {
    txAutoRunning = false;
    if (txAutoTimer) { clearTimeout(txAutoTimer); txAutoTimer = null; }
    const btn = document.getElementById('taixiuAutoBtn');
    if (btn) { btn.textContent = '🔴 Auto'; btn.classList.remove('btn-amber'); btn.classList.add('btn-ghost'); }
}
async function txAutoLoop() {
    if (!txAutoRunning) return;
    await fetchTaixiuSession();
    if (txAutoRunning) txAutoTimer = setTimeout(txAutoLoop, 2500);
}
document.getElementById('taixiuAutoBtn').addEventListener('click', () => {
    const btn = document.getElementById('taixiuAutoBtn');
    if (txAutoRunning) { stopTxAuto(); return; }
    txAutoRunning = true;
    btn.textContent = '⏸ Đang auto';
    btn.classList.add('btn-amber'); btn.classList.remove('btn-ghost');
    txAutoLoop();
});

async function fetchTaixiuMd5Session() {
    const token = currentSessionData?.hdxToken;
    if (!token) { Toast.fire({ icon: 'warning', title: 'Chưa đăng nhập' }); return; }
    const loadingBox = document.getElementById('taixiumd5LoadingBox');
    const resultBox = document.getElementById('taixiumd5ResultBox');
    const btn = document.getElementById('taixiumd5RefreshBtn');
    loadingBox.classList.remove('hidden'); loadingBox.textContent = 'Đang kết nối WebSocket (chờ tối đa 15s)...';
    resultBox.classList.add('hidden'); btn.disabled = true; btn.classList.add('opacity-60');
    try {
        const res = await fetch(`${getAutoOrigin()}/api/huydaixuvn/lc79/taixiumd5?token=${encodeURIComponent(token)}`);
        const data = await res.json();
        if (!res.ok || !data.trang_thai) { loadingBox.textContent = data.loi || 'Không lấy được phiên TXMD5.'; return; }

        loadingBox.classList.add('hidden'); resultBox.classList.remove('hidden');

        document.getElementById('txmd5LatestPhien').textContent = data.phien ?? '---';
        setDice('txmd5LatestDice1', data.xuc_xac_1);
        setDice('txmd5LatestDice2', data.xuc_xac_2);
        setDice('txmd5LatestDice3', data.xuc_xac_3);
        document.getElementById('txmd5LatestTong').textContent = data.tong ?? 0;
        setResultBadge('txmd5LatestKetQua', data.ket_qua, data.ket_qua);
        document.getElementById('txmd5LatestNguoiTai').textContent = formatNumber(data.tongsonguoidattai, 0);
        document.getElementById('txmd5LatestNguoiXiu').textContent = formatNumber(data.tongsonguoidatxiu, 0);

        const cur = data.phien_hien_tai || {};
        document.getElementById('txmd5CurrentId').textContent = cur.id ?? '---';
        setStateBadge('txmd5CurrentState', cur.trang_thai_phien);
        document.getElementById('txmd5SubTick').textContent = cur.sub_tick ?? '---';
        document.getElementById('txmd5HashText').textContent = cur.md5 || '---';
        document.getElementById('txmd5CurrentTongCuoc').textContent = formatNumber(cur.tong_cuoc, 0);
        document.getElementById('txmd5MaxBet').textContent = formatNumber(cur.cuoc_lon_nhat, 0);
        document.getElementById('txmd5CurrentCuocTai').textContent = formatNumber(cur.tong_dat_tai, 0);
        document.getElementById('txmd5CurrentCuocXiu').textContent = formatNumber(cur.tong_dat_xiu, 0);
        document.getElementById('txmd5CurrentNguoiTai').textContent = formatNumber(cur.tongsonguoidattai, 0);
        document.getElementById('txmd5CurrentNguoiXiu').textContent = formatNumber(cur.tongsonguoidatxiu, 0);

        const tk = data.tai_khoan || {};
        document.getElementById('txmd5YourBalance').textContent = formatNumber(tk.balance, 0);
        document.getElementById('txmd5Jackpot').textContent = cur.jackpot ? 'CÓ' : 'Không';

        const cs = data.phien_cua_ban || {};
        document.getElementById('txmd5BetAmount').textContent = formatNumber(cs.betAmount, 0);
        document.getElementById('txmd5BetType').textContent = cs.type ? String(cs.type).toUpperCase() : '---';
        document.getElementById('txmd5Won').textContent = formatNumber(cs.won, 0);
        document.getElementById('txmd5WonJackpot').textContent = formatNumber(cs.wonJackpot, 0);
        document.getElementById('txmd5RefundAmount').textContent = formatNumber(cs.refundAmount, 0);
        document.getElementById('txmd5Streak').textContent = `${cs.streakType || '---'} (${cs.streakLength ?? 0})`;

        const merged = mergeHistory('txmd5', data.lich_su || []);
        renderHistoryList('txmd5HistoryList', merged);
    } catch (err) { loadingBox.textContent = 'Lỗi kết nối.'; }
    finally { btn.disabled = false; btn.classList.remove('opacity-60'); }
}
document.getElementById('taixiumd5RefreshBtn').addEventListener('click', fetchTaixiuMd5Session);

function stopTxMd5Auto() {
    txmd5AutoRunning = false;
    if (txmd5AutoTimer) { clearTimeout(txmd5AutoTimer); txmd5AutoTimer = null; }
    const btn = document.getElementById('taixiumd5AutoBtn');
    if (btn) { btn.textContent = '🔴 Auto'; btn.classList.remove('btn-amber'); btn.classList.add('btn-ghost'); }
}
async function txmd5AutoLoop() {
    if (!txmd5AutoRunning) return;
    await fetchTaixiuMd5Session();
    if (txmd5AutoRunning) txmd5AutoTimer = setTimeout(txmd5AutoLoop, 2500);
}
document.getElementById('taixiumd5AutoBtn').addEventListener('click', () => {
    const btn = document.getElementById('taixiumd5AutoBtn');
    if (txmd5AutoRunning) { stopTxMd5Auto(); return; }
    txmd5AutoRunning = true;
    btn.textContent = '⏸ Đang auto';
    btn.classList.add('btn-amber'); btn.classList.remove('btn-ghost');
    txmd5AutoLoop();
});

tryAutoRestore();
