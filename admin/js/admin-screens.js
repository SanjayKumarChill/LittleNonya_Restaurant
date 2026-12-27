(function (window, document) {
  "use strict";

  var screens = {};
  var ui;
  var api;

  function state() {
    return window.LN_ADMIN_APP.state;
  }

  function set(host, content) {
    ui.clear(host);
    ui.append(host, content);
    return host;
  }

  function head(titleKey, subtitleKey, actions) {
    return ui.pageHeader(
      ui.t(titleKey),
      subtitleKey ? ui.t(subtitleKey) : "",
      actions
    );
  }

  function guard(host, permission) {
    if (ui.can(permission)) return true;
    set(host, ui.errorBlock(ui.t("status.forbidden")));
    return false;
  }

  function guardAny(host, permissions) {
    if (ui.canAny(permissions)) return true;
    set(host, ui.errorBlock(ui.t("status.forbidden")));
    return false;
  }

  function reload() {
    window.LN_ADMIN_APP.reload();
  }

  function branch() {
    var current = state();
    return current.branches.filter(function (item) {
      return item.id === current.branchId;
    })[0] || null;
  }

  function requireBranch(host) {
    var selected = branch();
    if (!selected) {
      set(host, [
        ui.notice(ui.t("status.noBranch"), "error"),
        ui.empty(ui.t("status.noBranch"))
      ]);
      return null;
    }
    return selected;
  }

  function run(host, permission, loader) {
    if (!guard(host, permission)) return Promise.resolve(false);
    set(host, ui.loading());
    return Promise.resolve().then(loader).then(function (content) {
      if (content && (content.nodeType || Array.isArray(content))) set(host, content);
      return content;
    }).catch(function (err) {
      set(host, ui.errorBlock(ui.apiError(err), reload));
      return null;
    });
  }

  function runAny(host, permissions, loader) {
    if (!guardAny(host, permissions)) return Promise.resolve(false);
    set(host, ui.loading());
    return Promise.resolve().then(loader).then(function (content) {
      if (content && (content.nodeType || Array.isArray(content))) set(host, content);
      return content;
    }).catch(function (err) {
      set(host, ui.errorBlock(ui.apiError(err), reload));
      return null;
    });
  }

  function action(buttons) {
    return ui.node("div", { class: "admin-row-actions" }, buttons);
  }

  function dateOnly(value) {
    if (!value) return "";
    return String(value).slice(0, 10);
  }

  function nullable(value) {
    return value === "" || value === null || value === undefined ? null : value;
  }

  function numberOrNull(value) {
    return value === "" || value === null || value === undefined ? null : Number(value);
  }

  function branchOptions() {
    return state().branches.map(function (item) {
      return {
        value: item.id,
        label: item.label + (item.currency_code ? " · " + item.currency_code : "")
      };
    });
  }

  function optionList(values) {
    return values.map(function (item) {
      return typeof item === "string" ? { value: item, label: item } : item;
    });
  }

  function translationFields(required) {
    return [
      { name: "enName", labelKey: "label.enName", required: Boolean(required), maxlength: 160 },
      { name: "enDescription", labelKey: "label.enDescription", type: "textarea", maxlength: 2000 },
      { name: "zhName", labelKey: "label.zhName", maxlength: 160 },
      { name: "zhDescription", labelKey: "label.zhDescription", type: "textarea", maxlength: 2000 }
    ];
  }

  function translationsFrom(values) {
    var rows = [];
    if (String(values.enName || "").trim()) {
      rows.push({
        language_code: "en",
        name: String(values.enName).trim(),
        description: nullable(String(values.enDescription || "").trim())
      });
    }
    if (String(values.zhName || "").trim()) {
      rows.push({
        language_code: "zh-Hans",
        name: String(values.zhName).trim(),
        description: nullable(String(values.zhDescription || "").trim())
      });
    }
    return rows;
  }

  function searchInput(value, placeholder, onSearch) {
    var input = ui.node("input", {
      type: "search",
      value: value || "",
      placeholder: placeholder || ui.t("action.search"),
      "aria-label": ui.t("action.search")
    });
    var button = ui.node("button", {
      type: "button",
      class: "button secondary small",
      text: ui.t("action.search"),
      onclick: function () { onSearch(input.value.trim()); }
    });
    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") {
        event.preventDefault();
        onSearch(input.value.trim());
      }
    });
    return ui.node("form", {
      class: "admin-inline-form",
      onsubmit: function (event) {
        event.preventDefault();
        onSearch(input.value.trim());
      }
    }, [input, button]);
  }

  function statusLabel(value) {
    var labels = {
      active: "Active",
      temporarily_unavailable: "Temporarily unavailable",
      discontinued: "Discontinued",
      available: "Available",
      unavailable: "Unavailable",
      on_request: "On request"
    };
    var kind = value === "active" || value === "available" ? "success" : value === "discontinued" || value === "unavailable" ? "danger" : "warning";
    return ui.badge(labels[value] || value, kind);
  }

  function dashboard(host) {
    return run(host, "dashboard.read", function () {
      return api.get("/admin/dashboard").then(function (data) {
        var cards = ui.node("div", { class: "admin-grid cards" }, [
          card("label.activeRestaurants", data.active_restaurants),
          card("label.activeUsers", data.active_admin_users),
          card("label.activeRoles", data.active_roles),
          card("label.activePermissions", data.active_permissions),
          card("label.pending", data.pending_enquiries),
          card("label.unreviewed", data.unreviewed_feedback)
        ]);
        var links = [];
        [
          ["restaurants", "nav.restaurants", "restaurant.manage"],
          ["menu-items", "nav.menuItems", "menu.manage"],
          ["specials", "nav.specials", "special.manage"],
          ["users", "nav.users", "admin.user.manage"],
          ["roles", "nav.roles", "admin.rbac.manage"],
          ["settings", "nav.settings", "restaurant.manage"]
        ].forEach(function (item) {
          if (!ui.can(item[2])) return;
          links.push(ui.node("button", {
            type: "button",
            class: "button secondary small",
            text: ui.t(item[1]),
            onclick: function () { window.LN_ADMIN_APP.navigate(item[0]); }
          }));
        });
        return [
          head("nav.dashboard", "label.quickLinks"),
          cards,
          ui.section(ui.t("label.quickLinks"), ui.node("div", { class: "admin-quick-links" }, links))
        ];
      });
    });
  }

  function card(labelKey, value) {
    return ui.node("article", { class: "admin-card" }, [
      ui.node("span", { text: ui.t(labelKey) }),
      ui.node("strong", { text: String(value === null || value === undefined ? 0 : value) })
    ]);
  }

  function restaurants(host) {
    if (!guard(host, "restaurant.manage")) return Promise.resolve(false);
    var params = { page: 1, page_size: 25, search: "", include_deleted: false };

    function load() {
      set(host, ui.loading());
      return api.get("/admin/restaurants", params).then(function (data) {
        var rows = data.items || [];
        var table = ui.table([
          { key: "branch_name", labelKey: "label.name", render: function (row) {
            return ui.node("div", {}, [
              ui.node("strong", { text: row.branch_name }),
              ui.node("div", { class: "admin-inline-meta", text: row.branch_code + " · " + row.country_code + " · " + row.currency_code })
            ]);
          } },
          { key: "city", labelKey: "label.city" },
          { key: "email", labelKey: "label.email" },
          { key: "is_active", labelKey: "label.status", render: function (row) { return ui.boolBadge(row.is_active && !row.deleted_at); } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return action([
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { editRestaurant(row); } }),
              row.deleted_at ? null : ui.node("button", { type: "button", class: "button danger small", text: ui.t("action.delete"), onclick: function () { deleteRestaurant(row); } })
            ]);
          } }
        ], rows);
        var includeDeleted = ui.node("input", {
          type: "checkbox",
          checked: params.include_deleted,
          onchange: function () { params.include_deleted = includeDeleted.checked; params.page = 1; load(); }
        });
        var pageSize = ui.node("select", {
          "aria-label": ui.t("label.pageSize"),
          onchange: function () { params.page_size = Number(pageSize.value); params.page = 1; load(); }
        });
        [10, 25, 50, 100].forEach(function (size) {
          pageSize.appendChild(ui.node("option", { value: size, text: size, selected: size === params.page_size }));
        });
        set(host, [
          head("nav.restaurants", "", [
            ui.node("button", { type: "button", class: "button primary", text: ui.t("action.add"), onclick: createRestaurant })
          ]),
          ui.toolbar([
            searchInput(params.search, "", function (value) { params.search = value; params.page = 1; load(); }),
            ui.node("label", { class: "admin-check" }, [includeDeleted, document.createTextNode(" " + ui.t("status.deleted"))]),
            pageSize
          ]),
          ui.section(ui.t("nav.restaurants"), table),
          ui.pager(data.total, data.page, data.page_size, function (page) { params.page = page; load(); })
        ]);
      }).catch(function (err) {
        set(host, ui.errorBlock(ui.apiError(err), load));
      });
    }

    function baseFields(item) {
      return [
        { name: "branch_name", labelKey: "label.name", required: true, maxlength: 120 },
        { name: "city", labelKey: "label.city", maxlength: 120 },
        { name: "address", labelKey: "label.address", type: "textarea", maxlength: 10000 },
        { name: "phone", labelKey: "label.phone", maxlength: 40 },
        { name: "whatsapp", labelKey: "label.whatsapp", maxlength: 40 },
        { name: "email", labelKey: "label.email", type: "email", maxlength: 255 },
        { name: "is_active", labelKey: "label.active", type: "checkbox" }
      ];
    }

    function createRestaurant() {
      var fields = [
        { name: "branch_code", labelKey: "label.code", required: true, maxlength: 32, pattern: "[a-z0-9][a-z0-9-]{1,30}" },
        { name: "country_code", labelKey: "label.country", type: "select", required: true, options: [{ value: "CN", label: "CN · CNY" }, { value: "SG", label: "SG · SGD" }] },
        { name: "currency_code", labelKey: "label.currency", type: "select", required: true, options: [{ value: "CNY", label: "CNY" }, { value: "SGD", label: "SGD" }] },
        { name: "timezone_name", labelKey: "label.timezone", type: "select", required: true, options: [{ value: "Asia/Shanghai", label: "Asia/Shanghai" }, { value: "Asia/Singapore", label: "Asia/Singapore" }] }
      ].concat(baseFields({ is_active: true }));
      ui.formDialog({
        title: ui.t("action.add") + " " + ui.t("nav.restaurants"),
        fields: fields,
        values: { country_code: "CN", currency_code: "CNY", timezone_name: "Asia/Shanghai", is_active: true },
        note: ui.t("label.country") + " / " + ui.t("label.currency") + " / " + ui.t("label.timezone"),
        onSubmit: function (values) {
          return api.post("/admin/restaurants", {
            branch_code: values.branch_code.trim(),
            country_code: values.country_code,
            currency_code: values.currency_code,
            timezone_name: values.timezone_name,
            branch_name: values.branch_name.trim(),
            city: nullable(values.city.trim()),
            address: nullable(values.address.trim()),
            phone: nullable(values.phone.trim()),
            whatsapp: nullable(values.whatsapp.trim()),
            email: nullable(values.email.trim()),
            is_active: values.is_active
          }).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            window.LN_ADMIN_APP.loadBranches().then(load);
          });
        }
      });
    }

    function editRestaurant(item) {
      ui.formDialog({
        title: ui.t("action.edit") + " " + item.branch_name,
        fields: baseFields(item),
        values: item,
        onSubmit: function (values) {
          return api.patch("/admin/restaurants/" + encodeURIComponent(item.id), {
            branch_name: values.branch_name.trim(),
            city: nullable(values.city.trim()),
            address: nullable(values.address.trim()),
            phone: nullable(values.phone.trim()),
            whatsapp: nullable(values.whatsapp.trim()),
            email: nullable(values.email.trim()),
            is_active: values.is_active
          }).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            window.LN_ADMIN_APP.loadBranches().then(load);
          });
        }
      });
    }

    function deleteRestaurant(item) {
      ui.confirm(ui.t("action.delete"), ui.t("status.confirmDelete"), ui.t("action.delete")).then(function (ok) {
        if (!ok) return;
        api.del("/admin/restaurants/" + encodeURIComponent(item.id)).then(function () {
          ui.toast(ui.t("status.deleted"), "success");
          window.LN_ADMIN_APP.loadBranches().then(load);
        }).catch(function (err) {
          ui.toast(ui.apiError(err), "error");
        });
      });
    }

    load();
    return Promise.resolve(true);
  }

  function menuCategories(host) {
    if (!guard(host, "menu.manage")) return Promise.resolve(false);
    var includeDeleted = false;
    var filter = "";

    function load() {
      set(host, ui.loading());
      return api.get("/admin/menu/categories", { include_deleted: includeDeleted }).then(function (rows) {
        var visible = rows.filter(function (row) {
          return !filter || row.category_code.toLowerCase().indexOf(filter.toLowerCase()) >= 0;
        });
        var table = ui.table([
          { key: "category_code", labelKey: "label.code" },
          { key: "sort_order", labelKey: "label.sortOrder" },
          { key: "is_active", labelKey: "label.status", render: function (row) { return ui.boolBadge(row.is_active && !row.deleted_at); } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return action([
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { edit(row); } }),
              row.deleted_at ? null : ui.node("button", { type: "button", class: "button danger small", text: ui.t("action.delete"), onclick: function () { deactivate(row); } })
            ]);
          } }
        ], visible);
        var toggle = ui.node("input", {
          type: "checkbox",
          checked: includeDeleted,
          onchange: function () { includeDeleted = toggle.checked; load(); }
        });
        set(host, [
          head("nav.menuCategories", "", [
            ui.node("button", { type: "button", class: "button primary", text: ui.t("action.add"), onclick: function () { create(); } })
          ]),
          ui.toolbar([
            searchInput(filter, "", function (value) { filter = value; load(); }),
            ui.node("label", { class: "admin-check" }, [toggle, document.createTextNode(" " + ui.t("status.deleted"))])
          ]),
          ui.section(ui.t("nav.menuCategories"), table)
        ]);
      }).catch(function (err) {
        set(host, ui.errorBlock(ui.apiError(err), load));
      });
    }

    function fields(item) {
      return [
        item ? null : { name: "category_code", labelKey: "label.code", required: true, maxlength: 32, pattern: "[a-z][a-z0-9-]{1,30}" },
        { name: "sort_order", labelKey: "label.sortOrder", type: "number", min: 0, required: true },
        { name: "is_active", labelKey: "label.active", type: "checkbox" }
      ].filter(Boolean).concat(translationFields(!item));
    }

    function create() {
      ui.formDialog({
        title: ui.t("action.add") + " " + ui.t("nav.menuCategories"),
        fields: fields(null),
        values: { sort_order: 0, is_active: true },
        onSubmit: function (values) {
          return api.post("/admin/menu/categories", {
            category_code: values.category_code.trim(),
            sort_order: Number(values.sort_order),
            is_active: values.is_active,
            translations: translationsFrom(values)
          }).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function edit(item) {
      ui.formDialog({
        title: ui.t("action.edit") + " " + item.category_code,
        fields: fields(item),
        values: { sort_order: item.sort_order, is_active: item.is_active, enName: "", enDescription: "", zhName: "", zhDescription: "" },
        note: ui.t("status.translationNote"),
        onSubmit: function (values) {
          var payload = { sort_order: Number(values.sort_order), is_active: values.is_active };
          var translations = translationsFrom(values);
          if (translations.length) payload.translations = translations;
          return api.patch("/admin/menu/categories/" + encodeURIComponent(item.id), payload).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function deactivate(item) {
      ui.confirm(ui.t("action.delete"), ui.t("status.confirmDelete"), ui.t("action.delete")).then(function (ok) {
        if (!ok) return;
        api.del("/admin/menu/categories/" + encodeURIComponent(item.id)).then(function () {
          ui.toast(ui.t("status.deleted"), "success");
          load();
        }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
      });
    }

    load();
    return Promise.resolve(true);
  }

  function menuItems(host) {
    if (!guard(host, "menu.manage")) return Promise.resolve(false);
    var filter = "";
    var categoryFilter = "";

    function load() {
      set(host, ui.loading());
      return Promise.all([
        api.get("/admin/menu/items", { include_deleted: false }),
        api.get("/admin/menu/categories", { include_deleted: false })
      ]).then(function (results) {
        var rows = results[0];
        var categories = results[1];
        var categoryNames = {};
        categories.forEach(function (item) { categoryNames[item.id] = item.category_code; });
        var visible = rows.filter(function (row) {
          var matchesText = !filter || row.item_code.toLowerCase().indexOf(filter.toLowerCase()) >= 0;
          var matchesCategory = !categoryFilter || row.category_id === categoryFilter;
          return matchesText && matchesCategory;
        });
        var table = ui.table([
          { key: "item_code", labelKey: "label.code" },
          { key: "category_id", labelKey: "label.category", render: function (row) { return categoryNames[row.category_id] || row.category_id; } },
          { key: "availability_status", labelKey: "label.availabilityStatus", render: function (row) { return statusLabel(row.availability_status); } },
          { key: "sort_order", labelKey: "label.sortOrder" },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return action([
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { edit(row, categories); } }),
              ui.node("button", { type: "button", class: "button danger small", text: ui.t("action.delete"), onclick: function () { deactivate(row); } })
            ]);
          } }
        ], visible);
        var categorySelect = ui.node("select", {
          "aria-label": ui.t("label.category"),
          onchange: function () { categoryFilter = categorySelect.value; load(); }
        });
        categorySelect.appendChild(ui.node("option", { value: "", text: ui.t("label.allCategories"), selected: !categoryFilter }));
        categories.forEach(function (item) {
          categorySelect.appendChild(ui.node("option", { value: item.id, text: item.category_code, selected: item.id === categoryFilter }));
        });
        set(host, [
          head("nav.menuItems", "", [
            ui.node("button", { type: "button", class: "button primary", text: ui.t("action.add"), onclick: function () { create(categories); } })
          ]),
          ui.toolbar([
            searchInput(filter, "", function (value) { filter = value; load(); }),
            categorySelect
          ]),
          ui.section(ui.t("nav.menuItems"), table)
        ]);
      }).catch(function (err) {
        set(host, ui.errorBlock(ui.apiError(err), load));
      });
    }

    function fields(categories, item) {
      var statuses = optionList(["active", "temporarily_unavailable", "discontinued"]);
      return [
        item ? null : { name: "item_code", labelKey: "label.code", required: true, maxlength: 64, pattern: "[a-z0-9][a-z0-9-]{1,62}" },
        { name: "category_id", labelKey: "label.category", type: "select", required: true, options: categories.map(function (row) { return { value: row.id, label: row.category_code }; }) },
        { name: "image_url", labelKey: "label.imageUrl", type: "url", full: true },
        { name: "availability_status", labelKey: "label.availabilityStatus", type: "select", required: true, options: statuses },
        { name: "sort_order", labelKey: "label.sortOrder", type: "number", min: 0, required: true }
      ].filter(Boolean).concat(translationFields(!item));
    }

    function create(categories) {
      ui.formDialog({
        title: ui.t("action.add") + " " + ui.t("nav.menuItems"),
        fields: fields(categories, null),
        values: { availability_status: "active", sort_order: 0 },
        onSubmit: function (values) {
          return api.post("/admin/menu/items", {
            item_code: values.item_code.trim(),
            category_id: values.category_id,
            image_url: nullable(values.image_url.trim()),
            availability_status: values.availability_status,
            sort_order: Number(values.sort_order),
            translations: translationsFrom(values)
          }).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function edit(item, categories) {
      ui.formDialog({
        title: ui.t("action.edit") + " " + item.item_code,
        fields: fields(categories, item),
        values: {
          category_id: item.category_id,
          image_url: item.image_url || "",
          availability_status: item.availability_status,
          sort_order: item.sort_order,
          enName: "", enDescription: "", zhName: "", zhDescription: ""
        },
        note: ui.t("status.translationNote"),
        onSubmit: function (values) {
          var payload = {
            category_id: values.category_id,
            image_url: nullable(values.image_url.trim()),
            availability_status: values.availability_status,
            sort_order: Number(values.sort_order)
          };
          var translations = translationsFrom(values);
          if (translations.length) payload.translations = translations;
          return api.patch("/admin/menu/items/" + encodeURIComponent(item.id), payload).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function deactivate(item) {
      ui.confirm(ui.t("action.delete"), ui.t("status.confirmDelete"), ui.t("action.delete")).then(function (ok) {
        if (!ok) return;
        api.del("/admin/menu/items/" + encodeURIComponent(item.id)).then(function () {
          ui.toast(ui.t("status.deleted"), "success");
          load();
        }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
      });
    }

    load();
    return Promise.resolve(true);
  }

  function publicTranslationPreview(type, item, branchId) {
    var base = "/restaurants/" + encodeURIComponent(branchId);
    if (type === "category") return api.publicGet(base + "/menu/categories", { language: "en", limit: 100 });
    if (type === "menu-item") return api.publicGet(base + "/menu/items", { language: "en", limit: 100 });
    if (type === "collection") return api.publicGet(base + "/special-collections", { language: "en", limit: 100 });
    if (type === "special-item") return api.publicGet(base + "/special-collections/" + encodeURIComponent(item.collection_id) + "/items", { language: "en", limit: 100 });
    return Promise.resolve([]);
  }

  function mergePreview(type, item, rows, language, draft) {
    if (!Array.isArray(rows)) return draft;
    var match = rows.filter(function (row) { return row.id === item.id; })[0];
    if (!match) return draft;
    var name = type === "collection" ? (match.title || "") : (match.name || "");
    if (language === "en") {
      draft.enName = name;
      draft.enDescription = match.description || "";
    } else {
      draft.zhName = name;
      draft.zhDescription = match.description || "";
    }
    return draft;
  }

  function translationFor(row, language) {
    var list = (row && row.translations) || [];
    for (var i = 0; i < list.length; i += 1) {
      if (list[i].language_code === language) return list[i];
    }
    return {};
  }

  function translations(host) {
    if (!guardAny(host, ["menu.manage", "special.manage"])) return Promise.resolve(false);
    var type = "category";
    var selected = "";
    var language = "en";
    var draft = {};

    function entitiesFor(kind) {
      if (kind === "category") return api.get("/admin/menu/categories");
      if (kind === "menu-item") return api.get("/admin/menu/items");
      if (kind === "collection") return api.get("/admin/special-collections");
      return api.get("/admin/special-items");
    }

    function patchPath(kind, id) {
      if (kind === "category") return "/admin/menu/categories/" + encodeURIComponent(id);
      if (kind === "menu-item") return "/admin/menu/items/" + encodeURIComponent(id);
      if (kind === "collection") return "/admin/special-collections/" + encodeURIComponent(id);
      return "/admin/special-items/" + encodeURIComponent(id);
    }

    function load() {
      set(host, ui.loading());
      return entitiesFor(type).then(function (rows) {
        if (!rows.some(function (row) { return row.id === selected; })) selected = rows.length ? rows[0].id : "";
        var select = ui.node("select", {
          "aria-label": ui.t("label.item"),
          onchange: function () { selected = select.value; draft = {}; load(); }
        });
        rows.forEach(function (row) {
          select.appendChild(ui.node("option", { value: row.id, text: row.item_code || row.category_code || row.collection_code, selected: row.id === selected }));
        });
        var kindSelect = ui.node("select", {
          "aria-label": ui.t("label.itemType"),
          onchange: function () { type = kindSelect.value; selected = ""; draft = {}; load(); }
        });
        [
          { value: "category", label: ui.t("nav.menuCategories") },
          { value: "menu-item", label: ui.t("nav.menuItems") },
          { value: "collection", label: ui.t("nav.specials") + " · " + ui.t("label.collection") },
          { value: "special-item", label: ui.t("nav.specials") + " · " + ui.t("label.item") }
        ].forEach(function (option) {
          kindSelect.appendChild(ui.node("option", { value: option.value, text: option.label, selected: option.value === type }));
        });
        var current = rows.filter(function (row) { return row.id === selected; })[0];
        var langSelect = ui.node("select", {
          "aria-label": "Language",
          onchange: function () { language = langSelect.value; load(); }
        });
        [{ value: "en", label: "English" }, { value: "zh-Hans", label: "中文" }].forEach(function (option) {
          langSelect.appendChild(ui.node("option", { value: option.value, text: option.label, selected: option.value === language }));
        });
        var editButton = ui.node("button", {
          type: "button",
          class: "button primary",
          text: ui.t("action.edit"),
          disabled: !current,
          onclick: function () { edit(current); }
        });
        var currentTr = current ? translationFor(current, language) : {};
        var otherTr = current ? translationFor(current, language === "en" ? "zh-Hans" : "en") : {};
        set(host, [
          head("nav.translations", "status.translationNote"),
          ui.notice(ui.t("status.translationNote")),
          ui.toolbar([kindSelect, select, langSelect, editButton]),
          ui.section(ui.t("label.details"), current ? ui.node("dl", { class: "admin-details" }, [
            ui.node("dt", { text: ui.t("label.code") }),
            ui.node("dd", { text: current.item_code || current.category_code || current.collection_code }),
            ui.node("dt", { text: language === "en" ? "English name" : "中文名称" }),
            ui.node("dd", { text: currentTr.name || currentTr.title || "—" }),
            ui.node("dt", { text: language === "en" ? "English description" : "中文描述" }),
            ui.node("dd", { text: currentTr.description || "—" }),
            ui.node("dt", { text: language === "en" ? "中文 (unchanged by this save)" : "English (unchanged by this save)" }),
            ui.node("dd", { text: otherTr.name || otherTr.title || "—" })
          ]) : ui.empty())
        ]);
      }).catch(function (err) {
        set(host, ui.errorBlock(ui.apiError(err), load));
      });
    }

    function preview(item) {
      var selectedBranch = branch();
      if (!selectedBranch || !item) return;
      set(host, ui.loading());
      Promise.all([
        publicTranslationPreview(type, item, selectedBranch.id),
        api.publicGet("/restaurants/" + encodeURIComponent(selectedBranch.id) + "/menu/categories", { language: "zh-Hans", limit: 100 }).catch(function () { return []; })
      ]).then(function (results) {
        draft = mergePreview(type, item, results[0], "en", draft);
        var zhRows = results[0];
        if (type === "category" || type === "collection") {
          var zhPath = type === "category" ? "/menu/categories" : "/special-collections";
          zhRows = results[1];
          if (type === "collection") {
            return api.publicGet("/restaurants/" + encodeURIComponent(selectedBranch.id) + "/special-collections", { language: "zh-Hans", limit: 100 }).then(function (rows) {
              draft = mergePreview(type, item, rows, "zh-Hans", draft);
              load();
            });
          }
          draft = mergePreview(type, item, zhRows, "zh-Hans", draft);
          load();
        } else {
          var lang = "zh-Hans";
          var path = type === "menu-item"
            ? "/restaurants/" + encodeURIComponent(selectedBranch.id) + "/menu/items"
            : "/restaurants/" + encodeURIComponent(selectedBranch.id) + "/special-collections/" + encodeURIComponent(item.collection_id) + "/items";
          return api.publicGet(path, { language: lang, limit: 100 }).then(function (rows) {
            draft = mergePreview(type, item, rows, "zh-Hans", draft);
            load();
          });
        }
      }).catch(function () {
        ui.toast(ui.t("status.empty"), "error");
        load();
      });
    }

    function edit(item) {
      var currentTr = translationFor(item, language);
      var isZh = language === "zh-Hans";
      ui.formDialog({
        title: ui.t("action.edit") + " " + (item.item_code || item.category_code || item.collection_code) + " · " + (isZh ? "中文" : "English"),
        fields: isZh
          ? [
              { name: "zhName", labelKey: "label.zhName", required: true, maxlength: 160 },
              { name: "zhDescription", labelKey: "label.zhDescription", type: "textarea", maxlength: 2000 }
            ]
          : [
              { name: "enName", labelKey: "label.enName", required: true, maxlength: 160 },
              { name: "enDescription", labelKey: "label.enDescription", type: "textarea", maxlength: 2000 }
            ],
        values: isZh
          ? { zhName: currentTr.name || currentTr.title || "", zhDescription: currentTr.description || "" }
          : { enName: currentTr.name || currentTr.title || "", enDescription: currentTr.description || "" },
        note: ui.t("status.translationNote"),
        onSubmit: function (values) {
          var name = String((isZh ? values.zhName : values.enName) || "").trim();
          var description = nullable(String((isZh ? values.zhDescription : values.enDescription) || "").trim());
          if (!name) {
            ui.toast(ui.t("label.required"), "error");
            return Promise.reject(new Error(ui.t("label.required")));
          }
          return api.patch(patchPath(type, item.id), {
            translations: [{ language_code: language, name: name, description: description }]
          }).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    load();
    return Promise.resolve(true);
  }

  function pricing(host) {
    if (!guardAny(host, ["menu.manage", "special.manage"])) return Promise.resolve(false);
    var selected = requireBranch(host);
    if (!selected) return Promise.resolve(false);

    function loadPublic() {
      var menu = api.publicGet("/restaurants/" + encodeURIComponent(selected.id) + "/menu/items", { language: "en", limit: 100 }).catch(function () { return []; });
      var special = [];
      if (ui.can("special.manage")) {
        special = api.publicGet("/restaurants/" + encodeURIComponent(selected.id) + "/special-collections", { language: "en", limit: 100 }).then(function (collections) {
          return Promise.all(collections.map(function (collection) {
            return api.publicGet("/restaurants/" + encodeURIComponent(selected.id) + "/special-collections/" + encodeURIComponent(collection.id) + "/items", { language: "en", limit: 100 }).catch(function () { return []; });
          }));
        }).then(function (groups) {
          return groups.reduce(function (all, group) { return all.concat(group); }, []);
        }).catch(function () { return []; });
      } else {
        special = Promise.resolve([]);
      }
      return Promise.all([menu, special]);
    }

    return runAny(host, ["menu.manage", "special.manage"], function () {
      return Promise.all([
        ui.can("menu.manage") ? api.get("/admin/menu/items") : Promise.resolve([]),
        ui.can("special.manage") ? api.get("/admin/special-items") : Promise.resolve([]),
        loadPublic()
      ]).then(function (results) {
        var menuRows = results[0];
        var specialRows = results[1];
        var currentMenu = results[2][0];
        var currentSpecial = results[2][1];
        var menuPrices = {};
        var specialPrices = {};
        currentMenu.forEach(function (row) { menuPrices[row.id] = row; });
        currentSpecial.forEach(function (row) { specialPrices[row.id] = row; });
        var menuTable = ui.table([
          { key: "item_code", labelKey: "label.code" },
          { key: "price", labelKey: "label.price", render: function (row) {
            var current = menuPrices[row.id];
            return current ? ui.formatMoney(current.price, current.currency_code) : "—";
          } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return action([
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.add"), onclick: function () { addPrice("menu", row); } }),
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { editPrice("menu", row); } })
            ]);
          } }
        ], menuRows);
        var specialTable = ui.table([
          { key: "item_code", labelKey: "label.code" },
          { key: "price", labelKey: "label.price", render: function (row) {
            var current = specialPrices[row.id];
            return current ? ui.formatMoney(current.price, current.currency_code) : "—";
          } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return action([
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.add"), onclick: function () { addPrice("special", row); } }),
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { editPrice("special", row); } })
            ]);
          } }
        ], specialRows);
        return [
          head("nav.pricing", "label.branch", []),
          ui.notice(selected.label + " · " + (selected.currency_code || "") + " · " + ui.t("status.priceNote")),
          ui.can("menu.manage") ? ui.section(ui.t("nav.menuItems"), menuTable) : null,
          ui.can("special.manage") ? ui.section(ui.t("nav.specials"), specialTable) : null
        ];
      });
    });
  }

  function addPrice(kind, item) {
    var path = kind === "menu"
      ? "/admin/menu/items/" + encodeURIComponent(item.id) + "/prices"
      : "/admin/special-items/" + encodeURIComponent(item.id) + "/prices";
    ui.formDialog({
      title: ui.t("action.add") + " " + ui.t("label.price") + " · " + item.item_code,
      fields: [
        { name: "price", labelKey: "label.price", type: "number", min: 0.01, step: "0.01", required: true },
        { name: "effective_from", labelKey: "label.effectiveFrom", type: "date", required: true },
        { name: "effective_until", labelKey: "label.effectiveUntil", type: "date" },
        { name: "is_active", labelKey: "label.active", type: "checkbox" }
      ],
      values: { effective_from: ui.today(), is_active: true },
      onSubmit: function (values) {
        return api.post(path, {
          restaurant_id: state().branchId,
          price: Number(values.price),
          effective_from: values.effective_from,
          effective_until: nullable(values.effective_until),
          is_active: values.is_active
        }).then(function () {
          ui.toast(ui.t("status.saved"), "success");
          reload();
        });
      }
    });
  }

  function editPrice(kind, item) {
    var path = kind === "menu" ? "/admin/menu/prices/" : "/admin/special/prices/";
    ui.formDialog({
      title: ui.t("action.edit") + " " + ui.t("label.price") + " · " + item.item_code,
      fields: [
        { name: "price_id", labelKey: "label.priceId", required: true },
        { name: "effective_until", labelKey: "label.effectiveUntil", type: "date" },
        { name: "is_active", labelKey: "label.active", type: "checkbox" }
      ],
      values: { is_active: true },
      onSubmit: function (values) {
        return api.patch(path + encodeURIComponent(values.price_id.trim()), {
          effective_until: nullable(values.effective_until),
          is_active: values.is_active
        }).then(function () {
          ui.toast(ui.t("status.saved"), "success");
          reload();
        });
      }
    });
  }

  function availability(host) {
    if (!guardAny(host, ["menu.manage", "special.manage"])) return Promise.resolve(false);
    var selected = requireBranch(host);
    if (!selected) return Promise.resolve(false);

    return runAny(host, ["menu.manage", "special.manage"], function () {
      return Promise.all([
        ui.can("menu.manage") ? api.get("/admin/menu/items") : Promise.resolve([]),
        ui.can("special.manage") ? api.get("/admin/special-items") : Promise.resolve([]),
        api.publicGet("/restaurants/" + encodeURIComponent(selected.id) + "/menu/items", { language: "en", limit: 100 }).catch(function () { return []; }),
        ui.can("special.manage") ? api.publicGet("/restaurants/" + encodeURIComponent(selected.id) + "/special-collections", { language: "en", limit: 100 }).then(function (collections) {
          return Promise.all(collections.map(function (collection) {
            return api.publicGet("/restaurants/" + encodeURIComponent(selected.id) + "/special-collections/" + encodeURIComponent(collection.id) + "/items", { language: "en", limit: 100 }).catch(function () { return []; });
          }));
        }).then(function (groups) {
          return groups.reduce(function (all, group) { return all.concat(group); }, []);
        }).catch(function () { return []; }) : Promise.resolve([])
      ]).then(function (results) {
        var menuRows = results[0];
        var specialRows = results[1];
        var currentMenu = {};
        var currentSpecial = {};
        results[2].forEach(function (row) { currentMenu[row.id] = row; });
        results[3].forEach(function (row) { currentSpecial[row.id] = row; });
        var menuTable = ui.table([
          { key: "item_code", labelKey: "label.code" },
          { key: "is_available", labelKey: "label.isAvailable", render: function (row) {
            var current = currentMenu[row.id];
            return current ? ui.boolBadge(current.is_available) : "—";
          } },
          { key: "reason", labelKey: "label.reasonCode", render: function (row) {
            var current = currentMenu[row.id];
            return current ? (current.availability_reason || "—") : "—";
          } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return action([
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.add"), onclick: function () { addAvailability("menu", row); } }),
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { editAvailability("menu", row); } })
            ]);
          } }
        ], menuRows);
        var specialTable = ui.table([
          { key: "item_code", labelKey: "label.code" },
          { key: "is_available", labelKey: "label.isAvailable", render: function (row) {
            var current = currentSpecial[row.id];
            return current ? ui.boolBadge(current.is_available) : "—";
          } },
          { key: "reason", labelKey: "label.reasonCode", render: function (row) {
            var current = currentSpecial[row.id];
            return current ? (current.availability_reason || "—") : "—";
          } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return action([
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.add"), onclick: function () { addAvailability("special", row); } }),
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { editAvailability("special", row); } })
            ]);
          } }
        ], specialRows);
        return [
          head("nav.availability", "label.branch"),
          ui.notice(selected.label + " · " + ui.t("status.availabilityNote")),
          ui.can("menu.manage") ? ui.section(ui.t("nav.menuItems"), menuTable) : null,
          ui.can("special.manage") ? ui.section(ui.t("nav.specials"), specialTable) : null
        ];
      });
    });
  }

  function addAvailability(kind, item) {
    var path = kind === "menu"
      ? "/admin/menu/items/" + encodeURIComponent(item.id) + "/availability"
      : "/admin/special-items/" + encodeURIComponent(item.id) + "/availability";
    ui.formDialog({
      title: ui.t("action.add") + " " + ui.t("nav.availability") + " · " + item.item_code,
      fields: [
        { name: "is_available", labelKey: "label.isAvailable", type: "checkbox" },
        { name: "reason_code", labelKey: "label.reasonCode", maxlength: 40, pattern: "[a-z][a-z0-9_-]{1,38}" },
        { name: "effective_from", labelKey: "label.effectiveFrom", type: "date", required: true },
        { name: "effective_until", labelKey: "label.effectiveUntil", type: "date" }
      ],
      values: { is_available: true, effective_from: ui.today() },
      onSubmit: function (values) {
        return api.post(path, {
          restaurant_id: state().branchId,
          is_available: values.is_available,
          reason_code: nullable(values.reason_code.trim()),
          effective_from: values.effective_from,
          effective_until: nullable(values.effective_until)
        }).then(function () {
          ui.toast(ui.t("status.saved"), "success");
          reload();
        });
      }
    });
  }

  function editAvailability(kind, item) {
    var path = kind === "menu" ? "/admin/menu/availability/" : "/admin/special/availability/";
    ui.formDialog({
      title: ui.t("action.edit") + " " + ui.t("nav.availability") + " · " + item.item_code,
      fields: [
        { name: "availability_id", labelKey: "label.availabilityId", required: true },
        { name: "is_available", labelKey: "label.isAvailable", type: "checkbox" },
        { name: "reason_code", labelKey: "label.reasonCode", maxlength: 40, pattern: "[a-z][a-z0-9_-]{1,38}" },
        { name: "effective_until", labelKey: "label.effectiveUntil", type: "date" }
      ],
      values: { is_available: true },
      onSubmit: function (values) {
        return api.patch(path + encodeURIComponent(values.availability_id.trim()), {
          is_available: values.is_available,
          reason_code: nullable(values.reason_code.trim()),
          effective_until: nullable(values.effective_until)
        }).then(function () {
          ui.toast(ui.t("status.saved"), "success");
          reload();
        });
      }
    });
  }

  screens.dashboard = dashboard;
  screens.restaurants = restaurants;
  screens["menu-categories"] = menuCategories;
  screens["menu-items"] = menuItems;
  screens.translations = translations;
  screens.pricing = pricing;
  screens.availability = availability;

  function init() {
    ui = window.LN_ADMIN_UI;
    api = window.LN_ADMIN_API;
  }

  init();
  screens.util = {
    set: set,
    head: head,
    guard: guard,
    guardAny: guardAny,
    run: run,
    runAny: runAny,
    reload: reload,
    branch: branch,
    requireBranch: requireBranch,
    state: state,
    action: action,
    dateOnly: dateOnly,
    nullable: nullable,
    numberOrNull: numberOrNull,
    branchOptions: branchOptions,
    optionList: optionList,
    translationFields: translationFields,
    translationsFrom: translationsFrom,
    statusLabel: statusLabel
  };
  window.LN_ADMIN_SCREENS = screens;
})(window, document);
