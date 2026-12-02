(() => {
  const siteHeader = document.getElementById('site-header');
  const headerInner = document.getElementById('header-inner');
  const siteMenu = document.getElementById('site-menu');
  const menuButton = document.getElementById('menu-button');

  const navChat = document.getElementById('nav-chat');
  const navImage = document.getElementById('nav-image');
  const navCreateChar = document.getElementById('nav-create-char');
  const navSettings = document.getElementById('nav-settings');

  const chooser = document.getElementById('mode-chooser');
  const panelChat = document.getElementById('panel-chat');
  const panelImage = document.getElementById('panel-image');

  const statusDot = document.getElementById('status-dot');
  const statusText = document.getElementById('status-text');

  const chatCharacter = document.getElementById('chat-character');
  const editCharBtn = document.getElementById('edit-char-btn');
  const quickNewCharBtn = document.getElementById('quick-new-char-btn');
  const clearChatBtn = document.getElementById('clear-chat-btn');

  const chatLog = document.getElementById('chat-log');
  const chatEmpty = document.getElementById('chat-empty');
  const chatForm = document.getElementById('chat-form');
  const chatInput = document.getElementById('chat-input');
  const chatSendBtn = document.getElementById('chat-send-btn');
  const chatStopBtn = document.getElementById('chat-stop-btn');
  const chatError = document.getElementById('chat-error');

  const chatActionsBar = document.getElementById('chat-actions');
  const resendBtn = document.getElementById('resend-btn');
  const continueBtn = document.getElementById('continue-btn');
  const suggestBtn = document.getElementById('suggest-btn');
  const editLastBtn = document.getElementById('edit-last-btn');
  const undoBtn = document.getElementById('undo-btn');
  const suggestBar = document.getElementById('suggest-bar');
  const suggestList = document.getElementById('suggest-list');
  const suggestClose = document.getElementById('suggest-close');

  const chatStage = document.getElementById('chat-stage');
  const moodHearts = document.getElementById('mood-hearts');
  const moodBadge = document.getElementById('mood-badge');
  const moodLabel = document.getElementById('mood-label');
  const fxToggleBtn = document.getElementById('fx-toggle-btn');

  const meterKnown = document.getElementById('meter-known');
  const valKnown = document.getElementById('val-known');
  const meterFriendship = document.getElementById('meter-friendship');
  const valFriendship = document.getElementById('val-friendship');
  const meterRelationship = document.getElementById('meter-relationship');
  const valRelationship = document.getElementById('val-relationship');
  const meterDesire = document.getElementById('meter-desire');
  const valDesire = document.getElementById('val-desire');

  const sceneImgOffer = document.getElementById('scene-img-offer');
  const createSceneImgBtn = document.getElementById('create-scene-img-btn');
  const dismissSceneImgBtn = document.getElementById('dismiss-scene-img-btn');

  async function parseJsonSafe(res) {
    const text = await res.text();
    try {
      return JSON.parse(text);
    } catch {
      throw new Error(`HTTP ${res.status} (please restart app.py if you just updated)`);
    }
  }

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
  const imgPlaceholder = document.getElementById('img-placeholder');
  const imgResult = document.getElementById('img-result');
  const imgPreview = document.getElementById('img-preview');
  const imgInfo = document.getElementById('img-info');
  const imgDownload = document.getElementById('img-download');

  // Settings Modal controls (including model selectors)
  const settingsDialog = document.getElementById('settings-dialog');
  const settingsClose = document.getElementById('settings-close');
  const settingsDone = document.getElementById('settings-done');
  const chatModel = document.getElementById('chat-model');
  const imgModel = document.getElementById('img-model');
  const chatTemp = document.getElementById('chat-temp');
  const chatTokens = document.getElementById('chat-tokens');
  const chatSystem = document.getElementById('chat-system');

  // Create / Edit Character Modal controls
  const charDialog = document.getElementById('char-dialog');
  const charDialogTitle = document.getElementById('char-dialog-title');
  const charClose = document.getElementById('char-close');
  const charCancelBtn = document.getElementById('char-cancel-btn');
  const charDeleteBtn = document.getElementById('char-delete-btn');
  const charSaveBtn = document.getElementById('char-save-btn');
  const charForm = document.getElementById('char-form');
  const charFormError = document.getElementById('char-form-error');
  const charNameInput = document.getElementById('char-name-input');
  const charBioInput = document.getElementById('char-bio-input');
  const charBehaviorInput = document.getElementById('char-behavior-input');
  const charRelationshipInput = document.getElementById('char-relationship-input');
  const charStyleInput = document.getElementById('char-style-input');

  let currentMode = 'none';
  let history = [];
  let chatAbort = null;
  let statusTimer = null;
  let editingCharId = null;
  let metaCache = { chat_models: [], characters: [], img_models: [] };

  let meters = { known: 5, friendship: 5, relationship: 0, desire: 0, mood: 'neutral' };
  let meterSnapshots = [{ len: 0, state: { ...meters } }];
  let fxPaused = false;
  let inlineImgBusy = false;

  const randomOfferGap = () => 5 + Math.floor(Math.random() * 4); // random 5..8 messages
  let nextImageOfferAt = randomOfferGap();

  function populateAmbientHearts() {
    if (!moodHearts) return;
    moodHearts.replaceChildren();
    const specs = [
      { left: '8%', size: 15, dur: '10.5s', delay: '-2s', drift: '14px' },
      { left: '16%', size: 22, dur: '13.2s', delay: '-7s', drift: '-16px' },
      { left: '25%', size: 14, dur: '9.8s', delay: '-4s', drift: '10px' },
      { left: '34%', size: 19, dur: '12.4s', delay: '-9s', drift: '-12px' },
      { left: '43%', size: 16, dur: '11.0s', delay: '-1s', drift: '18px' },
      { left: '52%', size: 24, dur: '14.0s', delay: '-5s', drift: '-14px' },
      { left: '61%', size: 14, dur: '10.2s', delay: '-8s', drift: '12px' },
      { left: '70%', size: 20, dur: '12.8s', delay: '-3s', drift: '-18px' },
      { left: '79%', size: 15, dur: '9.6s', delay: '-6s', drift: '15px' },
      { left: '88%', size: 21, dur: '13.5s', delay: '-10s', drift: '-10px' },
    ];
    const svgNS = 'http://www.w3.org/2000/svg';
    for (const sp of specs) {
      const holder = document.createElement('span');
      holder.className = 'mood-heart';
      holder.style.left = sp.left;
      holder.style.setProperty('--size', `${sp.size}px`);
      holder.style.setProperty('--dur', sp.dur);
      holder.style.setProperty('--delay', sp.delay);
      holder.style.setProperty('--drift', sp.drift);

      const svg = document.createElementNS(svgNS, 'svg');
      svg.setAttribute('viewBox', '0 0 24 24');
      svg.setAttribute('fill', 'currentColor');
      const path = document.createElementNS(svgNS, 'path');
      path.setAttribute(
        'd',
        'M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z'
      );
      svg.appendChild(path);
      holder.appendChild(svg);
      moodHearts.appendChild(holder);
    }
  }
  populateAmbientHearts();

  function renderMetersAndMood(state) {
    meters = {
      known: Math.max(0, Math.min(100, Number(state.known ?? 5))),
      friendship: Math.max(0, Math.min(100, Number(state.friendship ?? 5))),
      relationship: Math.max(0, Math.min(100, Number(state.relationship ?? 0))),
      desire: Math.max(0, Math.min(100, Number(state.desire ?? 0))),
      mood: String(state.mood || 'neutral').toLowerCase(),
    };

    meterKnown.value = meters.known;
    valKnown.textContent = `${meters.known}%`;
    meterFriendship.value = meters.friendship;
    valFriendship.textContent = `${meters.friendship}%`;
    meterRelationship.value = meters.relationship;
    valRelationship.textContent = `${meters.relationship}%`;
    meterDesire.value = meters.desire;
    valDesire.textContent = `${meters.desire}%`;

    const prettyMood = meters.mood.charAt(0).toUpperCase() + meters.mood.slice(1);
    moodBadge.dataset.mood = meters.mood;
    moodLabel.textContent = `Mood: ${prettyMood}`;
    chatStage.dataset.mood = meters.mood;
  }

  function getInitialMetersForChar() {
    const ch = metaCache.characters.find((c) => c.id === chatCharacter.value);
    if (ch && ch.initial_meters) {
      return { ...ch.initial_meters };
    }
    return { known: 5, friendship: 5, relationship: 0, desire: 0, mood: 'neutral' };
  }

  function resetMetersForChat() {
    const init = getInitialMetersForChar();
    renderMetersAndMood(init);
    meterSnapshots = [{ len: 0, state: { ...init } }];
    sceneImgOffer.hidden = true;
    nextImageOfferAt = randomOfferGap();
  }

  function saveMeterSnapshot(len) {
    meterSnapshots = meterSnapshots.filter((s) => s.len < len);
    meterSnapshots.push({ len, state: { ...meters } });
  }

  function rollbackMetersToLen(len) {
    meterSnapshots = meterSnapshots.filter((s) => s.len <= len);
    const latest = meterSnapshots.at(-1);
    renderMetersAndMood(latest ? latest.state : getInitialMetersForChar());
    if (len < nextImageOfferAt) {
      sceneImgOffer.hidden = true;
    }
  }

  function maybeOfferSceneImage() {
    if (
      !inlineImgBusy &&
      chatAbort === null &&
      history.length >= nextImageOfferAt &&
      history.length > 0
    ) {
      sceneImgOffer.hidden = false;
    }
  }

  fxToggleBtn.addEventListener('click', () => {
    fxPaused = !fxPaused;
    chatStage.dataset.fx = fxPaused ? 'paused' : 'on';
    fxToggleBtn.setAttribute('aria-pressed', String(fxPaused));
    fxToggleBtn.querySelector('span').textContent = fxPaused ? 'FX Off' : 'FX On';
  });

  // Responsive navbar (wide inline bar vs mobile hamburger popover)
  const supportsPopover = Object.hasOwn(HTMLElement.prototype, 'popover');
  let lastCollapsedWidth = 0;

  function syncHeaderLayout() {
    const wasOpen = supportsPopover && siteMenu.matches(':popover-open');
    const isCurrentlyWide = siteHeader.classList.contains('is-wide');
    if (!isCurrentlyWide && headerInner.clientWidth <= lastCollapsedWidth) {
      return;
    }

    siteHeader.classList.add('is-measuring');
    siteHeader.classList.add('is-wide');
    siteMenu.removeAttribute('popover');

    const fitsInline = headerInner.scrollWidth <= headerInner.clientWidth;
    if (fitsInline) {
      menuButton.setAttribute('aria-expanded', 'false');
    } else {
      siteHeader.classList.remove('is-wide');
      lastCollapsedWidth = headerInner.clientWidth;
      siteMenu.setAttribute('popover', 'auto');
      if (wasOpen && supportsPopover) {
        try { siteMenu.showPopover(); } catch {}
      }
    }

    requestAnimationFrame(() => {
      siteHeader.classList.remove('is-measuring');
    });
  }

  function closeMobileMenu() {
    if (supportsPopover && siteMenu.matches(':popover-open')) {
      try { siteMenu.hidePopover(); } catch {}
    } else if (!supportsPopover) {
      siteMenu.classList.remove(':popover-open');
    }
    menuButton.setAttribute('aria-expanded', 'false');
  }

  if (supportsPopover) {
    siteMenu.addEventListener('toggle', (e) => {
      menuButton.setAttribute('aria-expanded', String(e.newState === 'open'));
    });
  } else {
    menuButton.addEventListener('click', () => {
      const open = siteMenu.classList.toggle(':popover-open');
      menuButton.setAttribute('aria-expanded', String(open));
    });
  }

  if ('ResizeObserver' in window) {
    let resizeRaf = 0;
    const ro = new ResizeObserver(() => {
      cancelAnimationFrame(resizeRaf);
      resizeRaf = requestAnimationFrame(syncHeaderLayout);
    });
    ro.observe(siteHeader);
    ro.observe(siteMenu);
  }
  window.addEventListener('load', syncHeaderLayout);
  syncHeaderLayout();

  // Light-dismiss fallback for browsers lacking <dialog closedby="any">
  if (!('closedBy' in HTMLDialogElement.prototype)) {
    const outside = (e, dialog) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    for (const dialog of document.querySelectorAll('dialog[closedby="any"]')) {
      let pressedOutside = false;
      dialog.addEventListener('pointerdown', (e) => { pressedOutside = outside(e, dialog); });
      dialog.addEventListener('pointerup', (e) => {
        if (pressedOutside && outside(e, dialog)) dialog.close();
      });
    }
  }

  for (const dialog of [settingsDialog, charDialog]) {
    dialog.addEventListener('close', () => { dialog.returnValue = ''; });
  }

  // View & Engine Mode Switching
  function applyView(mode) {
    currentMode = mode;
    const isChat = mode === 'chat';
    const isImage = mode === 'image';

    chooser.hidden = isChat || isImage;
    panelChat.hidden = !isChat;
    panelImage.hidden = !isImage;

    if (isChat) {
      navChat.setAttribute('aria-current', 'page');
      navImage.removeAttribute('aria-current');
    } else if (isImage) {
      navImage.setAttribute('aria-current', 'page');
      navChat.removeAttribute('aria-current');
    } else {
      navChat.removeAttribute('aria-current');
      navImage.removeAttribute('aria-current');
    }
  }

  function renderStatus(data) {
    statusDot.dataset.state = data.state;

    if (data.active_mode === 'chat') {
      statusText.textContent = data.chat_running
        ? `Chat (${data.chat_vram_mb} MB)`
        : 'Starting Chat...';
    } else if (data.active_mode === 'image') {
      statusText.textContent = data.forge_running && data.state === 'ready'
        ? 'Image Gen Ready'
        : 'Starting Forge...';
    } else {
      statusText.textContent = 'Idle';
    }
    statusDot.parentElement.title = data.detail || '';

    if (data.active_mode === 'image' && data.state === 'starting') {
      imgGenBtn.disabled = true;
      imgGenBtn.querySelector('span').textContent = 'Starting Forge...';
    } else if (imgProgressWrap.hidden) {
      imgGenBtn.disabled = false;
      imgGenBtn.querySelector('span').textContent = 'Generate Image';
    }
  }

  async function pollStatusOnce() {
    try {
      const res = await fetch('/api/status');
      if (!res.ok) return;
      const data = await res.json();
      if (currentMode === 'none' && data.active_mode !== 'none') {
        applyView(data.active_mode);
      }
      renderStatus(data);
      if (data.state === 'starting') {
        scheduleStatusPoll(1000);
      }
    } catch {}
  }

  function scheduleStatusPoll(delayMs) {
    if (statusTimer) clearTimeout(statusTimer);
    statusTimer = setTimeout(pollStatusOnce, delayMs);
  }

  async function activateMode(mode) {
    closeMobileMenu();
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
      statusText.textContent = 'Offline';
    }
  }

  function syncCharacterButtons() {
    const ch = metaCache.characters.find((c) => c.id === chatCharacter.value);
    editCharBtn.disabled = !ch;
  }

  function populateMetaSelects(selectedCharId = null) {
    const prevModel = chatModel.value;
    chatModel.replaceChildren();
    for (const m of metaCache.chat_models) {
      const opt = document.createElement('option');
      opt.value = m.id;
      opt.textContent = m.name;
      chatModel.appendChild(opt);
    }
    if (prevModel && [...chatModel.options].some((o) => o.value === prevModel)) {
      chatModel.value = prevModel;
    }

    const prevChar = selectedCharId !== null ? selectedCharId : chatCharacter.value;
    chatCharacter.replaceChildren();
    const defaultOpt = document.createElement('option');
    defaultOpt.value = '';
    defaultOpt.textContent = 'Default Narrator';
    chatCharacter.appendChild(defaultOpt);

    for (const ch of metaCache.characters) {
      const opt = document.createElement('option');
      opt.value = ch.id;
      opt.textContent = ch.has_content ? ch.name : `${ch.name} (Empty)`;
      chatCharacter.appendChild(opt);
    }
    if (prevChar && [...chatCharacter.options].some((o) => o.value === prevChar)) {
      chatCharacter.value = prevChar;
    }
    syncCharacterButtons();

    const prevImgModel = imgModel.value;
    imgModel.replaceChildren();
    for (const m of metaCache.img_models) {
      const opt = document.createElement('option');
      opt.value = m.id;
      opt.textContent = m.name;
      imgModel.appendChild(opt);
    }
    if (prevImgModel && [...imgModel.options].some((o) => o.value === prevImgModel)) {
      imgModel.value = prevImgModel;
    }
    applyImageModelDefaults();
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

  async function loadMeta(selectedCharId = null) {
    try {
      const res = await fetch('/api/meta');
      if (!res.ok) return;
      metaCache = await res.json();
      populateMetaSelects(selectedCharId);
    } catch {}
  }

  chatCharacter.addEventListener('change', () => {
    syncCharacterButtons();
    if (history.length === 0) {
      resetMetersForChat();
    }
  });
  imgModel.addEventListener('change', applyImageModelDefaults);

  chatModel.addEventListener('change', () => {
    if (currentMode === 'chat') {
      activateMode('chat');
    }
  });

  document.getElementById('pick-chat').addEventListener('click', () => activateMode('chat'));
  document.getElementById('pick-image').addEventListener('click', () => activateMode('image'));
  navChat.addEventListener('click', () => activateMode('chat'));
  navImage.addEventListener('click', () => activateMode('image'));

  // Settings modal handlers
  navSettings.addEventListener('click', () => {
    closeMobileMenu();
    settingsDialog.showModal();
  });
  settingsClose.addEventListener('click', () => settingsDialog.close());
  settingsDone.addEventListener('click', () => settingsDialog.close());

  // Create / Edit Character modal handlers
  function openCharacterDialog(charToEdit = null) {
    closeMobileMenu();
    charFormError.hidden = true;
    if (charToEdit) {
      editingCharId = charToEdit.id;
      charDialogTitle.textContent = 'Edit Character';
      charNameInput.value = charToEdit.name || '';
      charBioInput.value = charToEdit.bio || '';
      charBehaviorInput.value = charToEdit.behavior || '';
      charRelationshipInput.value = charToEdit.relationship || '';
      charStyleInput.value = charToEdit.talk_style || '';
      charDeleteBtn.hidden = charToEdit.id === 'example_character';
    } else {
      editingCharId = null;
      charDialogTitle.textContent = 'Create Character';
      charNameInput.value = '';
      charBioInput.value = '';
      charBehaviorInput.value = '';
      charRelationshipInput.value = '';
      charStyleInput.value = '';
      charDeleteBtn.hidden = true;
    }
    charDialog.showModal();
  }

  navCreateChar.addEventListener('click', () => openCharacterDialog(null));
  quickNewCharBtn.addEventListener('click', () => openCharacterDialog(null));
  editCharBtn.addEventListener('click', () => {
    const ch = metaCache.characters.find((c) => c.id === chatCharacter.value);
    if (ch) openCharacterDialog(ch);
  });
  charClose.addEventListener('click', () => charDialog.close());
  charCancelBtn.addEventListener('click', () => charDialog.close());

  charForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const name = charNameInput.value.trim();
    if (!name) {
      charFormError.textContent = 'Character name is required.';
      charFormError.hidden = false;
      charNameInput.focus();
      return;
    }

    charFormError.hidden = true;
    charSaveBtn.disabled = true;
    charSaveBtn.textContent = 'Saving...';

    try {
      const res = await fetch('/api/characters', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          char_id: editingCharId,
          name,
          bio: charBioInput.value.trim(),
          behavior: charBehaviorInput.value.trim(),
          relationship: charRelationshipInput.value.trim(),
          talk_style: charStyleInput.value.trim(),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

      metaCache.characters = data.characters;
      populateMetaSelects(data.character.id);
      charDialog.close();
      if (currentMode !== 'chat') {
        activateMode('chat');
      }
    } catch (err) {
      charFormError.textContent = err.message;
      charFormError.hidden = false;
    } finally {
      charSaveBtn.disabled = false;
      charSaveBtn.textContent = 'Save Character';
    }
  });

  charDeleteBtn.addEventListener('click', async () => {
    if (!editingCharId) return;
    charDeleteBtn.disabled = true;
    try {
      const res = await fetch(`/api/characters/${encodeURIComponent(editingCharId)}`, {
        method: 'DELETE',
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      metaCache.characters = data.characters;
      populateMetaSelects('');
      charDialog.close();
    } catch (err) {
      charFormError.textContent = err.message;
      charFormError.hidden = false;
    } finally {
      charDeleteBtn.disabled = false;
    }
  });

  // Safe DOM-only roleplay formatter without innerHTML
  const EXPRESSION_RE = /\b(smile|smil|grin|blush|frown|laugh|chuckl|giggl|cry|cri|tear|sob|sigh|gasp|wink|smirk|glar|star|shiver|trembl|whisper|murmur|shout|yell|scream|nervous|shy|angry|anger|happy|sad|scared|shock|surpris|worr|excit|eye|face|cheek|lip|heart|breath|blink|nod|tilt|pout|flush|muskura|hansi|aankh|chehr|dar|gussa|sharm)/i;

  function makeSpan(tag, className, text) {
    const el = document.createElement(tag);
    el.className = className;
    el.textContent = text;
    return el;
  }

  function appendFormattedLine(parent, text) {
    const pattern = /(\[[^\]]+\]|\([^)]+\)|(?:[A-Za-z][A-Za-z0-9 _'-]{0,28}:\s*)?"[^"\n]+"|~[^~\n]+~|\*[^*\n]+\*)/g;
    let lastIdx = 0;
    let match;

    while ((match = pattern.exec(text)) !== null) {
      if (match.index > lastIdx) {
        parent.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
      }
      const token = match[0];

      if (token.startsWith('[') && token.endsWith(']')) {
        parent.appendChild(makeSpan('span', 'rp-admin', token));
      } else if (token.startsWith('(') && token.endsWith(')')) {
        parent.appendChild(makeSpan('span', 'rp-paren', token));
      } else if (token.startsWith('~') && token.endsWith('~')) {
        parent.appendChild(makeSpan('em', 'rp-expr', token.slice(1, -1)));
      } else if (token.startsWith('*') && token.endsWith('*')) {
        const inner = token.slice(1, -1);
        const cls = EXPRESSION_RE.test(inner) ? 'rp-expr' : 'rp-work';
        parent.appendChild(makeSpan('em', cls, inner));
      } else {
        const qIdx = token.indexOf('"');
        if (qIdx > 0) {
          parent.appendChild(makeSpan('span', 'rp-speaker', token.slice(0, qIdx)));
          parent.appendChild(makeSpan('span', 'rp-talk', token.slice(qIdx)));
        } else {
          parent.appendChild(makeSpan('span', 'rp-talk', token));
        }
      }
      lastIdx = pattern.lastIndex;
    }

    if (lastIdx < text.length) {
      parent.appendChild(document.createTextNode(text.slice(lastIdx)));
    }
  }

  function renderRoleplayText(container, rawText) {
    container.replaceChildren();
    const paragraphs = rawText.split(/\n{2,}/);
    for (const para of paragraphs) {
      const trimmed = para.trim();
      if (!trimmed) continue;
      const p = document.createElement('p');
      appendFormattedLine(p, trimmed);
      container.appendChild(p);
    }
  }

  const SCENARIOS = {
    night_walk:
      '*It is 11:30 PM on a quiet street. You are walking alone when you suddenly spot a girl standing under a flickering streetlight across the road—her face looks strangely familiar.*',
    rain_cafe:
      '*Heavy monsoon rain taps against the glass of a quiet café past midnight. The door chimes softly as someone shakes out an umbrella and pauses near your table.*',
    last_station:
      '*The last train leaves the station, leaving the platform almost empty under cold lights. A few steps away, someone holding a ticket freezes as your eyes meet.*',
  };

  function syncToolbarState() {
    const busy = chatAbort !== null;
    const hasUserMsg = history.some((m) => m.role === 'user');
    resendBtn.setAttribute('aria-disabled', String(busy || !hasUserMsg));
    continueBtn.setAttribute('aria-disabled', String(busy || history.length === 0));
    suggestBtn.setAttribute('aria-disabled', String(busy));
    editLastBtn.setAttribute('aria-disabled', String(busy || !hasUserMsg));
    undoBtn.setAttribute('aria-disabled', String(busy || history.length === 0));
  }

  function hideSuggestions() {
    suggestBar.hidden = true;
    suggestList.replaceChildren();
  }

  function startScenario(key) {
    const sceneText = SCENARIOS[key];
    if (!sceneText) return;
    hideSuggestions();
    resetMetersForChat();
    history = [{ role: 'assistant', content: sceneText }];
    saveMeterSnapshot(history.length);
    chatLog.replaceChildren();
    appendMessage('assistant', sceneText);
    syncToolbarState();
    chatInput.focus();
  }

  for (const card of document.querySelectorAll('.scenario-card')) {
    card.addEventListener('click', () => startScenario(card.dataset.scenario));
  }

  // Toolbar roving-tabindex fallback when native focusgroup is unavailable
  if (!('focusGroup' in HTMLElement.prototype)) {
    const toolbarItems = [...chatActionsBar.querySelectorAll('button')];
    toolbarItems.forEach((b, i) => { b.tabIndex = i === 0 ? 0 : -1; });
    chatActionsBar.addEventListener('focusin', ({ target }) => {
      if (toolbarItems.includes(target)) {
        toolbarItems.forEach((b) => { b.tabIndex = b === target ? 0 : -1; });
      }
    });
    chatActionsBar.addEventListener('keydown', (e) => {
      const rtl = getComputedStyle(chatActionsBar).direction === 'rtl';
      const idx = toolbarItems.indexOf(document.activeElement);
      if (idx === -1) return;
      let nextIdx = null;
      if (e.key === (rtl ? 'ArrowLeft' : 'ArrowRight')) nextIdx = (idx + 1) % toolbarItems.length;
      else if (e.key === (rtl ? 'ArrowRight' : 'ArrowLeft')) nextIdx = (idx - 1 + toolbarItems.length) % toolbarItems.length;
      else if (e.key === 'Home') nextIdx = 0;
      else if (e.key === 'End') nextIdx = toolbarItems.length - 1;
      if (nextIdx !== null) {
        e.preventDefault();
        toolbarItems[nextIdx].focus();
      }
    });
  }

  // Keep latest message visible when mobile soft keyboard resizes viewport
  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', () => {
      if (document.activeElement === chatInput && !panelChat.hidden) {
        chatLog.scrollTop = chatLog.scrollHeight;
      }
    });
  }

  function createTypingIndicator() {
    const wrap = document.createElement('div');
    wrap.className = 'typing-dots';
    wrap.setAttribute('aria-label', 'Generating response');
    for (let i = 0; i < 3; i++) {
      wrap.appendChild(document.createElement('span'));
    }
    return wrap;
  }

  function appendMessage(role, initialText, isLoading = false) {
    chatEmpty.hidden = true;
    const wrap = document.createElement('article');
    wrap.className = `msg ${role}`;

    const label = document.createElement('div');
    label.className = 'msg-role';
    if (role === 'user') {
      label.textContent = 'You';
    } else {
      const selected = metaCache.characters.find((c) => c.id === chatCharacter.value);
      label.textContent = selected ? selected.name : 'Chat AI';
    }

    const body = document.createElement('div');
    body.className = 'msg-body';
    if (isLoading) {
      body.appendChild(createTypingIndicator());
    } else {
      renderRoleplayText(body, initialText);
    }

    wrap.append(label, body);
    chatLog.appendChild(wrap);
    chatLog.scrollTop = chatLog.scrollHeight;
    return body;
  }

  chatInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      if (event.isComposing || event.keyCode === 229) return;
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
    hideSuggestions();
    resetMetersForChat();
    chatLog.replaceChildren(chatEmpty);
    chatEmpty.hidden = false;
    chatError.hidden = true;
    syncToolbarState();
    chatInput.focus();
  });

  chatStopBtn.addEventListener('click', () => {
    if (chatAbort) chatAbort.abort();
  });

  async function refreshMoodAfterTurn(turnLen) {
    try {
      const res = await fetch('/api/chat/mood', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: history,
          character_id: chatCharacter.value || undefined,
          model_id: chatModel.value || undefined,
          meters,
        }),
      });
      if (!res.ok) return;
      const updated = await parseJsonSafe(res);
      if (history.length < turnLen) return;
      renderMetersAndMood(updated);
      saveMeterSnapshot(turnLen);
    } catch {}
  }

  async function generateSceneImageFromChat() {
    if (inlineImgBusy || history.length === 0) return;
    inlineImgBusy = true;
    sceneImgOffer.hidden = true;
    nextImageOfferAt = history.length + randomOfferGap();
    chatError.hidden = true;

    const card = document.createElement('article');
    card.className = 'msg assistant scene-img-msg scene-card-msg';
    const roleLabel = document.createElement('div');
    roleLabel.className = 'msg-role';
    roleLabel.textContent = 'Scene Image';

    const statusLine = document.createElement('div');
    statusLine.className = 'hint';
    statusLine.textContent = 'Drafting detailed scene prompt...';

    const prog = document.createElement('progress');
    prog.max = 100;
    prog.value = 0;

    card.append(roleLabel, statusLine, prog);
    chatEmpty.hidden = true;
    chatLog.appendChild(card);
    chatLog.scrollTop = chatLog.scrollHeight;

    let progTimer = null;
    try {
      const promptRes = await fetch('/api/chat/scene-prompt', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: history,
          character_id: chatCharacter.value || undefined,
          model_id: chatModel.value || undefined,
          meters,
        }),
      });
      const spec = await parseJsonSafe(promptRes);
      if (!promptRes.ok) throw new Error(spec.error || `HTTP ${promptRes.status}`);

      statusLine.textContent = 'Switching GPU to Forge & rendering high-detail image...';

      progTimer = setInterval(async () => {
        try {
          const pr = await fetch('/api/image/progress');
          if (!pr.ok) return;
          const pd = await pr.json();
          const pct = Math.max(0, Math.min(100, Math.round((pd.progress || 0) * 100)));
          prog.value = pct;
          if (pct > 0) statusLine.textContent = `Rendering detailed scene... ${pct}%`;
        } catch {}
      }, 700);

      const genRes = await fetch('/api/image/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: spec.prompt,
          model_id: imgModel.value || undefined,
          negative_prompt: spec.negative_prompt,
          width: spec.width || 512,
          height: spec.height || 768,
          steps: spec.steps || 30,
          cfg_scale: spec.cfg_scale || 6.5,
          seed: -1,
        }),
      });
      const imgData = await parseJsonSafe(genRes);
      if (!genRes.ok) throw new Error(imgData.error || `HTTP ${genRes.status}`);

      clearInterval(progTimer);
      progTimer = null;
      prog.remove();

      statusLine.textContent = spec.caption || 'Scene captured cleanly';

      const frame = document.createElement('div');
      frame.className = 'scene-img-frame';
      const imgEl = document.createElement('img');
      imgEl.src = imgData.image_url;
      imgEl.width = imgData.width || 512;
      imgEl.height = imgData.height || 768;
      imgEl.alt = spec.caption || 'Generated scenario image';
      frame.appendChild(imgEl);

      const metaRow = document.createElement('div');
      metaRow.className = 'scene-img-meta';
      const infoSpan = document.createElement('span');
      infoSpan.textContent = `${imgData.width}x${imgData.height} • ${imgData.elapsed}s • Seed ${imgData.seed}`;
      const dlLink = document.createElement('a');
      dlLink.href = imgData.image_url;
      dlLink.download = imgData.filename;
      dlLink.className = 'btn-secondary';
      dlLink.textContent = 'Download PNG';
      metaRow.append(infoSpan, dlLink);

      const details = document.createElement('details');
      details.className = 'scene-prompt-details';
      const sum = document.createElement('summary');
      sum.textContent = 'Detailed prompt used';
      const pText = document.createElement('p');
      pText.textContent = spec.prompt;
      details.append(sum, pText);

      card.append(frame, metaRow, details);
      chatLog.scrollTop = chatLog.scrollHeight;
    } catch (err) {
      prog.remove();
      statusLine.className = 'error-text';
      statusLine.textContent = `Scene image failed: ${err.message}`;
    } finally {
      if (progTimer) clearInterval(progTimer);
      inlineImgBusy = false;
      pollStatusOnce();
    }
  }

  createSceneImgBtn.addEventListener('click', () => {
    generateSceneImageFromChat();
  });

  dismissSceneImgBtn.addEventListener('click', () => {
    sceneImgOffer.hidden = true;
    nextImageOfferAt = history.length + randomOfferGap();
    chatInput.focus();
  });

  async function runChatTurn(action = 'send', rollbackUserOnFail = false) {
    const assistantBody = appendMessage('assistant', '', true);
    let replyText = '';

    chatSendBtn.disabled = true;
    chatStopBtn.hidden = false;
    chatAbort = new AbortController();
    syncToolbarState();

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: chatAbort.signal,
        body: JSON.stringify({
          messages: history,
          action,
          model_id: chatModel.value || undefined,
          character_id: chatCharacter.value || undefined,
          system_prompt: chatSystem.value.trim(),
          temperature: Number(chatTemp.value || 0.55),
          num_predict: Number(chatTokens.value || 180),
          meters,
        }),
      });

      if (!res.ok || !res.body) {
        const errJson = await res.json().catch(() => ({}));
        throw new Error(errJson.error || `HTTP ${res.status}`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let rafPending = false;

      const scheduleRender = () => {
        if (rafPending) return;
        rafPending = true;
        requestAnimationFrame(() => {
          rafPending = false;
          renderRoleplayText(assistantBody, replyText);
          chatLog.scrollTop = chatLog.scrollHeight;
        });
      };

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
            scheduleRender();
          }
        }
      }

      if (replyText.trim()) {
        renderRoleplayText(assistantBody, replyText);
        chatLog.scrollTop = chatLog.scrollHeight;
        history.push({ role: 'assistant', content: replyText.trim() });
        const lenSnapshot = history.length;
        refreshMoodAfterTurn(lenSnapshot);
      } else {
        assistantBody.parentElement.remove();
        if (rollbackUserOnFail) history.pop();
        chatError.textContent = 'No response generated — try Resend or Continue.';
        chatError.hidden = false;
      }
      pollStatusOnce();
    } catch (err) {
      if (err.name === 'AbortError') {
        if (replyText.trim()) {
          renderRoleplayText(assistantBody, replyText);
          history.push({ role: 'assistant', content: replyText.trim() });
        } else {
          assistantBody.parentElement.remove();
          if (rollbackUserOnFail) history.pop();
        }
      } else {
        assistantBody.parentElement.remove();
        if (rollbackUserOnFail) history.pop();
        chatError.textContent = `Chat error: ${err.message}`;
        chatError.hidden = false;
      }
    } finally {
      chatAbort = null;
      chatSendBtn.disabled = false;
      chatStopBtn.hidden = true;
      syncToolbarState();
      maybeOfferSceneImage();
      chatInput.focus();
    }
  }

  chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (chatAbort) return;
    const text = chatInput.value.trim();
    if (!text) {
      chatError.textContent = 'Please enter a message before sending.';
      chatError.hidden = false;
      chatInput.setAttribute('aria-invalid', 'true');
      chatInput.focus();
      return;
    }

    chatError.hidden = true;
    hideSuggestions();
    chatInput.value = '';
    appendMessage('user', text);
    history.push({ role: 'user', content: text });
    await runChatTurn('send', true);
  });

  resendBtn.addEventListener('click', async () => {
    if (resendBtn.getAttribute('aria-disabled') === 'true' || chatAbort) return;
    if (!history.some((m) => m.role === 'user')) return;
    chatError.hidden = true;
    hideSuggestions();

    while (history.length > 0 && history.at(-1).role === 'assistant') {
      history.pop();
      const msgs = chatLog.querySelectorAll('.msg:not(.scene-card-msg)');
      if (msgs.length) msgs[msgs.length - 1].remove();
    }
    rollbackMetersToLen(history.length);
    await runChatTurn('send', false);
  });

  continueBtn.addEventListener('click', async () => {
    if (continueBtn.getAttribute('aria-disabled') === 'true' || chatAbort) return;
    if (history.length === 0) return;
    chatError.hidden = true;
    hideSuggestions();
    await runChatTurn('continue', false);
  });

  suggestClose.addEventListener('click', () => {
    hideSuggestions();
    chatInput.focus();
  });

  suggestBtn.addEventListener('click', async () => {
    if (suggestBtn.getAttribute('aria-disabled') === 'true' || chatAbort) return;
    chatError.hidden = true;
    const labelSpan = suggestBtn.querySelector('span');
    suggestBtn.setAttribute('aria-disabled', 'true');
    if (labelSpan) labelSpan.textContent = 'Thinking...';

    try {
      const res = await fetch('/api/chat/suggest', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: history,
          model_id: chatModel.value || undefined,
        }),
      });
      const data = await parseJsonSafe(res);
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

      suggestList.replaceChildren();
      for (const s of data.suggestions || []) {
        const chip = document.createElement('button');
        chip.type = 'button';
        chip.className = 'suggest-chip';
        chip.textContent = s;
        chip.addEventListener('click', () => {
          chatInput.value = s;
          hideSuggestions();
          chatInput.focus();
        });
        suggestList.appendChild(chip);
      }
      suggestBar.hidden = suggestList.children.length === 0;
    } catch (err) {
      chatError.textContent = `Suggest failed: ${err.message}`;
      chatError.hidden = false;
    } finally {
      if (labelSpan) labelSpan.textContent = 'Suggest';
      syncToolbarState();
    }
  });

  editLastBtn.addEventListener('click', () => {
    if (editLastBtn.getAttribute('aria-disabled') === 'true' || chatAbort) return;
    let lastUserIdx = -1;
    for (let i = history.length - 1; i >= 0; i--) {
      if (history[i].role === 'user') {
        lastUserIdx = i;
        break;
      }
    }
    if (lastUserIdx === -1) return;

    chatError.hidden = true;
    hideSuggestions();
    const lastUserText = history[lastUserIdx].content;
    const removeCount = history.length - lastUserIdx;
    history.splice(lastUserIdx, removeCount);

    const msgNodes = [...chatLog.querySelectorAll('.msg:not(.scene-card-msg)')];
    for (let i = 0; i < removeCount && msgNodes.length; i++) {
      msgNodes.pop().remove();
    }
    if (history.length === 0) {
      chatLog.replaceChildren(chatEmpty);
      chatEmpty.hidden = false;
    }

    rollbackMetersToLen(history.length);
    chatInput.value = lastUserText;
    syncToolbarState();
    chatInput.focus();
  });

  undoBtn.addEventListener('click', () => {
    if (undoBtn.getAttribute('aria-disabled') === 'true' || chatAbort) return;
    if (history.length === 0) return;

    chatError.hidden = true;
    hideSuggestions();
    history.pop();
    const msgs = chatLog.querySelectorAll('.msg:not(.scene-card-msg)');
    if (msgs.length) msgs[msgs.length - 1].remove();

    if (history.length === 0) {
      chatLog.replaceChildren(chatEmpty);
      chatEmpty.hidden = false;
    }
    rollbackMetersToLen(history.length);
    syncToolbarState();
    chatInput.focus();
  });

  syncToolbarState();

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
    imgGenBtn.querySelector('span').textContent = 'Generating...';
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
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

      imgProgress.value = 100;
      imgProgressText.textContent = '100%';
      imgPreview.width = data.width || width;
      imgPreview.height = data.height || height;
      imgPreview.style.aspectRatio = `${data.width || width} / ${data.height || height}`;
      imgPreview.src = data.image_url;
      imgPreview.alt = `Generated image for: ${prompt.slice(0, 120)}`;
      imgDownload.href = data.image_url;
      imgDownload.download = data.filename;
      imgInfo.textContent = `Done in ${data.elapsed}s • Seed: ${data.seed} • ${width}x${height}`;
      imgPlaceholder.hidden = true;
      imgResult.hidden = false;
    } catch (err) {
      imgError.textContent = `Generation failed: ${err.message}`;
      imgError.hidden = false;
    } finally {
      clearInterval(progTimer);
      imgProgressWrap.hidden = true;
      imgGenBtn.disabled = false;
      imgGenBtn.querySelector('span').textContent = 'Generate Image';
      pollStatusOnce();
    }
  });

  loadMeta().then(() => {
    if (history.length === 0) resetMetersForChat();
  });
  pollStatusOnce();
})();
