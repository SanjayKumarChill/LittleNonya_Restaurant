(function (window, document) {
  "use strict";

  var DEFAULT_BASE = "/api/v1";
  var DEFAULT_CSRF_COOKIE = "little_nonya_admin_csrf";
  var DEFAULT_CSRF_HEADER = "X-CSRF-Token";
  var TIMEOUT_MS = 20000;

  function queryValue(name) {
    try {
      return new URLSearchParams(window.location.search).get(name);
    } catch (err) {
      return null;
    }
  }

  function htmlValue(name) {
    var root = document.documentElement;
    return root ? root.getAttribute(name) : null;
  }

  function pick(queryName, globalName, attrName, fallback) {
    var query = queryValue(queryName);
    if (query) return query;
    if (window[globalName]) return String(window[globalName]);
    var attr = htmlValue(attrName);
    if (attr) return attr;
    return fallback;
  }

  function isLocalHost(host) {
    var value = String(host || "").toLowerCase().replace(/^\[|\]$/g, "");
    return value === "localhost" || value === "127.0.0.1" || value === "::1";
  }

  function localApiDefault() {
    if (!isLocalHost(window.location.hostname) || (window.location.port !== "8000" && window.location.port !== "5500")) return DEFAULT_BASE;
    return window.location.protocol + "//" + window.location.hostname + ":8001/api/v1";
  }

  function normalizedBase(value, forceLocalPort) {
    var raw = String(value || DEFAULT_BASE).trim().replace(/\/+$/, "");
    if (!raw) return DEFAULT_BASE;
    if (raw.indexOf("\\") !== -1 || raw.indexOf("//") === 0) return DEFAULT_BASE;
    try {
      var parsed = new URL(raw, window.location.href);
      if (parsed.username || parsed.password) return DEFAULT_BASE;
      if (parsed.origin === window.location.origin) {
        var samePath = parsed.pathname.replace(/\/+$/, "");
        return samePath.charAt(0) === "/" ? samePath : DEFAULT_BASE;
      }
      if (isLocalHost(parsed.hostname) && isLocalHost(window.location.hostname)) {
        var path = parsed.pathname.replace(/\/+$/, "") || "/api/v1";
        var port = forceLocalPort ? "8001" : (parsed.port || "8001");
        return window.location.protocol + "//" + window.location.hostname + ":" + port + path;
      }
    } catch (err) {
      return DEFAULT_BASE;
    }
    return DEFAULT_BASE;
  }

  var storedBase = null;
  try { storedBase = window.localStorage.getItem("ln-admin-api-base"); } catch (err) {}
  var localDefault = localApiDefault();
  var onLocalHost = isLocalHost(window.location.hostname);
  var query = queryValue("api");
  var globalBase = window["LITTLE_NONYA_ADMIN_API_BASE_URL"] ? String(window["LITTLE_NONYA_ADMIN_API_BASE_URL"]) : null;
  var attrBase = htmlValue("data-api-base");
  var explicitBase = query || globalBase || attrBase;
  var pickedBase = explicitBase || (onLocalHost ? localDefault : (storedBase || DEFAULT_BASE));
  var config = {
    base: normalizedBase(pickedBase, !explicitBase && onLocalHost),
    csrfCookie: pick("csrf-cookie", "LITTLE_NONYA_ADMIN_CSRF_COOKIE", "data-admin-csrf-cookie", DEFAULT_CSRF_COOKIE),
    csrfHeader: pick("csrf-header", "LITTLE_NONYA_ADMIN_CSRF_HEADER", "data-admin-csrf-header", DEFAULT_CSRF_HEADER)
  };
  try {
    if (onLocalHost) window.localStorage.removeItem("ln-admin-api-base");
    else window.localStorage.setItem("ln-admin-api-base", config.base);
  } catch (err) {}

  function cookie(name) {
    var parts = document.cookie ? document.cookie.split(";") : [];
    for (var i = 0; i < parts.length; i += 1) {
      var item = parts[i].trim();
      var split = item.indexOf("=");
      if (split < 0) continue;
      if (item.slice(0, split) === name) {
        try {
          return decodeURIComponent(item.slice(split + 1));
        } catch (err) {
          return item.slice(split + 1);
        }
      }
    }
    return "";
  }

  function apiLanguage() {
    var lang = document.documentElement ? document.documentElement.getAttribute("data-lang") : "en";
    return lang === "zh" ? "zh-Hans" : "en";
  }

  function uiLanguage() {
    var lang = document.documentElement ? document.documentElement.getAttribute("data-lang") : "en";
    return lang === "zh" ? "zh" : "en";
  }

  function dispatch(name, detail) {
    var event = document.createEvent("CustomEvent");
    event.initCustomEvent(name, false, false, detail || null);
    document.dispatchEvent(event);
  }

  function buildUrl(path, query) {
    var url = config.base + (path.charAt(0) === "/" ? path : "/" + path);
    if (query) {
      var params = new URLSearchParams();
      Object.keys(query).forEach(function (key) {
        var value = query[key];
        if (value === null || value === undefined || value === "") return;
        if (Array.isArray(value)) {
          value.forEach(function (item) {
            if (item !== null && item !== undefined && item !== "") params.append(key, String(item));
          });
        } else {
          params.append(key, String(value));
        }
      });
      var suffix = params.toString();
      if (suffix) url += (url.indexOf("?") >= 0 ? "&" : "?") + suffix;
    }
    return url;
  }

  function toError(response, data) {
    var detail = data && data.detail ? data.detail : "Request failed";
    var message;
    if (typeof detail === "string") {
      message = detail;
    } else if (Array.isArray(detail)) {
      message = detail.map(function (item) {
        if (item && item.msg) return String(item.loc || []).replace(/,/g, ".") + " " + item.msg;
        return String(item);
      }).join("; ");
    } else {
      message = "Request failed";
    }
    var error = new Error(message || "Request failed");
    error.name = "LNAdminApiError";
    error.status = response.status;
    error.detail = detail;
    error.data = data;
    return error;
  }

  var loaderCount = 0;
  var loaderEl = null;
  function showLoader() {
    loaderCount += 1;
    if (!document.getElementById("ln-brand-loader-style")) {
      var s = document.createElement("style");
      s.id = "ln-brand-loader-style";
      s.textContent =
        ".ln-brand-loader{position:fixed;inset:0;z-index:2147483000;display:grid;place-items:center;background:transparent;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);pointer-events:all;isolation:isolate;transform:translateZ(0);}" +
        ".ln-brand-loader[hidden]{display:none!important;}" +
        ".ln-brand-loader-text{font-family:'Cormorant Garamond',Palatino,Georgia,serif;font-size:clamp(2.1rem,5vw,3.6rem);font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:rgba(18,53,43,1);text-shadow:0 2px 18px rgba(243,235,224,.9);user-select:none;will-change:color,text-shadow;transform:translateZ(0);animation:ln-loader-blink 1.15s ease-in-out infinite;}" +
        "@keyframes ln-loader-blink{0%,100%{color:rgba(18,53,43,1);text-shadow:0 2px 18px rgba(243,235,224,.9);}50%{color:rgba(18,53,43,.18);text-shadow:0 2px 18px rgba(243,235,224,.18);}}";
      document.head.appendChild(s);
    }
    if (!loaderEl) {
      loaderEl = document.createElement("div");
      loaderEl.className = "ln-brand-loader";
      loaderEl.setAttribute("role", "status");
      loaderEl.setAttribute("aria-label", "Loading");
      var text = document.createElement("span");
      text.className = "ln-brand-loader-text";
      text.textContent = "Little Nonya";
      loaderEl.appendChild(text);
    }
    var dialogs = document.querySelectorAll("dialog[open]");
    var host = dialogs.length ? dialogs[dialogs.length - 1] : document.body;
    if (host && loaderEl.parentNode !== host) host.appendChild(loaderEl);
    loaderEl.hidden = false;
  }
  function hideLoader() {
    loaderCount = Math.max(0, loaderCount - 1);
    if (loaderCount === 0 && loaderEl) loaderEl.hidden = true;
  }

  function request(path, options) {
    options = options || {};
    var method = (options.method || "GET").toUpperCase();
    var unsafe = method !== "GET" && method !== "HEAD";
    var headers = { Accept: "application/json" };
    var body;

    if (unsafe) {
      var token = cookie(config.csrfCookie);
      if (token) headers[config.csrfHeader] = token;
    }
    if (options.body !== undefined && options.body !== null) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(options.body);
    }
    if (options.headers) {
      Object.keys(options.headers).forEach(function (key) {
        headers[key] = options.headers[key];
      });
    }

    var controller = typeof AbortController === "function" ? new AbortController() : null;
    var timer = null;
    var init = {
      method: method,
      headers: headers,
      credentials: "include",
      cache: "no-store"
    };
    if (body !== undefined) init.body = body;
    if (controller) {
      init.signal = controller.signal;
      timer = window.setTimeout(function () {
        controller.abort();
      }, TIMEOUT_MS);
    }

    var url = buildUrl(path, options.query);
    if (unsafe) showLoader();
    return window.fetch(url, init).then(function (response) {
      if (timer) window.clearTimeout(timer);
      return response.text().then(function (text) {
        if (unsafe) hideLoader();
        var data = null;
        if (text) {
          try {
            data = JSON.parse(text);
          } catch (err) {
            data = { detail: text };
          }
        }
        var publicAuthPath = path === "/admin/auth/login"
          || path === "/admin/auth/password/forgot"
          || path === "/admin/auth/password/reset";
        if (response.status === 401 && !publicAuthPath) {
          dispatch("lnadmin:unauthorized", { url: url, data: data });
        }
        if (!response.ok) throw toError(response, data);
        return data;
      });
    }).catch(function (err) {
      if (timer) window.clearTimeout(timer);
      if (unsafe) hideLoader();
      if (err && err.name === "LNAdminApiError") throw err;
      var failure = new Error("Network request failed");
      failure.name = "LNAdminNetworkError";
      failure.status = 0;
      failure.detail = err && err.name === "AbortError" ? "Request timed out" : "Network request failed";
      throw failure;
    });
  }

  function get(path, query) {
    return request(path, { method: "GET", query: query });
  }

  function post(path, body) {
    return request(path, { method: "POST", body: body });
  }

  function patch(path, body) {
    return request(path, { method: "PATCH", body: body });
  }

  function put(path, body) {
    return request(path, { method: "PUT", body: body });
  }

  function del(path) {
    return request(path, { method: "DELETE" });
  }

  function formatError(error) {
    if (!error) return "Unknown error";
    if (error.status === 401) return "Your session has expired. Sign in again.";
    if (error.status === 403) return "You do not have access to this action.";
    if (error.status === 404) return "The requested record was not found.";
    if (error.status === 409) return "The change conflicts with an existing record.";
    if (error.status === 503) return "The service is temporarily unavailable.";
    return error.message || error.detail || "Request failed";
  }

  window.LN_ADMIN_API = {
    config: config,
    request: request,
    get: get,
    post: post,
    patch: patch,
    put: put,
    del: del,
    publicGet: get,
    cookie: cookie,
    csrfToken: function () {
      return cookie(config.csrfCookie);
    },
    apiLanguage: apiLanguage,
    uiLanguage: uiLanguage,
    dispatch: dispatch,
    formatError: formatError,
    login: function (email, password) {
      return post("/admin/auth/login", { email: email, password: password });
    },
    me: function () {
      return get("/admin/auth/me");
    },
    logout: function () {
      return post("/admin/auth/logout");
    },
    forgotPassword: function (email) {
      return post("/admin/auth/password/forgot", { email: email });
    },
    resetPassword: function (token, password, confirmation) {
      return post("/admin/auth/password/reset", {
        token: token,
        new_password: password,
        new_password_confirmation: confirmation
      });
    },
    changePassword: function (current, password, confirmation) {
      return post("/admin/auth/password/change", {
        current_password: current,
        new_password: password,
        new_password_confirmation: confirmation
      });
    },
    sessions: function () {
      return get("/admin/auth/sessions");
    },
    revokeOtherSessions: function () {
      return post("/admin/auth/sessions/revoke-others");
    },
    revokeSession: function (id) {
      return del("/admin/auth/sessions/" + encodeURIComponent(id));
    }
  };
})(window, document);
