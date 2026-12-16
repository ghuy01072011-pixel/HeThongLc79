function setRedeemLoading(isLoading) {
    const btn = document.getElementById('redeemCodeBtn'); const txt = document.getElementById('redeemBtnText'); const sp = document.getElementById('redeemSpinner');
    btn.disabled = isLoading; txt.textContent = isLoading ? 'ĐANG NHẬP...' : 'NHẬP CODE NGAY';
    sp.classList.toggle('hidden', !isLoading); btn.classList.toggle('opacity-60', isLoading);
}
async function redeemGiftcode() {
    const token = currentSessionData?.hdxToken;
    if (!token) { Swal.fire({ icon: 'info', title: 'Chưa đăng nhập', text: 'Vui lòng đăng nhập trước.', confirmButtonColor: '#0f172a', confirmButtonText: 'Đã hiểu' }); return; }
    const code = String(document.getElementById('giftcodeInput').value || '').trim().toUpperCase();
    if (!code) { Toast.fire({ icon: 'warning', title: 'Nhập mã code LC79' }); return; }
    setRedeemLoading(true);
    try {
        const res = await fetch(`${getAutoOrigin()}/api/huydaixuvn/lc79/giftcode?token=${encodeURIComponent(token)}&code=${encodeURIComponent(code)}`);
        const data = await res.json();
        if (res.ok && data.trang_thai) {
            Swal.fire({ icon: 'success', title: 'Thành công', text: data.thong_bao || `Đã nhận quà mã ${code}`, confirmButtonColor: '#0f172a', confirmButtonText: 'Tuyệt vời' });
            document.getElementById('giftcodeInput').value = '';
        } else {
            Swal.fire({ icon: 'error', title: 'Thất bại', text: data.thong_bao || data.loi || 'Mã không hợp lệ hoặc hết hạn', confirmButtonColor: '#0f172a', confirmButtonText: 'Đóng' });
        }
    } catch (err) { alertError('Lỗi kết nối', 'Không gọi được API giftcode.'); }
    finally { setRedeemLoading(false); }
}
document.getElementById('redeemCodeBtn').addEventListener('click', redeemGiftcode);
document.getElementById('giftcodeInput').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); redeemGiftcode(); } });

