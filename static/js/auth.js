function persistSession(username, data) {
    try {
        const payload = {
            hdxToken: data.hdxToken || '',
            username: username || data.account?.nickname || '',
            accessToken: data.tokens?.accessToken || '',
            jwtToken: data.tokens?.jwtToken || '',
            nickname: data.account?.nickname || '',
            account: data.account || {},
            savedAt: Date.now(),
        };
        localStorage.setItem(LS_SESSION, JSON.stringify(payload));
        if (payload.username) localStorage.setItem(LS_LAST_USER, payload.username);
    } catch (e) {}
}
function clearSavedSession() { try { localStorage.removeItem(LS_SESSION); } catch (e) {} }

function applySession(data) {
    currentSessionData = data;
    renderAccountState(data);
}

async function tryAutoRestore() {
    let saved = null;
    try { saved = JSON.parse(localStorage.getItem(LS_SESSION) || 'null'); } catch (e) {}
    const lastUser = (() => { try { return localStorage.getItem(LS_LAST_USER) || ''; } catch (e) { return ''; } })();
    if (lastUser && !document.getElementById('username').value) document.getElementById('username').value = lastUser;
    if (!saved) return;

    const origin = getAutoOrigin();

    if (saved.hdxToken) {
        try {
            const res = await fetch(`${origin}/api/huydaixuvn/lc79/me?token=${encodeURIComponent(saved.hdxToken)}`);
            if (res.ok) {
                const data = await res.json();
                if (data && data.success) {
                    applySession(data);
                    persistSession(saved.username || data.account?.nickname || '', data);
                    Toast.fire({ icon: 'success', title: 'Đã khôi phục phiên' });
                    return;
                }
            }
        } catch (e) {}
    }

    if (saved.accessToken && saved.jwtToken && saved.nickname) {
        try {
            const res = await fetch(`${origin}/api/restore`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    accessToken: saved.accessToken, jwtToken: saved.jwtToken,
                    nickname: saved.nickname, account: saved.account || {},
                })
            });
            if (res.ok) {
                const data = await res.json();
                if (data && data.success) {
                    applySession(data);
                    persistSession(saved.username || data.account?.nickname || '', data);
                    Toast.fire({ icon: 'success', title: 'Đã khôi phục từ token' });
                    return;
                }
            }
        } catch (e) {}
    }

    clearSavedSession();
}

function normalizeRanks(raw) {
    if (Array.isArray(raw) && raw.length >= 2) { const vals = raw.map(Number); if (vals[0] === 0 && vals.every((v, i) => i === 0 || v >= vals[i-1])) return vals; }
    return DEFAULT_RANKS.slice();
}
function deriveLevelFromPoint(point, ranks) { let level = 1; for (let i = 0; i < ranks.length; i++) { if (point >= ranks[i]) level = i + 1; else break; } return Math.max(1, Math.min(level, ranks.length)); }
function computeVipView(vip) {
    const ranks = normalizeRanks(vip.ranks);
    const point = Number(vip.point || 0);
    const maxLevel = ranks.length;
    let level = Math.round(Number(vip.level || 1));
    if (point > 0) level = deriveLevelFromPoint(point, ranks);
    level = Math.max(1, Math.min(level, maxLevel));
    let currentFloor, nextTarget, nextLevel, pointsNeeded, pct;
    if (level < maxLevel) {
        currentFloor = ranks[level - 1]; nextTarget = ranks[level]; nextLevel = level + 1;
        pointsNeeded = Math.max(0, nextTarget - point);
        const span = Math.max(1, nextTarget - currentFloor);
        pct = Math.min(100, Math.max(0, ((point - currentFloor) / span) * 100));
    } else { currentFloor = ranks[max_level - 1]; nextTarget = ranks[max_level - 1]; nextLevel = level; pointsNeeded = 0; pct = 100; }
    return { level, nextLevel, currentFloor, nextTarget, pointsNeeded, pct: Math.round(pct * 100) / 100, ranks, point };
}
function setLoading(isLoading) {
    const sb = document.getElementById('submitBtn'); const bt = document.getElementById('btnText'); const bs = document.getElementById('btnSpinner');
    sb.disabled = isLoading; bt.textContent = isLoading ? 'ĐANG XỬ LÝ...' : 'ĐĂNG NHẬP';
    bs.classList.toggle('hidden', !isLoading); sb.classList.toggle('opacity-60', isLoading);
}

