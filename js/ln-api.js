(function (global) {
  "use strict";

  var DEFAULT_BASE = "/api/v1";
  var DEFAULT_TIMEOUT_MS = 8000;
  var restaurantCache = null;
  var branchCache = null;

  function doc() {
    return global.document || {};
  }

  function root() {
    return doc().documentElement || {};
  }

  function text(value) {
    return value === null || value === undefined ? "" : String(value);
  }

  function query() {
    var search = global.location && global.location.search ? global.location.search : "";
    try {
      return new URLSearchParams(search);
    } catch (err) {
      return new URLSearchParams("");
    }
  }

  function allowedBase(candidate) {
    var base = text(candidate).trim().replace(/\/+$/, "");
    if (!base) return DEFAULT_BASE;
    if (base.indexOf("\\") !== -1 || base.indexOf("//") === 0) return DEFAULT_BASE;
    try {
      var parsed = new URL(base, global.location && global.location.href ? global.location.href : undefined);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return DEFAULT_BASE;
      if (parsed.username || parsed.password) return DEFAULT_BASE;
      var sameOrigin = global.location && parsed.origin === global.location.origin;
      var localDev = /^(localhost|127\.0\.0\.1|\[::1\])$/i.test(parsed.hostname);
      if (!sameOrigin && !localDev) return DEFAULT_BASE;
      if (sameOrigin && base.charAt(0) === "/") {
        var path = parsed.pathname.replace(/\/+$/, "");
        return path.charAt(0) === "/" ? path : DEFAULT_BASE;
      }
      return parsed.origin + parsed.pathname.replace(/\/+$/, "");
    } catch (err) {
      return DEFAULT_BASE;
    }
  }

  function localApiDefault() {
    var host = global.location && global.location.hostname ? global.location.hostname : "";
    if (!/^(localhost|127\.0\.0\.1|\[::1\])$/i.test(host)) return DEFAULT_BASE;
    if (global.location.port !== "8000" && global.location.port !== "5500") return DEFAULT_BASE;
    return global.location.protocol + "//" + host + ":8001/api/v1";
  }

  function config() {
    var params = query();
    var fromQuery = params.get("api");
    var fromGlobal = global.LITTLE_NONYA_API_BASE_URL;
    var fromAttr = root().getAttribute ? root().getAttribute("data-api-base") : "";
    var fromStore = "";
    try {
      fromStore = global.localStorage.getItem("ln-branch") || "";
    } catch (err) {
      fromStore = "";
    }
    return {
      base: allowedBase(fromQuery || fromGlobal || fromAttr || localApiDefault()),
      branchPreference: text(params.get("branch") || global.LITTLE_NONYA_BRANCH || fromStore || "")
    };
  }

  function apiLanguage() {
    return root().getAttribute && root().getAttribute("data-lang") === "zh" ? "zh-Hans" : "en";
  }

  function uiLanguage() {
    return apiLanguage() === "zh-Hans" ? "zh" : "en";
  }

  function request(path, options) {
    var opts = options || {};
    var base = config().base;
    var url = base + path;
    var headers = { Accept: "application/json" };
    var hasBody = opts.body !== undefined && opts.body !== null;
    if (hasBody) headers["Content-Type"] = "application/json";
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    var timer = controller
      ? global.setTimeout(function () { controller.abort(); }, DEFAULT_TIMEOUT_MS)
      : null;
    var init = {
      method: opts.method || "GET",
      headers: headers,
      credentials: "omit"
    };
    if (hasBody) init.body = JSON.stringify(opts.body);
    if (controller) init.signal = controller.signal;

    return global.fetch(url, init)
      .then(function (response) {
        if (!response.ok) {
          var failure = new Error("HTTP " + response.status);
          failure.status = response.status;
          throw failure;
        }
        if (response.status === 204) return null;
        return response.json().catch(function () {
          throw new Error("Invalid JSON response");
        });
      })
      .catch(function (error) {
        var wrapped = new Error(
          error && error.name === "AbortError" ? "Request timed out" : "Network request failed"
        );
        wrapped.status = error && error.status ? error.status : 0;
        throw wrapped;
      })
      .then(
        function (value) {
          if (timer) global.clearTimeout(timer);
          return value;
        },
        function (error) {
          if (timer) global.clearTimeout(timer);
          throw error;
        }
      );
  }

  function segment(value) {
    return encodeURIComponent(text(value));
  }

  function listRestaurants() {
    if (restaurantCache) return restaurantCache;
    restaurantCache = request("/restaurants?limit=100").then(function (rows) {
      return Array.isArray(rows) ? rows : [];
    });
    restaurantCache.catch(function () { restaurantCache = null; });
    return restaurantCache;
  }

  function pickBranch(rows, preference) {
    if (!Array.isArray(rows) || !rows.length) return null;
    var wanted = text(preference).trim().toLowerCase();
    if (wanted) {
      for (var i = 0; i < rows.length; i += 1) {
        var row = rows[i];
        if (
          text(row.id).toLowerCase() === wanted ||
          text(row.branch_code).toLowerCase() === wanted ||
          text(row.country_code).toLowerCase() === wanted
        ) {
          return row;
        }
      }
      return null;
    }
    for (var j = 0; j < rows.length; j += 1) {
      if (text(rows[j].country_code).toUpperCase() === "CN") return rows[j];
    }
    for (var k = 0; k < rows.length; k += 1) {
      if (/china|shanghai|\bcn\b/i.test(text(rows[k].branch_code))) return rows[k];
    }
    return rows[0];
  }

  function getBranch() {
    if (branchCache) return branchCache;
    branchCache = listRestaurants().then(function (rows) {
      return pickBranch(rows, config().branchPreference);
    });
    return branchCache;
  }

  function setBranchPreference(preference) {
    branchCache = null;
    try {
      global.localStorage.setItem("ln-branch", text(preference));
    } catch (err) {
      branchCache = null;
    }
    if (global.LN_API && typeof global.LN_API.dispatch === "function") {
      global.LN_API.dispatch("branchchange", { branch: text(preference) });
    }
  }

  function branchPath(branch, suffix) {
    return "/restaurants/" + segment(branch.id) + suffix;
  }

  function getRestaurant(branch) {
    return request(branchPath(branch, ""));
  }

  function getOpeningHours(branch) {
    return request(branchPath(branch, "/opening-hours"));
  }

  function getSocialLinks(branch) {
    return request(branchPath(branch, "/social-links"));
  }

  function getSiteMenuData() {
    return Promise.all([
      request("/menu/categories?language=en"),
      request("/menu/items?language=en&limit=200"),
      request("/menu/categories?language=zh-Hans"),
      request("/menu/items?language=zh-Hans&limit=200")
    ]).then(function (results) {
      return {
        en: { categories: results[0], items: results[1] },
        zh: { categories: results[2], items: results[3] }
      };
    });
  }

  function getSiteSpecialData() {
    return Promise.all([
      request("/special-collections?language=en&limit=100"),
      request("/special-collections?language=zh-Hans&limit=100")
    ]).then(function (collections) {
      var english = Array.isArray(collections[0]) ? collections[0] : [];
      var chinese = Array.isArray(collections[1]) ? collections[1] : [];
      var byId = {};
      chinese.forEach(function (item) { byId[item.id] = item; });
      return Promise.all(english.map(function (collection) {
        var id = segment(collection.id);
        return Promise.all([
          request("/special-collections/" + id + "/items?language=en&limit=100"),
          request("/special-collections/" + id + "/items?language=zh-Hans&limit=100")
        ]).then(function (items) {
          return {
            collection: collection,
            collectionZh: byId[collection.id] || collection,
            itemsEn: Array.isArray(items[0]) ? items[0] : [],
            itemsZh: Array.isArray(items[1]) ? items[1] : []
          };
        });
      }));
    });
  }

  function getSiteGalleryData() {
    return Promise.all([
      request("/gallery?language=en&limit=200"),
      request("/gallery?language=zh-Hans&limit=200")
    ]).then(function (results) {
      return { en: results[0], zh: results[1] };
    });
  }

  function getMenuData(branch) {
    var path = branchPath(branch, "/menu");
    return Promise.all([
      request(path + "/categories?language=en"),
      request(path + "/items?language=en&limit=100"),
      request(path + "/categories?language=zh-Hans"),
      request(path + "/items?language=zh-Hans&limit=100")
    ]).then(function (results) {
      return {
        en: { categories: results[0], items: results[1] },
        zh: { categories: results[2], items: results[3] }
      };
    });
  }

  function getSpecialData(branch) {
    var path = branchPath(branch, "/special-collections");
    return Promise.all([
      request(path + "?language=en&limit=100"),
      request(path + "?language=zh-Hans&limit=100")
    ]).then(function (collections) {
      var english = Array.isArray(collections[0]) ? collections[0] : [];
      var chinese = Array.isArray(collections[1]) ? collections[1] : [];
      var byId = {};
      chinese.forEach(function (item) { byId[item.id] = item; });
      return Promise.all(english.map(function (collection) {
        var id = segment(collection.id);
        return Promise.all([
          request(path + "/" + id + "/items?language=en&limit=100"),
          request(path + "/" + id + "/items?language=zh-Hans&limit=100")
        ]).then(function (items) {
          return {
            collection: collection,
            collectionZh: byId[collection.id] || collection,
            itemsEn: Array.isArray(items[0]) ? items[0] : [],
            itemsZh: Array.isArray(items[1]) ? items[1] : []
          };
        });
      }));
    });
  }

  function getGalleryData(branch) {
    var path = branchPath(branch, "/gallery");
    return Promise.all([
      request(path + "?language=en&limit=100"),
      request(path + "?language=zh-Hans&limit=100")
    ]).then(function (results) {
      return { en: results[0], zh: results[1] };
    });
  }

  function postEnquiry(branch, payload) {
    return request(branchPath(branch, "/enquiries"), { method: "POST", body: payload });
  }

  function getSiteOverrides() {
    return request("/site/overrides");
  }

  function getSiteSettings() {
    return request("/site/settings");
  }

  function postFeedback(branch, payload) {
    return request(branchPath(branch, "/feedback"), { method: "POST", body: payload });
  }

  function safeUrl(value) {
    var raw = text(value).trim();
    if (!raw) return "";
    if (/^\/api\/v1\/uploads\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(jpg|png|webp|gif)$/.test(raw)) {
      var base = config().base;
      var origin = "";
      try { origin = new URL(base, global.location && global.location.href ? global.location.href : undefined).origin; } catch (err) { origin = ""; }
      return origin ? origin + raw : raw;
    }
    if (/^images\/[a-zA-Z0-9._/-]+\.(jpg|jpeg|png|webp|gif)$/.test(raw)) {
      return raw;
    }
    try {
      var parsed = new URL(raw, global.location && global.location.href ? global.location.href : undefined);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return "";
      return parsed.href;
    } catch (err) {
      return "";
    }
  }

  function formatPrice(price, currencyCode) {
    if (price === null || price === undefined || price === "") return "";
    var amount = Number(price);
    if (!isFinite(amount)) return "";
    var currency = text(currencyCode).trim().toUpperCase();
    if (!/^[A-Z]{3}$/.test(currency)) return "";
    try {
      return new Intl.NumberFormat(apiLanguage() === "zh-Hans" ? "zh-CN" : "en", {
        style: "currency",
        currency: currency
      }).format(amount);
    } catch (err) {
      return currency + " " + amount.toFixed(2);
    }
  }

  function dispatch(name, detail) {
    if (!doc().createEvent || !doc().dispatchEvent) return;
    var event = doc().createEvent("CustomEvent");
    event.initCustomEvent("ln:" + name, false, false, detail || {});
    doc().dispatchEvent(event);
  }

  global.LN_API = {
    config: config,
    request: request,
    apiLanguage: apiLanguage,
    uiLanguage: uiLanguage,
    listRestaurants: listRestaurants,
    pickBranch: pickBranch,
    getBranch: getBranch,
    setBranchPreference: setBranchPreference,
    getRestaurant: getRestaurant,
    getOpeningHours: getOpeningHours,
    getSocialLinks: getSocialLinks,
    getMenuData: getMenuData,
    getSpecialData: getSpecialData,
    getGalleryData: getGalleryData,
    getSiteMenuData: getSiteMenuData,
    getSiteSpecialData: getSiteSpecialData,
    getSiteGalleryData: getSiteGalleryData,
    postEnquiry: postEnquiry,
    postFeedback: postFeedback,
    getSiteOverrides: getSiteOverrides,
    getSiteSettings: getSiteSettings,
    safeUrl: safeUrl,
    formatPrice: formatPrice,
    dispatch: dispatch
  };
})(window);