document.querySelectorAll('#cashinQuickAmounts .chip').forEach(chip => {
    chip.addEventListener('click', () => {
        document.querySelectorAll('#cashinQuickAmounts .chip').forEach(c => c.classList.remove('active'));
        chip.classList.add('active');
        document.getElementById('cashinAmountInput').value = chip.dataset.amount || '200000';
    });
});
function resetCashinResult() {
    if (cashinCountdownTimer) { clearInterval(cashinCountdownTimer); cashinCountdownTimer = null; }
    document.getElementById('cashinResultCard').classList.add('hidden');
    document.getElementById('cashinQrImg').src = '';
    document.getElementById('cashinBankText').textContent = '---';
    document.getElementById('cashinAccountText').textContent = '---';
    document.getElementById('cashinNameText').textContent = '---';
    document.getElementById('cashinMemoText').textContent = '---';
    document.getElementById('cashinAmountText').textContent = '0 VND';
    document.getElementById('cashinCountdownBadge').textContent = '--:--';
    currentCashinUrl = '';
}
function startCashinCountdown(seconds) {
    if (cashinCountdownTimer) clearInterval(cashinCountdownTimer);
    let remain = Math.max(0, parseInt(seconds || 0, 10));
    const badge = document.getElementById('cashinCountdownBadge');
    const update = () => {
        if (remain <= 0) {
            badge.textContent = 'Hết hạn';
            badge.classList.add('bg-rose-100', 'text-rose-700', 'border-rose-200');
            badge.classList.remove('bg-slate-100', 'text-slate-700', 'border-slate-200');
            if (cashinCountdownTimer) { clearInterval(cashinCountdownTimer); cashinCountdownTimer = null; }
            return;
        }
        const m = String(Math.floor(remain / 60)).padStart(2, '0'); const s = String(remain % 60).padStart(2, '0');
        badge.textContent = `${m}:${s}`;
        badge.classList.remove('bg-rose-100', 'text-rose-700', 'border-rose-200');
        badge.classList.add('bg-slate-100', 'text-slate-700', 'border-slate-200');
        remain -= 1;
    };
    update(); cashinCountdownTimer = setInterval(update, 1000);
}
function setCashinLoading(isLoading) {
    const btn = document.getElementById('cashinSubmitBtn'); const txt = document.getElementById('cashinBtnText'); const sp = document.getElementById('cashinSpinner');
    btn.disabled = isLoading; txt.textContent = isLoading ? 'ĐANG TẠO MÃ QR...' : 'TẠO MÃ QR NẠP TIỀN';
    sp.classList.toggle('hidden', !isLoading); btn.classList.toggle('opacity-60', isLoading);
}
async function createCashinQr() {
    const token = currentSessionData?.hdxToken;
    if (!token) { Swal.fire({ icon: 'info', title: 'Chưa đăng nhập', text: 'Vui lòng đăng nhập trước.', confirmButtonColor: '#0f172a', confirmButtonText: 'Đóng' }); return; }
    const amount = parseInt(String(document.getElementById('cashinAmountInput').value || '0').replace(/[^0-9]/g, ''), 10);
    if (!amount || amount < 1000) { Swal.fire({ icon: 'warning', title: 'Số tiền không hợp lệ', text: 'Tối thiểu 1,000 VND.', confirmButtonColor: '#0f172a', confirmButtonText: 'Đã hiểu' }); return; }
    setCashinLoading(true);
    try {
        const res = await fetch(`${getAutoOrigin()}/api/huydaixuvn/lc79/cashin?token=${encodeURIComponent(token)}&amount=${encodeURIComponent(amount)}`);
        const data = await res.json();
        if (!res.ok || !data.trang_thai) { Swal.fire({ icon: 'error', title: 'Thất bại', text: data.thong_bao || data.loi || 'Không tạo được QR.', confirmButtonColor: '#0f172a', confirmButtonText: 'Đóng' }); return; }
        document.getElementById('cashinResultCard').classList.remove('hidden');
        const qrSrc = data.qr_image_url || '';
        const img = document.getElementById('cashinQrImg');
        if (qrSrc) { img.src = qrSrc; img.style.display = 'block'; } else { img.removeAttribute('src'); img.style.display = 'none'; }
        document.getElementById('cashinBankText').textContent = data.ngan_hang || '---';
        document.getElementById('cashinAccountText').textContent = data.so_tai_khoan || '---';
        document.getElementById('cashinNameText').textContent = data.ten_tai_khoan || '---';
        document.getElementById('cashinMemoText').textContent = data.noi_dung || '---';
        document.getElementById('cashinAmountText').textContent = `${formatNumber(data.so_tien || amount, 0)} VND`;
        currentCashinUrl = data.url || '';
        startCashinCountdown(data.het_han || 0);
        Toast.fire({ icon: 'success', title: 'Đã tạo mã QR' });
    } catch (err) { alertError('Lỗi kết nối', 'Không gọi được API cash-in.'); }
    finally { setCashinLoading(false); }
}
document.getElementById('cashinSubmitBtn').addEventListener('click', createCashinQr);
document.getElementById('cashinRefreshBtn').addEventListener('click', createCashinQr);
document.getElementById('cashinOpenUrlBtn').addEventListener('click', () => { if (!currentCashinUrl) { Toast.fire({ icon: 'warning', title: 'Không có link QR' }); return; } window.open(currentCashinUrl, '_blank'); });