document.getElementById('loginForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const un = document.getElementById('username').value.trim();
    const pw = document.getElementById('password').value.trim();
    if (!un || !pw) { Swal.fire({ icon: 'warning', title: 'Thiếu thông tin', text: 'Nhập đầy đủ tài khoản và mật khẩu.', confirmButtonColor: '#0f172a', confirmButtonText: 'Đã hiểu' }); return; }
    setLoading(true);
    try {
        const res = await fetch(`${getAutoOrigin()}/api/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ un, pw }) });
        const data = await res.json();
        if (!res.ok || !data.success) { alertError('Đăng nhập thất bại', data.message || 'Thông tin không hợp lệ.'); return; }
        applySession(data);
        persistSession(un, data);
        Toast.fire({ icon: 'success', title: `Đã kết nối ${data.account?.nickname || un}` });
    } catch (err) { alertError('Lỗi kết nối', 'Không thể kết nối tới máy chủ.'); }
    finally { setLoading(false); }
});

function renderAccountState(data) {
    const { account, vip, tokens, hdxToken } = data;
    const view = computeVipView(vip);
    document.getElementById('accNickname').textContent = account.nickname || '---';
    document.getElementById('vipBadgeLevel').textContent = `VIP ${view.level}`;
    document.getElementById('vinBalance').textContent = formatNumber(account.vinTotal, 0);
    document.getElementById('xuBalance').textContent = formatNumber(account.xuTotal, 0);
    document.getElementById('walletBalancePill').textContent = `${formatNumber(account.vinTotal, 0)} VIN`;
    document.getElementById('vipCurrentLevel').textContent = `VIP ${view.level}`;
    document.getElementById('pointExchangeable').textContent = formatNumber(vip.pointExchangeable, 4);
    document.getElementById('vipTotalPoint').textContent = formatNumber(view.point, 5);
    document.getElementById('vipNextTarget').textContent = formatNumber(view.nextTarget, 0);
    document.getElementById('nextVipLabel').textContent = `VIP ${view.nextLevel}`;
    document.getElementById('pointsNeeded').textContent = formatNumber(view.pointsNeeded, 2);
    document.getElementById('vipProgressBar').style.width = `${view.pct}%`;
    document.getElementById('progressPercentText').textContent = `${view.pct}%`;
    document.getElementById('seekCurrentVip').textContent = view.level;
    document.getElementById('seekNextVip').textContent = view.nextLevel;
    document.getElementById('currentFloorText').textContent = formatNumber(view.currentFloor, 0);
    document.getElementById('nextTargetText').textContent = formatNumber(view.nextTarget, 0);
    document.getElementById('sessionVipFallback').textContent = formatNumber(account.sessionVippoint, 0);
    document.getElementById('ranksPreview').textContent = view.ranks.map(formatShort).join('/');
    document.getElementById('hdxTokenBox').textContent = hdxToken || '---';
    document.getElementById('accessTokenBox').textContent = tokens.accessToken || '---';
    document.getElementById('jwtTokenBox').textContent = tokens.jwtToken || '---';
    refreshApiDocsUrls(hdxToken || 'hdx-{token_acc}');
    document.getElementById('headerStatusBadge').innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> ${account.nickname}`;
    document.getElementById('headerLogoutBtn').classList.remove('hidden');
    document.getElementById('loginCard').classList.add('hidden');
    document.getElementById('accountCard').classList.remove('hidden');
}

document.getElementById('headerLogoutBtn').addEventListener('click', () => {
    currentSessionData = null; loadedBanks = []; loadedWallets = [];
    stopTxAuto(); stopTxMd5Auto();
    closeServiceSubView(); closeWalletSubView();
    clearSavedSession();
    document.getElementById('password').value = '';
    document.getElementById('vipProgressBar').style.width = '0%';
    document.getElementById('progressPercentText').textContent = '0%';
    document.getElementById('accountCard').classList.add('hidden');
    document.getElementById('loginCard').classList.remove('hidden');
    document.getElementById('headerLogoutBtn').classList.add('hidden');
    document.getElementById('headerStatusBadge').innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-slate-400"></span> Chưa đăng nhập`;
    refreshApiDocsUrls();
});

document.getElementById('refreshVipBtn').addEventListener('click', async () => {
    const token = currentSessionData?.hdxToken;
    if (!token) { alertError('Chưa có Token', 'Hãy đăng nhập trước.'); return; }
    try {
        const res = await fetch(`${getAutoOrigin()}/api/huydaixuvn/lc79/vippoint?token=${encodeURIComponent(token)}`);
        const parsed = await res.json();
        if (!res.ok || !parsed.trang_thai) { alertError('Đồng bộ thất bại', parsed.loi || 'Token không hợp lệ.'); return; }
        currentSessionData.vip.level = parsed.vip_hien_tai;
        currentSessionData.vip.nextLevel = parsed.vip_tiep_theo;
        currentSessionData.vip.currentFloor = parsed.moc_vip_hien_tai;
        currentSessionData.vip.point = parsed.diem_vippoint;
        currentSessionData.vip.pointExchangeable = parsed.diem_doi_thuong;
        currentSessionData.vip.pointsNeeded = parsed.diem_can_len_vip;
        currentSessionData.vip.nextTarget = parsed.moc_vip_tiep_theo;
        currentSessionData.vip.progressPercent = parsed.tien_do_phan_tram;
        renderAccountState(currentSessionData);
        Toast.fire({ icon: 'success', title: 'Đã đồng bộ VIP Point' });
    } catch (err) { alertError('Lỗi đồng bộ', 'Không gọi được API vippoint.'); }
});
