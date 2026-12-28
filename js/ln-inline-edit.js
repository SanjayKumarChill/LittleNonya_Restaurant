(function (window, document) {
  "use strict";

  var api = window.LN_API;
  var base = api && api.config ? api.config().base : "/api/v1";
  var pageName = (window.location.pathname.split("/").pop() || "index.html").replace(/\.html$/, "");

  var state = {
    me: null,
    permissions: [],
    branches: [],
    branchId: "",
    editing: false,
    showArchived: false,
    overrides: {},
    bar: null,
    toastWrap: null,
    menuItemById: {},
    menuCatById: {},
    specialItemById: {},
    galleryById: {},
    injectToken: 0,
    idleTimer: null,
    warnTimer: null,
    warned: false,
    loggingOut: false,
    lastHeartbeat: 0
  };

  var IDLE_TIMEOUT_MS = 30 * 60 * 1000;
  var IDLE_WARN_MS = 29 * 60 * 1000;
  var HEARTBEAT_MS = 25 * 1000;
  var STORAGE_ACTIVE_KEY = "ln-admin-last-active";
  var STORAGE_LOGOUT_KEY = "ln-admin-signed-out";

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    attrs = attrs || {};
    Object.keys(attrs).forEach(function (key) {
      var val = attrs[key];
      if (val === null || val === undefined || val === false) return;
      if (key === "class") node.className = val;
      else if (key === "text") node.textContent = val;
      else if (key.slice(0, 2) === "on" && typeof val === "function") node.addEventListener(key.slice(2).toLowerCase(), val);
      else if (val === true) node.setAttribute(key, "");
      else node.setAttribute(key, String(val));
    });
    if (children !== null && children !== undefined) {
      (Array.isArray(children) ? children : [children]).forEach(function (child) {
        if (child === null || child === undefined || child === false) return;
        node.appendChild(typeof child === "object" && child.nodeType ? child : document.createTextNode(String(child)));
      });
    }
    return node;
  }

  function clear(node) {
    while (node && node.firstChild) node.removeChild(node.firstChild);
    return node;
  }

  function can(perm) {
    return state.permissions.indexOf("*") >= 0 || state.permissions.indexOf(perm) >= 0;
  }

  function canAny(perms) {
    return perms.some(can);
  }

  function cookie(name) {
    var parts = document.cookie ? document.cookie.split(";") : [];
    for (var i = 0; i < parts.length; i += 1) {
      var item = parts[i].trim();
      var idx = item.indexOf("=");
      if (idx >= 0 && item.slice(0, idx) === name) {
        try { return decodeURIComponent(item.slice(idx + 1)); } catch (err) { return item.slice(idx + 1); }
      }
    }
    return "";
  }

  function request(path, options) {
    options = options || {};
    var method = (options.method || "GET").toUpperCase();
    var headers = { Accept: "application/json" };
    var body = options.body;
    if (method !== "GET" && method !== "HEAD") {
      var token = cookie("little_nonya_admin_csrf");
      if (token) headers["X-CSRF-Token"] = token;
    }
    if (body !== undefined && !(body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }
    var showBrandLoader = method !== "GET" && method !== "HEAD" && Boolean(window.LN_LOADER);
    if (showBrandLoader) window.LN_LOADER.show();
    return window.fetch(base + path, {
      method: method,
      headers: headers,
      credentials: "include",
      cache: "no-store",
      body: body
    }).then(function (res) {
      if (res.status === 204) {
        if (showBrandLoader) window.LN_LOADER.hide();
        return null;
      }
      return res.text().then(function (txt) {
        if (showBrandLoader) window.LN_LOADER.hide();
        var data = null;
        if (txt) {
          try { data = JSON.parse(txt); } catch (err) { data = { detail: txt }; }
        }
        if (!res.ok) {
          if (res.status === 401 && state.me && !state.loggingOut && path.indexOf("/admin/auth/login") !== 0 && path.indexOf("/admin/auth/logout") !== 0) {
            forceSignOut(true);
          }
          var message = data && data.detail ? (typeof data.detail === "string" ? data.detail : "Request failed") : ("HTTP " + res.status);
          if (data && Array.isArray(data.errors) && data.errors.length) {
            var details = data.errors.map(function (e) {
              var loc = Array.isArray(e.loc) ? e.loc.filter(function (p) { return p !== "body"; }).join(".") : "";
              return loc ? (loc + " (" + (e.type || "invalid") + ")") : (e.msg || "invalid");
            }).join(", ");
            if (details) message += ": " + details;
          }
          var err = new Error(message);
          err.status = res.status;
          err.data = data;
          throw err;
        }
        return data;
      });
    }, function (netErr) {
      if (showBrandLoader) window.LN_LOADER.hide();
      throw netErr;
    });
  }

  function uploadImageFile(file) {
    var fd = new FormData();
    fd.append("file", file);
    return request("/admin/uploads/image", { method: "POST", body: fd });
  }

  function setStatus(text) {
    var node = document.getElementById("ln-admin-bar-status");
    if (node) node.textContent = text || "";
  }

  function toast(message, kind) {
    if (!state.toastWrap) {
      state.toastWrap = el("div", { class: "ln-cms-toast-wrap", "aria-live": "polite" });
      document.body.appendChild(state.toastWrap);
    }
    var item = el("div", { class: "ln-cms-toast" + (kind === "error" ? " ln-cms-toast-error" : ""), text: message });
    state.toastWrap.appendChild(item);
    window.setTimeout(function () {
      if (item.parentNode) item.parentNode.removeChild(item);
    }, 4500);
  }

  function today() {
    var now = new Date();
    return now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0");
  }

  function nullable(value) {
    if (value === null || value === undefined) return null;
    var trimmed = String(value).trim();
    return trimmed ? trimmed : null;
  }

  function findTranslation(list, code) {
    if (!Array.isArray(list)) return { name: "", description: "", alt_text: "", caption: "" };
    var hit = list.filter(function (item) { return item.language_code === code; })[0];
    return hit || { name: "", description: "", alt_text: "", caption: "" };
  }

  function buildTranslations(enName, enDesc, zhName, zhDesc) {
    var out = [];
    if (String(enName || "").trim()) {
      out.push({ language_code: "en", name: String(enName).trim(), description: nullable(enDesc) });
    }
    if (String(zhName || "").trim()) {
      out.push({ language_code: "zh-Hans", name: String(zhName).trim(), description: nullable(zhDesc) });
    }
    return out;
  }

  function resolvedMedia(url) {
    return api && api.safeUrl ? api.safeUrl(url) : (url || "");
  }

  function currentBranch() {
    return state.branches.filter(function (b) { return b.id === state.branchId; })[0] || null;
  }

  function slugify(value, maxLen) {
    var out = String(value || "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, maxLen || 31);
    return out;
  }

  function wireSlugAutoFill(titleInput, codeInput, maxLen) {
    if (!titleInput || !codeInput) return;
    var touched = false;
    codeInput.addEventListener("input", function () {
      touched = codeInput.value.trim().length > 0;
    });
    titleInput.addEventListener("input", function () {
      if (touched) return;
      codeInput.value = slugify(titleInput.value, maxLen);
    });
  }

  function openModal(options) {
    var dialog = el("dialog", { class: "ln-cms-dialog" + (options.wide ? " ln-cms-dialog-wide" : "") });
    var errorBox = el("div", { class: "ln-cms-notice ln-cms-notice-error", hidden: true, role: "alert" });
    var body = el("div", { class: "ln-cms-dialog-body" }, [errorBox].concat(options.body || []));
    var foot = el("div", { class: "ln-cms-dialog-foot" });
    var settled = false;

    function showError(msg) {
      errorBox.textContent = msg || "";
      errorBox.hidden = !msg;
      if (msg) body.scrollTop = 0;
    }

    function close(value) {
      if (settled) return;
      settled = true;
      if (dialog.open) dialog.close();
      if (dialog.parentNode) dialog.parentNode.removeChild(dialog);
      if (options.onClose) options.onClose(value);
    }

    var closeBtn = el("button", { type: "button", class: "ln-cms-dialog-close", "aria-label": "Close", text: "×", onclick: function () { close(null); } });
    dialog.appendChild(el("div", { class: "ln-cms-dialog-head" }, [
      el("h2", { text: options.title || "Edit" }),
      closeBtn
    ]));
    dialog.appendChild(body);

    if (!options.hideFooter) {
      foot.appendChild(el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-ghost", text: options.cancelLabel || "Cancel", onclick: function () { close(null); } }));
      if (options.onSave) {
        var saveBtn = el("button", {
          type: "button",
          class: "ln-cms-btn",
          text: options.saveLabel || "Save",
          onclick: function () {
            showError("");
            saveBtn.disabled = true;
            Promise.resolve().then(function () {
              return options.onSave({ close: close, dialog: dialog, button: saveBtn, showError: showError });
            }).catch(function (err) {
              saveBtn.disabled = false;
              var msg = err && err.message ? err.message : "Save failed";
              showError(msg);
              toast(msg, "error");
            });
          }
        });
        foot.appendChild(saveBtn);
      }
      dialog.appendChild(foot);
    }

    dialog.addEventListener("cancel", function (event) {
      event.preventDefault();
      close(null);
    });
    document.body.appendChild(dialog);
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
    return { dialog: dialog, body: body, close: close, showError: showError };
  }

  function field(label, control, full) {
    return el("div", { class: "ln-cms-field" + (full ? " ln-cms-field-full" : "") }, [
      el("label", { text: label }),
      control
    ]);
  }

  function inputControl(type, name, value, attrs) {
    attrs = attrs || {};
    var opts = Object.assign({ type: type, name: name }, attrs);
    var node = el("input", opts);
    if (type === "checkbox") node.checked = Boolean(value);
    else node.value = value === null || value === undefined ? "" : String(value);
    return node;
  }

  function textareaControl(name, value, attrs) {
    var node = el("textarea", Object.assign({ name: name }, attrs || {}));
    node.value = value === null || value === undefined ? "" : String(value);
    return node;
  }

  function selectControl(name, options, value) {
    var node = el("select", { name: name });
    options.forEach(function (opt) {
      var o = el("option", { value: opt.value, text: opt.label });
      if (String(opt.value) === String(value === null || value === undefined ? "" : value)) o.selected = true;
      node.appendChild(o);
    });
    return node;
  }

  function imageUploadField(currentUrl) {
    var urlInput = inputControl("text", "image_url", currentUrl || "", { placeholder: "https://... or upload an image" });
    var fileInput = el("input", { type: "file", accept: "image/jpeg,image/png,image/webp,image/gif" });
    var preview = el("img", { class: "ln-cms-preview-img", alt: "Preview" });
    var initial = resolvedMedia(currentUrl);
    if (initial) preview.src = initial;
    else preview.hidden = true;

    var statusNote = el("span", { class: "ln-cms-inbox-meta", text: "" });
    fileInput.addEventListener("change", function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) return;
      statusNote.textContent = "Uploading…";
      uploadImageFile(file).then(function (res) {
        urlInput.value = res.url;
        preview.src = resolvedMedia(res.url);
        preview.hidden = false;
        statusNote.textContent = "Uploaded";
        toast("Image uploaded");
      }).catch(function (err) {
        statusNote.textContent = err.message || "Upload failed";
        toast(err.message || "Upload failed", "error");
      });
    });
    urlInput.addEventListener("input", function () {
      var safe = resolvedMedia(urlInput.value);
      if (safe) { preview.src = safe; preview.hidden = false; }
      else preview.hidden = true;
    });

    var wrapper = field("Image (upload or URL)", el("div", {}, [
      el("div", { class: "ln-cms-upload-row" }, [preview, el("div", { style: "flex:1;min-width:200px" }, [urlInput, el("div", { style: "margin-top:6px;display:flex;gap:8px;align-items:center" }, [fileInput, statusNote])])])
    ]), true);
    wrapper.getUrl = function () { return nullable(urlInput.value); };
    return wrapper;
  }

  function refreshContent() {
    if (window.LN_CONTENT && typeof window.LN_CONTENT.refresh === "function") {
      return window.LN_CONTENT.refresh().then(function () {
        if (state.editing) injectPageControls();
      });
    }
    return Promise.resolve();
  }

  function renderPriceAvailabilitySubpanel(kind, itemId, branchObj) {
    if (!branchObj) return null;
    var basePath = kind === "menu" ? "/admin/menu/items/" : "/admin/special-items/";
    var patchPricePath = kind === "menu" ? "/admin/menu/prices/" : "/admin/special/prices/";
    var patchAvailPath = kind === "menu" ? "/admin/menu/availability/" : "/admin/special/availability/";
    var priceList = el("div", { class: "ln-cms-history-list" }, el("span", { text: "Loading prices…" }));
    var availList = el("div", { class: "ln-cms-history-list" }, el("span", { text: "Loading availability…" }));

    function loadHistory() {
      Promise.all([
        request(basePath + encodeURIComponent(itemId) + "/prices?restaurant_id=" + encodeURIComponent(branchObj.id)),
        request(basePath + encodeURIComponent(itemId) + "/availability?restaurant_id=" + encodeURIComponent(branchObj.id))
      ]).then(function (results) {
        clear(priceList);
        var prices = results[0] || [];
        if (!prices.length) priceList.appendChild(el("span", { class: "ln-cms-inbox-meta", text: "No price records for this branch yet." }));
        prices.forEach(function (p) {
          var toggleBtn = el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-ghost ln-cms-btn-sm",
            text: p.is_active ? "Disable" : "Enable",
            onclick: function () {
              request(patchPricePath + encodeURIComponent(p.id), {
                method: "PATCH",
                body: { is_active: !p.is_active, effective_until: p.effective_until }
              }).then(function () {
                toast("Price updated");
                loadHistory();
                refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          });
          priceList.appendChild(el("div", { class: "ln-cms-history-row" }, [
            el("span", { text: p.currency_code + " " + p.price + " · from " + p.effective_from + (p.effective_until ? " to " + p.effective_until : "") + (p.is_active ? "" : " (inactive)") }),
            toggleBtn
          ]));
        });

        clear(availList);
        var avails = results[1] || [];
        if (!avails.length) availList.appendChild(el("span", { class: "ln-cms-inbox-meta", text: "No branch availability overrides yet." }));
        avails.forEach(function (a) {
          var toggleBtn = el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-ghost ln-cms-btn-sm",
            text: a.is_available ? "Mark unavailable" : "Mark available",
            onclick: function () {
              request(patchAvailPath + encodeURIComponent(a.id), {
                method: "PATCH",
                body: { is_available: !a.is_available, reason_code: a.reason_code, effective_until: a.effective_until }
              }).then(function () {
                toast("Availability updated");
                loadHistory();
                refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          });
          availList.appendChild(el("div", { class: "ln-cms-history-row" }, [
            el("span", { text: (a.is_available ? "Available" : "Unavailable") + (a.reason_code ? " (" + a.reason_code + ")" : "") + " · from " + a.effective_from + (a.effective_until ? " to " + a.effective_until : "") }),
            toggleBtn
          ]));
        });
      }).catch(function (err) {
        clear(priceList);
        priceList.appendChild(el("div", { class: "ln-cms-notice ln-cms-notice-error", text: err.message || "Failed to load history" }));
      });
    }

    var newPriceVal = inputControl("number", "new_price", "", { step: "0.01", min: "0.01", placeholder: branchObj.currency_code });
    var newPriceFrom = inputControl("date", "new_price_from", today());
    var addPriceBtn = el("button", {
      type: "button",
      class: "ln-cms-btn ln-cms-btn-sm",
      text: "+ Add price",
      onclick: function () {
        if (!newPriceVal.value || Number(newPriceVal.value) <= 0) {
          toast("Enter a valid positive price", "error");
          return;
        }
        request(basePath + encodeURIComponent(itemId) + "/prices", {
          method: "POST",
          body: {
            restaurant_id: branchObj.id,
            price: Number(newPriceVal.value),
            effective_from: newPriceFrom.value || today(),
            is_active: true
          }
        }).then(function () {
          newPriceVal.value = "";
          toast("Price saved");
          loadHistory();
          refreshContent();
        }).catch(function (err) { toast(err.message, "error"); });
      }
    });

    var newAvailCheck = inputControl("checkbox", "new_avail", true);
    var newAvailReason = inputControl("text", "new_avail_reason", "", { placeholder: "reason_code (optional)" });
    var newAvailFrom = inputControl("date", "new_avail_from", today());
    var addAvailBtn = el("button", {
      type: "button",
      class: "ln-cms-btn ln-cms-btn-sm",
      text: "+ Set availability",
      onclick: function () {
        request(basePath + encodeURIComponent(itemId) + "/availability", {
          method: "POST",
          body: {
            restaurant_id: branchObj.id,
            is_available: newAvailCheck.checked,
            reason_code: nullable(newAvailReason.value),
            effective_from: newAvailFrom.value || today()
          }
        }).then(function () {
          newAvailReason.value = "";
          toast("Availability saved");
          loadHistory();
          refreshContent();
        }).catch(function (err) { toast(err.message, "error"); });
      }
    });

    loadHistory();

    return el("div", { class: "ln-cms-subpanel" }, [
      el("h3", { text: "Branch pricing & availability · " + branchObj.branch_name + " (" + branchObj.currency_code + ")" }),
      el("strong", { style: "font-size:12.5px", text: "Price history" }),
      priceList,
      el("div", { class: "ln-cms-upload-row", style: "margin-bottom:14px" }, [newPriceVal, newPriceFrom, addPriceBtn]),
      el("strong", { style: "font-size:12.5px", text: "Availability overrides" }),
      availList,
      el("div", { class: "ln-cms-upload-row" }, [
        el("label", { class: "ln-cms-check" }, [newAvailCheck, "Available"]),
        newAvailReason,
        newAvailFrom,
        addAvailBtn
      ])
    ]);
  }

  /* -------- Menu Editors -------- */
  function openCategoryModal(existing) {
    var en = findTranslation(existing && existing.translations, "en");
    var zh = findTranslation(existing && existing.translations, "zh-Hans");
    var codeInput = existing ? null : inputControl("text", "category_code", "", { placeholder: "e.g. rice-noodles", required: true });
    var sortInput = inputControl("number", "sort_order", existing ? existing.sort_order : 0, { min: "0" });
    var activeInput = inputControl("checkbox", "is_active", existing ? existing.is_active : true);
    var enName = inputControl("text", "en_name", en.name || "", { required: true });
    var enDesc = textareaControl("en_desc", en.description || "");
    var zhName = inputControl("text", "zh_name", zh.name || "");
    var zhDesc = textareaControl("zh_desc", zh.description || "");
    if (!existing) wireSlugAutoFill(enName, codeInput, 31);

    var existingCodes = Object.keys(state.menuCatById || {}).map(function (id) {
      return state.menuCatById[id] && !state.menuCatById[id].deleted_at ? state.menuCatById[id].category_code : "";
    }).filter(Boolean);

    openModal({
      title: existing ? "Edit Menu Category" : "Add Menu Category",
      body: [
        el("div", { class: "ln-cms-grid" }, [
          existing ? null : field("Category code (unique lowercase slug)", codeInput),
          field("Sort order", sortInput),
          !existing && existingCodes.length ? el("div", { class: "ln-cms-field ln-cms-field-full" }, [
            el("span", { class: "ln-cms-inbox-meta", text: "Existing active codes: " + existingCodes.join(", ") })
          ]) : null,
          field("English title *", enName),
          field("Chinese title (中文)", zhName),
          field("English subtitle / description", enDesc, true),
          field("Chinese subtitle / description", zhDesc, true),
          field("Visibility", el("label", { class: "ln-cms-check" }, [activeInput, "Active"]), true)
        ])
      ],
      onSave: function (ctx) {
        var translations = buildTranslations(enName.value, enDesc.value, zhName.value, zhDesc.value);
        if (!translations.length) throw new Error("English or Chinese title is required");
        var payload = {
          sort_order: Number(sortInput.value || 0),
          is_active: activeInput.checked,
          translations: translations
        };
        var req;
        if (existing) {
          req = request("/admin/menu/categories/" + encodeURIComponent(existing.id), { method: "PATCH", body: payload });
        } else {
          var rawCode = codeInput.value.trim().toLowerCase();
          if (!rawCode) throw new Error("Category code is required");
          if (!/^[a-z][a-z0-9-]{1,30}$/.test(rawCode)) {
            throw new Error("Category code must start with a letter and use only lowercase letters, numbers, and hyphens (2–31 characters).");
          }
          if (existingCodes.indexOf(rawCode) >= 0) {
            throw new Error('Category code "' + rawCode + '" already exists. Choose a unique code or edit the existing category.');
          }
          payload.category_code = rawCode;
          req = request("/admin/menu/categories", { method: "POST", body: payload });
        }
        return req.then(function () {
          toast("Category saved");
          ctx.close(true);
          return refreshContent();
        });
      }
    });
  }

  function openMenuItemModal(existing) {
    request("/admin/menu/categories?include_deleted=false").then(function (categories) {
      if (!categories || !categories.length) {
        toast("Create a menu category first", "error");
        return;
      }
      var en = findTranslation(existing && existing.translations, "en");
      var zh = findTranslation(existing && existing.translations, "zh-Hans");
      var catOptions = categories.map(function (c) {
        var label = findTranslation(c.translations, "en").name || c.category_code;
        return { value: c.id, label: label + " (" + c.category_code + ")" };
      });
      var codeInput = existing ? null : inputControl("text", "item_code", "", { placeholder: "e.g. nyonya-laksa", required: true });
      var catSelect = selectControl("category_id", catOptions, existing ? existing.category_id : categories[0].id);
      var statusSelect = selectControl("availability_status", [
        { value: "active", label: "Active" },
        { value: "temporarily_unavailable", label: "Temporarily unavailable" },
        { value: "discontinued", label: "Discontinued" }
      ], existing ? existing.availability_status : "active");
      var sortInput = inputControl("number", "sort_order", existing ? existing.sort_order : 0, { min: "0" });
      var enName = inputControl("text", "en_name", en.name || "");
      var enDesc = textareaControl("en_desc", en.description || "");
      var zhName = inputControl("text", "zh_name", zh.name || "");
      var zhDesc = textareaControl("zh_desc", zh.description || "");
      var imgField = imageUploadField(existing ? existing.image_url : "");
      if (!existing) wireSlugAutoFill(enName, codeInput, 63);

      var body = [
        el("div", { class: "ln-cms-grid" }, [
          existing ? null : field("Dish code (lowercase slug)", codeInput),
          field("Category", catSelect),
          field("Availability status", statusSelect),
          field("Sort order", sortInput),
          field("English name *", enName),
          field("Chinese name (中文)", zhName),
          field("English description", enDesc, true),
          field("Chinese description", zhDesc, true),
          imgField
        ])
      ];
      if (existing) {
        var pricePanel = renderPriceAvailabilitySubpanel("menu", existing.id, currentBranch());
        if (pricePanel) body.push(pricePanel);
      }

      openModal({
        title: existing ? "Edit Dish" : "Add New Dish",
        wide: Boolean(existing),
        body: body,
        onSave: function (ctx) {
          var translations = buildTranslations(enName.value, enDesc.value, zhName.value, zhDesc.value);
          if (!translations.length) throw new Error("Dish name is required");
          var payload = {
            category_id: catSelect.value,
            availability_status: statusSelect.value,
            sort_order: Number(sortInput.value || 0),
            image_url: imgField.getUrl(),
            translations: translations
          };
          var req;
          if (existing) {
            req = request("/admin/menu/items/" + encodeURIComponent(existing.id), { method: "PATCH", body: payload });
          } else {
            var rawItemCode = codeInput.value.trim().toLowerCase();
            if (!rawItemCode) throw new Error("Dish code is required");
            if (!/^[a-z0-9][a-z0-9-]{1,62}$/.test(rawItemCode)) {
              throw new Error("Dish code must use only lowercase letters, numbers, and hyphens (2–63 characters, no spaces).");
            }
            payload.item_code = rawItemCode;
            req = request("/admin/menu/items", { method: "POST", body: payload });
          }
          return req.then(function () {
            toast("Dish saved");
            ctx.close(true);
            return refreshContent();
          });
        }
      });
    }).catch(function (err) { toast(err.message, "error"); });
  }

  /* -------- Specials Editors -------- */
  function openSpecialCollectionModal(existing) {
    var en = findTranslation(existing && existing.translations, "en");
    var zh = findTranslation(existing && existing.translations, "zh-Hans");
    var codeInput = existing ? null : inputControl("text", "collection_code", "", { placeholder: "e.g. seasonal-2026" });
    var startInput = inputControl("date", "start_date", existing && existing.start_date ? String(existing.start_date).slice(0, 10) : "");
    var endInput = inputControl("date", "end_date", existing && existing.end_date ? String(existing.end_date).slice(0, 10) : "");
    var sortInput = inputControl("number", "sort_order", existing ? existing.sort_order : 0, { min: "0" });
    var activeInput = inputControl("checkbox", "is_active", existing ? existing.is_active : true);
    var enName = inputControl("text", "en_name", en.name || "");
    var enDesc = textareaControl("en_desc", en.description || "");
    var zhName = inputControl("text", "zh_name", zh.name || "");
    var zhDesc = textareaControl("zh_desc", zh.description || "");
    if (!existing) wireSlugAutoFill(enName, codeInput, 47);

    openModal({
      title: existing ? "Edit Special Collection" : "Add Special Collection",
      body: [
        el("div", { class: "ln-cms-grid" }, [
          existing ? null : field("Collection code", codeInput),
          field("Sort order", sortInput),
          field("Start date", startInput),
          field("End date", endInput),
          field("English title *", enName),
          field("Chinese title (中文)", zhName),
          field("English description", enDesc, true),
          field("Chinese description", zhDesc, true),
          field("Visibility", el("label", { class: "ln-cms-check" }, [activeInput, "Active"]), true)
        ])
      ],
      onSave: function (ctx) {
        var translations = buildTranslations(enName.value, enDesc.value, zhName.value, zhDesc.value);
        if (!translations.length) throw new Error("Collection title is required");
        var payload = {
          start_date: nullable(startInput.value),
          end_date: nullable(endInput.value),
          sort_order: Number(sortInput.value || 0),
          is_active: activeInput.checked,
          translations: translations
        };
        var req;
        if (existing) {
          req = request("/admin/special-collections/" + encodeURIComponent(existing.id), { method: "PATCH", body: payload });
        } else {
          var rawColCode = codeInput.value.trim().toLowerCase();
          if (!rawColCode) throw new Error("Collection code is required");
          if (!/^[a-z0-9][a-z0-9-]{1,46}$/.test(rawColCode)) {
            throw new Error("Collection code must use only lowercase letters, numbers, and hyphens (2–47 characters).");
          }
          payload.collection_code = rawColCode;
          req = request("/admin/special-collections", { method: "POST", body: payload });
        }
        return req.then(function () {
          toast("Collection saved");
          ctx.close(true);
          return refreshContent();
        });
      }
    });
  }

  function openSpecialItemModal(existing) {
    request("/admin/special-collections?include_deleted=false").then(function (collections) {
      if (!collections || !collections.length) {
        toast("Create a special collection first", "error");
        return;
      }
      var en = findTranslation(existing && existing.translations, "en");
      var zh = findTranslation(existing && existing.translations, "zh-Hans");
      var colOptions = collections.map(function (c) {
        var label = findTranslation(c.translations, "en").name || c.collection_code;
        return { value: c.id, label: label + " (" + c.collection_code + ")" };
      });
      var codeInput = existing ? null : inputControl("text", "item_code", "", { placeholder: "e.g. ube-toast" });
      var colSelect = selectControl("collection_id", colOptions, existing ? existing.collection_id : collections[0].id);
      var statusSelect = selectControl("availability_status", [
        { value: "available", label: "Available" },
        { value: "on_request", label: "On request" },
        { value: "unavailable", label: "Unavailable" },
        { value: "discontinued", label: "Discontinued" }
      ], existing ? existing.availability_status : "available");
      var sortInput = inputControl("number", "sort_order", existing ? existing.sort_order : 0, { min: "0" });
      var defPrice = inputControl("number", "default_price", existing && existing.default_price !== null ? existing.default_price : "", { step: "0.01", min: "0.01" });
      var defCurr = selectControl("default_currency_code", [
        { value: "", label: "None" },
        { value: "CNY", label: "CNY" },
        { value: "SGD", label: "SGD" }
      ], existing && existing.default_currency_code ? existing.default_currency_code : "");
      var enName = inputControl("text", "en_name", en.name || "");
      var enDesc = textareaControl("en_desc", en.description || "");
      var zhName = inputControl("text", "zh_name", zh.name || "");
      var zhDesc = textareaControl("zh_desc", zh.description || "");
      var imgField = imageUploadField(existing ? existing.image_url : "");
      if (!existing) wireSlugAutoFill(enName, codeInput, 63);

      var body = [
        el("div", { class: "ln-cms-grid" }, [
          existing ? null : field("Special item code", codeInput),
          field("Collection", colSelect),
          field("Status", statusSelect),
          field("Sort order", sortInput),
          field("Default price (optional)", defPrice),
          field("Default currency", defCurr),
          field("English name *", enName),
          field("Chinese name (中文)", zhName),
          field("English description", enDesc, true),
          field("Chinese description", zhDesc, true),
          imgField
        ])
      ];
      if (existing) {
        var spPricePanel = renderPriceAvailabilitySubpanel("special", existing.id, currentBranch());
        if (spPricePanel) body.push(spPricePanel);
      }

      openModal({
        title: existing ? "Edit Special Item" : "Add Special Item",
        wide: Boolean(existing),
        body: body,
        onSave: function (ctx) {
          var translations = buildTranslations(enName.value, enDesc.value, zhName.value, zhDesc.value);
          if (!translations.length) throw new Error("Item name is required");
          var hasPrice = defPrice.value !== "" && defPrice.value !== null;
          var hasCurr = Boolean(defCurr.value);
          if (hasPrice !== hasCurr) throw new Error("Default price and currency must be set together");
          var payload = {
            collection_id: colSelect.value,
            availability_status: statusSelect.value,
            sort_order: Number(sortInput.value || 0),
            default_price: hasPrice ? Number(defPrice.value) : null,
            default_currency_code: hasCurr ? defCurr.value : null,
            image_url: imgField.getUrl(),
            translations: translations
          };
          var req;
          if (existing) {
            req = request("/admin/special-items/" + encodeURIComponent(existing.id), { method: "PATCH", body: payload });
          } else {
            payload.item_code = codeInput.value.trim().toLowerCase();
            if (!payload.item_code) throw new Error("Item code is required");
            req = request("/admin/special-items", { method: "POST", body: payload });
          }
          return req.then(function () {
            toast("Special saved (homepage syncs automatically)");
            ctx.close(true);
            return refreshContent();
          });
        }
      });
    }).catch(function (err) { toast(err.message, "error"); });
  }

  /* -------- Gallery Editor -------- */
  function openGalleryModal(existing) {
    var enTr = (existing && Array.isArray(existing.translations) ? existing.translations.filter(function (t) { return t.language_code === "en"; })[0] : null) || {};
    var zhTr = (existing && Array.isArray(existing.translations) ? existing.translations.filter(function (t) { return t.language_code === "zh-Hans"; })[0] : null) || {};
    var catSelect = selectControl("category_code", [
      { value: "room", label: "Room" },
      { value: "dish", label: "Dish" },
      { value: "kitchen", label: "Kitchen" },
      { value: "brand", label: "Brand" },
      { value: "event", label: "Event" },
      { value: "other", label: "Other" }
    ], existing ? existing.category_code : "room");
    var sortInput = inputControl("number", "sort_order", existing ? existing.sort_order : 0, { min: "0" });
    var pubCheck = inputControl("checkbox", "is_published", existing ? existing.is_published : true);
    var enAlt = inputControl("text", "en_alt", enTr.alt_text || (existing && existing.alt_text) || "");
    var enCap = inputControl("text", "en_caption", enTr.caption || "");
    var zhAlt = inputControl("text", "zh_alt", zhTr.alt_text || "");
    var zhCap = inputControl("text", "zh_caption", zhTr.caption || "");
    var imgField = imageUploadField(existing ? existing.image_url : "");

    openModal({
      title: existing ? "Edit Gallery Photo" : "Add Gallery Photo",
      body: [
        el("div", { class: "ln-cms-grid" }, [
          field("Category", catSelect),
          field("Sort order", sortInput),
          field("Visibility", el("label", { class: "ln-cms-check" }, [pubCheck, "Published"]), true),
          field("English alt text *", enAlt),
          field("Chinese alt text", zhAlt),
          field("English caption", enCap),
          field("Chinese caption", zhCap),
          imgField
        ])
      ],
      onSave: function (ctx) {
        var url = imgField.getUrl();
        if (!url) throw new Error("Upload an image or provide an image URL");
        var translations = [];
        if (enAlt.value.trim()) translations.push({ language_code: "en", alt_text: enAlt.value.trim(), caption: nullable(enCap.value) });
        if (zhAlt.value.trim()) translations.push({ language_code: "zh-Hans", alt_text: zhAlt.value.trim(), caption: nullable(zhCap.value) });
        var payload = {
          restaurant_id: existing ? existing.restaurant_id : null,
          image_url: url,
          alt_text: nullable(enAlt.value) || nullable(zhAlt.value) || "Little Nonya gallery photo",
          category_code: catSelect.value,
          sort_order: Number(sortInput.value || 0),
          is_published: pubCheck.checked,
          translations: translations
        };
        var req = existing
          ? request("/admin/gallery/" + encodeURIComponent(existing.id), { method: "PATCH", body: payload })
          : request("/admin/gallery", { method: "POST", body: payload });
        return req.then(function () {
          toast("Gallery photo saved");
          ctx.close(true);
          return refreshContent();
        });
      }
    });
  }

  function openCreateBranchModal() {
    var codeIn = inputControl("text", "branch_code", "shanghai-cn", { placeholder: "e.g. shanghai-cn" });
    var nameIn = inputControl("text", "branch_name", "Little Nonya Shanghai");
    var countrySel = selectControl("country_code", [
      { value: "CN", label: "China (CN · CNY · Asia/Shanghai)" },
      { value: "SG", label: "Singapore (SG · SGD · Asia/Singapore)" }
    ], "CN");
    var cityIn = inputControl("text", "city", "Shanghai");
    var addrIn = textareaControl("address", "");
    var phoneIn = inputControl("text", "phone", "");
    var emailIn = inputControl("email", "email", "");

    openModal({
      title: "Create Restaurant Branch",
      body: [
        el("div", { class: "ln-cms-grid" }, [
          field("Branch code (lowercase slug) *", codeIn),
          field("Country / Currency *", countrySel),
          field("Branch name *", nameIn),
          field("City", cityIn),
          field("Address", addrIn, true),
          field("Phone", phoneIn),
          field("Email", emailIn)
        ])
      ],
      onSave: function (ctx) {
        var cc = countrySel.value;
        var payload = {
          branch_code: codeIn.value.trim().toLowerCase(),
          branch_name: nameIn.value.trim(),
          country_code: cc,
          currency_code: cc === "CN" ? "CNY" : "SGD",
          timezone_name: cc === "CN" ? "Asia/Shanghai" : "Asia/Singapore",
          city: nullable(cityIn.value),
          address: nullable(addrIn.value),
          phone: nullable(phoneIn.value),
          email: nullable(emailIn.value),
          is_active: true
        };
        if (!payload.branch_code || !payload.branch_name) throw new Error("Branch code and name are required");
        return request("/admin/restaurants", { method: "POST", body: payload }).then(function (created) {
          state.branches.push(created);
          state.branchId = created.id;
          if (api && api.setBranchPreference) api.setBranchPreference(created.id);
          toast("Branch created");
          ctx.close(true);
          window.location.reload();
        });
      }
    });
  }

  /* -------- Restaurant Info / Hours / Social Editors -------- */
  function openBranchInfoModal() {
    var b = currentBranch();
    if (!b) { toast("Select a branch first", "error"); return; }
    var nameIn = inputControl("text", "branch_name", b.branch_name || "");
    var cityIn = inputControl("text", "city", b.city || "");
    var addrIn = textareaControl("address", b.address || "");
    var phoneIn = inputControl("text", "phone", b.phone || "");
    var waIn = inputControl("text", "whatsapp", b.whatsapp || "");
    var emailIn = inputControl("email", "email", b.email || "");
    var activeIn = inputControl("checkbox", "is_active", b.is_active !== false);

    openModal({
      title: "Edit Branch Information · " + b.branch_code + " (" + b.country_code + ")",
      body: [
        el("div", { class: "ln-cms-grid" }, [
          field("Branch name *", nameIn),
          field("City", cityIn),
          field("Address", addrIn, true),
          field("Phone", phoneIn),
          field("WhatsApp", waIn),
          field("Email", emailIn),
          field("Visibility", el("label", { class: "ln-cms-check" }, [activeIn, "Active"]), true)
        ])
      ],
      onSave: function (ctx) {
        return request("/admin/restaurants/" + encodeURIComponent(b.id), {
          method: "PATCH",
          body: {
            branch_name: nameIn.value.trim(),
            city: nullable(cityIn.value),
            address: nullable(addrIn.value),
            phone: nullable(phoneIn.value),
            whatsapp: nullable(waIn.value),
            email: nullable(emailIn.value),
            is_active: activeIn.checked
          }
        }).then(function (updated) {
          state.branches = state.branches.map(function (row) { return row.id === updated.id ? updated : row; });
          toast("Branch info updated");
          ctx.close(true);
          return refreshContent();
        });
      }
    });
  }

  function openOpeningHoursModal() {
    var b = currentBranch();
    if (!b) { toast("Select a branch first", "error"); return; }
    var days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
    request("/admin/restaurants/" + encodeURIComponent(b.id) + "/opening-hours").then(function (rows) {
      var byDay = {};
      (rows || []).forEach(function (r) {
        if (!byDay[r.day_of_week]) byDay[r.day_of_week] = r;
      });
      var controls = [];
      var list = el("div", {}, days.map(function (label, idx) {
        var day = idx + 1;
        var existing = byDay[day];
        var closed = inputControl("checkbox", "closed_" + day, existing ? existing.is_closed : false);
        var opens = inputControl("time", "opens_" + day, existing && existing.opens_at ? String(existing.opens_at).slice(0, 5) : "11:00");
        var closes = inputControl("time", "closes_" + day, existing && existing.closes_at ? String(existing.closes_at).slice(0, 5) : "21:30");
        var nextDay = inputControl("checkbox", "next_" + day, existing ? existing.closes_next_day : false);
        var sync = function () { opens.disabled = closed.checked; closes.disabled = closed.checked; nextDay.disabled = closed.checked; };
        closed.addEventListener("change", sync);
        sync();
        controls.push({ day: day, closed: closed, opens: opens, closes: closes, nextDay: nextDay, validFrom: existing ? existing.valid_from : today() });
        return el("div", { class: "ln-cms-hours-row" }, [
          el("strong", { text: label }),
          el("label", { class: "ln-cms-check" }, [closed, "Closed"]),
          opens,
          closes,
          el("label", { class: "ln-cms-check" }, [nextDay, "Next day"])
        ]);
      }));
      openModal({
        title: "Opening Hours · " + b.branch_name,
        wide: true,
        body: [list],
        onSave: function (ctx) {
          var hours = controls.map(function (c) {
            if (c.closed.checked) {
              return { day_of_week: c.day, is_closed: true, opens_at: null, closes_at: null, closes_next_day: false, valid_from: c.validFrom };
            }
            return {
              day_of_week: c.day,
              is_closed: false,
              opens_at: c.opens.value + ":00",
              closes_at: c.closes.value + ":00",
              closes_next_day: c.nextDay.checked,
              valid_from: c.validFrom
            };
          });
          return request("/admin/restaurants/" + encodeURIComponent(b.id) + "/opening-hours", {
            method: "PUT",
            body: { hours: hours }
          }).then(function () {
            toast("Opening hours saved");
            ctx.close(true);
            return refreshContent();
          });
        }
      });
    }).catch(function (err) { toast(err.message, "error"); });
  }

  function openSocialLinksModal() {
    var b = currentBranch();
    if (!b) { toast("Select a branch first", "error"); return; }
    var list = el("div", { class: "ln-cms-history-list" });
    var platSelect = selectControl("platform", [
      { value: "wechat", label: "WeChat" },
      { value: "whatsapp", label: "WhatsApp" },
      { value: "instagram", label: "Instagram" },
      { value: "facebook", label: "Facebook" },
      { value: "dianping", label: "Dianping" },
      { value: "google_reviews", label: "Google Reviews" },
      { value: "xiaohongshu", label: "Xiaohongshu" },
      { value: "other", label: "Other" }
    ], "instagram");
    var urlInput = inputControl("url", "url", "", { placeholder: "https://..." });
    var sortInput = inputControl("number", "sort_order", 0, { min: "0" });

    function loadLinks() {
      clear(list);
      request("/admin/restaurants/" + encodeURIComponent(b.id) + "/social-links").then(function (rows) {
        if (!rows || !rows.length) {
          list.appendChild(el("span", { class: "ln-cms-inbox-meta", text: "No social links yet." }));
          return;
        }
        rows.forEach(function (r) {
          list.appendChild(el("div", { class: "ln-cms-history-row" }, [
            el("span", { text: r.platform + " · " + r.url }),
            el("button", {
              type: "button",
              class: "ln-cms-btn ln-cms-btn-danger ln-cms-btn-sm",
              text: "Remove",
              onclick: function () {
                request("/admin/social-links/" + encodeURIComponent(r.id), { method: "DELETE" }).then(function () {
                  toast("Link removed");
                  loadLinks();
                  refreshContent();
                }).catch(function (err) { toast(err.message, "error"); });
              }
            })
          ]));
        });
      }).catch(function (err) { toast(err.message, "error"); });
    }

    var addBtn = el("button", {
      type: "button",
      class: "ln-cms-btn ln-cms-btn-sm",
      text: "+ Add link",
      onclick: function () {
        if (!urlInput.value.trim()) { toast("Enter an https:// URL", "error"); return; }
        request("/admin/restaurants/" + encodeURIComponent(b.id) + "/social-links", {
          method: "POST",
          body: { platform: platSelect.value, url: urlInput.value.trim(), sort_order: Number(sortInput.value || 0), is_active: true }
        }).then(function () {
          urlInput.value = "";
          toast("Social link saved");
          loadLinks();
          refreshContent();
        }).catch(function (err) { toast(err.message, "error"); });
      }
    });

    loadLinks();
    openModal({
      title: "Social Links · " + b.branch_name,
      wide: true,
      hideFooter: false,
      cancelLabel: "Close",
      body: [
        list,
        el("div", { class: "ln-cms-subpanel" }, [
          el("h3", { text: "Add social link" }),
          el("div", { class: "ln-cms-upload-row" }, [platSelect, urlInput, sortInput, addBtn])
        ])
      ]
    });
  }

  /* -------- Enquiries & Feedback Modal -------- */
  function openInboxModal() {
    var activeTab = "enquiries";
    var filterMode = "all"; // all | date | month | year
    var filterValue = "";
    var sortOrder = "desc"; // desc (new to old) | asc (old to new)
    var page = 1;
    var pageSize = 10;
    var expandedId = null;

    var controlsHost = el("div", { class: "ln-inbox-toolbar" });
    var bodyHost = el("div", {}, el("p", { text: "Loading…" }));
    var pagerHost = el("div", { class: "ln-inbox-pager" });
    var enqTab = el("button", { type: "button", "aria-pressed": "true", text: "Enquiries" });
    var fbTab = el("button", { type: "button", "aria-pressed": "false", text: "Feedback" });

    var modal = openModal({
      title: "Enquiries & Feedback",
      wide: true,
      cancelLabel: "Close",
      body: [
        el("div", { class: "ln-cms-tabs", style: "margin-bottom:10px" }, [enqTab, fbTab]),
        controlsHost,
        bodyHost,
        pagerHost
      ]
    });

    var cache = { enquiries: [], feedback: [] };

    function itemDateStr(item) {
      return String(item && item.created_at || "").slice(0, 10);
    }

    function itemDisplayDate(item) {
      var raw = String(item && item.created_at || "");
      return raw ? raw.slice(0, 16).replace("T", " ") : "—";
    }

    function availableYears(rows) {
      var set = {};
      set[String(new Date().getFullYear())] = true;
      (rows || []).forEach(function (r) {
        var y = itemDateStr(r).slice(0, 4);
        if (/^\d{4}$/.test(y)) set[y] = true;
      });
      return Object.keys(set).sort().reverse();
    }

    function filteredAndSorted(rows) {
      var list = (rows || []).filter(function (item) {
        if (filterMode === "all" || !filterValue) return true;
        var d = itemDateStr(item);
        if (filterMode === "date") return d === filterValue;
        if (filterMode === "month") return d.slice(0, 7) === filterValue;
        if (filterMode === "year") return d.slice(0, 4) === filterValue;
        return true;
      });
      list.sort(function (a, b) {
        var ta = Date.parse(a && a.created_at || 0) || 0;
        var tb = Date.parse(b && b.created_at || 0) || 0;
        return sortOrder === "asc" ? (ta - tb) : (tb - ta);
      });
      return list;
    }

    function renderToolbar(allRows) {
      clear(controlsHost);
      var modeSel = selectControl("filter_mode", [
        { value: "all", label: "All dates" },
        { value: "date", label: "By Date" },
        { value: "month", label: "By Month" },
        { value: "year", label: "By Year" }
      ], filterMode);
      modeSel.addEventListener("change", function () {
        filterMode = modeSel.value;
        filterValue = "";
        page = 1;
        expandedId = null;
        if (filterMode === "year") {
          var yrs = availableYears(allRows);
          filterValue = yrs[0] || "";
        }
        render();
      });

      var valControl = null;
      if (filterMode === "date") {
        valControl = inputControl("date", "filter_value", filterValue);
        valControl.addEventListener("change", function () {
          filterValue = valControl.value;
          page = 1;
          expandedId = null;
          render();
        });
      } else if (filterMode === "month") {
        valControl = inputControl("month", "filter_value", filterValue);
        valControl.addEventListener("change", function () {
          filterValue = valControl.value;
          page = 1;
          expandedId = null;
          render();
        });
      } else if (filterMode === "year") {
        var yearOpts = availableYears(allRows).map(function (y) { return { value: y, label: y }; });
        valControl = selectControl("filter_value", yearOpts, filterValue || (yearOpts[0] && yearOpts[0].value) || "");
        if (!filterValue && valControl.value) filterValue = valControl.value;
        valControl.addEventListener("change", function () {
          filterValue = valControl.value;
          page = 1;
          expandedId = null;
          render();
        });
      }

      var sortSel = selectControl("sort_order", [
        { value: "desc", label: "Newest to oldest" },
        { value: "asc", label: "Oldest to newest" }
      ], sortOrder);
      sortSel.addEventListener("change", function () {
        sortOrder = sortSel.value;
        page = 1;
        render();
      });

      var sizeSel = selectControl("page_size", [
        { value: "10", label: "10 / page" },
        { value: "25", label: "25 / page" },
        { value: "50", label: "50 / page" }
      ], String(pageSize));
      sizeSel.addEventListener("change", function () {
        pageSize = Number(sizeSel.value || 10);
        page = 1;
        render();
      });

      controlsHost.appendChild(el("span", { class: "ln-inbox-toolbar-label", text: "Filter:" }));
      controlsHost.appendChild(modeSel);
      if (valControl) controlsHost.appendChild(valControl);
      controlsHost.appendChild(el("span", { class: "ln-inbox-toolbar-label", style: "margin-left:8px", text: "Sort:" }));
      controlsHost.appendChild(sortSel);
      controlsHost.appendChild(sizeSel);
      if (filterMode !== "all" || filterValue) {
        controlsHost.appendChild(el("button", {
          type: "button",
          class: "ln-cms-btn ln-cms-btn-ghost ln-cms-btn-sm",
          text: "Clear",
          onclick: function () {
            filterMode = "all";
            filterValue = "";
            page = 1;
            expandedId = null;
            render();
          }
        }));
      }
    }

    function renderPager(total, totalPages) {
      clear(pagerHost);
      var startIdx = total ? ((page - 1) * pageSize + 1) : 0;
      var endIdx = Math.min(page * pageSize, total);
      pagerHost.appendChild(el("span", { text: "Showing " + startIdx + "–" + endIdx + " of " + total }));
      var prevBtn = el("button", {
        type: "button",
        class: "ln-cms-btn ln-cms-btn-ghost ln-cms-btn-sm",
        text: "Prev",
        disabled: page <= 1,
        onclick: function () {
          if (page > 1) { page -= 1; expandedId = null; render(); }
        }
      });
      var nextBtn = el("button", {
        type: "button",
        class: "ln-cms-btn ln-cms-btn-ghost ln-cms-btn-sm",
        text: "Next",
        disabled: page >= totalPages,
        onclick: function () {
          if (page < totalPages) { page += 1; expandedId = null; render(); }
        }
      });
      pagerHost.appendChild(el("div", { class: "ln-inbox-pager-controls" }, [
        prevBtn,
        el("span", { text: "Page " + page + " / " + totalPages }),
        nextBtn
      ]));
    }

    function render() {
      enqTab.setAttribute("aria-pressed", activeTab === "enquiries" ? "true" : "false");
      fbTab.setAttribute("aria-pressed", activeTab === "feedback" ? "true" : "false");
      var source = activeTab === "enquiries" ? cache.enquiries : cache.feedback;
      renderToolbar(source);
      var filtered = filteredAndSorted(source);
      var total = filtered.length;
      var totalPages = Math.max(1, Math.ceil(total / pageSize));
      if (page > totalPages) page = totalPages;
      var slice = filtered.slice((page - 1) * pageSize, page * pageSize);

      clear(bodyHost);
      if (!slice.length) {
        bodyHost.appendChild(el("p", {
          class: "ln-cms-inbox-meta",
          text: activeTab === "enquiries" ? "No enquiries match the selected filter." : "No feedback matches the selected filter."
        }));
        renderPager(0, 1);
        return;
      }

      var thead = el("thead", {}, el("tr", {}, (
        activeTab === "enquiries"
          ? ["Date", "Name", "Email", "Phone", "Message", "Status", "Action"]
          : ["Date", "Name", "Rating", "Feedback", "Status", "Action"]
      ).map(function (h) { return el("th", { text: h }); })));

      var tbody = el("tbody");
      var colSpan = activeTab === "enquiries" ? 7 : 6;

      slice.forEach(function (item) {
        var isOpen = expandedId === item.id;
        var toggleBtn = el("button", {
          type: "button",
          class: "ln-cms-btn ln-cms-btn-sm" + (isOpen ? " ln-cms-btn-ghost" : ""),
          text: isOpen ? "Hide" : "View",
          onclick: function () {
            expandedId = isOpen ? null : item.id;
            render();
          }
        });

        if (activeTab === "enquiries") {
          tbody.appendChild(el("tr", { class: "ln-inbox-row" }, [
            el("td", { class: "ln-inbox-cell-nowrap", text: itemDisplayDate(item) }),
            el("td", { text: item.customer_name || "—" }),
            el("td", { text: item.email || "—" }),
            el("td", { class: "ln-inbox-cell-nowrap", text: item.phone || "—" }),
            el("td", { class: "ln-inbox-cell-msg", title: item.customer_message || "", text: item.customer_message || "—" }),
            el("td", {}, el("span", { class: "ln-inbox-badge", text: item.status || "pending" })),
            el("td", { class: "ln-inbox-cell-nowrap" }, toggleBtn)
          ]));
          if (isOpen) {
            var statusSel = selectControl("status", ["pending", "confirmed", "declined", "cancelled", "completed"].map(function (s) {
              return { value: s, label: s };
            }), item.status);
            var notes = textareaControl("admin_notes", item.admin_notes || "", { placeholder: "Internal notes" });
            var saveBtn = el("button", {
              type: "button",
              class: "ln-cms-btn ln-cms-btn-sm",
              text: "Save",
              onclick: function () {
                saveBtn.disabled = true;
                request("/admin/inbox/enquiries/" + encodeURIComponent(item.id), {
                  method: "PATCH",
                  body: { status: statusSel.value, admin_notes: notes.value }
                }).then(function () {
                  toast("Enquiry updated");
                  saveBtn.disabled = false;
                  item.status = statusSel.value;
                  item.admin_notes = notes.value;
                  render();
                }).catch(function (err) {
                  saveBtn.disabled = false;
                  toast(err.message, "error");
                });
              }
            });
            tbody.appendChild(el("tr", { class: "ln-inbox-detail-row" }, [
              el("td", { colspan: String(colSpan) }, [
                el("p", { class: "ln-inbox-detail-msg", text: item.customer_message || "" }),
                el("div", { class: "ln-cms-inbox-actions" }, [statusSel, saveBtn, notes])
              ])
            ]));
          }
        } else {
          tbody.appendChild(el("tr", { class: "ln-inbox-row" }, [
            el("td", { class: "ln-inbox-cell-nowrap", text: itemDisplayDate(item) }),
            el("td", { text: item.customer_name || "Anonymous" }),
            el("td", { class: "ln-inbox-cell-nowrap", text: (item.rating || "—") + "/5" }),
            el("td", { class: "ln-inbox-cell-msg", title: item.feedback_message || "", text: item.feedback_message || "—" }),
            el("td", {}, el("span", { class: "ln-inbox-badge", text: item.publication_status || "hidden" })),
            el("td", { class: "ln-inbox-cell-nowrap" }, toggleBtn)
          ]));
          if (isOpen) {
            var fbStatusSel = selectControl("publication_status", ["hidden", "published", "archived"].map(function (s) {
              return { value: s, label: s };
            }), item.publication_status);
            var resp = textareaControl("admin_response", item.admin_response || "", { placeholder: "Admin response" });
            var fbSaveBtn = el("button", {
              type: "button",
              class: "ln-cms-btn ln-cms-btn-sm",
              text: "Save",
              onclick: function () {
                fbSaveBtn.disabled = true;
                request("/admin/inbox/feedback/" + encodeURIComponent(item.id), {
                  method: "PATCH",
                  body: { publication_status: fbStatusSel.value, admin_response: resp.value }
                }).then(function () {
                  toast("Feedback updated");
                  fbSaveBtn.disabled = false;
                  item.publication_status = fbStatusSel.value;
                  item.admin_response = resp.value;
                  render();
                }).catch(function (err) {
                  fbSaveBtn.disabled = false;
                  toast(err.message, "error");
                });
              }
            });
            tbody.appendChild(el("tr", { class: "ln-inbox-detail-row" }, [
              el("td", { colspan: String(colSpan) }, [
                el("p", { class: "ln-inbox-detail-msg", text: item.feedback_message || "" }),
                el("div", { class: "ln-cms-inbox-actions" }, [fbStatusSel, fbSaveBtn, resp])
              ])
            ]));
          }
        }
      });

      bodyHost.appendChild(el("div", { class: "ln-inbox-table-wrap" }, [
        el("table", { class: "ln-inbox-table" }, [thead, tbody])
      ]));
      renderPager(total, totalPages);
    }

    function loadInbox() {
      request("/admin/inbox?limit=200").then(function (data) {
        cache = data || { enquiries: [], feedback: [] };
        enqTab.textContent = "Enquiries (" + cache.enquiries.length + ")";
        fbTab.textContent = "Feedback (" + cache.feedback.length + ")";
        render();
      }).catch(function (err) {
        clear(bodyHost);
        bodyHost.appendChild(el("div", { class: "ln-cms-notice ln-cms-notice-error", text: err.message || "Unable to load inbox" }));
      });
    }

    enqTab.addEventListener("click", function () { activeTab = "enquiries"; page = 1; expandedId = null; render(); });
    fbTab.addEventListener("click", function () { activeTab = "feedback"; page = 1; expandedId = null; render(); });
    loadInbox();
    return modal;
  }

  /* -------- Inject Inline Controls on Active Page -------- */
  function removeInjectedControls() {
    document.querySelectorAll(".ln-cms-strip, .ln-cms-card-actions, .ln-cms-section-actions, .ln-cms-archived-panel, .ln-cms-branch-notice").forEach(function (n) {
      n.remove();
    });
  }

  function injectMenuControls(token) {
    if (!can("menu.manage")) return;
    var hero = document.querySelector("main .page-hero .wrap") || document.querySelector("main");
    if (!hero) return;
    var archivedBtn = el("button", {
      type: "button",
      class: "ln-cms-btn ln-cms-btn-ghost",
      text: state.showArchived ? "Hide archived" : "Show archived",
      onclick: function () { state.showArchived = !state.showArchived; injectPageControls(); }
    });
    hero.appendChild(el("div", { class: "ln-cms-strip" }, [
      el("span", { class: "ln-cms-strip-label", text: "Menu CMS" }),
      el("button", { type: "button", class: "ln-cms-btn", text: "+ Add category", onclick: function () { openCategoryModal(null); } }),
      el("button", { type: "button", class: "ln-cms-btn", text: "+ Add dish", onclick: function () { openMenuItemModal(null); } }),
      archivedBtn
    ]));

    Promise.all([
      request("/admin/menu/categories?include_deleted=true"),
      request("/admin/menu/items?include_deleted=true")
    ]).then(function (results) {
      if (!state.editing || token !== state.injectToken) return;
      var cats = results[0] || [];
      var items = results[1] || [];
      var catById = {};
      var itemById = {};
      cats.forEach(function (c) { catById[c.id] = c; });
      items.forEach(function (i) { itemById[i.id] = i; });
      state.menuCatById = catById;
      state.menuItemById = itemById;

      document.querySelectorAll("[data-ln-section-kind='menu-category']").forEach(function (section) {
        var id = section.getAttribute("data-ln-section-id");
        var cat = catById[id];
        var h2 = section.querySelector("h2");
        if (!cat || !h2) return;
        h2.querySelectorAll(".ln-cms-section-actions").forEach(function (n) { n.remove(); });
        h2.appendChild(el("span", { class: "ln-cms-section-actions" }, [
          el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-ghost ln-cms-btn-sm", text: "Edit category", onclick: function () { openCategoryModal(cat); } }),
          el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-danger ln-cms-btn-sm",
            text: "Archive",
            onclick: function () {
              request("/admin/menu/categories/" + encodeURIComponent(cat.id), { method: "DELETE" }).then(function () {
                toast("Category archived");
                return refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          })
        ]));
      });

      document.querySelectorAll(".menu-card[data-ln-kind='menu-item']").forEach(function (card) {
        var id = card.getAttribute("data-ln-entity-id");
        var item = itemById[id];
        var body = card.querySelector(".body");
        if (!item || !body) return;
        body.querySelectorAll(".ln-cms-card-actions").forEach(function (n) { n.remove(); });
        body.appendChild(el("div", { class: "ln-cms-card-actions" }, [
          el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-sm", text: "Edit dish", onclick: function () { openMenuItemModal(item); } }),
          el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-danger ln-cms-btn-sm",
            text: "Archive",
            onclick: function () {
              request("/admin/menu/items/" + encodeURIComponent(item.id), { method: "DELETE" }).then(function () {
                toast("Dish archived");
                return refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          })
        ]));
      });

      if (state.showArchived) {
        hero.querySelectorAll(".ln-cms-archived-panel").forEach(function (n) { n.remove(); });
        var archivedCats = cats.filter(function (c) { return Boolean(c.deleted_at); });
        var archivedItems = items.filter(function (i) { return Boolean(i.deleted_at); });
        var panel = el("section", { class: "wrap ln-cms-archived-panel ln-cms-subpanel" }, [
          el("h3", { text: "Archived menu records" }),
          (!archivedCats.length && !archivedItems.length) ? el("p", { class: "ln-cms-inbox-meta", text: "Nothing archived." }) : null
        ]);
        archivedCats.forEach(function (c) {
          panel.appendChild(el("div", { class: "ln-cms-history-row" }, [
            el("span", { text: "Category: " + (findTranslation(c.translations, "en").name || c.category_code) }),
            el("button", {
              type: "button",
              class: "ln-cms-btn ln-cms-btn-sm",
              text: "Restore",
              onclick: function () {
                request("/admin/menu/categories/" + encodeURIComponent(c.id) + "/restore", { method: "POST" }).then(function () {
                  toast("Category restored");
                  return refreshContent();
                }).catch(function (err) { toast(err.message, "error"); });
              }
            })
          ]));
        });
        archivedItems.forEach(function (i) {
          panel.appendChild(el("div", { class: "ln-cms-history-row" }, [
            el("span", { text: "Dish: " + (findTranslation(i.translations, "en").name || i.item_code) }),
            el("button", {
              type: "button",
              class: "ln-cms-btn ln-cms-btn-sm",
              text: "Restore",
              onclick: function () {
                request("/admin/menu/items/" + encodeURIComponent(i.id) + "/restore", { method: "POST" }).then(function () {
                  toast("Dish restored");
                  return refreshContent();
                }).catch(function (err) { toast(err.message, "error"); });
              }
            })
          ]));
        });
        hero.appendChild(panel);
      }
    }).catch(function (err) { toast(err.message, "error"); });
  }

  function ensureDefaultSpecialCollection() {
    return request("/admin/special-collections?include_deleted=false").then(function (collections) {
      if (collections && collections.length) return collections[0];
      return request("/admin/special-collections", {
        method: "POST",
        body: {
          collection_code: "featured-specials",
          sort_order: 0,
          is_active: true,
          translations: [
            { language_code: "en", name: "Specials", description: null },
            { language_code: "zh-Hans", name: "特选", description: null }
          ]
        }
      });
    });
  }

  function openQuickSpecialModal(existing, staticMeta) {
    var en = findTranslation(existing && existing.translations, "en");
    var zh = findTranslation(existing && existing.translations, "zh-Hans");
    var enName = inputControl("text", "en_name", (staticMeta && staticMeta.enName) || en.name || "", { placeholder: "e.g. Pandan Kaya Cake", required: true });
    var zhName = inputControl("text", "zh_name", (staticMeta && staticMeta.zhName) || zh.name || "", { placeholder: "例如 香兰咖椰蛋糕" });
    var enDesc = textareaControl("en_desc", (staticMeta && staticMeta.enDesc) || en.description || "", { placeholder: "Short description" });
    var zhDesc = textareaControl("zh_desc", (staticMeta && staticMeta.zhDesc) || zh.description || "", { placeholder: "简短描述" });
    var initialOrder = existing && Number(existing.sort_order) === 2 ? "2" : "1";
    var sortSelect = selectControl("sort_order", [
      { value: "1", label: "1 (First on homepage)" },
      { value: "2", label: "2 (Second on homepage)" }
    ], initialOrder);
    var endDateInput = inputControl("date", "end_date", existing && existing.end_date ? String(existing.end_date).slice(0, 10) : "");
    var imgField = imageUploadField((staticMeta && staticMeta.imageUrl) || (existing ? existing.image_url : ""));

    openModal({
      title: existing || staticMeta ? "Edit Special" : "Create New Special",
      body: [
        el("div", { class: "ln-cms-grid" }, [
          field("Title (English) *", enName),
          field("Title (中文)", zhName),
          field("Description (English)", enDesc, true),
          field("Description (中文)", zhDesc, true),
          imgField,
          field("Display order (max 2 on homepage)", sortSelect),
          field("End date (optional — closes after this date)", endDateInput)
        ])
      ],
      onSave: function (ctx) {
        var translations = buildTranslations(enName.value, enDesc.value, zhName.value, zhDesc.value);
        if (!translations.length) throw new Error("Title is required");
        var saveWithCollection = function (collectionId) {
          var payload = {
            collection_id: collectionId,
            availability_status: existing ? existing.availability_status : "available",
            sort_order: Number(sortSelect.value || 1),
            end_date: nullable(endDateInput.value),
            default_price: existing ? existing.default_price : null,
            default_currency_code: existing ? existing.default_currency_code : null,
            image_url: imgField.getUrl(),
            translations: translations
          };
          if (existing) {
            return request("/admin/special-items/" + encodeURIComponent(existing.id), { method: "PATCH", body: payload });
          }
          var baseSlug = slugify(enName.value || zhName.value, 50) || "special";
          if (baseSlug.length < 2) baseSlug = "special";
          var suffix = "-" + Math.random().toString(36).slice(2, 6);
          payload.item_code = (baseSlug + suffix).slice(0, 62);
          return request("/admin/special-items", { method: "POST", body: payload });
        };
        var chain = existing
          ? saveWithCollection(existing.collection_id)
          : ensureDefaultSpecialCollection().then(function (col) { return saveWithCollection(col.id); });
        return chain.then(function () {
          if (staticMeta && staticMeta.key) {
            return request("/admin/site/overrides/" + encodeURIComponent("specials:static:" + staticMeta.key), {
              method: "PUT",
              body: { text: "hidden" }
            }).then(function (entry) {
              state.overrides["specials:static:" + staticMeta.key] = entry;
            });
          }
        }).then(function () {
          toast(existing || staticMeta ? "Special updated (homepage synced)" : "Special created (homepage synced)");
          ctx.close(true);
          return refreshContent();
        });
      }
    });
  }

  function injectStaticSpecialActions() {
    [
      { key: "christmas", enName: "Christmas", zhName: "圣诞", imageUrl: "images/specials/christmas-poster.jpg" },
      { key: "purple", enName: "Ube Nyonya Flavor", zhName: "紫韵南洋", imageUrl: "images/specials/ube-poster.jpg" }
    ].forEach(function (meta) {
      var section = document.getElementById(meta.key);
      if (!section || section.hidden || section.getAttribute("data-ln-static-deleted") === "true") return;
      var h2 = section.querySelector("h2");
      if (!h2) return;
      var p = section.querySelector("p.lede") || section.querySelector("p:not(.eyebrow)");
      var desc = p ? p.textContent.replace(/\s+/g, " ").trim() : "";
      h2.appendChild(el("span", { class: "ln-cms-section-actions" }, [
        el("button", {
          type: "button",
          class: "ln-cms-btn ln-cms-btn-sm",
          text: "Edit",
          onclick: function () {
            openQuickSpecialModal(null, {
              key: meta.key,
              enName: meta.enName,
              zhName: meta.zhName,
              enDesc: desc,
              zhDesc: "",
              imageUrl: meta.imageUrl
            });
          }
        }),
        el("button", {
          type: "button",
          class: "ln-cms-btn ln-cms-btn-danger ln-cms-btn-sm",
          text: "Delete",
          onclick: function () {
            if (!window.confirm("Delete this special from the website and homepage?")) return;
            request("/admin/site/overrides/" + encodeURIComponent("specials:static:" + meta.key), {
              method: "PUT",
              body: { text: "hidden" }
            }).then(function (entry) {
              state.overrides["specials:static:" + meta.key] = entry;
              toast("Special deleted (removed from homepage)");
              return refreshContent();
            }).catch(function (err) { toast(err.message, "error"); });
          }
        })
      ]));
    });
  }

  function injectSpecialsControls(token) {
    if (!can("special.manage")) return;
    var hero = document.querySelector("main .page-hero .wrap") || document.querySelector("main");
    if (!hero) return;
    hero.appendChild(el("div", { class: "ln-cms-strip" }, [
      el("span", { class: "ln-cms-strip-label", text: "Specials" }),
      el("button", { type: "button", class: "ln-cms-btn", text: "+ Create new special", onclick: function () { openQuickSpecialModal(null); } })
    ]));

    injectStaticSpecialActions();

    Promise.all([
      request("/admin/special-collections?include_deleted=false"),
      request("/admin/special-items?include_deleted=false")
    ]).then(function (results) {
      if (!state.editing || token !== state.injectToken) return;
      var cols = results[0] || [];
      var items = results[1] || [];
      var colById = {};
      var itemById = {};
      cols.forEach(function (c) { colById[c.id] = c; });
      items.forEach(function (i) { itemById[i.id] = i; });
      state.specialItemById = itemById;

      document.querySelectorAll("[data-ln-section-kind='special-collection']").forEach(function (section) {
        var col = colById[section.getAttribute("data-ln-section-id")];
        var h2 = section.querySelector("h2");
        if (!col || !h2) return;
        h2.querySelectorAll(".ln-cms-section-actions").forEach(function (n) { n.remove(); });
        h2.appendChild(el("span", { class: "ln-cms-section-actions" }, [
          el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-ghost ln-cms-btn-sm", text: "Edit", onclick: function () { openSpecialCollectionModal(col); } }),
          el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-danger ln-cms-btn-sm",
            text: "Delete",
            onclick: function () {
              if (!window.confirm("Delete this specials section and all specials inside it? This cannot be undone.")) return;
              request("/admin/special-collections/" + encodeURIComponent(col.id), { method: "DELETE" }).then(function () {
                toast("Specials deleted");
                return refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          })
        ]));
      });

      document.querySelectorAll(".menu-card[data-ln-kind='special-item']").forEach(function (card) {
        var item = itemById[card.getAttribute("data-ln-entity-id")];
        var body = card.querySelector(".body");
        if (!item || !body) return;
        body.querySelectorAll(".ln-cms-card-actions").forEach(function (n) { n.remove(); });
        body.appendChild(el("div", { class: "ln-cms-card-actions" }, [
          el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-sm", text: "Edit", onclick: function () { openQuickSpecialModal(item); } }),
          el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-danger ln-cms-btn-sm",
            text: "Delete",
            onclick: function () {
              if (!window.confirm("Delete this special from the website and homepage? This cannot be undone.")) return;
              request("/admin/special-items/" + encodeURIComponent(item.id), { method: "DELETE" }).then(function () {
                toast("Special deleted (removed from homepage)");
                return refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          })
        ]));
      });
    }).catch(function (err) { toast(err.message, "error"); });
  }

  function injectGalleryControls(token) {
    if (!canAny(["gallery.manage", "menu.manage"])) return;
    var hero = document.querySelector("main .page-hero .wrap") || document.querySelector("main");
    if (!hero) return;
    hero.appendChild(el("div", { class: "ln-cms-strip" }, [
      el("span", { class: "ln-cms-strip-label", text: "Gallery CMS" }),
      el("button", { type: "button", class: "ln-cms-btn", text: "+ Add photo", onclick: function () { openGalleryModal(null); } })
    ]));

    var q = state.branchId ? "?restaurant_id=" + encodeURIComponent(state.branchId) : "";
    request("/admin/gallery" + q).then(function (rows) {
      if (!state.editing || token !== state.injectToken) return;
      var byId = {};
      (rows || []).forEach(function (r) { byId[r.id] = r; });
      state.galleryById = byId;
      document.querySelectorAll("figure[data-ln-gallery-id]").forEach(function (fig) {
        var item = byId[fig.getAttribute("data-ln-gallery-id")];
        if (!item) return;
        fig.querySelectorAll(".ln-cms-card-actions").forEach(function (n) { n.remove(); });
        fig.appendChild(el("div", { class: "ln-cms-card-actions" }, [
          el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-sm", text: "Edit", onclick: function () { openGalleryModal(item); } }),
          el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-danger ln-cms-btn-sm",
            text: "Delete",
            onclick: function () {
              if (!window.confirm("Delete this gallery photo from the website?")) return;
              request("/admin/gallery/" + encodeURIComponent(item.id), { method: "DELETE" }).then(function () {
                toast("Photo deleted");
                return refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          })
        ]));
      });
    }).catch(function (err) { toast(err.message, "error"); });
  }

  function injectRestaurantInfoControls() {
    if (!can("restaurant.manage") || !state.branches.length) return;
    var host = document.querySelector("main .facts") || document.querySelector("main .detail-list");
    if (!host || !host.parentNode) return;
    var strip = el("div", { class: "ln-cms-strip" }, [
      el("span", { class: "ln-cms-strip-label", text: "Restaurant Info" }),
      el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-sm", text: "Edit info", onclick: openBranchInfoModal }),
      el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-ghost ln-cms-btn-sm", text: "Opening hours", onclick: openOpeningHoursModal }),
      el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-ghost ln-cms-btn-sm", text: "Social links", onclick: openSocialLinksModal })
    ]);
    host.parentNode.insertBefore(strip, host);
  }

  function restoreOverride(key, label) {
    request("/admin/site/overrides/" + encodeURIComponent(key), { method: "DELETE" }).then(function () {
      delete state.overrides[key];
      toast((label || "Item") + " restored");
      return refreshContent();
    }).catch(function (err) { toast(err.message, "error"); });
  }

  function injectRestorePanel(token) {
    var host = document.querySelector("main .page-hero .wrap") || document.querySelector("main");
    if (!host) return;
    var hiddenKeys = Object.keys(state.overrides || {}).filter(function (key) {
      var entry = state.overrides[key];
      return entry && entry.text === "hidden";
    });
    var panel = el("section", { class: "ln-cms-archived-panel ln-cms-subpanel" }, [
      el("h3", { text: "Hidden or deleted content" }),
      el("p", { class: "ln-cms-inbox-meta", text: "Restore anything that was hidden from the public website." })
    ]);
    var rows = 0;
    hiddenKeys.forEach(function (key) {
      rows += 1;
      var label = key === "specials:static:christmas" ? "Christmas special" : key === "specials:static:purple" ? "紫韵南洋 special" : key;
      panel.appendChild(el("div", { class: "ln-cms-history-row" }, [
        el("span", { text: "Hidden: " + label }),
        el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-sm", text: "Restore", onclick: function () { restoreOverride(key, label); } })
      ]));
    });
    var tasks = [];
    if (can("special.manage")) {
      tasks.push(request("/admin/special-collections?include_deleted=true"));
      tasks.push(request("/admin/special-items?include_deleted=true"));
    } else {
      tasks.push(Promise.resolve([]));
      tasks.push(Promise.resolve([]));
    }
    if (canAny(["gallery.manage", "menu.manage"]) && pageName === "gallery") {
      var q = state.branchId ? "?restaurant_id=" + encodeURIComponent(state.branchId) + "&include_deleted=true" : "?include_deleted=true";
      tasks.push(request("/admin/gallery" + q));
    } else {
      tasks.push(Promise.resolve([]));
    }
    Promise.all(tasks).then(function (results) {
      if (!state.editing || token !== state.injectToken) return;
      (results[0] || []).filter(function (row) { return row.deleted_at; }).forEach(function (row) {
        rows += 1;
        panel.appendChild(el("div", { class: "ln-cms-history-row" }, [
          el("span", { text: "Deleted specials section: " + (row.collection_code || row.id) }),
          el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-sm",
            text: "Restore",
            onclick: function () {
              request("/admin/special-collections/" + encodeURIComponent(row.id) + "/restore", { method: "POST" }).then(function () {
                toast("Specials section restored");
                return refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          })
        ]));
      });
      (results[1] || []).filter(function (row) { return row.deleted_at; }).forEach(function (row) {
        rows += 1;
        var name = findTranslation(row.translations, "en").name || row.item_code;
        panel.appendChild(el("div", { class: "ln-cms-history-row" }, [
          el("span", { text: "Deleted special: " + name }),
          el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-sm",
            text: "Restore",
            onclick: function () {
              request("/admin/special-items/" + encodeURIComponent(row.id) + "/restore", { method: "POST" }).then(function () {
                toast("Special restored");
                return refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          })
        ]));
      });
      (results[2] || []).filter(function (row) { return row.deleted_at; }).forEach(function (row) {
        rows += 1;
        panel.appendChild(el("div", { class: "ln-cms-history-row" }, [
          el("span", { text: "Deleted gallery photo" }),
          el("button", {
            type: "button",
            class: "ln-cms-btn ln-cms-btn-sm",
            text: "Restore",
            onclick: function () {
              request("/admin/gallery/" + encodeURIComponent(row.id) + "/restore", { method: "POST" }).then(function () {
                toast("Photo restored");
                return refreshContent();
              }).catch(function (err) { toast(err.message, "error"); });
            }
          })
        ]));
      });
      if (!rows) panel.appendChild(el("p", { class: "ln-cms-inbox-meta", text: "Nothing hidden or deleted." }));
      host.appendChild(panel);
    }).catch(function () {
      if (!rows) panel.appendChild(el("p", { class: "ln-cms-inbox-meta", text: "Nothing hidden or deleted." }));
      host.appendChild(panel);
    });
  }

  function openSiteSettingsModal() {
    request("/site/settings").then(function (settings) {
      settings = settings || {};
      var dianping = inputControl("url", "dianping_url", settings.dianping_url || "", { placeholder: "https://..." });
      var queryZh = inputControl("text", "map_query_zh", settings.map_query_zh || "", { placeholder: "中文地址或搜索词" });
      var amap = inputControl("url", "map_amap_url", settings.map_amap_url || "", { placeholder: "https://..." });
      var baidu = inputControl("url", "map_baidu_url", settings.map_baidu_url || "", { placeholder: "https://..." });
      var addressZh = inputControl("text", "address_zh", settings.address_zh || "");
      openModal({
        title: "Site links and maps",
        body: [
          el("div", { class: "ln-cms-grid" }, [
            field("Dianping review URL (leave empty to hide the panel)", dianping, true),
            field("Chinese map search text", queryZh, true),
            field("Amap URL (optional override)", amap, true),
            field("Baidu Maps URL (optional override)", baidu, true),
            field("Chinese address", addressZh, true)
          ])
        ],
        onSave: function (ctx) {
          return request("/admin/site/settings", {
            method: "PUT",
            body: {
              dianping_url: dianping.value.trim(),
              map_query_zh: queryZh.value.trim(),
              map_amap_url: amap.value.trim(),
              map_baidu_url: baidu.value.trim(),
              address_zh: addressZh.value.trim()
            }
          }).then(function () {
            toast("Site settings saved");
            ctx.close(true);
            if (window.LN_CONTENT && window.LN_CONTENT.refresh) return window.LN_CONTENT.refresh();
          });
        }
      });
    }).catch(function (err) { toast(err.message, "error"); });
  }

  function injectPageControls() {
    var token = (state.injectToken += 1);
    removeInjectedControls();
    if (!state.editing) return;
    if (pageName === "menu" || pageName === "table-menu") injectMenuControls(token);
    if (pageName === "specials") injectSpecialsControls(token);
    if (pageName === "gallery") injectGalleryControls(token);
    if (document.querySelector("main .facts") || document.querySelector("main .detail-list")) injectRestaurantInfoControls();
    if (pageName === "specials" || pageName === "gallery" || pageName === "index") injectRestorePanel(token);
    if ((pageName === "visit" || pageName === "feedback" || pageName === "index") && canAny(["site.content.manage", "restaurant.manage"])) {
      var host = document.querySelector("main .page-hero .wrap") || document.querySelector("main .wrap") || document.querySelector("main");
      if (host) {
        host.appendChild(el("div", { class: "ln-cms-strip" }, [
          el("span", { class: "ln-cms-strip-label", text: "Site settings" }),
          el("button", { type: "button", class: "ln-cms-btn ln-cms-btn-sm", text: "Edit maps and Dianping link", onclick: openSiteSettingsModal })
        ]));
      }
    }
  }

  /* -------- Static Inline Copy Editing -------- */
  function candidates() {
    var nodes = document.querySelectorAll("main h1, main h2, main h3, main h4, main p, main li, main figcaption, main blockquote");
    var out = [];
    for (var i = 0; i < nodes.length; i += 1) {
      var node = nodes[i];
      if (node.closest("form, dialog, script, style, .ln-admin-bar, .ln-cms-strip, .ln-cms-subpanel, [data-ln-source='api'], [data-ln-field]")) continue;
      if (node.querySelector("h1,h2,h3,h4,p,li,blockquote,form,dialog")) continue;
      out.push(node);
    }
    return out;
  }

  function tagEditable() {
    var counts = {};
    candidates().forEach(function (node) {
      var tag = node.tagName.toLowerCase();
      counts[tag] = (counts[tag] || 0) + 1;
      var key = pageName + ":" + tag + ":" + counts[tag];
      if (node.getAttribute("data-ln-edit-key") !== key) {
        node.setAttribute("data-ln-edit-key", key);
      }
      if (!node.hasAttribute("data-ln-original")) {
        node.setAttribute("data-ln-original", node.textContent.replace(/\s+/g, " ").trim());
      }
    });
  }

  function saveOverride(node) {
    var key = node.getAttribute("data-ln-edit-key");
    if (!key) return;
    var text = node.textContent.replace(/\s+/g, " ").trim();
    if (!text) return;
    var existing = state.overrides[key] || {};
    var payload = { text: window.LN_LANG === "zh" && existing.text ? existing.text : text };
    if (window.LN_LANG === "zh") payload.zh = text;
    else if (existing.zh) payload.zh = existing.zh;
    setStatus("Saving…");
    request("/admin/site/overrides/" + encodeURIComponent(key), { method: "PUT", body: payload }).then(function (entry) {
      state.overrides[key] = entry;
      node.setAttribute("data-ln-original", text);
      node.classList.add("ln-edit-overridden");
      setStatus("Saved");
      toast("Text saved");
    }).catch(function (err) {
      setStatus(err.status === 401 ? "Session expired" : "Save failed");
      toast(err.message || "Save failed", "error");
    });
  }

  function resetPageOverrides() {
    var keys = [];
    document.querySelectorAll("[data-ln-edit-key]").forEach(function (node) {
      var k = node.getAttribute("data-ln-edit-key");
      if (state.overrides[k]) keys.push(k);
    });
    if (!keys.length) {
      toast("No copy edits on this page");
      return;
    }
    setStatus("Resetting…");
    Promise.all(keys.map(function (k) {
      return request("/admin/site/overrides/" + encodeURIComponent(k), { method: "DELETE" });
    })).then(function () {
      keys.forEach(function (k) { delete state.overrides[k]; });
      toast("Page text reset");
      window.location.reload();
    }).catch(function (err) {
      setStatus("Reset failed");
      toast(err.message || "Reset failed", "error");
    });
  }

  function setEditing(on) {
    state.editing = Boolean(on);
    document.body.classList.toggle("ln-edit-on", state.editing);
    var toggleBtn = document.getElementById("ln-admin-edit-toggle");
    if (toggleBtn) {
      toggleBtn.setAttribute("aria-pressed", state.editing ? "true" : "false");
      toggleBtn.textContent = state.editing ? "Editing…" : "Edit Mode";
    }
    var resetBtn = document.getElementById("ln-admin-reset");
    if (resetBtn) resetBtn.hidden = !state.editing;
    if (state.editing) {
      tagEditable();
      candidates().forEach(function (node) {
        node.setAttribute("contenteditable", "true");
        node.setAttribute("spellcheck", "true");
      });
      injectPageControls();
      setStatus("Edit Mode active");
    } else {
      document.querySelectorAll("[contenteditable][data-ln-edit-key]").forEach(function (node) {
        node.removeAttribute("contenteditable");
      });
      removeInjectedControls();
      setStatus("");
    }
  }

  function bindStaticEditEvents() {
    document.addEventListener("focusout", function (event) {
      var node = event.target;
      if (!state.editing || !node || !node.hasAttribute || !node.hasAttribute("data-ln-edit-key")) return;
      var current = node.textContent.replace(/\s+/g, " ").trim();
      var entry = state.overrides[node.getAttribute("data-ln-edit-key")];
      var before = entry ? (window.LN_LANG === "zh" && entry.zh ? entry.zh : entry.text) : (node.getAttribute("data-ln-original") || current);
      if (current && current !== before) saveOverride(node);
    });
    document.addEventListener("keydown", function (event) {
      var node = event.target;
      if (!state.editing || !node || !node.hasAttribute || !node.hasAttribute("data-ln-edit-key")) return;
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        node.blur();
      }
    });
    document.addEventListener("click", function (event) {
      if (!state.editing) return;
      if (event.target.closest(".ln-admin-bar, .ln-cms-dialog, .ln-cms-card-actions, .ln-cms-section-actions, .ln-cms-strip, .ln-cms-archived-panel")) return;

      var menuCard = event.target.closest(".menu-card");
      if (menuCard) {
        var kind = menuCard.getAttribute("data-ln-kind");
        var entityId = menuCard.getAttribute("data-ln-entity-id");
        if (entityId && kind === "menu-item" && can("menu.manage")) {
          var menuItem = state.menuItemById[entityId];
          event.preventDefault();
          event.stopPropagation();
          if (menuItem) {
            openMenuItemModal(menuItem);
          } else {
            request("/admin/menu/items/" + encodeURIComponent(entityId)).then(openMenuItemModal).catch(function (err) {
              toast(err.message || "Unable to load dish", "error");
            });
          }
          return;
        }
        if (entityId && kind === "special-item" && can("special.manage")) {
          var specialItem = state.specialItemById[entityId];
          event.preventDefault();
          event.stopPropagation();
          if (specialItem) {
            openQuickSpecialModal(specialItem);
          } else {
            request("/admin/special-items/" + encodeURIComponent(entityId)).then(openQuickSpecialModal).catch(function (err) {
              toast(err.message || "Unable to load special item", "error");
            });
          }
          return;
        }
        if (!entityId && !event.target.closest("[data-ln-edit-key]")) {
          event.preventDefault();
          event.stopPropagation();
          toast("This is a static fallback item. Click + Add dish to create an editable DB item.");
          return;
        }
      }

      var galleryFig = event.target.closest("figure[data-ln-gallery-id]");
      if (galleryFig && canAny(["gallery.manage", "menu.manage"])) {
        var imgId = galleryFig.getAttribute("data-ln-gallery-id");
        var photo = state.galleryById[imgId];
        event.preventDefault();
        event.stopPropagation();
        if (photo) {
          openGalleryModal(photo);
        } else {
          request("/admin/gallery/" + encodeURIComponent(imgId)).then(openGalleryModal).catch(function (err) {
            toast(err.message || "Unable to load photo", "error");
          });
        }
      }
    }, true);
  }

  function clearIdleTimers() {
    if (state.idleTimer) { window.clearTimeout(state.idleTimer); state.idleTimer = null; }
    if (state.warnTimer) { window.clearTimeout(state.warnTimer); state.warnTimer = null; }
  }

  function closeAllDialogs() {
    document.querySelectorAll("dialog.ln-cms-dialog[open]").forEach(function (d) {
      try { d.close(); } catch (err) {}
      if (d.parentNode) d.parentNode.removeChild(d);
    });
  }

  function forceSignOut(expired, fromBroadcast) {
    if (state.loggingOut) return;
    state.loggingOut = true;
    clearIdleTimers();
    state.me = null;
    setEditing(false);
    closeAllDialogs();
    if (state.bar && state.bar.parentNode) state.bar.parentNode.removeChild(state.bar);
    document.body.classList.remove("ln-admin-active");
    try {
      window.localStorage.removeItem(STORAGE_ACTIVE_KEY);
      if (!fromBroadcast) window.localStorage.setItem(STORAGE_LOGOUT_KEY, String(Date.now()));
    } catch (err) {}
    var done = function () {
      if (expired && !fromBroadcast) {
        toast("Signed out after 30 minutes of inactivity", "error");
        window.setTimeout(function () { window.location.reload(); }, 900);
      } else {
        window.location.reload();
      }
    };
    if (fromBroadcast) {
      done();
      return;
    }
    request("/admin/auth/logout", { method: "POST" }).catch(function () {}).then(done);
  }

  function scheduleIdleTimers() {
    clearIdleTimers();
    if (!state.me || state.loggingOut) return;
    var last = Date.now();
    try {
      var stored = Number(window.localStorage.getItem(STORAGE_ACTIVE_KEY) || "0");
      if (stored > 0) last = stored;
    } catch (err) {}
    var elapsed = Date.now() - last;
    if (elapsed >= IDLE_TIMEOUT_MS) {
      forceSignOut(true);
      return;
    }
    var remaining = IDLE_TIMEOUT_MS - elapsed;
    var warnDelay = IDLE_WARN_MS - elapsed;
    if (warnDelay > 0) {
      state.warnTimer = window.setTimeout(function () {
        if (!state.me || state.loggingOut || state.warned) return;
        state.warned = true;
        toast("Session inactive — signing out in 1 minute", "error");
      }, warnDelay);
    } else if (!state.warned) {
      state.warned = true;
      toast("Session inactive — signing out soon", "error");
    }
    state.idleTimer = window.setTimeout(function () {
      var latest = last;
      try {
        var check = Number(window.localStorage.getItem(STORAGE_ACTIVE_KEY) || "0");
        if (check > latest) latest = check;
      } catch (err) {}
      if (Date.now() - latest >= IDLE_TIMEOUT_MS - 200) {
        forceSignOut(true);
      } else {
        scheduleIdleTimers();
      }
    }, remaining);
  }

  function startIdleGuard() {
    var now = Date.now();
    state.lastHeartbeat = now;
    try { window.localStorage.setItem(STORAGE_ACTIVE_KEY, String(now)); } catch (err) {}
    var lastRecorded = 0;

    function recordActivity() {
      if (!state.me || state.loggingOut) return;
      var ts = Date.now();
      if (ts - lastRecorded < 1000) return;
      lastRecorded = ts;
      state.warned = false;
      try { window.localStorage.setItem(STORAGE_ACTIVE_KEY, String(ts)); } catch (err) {}
      scheduleIdleTimers();
      if (ts - state.lastHeartbeat >= HEARTBEAT_MS) {
        state.lastHeartbeat = ts;
        request("/admin/auth/me").catch(function () {});
      }
    }

    ["mousemove", "mousedown", "keydown", "scroll", "touchstart", "click", "input"].forEach(function (evt) {
      document.addEventListener(evt, recordActivity, { passive: true });
    });

    document.addEventListener("visibilitychange", function () {
      if (!document.hidden && state.me && !state.loggingOut) {
        scheduleIdleTimers();
      }
    });

    window.addEventListener("storage", function (event) {
      if (event.key === STORAGE_LOGOUT_KEY && event.newValue && state.me) {
        forceSignOut(false, true);
      } else if (event.key === STORAGE_ACTIVE_KEY && event.newValue && state.me) {
        state.warned = false;
        scheduleIdleTimers();
      }
    });

    scheduleIdleTimers();
  }

  function renderToolbar() {
    document.body.classList.add("ln-admin-active");
    var bar = el("div", { id: "ln-admin-bar", class: "ln-admin-bar", role: "region", "aria-label": "Admin toolbar" }, [
      el("span", { class: "ln-admin-bar-brand" }, [el("span", { class: "ln-admin-bar-dot" }), "Admin"]),
      el("button", { type: "button", id: "ln-admin-edit-toggle", "aria-pressed": "false", text: "Edit Mode", onclick: function () { setEditing(!state.editing); } }),
      el("button", { type: "button", text: "View Website", onclick: function () { setEditing(false); } }),
      canAny(["inbox.manage", "dashboard.read"]) ? el("button", { type: "button", text: "Enquiries & Feedback", onclick: openInboxModal }) : null,
      el("button", { type: "button", id: "ln-admin-reset", hidden: true, text: "Reset Copy", onclick: resetPageOverrides }),
      el("button", {
        type: "button",
        id: "ln-admin-signout",
        text: "Sign Out",
        onclick: function () { forceSignOut(false); }
      }),
      el("span", { id: "ln-admin-bar-status", class: "ln-admin-bar-status" })
    ]);
    state.bar = bar;
    document.body.appendChild(bar);
  }

  function loadBranches() {
    var req = can("restaurant.manage")
      ? request("/admin/restaurants?page=1&page_size=100&include_deleted=false").then(function (data) { return data.items || []; })
      : request("/restaurants?limit=100");
    return req.then(function (rows) {
      state.branches = rows || [];
      var active = window.LN_CONTENT && typeof window.LN_CONTENT.activeBranch === "function"
        ? window.LN_CONTENT.activeBranch()
        : null;
      if (active && state.branches.some(function (b) { return b.id === active.id; })) {
        state.branchId = active.id;
      } else if (state.branches.length) {
        state.branchId = state.branches[0].id;
      }
    }).catch(function () { state.branches = []; });
  }

  function init() {
    if (!cookie("little_nonya_admin_csrf")) return;
    request("/admin/auth/me").then(function (me) {
      if (!me) return;
      state.me = me;
      state.permissions = Array.isArray(me.permissions) ? me.permissions : [];
      if (me.idle_timeout_seconds) {
        IDLE_TIMEOUT_MS = Number(me.idle_timeout_seconds) * 1000;
        IDLE_WARN_MS = Math.max(IDLE_TIMEOUT_MS - 60 * 1000, Math.floor(IDLE_TIMEOUT_MS * 0.9));
      }
      return Promise.all([
        loadBranches(),
        request("/site/overrides").then(function (data) { state.overrides = data && typeof data === "object" ? data : {}; }).catch(function () {})
      ]).then(function () {
        renderToolbar();
        bindStaticEditEvents();
        startIdleGuard();
        document.addEventListener("ln:contentready", function () {
          if (state.editing) injectPageControls();
        });
        document.addEventListener("ln:languagechange", function () {
          if (state.editing) window.setTimeout(injectPageControls, 150);
        });
        document.addEventListener("ln:branchchange", function (event) {
          var pref = event && event.detail && event.detail.branch;
          if (!pref) return;
          var match = state.branches.filter(function (b) { return b.id === pref || b.branch_code === pref || b.country_code === pref; })[0];
          if (match) {
            state.branchId = match.id;
            var sel = state.bar && state.bar.querySelector("select");
            if (sel) sel.value = match.id;
          }
        });
      });
    }).catch(function () {
      /* Public visitor: intentionally do nothing and leave UI completely unchanged. */
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})(window, document);
