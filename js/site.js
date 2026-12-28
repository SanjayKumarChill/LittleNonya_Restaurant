(function () {
  (function initBrandLoader() {
    var count = 0;
    var overlay = null;
    function ensureStyle() {
      if (document.getElementById("ln-brand-loader-style")) return;
      var style = document.createElement("style");
      style.id = "ln-brand-loader-style";
      style.textContent =
        ".ln-brand-loader{position:fixed;inset:0;z-index:2147483000;display:grid;place-items:center;background:transparent;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);pointer-events:all;isolation:isolate;transform:translateZ(0);}" +
        ".ln-brand-loader[hidden]{display:none!important;}" +
        ".ln-brand-loader-text{font-family:'Cormorant Garamond',Palatino,Georgia,serif;font-size:clamp(2.1rem,5vw,3.6rem);font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:rgba(18,53,43,1);text-shadow:0 2px 18px rgba(243,235,224,.9);user-select:none;will-change:color,text-shadow;transform:translateZ(0);animation:ln-loader-blink 1.15s ease-in-out infinite;}" +
        "@keyframes ln-loader-blink{0%,100%{color:rgba(18,53,43,1);text-shadow:0 2px 18px rgba(243,235,224,.9);}50%{color:rgba(18,53,43,.18);text-shadow:0 2px 18px rgba(243,235,224,.18);}}";
      document.head.appendChild(style);
    }
    function ensureOverlay() {
      ensureStyle();
      if (!overlay) {
        overlay = document.createElement("div");
        overlay.id = "ln-brand-loader";
        overlay.className = "ln-brand-loader";
        overlay.setAttribute("role", "status");
        overlay.setAttribute("aria-live", "polite");
        overlay.setAttribute("aria-label", "Loading");
        overlay.hidden = true;
        var label = document.createElement("span");
        label.className = "ln-brand-loader-text";
        label.textContent = "Little Nonya";
        overlay.appendChild(label);
      }
      var openDialogs = document.querySelectorAll("dialog[open]");
      var host = openDialogs.length ? openDialogs[openDialogs.length - 1] : document.body;
      if (host && overlay.parentNode !== host) host.appendChild(overlay);
      return overlay;
    }
    function show() {
      count += 1;
      var el = ensureOverlay();
      el.hidden = false;
    }
    function hide() {
      count = Math.max(0, count - 1);
      if (count === 0 && overlay) overlay.hidden = true;
    }
    function wrap(promise) {
      show();
      return Promise.resolve(promise).then(
        function (val) { hide(); return val; },
        function (err) { hide(); throw err; }
      );
    }
    window.LN_LOADER = { show: show, hide: hide, wrap: wrap };
  })();

  var editCss = document.createElement("link");
  editCss.rel = "stylesheet";
  editCss.href = "css/inline-edit.css?v=5";
  document.head.appendChild(editCss);
  var editScript = document.createElement("script");
  editScript.src = "js/ln-inline-edit.js?v=16";
  document.body.appendChild(editScript);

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
    var title = document.querySelector("title");
    var desc = document.querySelector('meta[name="description"]');
    if (title) {
      if (!title.getAttribute("data-en")) title.setAttribute("data-en", title.textContent);
      title.textContent = lang === "zh" ? (title.getAttribute("data-zh") || title.textContent) : title.getAttribute("data-en");
    }
    if (desc) {
      if (!desc.getAttribute("data-en")) desc.setAttribute("data-en", desc.getAttribute("content") || "");
      desc.setAttribute("content", lang === "zh" ? (desc.getAttribute("data-zh") || desc.getAttribute("content")) : desc.getAttribute("data-en"));
    }
    var ld = document.querySelector('script[type="application/ld+json"]');
    if (ld) {
      try {
        var data = JSON.parse(ld.textContent);
        if (!ld.getAttribute("data-en-street") && data.address) ld.setAttribute("data-en-street", data.address.streetAddress || "");
        if (data.address) {
          data.address.streetAddress = lang === "zh"
            ? "上海市虹口区东长治路399号双狮汇B1—12娘惹文化馆"
            : (ld.getAttribute("data-en-street") || data.address.streetAddress);
          data.address.addressLocality = lang === "zh" ? "上海市虹口区" : "Hongkou District, Shanghai";
        }
        ld.textContent = JSON.stringify(data);
      } catch (err) {}
    }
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
    if (window.LN_API && typeof window.LN_API.dispatch === "function") {
      window.LN_API.dispatch("languagechange", { lang: lang });
    }
  }

  document.addEventListener("click", function (event) {
    var choice = event.target.closest("[data-lang-choice]");
    if (!choice) return;
    applyUiLang(choice.getAttribute("data-lang-choice"));
  });

  var lightbox = document.createElement("dialog");
  lightbox.className = "lightbox";
  lightbox.setAttribute("aria-label", "Photo viewer");
  lightbox.setAttribute("data-zh-aria", "图片查看");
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
  dishDialog.setAttribute("aria-label", "Dish details");
  dishDialog.setAttribute("data-zh-aria", "菜品详情");
  dishDialog.innerHTML =
    '<div class="dish-dialog-inner">' +
      '<img alt="">' +
      '<div class="dish-copy">' +
        '<button type="button" class="dish-close" data-zh="关闭">Close</button>' +
        '<p class="name-zh" lang="zh-Hans"></p>' +
        '<p class="name-en"></p>' +
        '<p class="dish-desc"></p>' +
        '<p class="price-line" data-zh="店内价格，请向我们的团队咨询。">Price available in store. Please ask our team for details.</p>' +
      '</div>' +
    '</div>';
  document.body.appendChild(dishDialog);
  var dishImg = dishDialog.querySelector("img");
  var dishZh = dishDialog.querySelector(".name-zh");
  var dishEn = dishDialog.querySelector(".name-en");
  var dishDesc = dishDialog.querySelector(".dish-desc");
  var dishPrice = dishDialog.querySelector(".price-line");
  dishDialog.querySelector(".dish-close").addEventListener("click", function () {
    dishDialog.close();
  });
  dishDialog.addEventListener("click", function (event) {
    if (event.target === dishDialog) dishDialog.close();
  });

  var openCard = null;

  function fillDish(card) {
    var photo = card.querySelector("[data-full]");
    var full = photo ? photo.getAttribute("data-full") : "";
    var zh = card.querySelector(".name-zh");
    var en = card.querySelector(".name-en");
    var desc = card.querySelector(".dish-desc");
    var price = card.querySelector(".ln-price");
    if (full) dishImg.setAttribute("src", full);
    else dishImg.removeAttribute("src");
    dishImg.alt = (zh ? zh.textContent : "") + (en ? " / " + en.textContent : "");
    dishZh.textContent = zh ? zh.textContent : "";
    dishEn.textContent = en ? en.textContent : "";
    dishDesc.textContent = desc ? desc.textContent : "";
    if (price && dishPrice) {
      dishPrice.removeAttribute("data-zh");
      dishPrice.textContent = price.textContent;
    } else if (dishPrice && !dishPrice.hasAttribute("data-zh")) {
      dishPrice.setAttribute("data-zh", "店内价格，请向我们的团队咨询。");
      dishPrice.setAttribute("data-en-html", "Price available in store. Please ask our team for details.");
      dishPrice.textContent = document.documentElement.getAttribute("data-lang") === "zh"
        ? "店内价格，请向我们的团队咨询。"
        : "Price available in store. Please ask our team for details.";
    }
  }

  function openDish(card) {
    openCard = card;
    fillDish(card);
    if (!dishDialog.open) dishDialog.showModal();
  }

  document.addEventListener("click", function (event) {
    if (document.body.classList.contains("ln-edit-on")) return;
    if (event.target.closest(".ln-cms-card-actions, .ln-cms-btn, .ln-cms-strip")) return;
    var card = event.target.closest(".menu-card");
    if (!card || event.target.closest("a")) return;
    openDish(card);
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
    if (document.body.classList.contains("ln-edit-on")) return;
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
      box.setAttribute("aria-live", "polite");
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
      if (!box.hasAttribute("tabindex")) box.setAttribute("tabindex", "-1");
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
    if (!window.LN_LIVE_FORMS) {
      bindPrototypeForm(
        enquiry,
        "#enquiry-result",
        function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "感谢您的咨询" : "Thank you for your enquiry"; },
        function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "感谢您的咨询。如需立即帮助，请致电 +86 19821673197 或发送邮件至 yorkyork9898@163.com。" : "Thank you for your interest. For immediate assistance, please call +86 19821673197 or email yorkyork9898@163.com."; },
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
  }

  var feedback = document.querySelector("#feedback-form");
  if (feedback && !window.LN_LIVE_FORMS) {
    var mood = feedback.querySelector("select[name='mood']");
    bindPrototypeForm(
      feedback,
      "#feedback-result",
      function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "感谢您的反馈" : "Thank you for your feedback"; },
      function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "感谢您分享体验。您的反馈将帮助我们不断提升。" : "We appreciate you sharing your experience. Your feedback helps us improve."; },
      [
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "用餐感受" : "Visit"; }, function () {
          return mood && mood.selectedIndex >= 0 ? mood.options[mood.selectedIndex].text : "";
        }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "姓名" : "Name"; }, function (data) { return data.get("name") || (document.documentElement.getAttribute("data-lang") === "zh" ? "未填写" : "Not given"); }],
        [function () { return document.documentElement.getAttribute("data-lang") === "zh" ? "留言" : "Note"; }, function (data) { return data.get("note"); }]
      ]
    );
  }

  var dateInput = document.getElementById("date");
  if (dateInput && !dateInput.min) {
    var today = new Date();
    var mm = String(today.getMonth() + 1).padStart(2, "0");
    var dd = String(today.getDate()).padStart(2, "0");
    dateInput.min = today.getFullYear() + "-" + mm + "-" + dd;
  }

  applyUiLang(uiLang());
})();
