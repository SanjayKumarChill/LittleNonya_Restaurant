(function (window, document) {
  "use strict";

  var UI = window.LN_ADMIN_UI;
  var API = window.LN_ADMIN_API;
  var translateKey = "data-i18n";

  function applyTranslations() {
    Array.prototype.forEach.call(document.querySelectorAll("[" + translateKey + "]"), function (element) {
      element.textContent = UI.t(element.getAttribute(translateKey));
    });
    var toggle = document.getElementById("admin-language-toggle");
    if (toggle) toggle.textContent = UI.lang() === "zh" ? "English" : "中文";
  }

  function message(element, text, kind) {
    UI.clear(element);
    if (text) element.appendChild(UI.notice(text, kind));
  }

  function resetToken() {
    var fromQuery = new URLSearchParams(window.location.search).get("token");
    if (fromQuery) return fromQuery;
    var hash = String(window.location.hash || "").replace(/^#/, "");
    return new URLSearchParams(hash).get("token") || "";
  }

  function initLogin() {
    var form = document.getElementById("admin-login-form");
    if (!form) return;
    var messageBox = document.getElementById("admin-login-message");

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var password = form.elements.password.value;
      var button = form.querySelector('button[type="submit"]');
      message(messageBox, "");
      if (!password) {
        message(messageBox, UI.t("label.required"), "error");
        return;
      }
      button.disabled = true;
      API.login("admin@local", password).then(function () {
        return API.me();
      }).then(function (admin) {
        UI.setPermissions(admin.permissions || []);
        var returnTo = new URLSearchParams(window.location.search).get("return") || "";
        if (!/^[a-zA-Z0-9][a-zA-Z0-9._-]*\.html(\?[a-zA-Z0-9=&._-]*)?$/.test(returnTo)) {
          returnTo = "";
        }
        window.location.href = returnTo ? "../" + returnTo : "../index.html";
      }).catch(function (err) {
        var text = err && err.status === 401 && err.detail
          ? String(err.detail)
          : UI.apiError(err);
        message(messageBox, text, "error");
        button.disabled = false;
      });
    });

    var forgotForm = document.getElementById("admin-forgot-form");
    var forgotToggle = document.getElementById("admin-forgot-toggle");
    var backBtn = document.getElementById("admin-back-to-login");
    var forgotMsg = document.getElementById("admin-forgot-message");

    if (forgotToggle && forgotForm) {
      forgotToggle.addEventListener("click", function () {
        form.hidden = true;
        forgotForm.hidden = false;
        forgotToggle.hidden = true;
        if (forgotForm.elements.email && form.elements.email) {
          forgotForm.elements.email.value = form.elements.email.value;
        }
      });
    }
    if (backBtn && forgotForm) {
      backBtn.addEventListener("click", function () {
        forgotForm.hidden = true;
        form.hidden = false;
        if (forgotToggle) forgotToggle.hidden = false;
      });
    }
    if (forgotForm) {
      forgotForm.addEventListener("submit", function (event) {
        event.preventDefault();
        var email = (forgotForm.elements.email.value || "").trim();
        var button = forgotForm.querySelector('button[type="submit"]');
        message(forgotMsg, "");
        if (!email) {
          message(forgotMsg, UI.t("label.required"), "error");
          return;
        }
        button.disabled = true;
        API.forgotPassword(email).then(function (result) {
          message(forgotMsg, (result && result.message) || UI.t("label.resetSent"), "success");
          button.disabled = false;
        }).catch(function (err) {
          message(forgotMsg, UI.apiError(err), "error");
          button.disabled = false;
        });
      });
    }
  }

  function initReset() {
    var form = document.getElementById("admin-reset-form");
    if (!form) return;
    var messageBox = document.getElementById("admin-reset-message");
    var token = resetToken();
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var password = form.elements.password.value;
      var confirmation = form.elements.confirmation.value;
      var button = form.querySelector('button[type="submit"]');
      message(messageBox, "");
      if (!token) {
        message(messageBox, UI.t("label.required"), "error");
        return;
      }
      if (password.length < 12 || password !== confirmation) {
        message(messageBox, UI.t("label.required"), "error");
        return;
      }
      button.disabled = true;
      API.resetPassword(token, password, confirmation).then(function (result) {
        message(messageBox, (result && result.message) || UI.t("label.resetDone"), "success");
        UI.toast(UI.t("label.resetDone"), "success");
        button.disabled = false;
      }).catch(function (err) {
        message(messageBox, UI.apiError(err), "error");
        button.disabled = false;
      });
    });
  }

  UI.initLanguage();
  applyTranslations();
  var reason = new URLSearchParams(window.location.search).get("reason");
  if (reason === "expired") {
    var loginMessage = document.getElementById("admin-login-message");
    if (loginMessage) message(loginMessage, UI.t("status.sessionExpired"), "error");
  }
  initLogin();
  initReset();

  document.getElementById("admin-language-toggle")?.addEventListener("click", function () {
    UI.setLanguage(UI.lang() === "zh" ? "en" : "zh");
    applyTranslations();
  });
})(window, document);
