import asyncio
import json
import os
import subprocess
import sys
import requests
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn

app = FastAPI(title="HuyDaiXu Code X - All-in-One Mobile IDE")

# Cấu hình API mặc định
DEFAULT_BASE_URL = "https://codex.fosta.app/v1"
DEFAULT_API_KEY = "sk-00eab046c62fd5b2-qjicy8ms7cgqorb0-89617763"

# Port & Auto-Ping cấu hình qua biến môi trường
PORT = int(os.environ.get("PORT", "8000"))
PING_INTERVAL = int(os.environ.get("PING_INTERVAL", "240"))  # giây (mặc định 4 phút)
KEEPALIVE_URL = (
    os.environ.get("KEEPALIVE_URL")
    or os.environ.get("RENDER_EXTERNAL_URL")
    or ""
).strip().rstrip("/")

# Thư mục workspace lưu trữ file thực tế của dự án
WORKSPACE_DIR = os.path.join(os.getcwd(), "hdx_workspace")
os.makedirs(WORKSPACE_DIR, exist_ok=True)

# Tạo sẵn các file mẫu nếu thư mục trống
SAMPLE_FILES = {
    "demo.py": 'print("🚀 [Python] HuyDaiXu Code X chạy thành công!")\nfor i in range(1, 4):\n    print(f" -> Tiến trình xử lý #{i}: OK")',
    "app.js": 'console.log("⚡ [Node.js] HuyDaiXu Code X Engine Ready!");\nconsole.log("Node version:", process.version);',
    "index.php": '<?php\necho "🐘 [PHP] HuyDaiXu Code X Server Active!\\n";\necho "Thời gian hệ thống: " . date("H:i:s d/m/Y");\n?>',
    "web.html": '<!DOCTYPE html>\n<html><body style="background:#090d16;color:#22d3ee;font-family:sans-serif;text-align:center;padding:30px;"><h2>🌐 HuyDaiXu Web Preview</h2><p>Chạy trực tiếp trên Localhost!</p></body></html>'
}
for fname, fcontent in SAMPLE_FILES.items():
    fpath = os.path.join(WORKSPACE_DIR, fname)
    if not os.path.exists(fpath):
        with open(fpath, "w", encoding="utf-8") as f:
            f.write(fcontent)

