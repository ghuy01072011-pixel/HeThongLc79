['gesturestart','gesturechange','gestureend'].forEach(ev => document.addEventListener(ev, e => e.preventDefault(), { passive: false }));
document.addEventListener('touchstart', e => { if (e.touches.length > 1) e.preventDefault(); }, { passive: false });
document.addEventListener('touchmove', e => { if (e.touches.length > 1) e.preventDefault(); }, { passive: false });
let lastTouchEnd = 0;
document.addEventListener('touchend', e => { const now = Date.now(); if (now - lastTouchEnd <= 300) e.preventDefault(); lastTouchEnd = now; }, { passive: false });
document.addEventListener('wheel', e => { if (e.ctrlKey) e.preventDefault(); }, { passive: false });
document.addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && ['+','-','=','0'].includes(e.key)) e.preventDefault(); });

const Toast = Swal.mixin({ toast: true, position: 'top-end', showConfirmButton: false, timer: 1800, timerProgressBar: true });
const DEFAULT_RANKS = [0, 10, 50, 100, 500, 1000, 5000, 15000, 50000];
const LS_SESSION = 'hdx_session_v2';
const LS_LAST_USER = 'hdx_last_user_v2';

let currentSessionData = null;
let loadedBanks = [];
let loadedWallets = [];
let cashinCountdownTimer = null;
let currentCashinUrl = '';
let txAutoRunning = false;
let txAutoTimer = null;
let txmd5AutoRunning = false;
let txmd5AutoTimer = null;

function getAutoOrigin() {
    return window.location.origin && window.location.origin !== 'null' ? window.location.origin : 'http://127.0.0.1:5000';
}

function refreshApiDocsUrls(hdxToken = 'hdx-{token_acc}') {
    const origin = getAutoOrigin();
    document.getElementById('baseOriginCode').textContent = origin;
    document.getElementById('docUrlLogin').textContent = `${origin}/api/huydaixuvn/lc79/login?token=${hdxToken}`;
    document.getElementById('docUrlJwt').textContent = `${origin}/api/huydaixuvn/lc79/jwt?token=${hdxToken}`;
    document.getElementById('docUrlVip').textContent = `${origin}/api/huydaixuvn/lc79/vippoint?token=${hdxToken}`;
    document.getElementById('docUrlGiftcode').textContent = `${origin}/api/huydaixuvn/lc79/giftcode?token=${hdxToken}&code=PUNICMCOG`;
    document.getElementById('docUrlCashin').textContent = `${origin}/api/huydaixuvn/lc79/cashin?token=${hdxToken}&amount=200000`;
    document.getElementById('docUrlBanks').textContent = `${origin}/api/huydaixuvn/lc79/banks?token=${hdxToken}`;
    document.getElementById('docUrlWallets').textContent = `${origin}/api/huydaixuvn/lc79/wallets?token=${hdxToken}`;
    document.getElementById('docUrlWithdraw').textContent = `${origin}/api/huydaixuvn/lc79/withdraw?token=${hdxToken}&type=MBB&number=101072011&name=NGUYEN%20VAN%20GIA%20HUY&amount=200000&otp=`;
    document.getElementById('docUrlTaixiu').textContent = `${origin}/api/huydaixuvn/lc79/taixiu?token=${hdxToken}`;
    document.getElementById('docUrlTaixiuMd5').textContent = `${origin}/api/huydaixuvn/lc79/taixiumd5?token=${hdxToken}`;
    const meEl = document.getElementById('docUrlMe');
    if (meEl) meEl.textContent = `${origin}/api/huydaixuvn/lc79/me?token=${hdxToken}`;
}
refreshApiDocsUrls();

function formatNumber(num, decimals = 0) {
    const n = Number(num || 0);
    return n.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}
function formatShort(n) { n = Number(n || 0); return n >= 1000 ? `${n/1000}K` : String(n); }
function alertError(title, text) { Swal.fire({ icon: 'error', title, text, confirmButtonColor: '#0f172a', confirmButtonText: 'Đóng' }); }

