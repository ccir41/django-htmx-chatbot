// The only custom JavaScript in the project: small UI conveniences that HTML
// attributes can't express. Everything that talks to the server (sending,
// streaming, stopping, the sidebar list) is done by htmx attributes in the
// templates, so look there first.
//
// Why are listeners attached to `document`? hx-boost replaces the whole <body>
// when you click a link. A listener attached to an element inside the body would
// be lost with it; a listener on `document` survives. When an event happens on a
// child element it "bubbles up" to `document`, and `event.target` tells us where
// it came from. This pattern is called event delegation.
(function () {
  'use strict';

  const MOBILE = window.matchMedia('(max-width: 767.98px)');

  // ---- Sidebar: a drawer on mobile, collapsible on desktop -------------------
  document.addEventListener('click', function (event) {
    if (event.target.closest('[data-sidebar-toggle]')) {
      document.body.classList.toggle(MOBILE.matches ? 'sidebar-open' : 'sidebar-collapsed');
    }
  });

  // ---- Sidebar "⋯" menus ----------------------------------------------------------
  // They're <details> elements, which open and close by themselves. We only close
  // them when you click elsewhere, pick an item, or press Escape, like a real menu.
  function closeChatMenus(except) {
    document.querySelectorAll('details.chat-actions[open]').forEach(function (menu) {
      if (menu !== except) menu.open = false;
    });
  }

  document.addEventListener('click', function (event) {
    const menu = event.target.closest('details.chat-actions');
    // Clicking a menu item: htmx has already seen the click (it listens on the
    // button itself, before the click bubbles up here), so closing is safe.
    closeChatMenus(event.target.closest('[role="menuitem"]') ? null : menu);
  });

  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') closeChatMenus(null);
  });

  // The menu is `position: fixed` (see custom.css for why), so we place it
  // ourselves: under the ⋯ button, or above it when there's no room below.
  // getBoundingClientRect() gives an element's position in the window.
  function placeChatMenu(details) {
    const button = details.querySelector('summary').getBoundingClientRect();
    const menu = details.querySelector('.chat-actions-menu');
    const fitsBelow = button.bottom + 4 + menu.offsetHeight <= window.innerHeight - 8;
    menu.style.top = (fitsBelow ? button.bottom + 4 : button.top - 4 - menu.offsetHeight) + 'px';
    menu.style.left = Math.max(8, button.right - menu.offsetWidth) + 'px';
    details.classList.add('is-placed');
  }

  // <details> fires `toggle` when it opens or closes. It doesn't bubble, so listen
  // in the capture phase (the `true`), like `scroll` below.
  document.addEventListener('toggle', function (event) {
    const details = event.target;
    if (!(details instanceof Element) || !details.matches('details.chat-actions')) return;
    if (details.open) placeChatMenu(details);
    else details.classList.remove('is-placed');
  }, true);

  // A fixed menu doesn't move with the list, so close it when the sidebar scrolls
  // or the window changes size.
  document.addEventListener('scroll', function (event) {
    if (event.target instanceof Element && event.target.closest('#sidebar')) closeChatMenus(null);
  }, true);
  window.addEventListener('resize', function () { closeChatMenus(null); });

  // ---- Confirmations (hx-confirm) in a Bootstrap modal ---------------------------
  // Before every request htmx fires `htmx:confirm`. When the element has an
  // hx-confirm text we stop the request (preventDefault), show our modal
  // (components/confirm_modal.html) and only send it if OK is clicked:
  // issueRequest(true) sends it, skipping the confirmation this time.
  document.addEventListener('htmx:confirm', function (event) {
    if (!event.detail.question) return; // no hx-confirm on this element: carry on as usual
    event.preventDefault();

    const button = event.detail.elt; // the element with hx-confirm, e.g. the Delete button
    const modalEl = document.getElementById('confirm-modal');
    const ok = document.getElementById('confirm-modal-ok');
    document.getElementById('confirm-modal-title').textContent = button.dataset.confirmTitle || 'Are you sure?';
    document.getElementById('confirm-modal-text').textContent = event.detail.question;
    ok.textContent = button.dataset.confirmButton || 'OK';

    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    // `onclick =` (not addEventListener) replaces the previous handler, so an
    // earlier confirmation that was cancelled can't fire again.
    ok.onclick = function () {
      modal.hide();
      event.detail.issueRequest(true);
    };
    modal.show();
  });

  // ---- Closing a modal from the server ---------------------------------------------
  // A response with the header `HX-Trigger: close-modal` fires a "close-modal"
  // event on the element that sent the request; it bubbles up to here, and we
  // close the Bootstrap modal it's in (e.g. after saving a profile picture).
  document.addEventListener('close-modal', function (event) {
    const modalEl = event.target.closest('.modal');
    if (modalEl) bootstrap.Modal.getOrCreateInstance(modalEl).hide();
  });

  // Profile picture: show the chosen photo right away, before it's uploaded.
  // URL.createObjectURL makes a temporary browser-only address for a local file.
  document.addEventListener('change', function (event) {
    if (event.target.id !== 'profile-picture-input' || !event.target.files.length) return;
    const preview = document.getElementById('profile-picture-preview');
    preview.src = URL.createObjectURL(event.target.files[0]);
    preview.hidden = false;
  });

  // ---- Slash-command menu ------------------------------------------------------
  // The server fills #command-menu with options (hx-get on the textarea). Here we
  // only handle choosing one: arrows move, Tab/Enter pick, Esc closes, or click.
  function menuOptions() {
    return Array.from(document.querySelectorAll('#command-menu .command-option'));
  }

  function highlight(options, index) {
    options.forEach(function (option, i) {
      option.classList.toggle('active', i === index);
      option.setAttribute('aria-selected', i === index ? 'true' : 'false');
    });
  }

  function closeMenu() {
    const menu = document.getElementById('command-menu');
    if (menu) menu.replaceChildren();
  }

  function chooseCommand(option) {
    const input = document.getElementById('chat-input');
    input.value = option.dataset.command;
    closeMenu();
    input.focus();
  }

  document.addEventListener('click', function (event) {
    const option = event.target.closest('#command-menu .command-option');
    if (option) chooseCommand(option);
  });

  // Returns true when the key was used by the menu.
  function handleMenuKey(event) {
    const options = menuOptions();
    if (!options.length) return false;
    const current = options.findIndex(function (o) { return o.classList.contains('active'); });
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      const step = event.key === 'ArrowDown' ? 1 : -1;
      highlight(options, (current + step + options.length) % options.length); // wraps around
    } else if (event.key === 'Tab' || (event.key === 'Enter' && !event.shiftKey)) {
      chooseCommand(options[Math.max(current, 0)]);
    } else if (event.key === 'Escape') {
      closeMenu();
    } else {
      return false;
    }
    event.preventDefault();
    return true;
  }

  // ---- Composer ---------------------------------------------------------------
  // Enter sends, Shift+Enter adds a new line. (`isComposing` is true while typing
  // with an input method, e.g. for Japanese; Enter then confirms a character.)
  document.addEventListener('keydown', function (event) {
    if (event.target.id !== 'chat-input' || event.isComposing) return;
    if (handleMenuKey(event)) return;
    if (event.key !== 'Enter' || event.shiftKey) return;
    event.preventDefault();
    // Don't send while an answer is still streaming in.
    if (!document.querySelector('.msg-streaming')) event.target.form.requestSubmit();
  });

  // Let the textarea grow with its text (CSS max-height caps it).
  document.addEventListener('input', function (event) {
    if (event.target.id !== 'chat-input') return;
    event.target.style.height = 'auto';
    event.target.style.height = event.target.scrollHeight + 'px';
  });

  // form.reset() (run by hx-on:message-sent) doesn't fire `input`; shrink it back here.
  document.addEventListener('reset', function (event) {
    if (event.target.id === 'chat-form') document.getElementById('chat-input').style.height = '';
  });

  // ---- Keep the conversation scrolled to the newest message --------------------
  // Follow new content only while the reader is at the bottom. If they scrolled up
  // to read something, leave them there.
  let followBottom = true;

  function scrollToBottom() {
    const box = document.getElementById('chat-scroll');
    if (box) box.scrollTop = box.scrollHeight;
  }

  // `scroll` events don't bubble, so listen in the capture phase (the `true`).
  document.addEventListener('scroll', function (event) {
    const box = event.target;
    if (box.id === 'chat-scroll') {
      followBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
    }
  }, true);

  // htmx fires `htmx:afterSwap` on the element it just updated: a message we sent
  // (#thread), a new page (<body>), or a piece of a streamed answer.
  document.addEventListener('htmx:afterSwap', function (event) {
    if (event.target.id === 'thread' || event.target === document.body) {
      followBottom = true;
      document.body.classList.remove('sidebar-open'); // close the mobile drawer
    }
    if (followBottom) scrollToBottom();
  });

  // The "Thinking" box has its own scrollbar (max-height in CSS), so it needs the
  // same treatment. The SSE extension fires htmx:sseBeforeMessage on the element
  // just before swapping in new content, and htmx:sseMessage right after. Measure
  // before (was the reader at the bottom of the box?), then follow after.
  function atBottom(box) {
    return box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  }

  document.addEventListener('htmx:sseBeforeMessage', function (event) {
    const box = event.target;
    if (box.classList.contains('thinking-body')) box.dataset.follow = atBottom(box) ? 'yes' : 'no';
  });

  document.addEventListener('htmx:sseMessage', function (event) {
    const box = event.target;
    if (box.classList.contains('thinking-body') && box.dataset.follow === 'yes') {
      box.scrollTop = box.scrollHeight;
    }
  });

  document.addEventListener('DOMContentLoaded', scrollToBottom);
  document.addEventListener('htmx:historyRestore', scrollToBottom); // the Back button
})();