HTML_UI = r"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>HuyDaiXu Code X</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; user-select: none; }
        body, html {
            margin: 0; padding: 0; width: 100%; height: 100%;
            background: #060911; color: #e2e8f0;
            font-family: 'Inter', sans-serif; overflow: hidden;
            touch-action: pan-x pan-y;
        }
        .mono { font-family: 'JetBrains Mono', monospace; user-select: text; }
        .selectable { user-select: text; }
        ::-webkit-scrollbar { width: 3px; height: 3px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: #1e293b; border-radius: 3px; }
        ::-webkit-scrollbar-thumb:hover { background: #06b6d4; }

        /* Ép giao diện xoay ngang tối ưu cho điện thoại */
        #rotate-lock { display: none; }
        @media screen and (orientation: portrait) and (max-width: 768px) {
            #rotate-lock { display: flex; }
            #ide-root { display: none; }
        }
        .glass-header {
            background: linear-gradient(90deg, #0b1120 0%, #0f172a 50%, #0b1120 100%);
            border-bottom: 1px solid rgba(34, 211, 238, 0.25);
        }
        .pane-head {
            background: #0c1220;
            border-bottom: 1px solid #1e293b;
        }
    </style>
</head>
<body>

    <!-- Màn hình nhắc xoay ngang trên Mobile -->
    <div id="rotate-lock" class="fixed inset-0 z-50 bg-[#060911] flex-col items-center justify-center p-5 text-center">
        <div class="w-14 h-14 mb-3 rounded-2xl bg-cyan-500/10 border border-cyan-400/40 flex items-center justify-center text-cyan-400 animate-pulse">
            <i class="fa-solid fa-mobile-screen text-2xl rotate-90"></i>
        </div>
        <div class="text-sm font-bold tracking-wider text-cyan-400 uppercase">HuyDaiXu Code X</div>
        <p class="text-[11px] text-slate-400 mt-1.5 max-w-[240px]">Xoay ngang điện thoại để mở không gian làm việc 3 khung siêu gọn.</p>
    </div>

    <!-- Giao diện chính 3 cột -->
    <div id="ide-root" class="flex flex-col w-screen h-screen overflow-hidden">

        <!-- Top Bar siêu gọn -->
        <header class="h-8 glass-header px-2.5 flex items-center justify-between shrink-0">
            <div class="flex items-center gap-2">
                <span class="w-2 h-2 rounded-full bg-cyan-400 shadow-[0_0_8px_#22d3ee]"></span>
                <span class="font-bold text-[11px] tracking-wider text-white">HUYDAIXU <span class="text-cyan-400">CODE X</span></span>
                <span id="usage-badge" onclick="checkUsage()" class="cursor-pointer text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 mono" title="Bấm kiểm tra số dư key">
                    <i class="fa-solid fa-bolt mr-0.5"></i>Key Active
                </span>
                <span id="ping-badge" onclick="pingNow()" class="cursor-pointer text-[9px] px-1.5 py-0.5 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 mono" title="Bấm ping giữ web sống ngay">
                    <i class="fa-solid fa-heart-pulse mr-0.5"></i>AutoPing
                </span>
            </div>

            <!-- Chọn Model thực tế từ codex.fosta.app -->
            <div class="flex items-center gap-1.5">
                <select id="model-select" class="bg-[#0f172a] border border-slate-700 text-cyan-300 text-[10px] mono rounded px-1.5 py-0.5 focus:outline-none focus:border-cyan-400">
                    <option value="gpt-6-luna">gpt-6-luna (×0.5 | 272K)</option>
                    <option value="gpt-6.2-sol">gpt-6.2-sol (×1 | 500K)</option>
                    <option value="gpt-6.3-astra" selected>gpt-6.3-astra (×2 | 272K)</option>
                    <option value="gpt-6.2-astra">gpt-6.2-astra (×2 | Mạnh nhất)</option>
                    <option value="claude-sonnet-5">claude-sonnet-5 (×2 | Beta)</option>
                    <option value="claude-opus-5-5">claude-opus-5-5 (×4 | Beta)</option>
                    <option value="claude-fable-5-1">claude-fable-5-1 (Beta)</option>
                </select>

                <button onclick="runCurrentFile()" class="bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-[10px] px-2 py-0.5 rounded flex items-center gap-1 transition">
                    <i class="fa-solid fa-play text-[8px]"></i> Run
                </button>
                <button onclick="togglePreviewModal()" id="btn-preview" class="hidden bg-cyan-500/20 border border-cyan-500/40 text-cyan-300 text-[10px] px-2 py-0.5 rounded">
                    <i class="fa-solid fa-globe"></i> Web
                </button>
            </div>
        </header>

        <!-- 3 Khung làm việc -->
        <main class="flex-1 flex flex-row w-full h-[calc(100vh-32px)] overflow-hidden">

            <!-- Ô 1: Cấu trúc File (22%) -->
            <section class="w-[22%] h-full bg-[#090e1a] border-r border-slate-800/90 flex flex-col">
                <div class="h-6 px-2 pane-head flex items-center justify-between shrink-0">
                    <span class="text-[9px] font-bold uppercase tracking-wider text-slate-400">
                        <i class="fa-solid fa-folder-tree text-cyan-400 mr-1"></i>Files
                    </span>
                    <div class="flex items-center gap-1.5">
                        <button onclick="loadFiles()" class="text-slate-400 hover:text-cyan-400 text-[10px]" title="Làm mới"><i class="fa-solid fa-rotate"></i></button>
                        <button onclick="createNewFile()" class="text-slate-400 hover:text-emerald-400 text-[10px]" title="Tạo file mới"><i class="fa-solid fa-plus"></i></button>
                    </div>
                </div>
                <div id="file-list" class="flex-1 overflow-y-auto p-1 space-y-0.5 mono text-[10px]">
                    <!-- Danh sách file load từ server -->
                </div>
            </section>

            <!-- Ô 2: Terminal & Code Runner (38%) -->
            <section class="w-[38%] h-full bg-[#05080f] border-r border-slate-800/90 flex flex-col">
                <div class="h-6 px-2 pane-head flex items-center justify-between shrink-0">
                    <div class="flex items-center gap-1.5 truncate">
                        <span class="text-[9px] font-bold uppercase tracking-wider text-emerald-400"><i class="fa-solid fa-terminal mr-1"></i>Terminal</span>
                        <span id="current-file-label" class="text-[9px] text-slate-400 mono truncate">demo.py</span>
                    </div>
                    <div class="flex items-center gap-1.5">
                        <button onclick="editCurrentFile()" class="text-[9px] text-amber-400 hover:underline mono" title="Sửa nhanh code">Edit</button>
                        <button onclick="clearTerm()" class="text-slate-400 hover:text-rose-400 text-[10px]" title="Xóa màn hình"><i class="fa-solid fa-trash-can"></i></button>
                    </div>
                </div>

                <!-- Màn hình Terminal / Editor -->
                <div id="terminal-box" class="flex-1 overflow-y-auto p-2 mono text-[10px] leading-relaxed space-y-1 text-slate-300 selectable">
                    <div class="text-cyan-400">HuyDaiXu Code X Localhost Runner [Py / Node / PHP / HTML]</div>
                    <div class="text-slate-500">Chọn file bên trái và bấm <span class="text-emerald-400">Run</span> hoặc nhập lệnh shell bên dưới.</div>
                </div>

                <!-- Trình sửa code nhanh ẩn/hiện -->
                <div id="quick-editor" class="hidden flex-1 flex flex-col bg-[#080c17]">
                    <textarea id="editor-textarea" class="flex-1 w-full bg-transparent p-2 mono text-[10px] text-cyan-200 focus:outline-none resize-none selectable"></textarea>
                    <div class="h-6 bg-[#0f172a] px-2 flex items-center justify-end gap-2 border-t border-slate-800">
                        <button onclick="closeEditor()" class="text-[9px] text-slate-400">Hủy</button>
                        <button onclick="saveEditedFile()" class="bg-cyan-500 text-slate-950 font-bold text-[9px] px-2 py-0.5 rounded">Lưu & Đóng</button>
                    </div>
                </div>

                <!-- Dòng nhập lệnh Shell thực tế -->
                <form onsubmit="execShell(event)" class="h-7 bg-[#090e1a] border-t border-slate-800 px-2 flex items-center gap-1 shrink-0">
                    <span class="text-emerald-400 mono text-[10px] font-bold">$</span>
                    <input id="shell-input" type="text" placeholder="python demo.py | node app.js | php index.php..." autocomplete="off"
                        class="w-full bg-transparent text-[10px] mono text-white focus:outline-none placeholder-slate-600">
                </form>
            </section>

            <!-- Ô 3: Chat Bot AI Codex Fosta (40%) -->
            <section class="w-[40%] h-full bg-[#0b101d] flex flex-col">
                <div class="h-6 px-2 pane-head flex items-center justify-between shrink-0">
                    <span class="text-[9px] font-bold uppercase tracking-wider text-cyan-400">
                        <i class="fa-solid fa-microchip mr-1"></i>Codex AI Chat
                    </span>
                    <span id="ai-status" class="text-[9px] text-slate-500 mono">Ready</span>
                </div>

                <!-- Khung tin nhắn -->
                <div id="chat-box" class="flex-1 overflow-y-auto p-2 space-y-2 text-[11px] selectable">
                    <div class="bg-[#11192c] border border-cyan-500/20 rounded-lg p-2">
                        <div class="text-[9px] font-bold text-cyan-400 mb-0.5">HuyDaiXu Code X</div>
                        <p class="text-slate-300 text-[10px] leading-snug">
                            Đã kết nối API <span class="text-cyan-300 mono">codex.fosta.app</span>. Yêu cầu viết code Python, Node, PHP hoặc HTML — hệ thống sẽ tự động lưu file và chạy thử ngay!
                        </p>
                    </div>
                </div>

                <!-- Ô nhập liệu -->
                <form onsubmit="sendChat(event)" class="p-1.5 bg-[#090e1a] border-t border-slate-800 flex items-center gap-1 shrink-0">
                    <input id="chat-input" type="text" placeholder="Nhắn AI viết code..." autocomplete="off"
                        class="flex-1 bg-[#11192c] border border-slate-700/80 focus:border-cyan-400 rounded px-2 py-1 text-[10px] text-white focus:outline-none placeholder-slate-500">
                    <button type="submit" id="send-btn" class="bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold px-2.5 py-1 rounded text-[10px] transition shrink-0">
                        <i class="fa-solid fa-paper-plane"></i>
                    </button>
                </form>
            </section>
        </main>
    </div>

    <!-- Modal xem trước HTML trực tiếp -->
    <div id="html-modal" class="hidden fixed inset-0 z-40 bg-black/80 flex items-center justify-center p-3">
        <div class="w-full h-full bg-[#0f172a] border border-cyan-500/40 rounded-lg flex flex-col overflow-hidden">
            <div class="h-7 bg-[#090e1a] px-3 flex items-center justify-between border-b border-slate-800">
                <span class="text-[10px] font-bold text-cyan-400 mono"><i class="fa-solid fa-globe mr-1"></i>Localhost Web Preview</span>
                <button onclick="togglePreviewModal()" class="text-rose-400 text-xs font-bold px-2">✕ Đóng</button>
            </div>
            <iframe id="html-frame" class="w-full flex-1 bg-white"></iframe>
        </div>
    </div>

    <script>
        // Khóa zoom cảm ứng trên thiết bị di động
        document.addEventListener('gesturestart', e => e.preventDefault());
        document.addEventListener('touchmove', e => { if (e.scale !== 1) e.preventDefault(); }, { passive: false });

        let activeFile = 'demo.py';
        let chatHistory = [
            { role: "system", content: "Bạn là HuyDaiXu Code X, trợ lý lập trình chuyên nghiệp. Khi người dùng yêu cầu viết code, hãy trả lời ngắn gọn kèm block code chuẩn ```ngon_ngu\\n...\\n``` và ghi rõ tên file gợi ý dạng [FILE: ten_file.ext] ở đầu câu trả lời." }
        ];

        function logTerm(text, cls = 'text-slate-300') {
            const box = document.getElementById('terminal-box');
            const div = document.createElement('div');
            div.className = cls + ' whitespace-pre-wrap break-words';
            div.textContent = text;
            box.appendChild(div);
            box.scrollTop = box.scrollHeight;
        }

        function clearTerm() {
            document.getElementById('terminal-box').innerHTML = '';
        }

        async function loadFiles() {
            const res = await fetch('/api/files');
            const data = await res.json();
            const list = document.getElementById('file-list');
            list.innerHTML = '';
            data.files.forEach(f => {
                const isAct = f === activeFile;
                let icon = 'fa-regular fa-file-code text-slate-400';
                if (f.endsWith('.py')) icon = 'fa-brands fa-python text-sky-400';
                else if (f.endsWith('.js')) icon = 'fa-brands fa-js text-yellow-400';
                else if (f.endsWith('.php')) icon = 'fa-brands fa-php text-indigo-400';
                else if (f.endsWith('.html')) icon = 'fa-brands fa-html5 text-orange-400';

                const row = document.createElement('div');
                row.className = `flex items-center justify-between px-1.5 py-1 rounded cursor-pointer ${isAct ? 'bg-cyan-500/20 text-cyan-300 border-l-2 border-cyan-400' : 'text-slate-400 hover:bg-slate-800/50'}`;
                row.onclick = () => selectFile(f);
                row.innerHTML = `<div class="flex items-center gap-1.5 truncate"><i class="${icon}"></i><span class="truncate">${f}</span></div>`;
                list.appendChild(row);
            });
            updateWebBtn();
        }

        function updateWebBtn() {
            const btn = document.getElementById('btn-preview');
            if (activeFile.endsWith('.html')) btn.classList.remove('hidden');
            else btn.classList.add('hidden');
        }

        async function selectFile(fname) {
            activeFile = fname;
            document.getElementById('current-file-label').textContent = fname;
            closeEditor();
            loadFiles();
            const res = await fetch(`/api/file?name=${encodeURIComponent(fname)}`);
            const data = await res.json();
            logTerm(`\n$ cat ${fname}`, 'text-emerald-400 font-bold');
            logTerm(data.content, 'text-slate-400 bg-[#090e1a] p-1.5 rounded border border-slate-800/80');
        }

        async function editCurrentFile() {
            const res = await fetch(`/api/file?name=${encodeURIComponent(activeFile)}`);
            const data = await res.json();
            document.getElementById('editor-textarea').value = data.content;
            document.getElementById('terminal-box').classList.add('hidden');
            document.getElementById('quick-editor').classList.remove('hidden');
        }

        function closeEditor() {
            document.getElementById('quick-editor').classList.add('hidden');
            document.getElementById('terminal-box').classList.remove('hidden');
        }

        async function saveEditedFile() {
            const content = document.getElementById('editor-textarea').value;
            await fetch('/api/file', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name: activeFile, content })
            });
            closeEditor();
            logTerm(`[SAVED] Đã lưu ${activeFile}`, 'text-cyan-400');
        }

        async function createNewFile() {
            const name = prompt('Tên file mới (vd: test.py, server.js, api.php, page.html):');
            if (!name || !name.trim()) return;
            await fetch('/api/file', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name: name.trim(), content: '' })
            });
            activeFile = name.trim();
            await loadFiles();
            editCurrentFile();
        }

        async function runCurrentFile() {
            closeEditor();
            if (activeFile.endsWith('.html')) {
                togglePreviewModal();
                return;
            }
            logTerm(`\n$ run ${activeFile}`, 'text-emerald-400 font-bold');
            const res = await fetch('/api/run', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ filename: activeFile })
            });
            const data = await res.json();
            if (data.stdout) logTerm(data.stdout, 'text-slate-200');
            if (data.stderr) logTerm(data.stderr, 'text-rose-400');
        }

        function togglePreviewModal() {
            const modal = document.getElementById('html-modal');
            const frame = document.getElementById('html-frame');
            if (modal.classList.contains('hidden')) {
                frame.src = `/preview/${encodeURIComponent(activeFile)}?t=${Date.now()}`;
                modal.classList.remove('hidden');
            } else {
                modal.classList.add('hidden');
                frame.src = '';
            }
        }

        async function execShell(e) {
            e.preventDefault();
            const inp = document.getElementById('shell-input');
            const cmd = inp.value.trim();
            if (!cmd) return;
            inp.value = '';
            if (cmd === 'clear') { clearTerm(); return; }
            logTerm(`\n$ ${cmd}`, 'text-emerald-400 font-bold');
            const res = await fetch('/api/shell', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ cmd })
            });
            const data = await res.json();
            if (data.stdout) logTerm(data.stdout, 'text-slate-200');
            if (data.stderr) logTerm(data.stderr, 'text-rose-400');
            loadFiles();
        }

        async function checkUsage() {
            const badge = document.getElementById('usage-badge');
            badge.textContent = 'Checking...';
            try {
                const res = await fetch('/api/usage');
                const data = await res.json();
                logTerm(`\n[API USAGE] ${data.usage}`, 'text-cyan-300');
                badge.innerHTML = '<i class="fa-solid fa-check mr-0.5"></i>OK';
            } catch {
                badge.textContent = 'Err';
            }
        }

        async function pingNow() {
            const badge = document.getElementById('ping-badge');
            badge.textContent = 'Pinging...';
            try {
                const res = await fetch('/api/ping/now', { method: 'POST' });
                const data = await res.json();
                logTerm(`\n[PING] ${data.url} -> ${data.status} (${data.latency_ms}ms)`, 'text-cyan-300');
                badge.innerHTML = `<i class="fa-solid fa-heart-pulse mr-0.5"></i>${data.status}`;
            } catch {
                badge.textContent = 'PingErr';
            }
        }

        async function sendChat(e) {
            e.preventDefault();
            const inp = document.getElementById('chat-input');
            const promptText = inp.value.trim();
            if (!promptText) return;

            const model = document.getElementById('model-select').value;
            const status = document.getElementById('ai-status');
            inp.value = '';

            appendMsg('Bạn', promptText, true);
            chatHistory.push({ role: 'user', content: promptText });
            status.textContent = 'Thinking...';
            status.className = 'text-[9px] text-amber-400 mono animate-pulse';

            try {
                const res = await fetch('/api/chat', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ model, messages: chatHistory })
                });
                const data = await res.json();
                if (data.error) {
                    appendMsg('Lỗi API', data.error, false);
                } else {
                    const reply = data.reply;
                    chatHistory.push({ role: 'assistant', content: reply });
                    appendMsg(model, reply, false);
                    await autoExtractAndSave(reply);
                }
            } catch (err) {
                appendMsg('Lỗi Kết Nối', err.message, false);
            } finally {
                status.textContent = 'Ready';
                status.className = 'text-[9px] text-emerald-400 mono';
            }
        }

        // Tự động tách code từ AI trả về, lưu vào Explorer và sẵn sàng chạy
        async function autoExtractAndSave(text) {
            const codeMatch = text.match(/```(\w+)?\n([\s\S]*?)```/);
            if (!codeMatch) return;
            const lang = (codeMatch[1] || 'py').toLowerCase();
            const code = codeMatch[2].trim();

            const fileMatch = text.match(/\[FILE:\s*([^\]]+)\]/i);
            let fname = fileMatch ? fileMatch[1].trim() : null;
            if (!fname) {
                const extMap = { python: 'py', py: 'py', javascript: 'js', js: 'js', node: 'js', php: 'php', html: 'html' };
                const ext = extMap[lang] || 'txt';
                fname = `ai_gen_${Math.floor(Math.random()*900+100)}.${ext}`;
            }

            await fetch('/api/file', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name: fname, content: code })
            });
            activeFile = fname;
            document.getElementById('current-file-label').textContent = fname;
            await loadFiles();
            logTerm(`\n[AI AUTO-SYNC] Đã lưu code vào ${fname} -> Bấm Run để chạy!`, 'text-cyan-400');
        }

        function appendMsg(sender, text, isUser) {
            const box = document.getElementById('chat-box');
            const div = document.createElement('div');
            div.className = isUser
                ? 'bg-cyan-500/15 border border-cyan-500/30 rounded-lg p-2 ml-4'
                : 'bg-[#11192c] border border-slate-800 rounded-lg p-2 mr-2';
            div.innerHTML = `
                <div class="flex justify-between items-center mb-0.5">
                    <span class="text-[9px] font-bold ${isUser ? 'text-emerald-400' : 'text-cyan-400'}">${sender}</span>
                </div>
                <div class="text-[10px] text-slate-200 whitespace-pre-wrap break-words leading-snug">${escapeHtml(text)}</div>
            `;
            box.appendChild(div);
            box.scrollTop = box.scrollHeight;
        }

        function escapeHtml(s) {
            return s.replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
        }

        loadFiles();
    </script>
