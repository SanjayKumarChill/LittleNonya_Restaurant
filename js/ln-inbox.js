(function (window, document) {
  "use strict";

  var api = window.LN_API;
  var base = api && api.config ? api.config().base : "/api/v1";
  var statusEl = document.getElementById("inbox-status");
  var contentEl = document.getElementById("inbox-content");
  var enquiriesEl = document.getElementById("inbox-enquiries");
  var feedbackEl = document.getElementById("inbox-feedback");
  var data = { enquiries: [], feedback: [] };
  var activeTab = "enquiries";

  function escape(value) {
    return String(value === null || value === undefined ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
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
    var method = options.method || "GET";
    var headers = { Accept: "application/json" };
    if (method !== "GET") {
      var token = cookie("little_nonya_admin_csrf");
      if (token) headers["X-CSRF-Token"] = token;
      if (options.body !== undefined) headers["Content-Type"] = "application/json";
    }
    return window.fetch(base + path, {
      method: method,
      headers: headers,
      credentials: "include",
      cache: "no-store",
      body: options.body === undefined ? undefined : JSON.stringify(options.body)
    }).then(function (res) {
      if (!res.ok) {
        var err = new Error("Request failed");
        err.status = res.status;
        throw err;
      }
      return res.json();
    });
  }

  function showTab(tab) {
    activeTab = tab;
    document.getElementById("inbox-tab-enquiries").setAttribute("aria-pressed", tab === "enquiries" ? "true" : "false");
    document.getElementById("inbox-tab-feedback").setAttribute("aria-pressed", tab === "feedback" ? "true" : "false");
    enquiriesEl.hidden = tab !== "enquiries";
    feedbackEl.hidden = tab !== "feedback";
  }

  function renderEnquiries() {
    if (!data.enquiries.length) { enquiriesEl.innerHTML = "<p>No enquiries yet.</p>"; return; }
    enquiriesEl.innerHTML = data.enquiries.map(function (item) {
      var statuses = ["pending", "confirmed", "declined", "cancelled", "completed"];
      return '<article class="inbox-card" data-id="' + escape(item.id) + '">' +
        '<h3>' + escape(item.customer_name) + ' &middot; ' + escape(item.status) + '</h3>' +
        '<p class="inbox-meta">' + escape(item.email) + (item.phone ? " · " + escape(item.phone) : "") +
        " · " + escape(item.created_at) + "</p>" +
        '<p><strong>Message:</strong> ' + escape(item.customer_message) + "</p>" +
        (item.preferred_date ? '<p class="inbox-meta">Preferred: ' + escape(item.preferred_date) + " " + escape(item.preferred_time || "") + (item.party_size ? " · " + escape(item.party_size) + " guests" : "") + "</p>" : "") +
        '<div class="inbox-actions">' +
        '<select data-field="status">' + statuses.map(function (s) {
          return '<option value="' + s + '"' + (s === item.status ? " selected" : "") + ">" + s + "</option>";
        }).join("") + "</select>" +
        '<button type="button" data-save="enquiry">Save status</button>' +
        '<span class="inbox-saved"></span>' +
        "</div>" +
        '<textarea data-field="admin_notes" placeholder="Internal notes">' + escape(item.admin_notes || "") + "</textarea>" +
        "</article>";
    }).join("");
  }

  function renderFeedback() {
    if (!data.feedback.length) { feedbackEl.innerHTML = "<p>No feedback yet.</p>"; return; }
    feedbackEl.innerHTML = data.feedback.map(function (item) {
      var statuses = ["hidden", "published", "archived"];
      return '<article class="inbox-card" data-id="' + escape(item.id) + '">' +
        '<h3>' + escape(item.customer_name || "Anonymous") + " &middot; " + escape(item.rating) + "/5 &middot; " + escape(item.publication_status) + "</h3>" +
        '<p class="inbox-meta">' + escape(item.created_at) + "</p>" +
        '<p><strong>Feedback:</strong> ' + escape(item.feedback_message) + "</p>" +
        '<div class="inbox-actions">' +
        '<select data-field="publication_status">' + statuses.map(function (s) {
          return '<option value="' + s + '"' + (s === item.publication_status ? " selected" : "") + ">" + s + "</option>";
        }).join("") + "</select>" +
        '<button type="button" data-save="feedback">Save status</button>' +
        '<span class="inbox-saved"></span>' +
        "</div>" +
        '<textarea data-field="admin_response" placeholder="Admin response">' + escape(item.admin_response || "") + "</textarea>" +
        "</article>";
    }).join("");
  }

  function bindSaves() {
    document.addEventListener("click", function (event) {
      var button = event.target.closest("button[data-save]");
      if (!button) return;
      var card = button.closest(".inbox-card");
      var id = card.getAttribute("data-id");
      var kind = button.getAttribute("data-save");
      var statusField = kind === "enquiry" ? "status" : "publication_status";
      var noteField = kind === "enquiry" ? "admin_notes" : "admin_response";
      var payload = {};
      payload[statusField] = card.querySelector('[data-field="' + statusField + '"]').value;
      payload[noteField] = card.querySelector('[data-field="' + noteField + '"]').value;
      button.disabled = true;
      if (window.LN_LOADER) window.LN_LOADER.show();
      var path = kind === "enquiry" ? "/admin/inbox/enquiries/" : "/admin/inbox/feedback/";
      request(path + encodeURIComponent(id), { method: "PATCH", body: payload })
        .then(function () {
          var saved = card.querySelector(".inbox-saved");
          if (saved) saved.textContent = "Saved";
        })
        .catch(function (err) {
          var saved = card.querySelector(".inbox-saved");
          if (saved) saved.textContent = err.status === 401 ? "Session expired" : "Save failed";
        })
        .then(function () {
          button.disabled = false;
          if (window.LN_LOADER) window.LN_LOADER.hide();
        });
    });
  }

  function load() {
    request("/admin/auth/me").then(function () {
      return request("/admin/inbox");
    }).then(function (result) {
      data = result;
      statusEl.textContent = "Loaded " + data.enquiries.length + " enquiries and " + data.feedback.length + " feedback items.";
      contentEl.hidden = false;
      renderEnquiries();
      renderFeedback();
      showTab("enquiries");
      bindSaves();
    }).catch(function (err) {
      if (err.status === 401) {
        statusEl.innerHTML = 'Admin sign in required. <a href="admin/login.html?return=admin-inbox.html">Sign in</a>';
      } else if (err.status === 403) {
        statusEl.textContent = "You do not have permission to view this branch inbox.";
      } else {
        statusEl.textContent = "Unable to load inbox.";
      }
    });
  }

  document.getElementById("inbox-tab-enquiries").addEventListener("click", function () { showTab("enquiries"); });
  document.getElementById("inbox-tab-feedback").addEventListener("click", function () { showTab("feedback"); });
  load();
})(window, document);
