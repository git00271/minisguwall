(function () {
    'use strict';

    const API_BASE = (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1' || window.location.protocol === 'file:')
        ? 'http://127.0.0.1:8000'
        : 'https://161.33.208.191.sslip.io';
    const STAFF_AUTH_STORAGE_KEY = 'minis_staff_auth_v1';
    const ALLOWED_STAFF_IMAGE_MIMES = ['image/jpeg', 'image/png', 'image/webp', 'image/gif'];
    const MAX_STAFF_IMAGE_BYTES = 15 * 1024 * 1024;
    const FALLBACK_IMG_SVG = 'data:image/svg+xml;charset=UTF-8,' + encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="180"><rect width="100%" height="100%" fill="#1f1135"/><text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" fill="#cbd5e1" font-size="14">이미지 로딩 실패</text></svg>'
    );

    let takeoverTimer = null;
    let visitorTimer = null;
    let expiryTimer = null;
    let selectedBase64 = null;
    let currentLogChannel = 'customer';
    let lastLogsPayload = null;

    const chatContainer = document.getElementById('chatContainer');
    const userInput = document.getElementById('userInput');
    const imageInput = document.getElementById('imageInput');
    const previewBar = document.getElementById('previewBar');
    const previewImg = document.getElementById('previewImg');
    const imageModal = document.getElementById('imageModal');
    const modalImg = document.getElementById('modalImg');

    const staffSessionId = (function () {
        if (window.crypto && typeof window.crypto.getRandomValues === 'function') {
            const arr = new Uint8Array(12);
            window.crypto.getRandomValues(arr);
            return 'staff_' + Array.from(arr, b => b.toString(16).padStart(2, '0')).join('');
        }
        return 'staff_' + Date.now().toString(36);
    })();

    function getStoredStaffAuth() {
        try {
            const raw = localStorage.getItem(STAFF_AUTH_STORAGE_KEY);
            if (!raw) return null;
            const parsed = JSON.parse(raw);
            if (!parsed || typeof parsed.token !== 'string' || !parsed.token) return null;
            if (parsed.expiresAt && (Date.now() / 1000) >= parsed.expiresAt) {
                localStorage.removeItem(STAFF_AUTH_STORAGE_KEY);
                return null;
            }
            return parsed;
        } catch (_) {
            return null;
        }
    }

    function saveStaffAuth(token, expiresAt) {
        try {
            localStorage.setItem(STAFF_AUTH_STORAGE_KEY, JSON.stringify({ token, expiresAt: expiresAt || 0 }));
        } catch (_) {}
    }

    function stopAuthorizedTimers() {
        if (takeoverTimer) { clearInterval(takeoverTimer); takeoverTimer = null; }
        if (visitorTimer) { clearInterval(visitorTimer); visitorTimer = null; }
        if (expiryTimer) { clearInterval(expiryTimer); expiryTimer = null; }
    }

    function updateSessionBadge(expiresAt) {
        const badge = document.getElementById('sessionBadgeText');
        if (!badge) return;
        if (!expiresAt) {
            badge.textContent = '인증됨';
            return;
        }
        const remSec = Math.max(0, Math.floor(expiresAt - (Date.now() / 1000)));
        const hrs = Math.floor(remSec / 3600);
        const mins = Math.floor((remSec % 3600) / 60);
        badge.textContent = hrs > 0 ? `인증됨 (${hrs}시간 ${mins}분 남음)` : `인증됨 (${mins}분 남음)`;
    }

    function renderQuickButtons(buttons) {
        const bar = document.getElementById('quickBar');
        if (!bar || !Array.isArray(buttons)) return;
        bar.textContent = '';
        buttons.forEach(item => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = item.mode === 'train' ? 'quick-btn train-btn' : 'quick-btn';
            const icon = document.createElement('i');
            const safeIcon = /^fa-[a-z0-9-]+$/i.test(item.icon || '') ? item.icon : 'fa-circle-info';
            icon.className = `fa-solid ${safeIcon}`;
            btn.appendChild(icon);
            btn.appendChild(document.createTextNode(' ' + (item.label || '')));
            btn.addEventListener('click', function () {
                if (item.mode === 'train') {
                    activateTrainMode();
                } else if (item.query) {
                    sendQuickQuery(item.query);
                }
            });
            bar.appendChild(btn);
        });
    }

    function unlockStaffApp(expiresAt, quickButtons) {
        document.body.classList.remove('staff-locked');
        renderQuickButtons(quickButtons || []);
        updateSessionBadge(expiresAt);
        stopAuthorizedTimers();

        checkHumanTakeover();
        loadVisitorStats();
        loadChatLogsSummaryBar();
        takeoverTimer = setInterval(checkHumanTakeover, 30000);
        visitorTimer = setInterval(function () {
            loadVisitorStats();
            loadChatLogsSummaryBar();
        }, 60000);
        expiryTimer = setInterval(function () {
            const auth = getStoredStaffAuth();
            if (!auth) {
                staffLogout('일일 인증 시간(12시간)이 만료되어 자동 잠금되었습니다.');
                return;
            }
            updateSessionBadge(auth.expiresAt);
        }, 30000);
    }

    function staffLogout(reasonMsg) {
        stopAuthorizedTimers();
        try { localStorage.removeItem(STAFF_AUTH_STORAGE_KEY); } catch (_) {}
        const bar = document.getElementById('quickBar');
        if (bar) bar.textContent = '';
        const logsModal = document.getElementById('chatLogsModal');
        if (logsModal) logsModal.classList.remove('open');
        const logsList = document.getElementById('chatLogsList');
        if (logsList) logsList.textContent = '';
        lastLogsPayload = null;
        document.body.classList.add('staff-locked');
        const pinInput = document.getElementById('staffPinInput');
        if (pinInput) {
            pinInput.value = '';
            setTimeout(() => pinInput.focus(), 50);
        }
        const msgEl = document.getElementById('staffLoginMsg');
        if (msgEl) msgEl.textContent = reasonMsg || '';
    }

    function togglePinVisibility() {
        const input = document.getElementById('staffPinInput');
        const icon = document.getElementById('pinEyeIcon');
        if (!input || !icon) return;
        const toText = input.type === 'password';
        input.type = toText ? 'text' : 'password';
        icon.className = toText ? 'fa-solid fa-eye-slash' : 'fa-solid fa-eye';
    }

    async function staffAuthFetch(path, options = {}) {
        const auth = getStoredStaffAuth();
        if (!auth) {
            staffLogout('직원 인증이 필요합니다.');
            throw new Error('Not authenticated');
        }
        const headers = Object.assign({}, options.headers || {}, {
            'Authorization': `Bearer ${auth.token}`
        });
        const res = await fetch(`${API_BASE}${path}`, Object.assign({}, options, { headers }));
        if (res.status === 401) {
            staffLogout('직원 인증이 만료되었습니다. 다시 로그인해 주세요.');
            throw new Error('Unauthorized');
        }
        return res;
    }

    async function submitStaffLogin(event) {
        event.preventDefault();
        const pinInput = document.getElementById('staffPinInput');
        const btn = document.getElementById('staffLoginBtn');
        const msgEl = document.getElementById('staffLoginMsg');
        const passcode = (pinInput.value || '').trim();
        if (!passcode) return;

        btn.disabled = true;
        msgEl.style.color = '#fde68a';
        msgEl.textContent = '서버에서 인증 확인 중...';

        try {
            const res = await fetch(`${API_BASE}/api/staff/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ passcode })
            });
            const data = await res.json().catch(() => ({}));
            if (res.ok && data.token) {
                saveStaffAuth(data.token, data.expires_at);
                pinInput.value = '';
                msgEl.textContent = '';
                msgEl.style.color = '#fca5a5';
                unlockStaffApp(data.expires_at, data.quick_buttons);
            } else {
                msgEl.style.color = '#fca5a5';
                msgEl.textContent = data.detail || '인증에 실패했습니다.';
                pinInput.select();
            }
        } catch (_) {
            msgEl.style.color = '#fca5a5';
            msgEl.textContent = '서버 연결에 실패했습니다. 잠시 후 다시 시도해 주세요.';
        } finally {
            btn.disabled = false;
        }
    }

    async function verifyExistingStaffSession() {
        const auth = getStoredStaffAuth();
        if (!auth) {
            const pinInput = document.getElementById('staffPinInput');
            if (pinInput) pinInput.focus();
            return;
        }
        try {
            const res = await staffAuthFetch('/api/staff/session');
            if (!res.ok) return;
            const data = await res.json();
            unlockStaffApp(data.expires_at || auth.expiresAt, data.quick_buttons);
        } catch (_) {
            // 만료 시 staffAuthFetch에서 자동 잠금 처리됨
        }
    }

    function autoResize(textarea) {
        textarea.style.height = '24px';
        textarea.style.height = Math.min(textarea.scrollHeight, 90) + 'px';
    }

    function scrollToBottom() {
        if (chatContainer) chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    function sanitizeStaffUrl(rawUrl) {
        if (!rawUrl) return '';
        const decoded = rawUrl.replace(/&amp;/g, '&').trim();
        if (!decoded || /[\u0000-\u001F\u007F]/.test(decoded)) return '';
        if ((decoded.startsWith('/media/') || decoded.startsWith('/manual_images/')) && !decoded.includes('..') && !decoded.startsWith('//')) {
            return `${API_BASE}${decoded}`;
        }
        try {
            const parsed = new URL(decoded);
            if (parsed.protocol === 'https:' || parsed.protocol === 'http:') {
                return parsed.href;
            }
        } catch (_) {}
        return '';
    }

    function escapeAttr(val) {
        return String(val || '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function handleImageSelect(event) {
        const file = event.target.files[0];
        if (!file) return;
        if (!ALLOWED_STAFF_IMAGE_MIMES.includes(file.type) || file.size > MAX_STAFF_IMAGE_BYTES) {
            alert('JPG, PNG, WEBP, GIF 형식의 15MB 이하 이미지만 업로드할 수 있습니다.');
            event.target.value = '';
            return;
        }

        const reader = new FileReader();
        reader.onload = function (e) {
            const img = new Image();
            img.onload = function () {
                const canvas = document.createElement('canvas');
                let width = img.width;
                let height = img.height;
                const maxDim = 1200;

                if (width > maxDim || height > maxDim) {
                    if (width > height) {
                        height = Math.round((height * maxDim) / width);
                        width = maxDim;
                    } else {
                        width = Math.round((width * maxDim) / height);
                        height = maxDim;
                    }
                }

                canvas.width = width;
                canvas.height = height;
                const ctx = canvas.getContext('2d');
                ctx.drawImage(img, 0, 0, width, height);

                selectedBase64 = canvas.toDataURL('image/jpeg', 0.85);
                previewImg.src = selectedBase64;
                previewBar.style.display = 'flex';
            };
            img.src = e.target.result;
        };
        reader.readAsDataURL(file);
    }

    function activateTrainMode() {
        if (!userInput.value.startsWith('[지식학습]')) {
            userInput.value = '[지식학습] ' + userInput.value;
        }
        userInput.focus();
        const len = userInput.value.length;
        userInput.setSelectionRange(len, len);
        autoResize(userInput);

        const previewText = document.getElementById('previewText');
        if (previewText) {
            previewText.innerHTML = '🎓 <strong>AI 학습 모드 활성화</strong>: 입력된 텍스트와 첨부 사진이 AI 지식 데이터베이스에 즉시 동적 저장됩니다.';
        }
        previewBar.style.display = 'flex';
    }

    function clearSelectedImage() {
        selectedBase64 = null;
        if (imageInput) imageInput.value = '';
        if (previewImg) previewImg.src = '';
        if (previewBar) previewBar.style.display = 'none';
    }

    function formatMarkdown(text) {
        if (!text) return '';

        let str = text
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');

        const placeholders = [];
        function addPlaceholder(htmlSnippet) {
            const id = `___TOKEN_${placeholders.length}___`;
            placeholders.push({ id, html: htmlSnippet });
            return id;
        }

        str = str.replace(/!\[(.*?)\]\((.*?)\)/g, function (match, alt, url) {
            const safeUrl = sanitizeStaffUrl(url);
            if (!safeUrl) return match;
            const cleanAlt = alt.trim() || '매뉴얼 이미지';
            const imgCard = `
                <div class="chat-img-card-wrapper" style="margin: 8px 0;">
                    <img src="${escapeAttr(safeUrl)}" class="chat-img-thumb js-modal-img" alt="${cleanAlt}" />
                    <span style="font-size: 0.78rem; color: #ffd700; font-weight: 600; display: block; margin-top: 4px;">📖 ${cleanAlt} (터치하여 크게보기)</span>
                </div>
            `;
            return addPlaceholder(imgCard);
        });

        str = str.replace(/\[([^\]]+)\]\(([^)]+)\)/g, function (match, label, url) {
            const safeUrl = sanitizeStaffUrl(url);
            const cleanLabel = label.trim();
            if (!safeUrl) return cleanLabel;
            const linkHtml = `<a href="${escapeAttr(safeUrl)}" target="_blank" rel="noopener noreferrer" class="chat-link">${cleanLabel} <i class="fa-solid fa-arrow-up-right-from-square" style="font-size:0.75em;"></i></a>`;
            return addPlaceholder(linkHtml);
        });

        const rawUrlRegex = /(https?:\/\/[^\s<"]+)/g;
        str = str.replace(rawUrlRegex, function (match, url) {
            const safeUrl = sanitizeStaffUrl(url);
            if (!safeUrl) return match;
            const linkHtml = `<a href="${escapeAttr(safeUrl)}" target="_blank" rel="noopener noreferrer" class="chat-link">${escapeAttr(safeUrl)} <i class="fa-solid fa-arrow-up-right-from-square" style="font-size:0.75em;"></i></a>`;
            return addPlaceholder(linkHtml);
        });

        str = str.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');

        for (let i = 0; i < placeholders.length; i++) {
            str = str.replace(placeholders[i].id, placeholders[i].html);
        }

        return str;
    }

    function appendMessage(sender, text, imgData = null) {
        const row = document.createElement('div');
        row.className = `message-row ${sender}`;

        const avatar = document.createElement('div');
        avatar.className = 'avatar';
        avatar.innerHTML = sender === 'ai' ? '<i class="fa-solid fa-robot"></i>' : '<i class="fa-solid fa-user"></i>';

        const bubble = document.createElement('div');
        bubble.className = 'bubble';

        if (imgData && /^data:image\/(jpeg|png|webp|gif);base64,/i.test(imgData)) {
            const attachedImg = document.createElement('img');
            attachedImg.src = imgData;
            attachedImg.className = 'chat-img-thumb js-modal-img';
            attachedImg.alt = '첨부 이미지';
            bubble.appendChild(attachedImg);
            if (text) bubble.appendChild(document.createElement('br'));
        }
        if (text) {
            const textContainer = document.createElement('span');
            textContainer.innerHTML = formatMarkdown(text);
            bubble.appendChild(textContainer);
        }

        row.appendChild(avatar);
        row.appendChild(bubble);
        chatContainer.appendChild(row);

        scrollToBottom();
    }

    function showTypingIndicator() {
        const row = document.createElement('div');
        row.className = 'message-row ai';
        row.id = 'typingIndicator';

        const avatar = document.createElement('div');
        avatar.className = 'avatar';
        avatar.innerHTML = '<i class="fa-solid fa-robot"></i>';

        const bubble = document.createElement('div');
        bubble.className = 'bubble typing-indicator';
        bubble.innerHTML = '<div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div>';

        row.appendChild(avatar);
        row.appendChild(bubble);
        chatContainer.appendChild(row);

        scrollToBottom();
    }

    function removeTypingIndicator() {
        const indicator = document.getElementById('typingIndicator');
        if (indicator) indicator.remove();
    }

    function sendQuickQuery(text) {
        userInput.value = text;
        sendMessage();
    }

    async function sendMessage() {
        const text = userInput.value.trim();
        const imageB64 = selectedBase64;

        if (!text && !imageB64) return;

        appendMessage('user', text, imageB64);

        userInput.value = '';
        userInput.style.height = '24px';
        clearSelectedImage();

        showTypingIndicator();

        try {
            const response = await staffAuthFetch('/api/staff/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    message: text,
                    image_base64: imageB64,
                    user_id: staffSessionId
                })
            });

            const data = await response.json();
            removeTypingIndicator();

            if (response.ok && data.reply) {
                appendMessage('ai', data.reply);
            } else {
                appendMessage('ai', '⚠️ 죄송합니다. 답변을 불러오는 중에 오류가 발생했습니다.');
            }
        } catch (error) {
            removeTypingIndicator();
            if (error && error.message !== 'Unauthorized' && error.message !== 'Not authenticated') {
                appendMessage('ai', '⚠️ 네트워크 연결 오류가 발생했습니다.');
            }
        }
    }

    function openModal(src) {
        if (!modalImg || !imageModal) return;
        modalImg.src = src;
        imageModal.style.display = 'flex';
    }

    function closeModal() {
        if (imageModal) imageModal.style.display = 'none';
    }

    async function checkHumanTakeover() {
        try {
            const res = await staffAuthFetch('/api/human-takeover');
            if (!res.ok) return;
            const data = await res.json();
            const banner = document.getElementById('takeover-banner');
            const list = document.getElementById('takeover-list');

            if (data.paused_count > 0) {
                const customerList = data.paused_customers
                    .map(c => `${c.customer_id.substring(0, 8)}... (${c.remaining_minutes}분 남음)`)
                    .join(', ');
                list.textContent = customerList;
                banner.style.display = 'flex';
            } else {
                banner.style.display = 'none';
            }
        } catch (_) {}
    }

    async function resumeAllAI() {
        try {
            const res = await staffAuthFetch('/api/human-takeover');
            if (!res.ok) return;
            const data = await res.json();
            for (const c of (data.paused_customers || [])) {
                await staffAuthFetch(`/api/human-takeover/resume/${encodeURIComponent(c.customer_id)}`, { method: 'POST' });
            }
            document.getElementById('takeover-banner').style.display = 'none';
        } catch (_) {}
    }

    function toggleVisitorDetails() {
        const box = document.getElementById('vs-details-box');
        const hint = document.getElementById('vs-toggle-hint');
        if (!box) return;
        const opening = box.style.display === 'none';
        box.style.display = opening ? 'block' : 'none';
        if (hint) hint.textContent = opening ? '닫기 ▴' : '일별 상세 ▾';
    }

    async function loadVisitorStats() {
        const summaryEl = document.getElementById('vs-summary-text');
        const detailsEl = document.getElementById('vs-details-box');
        if (!summaryEl || !detailsEl) return;
        try {
            const res = await staffAuthFetch('/api/analytics/summary?days=14');
            if (!res.ok) return;
            const data = await res.json();
            const t = data.today || { uv: 0, pv: 0 };
            const y = data.yesterday || { uv: 0, pv: 0 };
            summaryEl.textContent = `오늘 ${t.uv}명 (조회 ${t.pv}) · 어제 ${y.uv}명 · 최근 14일 ${data.total_uv}명`;

            const refLabels = { naver: '네이버', instagram: '인스타', google: '구글', kakao: '카카오', direct: '직접', other: '기타' };
            const refEntries = Object.entries(data.total_referrers || {})
                .sort((a, b) => b[1] - a[1])
                .map(([k, v]) => `${refLabels[k] || k} ${v}명`)
                .join(' · ');

            detailsEl.textContent = '';
            const refLine = document.createElement('div');
            refLine.style.marginBottom = '6px';
            refLine.style.color = '#fef08a';
            refLine.textContent = `유입경로(14일): ${refEntries || '데이터 수집 시작됨'}`;
            detailsEl.appendChild(refLine);

            (data.daily || []).forEach(day => {
                const row = document.createElement('div');
                row.style.display = 'flex';
                row.style.justifyContent = 'space-between';
                row.style.padding = '3px 0';
                row.style.borderBottom = '1px solid rgba(255,255,255,0.06)';
                const dSpan = document.createElement('span');
                dSpan.textContent = day.date;
                const cSpan = document.createElement('span');
                cSpan.textContent = `방문 ${day.uv}명 / 조회 ${day.pv}회`;
                row.appendChild(dSpan);
                row.appendChild(cSpan);
                detailsEl.appendChild(row);
            });
        } catch (_) {
            summaryEl.textContent = '통계 연결 대기 중';
        }
    }

    const CHANNEL_LABELS = {
        WEB: '🌐 홈페이지 AI채팅',
        INSTAGRAM: '📸 인스타 DM',
        NAVER: '💚 네이버 톡톡',
        STAFF: '🎓 스태프 질문'
    };

    function formatShortSender(senderId) {
        const clean = String(senderId || 'guest').replace(/^(user_|web_|staff_)/i, '');
        return clean.length > 10 ? clean.slice(-8) : clean;
    }

    async function loadChatLogsSummaryBar() {
        const el = document.getElementById('cl-summary-text');
        if (!el) return;
        try {
            const res = await staffAuthFetch('/api/staff/logs?days=30&channel=customer&limit=50');
            if (!res.ok) return;
            const data = await res.json();
            const cc = data.channel_counts || {};
            const todayCnt = data.today_customer_chats || 0;
            const totalCnt = data.total_customer_chats || 0;
            el.textContent = `오늘 ${todayCnt}건 · 최근 30일 ${totalCnt}건 (홈페이지 ${cc.WEB || 0} · 인스타 ${cc.INSTAGRAM || 0} · 네이버 ${cc.NAVER || 0})`;
        } catch (_) {
            el.textContent = '대화 내역 대기 중';
        }
    }

    function createTurnElement(msg) {
        const box = document.createElement('div');
        box.className = 'turn-box';

        const qDiv = document.createElement('div');
        qDiv.className = 'turn-q';
        qDiv.textContent = '🙋 손님: ' + (msg.user_message || '(사진 첨부 문의)');
        box.appendChild(qDiv);

        if (msg.image_url) {
            const safeImg = sanitizeStaffUrl(msg.image_url);
            if (safeImg) {
                const img = document.createElement('img');
                img.src = safeImg;
                img.className = 'chat-img-thumb js-modal-img';
                img.alt = '손님 첨부 사진';
                img.style.maxWidth = '160px';
                box.appendChild(img);
            }
        }

        const aDiv = document.createElement('div');
        aDiv.className = 'turn-a';
        aDiv.textContent = '🤖 AI 답변: ' + (msg.ai_reply || '');
        box.appendChild(aDiv);

        const tDiv = document.createElement('div');
        tDiv.className = 'turn-time';
        tDiv.textContent = msg.time_kst || msg.timestamp || '';
        box.appendChild(tDiv);

        return box;
    }

    function renderChatLogsView() {
        const listEl = document.getElementById('chatLogsList');
        const metaEl = document.getElementById('chatLogsMetaBar');
        const modeSel = document.getElementById('logViewModeSelect');
        if (!listEl || !metaEl) return;

        listEl.textContent = '';
        if (!lastLogsPayload) {
            metaEl.textContent = '데이터가 없습니다.';
            return;
        }

        const cc = lastLogsPayload.channel_counts || {};
        metaEl.textContent = `조회 결과 ${lastLogsPayload.filtered_count || 0}건 (기간 내 전체 손님 상담 ${lastLogsPayload.total_customer_chats || 0}건 — 홈페이지 ${cc.WEB || 0} · 인스타 ${cc.INSTAGRAM || 0} · 네이버 ${cc.NAVER || 0} · 클레임 ${lastLogsPayload.escalated_count || 0})`;

        const viewMode = modeSel ? modeSel.value : 'grouped';
        if (viewMode === 'grouped') {
            const convs = lastLogsPayload.conversations || [];
            if (convs.length === 0) {
                const empty = document.createElement('div');
                empty.style.padding = '32px 12px';
                empty.style.textAlign = 'center';
                empty.style.color = '#9ca3af';
                empty.textContent = '선택한 조건에 해당하는 AI 문의 내역이 아직 없습니다.';
                listEl.appendChild(empty);
                return;
            }
            convs.forEach(conv => {
                const card = document.createElement('div');
                card.className = conv.has_escalated ? 'conv-card escalated' : 'conv-card';

                const head = document.createElement('div');
                head.className = 'conv-head';

                const leftWrap = document.createElement('div');
                leftWrap.style.display = 'flex';
                leftWrap.style.alignItems = 'center';
                leftWrap.style.gap = '6px';

                const chSpan = document.createElement('span');
                const chKey = ['WEB', 'INSTAGRAM', 'NAVER', 'STAFF'].includes(conv.channel) ? conv.channel : 'WEB';
                chSpan.className = `ch-badge ch-${chKey}`;
                chSpan.textContent = CHANNEL_LABELS[conv.channel] || conv.channel;
                leftWrap.appendChild(chSpan);

                const idSpan = document.createElement('span');
                idSpan.style.color = '#e5e7eb';
                idSpan.style.fontWeight = '600';
                idSpan.textContent = `손님 #${formatShortSender(conv.sender_id)} (${conv.turn_count}회 대화)`;
                leftWrap.appendChild(idSpan);

                if (conv.has_escalated) {
                    const esc = document.createElement('span');
                    esc.className = 'esc-badge';
                    esc.textContent = '🚨 클레임/긴급';
                    leftWrap.appendChild(esc);
                }

                const rightSpan = document.createElement('span');
                rightSpan.style.color = '#9ca3af';
                rightSpan.textContent = `최근 ${conv.latest_time_kst || ''}`;

                head.appendChild(leftWrap);
                head.appendChild(rightSpan);
                card.appendChild(head);

                (conv.messages || []).forEach(m => {
                    card.appendChild(createTurnElement(m));
                });

                listEl.appendChild(card);
            });
        } else {
            const items = lastLogsPayload.recent_logs_sample || [];
            if (items.length === 0) {
                const empty = document.createElement('div');
                empty.style.padding = '32px 12px';
                empty.style.textAlign = 'center';
                empty.style.color = '#9ca3af';
                empty.textContent = '선택한 조건에 해당하는 AI 문의 내역이 아직 없습니다.';
                listEl.appendChild(empty);
                return;
            }
            items.forEach(item => {
                const card = document.createElement('div');
                card.className = item.is_escalated ? 'conv-card escalated' : 'conv-card';

                const head = document.createElement('div');
                head.className = 'conv-head';

                const chSpan = document.createElement('span');
                const chKey = ['WEB', 'INSTAGRAM', 'NAVER', 'STAFF'].includes(item.channel) ? item.channel : 'WEB';
                chSpan.className = `ch-badge ch-${chKey}`;
                chSpan.textContent = `${CHANNEL_LABELS[item.channel] || item.channel} · #${formatShortSender(item.sender_id)}`;
                head.appendChild(chSpan);

                const rightSpan = document.createElement('span');
                rightSpan.style.color = '#9ca3af';
                rightSpan.textContent = item.time_kst || '';
                head.appendChild(rightSpan);

                card.appendChild(head);
                card.appendChild(createTurnElement(item));
                listEl.appendChild(card);
            });
        }
    }

    async function fetchAndRenderChatLogs() {
        const metaEl = document.getElementById('chatLogsMetaBar');
        const daysSel = document.getElementById('logDaysSelect');
        const searchIn = document.getElementById('logSearchInput');
        if (metaEl) metaEl.textContent = '서버에서 대화 기록을 불러오는 중...';

        const days = daysSel ? daysSel.value : '30';
        const q = searchIn ? searchIn.value.trim() : '';
        const params = new URLSearchParams({
            days: days,
            channel: currentLogChannel,
            limit: '300'
        });
        if (q) params.set('q', q);

        try {
            const res = await staffAuthFetch(`/api/staff/logs?${params.toString()}`);
            if (!res.ok) {
                if (metaEl) metaEl.textContent = '대화 기록을 불러오지 못했습니다.';
                return;
            }
            lastLogsPayload = await res.json();
            renderChatLogsView();
        } catch (err) {
            if (err && err.message !== 'Unauthorized' && err.message !== 'Not authenticated' && metaEl) {
                metaEl.textContent = '네트워크 오류로 대화 기록을 불러오지 못했습니다.';
            }
        }
    }

    function openChatLogsModal() {
        const modal = document.getElementById('chatLogsModal');
        if (!modal) return;
        modal.classList.add('open');
        fetchAndRenderChatLogs();
    }

    function closeChatLogsModal() {
        const modal = document.getElementById('chatLogsModal');
        if (modal) modal.classList.remove('open');
    }

    function bindUiEvents() {
        const loginForm = document.getElementById('staffLoginForm');
        if (loginForm) loginForm.addEventListener('submit', submitStaffLogin);

        const pinToggleBtn = document.getElementById('pinToggleBtn');
        if (pinToggleBtn) pinToggleBtn.addEventListener('click', togglePinVisibility);

        const logoutBtn = document.getElementById('staffLogoutBtn');
        if (logoutBtn) logoutBtn.addEventListener('click', () => staffLogout('잠금 처리되었습니다.'));

        const resumeBtn = document.getElementById('resumeAllAiBtn');
        if (resumeBtn) resumeBtn.addEventListener('click', resumeAllAI);

        const visitorBar = document.getElementById('visitor-stats-bar');
        if (visitorBar) visitorBar.addEventListener('click', toggleVisitorDetails);

        const openLogsHeaderBtn = document.getElementById('openLogsHeaderBtn');
        if (openLogsHeaderBtn) openLogsHeaderBtn.addEventListener('click', openChatLogsModal);

        const chatLogsBar = document.getElementById('chat-logs-bar');
        if (chatLogsBar) chatLogsBar.addEventListener('click', openChatLogsModal);

        const closeLogsBtn = document.getElementById('closeLogsModalBtn');
        if (closeLogsBtn) closeLogsBtn.addEventListener('click', closeChatLogsModal);

        const refreshLogsBtn = document.getElementById('refreshLogsBtn');
        if (refreshLogsBtn) refreshLogsBtn.addEventListener('click', fetchAndRenderChatLogs);

        const logDaysSelect = document.getElementById('logDaysSelect');
        if (logDaysSelect) logDaysSelect.addEventListener('change', fetchAndRenderChatLogs);

        const logViewModeSelect = document.getElementById('logViewModeSelect');
        if (logViewModeSelect) logViewModeSelect.addEventListener('change', renderChatLogsView);

        const logSearchInput = document.getElementById('logSearchInput');
        if (logSearchInput) {
            logSearchInput.addEventListener('keydown', function (e) {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    fetchAndRenderChatLogs();
                }
            });
        }

        const logChannelTabs = document.getElementById('logChannelTabs');
        if (logChannelTabs) {
            logChannelTabs.addEventListener('click', function (e) {
                const tabBtn = e.target.closest('button.log-tab-btn');
                if (!tabBtn) return;
                currentLogChannel = tabBtn.getAttribute('data-channel') || 'customer';
                logChannelTabs.querySelectorAll('.log-tab-btn').forEach(b => b.classList.remove('active'));
                tabBtn.classList.add('active');
                fetchAndRenderChatLogs();
            });
        }

        const chatLogsList = document.getElementById('chatLogsList');
        if (chatLogsList) {
            chatLogsList.addEventListener('click', function (e) {
                const img = e.target.closest('img.js-modal-img');
                if (img && img.src) openModal(img.src);
            });
        }

        const removeImgBtn = document.getElementById('removeImgBtn');
        if (removeImgBtn) removeImgBtn.addEventListener('click', clearSelectedImage);

        const trainModeBtn = document.getElementById('trainModeBtn');
        if (trainModeBtn) trainModeBtn.addEventListener('click', activateTrainMode);

        const cameraBtn = document.getElementById('cameraBtn');
        if (cameraBtn && imageInput) cameraBtn.addEventListener('click', () => imageInput.click());

        if (imageInput) imageInput.addEventListener('change', handleImageSelect);

        if (userInput) {
            userInput.addEventListener('input', function () { autoResize(this); });
            userInput.addEventListener('keydown', function (e) {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    sendMessage();
                }
            });
        }

        const sendBtn = document.getElementById('sendBtn');
        if (sendBtn) sendBtn.addEventListener('click', sendMessage);

        if (imageModal) imageModal.addEventListener('click', closeModal);

        if (chatContainer) {
            chatContainer.addEventListener('click', function (e) {
                const img = e.target.closest('img.js-modal-img');
                if (img && img.src) {
                    openModal(img.src);
                }
            });
            chatContainer.addEventListener('error', function (e) {
                const target = e.target;
                if (target && target.tagName === 'IMG' && target.classList.contains('chat-img-thumb') && target.src !== FALLBACK_IMG_SVG) {
                    target.src = FALLBACK_IMG_SVG;
                }
            }, true);
        }
    }

    bindUiEvents();
    verifyExistingStaffSession();
})();