async function copyToClipboard(text, btnEl) {
    try {
        if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(text);
        else { const ta = document.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0'; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); document.body.removeChild(ta); }
        if (btnEl) { const orig = btnEl.innerHTML; btnEl.classList.add('copied'); btnEl.innerHTML = '✓'; setTimeout(() => { btnEl.classList.remove('copied'); btnEl.innerHTML = orig; }, 1400); }
        Toast.fire({ icon: 'success', title: 'Đã sao chép' });
        return true;
    } catch (err) { Toast.fire({ icon: 'error', title: 'Không thể sao chép' }); return false; }
}
document.addEventListener('click', async (e) => {
    const btn = e.target.closest('.copy-btn');
    if (!btn) return;
    if (btn.hasAttribute('data-copy-all')) {
        const hdx = document.getElementById('hdxTokenBox').textContent.trim();
        const acc = document.getElementById('accessTokenBox').textContent.trim();
        const jwt = document.getElementById('jwtTokenBox').textContent.trim();
        if (!hdx || hdx === '---') { Toast.fire({ icon: 'warning', title: 'Chưa có token' }); return; }
        await copyToClipboard(`HDX_TOKEN=${hdx}\nACCESS_TOKEN=${acc}\nJWT_TOKEN=${jwt}`, btn);
        return;
    }
    const tid = btn.dataset.copy;
    if (!tid) return;
    const el = document.getElementById(tid);
    if (!el) return;
    const text = el.textContent.trim();
    if (!text || text === '---' || text.startsWith('https://...')) { Toast.fire({ icon: 'warning', title: 'Chưa có dữ liệu để copy' }); return; }
    await copyToClipboard(text, btn);
});

const navButtons = document.querySelectorAll('.nav-btn');
const tabPanels = document.querySelectorAll('.tab-panel');
navButtons.forEach(btn => {
    btn.addEventListener('click', () => {
        const target = btn.dataset.tab;
        navButtons.forEach(b => b.classList.toggle('active', b === btn));
        tabPanels.forEach(panel => panel.classList.toggle('hidden', panel.id !== `tab-${target}`));
        if (target !== 'services') { closeServiceSubView(); stopTxAuto(); stopTxMd5Auto(); }
        if (target !== 'wallet') closeWalletSubView();
        window.scrollTo({ top: 0, behavior: 'smooth' });
    });
});

function openWalletSubView(name) {
    if (!currentSessionData) { Swal.fire({ icon: 'info', title: 'Chưa đăng nhập', text: 'Vui lòng đăng nhập ở tab Trang Chủ trước.', confirmButtonColor: '#0f172a', confirmButtonText: 'Đã hiểu' }); return; }
    document.getElementById('walletMenu').classList.add('hidden');
    document.getElementById('wallet-subview-cashin').classList.add('hidden');
    document.getElementById('wallet-subview-withdraw').classList.add('hidden');
    if (name === 'cashin') { document.getElementById('wallet-subview-cashin').classList.remove('hidden'); resetCashinResult(); }
    else if (name === 'withdraw') { document.getElementById('wallet-subview-withdraw').classList.remove('hidden'); loadBanksAndWallets(); }
    window.scrollTo({ top: 0, behavior: 'smooth' });
}
function closeWalletSubView() {
    if (cashinCountdownTimer) { clearInterval(cashinCountdownTimer); cashinCountdownTimer = null; }
    document.getElementById('walletMenu').classList.remove('hidden');
    document.getElementById('wallet-subview-cashin').classList.add('hidden');
    document.getElementById('wallet-subview-withdraw').classList.add('hidden');
}
function openCashInFromService() {
    const walletBtn = document.querySelector('.nav-btn[data-tab="wallet"]');
    if (walletBtn) walletBtn.click();
    openWalletSubView('cashin');
}

function openServiceSubView(name) {
    if (!currentSessionData) { Swal.fire({ icon: 'info', title: 'Chưa đăng nhập', text: 'Vui lòng đăng nhập ở tab Trang Chủ trước.', confirmButtonColor: '#0f172a', confirmButtonText: 'Đã hiểu' }); return; }
    document.getElementById('servicesMenu').classList.add('hidden');
    document.getElementById('subview-giftcode').classList.add('hidden');
    document.getElementById('subview-taixiu').classList.add('hidden');
    document.getElementById('subview-taixiumd5').classList.add('hidden');
    document.getElementById('subview-withdraw').classList.add('hidden');
    stopTxAuto(); stopTxMd5Auto();
    if (name === 'giftcode') document.getElementById('subview-giftcode').classList.remove('hidden');
    else if (name === 'taixiu') {
        document.getElementById('subview-taixiu').classList.remove('hidden');
        renderLocalHistory('tx', 'txHistoryList');
        fetchTaixiuSession();
    } else if (name === 'taixiumd5') {
        document.getElementById('subview-taixiumd5').classList.remove('hidden');
        renderLocalHistory('txmd5', 'txmd5HistoryList');
        fetchTaixiuMd5Session();
    } else if (name === 'withdraw') {
        document.getElementById('subview-withdraw').classList.remove('hidden');
        loadBanksAndWallets();
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
}
function closeServiceSubView() {
    stopTxAuto(); stopTxMd5Auto();
    document.getElementById('servicesMenu').classList.remove('hidden');
    document.getElementById('subview-giftcode').classList.add('hidden');
    document.getElementById('subview-taixiu').classList.add('hidden');
    document.getElementById('subview-taixiumd5').classList.add('hidden');
    document.getElementById('subview-withdraw').classList.add('hidden');
}

function openSupportAlert() {
    Swal.fire({
        icon: 'info', title: 'Hỗ trợ kỹ thuật',
        html: `<div class="text-xs space-y-1 text-slate-700"><div>Admin: <b class="text-slate-900">@HuyDaiXuVN</b></div><div>Hotline: <b class="text-slate-900">0933817010</b></div></div>`,
        confirmButtonColor: '#0f172a', confirmButtonText: 'Đóng'
    });
}
