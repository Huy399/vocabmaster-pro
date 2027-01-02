/**
 * VocabMaster Pro — Firebase Google Sign-In & Authenticated Fetch Runtime.
 *
 * Dynamically loads Firebase Web SDK v11.10.0 ESM from Google's official CDN
 * ONLY when `/api/auth/config` reports `auth_required: true`, keeping offline
 * `DEV_NO_AUTH=1` development completely free of external network calls.
 */
(function () {
  'use strict';

  const FIREBASE_SDK_VERSION = '11.10.0';
  const AUTH_FETCH_NATIVE = window.fetch.bind(window);

  const authState = {
    authRequired: false,
    initialized: false,
    firebaseApp: null,
    firebaseAuth: null,
    firebaseMod: null,
    currentUser: null,
    currentToken: null,
    callbacks: {
      onAuthenticated: null,
      onSignedOut: null,
    },
    verifySeq: 0,
    keepErrorOnNextSignOut: false,
    bootstrappedUid: null,
    refreshPromise: null,
  };

  function isSameOriginUrl(url) {
    try {
      const resolved = new URL(String(url || ''), window.location.origin);
      return resolved.origin === window.location.origin;
    } catch (_) {
      return false;
    }
  }

  function el(id) {
    return document.getElementById(id);
  }

  function escapeAuthText(str) {
    return String(str || '');
  }

  function setGateError(message) {
    const box = el('auth-gate-error');
    const text = el('auth-gate-error-text');
    if (!box || !text) return;
    if (message) {
      text.textContent = escapeAuthText(message);
      box.classList.remove('hidden');
    } else {
      text.textContent = '';
      box.classList.add('hidden');
    }
  }

  function setGateLoading(loading, label) {
    const spinner = el('auth-gate-loading');
    const spinnerText = el('auth-gate-loading-text');
    const btn = el('auth-google-signin-btn');
    if (spinner) {
      spinner.classList.toggle('hidden', !loading);
    }
    if (spinnerText && label) {
      spinnerText.textContent = label;
    }
    if (btn) {
      btn.disabled = !!loading;
      btn.classList.toggle('opacity-60', !!loading);
      btn.classList.toggle('cursor-not-allowed', !!loading);
    }
    if (window.VocabInnovations && typeof window.VocabInnovations.setAuthGateLoading === 'function') {
      window.VocabInnovations.setAuthGateLoading(!!loading, label);
    }
  }

  function showAuthGate(errorMsg, options) {
    const opts = options || {};
    const gate = el('auth-gate');
    const closeBtn = el('auth-gate-close-btn');
    const dismissible = Boolean(opts.dismissible && !authState.authRequired);

    if (dismissible) {
      document.body.classList.remove('auth-locked');
    } else {
      document.body.classList.add('auth-locked');
    }
    if (closeBtn) {
      closeBtn.classList.toggle('hidden', !dismissible);
    }
    if (gate) {
      gate.classList.remove('hidden');
      gate.classList.add('flex');
    }
    setGateLoading(false);
    if (errorMsg !== undefined) {
      setGateError(errorMsg);
    }
  }

  function hideAuthGate() {
    const gate = el('auth-gate');
    const closeBtn = el('auth-gate-close-btn');
    document.body.classList.remove('auth-locked');
    if (closeBtn) {
      closeBtn.classList.add('hidden');
    }
    if (gate) {
      gate.classList.add('hidden');
      gate.classList.remove('flex');
    }
    setGateError('');
    setGateLoading(false);
  }

  function openSignInModal() {
    if (authState.authRequired) {
      showAuthGate('');
      return;
    }
    showAuthGate(
      'Đang chạy chế độ cục bộ (DEV_NO_AUTH=1). Để bật đăng nhập Google thật, hãy cấu hình Firebase trong file .env và khởi chạy server với AUTH_ENABLED=1 (tắt DEV_NO_AUTH).',
      { dismissible: true }
    );
  }

  function closeSignInModal() {
    if (authState.authRequired && !authState.currentUser) {
      return;
    }
    hideAuthGate();
  }

  function getInitials(name, email) {
    const source = (name || email || 'U').trim();
    const parts = source.split(/\s+/).filter(Boolean);
    if (parts.length >= 2) {
      return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    }
    return source.slice(0, 2).toUpperCase();
  }

  function renderNavbarUser(user) {
    const menu = el('auth-user-menu');
    const navSignInBtn = el('auth-navbar-signin-btn');
    const avatar = el('auth-user-avatar');
    const initials = el('auth-user-initials');
    const nameEl = el('auth-user-name');
    if (!menu) return;

    if (!authState.authRequired || !user) {
      menu.classList.add('hidden');
      menu.classList.remove('flex');
      if (navSignInBtn) {
        navSignInBtn.classList.remove('hidden');
      }
      return;
    }

    if (navSignInBtn) {
      navSignInBtn.classList.add('hidden');
    }

    const displayName = user.name || user.email || 'Thành viên';
    if (nameEl) {
      nameEl.textContent = displayName;
      nameEl.title = user.email ? `${displayName} (${user.email})` : displayName;
    }

    const fallbackText = getInitials(user.name, user.email);
    if (initials) {
      initials.textContent = fallbackText;
    }

    if (avatar && initials) {
      const pic = (user.picture || '').trim();
      if (pic && /^https:\/\//i.test(pic)) {
        avatar.onload = () => {
          avatar.classList.remove('hidden');
          initials.classList.add('hidden');
        };
        avatar.onerror = () => {
          avatar.classList.add('hidden');
          initials.classList.remove('hidden');
        };
        avatar.alt = displayName;
        avatar.src = pic;
      } else {
        avatar.classList.add('hidden');
        initials.classList.remove('hidden');
      }
    }

    menu.classList.remove('hidden');
    menu.classList.add('flex');
  }

  function mapFirebaseAuthError(err) {
    const code = (err && err.code) || '';
    switch (code) {
      case 'auth/popup-blocked':
        return 'Trình duyệt đã chặn cửa sổ đăng nhập Google. Vui lòng bật cho phép popup rồi thử lại.';
      case 'auth/popup-closed-by-user':
      case 'auth/cancelled-popup-request':
        return 'Cửa sổ đăng nhập đã bị đóng trước khi hoàn tất. Bấm lại để tiếp tục.';
      case 'auth/network-request-failed':
        return 'Không thể kết nối tới máy chủ Google. Vui lòng kiểm tra kết nối mạng.';
      case 'auth/unauthorized-domain':
        return 'Tên miền hiện tại chưa được cấp phép trong Firebase Console (Authorized Domains).';
      case 'auth/account-exists-with-different-credential':
        return 'Email này đã được đăng ký bằng phương thức đăng nhập khác.';
      default:
        return 'Không thể đăng nhập bằng Google lúc này. Vui lòng thử lại sau.';
    }
  }

  function clearSessionAndShowGate(message) {
    authState.currentToken = null;
    authState.currentUser = null;
    authState.bootstrappedUid = null;
    renderNavbarUser(null);
    if (typeof authState.callbacks.onSignedOut === 'function') {
      try {
        authState.callbacks.onSignedOut();
      } catch (e) {
        console.error('onSignedOut callback error:', e);
      }
    }
    showAuthGate(message);
  }

  async function verifySessionWithBackend(fbUser, seq) {
    const token = await fbUser.getIdToken();
    if (authState.verifySeq !== seq) return;

    // Silent token refresh for already-verified active user
    if (authState.currentUser && authState.currentUser.uid === fbUser.uid) {
      authState.currentToken = token;
      return;
    }

    setGateLoading(true, 'Đang kiểm tra quyền truy cập nhóm...');
    let res;
    try {
      res = await AUTH_FETCH_NATIVE('/api/auth/me', {
        method: 'GET',
        headers: { Authorization: `Bearer ${token}` },
        cache: 'no-store',
      });
    } catch (_) {
      if (authState.verifySeq !== seq) return;
      showAuthGate('Không thể kết nối máy chủ VocabMaster. Vui lòng thử lại.');
      return;
    }
    if (authState.verifySeq !== seq) return;

    if (res.ok) {
      const me = await res.json();
      if (authState.verifySeq !== seq) return;

      authState.currentToken = token;
      authState.currentUser = {
        uid: me.uid || fbUser.uid,
        email: me.email || fbUser.email || '',
        name: me.name || fbUser.displayName || '',
        picture: me.picture || fbUser.photoURL || '',
      };
      authState.keepErrorOnNextSignOut = false;

      renderNavbarUser(authState.currentUser);
      hideAuthGate();

      if (authState.bootstrappedUid !== authState.currentUser.uid) {
        authState.bootstrappedUid = authState.currentUser.uid;
        if (typeof authState.callbacks.onAuthenticated === 'function') {
          authState.callbacks.onAuthenticated(authState.currentUser);
        }
      }
      return;
    }

    let deniedMsg = 'Phiên đăng nhập không hợp lệ. Vui lòng đăng nhập lại.';
    if (res.status === 403) {
      const emailLabel = fbUser.email ? ` (${fbUser.email})` : '';
      deniedMsg = `Tài khoản${emailLabel} chưa nằm trong danh sách thành viên được phép truy cập. Vui lòng liên hệ quản trị viên.`;
    } else if (res.status === 503) {
      deniedMsg = 'Máy chủ chưa hoàn tất cấu hình xác thực (FIREBASE_PROJECT_ID / ALLOWED_EMAILS).';
    }

    authState.keepErrorOnNextSignOut = true;
    clearSessionAndShowGate(deniedMsg);
    if (authState.firebaseMod && authState.firebaseAuth) {
      try {
        await authState.firebaseMod.signOut(authState.firebaseAuth);
      } catch (_) {}
    }
  }

  async function init(callbacks) {
    authState.callbacks.onAuthenticated = callbacks && callbacks.onAuthenticated ? callbacks.onAuthenticated : null;
    authState.callbacks.onSignedOut = callbacks && callbacks.onSignedOut ? callbacks.onSignedOut : null;

    const signInBtn = el('auth-google-signin-btn');
    if (signInBtn && !signInBtn.dataset.bound) {
      signInBtn.dataset.bound = '1';
      signInBtn.addEventListener('click', () => signInWithGoogle());
    }

    const navSignInBtn = el('auth-navbar-signin-btn');
    if (navSignInBtn && !navSignInBtn.dataset.bound) {
      navSignInBtn.dataset.bound = '1';
      navSignInBtn.addEventListener('click', () => openSignInModal());
    }

    const closeBtn = el('auth-gate-close-btn');
    if (closeBtn && !closeBtn.dataset.bound) {
      closeBtn.dataset.bound = '1';
      closeBtn.addEventListener('click', () => closeSignInModal());
    }

    const gate = el('auth-gate');
    if (gate && !gate.dataset.bound) {
      gate.dataset.bound = '1';
      gate.addEventListener('click', (e) => {
        if (e.target === gate) {
          closeSignInModal();
        }
      });
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && !gate.classList.contains('hidden')) {
          closeSignInModal();
        }
      });
    }

    const signOutBtn = el('auth-signout-btn');
    if (signOutBtn && !signOutBtn.dataset.bound) {
      signOutBtn.dataset.bound = '1';
      signOutBtn.addEventListener('click', () => signOut());
    }

    let cfg = null;
    try {
      const res = await AUTH_FETCH_NATIVE('/api/auth/config', { cache: 'no-store' });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      cfg = await res.json();
    } catch (err) {
      console.error('Failed to fetch /api/auth/config:', err);
      showAuthGate('Không thể tải cấu hình xác thực từ máy chủ. Vui lòng tải lại trang.');
      return;
    }

    authState.authRequired = Boolean(cfg && cfg.auth_required);
    authState.initialized = true;

    if (!authState.authRequired) {
      hideAuthGate();
      renderNavbarUser(null);
      if (typeof authState.callbacks.onAuthenticated === 'function') {
        authState.callbacks.onAuthenticated(null);
      }
      return;
    }

    // Auth required: keep main workspace locked until Firebase resolves
    showAuthGate('');
    setGateLoading(true, 'Đang khởi tạo đăng nhập Google...');

    const fbCfg = (cfg && cfg.firebase) || {};
    if (!fbCfg.apiKey || !fbCfg.projectId) {
      showAuthGate('Máy chủ chưa cấu hình đủ Firebase Web SDK (FIREBASE_API_KEY / FIREBASE_PROJECT_ID).');
      return;
    }

    try {
      const [appMod, authMod] = await Promise.all([
        import(`https://www.gstatic.com/firebasejs/${FIREBASE_SDK_VERSION}/firebase-app.js`),
        import(`https://www.gstatic.com/firebasejs/${FIREBASE_SDK_VERSION}/firebase-auth.js`),
      ]);
      authState.firebaseMod = authMod;
      authState.firebaseApp = appMod.initializeApp(fbCfg);
      authState.firebaseAuth = authMod.getAuth(authState.firebaseApp);

      authMod.onIdTokenChanged(authState.firebaseAuth, async (fbUser) => {
        const seq = ++authState.verifySeq;
        if (!fbUser) {
          const keepMsg = authState.keepErrorOnNextSignOut;
          authState.keepErrorOnNextSignOut = false;
          clearSessionAndShowGate(keepMsg ? undefined : '');
          return;
        }
        try {
          await verifySessionWithBackend(fbUser, seq);
        } catch (err) {
          if (authState.verifySeq !== seq) return;
          console.error('Session verification error:', err);
          showAuthGate('Không thể xác thực phiên đăng nhập. Vui lòng thử lại.');
        }
      });
    } catch (err) {
      console.error('Firebase SDK load error:', err);
      showAuthGate('Không thể tải thư viện đăng nhập Google (Firebase SDK). Vui lòng kiểm tra kết nối mạng.');
    }
  }

  async function signInWithGoogle() {
    if (!authState.authRequired) {
      setGateError('Đang chạy chế độ cục bộ (DEV_NO_AUTH=1). Hãy cấu hình Firebase trong .env và tắt DEV_NO_AUTH để đăng nhập bằng Google.');
      return;
    }
    if (!authState.firebaseMod || !authState.firebaseAuth) {
      setGateError('Hệ thống đăng nhập chưa sẵn sàng. Vui lòng tải lại trang.');
      return;
    }
    if (window.self !== window.top) {
      window.open(window.location.href, '_blank', 'noopener,noreferrer');
      setGateError('Trình duyệt chặn đăng nhập Google trong khung nhúng. Đã mở liên kết trực tiếp ở tab mới — vui lòng đăng nhập ở tab đó.');
      return;
    }
    setGateError('');
    setGateLoading(true, 'Đang mở cửa sổ đăng nhập Google...');
    try {
      const provider = new authState.firebaseMod.GoogleAuthProvider();
      provider.setCustomParameters({ prompt: 'select_account' });
      await authState.firebaseMod.signInWithPopup(authState.firebaseAuth, provider);
      // onIdTokenChanged will handle /api/auth/me verification and unlock UI
    } catch (err) {
      setGateLoading(false);
      setGateError(mapFirebaseAuthError(err));
    }
  }

  async function signOut() {
    authState.verifySeq += 1;
    authState.keepErrorOnNextSignOut = false;
    clearSessionAndShowGate('');
    if (authState.firebaseMod && authState.firebaseAuth) {
      try {
        await authState.firebaseMod.signOut(authState.firebaseAuth);
      } catch (err) {
        console.error('Firebase signOut error:', err);
      }
    }
  }

  async function getFreshToken(forceRefresh) {
    if (authState.firebaseAuth && authState.firebaseAuth.currentUser) {
      if (forceRefresh) {
        if (!authState.refreshPromise) {
          authState.refreshPromise = authState.firebaseAuth.currentUser
            .getIdToken(true)
            .then((token) => {
              authState.currentToken = token;
              return token;
            })
            .finally(() => {
              authState.refreshPromise = null;
            });
        }
        return authState.refreshPromise;
      }
      const token = await authState.firebaseAuth.currentUser.getIdToken(false);
      authState.currentToken = token;
      return token;
    }
    return forceRefresh ? null : authState.currentToken;
  }

  async function authFetch(url, options) {
    const opts = options ? Object.assign({}, options) : {};
    if (!authState.authRequired || !isSameOriginUrl(url)) {
      return AUTH_FETCH_NATIVE(url, opts);
    }

    let token = await getFreshToken(false);
    if (!token) {
      clearSessionAndShowGate('Vui lòng đăng nhập bằng Google để tiếp tục.');
      return new Response(JSON.stringify({ detail: 'Unauthorized' }), {
        status: 401,
        headers: { 'Content-Type': 'application/json' },
      });
    }

    const headers = new Headers(opts.headers || {});
    headers.set('Authorization', `Bearer ${token}`);
    let res = await AUTH_FETCH_NATIVE(url, Object.assign({}, opts, { headers }));

    // Retry once on 401 with coalesced forced Firebase ID token refresh
    if (res.status === 401 && authState.firebaseAuth && authState.firebaseAuth.currentUser) {
      if (opts.signal && opts.signal.aborted) {
        throw new DOMException('The operation was aborted.', 'AbortError');
      }
      let refreshed = null;
      try {
        refreshed = await getFreshToken(true);
      } catch (refreshErr) {
        if (refreshErr && (refreshErr.name === 'AbortError' || refreshErr.code === 'auth/network-request-failed')) {
          throw refreshErr;
        }
        refreshed = null;
      }
      if (opts.signal && opts.signal.aborted) {
        throw new DOMException('The operation was aborted.', 'AbortError');
      }
      if (refreshed) {
        const retryHeaders = new Headers(opts.headers || {});
        retryHeaders.set('Authorization', `Bearer ${refreshed}`);
        res = await AUTH_FETCH_NATIVE(url, Object.assign({}, opts, { headers: retryHeaders }));
      }
    }

    if (res.status === 401) {
      authState.keepErrorOnNextSignOut = true;
      clearSessionAndShowGate('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại bằng Google.');
      if (authState.firebaseMod && authState.firebaseAuth) {
        try {
          await authState.firebaseMod.signOut(authState.firebaseAuth);
        } catch (_) {}
      }
    } else if (res.status === 403) {
      try {
        const cloned = res.clone();
        const body = await cloned.json();
        const detail = String((body && body.detail) || '');
        if (detail.includes('chưa được cấp quyền') || detail.includes('whitelist')) {
          authState.keepErrorOnNextSignOut = true;
          clearSessionAndShowGate(detail);
          if (authState.firebaseMod && authState.firebaseAuth) {
            try {
              await authState.firebaseMod.signOut(authState.firebaseAuth);
            } catch (_) {}
          }
        }
      } catch (_) {}
    }

    return res;
  }

  window.VocabAuth = {
    init,
    authFetch,
    signInWithGoogle,
    signOut,
    openSignInModal,
    closeSignInModal,
    getCurrentUser: () => (authState.currentUser ? Object.assign({}, authState.currentUser) : null),
    isAuthRequired: () => authState.authRequired,
  };
  window.authFetch = authFetch;
})();
