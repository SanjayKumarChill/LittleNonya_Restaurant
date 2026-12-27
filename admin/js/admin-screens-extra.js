(function (window, document) {
  "use strict";

  var screens = window.LN_ADMIN_SCREENS;
  var util = screens.util;
  var ui = window.LN_ADMIN_UI;
  var api = window.LN_ADMIN_API;

  function set(host, content) {
    util.set(host, content);
  }

  function head(titleKey, subtitleKey, actions) {
    return util.head(titleKey, subtitleKey, actions);
  }

  function statusLabel(value) {
    return util.statusLabel(value);
  }

  function specials(host) {
    if (!util.guard(host, "special.manage")) return Promise.resolve(false);
    var collectionFilter = "";
    var includeDeleted = false;

    function load() {
      set(host, ui.loading());
      return Promise.all([
        api.get("/admin/special-collections", { include_deleted: includeDeleted }),
        api.get("/admin/special-items", { include_deleted: includeDeleted })
      ]).then(function (results) {
        var collections = results[0];
        var items = results[1];
        var names = {};
        collections.forEach(function (row) { names[row.id] = row.collection_code; });
        var visible = items.filter(function (row) {
          return !collectionFilter || row.collection_id === collectionFilter;
        });
        var selectedBranch = util.branch();
        var table = ui.table([
          { key: "item_code", labelKey: "label.code" },
          { key: "collection_id", labelKey: "label.collection", render: function (row) { return names[row.collection_id] || row.collection_id; } },
          { key: "availability_status", labelKey: "label.availabilityStatus", render: function (row) { return statusLabel(row.availability_status); } },
          { key: "default_price", labelKey: "label.defaultPrice", render: function (row) {
            return row.default_price === null || row.default_price === undefined ? "—" : ui.formatMoney(row.default_price, row.default_currency_code);
          } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            var buttons = [
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { editItem(row, collections); } }),
              row.deleted_at
                ? ui.node("button", { type: "button", class: "button secondary small", text: "Restore", onclick: function () { restoreItem(row); } })
                : ui.node("button", { type: "button", class: "button danger small", text: ui.t("action.delete"), onclick: function () { deactivateItem(row); } })
            ];
            if (selectedBranch) {
              buttons.push(ui.node("button", { type: "button", class: "button secondary small", text: ui.t("label.price"), onclick: function () { addSpecialPrice(row); } }));
              buttons.push(ui.node("button", { type: "button", class: "button secondary small", text: ui.t("nav.availability"), onclick: function () { addSpecialAvailability(row); } }));
            }
            return util.action(buttons);
          } }
        ], visible);
        var collectionSelect = ui.node("select", {
          "aria-label": ui.t("label.collection"),
          onchange: function () { collectionFilter = collectionSelect.value; load(); }
        });
        collectionSelect.appendChild(ui.node("option", { value: "", text: ui.t("label.allCollections"), selected: !collectionFilter }));
        collections.forEach(function (row) {
          collectionSelect.appendChild(ui.node("option", { value: row.id, text: row.collection_code, selected: row.id === collectionFilter }));
        });
        var toggle = ui.node("input", {
          type: "checkbox",
          checked: includeDeleted,
          onchange: function () { includeDeleted = toggle.checked; load(); }
        });
        var collectionTable = ui.table([
          { key: "collection_code", labelKey: "label.code" },
          { key: "start_date", labelKey: "label.startDate", render: function (row) { return util.dateOnly(row.start_date); } },
          { key: "end_date", labelKey: "label.endDate", render: function (row) { return util.dateOnly(row.end_date); } },
          { key: "is_active", labelKey: "label.status", render: function (row) { return ui.boolBadge(row.is_active && !row.deleted_at); } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return util.action([
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { editCollection(row); } }),
              row.deleted_at
                ? ui.node("button", { type: "button", class: "button secondary small", text: "Restore", onclick: function () { restoreCollection(row); } })
                : ui.node("button", { type: "button", class: "button danger small", text: ui.t("action.delete"), onclick: function () { deactivateCollection(row); } })
            ]);
          } }
        ], collections);
        set(host, [
          head("nav.specials", "", [
            ui.node("button", { type: "button", class: "button primary", text: ui.t("action.add") + " " + ui.t("label.collection"), onclick: function () { createCollection(); } }),
            ui.node("button", { type: "button", class: "button secondary", text: ui.t("action.add") + " " + ui.t("label.item"), onclick: function () { createItem(collections); } })
          ]),
          ui.toolbar([
            collectionSelect,
            ui.node("label", { class: "admin-check" }, [toggle, document.createTextNode(" " + ui.t("status.deleted"))])
          ]),
          ui.section(ui.t("label.collection"), collectionTable),
          ui.section(ui.t("label.item"), table),
          selectedBranch ? null : ui.notice(ui.t("status.noBranch"))
        ]);
      }).catch(function (err) {
        set(host, ui.errorBlock(ui.apiError(err), load));
      });
    }

    function collectionFields(item) {
      return [
        item ? null : { name: "collection_code", labelKey: "label.code", required: true, maxlength: 48, pattern: "[a-z0-9][a-z0-9-]{1,46}" },
        { name: "start_date", labelKey: "label.startDate", type: "date" },
        { name: "end_date", labelKey: "label.endDate", type: "date" },
        { name: "sort_order", labelKey: "label.sortOrder", type: "number", min: 0, required: true },
        { name: "is_active", labelKey: "label.active", type: "checkbox" }
      ].filter(Boolean).concat(util.translationFields(!item));
    }

    function collectionPayload(values, create) {
      var payload = {
        start_date: util.nullable(values.start_date),
        end_date: util.nullable(values.end_date),
        sort_order: Number(values.sort_order),
        is_active: values.is_active
      };
      if (create) payload.collection_code = values.collection_code.trim();
      var translations = util.translationsFrom(values);
      if (translations.length || create) payload.translations = translations;
      return payload;
    }

    function createCollection() {
      ui.formDialog({
        title: ui.t("action.add") + " " + ui.t("label.collection"),
        fields: collectionFields(null),
        values: { sort_order: 0, is_active: true },
        onSubmit: function (values) {
          return api.post("/admin/special-collections", collectionPayload(values, true)).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function editCollection(item) {
      ui.formDialog({
        title: ui.t("action.edit") + " " + item.collection_code,
        fields: collectionFields(item),
        values: {
          start_date: util.dateOnly(item.start_date),
          end_date: util.dateOnly(item.end_date),
          sort_order: item.sort_order,
          is_active: item.is_active,
          enName: "", enDescription: "", zhName: "", zhDescription: ""
        },
        note: ui.t("status.translationNote"),
        onSubmit: function (values) {
          return api.patch("/admin/special-collections/" + encodeURIComponent(item.id), collectionPayload(values, false)).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function deactivateCollection(item) {
      ui.confirm(ui.t("action.delete"), ui.t("status.confirmDelete"), ui.t("action.delete")).then(function (ok) {
        if (!ok) return;
        api.del("/admin/special-collections/" + encodeURIComponent(item.id)).then(function () {
          ui.toast(ui.t("status.deleted"), "success");
          load();
        }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
      });
    }

    function itemFields(collections, item) {
      return [
        item ? null : { name: "item_code", labelKey: "label.code", required: true, maxlength: 64, pattern: "[a-z0-9][a-z0-9-]{1,62}" },
        { name: "collection_id", labelKey: "label.collection", type: "select", required: true, options: collections.map(function (row) { return { value: row.id, label: row.collection_code }; }) },
        { name: "image_url", labelKey: "label.imageUrl", type: "url", full: true },
        { name: "default_price", labelKey: "label.defaultPrice", type: "number", min: 0.01, step: "0.01" },
        { name: "default_currency_code", labelKey: "label.defaultCurrency", type: "select", allowEmpty: true, options: [{ value: "CNY", label: "CNY" }, { value: "SGD", label: "SGD" }] },
        { name: "availability_status", labelKey: "label.availabilityStatus", type: "select", required: true, options: util.optionList(["available", "unavailable", "on_request", "discontinued"]) },
        { name: "sort_order", labelKey: "label.sortOrder", type: "number", min: 0, required: true }
      ].filter(Boolean).concat(util.translationFields(!item));
    }

    function itemPayload(values, create) {
      var hasPrice = values.default_price !== null && values.default_price !== undefined && values.default_price !== "";
      var hasCurrency = Boolean(values.default_currency_code);
      if (hasPrice !== hasCurrency) throw new Error(ui.t("label.defaultPrice") + " / " + ui.t("label.defaultCurrency"));
      var payload = {
        collection_id: values.collection_id,
        image_url: util.nullable(values.image_url.trim()),
        default_price: hasPrice ? Number(values.default_price) : null,
        default_currency_code: hasCurrency ? values.default_currency_code : null,
        availability_status: values.availability_status,
        sort_order: Number(values.sort_order)
      };
      if (create) payload.item_code = values.item_code.trim();
      var translations = util.translationsFrom(values);
      if (translations.length || create) payload.translations = translations;
      return payload;
    }

    function createItem(collections) {
      if (!collections.length) {
        ui.toast(ui.t("label.collection") + " " + ui.t("label.required"), "error");
        return;
      }
      ui.formDialog({
        title: ui.t("action.add") + " " + ui.t("label.item"),
        fields: itemFields(collections, null),
        values: { availability_status: "available", sort_order: 0 },
        onSubmit: function (values) {
          var payload;
          try {
            payload = itemPayload(values, true);
          } catch (err) {
            ui.toast(err.message, "error");
            return Promise.reject(err);
          }
          return api.post("/admin/special-items", payload).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function editItem(item, collections) {
      ui.formDialog({
        title: ui.t("action.edit") + " " + item.item_code,
        fields: itemFields(collections, item),
        values: {
          collection_id: item.collection_id,
          image_url: item.image_url || "",
          default_price: item.default_price === null || item.default_price === undefined ? "" : item.default_price,
          default_currency_code: item.default_currency_code || "",
          availability_status: item.availability_status,
          sort_order: item.sort_order,
          enName: "", enDescription: "", zhName: "", zhDescription: ""
        },
        note: ui.t("status.translationNote"),
        onSubmit: function (values) {
          var payload;
          try {
            payload = itemPayload(values, false);
          } catch (err) {
            ui.toast(err.message, "error");
            return Promise.reject(err);
          }
          return api.patch("/admin/special-items/" + encodeURIComponent(item.id), payload).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function restoreItem(item) {
      api.post("/admin/special-items/" + encodeURIComponent(item.id) + "/restore", {}).then(function () {
        ui.toast("Restored", "success");
        load();
      }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
    }

    function restoreCollection(item) {
      api.post("/admin/special-collections/" + encodeURIComponent(item.id) + "/restore", {}).then(function () {
        ui.toast("Restored", "success");
        load();
      }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
    }

    function deactivateItem(item) {
      ui.confirm(ui.t("action.delete"), ui.t("status.confirmDelete"), ui.t("action.delete")).then(function (ok) {
        if (!ok) return;
        api.del("/admin/special-items/" + encodeURIComponent(item.id)).then(function () {
          ui.toast(ui.t("status.deleted"), "success");
          load();
        }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
      });
    }

    function addSpecialPrice(item) {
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
          return api.post("/admin/special-items/" + encodeURIComponent(item.id) + "/prices", {
            restaurant_id: window.LN_ADMIN_APP.state.branchId,
            price: Number(values.price),
            effective_from: values.effective_from,
            effective_until: util.nullable(values.effective_until),
            is_active: values.is_active
          }).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function addSpecialAvailability(item) {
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
          return api.post("/admin/special-items/" + encodeURIComponent(item.id) + "/availability", {
            restaurant_id: window.LN_ADMIN_APP.state.branchId,
            is_available: values.is_available,
            reason_code: util.nullable(values.reason_code.trim()),
            effective_from: values.effective_from,
            effective_until: util.nullable(values.effective_until)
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

  function gallery(host) {
    if (!util.guard(host, "menu.manage")) return Promise.resolve(false);
    var selected = util.requireBranch(host);
    if (!selected) return Promise.resolve(false);
    return util.run(host, "menu.manage", function () {
      return api.publicGet("/restaurants/" + encodeURIComponent(selected.id) + "/gallery", {
        language: api.apiLanguage(), limit: 100
      }).then(function (rows) {
        var grid = ui.node("div", { class: "admin-gallery-grid" }, rows.map(function (row) {
          return ui.node("figure", { class: "admin-gallery-item" }, [
            ui.node("img", { src: row.image_url, alt: row.alt_text || row.caption || row.category_code, loading: "lazy" }),
            ui.node("div", {}, [
              ui.node("strong", { text: row.category_code }),
              ui.node("div", { text: row.caption || row.alt_text || "—" }),
              ui.node("div", { class: "admin-inline-meta", text: row.language_code || "—" })
            ])
          ]);
        }));
        return [
          head("nav.gallery", "label.branch"),
          ui.notice(ui.t("status.gap")),
          ui.notice(selected.label),
          rows.length ? grid : ui.empty()
        ];
      });
    });
  }

  function inboxScreen(host, kind) {
    if (!util.guardAny(host, ["inbox.manage", "dashboard.read"])) return Promise.resolve(false);
    return util.runAny(host, ["inbox.manage", "dashboard.read"], function () {
      var query = window.LN_ADMIN_APP.state.branchId ? { restaurant_id: window.LN_ADMIN_APP.state.branchId } : {};
      return api.get("/admin/inbox", query).then(function (data) {
        var rows = kind === "enquiries" ? (data.enquiries || []) : (data.feedback || []);
        var list = ui.node("div", {}, rows.map(function (row) {
          var isEnq = kind === "enquiries";
          var statuses = isEnq ? ["pending", "confirmed", "declined", "cancelled", "completed"] : ["hidden", "published", "archived"];
          var statusSel = ui.node("select", {}, statuses.map(function (s) {
            return ui.node("option", { value: s, text: s, selected: s === (isEnq ? row.status : row.publication_status) });
          }));
          var note = ui.node("textarea", { rows: 2, placeholder: isEnq ? "Internal notes" : "Admin response" });
          note.value = (isEnq ? row.admin_notes : row.admin_response) || "";
          var saveBtn = ui.node("button", {
            type: "button",
            class: "button primary small",
            text: ui.t("action.save"),
            onclick: function () {
              var body = isEnq
                ? { status: statusSel.value, admin_notes: note.value }
                : { publication_status: statusSel.value, admin_response: note.value };
              var path = (isEnq ? "/admin/inbox/enquiries/" : "/admin/inbox/feedback/") + encodeURIComponent(row.id);
              api.patch(path, body).then(function () {
                ui.toast(ui.t("status.saved"), "success");
              }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
            }
          });
          return ui.node("article", { class: "admin-panel", style: "margin-bottom:12px" }, [
            ui.node("h3", { text: (row.customer_name || "Anonymous") + " · " + (row.branch_name || row.country_code || "") + (isEnq ? "" : " · " + row.rating + "/5") }),
            ui.node("p", { class: "admin-inline-meta", text: (isEnq ? row.email + " · " : "") + ui.formatDate(row.created_at, true) }),
            ui.node("p", { text: isEnq ? row.customer_message : row.feedback_message }),
            ui.node("div", { class: "admin-row-actions" }, [statusSel, note, saveBtn])
          ]);
        }));
        return [
          head(kind === "enquiries" ? "nav.enquiries" : "nav.feedback", ""),
          rows.length ? list : ui.empty()
        ];
      });
    });
  }

  function operationsGap(host, routeId, countKey) {
    return inboxScreen(host, routeId === "nav.enquiries" ? "enquiries" : "feedback");
  }

  function users(host) {
    if (!util.guard(host, "admin.user.manage")) return Promise.resolve(false);
    var params = { page: 1, page_size: 25, search: "" };

    function load() {
      set(host, ui.loading());
      return Promise.all([
        api.get("/admin/users", params),
        api.get("/admin/roles")
      ]).then(function (results) {
        var data = results[0];
        var roles = results[1];
        var roleNames = {};
        roles.forEach(function (row) { roleNames[row.role_code] = row.role_name; });
        var table = ui.table([
          { key: "username", labelKey: "label.username", render: function (row) {
            return ui.node("div", {}, [
              ui.node("strong", { text: row.username }),
              ui.node("div", { class: "admin-inline-meta", text: row.email })
            ]);
          } },
          { key: "role_code", labelKey: "label.role", render: function (row) { return roleNames[row.role_code] || row.role_code; } },
          { key: "is_active", labelKey: "label.status", render: function (row) { return ui.boolBadge(row.is_active); } },
          { key: "last_login_at", labelKey: "label.lastLogin", render: function (row) { return ui.formatDate(row.last_login_at, true); } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return util.action([
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.edit"), onclick: function () { edit(row, roles); } }),
              ui.node("button", { type: "button", class: "button secondary small", text: ui.t("action.scopes"), onclick: function () { scopes(row); } })
            ]);
          } }
        ], data.items || []);
        set(host, [
          head("nav.users", "", []),
          ui.toolbar([ui.node("form", { class: "admin-inline-form", onsubmit: function (event) {
            event.preventDefault();
            params.search = event.target.elements.search.value.trim();
            params.page = 1;
            load();
          } }, [
            ui.node("input", { type: "search", name: "search", value: params.search, placeholder: ui.t("action.search"), "aria-label": ui.t("action.search") }),
            ui.node("button", { type: "submit", class: "button secondary small", text: ui.t("action.search") })
          ])]),
          ui.section(ui.t("nav.users"), table),
          ui.pager(data.total, data.page, data.page_size, function (page) { params.page = page; load(); })
        ]);
      }).catch(function (err) {
        set(host, ui.errorBlock(ui.apiError(err), load));
      });
    }

    function edit(row, roles) {
      ui.formDialog({
        title: ui.t("action.edit") + " " + row.username,
        fields: [
          { name: "role_code", labelKey: "label.role", type: "select", required: true, options: roles.map(function (item) { return { value: item.role_code, label: item.role_name || item.role_code }; }) },
          { name: "is_active", labelKey: "label.active", type: "checkbox" }
        ],
        values: { role_code: row.role_code, is_active: row.is_active },
        onSubmit: function (values) {
          return api.patch("/admin/users/" + encodeURIComponent(row.id), {
            role_code: values.role_code,
            is_active: values.is_active
          }).then(function () {
            ui.toast(ui.t("status.saved"), "success");
            load();
          });
        }
      });
    }

    function scopes(row) {
      set(host, ui.loading());
      api.get("/admin/users/" + encodeURIComponent(row.id) + "/scopes").then(function (data) {
        var selectedIds = data.restaurant_ids || [];
        var list = ui.node("div", { class: "admin-permission-list" }, window.LN_ADMIN_APP.state.branches.map(function (item) {
          var checkbox = ui.node("input", {
            type: "checkbox",
            name: "restaurant:" + item.id,
            checked: selectedIds.indexOf(item.id) >= 0
          });
          return ui.node("label", { class: "admin-permission-item" }, [checkbox, ui.node("span", { text: item.label })]);
        }));
        return ui.openDialog({
          title: ui.t("action.scopes") + " · " + row.username,
          content: [list],
          onConfirm: function (helpers) {
            var ids = [];
            Array.prototype.forEach.call(helpers.dialog.querySelectorAll('input[name^="restaurant:"]'), function (checkbox) {
              if (checkbox.checked) ids.push(checkbox.name.slice("restaurant:".length));
            });
            return api.put("/admin/users/" + encodeURIComponent(row.id) + "/scopes", { restaurant_ids: ids }).then(function () {
              ui.toast(ui.t("status.saved"), "success");
              helpers.close(true);
              load();
            });
          }
        });
      }).catch(function (err) {
        ui.toast(ui.apiError(err), "error");
        load();
      });
    }

    load();
    return Promise.resolve(true);
  }

  function roles(host) {
    if (!util.guard(host, "admin.rbac.manage")) return Promise.resolve(false);
    var selectedRole = "";

    function load() {
      set(host, ui.loading());
      return Promise.all([
        api.get("/admin/roles"),
        api.get("/admin/permissions")
      ]).then(function (results) {
        var roles = results[0];
        var permissions = results[1];
        if (!roles.some(function (row) { return row.role_code === selectedRole; })) {
          selectedRole = roles.length ? roles[0].role_code : "";
        }
        var roleSelect = ui.node("select", {
          "aria-label": ui.t("label.role"),
          onchange: function () { selectedRole = roleSelect.value; load(); }
        });
        roles.forEach(function (row) {
          roleSelect.appendChild(ui.node("option", { value: row.role_code, text: row.role_name || row.role_code, selected: row.role_code === selectedRole }));
        });
        var currentRole = roles.filter(function (row) { return row.role_code === selectedRole; })[0];
        return api.get("/admin/roles/" + encodeURIComponent(selectedRole) + "/permissions").then(function (granted) {
          var grantedCodes = granted.permission_codes || [];
          var permissionList = ui.node("div", { class: "admin-permission-list" }, permissions.map(function (item) {
            var checkbox = ui.node("input", {
              type: "checkbox",
              id: "admin-permission-" + item.permission_code,
              name: "permission:" + item.permission_code,
              checked: grantedCodes.indexOf(item.permission_code) >= 0
            });
            var metaButton = ui.node("button", {
              type: "button",
              class: "button link small",
              text: ui.t("action.edit"),
              onclick: function () { editPermission(item); }
            });
            return ui.node("div", { class: "admin-permission-item" }, [
              checkbox,
              ui.node("label", { for: checkbox.id, text: item.permission_code }),
              metaButton
            ]);
          }));
          var roleForm = ui.empty();
          if (currentRole) {
            roleForm = ui.node("form", { class: "admin-form", onsubmit: function (event) {
              event.preventDefault();
              var form = event.target;
              api.patch("/admin/roles/" + encodeURIComponent(selectedRole), {
                role_name: form.elements.role_name.value.trim(),
                description: util.nullable(form.elements.description.value.trim()),
                is_active: form.elements.is_active.checked
              }).then(function () {
                ui.toast(ui.t("status.saved"), "success");
                load();
              }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
            } });
            roleForm.appendChild(ui.node("div", { class: "admin-form-grid" }, [
              ui.field({ name: "role_name", labelKey: "label.name", required: true, maxlength: 120 }, currentRole.role_name),
              ui.field({ name: "description", labelKey: "label.description", type: "textarea", maxlength: 10000 }, currentRole.description || ""),
              ui.field({ name: "is_active", labelKey: "label.active", type: "checkbox" }, currentRole.is_active)
            ]));
            roleForm.appendChild(ui.node("div", { class: "admin-page-actions" }, ui.node("button", { type: "submit", class: "button primary", text: ui.t("action.save") })));
          }
          set(host, [
            head("nav.roles", "", []),
            ui.toolbar([roleSelect]),
            ui.section(ui.t("label.role"), roleForm),
            ui.section(ui.t("action.permissions"), [
              permissionList,
              ui.node("div", { class: "admin-page-actions" }, ui.node("button", {
                type: "button",
                class: "button primary",
                text: ui.t("action.save"),
                onclick: function () {
                  var codes = [];
                  Array.prototype.forEach.call(permissionList.querySelectorAll('input[name^="permission:"]'), function (checkbox) {
                    if (checkbox.checked) codes.push(checkbox.name.slice("permission:".length));
                  });
                  api.put("/admin/roles/" + encodeURIComponent(selectedRole) + "/permissions", { permission_codes: codes }).then(function () {
                    ui.toast(ui.t("status.saved"), "success");
                    load();
                  }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
                }
              }))
            ])
          ]);
        });
      }).catch(function (err) {
        set(host, ui.errorBlock(ui.apiError(err), load));
      });
    }

    function editPermission(item) {
      ui.formDialog({
        title: ui.t("action.edit") + " " + item.permission_code,
        fields: [
          { name: "description", labelKey: "label.description", type: "textarea", maxlength: 10000 },
          { name: "is_active", labelKey: "label.active", type: "checkbox" }
        ],
        values: { description: item.description || "", is_active: item.is_active },
        onSubmit: function (values) {
          return api.patch("/admin/permissions/" + encodeURIComponent(item.permission_code), {
            description: util.nullable(values.description.trim()),
            is_active: values.is_active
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

  function sessions(host) {
    return util.run(host, null, function () {
      return api.sessions().then(function (data) {
        var table = ui.table([
          { key: "created_at", labelKey: "label.created", render: function (row) { return ui.formatDate(row.created_at, true); } },
          { key: "expires_at", labelKey: "label.expires", render: function (row) { return ui.formatDate(row.expires_at, true); } },
          { key: "is_current", labelKey: "label.current", render: function (row) { return ui.boolBadge(row.is_current); } },
          { key: "revoked_at", labelKey: "label.status", render: function (row) { return row.revoked_at ? ui.badge("Revoked", "muted") : ui.badge("Active", "success"); } },
          { key: "actions", labelKey: "label.actions", render: function (row) {
            return row.revoked_at ? "—" : util.action([
              ui.node("button", {
                type: "button",
                class: "button danger small",
                text: ui.t("action.revoke"),
                onclick: function () { revoke(row); }
              })
            ]);
          } }
        ], data.sessions || []);
        return [
          head("nav.sessions", "", [
            ui.node("button", { type: "button", class: "button secondary", text: ui.t("action.revokeOthers"), onclick: revokeOthers })
          ]),
          ui.section(ui.t("nav.sessions"), table)
        ];
      });
    });
  }

  function revoke(row) {
    ui.confirm(ui.t("action.revoke"), ui.t("status.confirmRevoke"), ui.t("action.revoke")).then(function (ok) {
      if (!ok) return;
      api.revokeSession(row.id).then(function () {
        if (row.is_current) {
          ui.toast(ui.t("status.loggedOut"), "success");
          window.setTimeout(function () { window.location.href = "login.html"; }, 900);
          return;
        }
        ui.toast(ui.t("status.saved"), "success");
        window.LN_ADMIN_APP.reload();
      }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
    });
  }

  function revokeOthers() {
    ui.confirm(ui.t("action.revokeOthers"), ui.t("status.confirmRevokeOthers"), ui.t("action.revokeOthers")).then(function (ok) {
      if (!ok) return;
      api.revokeOtherSessions().then(function (data) {
        ui.toast((data && data.revoked_count || 0) + " " + ui.t("action.revoke"), "success");
        window.LN_ADMIN_APP.reload();
      }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
    });
  }

  function password(host) {
    return util.run(host, null, function () {
      var form = ui.node("form", { class: "admin-form", onsubmit: function (event) {
        event.preventDefault();
        var current = form.elements.current_password.value;
        var next = form.elements.new_password.value;
        var confirmation = form.elements.confirmation.value;
        var button = form.querySelector('button[type="submit"]');
        if (next.length < 12 || next !== confirmation) {
          ui.toast(ui.t("label.required"), "error");
          return;
        }
        button.disabled = true;
        api.changePassword(current, next, confirmation).then(function () {
          ui.toast(ui.t("status.passwordChanged"), "success");
          window.setTimeout(function () { window.location.href = "login.html"; }, 1100);
        }).catch(function (err) {
          ui.toast(ui.apiError(err), "error");
          button.disabled = false;
        });
      } });
      form.appendChild(ui.node("div", { class: "admin-form-grid" }, [
        ui.field({ name: "current_password", labelKey: "label.currentPassword", type: "password", required: true, autocomplete: "current-password" }),
        ui.field({ name: "new_password", labelKey: "label.newPassword", type: "password", required: true, minlength: 12, maxlength: 128, autocomplete: "new-password" }),
        ui.field({ name: "confirmation", labelKey: "label.confirmPassword", type: "password", required: true, minlength: 12, maxlength: 128, autocomplete: "new-password" })
      ]));
      form.appendChild(ui.node("div", { class: "admin-page-actions" }, ui.node("button", { type: "submit", class: "button primary", text: ui.t("action.save") })));
      return [
        head("nav.password", "label.security"),
        ui.section(ui.t("nav.password"), form)
      ];
    });
  }

  function siteSettings(host) {
    if (!util.guardAny(host, ["site.content.manage", "restaurant.manage"])) return Promise.resolve(false);
    set(host, ui.loading());
    return api.get("/admin/site/settings").catch(function () { return api.publicGet("/site/settings"); }).then(function (settings) {
      settings = settings || {};
      var form = ui.node("form", { class: "admin-form" });
      var fields = [
        { name: "dianping_url", label: "Dianping review URL" },
        { name: "map_query_zh", label: "Chinese map search text" },
        { name: "map_amap_url", label: "Amap URL" },
        { name: "map_baidu_url", label: "Baidu Maps URL" },
        { name: "address_zh", label: "Chinese address" }
      ];
      fields.forEach(function (field) {
        form.appendChild(ui.field({ name: field.name, label: field.label, full: true }, settings[field.name] || ""));
      });
      form.appendChild(ui.node("p", { class: "admin-inline-meta", text: "Leave the Dianping URL empty to hide the review panel. Leave a map URL empty to build it from the Chinese search text." }));
      form.appendChild(ui.node("button", { type: "submit", class: "button primary", text: ui.t("action.save") }));
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        var body = {};
        fields.forEach(function (field) { body[field.name] = (form.elements[field.name].value || "").trim(); });
        api.put("/admin/site/settings", body).then(function () {
          ui.toast(ui.t("status.saved"), "success");
        }).catch(function (err) { ui.toast(ui.apiError(err), "error"); });
      });
      set(host, [head("nav.settings", ""), ui.section(ui.t("nav.settings"), form)]);
      return true;
    }).catch(function (err) {
      set(host, ui.errorBlock(ui.apiError(err), function () { siteSettings(host); }));
      return false;
    });
  }

  screens.specials = specials;
  screens.settings = siteSettings;
  screens.enquiries = function (host) {
    return operationsGap(host, "nav.enquiries", "label.pending");
  };
  screens.feedback = function (host) {
    return operationsGap(host, "nav.feedback", "label.unreviewed");
  };
  screens.users = users;
  screens.roles = roles;
  screens.sessions = sessions;
  screens.password = password;
})(window, document);
