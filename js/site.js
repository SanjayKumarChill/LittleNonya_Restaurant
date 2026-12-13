(function () {
  var header = document.querySelector(".site-header");
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.querySelector("#site-nav");

  function onScroll() {
    if (!header) return;
    header.classList.toggle("is-stuck", window.scrollY > 8);
  }
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });

  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      var zh = document.documentElement.getAttribute("data-lang") === "zh";
      toggle.querySelector(".sr-only").textContent = open ? (zh ? "关闭导航" : "Close navigation") : (zh ? "打开导航" : "Open navigation");
    });
    nav.addEventListener("click", function (event) {
      if (event.target.closest("a")) {
        nav.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && nav.classList.contains("is-open")) {
        nav.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  document.querySelectorAll("[data-lightbox]").forEach(function (button) {
    if (!button.getAttribute("aria-label")) {
      button.setAttribute("aria-label", "Enlarge photo: " + (button.getAttribute("data-alt") || "photo"));
    }
  });

  document.querySelectorAll("[data-dish]").forEach(function (button) {
    if (!button.getAttribute("aria-label")) {
      var card = button.closest(".menu-card");
      var en = card && card.querySelector(".name-en");
      var zh = card && card.querySelector(".name-zh");
      var label = (zh ? zh.textContent : "") + (en ? " / " + en.textContent : "");
      button.setAttribute("aria-label", "View dish: " + (label || button.getAttribute("data-alt") || "dish"));
    }
  });

  var filters = document.querySelector(".filters");
  if (filters) {
    filters.addEventListener("click", function (event) {
      var button = event.target.closest("button[data-filter]");
      if (!button) return;
      var value = button.getAttribute("data-filter");
      filters.querySelectorAll("button").forEach(function (item) {
        item.setAttribute("aria-pressed", item === button ? "true" : "false");
      });
      document.querySelectorAll("[data-group]").forEach(function (block) {
        var show = value === "all" || block.getAttribute("data-group") === value;
        block.hidden = !show;
      });
    });
  }

  function uiLang() {
    var q = new URLSearchParams(window.location.search).get("lang");
    if (q === "zh" || q === "en") return q;
    try { return localStorage.getItem("ln-ui-lang") || "en"; } catch (err) { return "en"; }
  }

  function applyUiLang(lang) {
    lang = lang === "zh" ? "zh" : "en";
    document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
    document.documentElement.setAttribute("data-lang", lang);
    document.querySelectorAll("[data-zh]").forEach(function (el) {
      if (!el.hasAttribute("data-en-html")) el.setAttribute("data-en-html", el.innerHTML);
      if (lang === "zh") el.textContent = el.getAttribute("data-zh");
      else el.innerHTML = el.getAttribute("data-en-html");
    });
    document.querySelectorAll("[data-zh-html]").forEach(function (el) {
      if (!el.hasAttribute("data-en-html")) el.setAttribute("data-en-html", el.innerHTML);
      el.innerHTML = lang === "zh" ? el.getAttribute("data-zh-html") : el.getAttribute("data-en-html");
    });
    document.querySelectorAll("[data-zh-placeholder]").forEach(function (el) {
      if (!el.hasAttribute("data-en-placeholder")) el.setAttribute("data-en-placeholder", el.getAttribute("placeholder") || "");
      el.setAttribute("placeholder", lang === "zh" ? el.getAttribute("data-zh-placeholder") : el.getAttribute("data-en-placeholder"));
    });
    document.querySelectorAll("[data-zh-aria]").forEach(function (el) {
      if (!el.hasAttribute("data-en-aria")) el.setAttribute("data-en-aria", el.getAttribute("aria-label") || "");
      el.setAttribute("aria-label", lang === "zh" ? el.getAttribute("data-zh-aria") : el.getAttribute("data-en-aria"));
    });
    document.querySelectorAll("[data-lang-choice]").forEach(function (button) {
      button.setAttribute("aria-pressed", button.getAttribute("data-lang-choice") === lang ? "true" : "false");
    });
    if (toggle && nav) {
      var label = toggle.querySelector(".sr-only");
      if (label) {
        var open = nav.classList.contains("is-open");
        label.textContent = open
          ? (lang === "zh" ? "关闭导航" : "Close navigation")
          : (lang === "zh" ? "打开导航" : "Open navigation");
      }
    }
    if (typeof fillDish === "function" && dishDialog && dishDialog.open && openCard) fillDish(openCard);
    if (typeof fillLight === "function" && lightbox && lightbox.open && lightTrigger) fillLight(lightTrigger);
    try { localStorage.setItem("ln-ui-lang", lang); } catch (err) { /* ignore */ }
    window.LN_LANG = lang;
  }

  document.addEventListener("click", function (event) {
    var choice = event.target.closest("[data-lang-choice]");
    if (!choice) return;
    applyUiLang(choice.getAttribute("data-lang-choice"));
  });

  var lightbox = document.createElement("dialog");
  lightbox.className = "lightbox";
  lightbox.innerHTML =
    '<div class="lightbox-inner"><img alt=""><div class="lightbox-bar"><p></p><button type="button" data-zh="关闭">Close</button></div></div>';
  document.body.appendChild(lightbox);
  var lightImg = lightbox.querySelector("img");
  var lightText = lightbox.querySelector("p");
  lightbox.querySelector("button").addEventListener("click", function () {
    lightbox.close();
  });
  lightbox.addEventListener("click", function (event) {
    if (event.target === lightbox) lightbox.close();
  });

  var dishDialog = document.createElement("dialog");
  dishDialog.className = "dish-dialog";
  dishDialog.innerHTML =
    '<div class="dish-dialog-inner">' +
      '<img alt="">' +
      '<div class="dish-copy">' +
        '<button type="button" class="dish-close" data-zh="关闭">Close</button>' +
        '<p class="name-zh" lang="zh-Hans"></p>' +
        '<p class="name-en"></p>' +
        '<p class="dish-desc"></p>' +
        '<p class="price-line" data-zh="待确认。未提供价格。"><span class="tag">Placeholder</span> Price to be confirmed. No price was supplied.</p>' +
      '</div>' +
    '</div>';
  document.body.appendChild(dishDialog);
  var dishImg = dishDialog.querySelector("img");
  var dishZh = dishDialog.querySelector(".name-zh");
  var dishEn = dishDialog.querySelector(".name-en");
  var dishDesc = dishDialog.querySelector(".dish-desc");
  dishDialog.querySelector(".dish-close").addEventListener("click", function () {
    dishDialog.close();
  });
  dishDialog.addEventListener("click", function (event) {
    if (event.target === dishDialog) dishDialog.close();
  });

  var openCard = null;

  function fillDish(card) {
    var photo = card.querySelector("[data-full]");
    var zh = card.querySelector(".name-zh");
    var en = card.querySelector(".name-en");
    var desc = card.querySelector(".dish-desc");
    dishImg.src = photo ? photo.getAttribute("data-full") : "";
    dishImg.alt = (zh ? zh.textContent : "") + (en ? " / " + en.textContent : "");
    dishZh.textContent = zh ? zh.textContent : "";
    dishEn.textContent = en ? en.textContent : "";
    dishDesc.textContent = desc ? desc.textContent : "";
  }

  function openDish(card) {
    openCard = card;
    fillDish(card);
    if (!dishDialog.open) dishDialog.showModal();
  }

  document.querySelectorAll(".menu-card").forEach(function (card) {
    card.addEventListener("click", function (event) {
      if (event.target.closest("a")) return;
      openDish(card);
    });
  });

  var lightTrigger = null;

  function fillLight(trigger) {
    var fig = trigger.closest("figure");
    var cap = fig && fig.querySelector("figcaption");
    var text = cap ? cap.textContent.replace(/\s+/g, " ").trim() : (trigger.getAttribute("data-alt") || "");
    lightImg.src = trigger.getAttribute("data-full");
    lightImg.alt = text;
    lightText.textContent = text;
  }

  document.addEventListener("click", function (event) {
    var trigger = event.target.closest("[data-lightbox]");
    if (!trigger) return;
    lightTrigger = trigger;
    fillLight(trigger);
    if (!lightbox.open) lightbox.showModal();
  });

  document.querySelectorAll("[data-wa]").forEach(function (button) {
    button.addEventListener("click", function () {
      var note = document.getElementById(button.getAttribute("data-wa"));
      if (note) {
        note.hidden = false;
        note.focus && note.setAttribute("tabindex", "-1");
        note.focus();
      }
    });
  });

  document.querySelectorAll("[data-print]").forEach(function (button) {
    button.addEventListener("click", function () {
      var which = button.getAttribute("data-print") || "";
      if (which) document.body.setAttribute("data-print", which);
      function cleanup() {
        document.body.removeAttribute("data-print");
        window.removeEventListener("afterprint", cleanup);
      }
      window.addEventListener("afterprint", cleanup);
      window.print();
    });
  });

  function bindPrototypeForm(form, resultId, titleText, noteText, rows) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var data = new FormData(form);
      var box = document.querySelector(resultId);
      if (!box) return;
      box.replaceChildren();
      var title = document.createElement("h3");
      title.textContent = typeof titleText === "function" ? titleText() : titleText;
      var note = document.createElement("p");
      note.textContent = typeof noteText === "function" ? noteText() : noteText;
      box.append(title, note);
      rows.forEach(function (row) {
        var p = document.createElement("p");
        var strong = document.createElement("strong");
        var label = typeof row[0] === "function" ? row[0]() : row[0];
        strong.textContent = label + ": ";
        var value = row[1](data);
        var empty = document.documentElement.getAttribute("data-lang") === "zh" ? "未填写" : "Not given";
        p.append(strong, document.createTextNode(value || empty));
        box.append(p);
      });
      box.hidden = false;
      form.reset();
      box.focus();
    });
  }

  var enquiry = document.querySelector("#enquiry-form");
  if (enquiry) {
    var select = enquiry.querySelector("select[name='interest']");
    var params = new URLSearchParams(window.location.search);
    var interest = params.get("interest");
    if (select && interest) {
      Array.prototype.forEach.call(select.options, function (option) {
        if (option.value === interest) select.value = interest;
      });
    }
    bindPrototypeForm(
      enquiry,
      "#enquiry-result",
      function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "咨询只保留在本页" : "Enquiry kept on this page"; },
      function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "这是原型。内容没有寄出，也没有保存。正式上线后，表格可以接到预订服务。" : "This is a prototype. Nothing was emailed, stored, or sent to the restaurant. When the site is launched, this form can be connected to a booking service."; },
      [
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "姓名" : "Name"; }, function (data) { return data.get("name"); }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "邮箱" : "Email"; }, function (data) { return data.get("email"); }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "电话" : "Telephone"; }, function (data) { return data.get("phone") || (document.documentElement.getAttribute("data-lang") === "zh" ? "未填写" : "Not given"); }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "事由" : "Interest"; }, function () {
          return select && select.selectedIndex >= 0
            ? select.options[select.selectedIndex].text
            : "";
        }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "日期" : "Date"; }, function (data) { return data.get("date") || (document.documentElement.getAttribute("data-lang") === "zh" ? "未填写" : "Not given"); }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "人数" : "Party size"; }, function (data) { return data.get("party") || (document.documentElement.getAttribute("data-lang") === "zh" ? "未填写" : "Not given"); }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "留言" : "Message"; }, function (data) { return data.get("message"); }]
      ]
    );
    enquiry.addEventListener("reset", function () {
      if (select && interest) {
        window.setTimeout(function () { select.value = interest; }, 0);
      }
    });
  }

  var feedback = document.querySelector("#feedback-form");
  if (feedback) {
    var mood = feedback.querySelector("select[name='mood']");
    bindPrototypeForm(
      feedback,
      "#feedback-result",
      function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "反馈只保留在本页" : "Feedback kept on this page"; },
      function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "这是原型。内容没有送出，也没有发到 Google。评价链接待餐厅确认后再加上。" : "This is a prototype. Nothing was sent, stored, or posted to Google. A review link can be added when the restaurant confirms one."; },
      [
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "用餐感受" : "Visit"; }, function () {
          return mood && mood.selectedIndex >= 0 ? mood.options[mood.selectedIndex].text : "";
        }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "姓名" : "Name"; }, function (data) { return data.get("name") || (document.documentElement.getAttribute("data-lang") === "zh" ? "未填写" : "Not given"); }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "留言" : "Note"; }, function (data) { return data.get("note"); }]
      ]
    );
  }

  applyUiLang(uiLang());
})();