</body>
</html>
"""

last_ping_info = {"url": "", "status": "idle", "latency_ms": 0}


def perform_ping_once() -> dict:
    target_url = KEEPALIVE_URL if KEEPALIVE_URL else f"http://127.0.0.1:{PORT}/health"
    ping_endpoint = target_url if target_url.endswith("/health") else f"{target_url}/health"
    try:
        r = requests.get(ping_endpoint, timeout=10)
        latency_ms = int(r.elapsed.total_seconds() * 1000)
        info = {"url": ping_endpoint, "status": str(r.status_code), "latency_ms": latency_ms}
    except Exception as e:
        info = {"url": ping_endpoint, "status": f"err:{str(e)[:30]}", "latency_ms": 0}
    last_ping_info.update(info)
    return info


async def auto_ping_loop():
    await asyncio.sleep(15)
    while True:
        info = await asyncio.to_thread(perform_ping_once)
        print(f"[AUTO-PING] {info['url']} -> {info['status']} ({info['latency_ms']}ms)", flush=True)
        await asyncio.sleep(PING_INTERVAL)


@app.on_event("startup")
async def on_startup():
    asyncio.create_task(auto_ping_loop())


@app.get("/health")
async def health_check():
    return {"status": "ok", "port": PORT, "ping": last_ping_info}


@app.post("/api/ping/now")
async def ping_now_endpoint():
    info = await asyncio.to_thread(perform_ping_once)
    return info


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTML_UI


@app.get("/api/files")
async def list_files():
    files = sorted(os.listdir(WORKSPACE_DIR))
    return {"files": files}


@app.get("/api/file")
async def read_file(name: str):
    safe_name = os.path.basename(name)
    path = os.path.join(WORKSPACE_DIR, safe_name)
    if not os.path.exists(path):
        return JSONResponse({"error": "File not found"}, status_code=404)
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return {"name": safe_name, "content": f.read()}


@app.post("/api/file")
async def write_file(req: Request):
    data = await req.json()
    safe_name = os.path.basename(data.get("name", "untitled.txt"))
    content = data.get("content", "")
    path = os.path.join(WORKSPACE_DIR, safe_name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return {"status": "ok", "name": safe_name}


@app.get("/preview/{filename}", response_class=HTMLResponse)
async def preview_html(filename: str):
    safe_name = os.path.basename(filename)
    path = os.path.join(WORKSPACE_DIR, safe_name)
    if not os.path.exists(path):
        return "<h1>404 Not Found</h1>"
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


@app.post("/api/run")
async def run_code(req: Request):
    data = await req.json()
    fname = os.path.basename(data.get("filename", ""))
    fpath = os.path.join(WORKSPACE_DIR, fname)
    if not os.path.exists(fpath):
        return {"stdout": "", "stderr": f"Không tìm thấy file: {fname}"}

    ext = os.path.splitext(fname)[1].lower()
    cmd_map = {
        ".py": [sys.executable, fname],
        ".js": ["node", fname],
        ".php": ["php", fname],
        ".sh": ["bash", fname]
    }
    cmd = cmd_map.get(ext)
    if not cmd:
        return {"stdout": "", "stderr": f"Không hỗ trợ chạy trực tiếp định dạng {ext} trên terminal."}

    try:
        proc = subprocess.run(cmd, cwd=WORKSPACE_DIR, capture_output=True, text=True, timeout=15)
        return {"stdout": proc.stdout, "stderr": proc.stderr}
    except FileNotFoundError:
        return {"stdout": "", "stderr": f"Môi trường chạy '{cmd[0]}' chưa được cài đặt trên máy chủ."}
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "Quá thời gian thực thi (Timeout 15s)."}


@app.post("/api/shell")
async def exec_shell(req: Request):
    data = await req.json()
    cmd = data.get("cmd", "").strip()
    if not cmd:
        return {"stdout": "", "stderr": ""}
    try:
        proc = subprocess.run(cmd, shell=True, cwd=WORKSPACE_DIR, capture_output=True, text=True, timeout=15)
        return {"stdout": proc.stdout, "stderr": proc.stderr}
    except Exception as e:
        return {"stdout": "", "stderr": str(e)}


@app.get("/api/usage")
async def get_usage():
    headers = {"Authorization": f"Bearer {DEFAULT_API_KEY}"}
    r = requests.get(f"{DEFAULT_BASE_URL}/usage?format=text", headers=headers, timeout=10)
    return {"usage": r.text}


@app.post("/api/chat")
async def chat_proxy(req: Request):
    data = await req.json()
    model = data.get("model", "gpt-6.3-astra")
    messages = data.get("messages", [])
    headers = {
        "Authorization": f"Bearer {DEFAULT_API_KEY}",
        "Content-Type": "application/json"
    }

    try:
        if model.startswith("claude-"):
            sys_prompt = next((m["content"] for m in messages if m["role"] == "system"), "")
            user_msgs = [m for m in messages if m["role"] != "system"]
            payload = {
                "model": model,
                "max_tokens": 4096,
                "system": sys_prompt,
                "messages": user_msgs
            }
            r = requests.post(f"{DEFAULT_BASE_URL}/messages", headers=headers, json=payload, timeout=60)
            res_json = r.json()
            if r.status_code != 200:
                return {"error": json.dumps(res_json, ensure_ascii=False)}
            reply_text = "".join(block.get("text", "") for block in res_json.get("content", []))
            return {"reply": reply_text}
        else:
            payload = {
                "model": model,
                "messages": messages
            }
            r = requests.post(f"{DEFAULT_BASE_URL}/chat/completions", headers=headers, json=payload, timeout=60)
            res_json = r.json()
            if r.status_code != 200:
                return {"error": json.dumps(res_json, ensure_ascii=False)}
            reply_text = res_json["choices"][0]["message"]["content"]
            return {"reply": reply_text}
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    print("====================================================", flush=True)
    print(f"🚀 HuyDaiXu Code X đang chạy tại: http://0.0.0.0:{PORT}", flush=True)
    print(f"📁 Thư mục lưu code thực tế: {WORKSPACE_DIR}", flush=True)
    print(f"💓 Auto-Ping: mỗi {PING_INTERVAL}s -> {KEEPALIVE_URL or f'http://127.0.0.1:{PORT}/health'}", flush=True)
    print("====================================================", flush=True)
    uvicorn.run(app, host="0.0.0.0", port=PORT)