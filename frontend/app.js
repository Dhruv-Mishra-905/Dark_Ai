(() => {
  const tabChat = document.getElementById('tab-chat');
  const tabImage = document.getElementById('tab-image');
  const tabs = [tabChat, tabImage];
  const chooser = document.getElementById('mode-chooser');
  const panelChat = document.getElementById('panel-chat');
  const panelImage = document.getElementById('panel-image');

  const statusDot = document.getElementById('status-dot');
  const statusLabel = document.getElementById('status-label');
  const statusDetail = document.getElementById('status-detail');
  const stopAllBtn = document.getElementById('stop-all-btn');

  const chatCharacter = document.getElementById('chat-character');
  const chatModel = document.getElementById('chat-model');
  const charProfileName = document.getElementById('char-profile-name');
  const charBioView = document.getElementById('char-bio-view');
  const charBehaviorView = document.getElementById('char-behavior-view');
  const charStyleView = document.getElementById('char-style-view');

  const chatLog = document.getElementById('chat-log');
  const chatEmpty = document.getElementById('chat-empty');
  const chatForm = document.getElementById('chat-form');
  const chatInput = document.getElementById('chat-input');
  const chatSendBtn = document.getElementById('chat-send-btn');
  const chatStopBtn = document.getElementById('chat-stop-btn');
  const clearChatBtn = document.getElementById('clear-chat-btn');
  const chatError = document.getElementById('chat-error');
  const chatTemp = document.getElementById('chat-temp');
  const chatTokens = document.getElementById('chat-tokens');
  const chatSystem = document.getElementById('chat-system');

  const imgModel = document.getElementById('img-model');
  const imgForm = document.getElementById('img-form');
  const imgPrompt = document.getElementById('img-prompt');
  const imgNeg = document.getElementById('img-neg');
  const imgSize = document.getElementById('img-size');
  const imgSteps = document.getElementById('img-steps');
  const imgCfg = document.getElementById('img-cfg');
  const imgSeed = document.getElementById('img-seed');
  const imgGenBtn = document.getElementById('img-gen-btn');
  const imgProgressWrap = document.getElementById('img-progress-wrap');
  const imgProgress = document.getElementById('img-progress');
  const imgProgressText = document.getElementById('img-progress-text');
  const imgError = document.getElementById('img-error');
  const imgResult = document.getElementById('img-result');
  const imgPreview = document.getElementById('img-preview');
  const imgInfo = document.getElementById('img-info');
  const imgDownload = document.getElementById('img-download');

  let currentMode = 'none';
  let history = [];
  let chatAbort = null;
  let statusTimer = null;
  let metaCache = { chat_models: [], characters: [], img_models: [] };

  function applyView(mode) {
    currentMode = mode;
    const isChat = mode === 'chat';
    const isImage = mode === 'image';

    chooser.hidden = isChat || isImage;
    panelChat.hidden = !isChat;
    panelImage.hidden = !isImage;

    tabChat.setAttribute('aria-selected', String(isChat));
    tabImage.setAttribute('aria-selected', String(isImage));
    tabChat.tabIndex = isImage ? -1 : 0;
    tabImage.tabIndex = isImage ? 0 : -1;
  }

  function renderStatus(data) {
    statusDot.dataset.state = data.state;

    if (data.active_mode === 'chat') {
      statusLabel.textContent = data.chat_running
        ? `BG: Chat only (${data.chat_vram_mb} MB VRAM)`
        : 'BG: Chat (starting...)';
    } else if (data.active_mode === 'image') {
      statusLabel.textContent = data.forge_running && data.state === 'ready'
        ? 'BG: Image Gen only (Forge ready)'
        : 'BG: Image Gen (starting Forge...)';
    } else {
      statusLabel.textContent = 'BG: Idle (0 models running)';
    }
    statusDetail.textContent = data.detail || '';

    if (data.active_mode === 'image' && data.state === 'starting') {
      imgGenBtn.disabled = true;
      imgGenBtn.textContent = 'Starting Forge...';
    } else if (imgProgressWrap.hidden) {
      imgGenBtn.disabled = false;
      imgGenBtn.textContent = 'Generate Image';
    }
  }

  async function pollStatusOnce() {
    try {
      const res = await fetch('/api/status');
      if (!res.ok) return;
      const data = await res.json();
      if (data.active_mode !== currentMode) {
        applyView(data.active_mode);
      }
      renderStatus(data);
      if (data.state === 'starting') {
        scheduleStatusPoll(1000);
      }
    } catch {
      // Ignore transient poll errors
    }
  }

  function scheduleStatusPoll(delayMs) {
    if (statusTimer) clearTimeout(statusTimer);
    statusTimer = setTimeout(pollStatusOnce, delayMs);
  }

  async function activateMode(mode) {
    applyView(mode);
    if (mode === 'chat') {
      chatInput.focus();
    } else if (mode === 'image') {
      imgPrompt.focus();
    }

    try {
      const res = await fetch('/api/mode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mode,
          model_id: mode === 'chat' ? chatModel.value : undefined,
        }),
      });
      const data = await res.json();
      renderStatus(data);
      if (data.state === 'starting') {
        scheduleStatusPoll(900);
      }
    } catch {
      statusDot.dataset.state = 'error';
      statusDetail.textContent = 'Could not reach app server.';
    }
  }

  function updateCharacterPreview() {
    const selectedId = chatCharacter.value;
    const ch = metaCache.characters.find((c) => c.id === selectedId);
    if (!ch) {
      charProfileName.textContent = 'Default';
      charBioView.textContent = '(Empty — using model default)';
      charBehaviorView.textContent = '(Empty — using model default)';
      charStyleView.textContent = '(Empty — using model default)';
      return;
    }
    charProfileName.textContent = ch.name;
    charBioView.textContent = ch.bio || '(Empty — edit bio.txt to customize)';
    charBehaviorView.textContent = ch.behavior || '(Empty — edit behavior.txt to customize)';
    charStyleView.textContent = ch.talk_style || '(Empty — edit talk_style.txt to customize)';
  }

  function applyImageModelDefaults() {
    const m = metaCache.img_models.find((x) => x.id === imgModel.value);
    if (!m || !m.defaults) return;
    const d = m.defaults;
    if (d.negative_prompt !== undefined && !imgNeg.value) {
      imgNeg.value = d.negative_prompt;
    }
    if (d.steps !== undefined) imgSteps.value = d.steps;
    if (d.cfg_scale !== undefined) imgCfg.value = d.cfg_scale;
  }

  async function loadMeta() {
    try {
      const res = await fetch('/api/meta');
      if (!res.ok) return;
      metaCache = await res.json();

      chatModel.replaceChildren();
      for (const m of metaCache.chat_models) {
        const opt = document.createElement('option');
        opt.value = m.id;
        opt.textContent = m.name;
        chatModel.appendChild(opt);
      }

      chatCharacter.replaceChildren();
      const defaultOpt = document.createElement('option');
      defaultOpt.value = '';
      defaultOpt.textContent = 'Default (No Character Override)';
      chatCharacter.appendChild(defaultOpt);
      for (const ch of metaCache.characters) {
        const opt = document.createElement('option');
        opt.value = ch.id;
        opt.textContent = ch.has_content ? ch.name : `${ch.name} (Empty)`;
        chatCharacter.appendChild(opt);
      }
      updateCharacterPreview();

      imgModel.replaceChildren();
      for (const m of metaCache.img_models) {
        const opt = document.createElement('option');
        opt.value = m.id;
        opt.textContent = m.name;
        imgModel.appendChild(opt);
      }
      applyImageModelDefaults();
    } catch {
      // Non-fatal metadata load failure
    }
  }

  chatCharacter.addEventListener('change', updateCharacterPreview);
  imgModel.addEventListener('change', applyImageModelDefaults);

  document.getElementById('pick-chat').addEventListener('click', () => activateMode('chat'));
  document.getElementById('pick-image').addEventListener('click', () => activateMode('image'));
  tabChat.addEventListener('click', () => activateMode('chat'));
  tabImage.addEventListener('click', () => activateMode('image'));
  stopAllBtn.addEventListener('click', () => activateMode('none'));

  tabs.forEach((tab, idx) => {
    tab.addEventListener('keydown', (e) => {
      let nextIdx = null;
      if (e.key === 'ArrowRight') nextIdx = (idx + 1) % tabs.length;
      else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + tabs.length) % tabs.length;
      else if (e.key === 'Home') nextIdx = 0;
      else if (e.key === 'End') nextIdx = tabs.length - 1;
      if (nextIdx !== null) {
        e.preventDefault();
        tabs.forEach((t, i) => { t.tabIndex = i === nextIdx ? 0 : -1; });
        tabs[nextIdx].focus();
      }
    });
  });

  // Safe DOM-only roleplay formatter (*italic* -> <em>) without innerHTML
  function renderRoleplayText(container, rawText) {
    container.replaceChildren();
    const paragraphs = rawText.split(/\n{2,}/);
    for (const para of paragraphs) {
      const trimmed = para.trim();
      if (!trimmed) continue;
      const p = document.createElement('p');
      const parts = trimmed.split(/(\*[^*\n]+\*)/g);
      for (const part of parts) {
        if (part.length > 2 && part.startsWith('*') && part.endsWith('*')) {
          const em = document.createElement('em');
          em.textContent = part.slice(1, -1);
          p.appendChild(em);
        } else {
          p.appendChild(document.createTextNode(part));
        }
      }
      container.appendChild(p);
    }
  }

  function appendMessage(role, initialText) {
    chatEmpty.hidden = true;
    const wrap = document.createElement('article');
    wrap.className = `msg ${role}`;

    const label = document.createElement('div');
    label.className = 'msg-role';
    label.textContent = role === 'user' ? 'You' : 'Chat AI';

    const body = document.createElement('div');
    body.className = 'msg-body';
    renderRoleplayText(body, initialText);

    wrap.append(label, body);
    chatLog.appendChild(wrap);
    chatLog.scrollTop = chatLog.scrollHeight;
    return body;
  }

  chatInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      if (event.isComposing || event.keyCode === 229) {
        return;
      }
      chatForm.requestSubmit();
    }
  });

  chatInput.addEventListener('input', () => {
    chatError.hidden = true;
    chatInput.removeAttribute('aria-invalid');
  });

  clearChatBtn.addEventListener('click', () => {
    if (chatAbort) chatAbort.abort();
    history = [];
    chatLog.replaceChildren(chatEmpty);
    chatEmpty.hidden = false;
    chatError.hidden = true;
    chatInput.focus();
  });

  chatStopBtn.addEventListener('click', () => {
    if (chatAbort) chatAbort.abort();
  });

  chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const text = chatInput.value.trim();
    if (!text) {
      chatError.textContent = 'Please enter a message before sending.';
      chatError.hidden = false;
      chatInput.setAttribute('aria-invalid', 'true');
      chatInput.focus();
      return;
    }

    chatError.hidden = true;
    chatInput.value = '';
    appendMessage('user', text);
    history.push({ role: 'user', content: text });

    const assistantBody = appendMessage('assistant', 'Thinking...');
    let replyText = '';

    chatSendBtn.disabled = true;
    chatStopBtn.hidden = false;
    chatAbort = new AbortController();

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: chatAbort.signal,
        body: JSON.stringify({
          messages: history,
          model_id: chatModel.value || undefined,
          character_id: chatCharacter.value || undefined,
          system_prompt: chatSystem.value.trim(),
          temperature: Number(chatTemp.value || 0.78),
          num_predict: Number(chatTokens.value || 400),
        }),
      });

      if (!res.ok || !res.body) {
        const errJson = await res.json().catch(() => ({}));
        throw new Error(errJson.error || `HTTP ${res.status}`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';
        for (const line of lines) {
          if (!line.trim()) continue;
          const chunk = JSON.parse(line);
          if (chunk.error) throw new Error(chunk.error);
          if (chunk.token) {
            replyText += chunk.token;
            renderRoleplayText(assistantBody, replyText);
            chatLog.scrollTop = chatLog.scrollHeight;
          }
        }
      }

      if (replyText.trim()) {
        history.push({ role: 'assistant', content: replyText.trim() });
      } else {
        renderRoleplayText(assistantBody, '[No text returned]');
        history.pop();
      }
      pollStatusOnce();
    } catch (err) {
      if (err.name === 'AbortError') {
        if (replyText.trim()) {
          history.push({ role: 'assistant', content: replyText.trim() });
        } else {
          history.pop();
        }
      } else {
        history.pop();
        assistantBody.parentElement.remove();
        chatError.textContent = `Chat error: ${err.message}`;
        chatError.hidden = false;
      }
    } finally {
      chatAbort = null;
      chatSendBtn.disabled = false;
      chatStopBtn.hidden = true;
      chatInput.focus();
    }
  });

  imgPrompt.addEventListener('input', () => {
    imgError.hidden = true;
    imgPrompt.removeAttribute('aria-invalid');
  });

  imgForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const prompt = imgPrompt.value.trim();
    if (!prompt) {
      imgError.textContent = 'Please enter an image prompt.';
      imgError.hidden = false;
      imgPrompt.setAttribute('aria-invalid', 'true');
      imgPrompt.focus();
      return;
    }

    const [width, height] = imgSize.value.split('x').map(Number);
    imgError.hidden = true;
    imgGenBtn.disabled = true;
    imgGenBtn.textContent = 'Generating...';
    imgProgressWrap.hidden = false;
    imgProgress.value = 0;
    imgProgressText.textContent = '0%';

    const progTimer = setInterval(async () => {
      try {
        const pr = await fetch('/api/image/progress');
        if (!pr.ok) return;
        const pd = await pr.json();
        const pct = Math.max(0, Math.min(100, Math.round((pd.progress || 0) * 100)));
        imgProgress.value = pct;
        imgProgressText.textContent = `${pct}%`;
      } catch {}
    }, 700);

    try {
      const res = await fetch('/api/image/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt,
          model_id: imgModel.value || undefined,
          negative_prompt: imgNeg.value.trim(),
          width,
          height,
          steps: Number(imgSteps.value || 25),
          cfg_scale: Number(imgCfg.value || 6.5),
          seed: imgSeed.value.trim() === '' ? -1 : Number(imgSeed.value),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.error || `HTTP ${res.status}`);
      }
      imgProgress.value = 100;
      imgProgressText.textContent = '100%';
      imgPreview.src = data.image_url;
      imgPreview.alt = `Generated image for: ${prompt.slice(0, 120)}`;
      imgDownload.href = data.image_url;
      imgDownload.download = data.filename;
      imgInfo.textContent = `Done in ${data.elapsed}s • Seed: ${data.seed} • ${width}x${height}`;
      imgResult.hidden = false;
    } catch (err) {
      imgError.textContent = `Generation failed: ${err.message}`;
      imgError.hidden = false;
    } finally {
      clearInterval(progTimer);
      imgProgressWrap.hidden = true;
      imgGenBtn.disabled = false;
      imgGenBtn.textContent = 'Generate Image';
      pollStatusOnce();
    }
  });

  loadMeta();
  pollStatusOnce();
})();
