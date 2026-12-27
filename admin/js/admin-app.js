(function (window, document) {
  "use strict";

  var UI = window.LN_ADMIN_UI;
  var API = window.LN_ADMIN_API;
  var ALL_BRANCHES = "__all__";

  var state = {
    me: null,
    branches: [],
    branchId: "",
    currentRoute: "dashboard",
    ready: false,
    expired: false,
    signingOut: false
  };

  var routes = [
    { id: "dashboard", labelKey: "nav.dashboard", icon: "▦", group: "label.system", permissions: ["dashboard.read"] },
    { id: "restaurants", labelKey: "nav.restaurants", icon: "⌂", group: "label.system", permissions: ["restaurant.manage"] },
    { id: "menu-categories", labelKey: "nav.menuCategories", icon: "☰", group: "label.operations", permissions: ["menu.manage"] },
    { id: "menu-items", labelKey: "nav.menuItems", icon: "●", group: "label.operations", permissions: ["menu.manage"] },
    { id: "translations", labelKey: "nav.translations", icon: "文", group: "label.operations", permissions: ["menu.manage", "special.manage"] },
    { id: "pricing", labelKey: "nav.pricing", icon: "$", group: "label.operations", permissions: ["menu.manage", "special.manage"] },
    { id: "availability", labelKey: "nav.availability", icon: "◷", group: "label.operations", permissions: ["menu.manage", "special.manage"] },
    { id: "specials", labelKey: "nav.specials", icon: "★", group: "label.operations", permissions: ["special.manage"] },
    { id: "enquiries", labelKey: "nav.enquiries", icon: "✉", group: "label.operations", permissions: ["inbox.manage", "dashboard.read"] },
    { id: "settings", labelKey: "nav.settings", icon: "⚙", group: "label.system", permissions: ["site.content.manage", "restaurant.manage"] },
    { id: "feedback", labelKey: "nav.feedback", icon: "☆", group: "label.operations", permissions: ["inbox.manage", "dashboard.read"] },
    { id: "users", labelKey: "nav.users", icon: "☺", group: "label.people", permissions: ["admin.user.manage"] },
    { id: "roles", labelKey: "nav.roles", icon: "⚿", group: "label.people", permissions: ["admin.rbac.manage"] },
    { id: "sessions", labelKey: "nav.sessions", icon: "◴", group: "label.security", permissions: [] },
    { id: "password", labelKey: "nav.password", icon: "⚿", group: "label.security", permissions: [] }
  ];

  function shell() {
    return document.getElementById("admin-shell");
  }

  function view() {
    return document.getElementById("admin-view");
  }

  function allowed(route) {
    return !route.permissions.length || UI.canAny(route.permissions);
  }

  function applyTranslations() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-i18n]"), function (element) {
      element.textContent = UI.t(element.getAttribute("data-i18n"));
    });
    var toggle = document.getElementById("admin-language-toggle");
    if (toggle) toggle.textContent = UI.lang() === "zh" ? "English" : "中文";
  }

  function showShell() {
    shell().hidden = false;
    document.getElementById("admin-loading").hidden = true;
  }

  function syncNavToggle() {
    var toggle = document.getElementById("admin-menu-toggle");
    if (toggle) toggle.setAttribute("aria-expanded", shell().classList.contains("nav-open") ? "true" : "false");
  }

  function routeFromHash() {
    var id = String(window.location.hash || "").replace(/^#\/?/, "");
    return routes.some(function (route) { return route.id === id; }) ? id : "dashboard";
  }

  function renderNav() {
    var nav = document.getElementById("admin-nav");
    UI.clear(nav);
    var groups = [];
    routes.forEach(function (route) {
      if (!allowed(route)) return;
      var group = groups.filter(function (item) { return item.key === route.group; })[0];
      if (!group) {
        group = { key: route.group, items: [] };
        groups.push(group);
      }
      group.items.push(route);
    });
    groups.forEach(function (group) {
      nav.appendChild(UI.node("div", { class: "admin-nav-group" }, [
        UI.node("p", { class: "admin-nav-label", text: UI.t(group.key) }),
        UI.node("div", {}, group.items.map(function (route) {
          return UI.node("button", {
            type: "button",
            class: "admin-nav-link",
            dataset: { route: route.id },
            "aria-current": state.currentRoute === route.id ? "page" : null,
            onclick: function () { navigate(route.id); }
          }, [
            UI.node("span", { class: "admin-nav-icon", text: route.icon }),
            UI.node("span", { text: UI.t(route.labelKey) })
          ]);
        }))
      ]));
    });
  }

  function setTitle(route) {
    document.getElementById("admin-current-title").textContent = UI.t(route.labelKey);
    document.title = UI.t(route.labelKey) + " · " + UI.t("app.name");
  }

  function renderRoute() {
    if (!state.ready) return;
    var route = routes.filter(function (item) { return item.id === routeFromHash(); })[0] || routes[0];
    state.currentRoute = route.id;
    setTitle(route);
    renderNav();
    if (!allowed(route)) {
      UI.set(view(), UI.errorBlock(UI.t("status.forbidden")));
      return;
    }
    UI.set(view(), UI.loading());
    Promise.resolve().then(function () {
      return window.LN_ADMIN_SCREENS[route.id](view());
    }).catch(function (err) {
      UI.set(view(), UI.errorBlock(UI.apiError(err), renderRoute));
    });
  }

  function navigate(id) {
    var target = routes.some(function (route) { return route.id === id; }) ? id : "dashboard";
    if (routeFromHash() === target) renderRoute();
    else window.location.hash = "#/" + target;
    shell().classList.remove("nav-open");
    syncNavToggle();
  }

  function fillBranchSelect() {
    var select = document.getElementById("admin-branch-select");
    UI.clear(select);
    select.appendChild(UI.node("option", { value: "", text: UI.t("label.allBranches"), selected: !state.branchId }));
    state.branches.forEach(function (item) {
      select.appendChild(UI.node("option", {
        value: item.id,
        text: item.label,
        selected: item.id === state.branchId
      }));
    });
  }

  function loadBranches() {
    var request = UI.can("restaurant.manage")
      ? API.get("/admin/restaurants", { page: 1, page_size: 100, include_deleted: false }).then(function (data) { return data.items || []; })
      : API.get("/restaurants", { limit: 100 });
    return request.then(function (rows) {
      state.branches = (rows || []).filter(function (row) {
        return !row.deleted_at && row.is_active !== false;
      }).map(function (row) {
        return {
          id: row.id,
          label: row.branch_name + " (" + row.branch_code + ")",
          branch_code: row.branch_code,
          country_code: row.country_code,
          currency_code: row.currency_code,
          timezone_name: row.timezone_name
        };
      });
      var stored = "";
      try {
        stored = window.sessionStorage.getItem("ln-admin-branch") || "";
      } catch (err) {
        stored = "";
      }
      if (stored === ALL_BRANCHES) {
        state.branchId = "";
      } else if (state.branches.some(function (item) { return item.id === stored; })) {
        state.branchId = stored;
      } else {
        state.branchId = state.branches.length ? state.branches[0].id : "";
      }
      fillBranchSelect();
      return state.branches;
    }).catch(function (err) {
      state.branches = [];
      state.branchId = "";
      fillBranchSelect();
      UI.toast(UI.apiError(err), "error");
      return state.branches;
    });
  }

  function showSessionExpired() {
    var overlay = document.getElementById("admin-session-expired");
    if (overlay) overlay.hidden = false;
  }

  function clearSessionState() {
    state.ready = false;
    state.me = null;
    state.branches = [];
    state.branchId = "";
    UI.setPermissions([]);
  }

  function handleUnauthorized(event) {
    if (state.expired || state.signingOut) return;
    if (new URLSearchParams(window.location.search).get("reason") === "expired") return;
    state.expired = true;
    if (!state.me) {
      window.location.replace("login.html");
      return;
    }
    var detail = document.getElementById("admin-session-expired-detail");
    if (detail) {
      var url = event && event.detail && event.detail.url ? String(event.detail.url) : "";
      var path = "";
      try { path = new URL(url, window.location.href).pathname; } catch (err) { path = url; }
      detail.textContent = "HTTP 401 on " + (path || "unknown request") + " · API " + API.config.base;
      detail.hidden = false;
    }
    clearSessionState();
    showSessionExpired();
  }

  function forceLogout() {
    if (state.signingOut) return;
    state.signingOut = true;
    var overlay = document.getElementById("admin-session-expired");
    if (overlay) overlay.hidden = true;
    clearSessionState();
    window.location.replace("login.html");
  }

  function logout() {
    if (state.signingOut) return;
    state.signingOut = true;
    clearSessionState();
    return API.logout().catch(function () {}).then(function () {
      window.location.replace("login.html");
    });
  }

  function bind() {
    document.getElementById("admin-language-toggle").addEventListener("click", function () {
      UI.setLanguage(UI.lang() === "zh" ? "en" : "zh");
      applyTranslations();
      fillBranchSelect();
      renderNav();
      renderRoute();
    });
    document.getElementById("admin-branch-select").addEventListener("change", function (event) {
      state.branchId = event.target.value;
      try {
        window.sessionStorage.setItem("ln-admin-branch", state.branchId || ALL_BRANCHES);
      } catch (err) {
        return;
      }
      renderRoute();
    });
    document.getElementById("admin-menu-toggle").addEventListener("click", function () {
      shell().classList.toggle("nav-open");
      syncNavToggle();
    });
    document.getElementById("admin-password-link").addEventListener("click", function () { navigate("password"); });
    document.getElementById("admin-sessions-link").addEventListener("click", function () { navigate("sessions"); });
    document.getElementById("admin-logout").addEventListener("click", logout);
    document.getElementById("admin-session-login").addEventListener("click", function (event) {
      event.preventDefault();
      forceLogout();
    });
    syncNavToggle();
    window.addEventListener("hashchange", renderRoute);
    document.addEventListener("lnadmin:unauthorized", handleUnauthorized);
  }

  function boot() {
    UI.initLanguage();
    applyTranslations();
    bind();
    API.me().then(function (admin) {
      state.me = admin;
      UI.setPermissions(admin.permissions);
      document.getElementById("admin-current-user").textContent = admin.username + " · " + admin.email + " · " + admin.role_code;
      showShell();
      return loadBranches();
    }).then(function () {
      state.ready = true;
      renderRoute();
      startAdminIdleGuard();
    }).catch(function (err) {
      if (err && err.status === 401) {
        handleUnauthorized();
        return;
      }
      UI.clear(document.getElementById("admin-loading"));
      UI.append(document.getElementById("admin-loading"), UI.errorBlock(UI.apiError(err), boot));
    });
  }

  function startAdminIdleGuard() {
    var IDLE_MS = ((state.me && state.me.idle_timeout_seconds) || 1800) * 1000;
    var ACTIVE_KEY = "ln-admin-last-active";
    var LOGOUT_KEY = "ln-admin-signed-out";
    var timer = null;
    var lastPing = Date.now();
    try { window.localStorage.setItem(ACTIVE_KEY, String(lastPing)); } catch (err) {}

    function expire() {
      if (state.signingOut || state.expired) return;
      try { window.localStorage.setItem(LOGOUT_KEY, String(Date.now())); } catch (err) {}
      API.logout().catch(function () {}).then(function () {
        forceLogout();
      });
    }

    function schedule() {
      if (timer) window.clearTimeout(timer);
      var last = Date.now();
      try {
        var stored = Number(window.localStorage.getItem(ACTIVE_KEY) || "0");
        if (stored > 0) last = stored;
      } catch (err) {}
      var remaining = IDLE_MS - (Date.now() - last);
      if (remaining <= 0) {
        expire();
        return;
      }
      timer = window.setTimeout(function () {
        var latest = last;
        try {
          var check = Number(window.localStorage.getItem(ACTIVE_KEY) || "0");
          if (check > latest) latest = check;
        } catch (err) {}
        if (Date.now() - latest >= IDLE_MS - 200) expire();
        else schedule();
      }, remaining);
    }

    var lastWrite = 0;
    function touch() {
      var now = Date.now();
      if (now - lastWrite < 1000) return;
      lastWrite = now;
      try { window.localStorage.setItem(ACTIVE_KEY, String(now)); } catch (err) {}
      schedule();
      if (now - lastPing >= 25000) {
        lastPing = now;
        API.me().catch(function () {});
      }
    }

    ["mousemove", "mousedown", "keydown", "scroll", "touchstart", "click", "input"].forEach(function (evt) {
      document.addEventListener(evt, touch, { passive: true });
    });
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden) schedule();
    });
    window.addEventListener("storage", function (event) {
      if (event.key === LOGOUT_KEY && event.newValue) forceLogout();
      else if (event.key === ACTIVE_KEY && event.newValue) schedule();
    });
    schedule();
  }

  window.LN_ADMIN_APP = {
    state: state,
    routes: routes,
    navigate: navigate,
    reload: renderRoute,
    loadBranches: loadBranches,
    showSessionExpired: showSessionExpired,
    forceLogout: forceLogout
  };

  boot();
})(window, document);