function renderLinkedWallets(wallets) {
    const boxes = [document.getElementById('linkedWalletsBox'), document.getElementById('linkedWalletsBoxService')];
    const html = (!Array.isArray(wallets) || wallets.length === 0)
        ? `<div class="stat p-3 text-[11px] text-slate-500">Chưa có ngân hàng liên kết.</div>`
        : wallets.map((w, idx) => {
            const t = String(w.type || '').toUpperCase();
            return `<button type="button" onclick="selectLinkedWallet(${idx})" class="w-full text-left stat p-3 cursor-pointer hover:bg-white" style="transition:all 0.15s">
                <div class="flex items-center justify-between">
                    <span class="px-2 py-0.5 rounded bg-slate-900 text-white text-[10px] font-extrabold mono">${t}</span>
                    <span class="text-[10px] font-bold text-slate-700">Chọn →</span>
                </div>
                <div class="text-[13px] font-extrabold text-slate-900 mono mt-1">${w.wallet_number || ''}</div>
                <div class="text-[10px] text-slate-500 mono">${w.wallet_name || ''}</div>
            </button>`;
        }).join('');
    boxes.forEach(box => { if (box) box.innerHTML = html; });
}
function selectLinkedWallet(idx) {
    const w = loadedWallets[idx]; if (!w) return;
    const t = String(w.type || '').toUpperCase();
    ['withdrawTypeInput', 'withdrawTypeInputService'].forEach(id => { const el = document.getElementById(id); if (el) el.value = t; });
    ['withdrawNumberInput', 'withdrawNumberInputService'].forEach(id => { const el = document.getElementById(id); if (el) el.value = w.wallet_number || ''; });
    ['withdrawNameInput', 'withdrawNameInputService'].forEach(id => { const el = document.getElementById(id); if (el) el.value = (w.wallet_name || '').toUpperCase(); });
    ['withdrawBankSelect', 'withdrawBankSelectService'].forEach(id => { const sel = document.getElementById(id); if (sel && [...sel.options].some(o => o.value === t)) sel.value = t; });
    Toast.fire({ icon: 'success', title: `Đã chọn ${t} • ${w.wallet_number}` });
}
function renderBankSelect(banks) {
    const optHtml = (!Array.isArray(banks) || banks.length === 0)
        ? `<option value="">Không có danh sách ngân hàng</option>`
        : `<option value="">-- Chọn ngân hàng --</option>` + banks.map(b => {
            const c = String(b.code || '').toUpperCase();
            return `<option value="${c}">${b.name || c}</option>`;
        }).join('');
    ['withdrawBankSelect', 'withdrawBankSelectService'].forEach(id => {
        const sel = document.getElementById(id); if (!sel) return;
        sel.innerHTML = optHtml;
        sel.onchange = () => {
            const val = sel.value; if (!val) return;
            ['withdrawTypeInput', 'withdrawTypeInputService'].forEach(inpId => { const el = document.getElementById(inpId); if (el) el.value = val; });
        };
    });
}
async function loadBanksAndWallets() {
    const token = currentSessionData?.hdxToken; if (!token) return;
    ['linkedWalletsBox', 'linkedWalletsBoxService'].forEach(id => { const b = document.getElementById(id); if (b) b.innerHTML = `<div class="stat p-3 text-[11px] text-slate-500">Đang tải...</div>`; });
    ['withdrawBankSelect', 'withdrawBankSelectService'].forEach(id => { const s = document.getElementById(id); if (s) s.innerHTML = `<option value="">Đang tải...</option>`; });
    try {
        const [bRes, wRes] = await Promise.all([
            fetch(`${getAutoOrigin()}/api/huydaixuvn/lc79/banks?token=${encodeURIComponent(token)}`),
            fetch(`${getAutoOrigin()}/api/huydaixuvn/lc79/wallets?token=${encodeURIComponent(token)}`)
        ]);
        const bData = await bRes.json().catch(() => ({}));
        const wData = await wRes.json().catch(() => ({}));
        loadedBanks = Array.isArray(bData.ngan_hang) ? bData.ngan_hang : [];
        loadedWallets = Array.isArray(wData.vi_da_lien_ket) ? wData.vi_da_lien_ket : [];
        renderBankSelect(loadedBanks); renderLinkedWallets(loadedWallets);
        const fi = document.getElementById('withdrawTypeInput');
        if (loadedWallets.length > 0 && fi && !fi.value) selectLinkedWallet(0);
    } catch (err) {
        ['linkedWalletsBox', 'linkedWalletsBoxService'].forEach(id => { const b = document.getElementById(id); if (b) b.innerHTML = `<div class="stat p-3 text-[11px] text-rose-600">Lỗi tải dữ liệu.</div>`; });
        ['withdrawBankSelect', 'withdrawBankSelectService'].forEach(id => { const s = document.getElementById(id); if (s) s.innerHTML = `<option value="">Lỗi tải ngân hàng</option>`; });
    }
}
async function submitWithdrawForm(suffix) {
    const token = currentSessionData?.hdxToken;
    if (!token) { Swal.fire({ icon: 'info', title: 'Chưa đăng nhập', text: 'Vui lòng đăng nhập.', confirmButtonColor: '#0f172a', confirmButtonText: 'Đóng' }); return; }
    const type = (document.getElementById(`withdrawTypeInput${suffix}`).value || '').trim().toUpperCase();
    const number = (document.getElementById(`withdrawNumberInput${suffix}`).value || '').trim();
    const name = (document.getElementById(`withdrawNameInput${suffix}`).value || '').trim().toUpperCase();
    const amountRaw = (document.getElementById(`withdrawAmountInput${suffix}`).value || '').trim();
    const otp = (document.getElementById(`withdrawOtpInput${suffix}`).value || '').trim();
    const amount = parseInt(String(amountRaw).replace(/[^0-9]/g, ''), 10);
    if (!type || !number || !name || !amount || amount <= 0) {
        Swal.fire({ icon: 'warning', title: 'Thiếu thông tin', text: 'Nhập đầy đủ ngân hàng, số tài khoản, tên và số tiền.', confirmButtonColor: '#0f172a', confirmButtonText: 'Đã hiểu' }); return;
    }
    const btn = document.getElementById(`withdrawSubmitBtn${suffix}`); const txt = document.getElementById(`withdrawBtnText${suffix}`); const sp = document.getElementById(`withdrawSpinner${suffix}`);
    btn.disabled = true; txt.textContent = 'ĐANG GỬI LỆNH...'; sp.classList.remove('hidden'); btn.classList.add('opacity-60');
    try {
        const res = await fetch(`${getAutoOrigin()}/api/huydaixuvn/lc79/withdraw?token=${encodeURIComponent(token)}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ type, number, name, amount, otp }) });
        const data = await res.json();
        if (res.ok && data.trang_thai) {
            Swal.fire({ icon: 'success', title: 'Rút tiền thành công', text: data.thong_bao || 'Lệnh đã gửi.', confirmButtonColor: '#0f172a', confirmButtonText: 'Tuyệt vời' });
            if (typeof data.current_money === 'number' && currentSessionData?.account) { currentSessionData.account.vinTotal = data.current_money; renderAccountState(currentSessionData); }
        } else {
            const msg = data.thong_bao || data.loi || 'Rút tiền thất bại.';
            const extra = (typeof data.current_money === 'number') ? `<div class="text-[11px] text-slate-500 mt-2">Số dư: <b class="text-slate-900">${formatNumber(data.current_money, 0)}</b></div>` : '';
            Swal.fire({ icon: 'error', title: 'Thất bại', html: `<div class="text-[12px] text-slate-700">${msg}</div>${extra}`, confirmButtonColor: '#0f172a', confirmButtonText: 'Đóng' });
        }
    } catch (err) { alertError('Lỗi kết nối', 'Không gọi được API rút tiền.'); }
    finally { btn.disabled = false; txt.textContent = 'XÁC NHẬN RÚT TIỀN'; sp.classList.add('hidden'); btn.classList.remove('opacity-60'); }
}
document.getElementById('withdrawSubmitBtn').addEventListener('click', () => submitWithdrawForm(''));
document.getElementById('withdrawSubmitBtnService').addEventListener('click', () => submitWithdrawForm('Service'));
