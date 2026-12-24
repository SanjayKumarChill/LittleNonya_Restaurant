(function (window, document) {
  "use strict";

  var dictionary = {
    en: {
      "app.name": "Little Nonya Admin",
      "nav.dashboard": "Dashboard",
      "nav.restaurants": "Branches",
      "nav.menuCategories": "Menu categories",
      "nav.menuItems": "Menu items",
      "nav.translations": "Translations",
      "nav.pricing": "Branch pricing",
      "nav.availability": "Availability",
      "nav.specials": "Specials",
      "nav.gallery": "Gallery",
      "nav.enquiries": "Enquiries",
      "nav.feedback": "Feedback",
      "nav.users": "Admin users",
      "nav.roles": "Roles & permissions",
      "nav.sessions": "Sessions",
      "nav.password": "Password",
      "nav.login": "Sign in",
      "nav.logout": "Sign out",
      "action.add": "Add",
      "action.edit": "Edit",
      "action.delete": "Deactivate",
      "action.save": "Save",
      "action.saved": "Saved",
      "action.cancel": "Cancel",
      "action.close": "Close",
      "action.confirm": "Confirm",
      "action.refresh": "Refresh",
      "action.search": "Search",
      "action.retry": "Retry",
      "action.revoke": "Revoke",
      "action.revokeOthers": "Revoke other sessions",
      "action.scopes": "Branch scopes",
      "action.permissions": "Permissions",
      "action.view": "View",
      "status.loading": "Loading…",
      "status.empty": "Nothing to show yet.",
      "status.error": "Something went wrong.",
      "status.saved": "Changes saved.",
      "status.deleted": "Record deactivated.",
      "status.forbidden": "You do not have access to this screen.",
      "status.noBranch": "Select a branch first.",
      "status.confirmDelete": "Deactivate this record? It will no longer appear in public results.",
      "status.confirmRevoke": "Revoke this session?",
      "status.confirmRevokeOthers": "Revoke all other active sessions?",
      "status.sessionExpired": "Your session has expired. Please sign in again.",
      "status.loggedOut": "Signed out.",
      "status.passwordChanged": "Password changed. Please sign in again.",
      "status.gap": "This area has no admin write API yet. Showing read-only information only.",
      "status.priceNote": "Prices are immutable once created. Add a new price to change the amount; edit only the effective window or active flag.",
      "status.availabilityNote": "Availability start date is fixed. Add a new record to change it; edit reason, end date, and availability as needed.",
      "status.translationNote": "The admin API does not return current translations. Saving a form replaces all translations for that record.",
      "label.email": "Email",
      "label.password": "Password",
      "label.currentPassword": "Current password",
      "label.newPassword": "New password",
      "label.confirmPassword": "Confirm new password",
      "label.branch": "Branch",
      "label.allBranches": "All branches",
      "label.allCategories": "All categories",
      "label.allCollections": "All collections",
      "label.name": "Name",
      "label.code": "Code",
      "label.description": "Description",
      "label.active": "Active",
      "label.sortOrder": "Sort order",
      "label.startDate": "Start date",
      "label.endDate": "End date",
      "label.created": "Created",
      "label.expires": "Expires",
      "label.current": "Current",
      "label.role": "Role",
      "label.username": "Username",
      "label.lastLogin": "Last sign-in",
      "label.country": "Country",
      "label.currency": "Currency",
      "label.timezone": "Time zone",
      "label.city": "City",
      "label.address": "Address",
      "label.phone": "Phone",
      "label.whatsapp": "WhatsApp",
      "label.googleMaps": "Google Maps URL",
      "label.imageUrl": "Image URL",
      "label.availabilityStatus": "Availability status",
      "label.category": "Category",
      "label.collection": "Collection",
      "label.item": "Item",
      "label.itemType": "Item type",
      "label.price": "Price",
      "label.effectiveFrom": "Effective from",
      "label.effectiveUntil": "Effective until",
      "label.reasonCode": "Reason code",
      "label.isAvailable": "Available",
      "label.priceId": "Price ID",
      "label.availabilityId": "Availability ID",
      "label.enName": "English name",
      "label.enDescription": "English description",
      "label.zhName": "Chinese name",
      "label.zhDescription": "Chinese description",
      "label.badge": "Badge text",
      "label.externalLink": "External link",
      "label.defaultPrice": "Default price",
      "label.defaultCurrency": "Default currency",
      "label.page": "Page",
      "label.of": "of",
      "label.pageSize": "Rows per page",
      "label.language": "Language",
      "label.account": "Account",
      "label.security": "Security",
      "label.operations": "Operations",
      "label.people": "People",
      "label.system": "System",
      "label.month": "Month",
      "label.details": "Details",
      "label.actions": "Actions",
      "label.status": "Status",
      "label.title": "Title",
      "label.caption": "Caption",
      "label.alt": "Alt text",
      "label.updated": "Updated",
      "label.pending": "Pending",
      "label.unreviewed": "Unreviewed",
      "label.activeRestaurants": "Active branches",
      "label.activeUsers": "Active admins",
      "label.activeRoles": "Active roles",
      "label.activePermissions": "Active permissions",
      "label.quickLinks": "Quick links",
      "label.noPermission": "No permission",
      "label.yes": "Yes",
      "label.no": "No",
      "label.required": "Required",
      "label.optional": "Optional",
      "label.forgot": "Forgot password?",
      "label.resetInstructions": "Send reset instructions",
      "label.backToLogin": "Back to sign in",
      "label.resetTitle": "Reset password",
      "label.resetSent": "If the account is eligible, reset instructions will be sent.",
      "label.resetDone": "Password reset successfully. Please sign in again.",
      "label.signInTitle": "Sign in to Little Nonya",
      "label.signInSubtitle": "Enter the admin password to continue.",
      "label.welcome": "Welcome back"
    },
    zh: {
      "app.name": "小娘惹管理后台",
      "nav.dashboard": "仪表盘",
      "nav.restaurants": "分店",
      "nav.menuCategories": "菜单分类",
      "nav.menuItems": "菜单项目",
      "nav.translations": "多语言内容",
      "nav.pricing": "分店价格",
      "nav.availability": "可售状态",
      "nav.specials": "特别菜单",
      "nav.gallery": "图库",
      "nav.enquiries": "咨询",
      "nav.feedback": "反馈",
      "nav.users": "管理员",
      "nav.roles": "角色与权限",
      "nav.sessions": "会话",
      "nav.password": "密码",
      "nav.login": "登录",
      "nav.logout": "退出",
      "action.add": "新增",
      "action.edit": "编辑",
      "action.delete": "停用",
      "action.save": "保存",
      "action.saved": "已保存",
      "action.cancel": "取消",
      "action.close": "关闭",
      "action.confirm": "确认",
      "action.refresh": "刷新",
      "action.search": "搜索",
      "action.retry": "重试",
      "action.revoke": "撤销",
      "action.revokeOthers": "撤销其他会话",
      "action.scopes": "分店范围",
      "action.permissions": "权限",
      "action.view": "查看",
      "status.loading": "加载中…",
      "status.empty": "暂无内容。",
      "status.error": "发生错误。",
      "status.saved": "更改已保存。",
      "status.deleted": "记录已停用。",
      "status.forbidden": "你没有访问此页面的权限。",
      "status.noBranch": "请先选择分店。",
      "status.confirmDelete": "确定停用此记录？它将不再出现在公开页面中。",
      "status.confirmRevoke": "确定撤销此会话？",
      "status.confirmRevokeOthers": "确定撤销其他所有有效会话？",
      "status.sessionExpired": "登录已过期，请重新登录。",
      "status.loggedOut": "已退出登录。",
      "status.passwordChanged": "密码已更改，请重新登录。",
      "status.gap": "此模块尚无后台写入接口，仅显示只读信息。",
      "status.priceNote": "价格创建后不可修改金额。如需改价请新增价格记录；只能编辑生效日期和启用状态。",
      "status.availabilityNote": "可售状态记录的开始日期不可修改；如需调整请新增记录。原因、结束日期和可售状态可直接编辑。",
      "status.translationNote": "后台接口不返回当前翻译内容。保存表单会替换该记录的全部翻译。",
      "label.email": "邮箱",
      "label.password": "密码",
      "label.currentPassword": "当前密码",
      "label.newPassword": "新密码",
      "label.confirmPassword": "确认新密码",
      "label.branch": "分店",
      "label.allBranches": "所有分店",
      "label.allCategories": "所有分类",
      "label.allCollections": "所有合集",
      "label.name": "名称",
      "label.code": "代码",
      "label.description": "描述",
      "label.active": "启用",
      "label.sortOrder": "排序",
      "label.startDate": "开始日期",
      "label.endDate": "结束日期",
      "label.created": "创建时间",
      "label.expires": "过期时间",
      "label.current": "当前",
      "label.role": "角色",
      "label.username": "用户名",
      "label.lastLogin": "上次登录",
      "label.country": "国家",
      "label.currency": "货币",
      "label.timezone": "时区",
      "label.city": "城市",
      "label.address": "地址",
      "label.phone": "电话",
      "label.whatsapp": "WhatsApp",
      "label.googleMaps": "谷歌地图链接",
      "label.imageUrl": "图片链接",
      "label.availabilityStatus": "可售状态",
      "label.category": "分类",
      "label.collection": "合集",
      "label.item": "项目",
      "label.itemType": "项目类型",
      "label.price": "价格",
      "label.effectiveFrom": "生效开始",
      "label.effectiveUntil": "生效结束",
      "label.reasonCode": "原因代码",
      "label.isAvailable": "可售",
      "label.priceId": "价格 ID",
      "label.availabilityId": "可售记录 ID",
      "label.enName": "英文名称",
      "label.enDescription": "英文描述",
      "label.zhName": "中文名称",
      "label.zhDescription": "中文描述",
      "label.badge": "标签文字",
      "label.externalLink": "外部链接",
      "label.defaultPrice": "默认价格",
      "label.defaultCurrency": "默认货币",
      "label.page": "第",
      "label.of": "页，共",
      "label.pageSize": "每页行数",
      "label.language": "语言",
      "label.account": "账户",
      "label.security": "安全",
      "label.operations": "运营",
      "label.people": "人员",
      "label.system": "系统",
      "label.details": "详情",
      "label.actions": "操作",
      "label.status": "状态",
      "label.title": "标题",
      "label.caption": "说明",
      "label.alt": "替代文字",
      "label.updated": "更新",
      "label.pending": "待处理",
      "label.unreviewed": "未审核",
      "label.activeRestaurants": "启用分店",
      "label.activeUsers": "启用管理员",
      "label.activeRoles": "启用角色",
      "label.activePermissions": "启用权限",
      "label.quickLinks": "快捷入口",
      "label.noPermission": "无权限",
      "label.yes": "是",
      "label.no": "否",
      "label.required": "必填",
      "label.optional": "可选",
      "label.forgot": "忘记密码？",
      "label.resetInstructions": "发送重置说明",
      "label.backToLogin": "返回登录",
      "label.resetTitle": "重置密码",
      "label.resetSent": "如果账户符合条件，重置说明将被发送。",
      "label.resetDone": "密码已重置，请重新登录。",
      "label.signInTitle": "登录小娘惹管理后台",
      "label.signInSubtitle": "管理分店、菜单内容和运营信息。",
      "label.welcome": "欢迎回来"
    }
  };

  var permissions = [];
  var toastRoot = null;

  function lang() {
    var current = document.documentElement ? document.documentElement.getAttribute("data-lang") : "en";
    return current === "zh" ? "zh" : "en";
  }

  function t(key) {
    var table = dictionary[lang()] || dictionary.en;
    return table[key] || dictionary.en[key] || key;
  }

  function setLanguage(value) {
    var next = value === "zh" ? "zh" : "en";
    document.documentElement.setAttribute("data-lang", next);
    document.documentElement.setAttribute("lang", next === "zh" ? "zh-Hans" : "en");
    try {
      window.sessionStorage.setItem("ln-admin-lang", next);
    } catch (err) {
      return;
    }
  }

  function initLanguage() {
    var stored = null;
    try {
      stored = window.sessionStorage.getItem("ln-admin-lang");
    } catch (err) {
      stored = null;
    }
    setLanguage(stored || lang());
    return lang();
  }

  function apiError(error) {
    return window.LN_ADMIN_API ? window.LN_ADMIN_API.formatError(error) : String(error && error.message || error);
  }

  function node(tag, attrs, children) {
    var element = document.createElement(tag);
    attrs = attrs || {};
    Object.keys(attrs).forEach(function (key) {
      var value = attrs[key];
      if (value === null || value === undefined || value === false) return;
      if (key === "class") element.className = value;
      else if (key === "text") element.textContent = value;
      else if (key === "html") element.innerHTML = value;
      else if (key === "dataset") {
        Object.keys(value).forEach(function (dataKey) {
          element.dataset[dataKey] = value[dataKey];
        });
      } else if (key.slice(0, 2) === "on" && typeof value === "function") {
        element.addEventListener(key.slice(2).toLowerCase(), value);
      } else if (value === true) {
        element.setAttribute(key, "");
      } else {
        element.setAttribute(key, String(value));
      }
    });
    append(element, children);
    return element;
  }

  function append(parent, children) {
    if (children === null || children === undefined) return parent;
    if (!Array.isArray(children)) children = [children];
    children.forEach(function (child) {
      if (child === null || child === undefined || child === false) return;
      parent.appendChild(typeof child === "object" && child.nodeType ? child : document.createTextNode(String(child)));
    });
    return parent;
  }

  function clear(element) {
    while (element && element.firstChild) element.removeChild(element.firstChild);
    return element;
  }

  function set(element, children) {
    clear(element);
    return append(element, children);
  }

  function stateBlock(kind, title, message, action) {
    var content = [
      node("div", { class: "admin-state-icon", text: kind === "error" ? "!" : kind === "empty" ? "–" : "…" }),
      node("h3", { text: title || (kind === "error" ? t("status.error") : t("status.empty")) })
    ];
    if (message) content.push(node("p", { text: message }));
    if (action) content.push(action);
    return node("div", { class: "admin-state admin-state-" + kind, role: kind === "error" ? "alert" : "status" }, content);
  }

  function loading(message) {
    return stateBlock("loading", t("status.loading"), message || "");
  }

  function empty(message) {
    return stateBlock("empty", t("status.empty"), message || "");
  }

  function errorBlock(message, retry) {
    var action = retry ? node("button", { type: "button", class: "button secondary", text: t("action.retry"), onclick: retry }) : null;
    return stateBlock("error", t("status.error"), message || "", action);
  }

  function notice(message, kind) {
    return node("div", { class: "admin-notice admin-notice-" + (kind || "info"), role: "status", text: message });
  }

  function toast(message, kind) {
    if (!toastRoot) {
      toastRoot = document.getElementById("admin-toasts");
      if (!toastRoot) {
        toastRoot = node("div", { id: "admin-toasts", class: "admin-toasts", "aria-live": "polite" });
        document.body.appendChild(toastRoot);
      }
    }
    var item = node("div", { class: "admin-toast admin-toast-" + (kind || "info"), role: kind === "error" ? "alert" : "status" }, [
      node("span", { text: message }),
      node("button", { type: "button", "aria-label": t("action.close"), text: "×", onclick: function () { item.remove(); } })
    ]);
    toastRoot.appendChild(item);
    window.setTimeout(function () {
      if (item.parentNode) item.remove();
    }, 5200);
    return item;
  }

  function openDialog(options) {
    options = options || {};
    return new Promise(function (resolve) {
      var dialog = node("dialog", { class: "admin-dialog" });
      var body = node("div", { class: "admin-dialog-body" }, options.content || []);
      var buttons = node("div", { class: "admin-dialog-actions" });
      var settled = false;

      function finish(value) {
        if (settled) return;
        settled = true;
        if (dialog.open) dialog.close();
        if (dialog.parentNode) dialog.parentNode.removeChild(dialog);
        resolve(value);
      }

      var cancel = node("button", {
        type: "button",
        class: "button secondary",
        text: options.cancelLabel || t("action.cancel"),
        onclick: function () { finish(null); }
      });
      var confirmLabel = options.confirmLabel || t("action.save");
      var confirm = node("button", {
        type: "button",
        class: "button primary",
        text: confirmLabel,
        onclick: function () {
          if (options.onConfirm) {
            Promise.resolve(options.onConfirm({ close: finish, dialog: dialog, confirm: confirm })).catch(function (err) {
              confirm.disabled = false;
              toast(apiError(err), "error");
            });
          } else {
            finish(true);
          }
        }
      });
      buttons.appendChild(cancel);
      buttons.appendChild(confirm);
      dialog.appendChild(node("div", { class: "admin-dialog-head" }, [
        node("h2", { text: options.title || "" }),
        node("button", { type: "button", class: "admin-dialog-x", "aria-label": t("action.close"), text: "×", onclick: function () { finish(null); } })
      ]));
      dialog.appendChild(body);
      dialog.appendChild(buttons);
      dialog.addEventListener("cancel", function (event) {
        event.preventDefault();
        finish(null);
      });
      document.body.appendChild(dialog);
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
      var first = dialog.querySelector("input, select, textarea, button");
      if (first && typeof first.focus === "function") first.focus();
    });
  }

  function field(spec, value) {
    spec = spec || {};
    var wrapper = node("div", { class: "admin-field" + (spec.full ? " admin-field-full" : "") });
    var labelText = spec.labelKey ? t(spec.labelKey) : (spec.label || "");
    var id = "admin-field-" + Math.random().toString(36).slice(2);
    var control;

    if (spec.type === "checkbox") {
      control = node("input", { type: "checkbox", id: id, name: spec.name, checked: Boolean(value) });
      wrapper.appendChild(node("label", { class: "admin-check", for: id }, [control, document.createTextNode(" " + labelText)]));
    } else {
      wrapper.appendChild(node("label", { for: id, text: labelText + (spec.required ? " *" : "") }));
      if (spec.type === "select") {
        control = node("select", { id: id, name: spec.name, required: spec.required });
        var options = typeof spec.options === "function" ? spec.options() : (spec.options || []);
        if (spec.allowEmpty) control.appendChild(node("option", { value: "", text: spec.emptyLabel || "—" }));
        options.forEach(function (option) {
          control.appendChild(node("option", {
            value: option.value,
            text: option.labelKey ? t(option.labelKey) : (option.label || String(option.value)),
            selected: String(option.value) === String(value === null || value === undefined ? "" : value)
          }));
        });
      } else if (spec.type === "textarea") {
        control = node("textarea", {
          id: id,
          name: spec.name,
          rows: spec.rows || 4,
          required: spec.required,
          maxlength: spec.maxlength,
          placeholder: spec.placeholder || ""
        });
        control.value = value === null || value === undefined ? "" : String(value);
      } else {
        control = node("input", {
          id: id,
          name: spec.name,
          type: spec.type || "text",
          required: spec.required,
          min: spec.min,
          max: spec.max,
          step: spec.step,
          maxlength: spec.maxlength,
          pattern: spec.pattern,
          placeholder: spec.placeholder || "",
          autocomplete: spec.autocomplete || "off"
        });
        control.value = value === null || value === undefined ? "" : String(value);
      }
      wrapper.appendChild(control);
    }
    if (spec.helpKey) wrapper.appendChild(node("p", { class: "admin-field-help", text: t(spec.helpKey) }));
    else if (spec.help) wrapper.appendChild(node("p", { class: "admin-field-help", text: spec.help }));
    return wrapper;
  }

  function collect(form) {
    var result = {};
    Array.prototype.forEach.call(form.querySelectorAll("[name]"), function (control) {
      if (control.type === "checkbox") result[control.name] = control.checked;
      else if (control.type === "number") result[control.name] = control.value === "" ? null : Number(control.value);
      else result[control.name] = control.value;
    });
    return result;
  }

  function formDialog(options) {
    options = options || {};
    var values = options.values || {};
    var form = node("form", { class: "admin-form" });
    var grid = node("div", { class: "admin-form-grid" });
    (options.fields || []).forEach(function (spec) {
      grid.appendChild(field(spec, values[spec.name]));
    });
    form.appendChild(grid);
    if (options.note) form.appendChild(notice(options.note));
    return openDialog({
      title: options.title,
      confirmLabel: options.confirmLabel,
      cancelLabel: options.cancelLabel,
      content: [form],
      onConfirm: function (helpers) {
        if (typeof form.checkValidity === "function" && !form.checkValidity()) {
          form.reportValidity();
          return;
        }
        var payload = collect(form);
        helpers.confirm.disabled = true;
        return Promise.resolve(options.onSubmit(payload, helpers)).then(function (result) {
          helpers.close(result);
          return result;
        }).catch(function (err) {
          helpers.confirm.disabled = false;
          throw err;
        });
      }
    });
  }

  function confirmDialog(title, message, confirmLabel) {
    return openDialog({
      title: title || t("action.confirm"),
      confirmLabel: confirmLabel || t("action.confirm"),
      content: [node("p", { class: "admin-confirm-text", text: message || "" })]
    });
  }

  function table(columns, rows, options) {
    options = options || {};
    var head = node("thead");
    var headRow = node("tr");
    columns.forEach(function (column) {
      headRow.appendChild(node("th", { scope: "col", text: column.labelKey ? t(column.labelKey) : (column.label || "") }));
    });
    head.appendChild(headRow);
    var body = node("tbody");
    if (!rows || !rows.length) {
      var row = node("tr");
      row.appendChild(node("td", { colspan: String(columns.length) }, empty(options.emptyMessage || "")));
      body.appendChild(row);
    } else {
      rows.forEach(function (row) {
        var tr = node("tr");
        columns.forEach(function (column) {
          var content = typeof column.render === "function" ? column.render(row) : row[column.key];
          var td = node("td");
          if (content === null || content === undefined || content === "") td.textContent = "—";
          else if (content && content.nodeType) td.appendChild(content);
          else td.textContent = String(content);
          tr.appendChild(td);
        });
        body.appendChild(tr);
      });
    }
    return node("div", { class: "admin-table-wrap" }, node("table", { class: "admin-table" }, [head, body]));
  }

  function pager(total, page, pageSize, onChange) {
    var pages = Math.max(1, Math.ceil((total || 0) / (pageSize || 25)));
    var current = Math.min(Math.max(1, page || 1), pages);
    var prev = node("button", {
      type: "button",
      class: "button secondary small",
      text: "‹",
      disabled: current <= 1,
      onclick: function () { onChange(current - 1); }
    });
    var next = node("button", {
      type: "button",
      class: "button secondary small",
      text: "›",
      disabled: current >= pages,
      onclick: function () { onChange(current + 1); }
    });
    return node("div", { class: "admin-pager" }, [
      prev,
      node("span", { text: t("label.page") + " " + current + " " + t("label.of") + " " + pages + " (" + (total || 0) + ")" }),
      next
    ]);
  }

  function badge(text, kind) {
    return node("span", { class: "admin-badge admin-badge-" + (kind || "neutral"), text: text });
  }

  function boolBadge(value, trueText, falseText) {
    return badge(value ? (trueText || t("label.yes")) : (falseText || t("label.no")), value ? "success" : "muted");
  }

  function formatDate(value, includeTime) {
    if (!value) return "—";
    var date = new Date(value);
    if (isNaN(date.getTime())) return String(value);
    try {
      return new Intl.DateTimeFormat(lang() === "zh" ? "zh-CN" : "en-GB", {
        year: "numeric", month: "short", day: "2-digit",
        hour: includeTime ? "2-digit" : undefined,
        minute: includeTime ? "2-digit" : undefined,
        hour12: false
      }).format(date);
    } catch (err) {
      return date.toISOString().slice(0, includeTime ? 16 : 10);
    }
  }

  function formatMoney(value, currency) {
    if (value === null || value === undefined || value === "") return "—";
    var number = Number(value);
    if (isNaN(number)) return String(value);
    try {
      return new Intl.NumberFormat(lang() === "zh" ? "zh-CN" : "en-SG", {
        style: "currency", currency: currency || "CNY", minimumFractionDigits: 2
      }).format(number);
    } catch (err) {
      return (currency || "") + " " + number.toFixed(2);
    }
  }

  function setPermissions(list) {
    permissions = Array.isArray(list) ? list : [];
  }

  function can(code) {
    if (!code) return true;
    return permissions.indexOf("*") >= 0 || permissions.indexOf(code) >= 0;
  }

  function canAny(codes) {
    if (!codes || !codes.length) return true;
    return codes.some(can);
  }

  function toolbar(children) {
    return node("div", { class: "admin-toolbar" }, children);
  }

  function pageHeader(title, subtitle, actions) {
    return node("header", { class: "admin-page-head" }, [
      node("div", {}, [
        node("h1", { text: title }),
        subtitle ? node("p", { text: subtitle }) : null
      ]),
      actions ? node("div", { class: "admin-page-actions" }, actions) : null
    ]);
  }

  function section(title, children) {
    return node("section", { class: "admin-panel" }, [
      node("h2", { class: "admin-panel-title", text: title }),
      node("div", { class: "admin-panel-body" }, children)
    ]);
  }

  function today() {
    var now = new Date();
    var month = String(now.getMonth() + 1).padStart(2, "0");
    var day = String(now.getDate()).padStart(2, "0");
    return now.getFullYear() + "-" + month + "-" + day;
  }

  window.LN_ADMIN_UI = {
    t: t,
    lang: lang,
    initLanguage: initLanguage,
    setLanguage: setLanguage,
    apiError: apiError,
    node: node,
    append: append,
    set: set,
    clear: clear,
    loading: loading,
    empty: empty,
    errorBlock: errorBlock,
    notice: notice,
    toast: toast,
    openDialog: openDialog,
    formDialog: formDialog,
    confirm: confirmDialog,
    field: field,
    collect: collect,
    table: table,
    pager: pager,
    badge: badge,
    boolBadge: boolBadge,
    formatDate: formatDate,
    formatMoney: formatMoney,
    setPermissions: setPermissions,
    can: can,
    canAny: canAny,
    toolbar: toolbar,
    pageHeader: pageHeader,
    section: section,
    today: today
  };
})(window, document);
