/**
 * Müşteri Hizmetleri AI Chatbot - İstemci Tarafı Dinamik Etkileşimler
 * ================================================================
 * 1. Paralel İstek / Çift Gönderim Engeli (Single-Flight Lock)
 * 2. Fotoğraf 1 Stili: Kompakt, Doğal ve Zarif Metin Akışı (Fit-Content)
 * 3. Çözüm Adımları & Inline Geri Bildirim
 */

document.addEventListener('DOMContentLoaded', () => {
    const messagesContainer = document.getElementById('messagesContainer');
    const chatBody = document.getElementById('chatBody');
    const userInput = document.getElementById('userInput');
    const sendBtn = document.getElementById('sendBtn');
    const resetBtn = document.getElementById('resetBtn');

    let isProcessing = false;
    let currentTypingEl = null;

    // Minimal Bot Avatar SVG
    const botAvatarSvg = `
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2a4 4 0 0 1 4 4v1H8V6a4 4 0 0 1 4-4z"/>
            <rect x="3" y="7" width="18" height="13" rx="3"/>
            <circle cx="9" cy="13" r="1.5" fill="currentColor" stroke="none"/>
            <circle cx="15" cy="13" r="1.5" fill="currentColor" stroke="none"/>
            <path d="M9 17c1 1 5 1 6 0"/>
        </svg>
    `;

    userInput.addEventListener('input', () => {
        userInput.style.height = 'auto';
        userInput.style.height = (userInput.scrollHeight) + 'px';
        if (!isProcessing) {
            sendBtn.disabled = !userInput.value.trim();
        }
    });

    userInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            if (!isProcessing && !sendBtn.disabled && userInput.value.trim()) {
                sendMessage();
            }
        }
    });

    sendBtn.addEventListener('click', () => {
        if (!isProcessing && userInput.value.trim()) {
            sendMessage();
        }
    });

    resetBtn.addEventListener('click', () => {
        if (!isProcessing) {
            resetChat();
        }
    });

    fetchWelcomeMessage();

    function setProcessingState(processing) {
        isProcessing = processing;
        userInput.disabled = processing;
        sendBtn.disabled = processing || !userInput.value.trim();
        if (!processing) {
            userInput.focus();
        }
    }

    async function fetchWelcomeMessage() {
        try {
            const res = await fetch('/api/welcome');
            const data = await res.json();
            renderBotMessage({
                message: data.message || "İyi günler! Müşteri hizmetlerine hoş geldiniz, nasıl yardımcı olabilirim?",
                show_confidence: false,
                solutions: []
            });
        } catch (err) {
            renderBotMessage({
                message: "İyi günler! Müşteri hizmetlerine hoş geldiniz, nasıl yardımcı olabilirim?",
                show_confidence: false,
                solutions: []
            });
        }
    }

    async function sendMessage() {
        const text = userInput.value.trim();
        if (!text || isProcessing) return;

        setProcessingState(true);
        renderUserMessage(text);

        userInput.value = '';
        userInput.style.height = 'auto';

        showTypingIndicator();
        scrollToBottom();

        try {
            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: text })
            });

            const data = await res.json();
            removeTypingIndicator();

            if (!res.ok) {
                renderBotMessage({
                    message: data.error || "Üzgünüm, bu konuyla ilgili şu an bir bilgim yok. Size sipariş, kargo, iade veya ürün konularında yardımcı olabilirim.",
                    show_confidence: false,
                    solutions: []
                });
            } else {
                renderBotMessage(data);
            }
        } catch (err) {
            console.error('Fetch error:', err);
            removeTypingIndicator();
            renderBotMessage({
                message: "Sunucuya bağlanılamadı. Lütfen terminalde `python app.py` komutunun çalıştığından emin olunuz.",
                show_confidence: false,
                solutions: []
            });
        } finally {
            setProcessingState(false);
            scrollToBottom();
        }
    }

    function renderUserMessage(text) {
        const timeStr = getCurrentTime();
        const row = document.createElement('div');
        row.className = 'message-row user';

        row.innerHTML = `
            <div class="msg-content">
                <div class="msg-bubble">${escapeHtml(text)}</div>
                <div class="msg-time">${timeStr}</div>
            </div>
        `;

        messagesContainer.appendChild(row);
        scrollToBottom();
    }

    function renderBotMessage(data) {
        const timeStr = getCurrentTime();
        const row = document.createElement('div');
        row.className = 'message-row bot';

        const contentEl = document.createElement('div');
        contentEl.className = 'msg-content';

        // 1. Ana Bot Metin Balonu (Fotoğraf 1 Gibi Kompakt ve Doğal)
        const bubbleEl = document.createElement('div');
        bubbleEl.className = 'msg-bubble';
        bubbleEl.innerHTML = formatMarkdown(data.message || '');
        contentEl.appendChild(bubbleEl);

        // 2. Minimalist Confidence Tag (Rozet) & Dağılım Tabı
        if (data.show_confidence && data.intent_label && data.confidence) {
            const badgeSection = document.createElement('div');
            badgeSection.className = 'confidence-section';

            const tagEl = document.createElement('button');
            tagEl.type = 'button';
            tagEl.className = 'minimal-confidence-badge';
            tagEl.setAttribute('aria-expanded', 'false');
            tagEl.setAttribute('title', 'Tıklayarak diğer kategorilerdeki güven skorları dağılımını görün');
            const catColor = data.intent_color || 'var(--brand)';

            // Güven rozetinde HER ZAMAN resmi kategori adı gösterilsin
            let categoryName = data.intent_label;
            if (data.category_scores && data.category_scores.length > 0) {
                const topItem = data.category_scores.find(item => item.is_top);
                if (topItem && topItem.label) {
                    categoryName = topItem.label;
                }
            }

            tagEl.innerHTML = `
                <span class="badge-dot" style="background: ${catColor}"></span>
                <span class="badge-cat">${escapeHtml(categoryName)}</span>
                <span class="badge-sep">•</span>
                <span class="badge-score">%${data.confidence.toFixed(1)} Güven</span>
                <svg class="badge-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <polyline points="6 9 12 15 18 9"></polyline>
                </svg>
            `;
            badgeSection.appendChild(tagEl);

            // Kategori Güven Dağılımı Tabı
            if (data.category_scores && data.category_scores.length > 0) {
                const distTab = document.createElement('div');
                distTab.className = 'confidence-dist-tab';
                distTab.style.display = 'none';

                // Tab Başlığı
                const tabHeader = document.createElement('div');
                tabHeader.className = 'dist-tab-header';
                tabHeader.innerHTML = `
                    <div class="dist-tab-title">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                            <line x1="18" y1="20" x2="18" y2="10"></line>
                            <line x1="12" y1="20" x2="12" y2="4"></line>
                            <line x1="6" y1="20" x2="6" y2="14"></line>
                        </svg>
                        <span>Güven Skorları Dağılımı</span>
                    </div>
                    <button type="button" class="dist-tab-close" title="Kapat">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                            <line x1="18" y1="6" x2="6" y2="18"></line>
                            <line x1="6" y1="6" x2="18" y2="18"></line>
                        </svg>
                    </button>
                `;
                distTab.appendChild(tabHeader);

                // Kategori Satırları
                const listEl = document.createElement('div');
                listEl.className = 'dist-tab-list';

                data.category_scores.forEach(item => {
                    if (item.category === 'genel_sohbet') return;
                    const rowEl = document.createElement('div');
                    rowEl.className = `dist-row ${item.is_top ? 'is-top' : ''}`;
                    const itemColor = item.color || 'var(--brand)';
                    const scoreVal = typeof item.score === 'number' ? item.score.toFixed(1) : item.score;
                    const barWidth = Math.min(100, Math.max(3, Number(item.score) || 0));

                    rowEl.innerHTML = `
                        <div class="dist-row-info">
                            <div class="dist-cat-name">
                                <span class="dist-cat-dot" style="background: ${itemColor}"></span>
                                <span class="dist-cat-label">${escapeHtml(item.label)}</span>
                                ${item.is_top ? '<span class="dist-active-pill">Seçilen</span>' : ''}
                            </div>
                            <span class="dist-score">%${scoreVal}</span>
                        </div>
                        <div class="dist-bar-track">
                            <div class="dist-bar-fill" style="width: ${barWidth}%; background: ${itemColor};"></div>
                        </div>
                    `;
                    listEl.appendChild(rowEl);
                });
                distTab.appendChild(listEl);

                // Minimal Açıklama / Footer
                const footerEl = document.createElement('div');
                footerEl.className = 'dist-tab-footer';
                footerEl.textContent = 'BERT NLI anlamsal eşleşme skorları';
                distTab.appendChild(footerEl);

                badgeSection.appendChild(distTab);

                // Rozet tıklama ile aç/kapa
                tagEl.addEventListener('click', (e) => {
                    e.stopPropagation();
                    const isVisible = distTab.style.display !== 'none';
                    distTab.style.display = isVisible ? 'none' : 'block';
                    tagEl.classList.toggle('active', !isVisible);
                    tagEl.setAttribute('aria-expanded', String(!isVisible));
                    if (!isVisible) {
                        scrollToBottom();
                    }
                });

                // Kapat butonuna tıklama
                const closeBtn = tabHeader.querySelector('.dist-tab-close');
                closeBtn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    distTab.style.display = 'none';
                    tagEl.classList.remove('active');
                    tagEl.setAttribute('aria-expanded', 'false');
                });
            }

            contentEl.appendChild(badgeSection);
        }

        // 3. Inline Çözüm Kartları
        if (data.solutions && data.solutions.length > 0) {
            const solContainer = document.createElement('div');
            solContainer.className = 'solutions-container';

            const title = document.createElement('div');
            title.className = 'solutions-title';
            title.textContent = 'HIZLI ÇÖZÜM SEÇENEKLERİ';
            solContainer.appendChild(title);

            data.solutions.forEach(sol => {
                const card = document.createElement('button');
                card.type = 'button';
                card.className = 'solution-card';
                card.innerHTML = `
                    <span class="solution-dot" style="background: ${data.intent_color || 'var(--brand)'}"></span>
                    <div class="solution-info">
                        <div class="solution-label">${escapeHtml(sol.label)}</div>
                        <div class="solution-desc">${escapeHtml(sol.desc)}</div>
                    </div>
                    <svg class="solution-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <polyline points="9 18 15 12 9 6"></polyline>
                    </svg>
                `;

                card.addEventListener('click', () => {
                    if (!isProcessing) {
                        handleSolutionClick(sol.id, sol.label, solContainer);
                    }
                });
                solContainer.appendChild(card);
            });

            contentEl.appendChild(solContainer);

            // 4. Inline Yorum / Ek Açıklama Kutusu
            const commentArea = document.createElement('div');
            commentArea.className = 'comment-area';
            commentArea.innerHTML = `
                <div class="comment-header">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
                    </svg>
                    <span>Farklı bir durum veya eklemek istediğiniz not var mı?</span>
                </div>
                <div class="comment-input-row">
                    <textarea class="comment-textarea" placeholder="Buraya detay yazarak durumu iletebilirsiniz..." rows="1"></textarea>
                    <button class="comment-send-btn" title="Notu İlet" type="button">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                            <line x1="22" y1="2" x2="11" y2="13"></line>
                            <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
                        </svg>
                    </button>
                </div>
            `;

            const commentTextarea = commentArea.querySelector('.comment-textarea');
            const commentBtn = commentArea.querySelector('.comment-send-btn');

            commentTextarea.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    if (!isProcessing && commentTextarea.value.trim()) {
                        submitComment(commentTextarea.value.trim(), commentArea);
                    }
                }
            });

            commentBtn.addEventListener('click', () => {
                if (!isProcessing && commentTextarea.value.trim()) {
                    submitComment(commentTextarea.value.trim(), commentArea);
                }
            });

            contentEl.appendChild(commentArea);
        }

        const timeEl = document.createElement('div');
        timeEl.className = 'msg-time';
        timeEl.textContent = timeStr;
        contentEl.appendChild(timeEl);

        row.innerHTML = `<div class="msg-avatar">${botAvatarSvg}</div>`;
        row.appendChild(contentEl);

        messagesContainer.appendChild(row);
        scrollToBottom();
    }

    async function handleSolutionClick(solutionId, solutionLabel, containerEl) {
        if (isProcessing) return;

        if (containerEl) {
            containerEl.querySelectorAll('.solution-card').forEach(c => c.disabled = true);
        }

        setProcessingState(true);
        renderUserMessage(solutionLabel);

        showTypingIndicator();
        scrollToBottom();

        try {
            const res = await fetch('/api/solution', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ solution_id: solutionId, solution_label: solutionLabel })
            });

            const data = await res.json();
            removeTypingIndicator();

            renderBotMessage({
                message: data.message,
                show_confidence: false,
                solutions: data.solutions || []
            });
        } catch (err) {
            console.error('Solution click error:', err);
            removeTypingIndicator();
            renderBotMessage({
                message: "Sunucuya bağlanılamadı. Lütfen terminalde `python app.py` komutunun çalıştığından emin olunuz.",
                show_confidence: false,
                solutions: []
            });
        } finally {
            setProcessingState(false);
            scrollToBottom();
        }
    }

    async function submitComment(commentText, commentAreaEl) {
        if (!commentText || isProcessing) return;

        setProcessingState(true);
        renderUserMessage(`Ek Bilgi: ${commentText}`);

        const textarea = commentAreaEl.querySelector('.comment-textarea');
        if (textarea) textarea.value = '';

        showTypingIndicator();
        scrollToBottom();

        try {
            const res = await fetch('/api/comment', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ comment: commentText })
            });

            const data = await res.json();
            removeTypingIndicator();

            renderBotMessage(data);
        } catch (err) {
            removeTypingIndicator();
            renderBotMessage({
                message: "Ek açıklama işlenirken bir sorun oluştu.",
                show_confidence: false,
                solutions: []
            });
        } finally {
            setProcessingState(false);
            scrollToBottom();
        }
    }

    async function resetChat() {
        if (!confirm('Sohbeti baştan başlatmak istiyor musunuz?')) return;

        setProcessingState(true);
        messagesContainer.innerHTML = '';

        showTypingIndicator();
        scrollToBottom();

        try {
            const res = await fetch('/api/reset', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });
            const data = await res.json();
            removeTypingIndicator();

            renderBotMessage({
                message: data.message || "İyi günler! Müşteri hizmetlerine hoş geldiniz, size nasıl yardımcı olabilirim?",
                show_confidence: false,
                solutions: []
            });
        } catch (err) {
            removeTypingIndicator();
            renderBotMessage({
                message: "İyi günler! Müşteri hizmetlerine hoş geldiniz, size nasıl yardımcı olabilirim?",
                show_confidence: false,
                solutions: []
            });
        } finally {
            userInput.value = '';
            userInput.style.height = 'auto';
            setProcessingState(false);
            scrollToBottom();
        }
    }

    function showTypingIndicator() {
        if (currentTypingEl) return currentTypingEl;

        const row = document.createElement('div');
        row.className = 'message-row bot typing-row';
        row.innerHTML = `
            <div class="msg-avatar">${botAvatarSvg}</div>
            <div class="msg-content">
                <div class="typing-indicator">
                    <span class="typing-dot"></span>
                    <span class="typing-dot"></span>
                    <span class="typing-dot"></span>
                </div>
            </div>
        `;
        messagesContainer.appendChild(row);
        currentTypingEl = row;
        return row;
    }

    function removeTypingIndicator() {
        if (currentTypingEl && currentTypingEl.parentNode) {
            currentTypingEl.parentNode.removeChild(currentTypingEl);
        }
        currentTypingEl = null;
        document.querySelectorAll('.typing-row').forEach(el => el.remove());
    }

    function scrollToBottom() {
        setTimeout(() => {
            chatBody.scrollTop = chatBody.scrollHeight;
        }, 30);
    }

    function getCurrentTime() {
        const now = new Date();
        const hours = String(now.getHours()).padStart(2, '0');
        const minutes = String(now.getMinutes()).padStart(2, '0');
        return `${hours}:${minutes}`;
    }

    function escapeHtml(str) {
        if (!str) return '';
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    /**
     * Fotoğraf 1 Stili: Doğal, Akıcı ve Kompakt Formatlayıcı
     * ====================================================
     * - Metin doğal paragraf akışında sunulur, devasa kutu oluşturmaz
     * - `kod` etiketleri şık `.code-pill` etiketine dönüşür
     * - Aşırı boşluklar ve devasa listeleme div'leri kaldırılır
     */
    function formatMarkdown(rawText) {
        if (!rawText) return '';

        let text = escapeHtml(rawText);

        // 1. Kodlar: `kod` -> <span class="code-pill">kod</span>
        text = text.replace(/`([^`]+)`/g, '<span class="code-pill">$1</span>');

        // 2. Kalın metinler: **bold** -> <strong>bold</strong>
        text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

        // 3. Satır kırılımlarını düzenle (çift satırları temizle, tek satır akışı sağla)
        const lines = text.split('\n');
        const cleanLines = [];

        for (let i = 0; i < lines.length; i++) {
            let line = lines[i].trim();
            if (!line) continue;

            // Madde işareti varsa zarif bir nokta ile göster
            if (line.startsWith('•') || line.startsWith('- ')) {
                let bulletContent = line.replace(/^[•\-]\s*/, '');
                cleanLines.push(`<div class="compact-bullet"><span class="dot">•</span> <span>${bulletContent}</span></div>`);
            } else {
                cleanLines.push(`<div class="compact-line">${line}</div>`);
            }
        }

        return cleanLines.join('');
    }

    // Dışarı tıklandığında açık olan güven dağılım tablarını kapat
    document.addEventListener('click', (e) => {
        if (!e.target.closest('.confidence-section')) {
            document.querySelectorAll('.confidence-dist-tab').forEach(tab => {
                tab.style.display = 'none';
            });
            document.querySelectorAll('.minimal-confidence-badge.active').forEach(badge => {
                badge.classList.remove('active');
                badge.setAttribute('aria-expanded', 'false');
            });
        }
    });
});
