# Little Nonya (娘惹园)

Static website prototype for the Little Nonya restaurant and bakery. Plain HTML, CSS, and vanilla JavaScript — no build step, package install, or framework.

## Preview locally

From the repository root:

```bash
python3 -m http.server 8000
```

Then open [http://localhost:8000](http://localhost:8000).

A Live Server extension (or any static file server) works the same way. Opening the HTML files directly in the browser is fine for a quick look, but a local server is the reliable way to preview.

## Structure

| Path | What it is |
| --- | --- |
| `index.html` | Home |
| `menu.html` | Full menu |
| `specials.html` | Seasonal specials |
| `story.html` | Our story |
| `experiences.html` | Afternoon tea, catering, experience hall |
| `gallery.html` | Photo gallery |
| `visit.html` | Visit and reserve |
| `table-qr.html` | Printable table QR card |
| `table-menu.html` | Mobile menu opened from the table QR |
| `feedback.html` | Guest feedback |
| `privacy.html` | Privacy note |
| `css/styles.css` | All styles |
| `js/site.js` | Language toggle, navigation, dish detail, lightbox |
| `images/brand/` | Logo, monogram, icons |
| `images/menu/` | Dish photos |
| `images/places/` | Shop and dining-room photos |
| `images/qr/` | Table and feedback QR assets |
| `images/specials/` | Christmas and 紫韵南洋 photos |
| `favicon.ico` | Site icon |

## Current features

- Bilingual header toggle (English / 中文). The choice is saved in `localStorage` under `ln-ui-lang`.
- Home page specials side column (Christmas and 紫韵南洋).
- Dish detail view on the menu (and specials).
- Table QR card and the matching mobile menu.
- Feedback page.

## For collaborators

Prices, address, phone, hours, and WhatsApp / review links are intentionally left blank or marked as placeholders until the client confirms them.

Suggested dish names and Chinese copy should be reviewed with the client before launch. Treat the current wording as a draft, not final menu copy.
