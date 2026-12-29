(function (global) {
  "use strict";

  var api = global.LN_API;
  var doc = global.document;
  if (!api || !doc) return;

  var generation = 0;
  var activeBranch = null;

  function lang() {
    return api.uiLanguage();
  }

  function t(en, zh) {
    return lang() === "zh" ? zh : en;
  }

  function node(tag, className, value) {
    var item = doc.createElement(tag);
    if (className) item.className = className;
    if (value !== undefined && value !== null) item.textContent = String(value);
    return item;
  }

  function message(host, kind, value) {
    if (!host) return;
    var slot = null;
    for (var i = 0; i < host.children.length; i += 1) {
      if (host.children[i].classList && host.children[i].classList.contains("ln-state-message")) {
        slot = host.children[i];
        break;
      }
    }
    if (!slot) {
      slot = node("div", "ln-state-message");
      host.appendChild(slot);
    }
    slot.replaceChildren();
    if (!value) {
      slot.hidden = true;
      return;
    }
    slot.hidden = false;
    if (value && value.nodeType === 1) {
      slot.appendChild(value);
      return;
    }
    var line = node("p", "ln-state ln-state--" + kind, value);
    line.setAttribute("data-ln-state", kind);
    slot.appendChild(line);
  }

  function hostFor(reference, id, after) {
    var existing = doc.getElementById(id);
    if (existing) return existing;
    if (!reference || !reference.parentNode) return null;
    var host = node("div", "ln-state-host");
    host.id = id;
    if (after) reference.parentNode.insertBefore(host, reference.nextSibling);
    else reference.parentNode.insertBefore(host, reference);
    return host;
  }

  function removeOld(id) {
    var old = doc.getElementById(id);
    if (old && old.parentNode) old.parentNode.removeChild(old);
  }

  function indexed(rows) {
    var map = {};
    (Array.isArray(rows) ? rows : []).forEach(function (row) {
      if (row && row.id) map[row.id] = row;
    });
    return map;
  }

  function preferred(en, zh, field) {
    if (en && en[field]) return en[field];
    if (zh && zh[field]) return zh[field];
    return "";
  }

  function named(en, zh) {
    return preferred(en, zh, "name") || preferred(en, zh, "item_code") || preferred(en, zh, "collection_code") || "";
  }

  function described(en, zh) {
    if (lang() === "zh") return preferred(zh, en, "description");
    return preferred(en, zh, "description");
  }

  function priceOf(en, zh) {
    var price = preferred(en, zh, "price");
    var currency = preferred(en, zh, "currency_code");
    return api.formatPrice(price, currency);
  }

  function media(imageUrl, alt) {
    var button = node("button", "zoom dish-hit");
    button.type = "button";
    button.setAttribute("data-dish", "");
    button.setAttribute("data-full", imageUrl || "");
    button.setAttribute("data-alt", alt || "");
    button.setAttribute("aria-label", t("View dish: ", "查看菜品：") + (alt || ""));
    if (imageUrl) {
      var picture = doc.createElement("picture");
      var img = node("img");
      img.setAttribute("src", imageUrl);
      img.setAttribute("alt", "");
      img.setAttribute("loading", "lazy");
      picture.appendChild(img);
      button.appendChild(picture);
    } else {
      button.appendChild(node("span", "ln-no-media", t("Photo to be added", "图片待补充")));
    }
    return button;
  }

  function availabilityNote(item) {
    if (!item || item.is_available !== false) return null;
    var reason = item.availability_reason ? String(item.availability_reason) : "";
    return node("p", "ln-unavailable", t("Unavailable", "暂不供应") + (reason ? " · " + reason : ""));
  }

  function dishCard(itemEn, itemZh, group, kind) {
    var reference = itemEn || itemZh || {};
    var card = node("article", "menu-card");
    card.setAttribute("data-ln-source", "api");
    card.setAttribute("data-ln-kind", kind || "menu-item");
    if (reference.id) card.setAttribute("data-ln-entity-id", String(reference.id));
    if (reference.collection_id) card.setAttribute("data-ln-collection-id", String(reference.collection_id));
    card.setAttribute("data-group", group || reference.category_code || "");
    card.id = "ln-item-" + String(reference.id || "").replace(/[^A-Za-z0-9_-]/g, "");
    if (itemEn && itemEn.is_available === false) card.classList.add("ln-is-unavailable");

    var enName = named(itemEn, itemZh);
    var zhName = itemZh && itemZh.name ? itemZh.name : enName;
    card.appendChild(media(api.safeUrl(preferred(itemEn, itemZh, "image_url")), enName));

    var body = node("div", "body");
    var names = node("div", "dish-names");
    var zhNode = node("p", "name-zh", zhName);
    zhNode.setAttribute("lang", "zh-Hans");
    names.appendChild(zhNode);
    names.appendChild(node("p", "name-en", enName));
    body.appendChild(names);
    body.appendChild(node("p", "dish-desc", described(itemEn, itemZh)));
    body.appendChild(node("p", "ln-price", priceOf(itemEn, itemZh) || t("Price on request", "价格请咨询")));
    if (kind === "special-item" && reference.end_date) {
      body.appendChild(node("p", "meta", t("Available until ", "供应至 ") + String(reference.end_date)));
    }
    var note = availabilityNote(itemEn || itemZh);
    if (note) body.appendChild(note);
    card.appendChild(body);
    return card;
  }

  function sectionFor(code, title, items, meta) {
    meta = meta || {};
    var section = node("section", "menu-block");
    section.setAttribute("data-ln-source", "api");
    section.setAttribute("data-group", code || "other");
    if (meta.kind) section.setAttribute("data-ln-section-kind", meta.kind);
    if (meta.id) section.setAttribute("data-ln-section-id", String(meta.id));
    section.id = "ln-group-" + String(code || "other").replace(/[^A-Za-z0-9_-]/g, "");
    var wrap = node("div", "wrap");
    wrap.appendChild(node("h2", "", title || code || t("Other", "其他")));
    if (meta.description) wrap.appendChild(node("p", "meta", meta.description));
    var grid = node("div", "menu-grid");
    items.forEach(function (pair) { grid.appendChild(dishCard(pair[0], pair[1], code, meta.itemKind || "menu-item")); });
    wrap.appendChild(grid);
    section.appendChild(wrap);
    return section;
  }

  function pairItems(enItems, zhItems) {
    var zhMap = indexed(zhItems);
    var pairs = (Array.isArray(enItems) ? enItems : []).map(function (item) {
      return [item, zhMap[item.id] || null];
    });
    var enMap = indexed(enItems);
    (Array.isArray(zhItems) ? zhItems : []).forEach(function (item) {
      if (!enMap[item.id]) pairs.push([null, item]);
    });
    return pairs;
  }

  function categoryName(code, enCategories, zhCategories) {
    var en = (enCategories || []).filter(function (row) { return row.category_code === code; })[0];
    var zh = (zhCategories || []).filter(function (row) { return row.category_code === code; })[0];
    if (lang() === "zh") return preferred(zh, en, "name") || code;
    return preferred(en, zh, "name") || code;
  }

  function ensureFilterButton(code, label) {
    var filters = doc.querySelector("main .filters");
    if (!filters || !code) return;
    var existing = filters.querySelector('button[data-filter="' + String(code).replace(/"/g, "") + '"]');
    if (existing) return;
    var btn = node("button", "", label || code);
    btn.type = "button";
    btn.setAttribute("aria-pressed", "false");
    btn.setAttribute("data-filter", code);
    btn.setAttribute("data-ln-source", "api");
    filters.appendChild(btn);
  }

  function renderMenu(token) {
    var state = hostFor(doc.querySelector("main .filters"), "ln-menu-state", false);
    message(state, "loading", "");
    return api.getSiteMenuData().then(function (data) {
      if (token !== generation) return;
      var pairs = pairItems(data.en.items, data.zh.items);
      removeOld("ln-menu-root");
      doc.querySelectorAll('main .filters button[data-ln-source="api"]').forEach(function (b) { b.remove(); });
      restoreFallbacks("main section.menu-block");
      if (!pairs.length) {
        message(state, "ready", "");
        return;
      }
      var groups = {};
      pairs.forEach(function (pair) {
        var code = (pair[0] || pair[1]).category_code || "other";
        if (!groups[code]) groups[code] = [];
        groups[code].push(pair);
      });
      var order = [];
      (data.en.categories || []).concat(data.zh.categories || []).forEach(function (row) {
        if (row && row.category_code && order.indexOf(row.category_code) < 0) order.push(row.category_code);
      });
      Object.keys(groups).forEach(function (code) {
        if (order.indexOf(code) < 0) order.push(code);
      });

      var root = node("div", "ln-menu-root");
      root.id = "ln-menu-root";
      root.setAttribute("data-ln-source", "api");
      var firstStatic = doc.querySelector("main section.menu-block:not([data-ln-source])");
      if (!firstStatic || !firstStatic.parentNode) return;
      order.forEach(function (code) {
        if (!groups[code] || !groups[code].length) return;
        var catEn = (data.en.categories || []).filter(function (row) { return row.category_code === code; })[0];
        var catZh = (data.zh.categories || []).filter(function (row) { return row.category_code === code; })[0];
        var catRef = catEn || catZh || {};
        var catLabel = categoryName(code, data.en.categories, data.zh.categories);
        var catDesc = lang() === "zh" ? preferred(catZh, catEn, "description") : preferred(catEn, catZh, "description");
        root.appendChild(sectionFor(
          code,
          catLabel,
          groups[code],
          { kind: "menu-category", id: catRef.id || "", description: catDesc, itemKind: "menu-item" }
        ));
        ensureFilterButton(code, catLabel);
        doc.querySelectorAll('main section.menu-block:not([data-ln-source])[data-group="' + code.replace(/"/g, "") + '"]').forEach(function (block) {
          block.hidden = true;
          block.setAttribute("data-ln-fallback", "hidden");
        });
      });
      firstStatic.parentNode.insertBefore(root, firstStatic);
      message(state, "ready", "");
      api.dispatch("contentready", { page: "menu" });
    }).catch(function () {
      if (token !== generation) return;
      restoreFallbacks("main section.menu-block");
      message(state, "ready", "");
    });
  }

  function restoreFallbacks(selector) {
    doc.querySelectorAll(selector + "[data-ln-fallback]").forEach(function (block) {
      block.hidden = false;
      block.removeAttribute("data-ln-fallback");
    });
  }

  function renderSpecials(token) {
    var anchor = doc.getElementById("specials-hero") || doc.querySelector("main section.menu-block:not([data-ln-source])") || doc.querySelector("main section#christmas") || doc.querySelector("main section#purple");
    if (!anchor || !anchor.parentNode) return Promise.resolve();
    var host = hostFor(anchor, "ln-specials-state", true);
    message(host, "loading", "");
    return Promise.all([
      api.getSiteSpecialData(),
      api.getSiteOverrides ? api.getSiteOverrides().catch(function () { return {}; }) : Promise.resolve({})
    ]).then(function (results) {
      if (token !== generation) return;
      var collections = results[0] || [];
      var overrides = results[1] && typeof results[1] === "object" ? results[1] : {};
      ["christmas", "purple"].forEach(function (staticKey) {
        var el = doc.getElementById(staticKey);
        if (!el) return;
        var hidden = overrides["specials:static:" + staticKey] && overrides["specials:static:" + staticKey].text === "hidden";
        el.hidden = Boolean(hidden);
        if (hidden) el.setAttribute("data-ln-static-deleted", "true");
        else el.removeAttribute("data-ln-static-deleted");
      });
      var enriched = collections.filter(function (entry) {
        return pairItems(entry.itemsEn, entry.itemsZh).length > 0;
      });
      removeOld("ln-specials-root");
      if (enriched.length) {
        var root = node("div", "ln-specials-root");
        root.id = "ln-specials-root";
        root.setAttribute("data-ln-source", "api");
        enriched.forEach(function (entry) {
          var title = lang() === "zh"
            ? preferred(entry.collectionZh, entry.collection, "title")
            : preferred(entry.collection, entry.collectionZh, "title");
          var desc = lang() === "zh"
            ? preferred(entry.collectionZh, entry.collection, "description")
            : preferred(entry.collection, entry.collectionZh, "description");
          root.appendChild(sectionFor(
            entry.collection.collection_code,
            title || preferred(entry.collection, entry.collectionZh, "collection_code"),
            pairItems(entry.itemsEn, entry.itemsZh),
            { kind: "special-collection", id: entry.collection.id, description: desc, itemKind: "special-item" }
          ));
        });
        if (host && host.nextSibling) host.parentNode.insertBefore(root, host.nextSibling);
        else anchor.parentNode.appendChild(root);
      }
      message(host, "ready", "");
      api.dispatch("contentready", { page: "specials" });
    }).catch(function () {
      if (token !== generation) return;
      message(host, "ready", "");
    });
  }

  function renderGallery(token) {
    var grid = doc.querySelector("main .gallery-grid:not([data-ln-source])");
    if (!grid || !grid.parentNode) return Promise.resolve();
    var host = hostFor(grid, "ln-gallery-state", false);
    message(host, "loading", "");

    function buildFigure(pair) {
      var en = pair[0] || {};
      var zh = pair[1] || {};
      var url = api.safeUrl(preferred(en, zh, "image_url"));
      if (!url) return null;
      var alt = lang() === "zh" ? preferred(zh, en, "alt_text") : preferred(en, zh, "alt_text");
      var caption = lang() === "zh" ? preferred(zh, en, "caption") : preferred(en, zh, "caption");
      var figure = node("figure", "shot");
      figure.setAttribute("data-ln-source", "api");
      if (en.id || zh.id) figure.setAttribute("data-ln-gallery-id", String(en.id || zh.id));
      var button = node("button", "zoom");
      button.type = "button";
      button.setAttribute("data-lightbox", "");
      button.setAttribute("data-full", url);
      button.setAttribute("data-alt", alt || caption || "");
      button.setAttribute("aria-label", t("Enlarge photo: ", "放大图片：") + (alt || caption || "photo"));
      var img = node("img");
      img.setAttribute("src", url);
      img.setAttribute("alt", "");
      img.setAttribute("loading", "lazy");
      button.appendChild(img);
      figure.appendChild(button);
      if (caption) figure.appendChild(node("figcaption", "", caption));
      return figure;
    }

    return api.getSiteGalleryData().then(function (data) {
      if (token !== generation) return;
      var pairs = pairItems(data.en, data.zh);
      removeOld("ln-gallery-root");
      removeOld("ln-gallery-ig-root");
      if (!pairs.length) {
        restoreFallbacks("main .gallery-grid");
        message(host, "ready", "");
        return;
      }

      var fresh = node("div", "gallery-grid");
      fresh.id = "ln-gallery-root";
      fresh.setAttribute("data-ln-source", "api");
      pairs.forEach(function (pair) {
        var fig = buildFigure(pair);
        if (fig) fresh.appendChild(fig);
      });

      if (!fresh.children.length) {
        restoreFallbacks("main .gallery-grid");
        message(host, "ready", "");
        return;
      }

      grid.hidden = true;
      grid.setAttribute("data-ln-fallback", "hidden");
      grid.parentNode.insertBefore(fresh, grid);
      message(host, "ready", "");
      api.dispatch("contentready", { page: "gallery" });
    }).catch(function () {
      if (token !== generation) return;
      restoreFallbacks("main .gallery-grid");
      message(host, "ready", "");
    });
  }

  function dayName(day) {
    var en = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
    var zh = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];
    var index = Number(day) - 1;
    return index >= 0 && index < 7 ? (lang() === "zh" ? zh[index] : en[index]) : String(day);
  }

  function timeValue(value) {
    return value ? String(value).slice(0, 5) : "";
  }

  function hoursText(row) {
    if (row.is_closed) return t("Closed", "休息");
    var open = timeValue(row.opens_at);
    var close = timeValue(row.closes_at);
    if (!open || !close) return "";
    return open + "–" + close + (row.closes_next_day ? t(" (+1 day)", "（次日）") : "");
  }

  function currentHours(rows) {
    if (!Array.isArray(rows) || !rows.length) return [];
    var today = new Date().toISOString().slice(0, 10);
    var eligible = rows.filter(function (row) {
      return !row.valid_until || String(row.valid_until) >= today;
    }).filter(function (row) {
      return String(row.valid_from) <= today;
    });
    var source = eligible.length ? eligible : rows;
    var latest = {};
    source.forEach(function (row) {
      var key = String(row.day_of_week);
      if (!latest[key] || String(row.valid_from) > String(latest[key].valid_from)) latest[key] = row;
    });
    return Object.keys(latest).sort(function (a, b) { return Number(a) - Number(b); }).map(function (key) {
      return latest[key];
    });
  }

  function compactHours(rows) {
    var pieces = rows.map(function (row) {
      return dayName(row.day_of_week) + " " + (hoursText(row) || t("Call or email for hours", "营业时间请咨询"));
    });
    return pieces.join(lang() === "zh" ? "；" : "; ");
  }

  function phoneSafe(value) {
    return /^[+0-9 ()-]{3,30}$/.test(String(value || "")) ? String(value).replace(/\s+/g, "") : "";
  }

  function emailSafe(value) {
    return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(value || "")) ? String(value) : "";
  }

  function setValue(field, value, href, scheme) {
    if (!field || !value) return false;
    field.replaceChildren();
    field.removeAttribute("data-zh");
    field.removeAttribute("data-en-html");
    if (href && scheme && /^(tel|mailto):/.test(scheme)) {
      var link = node("a", "", value);
      link.href = scheme + href;
      field.appendChild(link);
    } else {
      field.textContent = value;
    }
    var holder = field.closest(".fact") || field.closest("li");
    var tag = holder && holder.querySelector(".tag");
    if (tag) tag.hidden = true;
    field.setAttribute("data-ln-source", "api");
    return true;
  }

  function renderSocial(field, links) {
    if (!field || !Array.isArray(links) || !links.length) return false;
    field.replaceChildren();
    field.removeAttribute("data-zh");
    field.removeAttribute("data-en-html");
    links.forEach(function (link) {
      var url = api.safeUrl(link.url);
      if (!url) return;
      var anchor = node("a", "", link.platform || url);
      anchor.href = url;
      anchor.rel = "noopener noreferrer";
      anchor.target = "_blank";
      field.appendChild(anchor);
    });
    if (!field.children.length) return false;
    field.setAttribute("data-ln-source", "api");
    return true;
  }

  function renderInfo(branch, token) {
    var facts = doc.querySelector("main .facts");
    var details = doc.querySelector("main .detail-list");
    if (!facts && !details) return Promise.resolve();
    if (!branch) return Promise.resolve();
    var host = hostFor(facts || details, "ln-info-state", false);
    return Promise.all([
      api.getRestaurant(branch),
      api.getOpeningHours(branch),
      api.getSocialLinks(branch)
    ]).then(function (results) {
      if (token !== generation) return;
      var restaurant = results[0] || branch;
      var hours = currentHours(results[1]);
      var links = results[2];

      var field = function (name) { return doc.querySelector('[data-ln-field="' + name + '"]'); };
      var address = field("address");
      if (address && restaurant.address) {
        address.setAttribute("data-en", restaurant.address);
        if (!address.getAttribute("data-zh")) {
          address.setAttribute("data-zh", "上海市虹口区东长治路399号双狮汇B1—12娘惹文化馆");
        }
        address.textContent = lang() === "zh" ? address.getAttribute("data-zh") : restaurant.address;
        address.setAttribute("data-ln-source", "api");
      }
      var phone = field("phone");
      if (phone) {
        var safePhone = phoneSafe(restaurant.phone);
        setValue(phone, safePhone || restaurant.phone, safePhone, safePhone ? "tel:" : "");
      }
      var email = field("email");
      if (email) {
        var safeEmail = emailSafe(restaurant.email);
        setValue(email, safeEmail || restaurant.email, safeEmail, safeEmail ? "mailto:" : "");
      }
      var whatsapp = field("whatsapp");
      if (whatsapp) setValue(whatsapp, restaurant.whatsapp);
      var hoursField = field("hours");
      if (hoursField && hours.length) setValue(hoursField, compactHours(hours));
      var social = field("social");
      renderSocial(social, links);

      var body = doc.getElementById("ln-hours-body");
      if (body && hours.length) {
        body.replaceChildren();
        hours.forEach(function (row) {
          var tr = doc.createElement("tr");
          var th = node("th", "", dayName(row.day_of_week));
          th.setAttribute("scope", "row");
          tr.appendChild(th);
          var td = node("td", "", hoursText(row) || t("Call or email for hours", "营业时间请咨询"));
          tr.appendChild(td);
          tr.setAttribute("data-ln-source", "api");
          body.appendChild(tr);
        });
      }
      message(host, "ready", "");
    }).catch(function () {
      if (token !== generation) return;
      message(host, "ready", "");
    });
  }

  function resultMessage(result, kind, heading, detail) {
    if (!result) return;
    result.replaceChildren();
    result.classList.toggle("form-error", kind === "error");
    result.setAttribute("aria-live", kind === "error" ? "assertive" : "polite");
    result.appendChild(node("h3", "", heading));
    result.appendChild(node("p", "", detail));
    result.hidden = false;
    if (!result.hasAttribute("tabindex")) result.setAttribute("tabindex", "-1");
    result.focus();
  }

  function submitState(button, busy) {
    if (!button) return;
    button.disabled = busy;
    button.setAttribute("aria-busy", busy ? "true" : "false");
    if (window.LN_LOADER) {
      if (busy) window.LN_LOADER.show();
      else window.LN_LOADER.hide();
    }
  }

  function interestText(form) {
    var select = form.querySelector("select[name='interest']");
    if (!select || select.selectedIndex < 0) return "";
    return select.options[select.selectedIndex].textContent.trim();
  }

  function bindEnquiry(form) {
    var button = form.querySelector("button[type='submit']");
    var name = form.elements.name;
    var email = form.elements.email;
    var messageField = form.elements.message;
    var phoneField = form.elements.phone;
    var countryField = form.elements.phone_country;
    var result = doc.getElementById("enquiry-result");
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      if (button && button.disabled) return;
      var nameValue = String(name && name.value || "").trim();
      var emailValue = String(email && email.value || "").trim();
      var noteValue = String(messageField && messageField.value || "").trim();
      var rawPhone = String(phoneField && phoneField.value || "").trim();
      var countryCode = String(countryField && countryField.value || "").trim();
      if (!nameValue || !emailValue || !noteValue) {
        resultMessage(result, "error", t("Please complete the form", "请填写完整表格"), t("Name, email and message are required.", "姓名、邮箱和留言为必填项。"));
        return;
      }
      if (!emailSafe(emailValue)) {
        resultMessage(result, "error", t("Please check the email", "请检查邮箱"), t("Enter a valid email address.", "请输入有效的邮箱地址。"));
        return;
      }
      var interest = interestText(form);
      var combined = (interest ? "[" + interest + "] " : "") + noteValue;
      if (combined.length > 4000) {
        resultMessage(result, "error", t("Message is too long", "留言过长"), t("Please shorten your message.", "请缩短留言。"));
        return;
      }
      var payload = {
        customer_name: nameValue,
        email: emailValue,
        customer_message: combined,
        preferred_contact_method: "email",
        language_code: api.apiLanguage()
      };
      if (rawPhone) {
        var fullPhone = rawPhone.charAt(0) === "+" ? rawPhone : (countryCode ? countryCode + " " + rawPhone : rawPhone);
        if (!phoneSafe(fullPhone)) {
          resultMessage(result, "error", t("Please check the phone number", "请检查电话号码"), t("Enter digits only (or a valid international number).", "请输入有效的电话号码。"));
          return;
        }
        payload.phone = fullPhone;
      }
      submitState(button, true);
      api.getBranch().then(function (branch) {
        if (!branch) throw new Error("No restaurant configured");
        return api.postEnquiry(branch, payload);
      }).then(function () {
        submitState(button, false);
        form.reset();
        resultMessage(result, "success", t("Enquiry submitted successfully", "咨询提交成功"), t("Thank you! Your enquiry has been received. Our team will get back to you soon.", "谢谢！您的咨询已收到，我们的团队会尽快回复您。"));
      }).catch(function () {
        submitState(button, false);
        resultMessage(result, "error", t("Unable to send enquiry", "无法提交咨询"), t("Please try again in a moment, or contact yorkyork9898@163.com / +86 19821673197.", "请稍后再试，或联系 yorkyork9898@163.com / +86 19821673197。"));
      });
    });
  }

  function bindFeedback(form) {
    var button = form.querySelector("button[type='submit']");
    var mood = form.elements.mood;
    var note = form.elements.note;
    var guest = form.elements.name;
    var result = doc.getElementById("feedback-result");
    var ratings = { pleasure: 5, fine: 4, off: 2, unsure: 3 };
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      if (button && button.disabled) return;
      var noteValue = String(note && note.value || "").trim();
      var moodValue = String(mood && mood.value || "");
      var guestValue = String(guest && guest.value || "").trim();
      if (!ratings[moodValue]) {
        resultMessage(result, "error", t("Please choose a response", "请选择用餐感受"), t("Select how the visit went.", "请选择这次用餐的感受。"));
        return;
      }
      if (noteValue.length < 10 || noteValue.length > 2000) {
        resultMessage(result, "error", t("Please check your note", "请检查留言"), t("Write between 10 and 2000 characters.", "留言长度需在 10 到 2000 字之间。"));
        return;
      }
      var payload = {
        rating: ratings[moodValue],
        feedback_message: noteValue,
        language_code: api.apiLanguage()
      };
      if (guestValue) payload.customer_name = guestValue;
      submitState(button, true);
      api.getBranch().then(function (branch) {
        if (!branch) throw new Error("No restaurant configured");
        return api.postFeedback(branch, payload);
      }).then(function () {
        submitState(button, false);
        form.reset();
        resultMessage(result, "success", t("Feedback submitted successfully", "反馈提交成功"), t("Thank you! Your feedback has been received.", "谢谢！您的反馈已收到。"));
      }).catch(function () {
        submitState(button, false);
        resultMessage(result, "error", t("Unable to send feedback", "无法提交反馈"), t("Please try again in a moment, or email yorkyork9898@163.com directly.", "请稍后再试，或直接发送邮件至 yorkyork9898@163.com。"));
      });
    });
  }

  function ensureHosts() {
    var filters = doc.querySelector("main .filters");
    var firstStatic = doc.querySelector("main section.menu-block:not([data-ln-source])");
    var grid = doc.querySelector("main .gallery-grid:not([data-ln-source])");
    var info = doc.querySelector("main .facts") || doc.querySelector("main .detail-list");
    if (filters) hostFor(filters, "ln-menu-state", false);
    if (firstStatic && !filters) hostFor(firstStatic, "ln-specials-state", false);
    if (grid) hostFor(grid, "ln-gallery-state", false);
    if (info) hostFor(info, "ln-info-state", false);
    return [
      doc.getElementById("ln-menu-state"),
      doc.getElementById("ln-specials-state"),
      doc.getElementById("ln-gallery-state"),
      doc.getElementById("ln-info-state")
    ];
  }

  function renderHomeSpecials(token) {
    var aside = doc.querySelector("aside.hero-side-specials");
    if (!aside) return Promise.resolve();
    return Promise.all([
      api.getSiteSpecialData(),
      api.getSiteOverrides ? api.getSiteOverrides().catch(function () { return {}; }) : Promise.resolve({})
    ]).then(function (results) {
      if (token !== generation) return;
      var collections = results[0] || [];
      var overrides = results[1] && typeof results[1] === "object" ? results[1] : {};
      var todayStr = new Date().toISOString().slice(0, 10);
      var featured = [];
      collections.forEach(function (entry) {
        var pairs = pairItems(entry.itemsEn, entry.itemsZh);
        pairs.forEach(function (pair) {
          if (featured.length >= 2) return;
          var en = pair[0] || {};
          var zh = pair[1] || {};
          var ref = pair[0] || pair[1] || {};
          if (ref.is_available === false) return;
          if (ref.end_date && String(ref.end_date) < todayStr) return;
          featured.push({
            id: ref.id,
            collectionCode: entry.collection && entry.collection.collection_code || "",
            enName: named(en, zh),
            zhName: zh && zh.name ? zh.name : named(en, zh),
            imageUrl: api.safeUrl(preferred(en, zh, "image_url")),
            price: priceOf(en, zh)
          });
        });
      });
      aside.querySelectorAll("[data-ln-home-special]").forEach(function (el) { el.remove(); });
      var hasCards = featured.length > 0;
      aside.querySelectorAll(".hss-card:not([data-ln-home-special])").forEach(function (el) {
        var href = String(el.getAttribute("href") || "");
        var isHiddenStatic = (href.indexOf("#christmas") >= 0 && overrides["specials:static:christmas"] && overrides["specials:static:christmas"].text === "hidden")
          || (href.indexOf("#purple") >= 0 && overrides["specials:static:purple"] && overrides["specials:static:purple"].text === "hidden");
        el.hidden = featured.length >= 2 || isHiddenStatic;
        if (el.hidden) el.setAttribute("data-ln-fallback", "hidden");
        else el.removeAttribute("data-ln-fallback");
      });
      var moreLink = aside.querySelector(".hss-link");
      var staticShown = 0;
      aside.querySelectorAll(".hss-card:not([data-ln-home-special])").forEach(function (el) {
        if (el.hidden) return;
        if (featured.length + staticShown >= 2) {
          el.hidden = true;
          el.setAttribute("data-ln-fallback", "hidden");
        } else {
          staticShown += 1;
        }
      });
      featured.forEach(function (item) {
        var card = node("a", "hss-card");
        card.href = "specials.html#ln-item-" + String(item.id || "").replace(/[^A-Za-z0-9_-]/g, "");
        card.setAttribute("data-ln-home-special", "api");
        if (item.imageUrl) {
          var img = node("img");
          img.src = item.imageUrl;
          img.alt = item.enName || item.zhName || "Special";
          card.appendChild(img);
        }
        var cap = node("span", "cap");
        if (lang() === "zh") {
          cap.appendChild(node("span", "zh", item.zhName || item.enName));
          if (item.price) cap.appendChild(node("span", "sub", item.price));
        } else {
          cap.appendChild(node("span", "en", item.enName || item.zhName));
          if (item.price) cap.appendChild(node("span", "sub", item.price));
        }
        card.appendChild(cap);
        if (moreLink) aside.insertBefore(card, moreLink);
        else aside.appendChild(card);
      });
      aside.querySelectorAll(".hss-card:not([data-ln-home-special])").forEach(function (el) {
        if (!el.hidden) hasCards = true;
      });
      aside.hidden = !hasCards;
      api.dispatch("contentready", { page: "home-specials" });
    }).catch(function () {
      var visibleStatic = false;
      aside.querySelectorAll(".hss-card").forEach(function (el) {
        if (!el.hidden) visibleStatic = true;
      });
      aside.hidden = !visibleStatic;
    });
  }

  function applySiteSettings() {
    if (!api.getSiteSettings) return Promise.resolve();
    return api.getSiteSettings().then(function (settings) {
      if (!settings || typeof settings !== "object") return;
      var amap = doc.querySelector('[data-ln-map="amap"]');
      var baidu = doc.querySelector('[data-ln-map="baidu"]');
      if (amap && settings.map_amap_url) amap.setAttribute("href", settings.map_amap_url);
      if (baidu && settings.map_baidu_url) baidu.setAttribute("href", settings.map_baidu_url);
      if (settings.address_zh) {
        doc.querySelectorAll('[data-ln-field="address"], [data-ln-address]').forEach(function (el) {
          el.setAttribute("data-zh", settings.address_zh);
          if (lang() === "zh") el.textContent = settings.address_zh;
        });
      }
      var panel = doc.getElementById("ln-dianping-panel");
      var link = doc.getElementById("ln-dianping-link");
      var url = String(settings.dianping_url || "").trim();
      if (panel) {
        if (url.indexOf("https://") === 0) {
          panel.hidden = false;
          if (link) link.setAttribute("href", url);
        } else {
          panel.hidden = true;
        }
      }
    }).catch(function () {});
  }

  function applyPublicOverrides() {
    if (!api.getSiteOverrides) return Promise.resolve();
    var page = (global.location.pathname.split("/").pop() || "index.html").replace(/\.html$/, "");
    var nodes = doc.querySelectorAll("main h1, main h2, main h3, main h4, main p, main li, main figcaption, main blockquote");
    var counts = {};
    for (var i = 0; i < nodes.length; i += 1) {
      var el = nodes[i];
      if (el.closest("form, dialog, script, style, .ln-admin-bar, [data-ln-source='api'], [data-ln-field]")) continue;
      if (el.querySelector("h1,h2,h3,h4,p,li,blockquote,form,dialog")) continue;
      var tag = el.tagName.toLowerCase();
      counts[tag] = (counts[tag] || 0) + 1;
      var key = page + ":" + tag + ":" + counts[tag];
      if (!el.getAttribute("data-ln-edit-key")) el.setAttribute("data-ln-edit-key", key);
    }
    return api.getSiteOverrides().then(function (overrides) {
      if (!overrides || typeof overrides !== "object") return;
      doc.querySelectorAll("[data-ln-edit-key]").forEach(function (el) {
        var entry = overrides[el.getAttribute("data-ln-edit-key")];
        if (!entry) return;
        if (lang() === "zh") {
          if (entry.zh) {
            el.setAttribute("data-zh", entry.zh);
            el.textContent = entry.zh;
          } else if (el.hasAttribute("data-zh")) {
            el.textContent = el.getAttribute("data-zh");
          } else if (typeof entry.text === "string" && entry.text) {
            el.textContent = entry.text;
          }
        } else if (typeof entry.text === "string" && entry.text) {
          el.textContent = entry.text;
          if (entry.zh) el.setAttribute("data-zh", entry.zh);
        }
        el.classList.add("ln-edit-overridden");
      });
    }).catch(function () {});
  }

  function refresh() {
    var token = ++generation;
    activeBranch = null;
    applyPublicOverrides();
    applySiteSettings();
    var tasks = [
      doc.querySelector("main .filters") ? renderMenu(token) : null,
      (doc.getElementById("specials-hero") || doc.querySelector("main section#purple") || doc.querySelector("main section.menu-block")) && !doc.querySelector("main .filters") ? renderSpecials(token) : null,
      doc.querySelector("main .gallery-grid:not([data-ln-source])") ? renderGallery(token) : null,
      doc.querySelector("aside.hero-side-specials") ? renderHomeSpecials(token) : null
    ];
    var infoTask = (doc.querySelector("main .facts") || doc.querySelector("main .detail-list"))
      ? api.getBranch().then(function (branch) {
          if (token !== generation) return;
          activeBranch = branch;
          return branch ? renderInfo(branch, token) : null;
        }).catch(function () {})
      : null;
    tasks.push(infoTask);
    return Promise.all(tasks);
  }

  var enquiryForm = doc.getElementById("enquiry-form");
  var feedbackForm = doc.getElementById("feedback-form");
  if (enquiryForm) bindEnquiry(enquiryForm);
  if (feedbackForm) bindFeedback(feedbackForm);
  if (enquiryForm || feedbackForm) global.LN_LIVE_FORMS = true;

  doc.addEventListener("ln:languagechange", refresh);
  doc.addEventListener("ln:branchchange", refresh);

  global.LN_CONTENT = { refresh: refresh, activeBranch: function () { return activeBranch; } };
  refresh();
})(window);
