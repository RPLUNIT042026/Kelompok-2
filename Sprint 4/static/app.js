const rupiah = new Intl.NumberFormat("id-ID", {
  style: "currency", currency: "IDR", maximumFractionDigits: 0,
});
const shippingPrices = { Reguler: 18000, Ekspres: 30000, "Hari Ini": 45000 };
const paymentMethods = ["QRIS", "Transfer Bank", "DANA", "OVO", "GoPay"];
const state = { products: [], category: "Semua", search: "", cart: null, order: null, product: null, reviews: null, compareIds: [], activeView: "catalog", paymentMethod: "QRIS", toastTimer: null, csrfToken: document.body.dataset.csrfToken, userRole: document.body.dataset.userRole };
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

async function api(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (method !== "GET") headers["X-CSRF-Token"] = state.csrfToken;
  const response = await fetch(url, {
    ...options,
    headers,
  });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || "Permintaan tidak dapat diproses.");
  return body;
}

function showAuthMessage(message) {
  const element = $("#auth-message");
  element.textContent = message;
  element.classList.remove("hidden");
}

function setAuthMode(mode) {
  const registering = mode === "register";
  $("#login-form").classList.toggle("hidden", registering);
  $("#register-form").classList.toggle("hidden", !registering);
  $("#auth-title").textContent = registering ? "Buat akun baru" : "Selamat datang kembali";
  $(".auth-subtitle").textContent = registering
    ? "Daftar untuk menyimpan keranjang dan pesananmu."
    : "Masuk untuk melanjutkan perjalananmu.";
  $("#auth-message").classList.add("hidden");
  $$(".auth-tab").forEach((tab) => {
    const selected = tab.dataset.authMode === mode;
    tab.classList.toggle("selected", selected);
    tab.setAttribute("aria-selected", String(selected));
  });
}

async function submitAuth(event, mode) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = $('button[type="submit"]', form);
  const fields = Object.fromEntries(new FormData(form).entries());
  if (mode === "register" && fields.password !== fields.password_confirmation) {
    showAuthMessage("Kata sandi dan konfirmasi tidak sama.");
    return;
  }
  delete fields.password_confirmation;
  button.disabled = true;
  $("#auth-message").classList.add("hidden");
  try {
    const result = await api(`/api/auth/${mode}`, { method: "POST", body: JSON.stringify(fields) });
    state.csrfToken = result.csrf_token;
    window.location.assign("/");
  } catch (error) {
    showAuthMessage(error.message);
    button.disabled = false;
  }
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => toast.classList.remove("show"), 2800);
}

function setView(view) {
  state.activeView = view;
  $$(".page-view").forEach((section) => section.classList.toggle("hidden", section.id !== `${view}-view`));
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function updateHeader() {
  $("#cart-count").textContent = state.cart?.count || 0;
  $$(".nav-link[data-view]").forEach((link) => link.classList.toggle("active", state.activeView === link.dataset.view));
}

function artMarkup(className = "product-art", tint = "#e9e1d5") {
  return `<div class="${className}" style="--art-bg:${tint}" aria-hidden="true"><div class="camera-mini"><i class="camera-dot"></i></div></div>`;
}

function renderProducts() {
  const grid = $("#product-grid");
  if (!state.products.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><h2>Kamera belum ditemukan</h2><p>Coba kata kunci atau kategori lain.</p></div>`;
    return;
  }
  const colors = ["#e8dfd1", "#d9e0db", "#eadfd8"];
  grid.innerHTML = state.products.map((product, index) => `
    <article class="product-card" data-product="${product.id}" tabindex="0" role="button" aria-label="Lihat ${escapeHtml(product.name)}">
      ${artMarkup("product-art", colors[index % colors.length])}
      <span class="product-tag">${escapeHtml(product.category)}</span>
      <div class="product-card-body">
        <p class="product-brand">${escapeHtml(product.brand)}</p>
        <div class="product-name-row"><h3>${escapeHtml(product.name)}</h3><p class="product-price">${rupiah.format(product.price)}</p></div>
        <div class="product-meta"><span>${escapeHtml(product.sensor)}</span><span>${product.resolution_mp} MP</span><span>Stok ${product.stock}</span></div>
        <div class="product-open">Lihat detail & digital twin <span>↗</span></div>
        <button class="compare-toggle" type="button" data-action="toggle-compare" data-id="${product.id}" aria-pressed="${state.compareIds.includes(product.id)}">
          ${state.compareIds.includes(product.id) ? "✓ Dipilih untuk perbandingan" : "＋ Bandingkan"}
        </button>
      </div>
    </article>`).join("");
  $$(".product-card", grid).forEach((card) => {
    card.addEventListener("click", (event) => {
      if (event.target.closest("[data-action='toggle-compare']")) return;
      openProduct(Number(card.dataset.product));
    });
    card.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") openProduct(Number(card.dataset.product));
    });
  });
  renderCompareControls();
}

async function loadProducts() {
  const query = new URLSearchParams();
  if (state.search) query.set("search", state.search);
  if (state.category !== "Semua") query.set("category", state.category);
  state.products = await api(`/api/products?${query}`);
  renderProducts();
}

async function openProduct(id) {
  try {
    const [product, reviews] = await Promise.all([
      api(`/api/products/${id}`),
      api(`/api/products/${id}/reviews`),
    ]);
    state.product = product;
    state.reviews = reviews;
    renderProductDetail();
    setView("detail");
  } catch (error) {
    showToast(error.message);
  }
}

function renderProductDetail() {
  const p = state.product;
  const colors = { Mirrorless: "#e8dfd1", DSLR: "#d9e0db", Pocket: "#eadfd8" };
  $("#product-detail").innerHTML = `
    <div class="detail-layout">
      <section class="twin-panel" aria-label="Digital twin kamera">
        <div class="twin-top"><span>DIGITAL TWIN / 01</span><span class="viewer-hint">Geser untuk memutar · scroll untuk zoom</span></div>
        <div class="viewer-stage" id="viewer-stage" style="--art-bg:${colors[p.category]}">
          <div class="camera-object" id="camera-object" role="img" aria-label="Model ilustrasi 3D ${escapeHtml(p.name)}">
            <div class="camera-face front"><i class="camera-hotshoe"></i><i class="camera-status"></i><i class="camera-grip"></i></div>
            <div class="camera-face back"></div><div class="camera-face left"></div>
            <div class="camera-face right"></div><div class="camera-face top"></div><div class="camera-face bottom"></div>
          </div>
        </div>
        <div class="twin-bottom"><span>MODEL ILUSTRASI BUATAN CSS</span><span>DRAG ↔ 360°</span></div>
      </section>
      <section class="detail-info">
        <p class="eyebrow">${escapeHtml(p.brand)} · ${escapeHtml(p.category)}</p>
        <h1>${escapeHtml(p.name)}</h1>
        <p class="price">${rupiah.format(p.price)}</p>
        <p class="description">${escapeHtml(p.description)}</p>
        <p class="stock-line">${p.stock > 0 ? `● Tersedia · ${p.stock} unit` : "● Stok habis"}</p>
        <div class="spec-grid">
          <div class="spec"><small>Sensor</small><b>${escapeHtml(p.sensor)}</b></div>
          <div class="spec"><small>Resolusi</small><b>${p.resolution_mp} MP</b></div>
          <div class="spec"><small>Video</small><b>${escapeHtml(p.video)}</b></div>
          <div class="spec"><small>Fitur</small><b>${escapeHtml(p.feature)}</b></div>
        </div>
        <div class="simulator">
          <h3>Simulasikan pengaturan foto</h3>
          <div class="simulator-grid">
            <label>ISO<input id="sim-iso" type="range" min="${p.twin.iso_min}" max="${p.twin.iso_max}" step="${p.twin.iso_max > 10000 ? 100 : 100}" value="400"><output id="iso-output"></output></label>
            <label>Aperture<input id="sim-aperture" type="range" min="${p.twin.aperture_min}" max="${p.twin.aperture_max}" step="0.1" value="${Math.min(5.6, p.twin.aperture_max)}"><output id="aperture-output"></output></label>
            <label>Shutter<input id="sim-shutter" type="range" min="0" max="${p.twin.shutter_speeds.length - 1}" step="1" value="4"><output id="shutter-output"></output></label>
          </div>
          <div class="simulation-preview"><div class="preview-frame" id="preview-frame" style="--art-bg:${colors[p.category]}"></div><p>Perkiraan eksposur<br><b id="exposure-result">Menghitung...</b><br><span id="exposure-stops"></span></p></div>
        </div>
        <div class="detail-actions">
          <button class="button button-orange" data-action="add-cart" ${p.stock < 1 ? "disabled" : ""}>Tambah ke keranjang <span>＋</span></button>
          <button class="button button-outline" data-action="cart">Lihat keranjang</button>
        </div>
      </section>
    </div>
    <section class="reviews-section">
      <div class="section-heading"><div><p class="eyebrow">CERITA PEMILIK</p><h2>Rating & ulasan</h2></div>
        <p class="muted">${state.reviews.review_count ? `★ ${state.reviews.average_rating} dari 5 · ${state.reviews.review_count} ulasan` : "Belum ada ulasan"}</p>
      </div>
      <div class="reviews-layout">
        <div class="review-list">${state.reviews.items.length ? state.reviews.items.map((review) => `
          <article class="review-card"><div class="review-top"><b>${escapeHtml(review.reviewer)}</b><span>${"★".repeat(review.rating)}${"☆".repeat(5 - review.rating)}</span></div>
            <p>${escapeHtml(review.comment)}</p><small>${escapeHtml(review.created_at)}</small></article>`).join("")
          : `<p class="muted">Jadilah yang pertama berbagi pengalaman setelah membeli kamera ini.</p>`}
        </div>
        ${state.reviews.eligible ? `<form id="review-form" class="review-form">
          <h3>Tulis ulasan</h3><label>Rating<select name="rating" required><option value="5">5 — Sangat baik</option><option value="4">4 — Baik</option><option value="3">3 — Cukup</option><option value="2">2 — Kurang</option><option value="1">1 — Buruk</option></select></label>
          <label>Pengalamanmu<textarea name="comment" minlength="3" maxlength="500" required placeholder="Bagikan pengalaman setelah memakai kamera ini"></textarea></label>
          <button class="button button-orange" type="submit">Kirim ulasan</button>
        </form>` : `<p class="review-note">Ulasan dapat ditulis setelah pembayaran kamera ini berhasil.</p>`}
      </div>
    </section>`;
  setupViewer();
  setupSimulator();
  const reviewForm = $("#review-form");
  if (reviewForm) reviewForm.addEventListener("submit", submitReview);
}

async function submitReview(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = $('button[type="submit"]', form);
  button.disabled = true;
  try {
    const fields = Object.fromEntries(new FormData(form).entries());
    await api(`/api/products/${state.product.id}/reviews`, {
      method: "POST",
      body: JSON.stringify({ rating: Number(fields.rating), comment: fields.comment }),
    });
    state.reviews = await api(`/api/products/${state.product.id}/reviews`);
    renderProductDetail();
    showToast("Ulasan berhasil disimpan.");
  } catch (error) {
    showToast(error.message);
    button.disabled = false;
  }
}

function renderCompareControls() {
  const controls = $("#compare-controls");
  if (!controls) return;
  controls.innerHTML = `<span>${state.compareIds.length} dari 3 kamera dipilih</span>
    <button class="button button-dark" data-action="open-compare" ${state.compareIds.length < 2 ? "disabled" : ""}>Bandingkan kamera →</button>`;
  $$(".compare-toggle").forEach((button) => {
    const selected = state.compareIds.includes(Number(button.dataset.id));
    button.setAttribute("aria-pressed", String(selected));
    button.textContent = selected ? "✓ Dipilih untuk perbandingan" : "＋ Bandingkan";
    button.disabled = !selected && state.compareIds.length >= 3;
  });
}

async function renderComparison() {
  const content = $("#compare-content");
  content.innerHTML = `<p class="eyebrow">PILIHAN BERDAMPINGAN</p><h1 class="page-title">Perbandingan kamera</h1>`;
  if (state.compareIds.length < 2) {
    content.innerHTML += `<div class="empty-state"><h2>Pilih minimal dua kamera</h2><p>Kembali ke katalog dan tekan “Bandingkan” pada dua atau tiga kamera.</p><button class="button button-dark" data-action="back-catalog">Pilih kamera ↗</button></div>`;
    return;
  }
  try {
    const products = await api(`/api/compare?ids=${state.compareIds.join(",")}`);
    const fields = [
      ["Kategori", (product) => product.category],
      ["Sensor", (product) => product.sensor],
      ["Resolusi", (product) => `${product.resolution_mp} MP`],
      ["Video", (product) => product.video],
      ["Fitur", (product) => product.feature],
      ["Rentang ISO", (product) => `${product.twin.iso_min.toLocaleString("id-ID")}–${product.twin.iso_max.toLocaleString("id-ID")}`],
      ["Harga", (product) => rupiah.format(product.price)],
      ["Stok", (product) => `${product.stock} unit`],
    ];
    content.innerHTML += `<div class="compare-table-wrap"><table class="compare-table">
      <thead><tr><th>Spesifikasi</th>${products.map((product) => `<th>${escapeHtml(product.name)}<small>${escapeHtml(product.brand)}</small></th>`).join("")}</tr></thead>
      <tbody>${fields.map(([label, getter]) => `<tr><th>${label}</th>${products.map((product) => `<td>${escapeHtml(getter(product))}</td>`).join("")}</tr>`).join("")}</tbody>
      </table></div><button class="button button-outline" data-action="clear-compare">Hapus pilihan</button>`;
  } catch (error) {
    content.innerHTML += `<div class="empty-state"><h2>Perbandingan tidak dapat dimuat</h2><p>${escapeHtml(error.message)}</p></div>`;
  }
}

async function renderAdminDashboard() {
  const content = $("#admin-content");
  if (!content) return;
  content.innerHTML = `<p class="eyebrow">AREA PEMILIK</p><h1 class="page-title">Dashboard toko</h1><p class="muted">Memuat ringkasan operasional...</p>`;
  try {
    const result = await api("/api/admin/dashboard");
    content.innerHTML = `
      <p class="eyebrow">AREA PEMILIK</p><h1 class="page-title">Dashboard toko</h1>
      <div class="admin-stat-grid">
        <article class="admin-stat"><small>Total pesanan</small><b>${result.summary.order_count}</b></article>
        <article class="admin-stat"><small>Pesanan diproses</small><b>${result.summary.processing_count}</b></article>
        <article class="admin-stat"><small>Penjualan dibayar</small><b>${rupiah.format(result.summary.sales_total)}</b></article>
        <article class="admin-stat ${result.summary.low_stock_count ? "warning" : ""}"><small>Stok menipis (≤5)</small><b>${result.summary.low_stock_count}</b></article>
      </div>
      <div class="admin-tables">
        <section class="admin-table-card"><h2>Pesanan terbaru</h2>
          ${result.recent_orders.length ? `<div class="admin-table-wrap"><table class="admin-table"><thead><tr><th>Nomor</th><th>Penerima</th><th>Status</th><th>Total</th></tr></thead><tbody>
            ${result.recent_orders.map((order) => `<tr><td>${escapeHtml(order.id)}</td><td>${escapeHtml(order.recipient)}<small>${escapeHtml(order.email)}</small></td><td><span class="status-pill">${escapeHtml(order.status)}</span></td><td>${rupiah.format(order.total)}</td></tr>`).join("")}
          </tbody></table></div>` : `<p class="muted">Belum ada pesanan.</p>`}
        </section>
        <section class="admin-table-card"><h2>Perlu restok</h2>
          ${result.low_stock.length ? `<div class="admin-table-wrap"><table class="admin-table"><thead><tr><th>Kamera</th><th>Kategori</th><th>Stok</th></tr></thead><tbody>
            ${result.low_stock.map((product) => `<tr><td>${escapeHtml(product.name)}</td><td>${escapeHtml(product.category)}</td><td><span class="stock-warning">${product.stock}</span></td></tr>`).join("")}
          </tbody></table></div>` : `<p class="muted">Semua stok aman.</p>`}
        </section>
      </div>
      <section class="admin-table-card add-camera-card"><h2>Tambah kamera baru</h2>
        <p class="muted">Kamera langsung muncul di katalog lengkap dengan digital twin dan simulator.</p>
        <p id="add-camera-message" class="auth-message hidden" role="alert"></p>
        <form id="add-camera-form" class="add-camera-form">
          <label>Nama kamera<input name="name" required maxlength="80" placeholder="mis. EOS R50"></label>
          <label>Merek<input name="brand" required maxlength="60" placeholder="mis. Canon"></label>
          <label>Kategori<select name="category"><option>Mirrorless</option><option>DSLR</option><option>Pocket</option></select></label>
          <label>Sensor<input name="sensor" required maxlength="40" placeholder="mis. APS-C"></label>
          <label>Resolusi (MP)<input name="resolution_mp" type="number" step="0.1" min="1" required placeholder="24.2"></label>
          <label>Video<input name="video" required maxlength="60" placeholder="4K 30 fps"></label>
          <label>Fitur unggulan<input name="feature" required maxlength="100" placeholder="mis. Dual Pixel CMOS AF II"></label>
          <label>Harga (Rp)<input name="price" type="number" min="1" step="1" required placeholder="11000000"></label>
          <label>Stok<input name="stock" type="number" min="0" step="1" required value="5"></label>
          <label>ISO min<input name="iso_min" type="number" min="25" step="1" required value="100"></label>
          <label>ISO maks<input name="iso_max" type="number" min="26" step="1" required value="25600"></label>
          <label>Aperture terkecil (f/)<input name="aperture_min" type="number" step="0.1" min="0.7" required value="1.8"></label>
          <label>Aperture terbesar (f/)<input name="aperture_max" type="number" step="0.1" min="0.7" required value="22"></label>
          <label class="wide">Deskripsi<textarea name="description" required maxlength="500" rows="3" placeholder="Deskripsi singkat kamera"></textarea></label>
          <button class="button button-orange wide" type="submit">Simpan kamera</button>
        </form>
      </section>`;
    setupAddCameraForm();
  } catch (error) {
    content.innerHTML = `<p class="eyebrow">AREA PEMILIK</p><h1 class="page-title">Dashboard toko</h1><div class="empty-state"><p>${escapeHtml(error.message)}</p></div>`;
  }
}

function setupAddCameraForm() {
  const form = $("#add-camera-form");
  if (!form) return;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const message = $("#add-camera-message");
    const button = $('button[type="submit"]', form);
    const data = Object.fromEntries(new FormData(form).entries());
    ["resolution_mp", "price", "stock", "iso_min", "iso_max", "aperture_min", "aperture_max"].forEach((key) => { data[key] = Number(data[key]); });
    button.disabled = true;
    message.classList.add("hidden");
    try {
      const product = await api("/api/admin/products", { method: "POST", body: JSON.stringify(data) });
      await loadProducts();
      showToast(`${product.name} ditambahkan ke katalog.`);
      await renderAdminDashboard();
    } catch (error) {
      message.textContent = error.message;
      message.classList.remove("hidden");
      button.disabled = false;
    }
  });
}

function setupViewer() {
  const stage = $("#viewer-stage");
  const camera = $("#camera-object");
  let rotateX = -8;
  let rotateY = -26;
  let scale = 1;
  let start = null;
  const update = () => { camera.style.transform = `rotateX(${rotateX}deg) rotateY(${rotateY}deg) scale(${scale})`; };
  stage.addEventListener("pointerdown", (event) => {
    start = { x: event.clientX, y: event.clientY };
    stage.setPointerCapture(event.pointerId);
  });
  stage.addEventListener("pointermove", (event) => {
    if (!start) return;
    rotateY += (event.clientX - start.x) * .75;
    rotateX = Math.max(-65, Math.min(65, rotateX - (event.clientY - start.y) * .55));
    start = { x: event.clientX, y: event.clientY };
    update();
  });
  stage.addEventListener("pointerup", () => { start = null; });
  stage.addEventListener("pointercancel", () => { start = null; });
  stage.addEventListener("wheel", (event) => {
    event.preventDefault();
    scale = Math.max(.72, Math.min(1.35, scale - Math.sign(event.deltaY) * .06));
    update();
  }, { passive: false });
}

function setupSimulator() {
  const p = state.product;
  const iso = $("#sim-iso");
  const aperture = $("#sim-aperture");
  const shutter = $("#sim-shutter");
  const shutters = p.twin.shutter_speeds;
  if (Number(iso.max) < Number(iso.value)) iso.value = iso.max;
  const update = () => {
    const isoValue = Number(iso.value);
    const apertureValue = Number(aperture.value);
    const shutterValue = shutters[Number(shutter.value)];
    $("#iso-output").textContent = isoValue.toLocaleString("id-ID");
    $("#aperture-output").textContent = `f/${apertureValue.toFixed(1)}`;
    $("#shutter-output").textContent = shutterValue;
    simulatePhoto(isoValue, apertureValue, shutterValue);
  };
  [iso, aperture, shutter].forEach((control) => control.addEventListener("input", update));
  update();
}

async function simulatePhoto(iso, aperture, shutter) {
  try {
    const result = await api(`/api/products/${state.product.id}/simulate`, {
      method: "POST", body: JSON.stringify({ iso, aperture, shutter }),
    });
    const brightness = Math.max(.42, Math.min(1.8, 2 ** (result.stops / 2)));
    $("#preview-frame").style.filter = `brightness(${brightness})`;
    $("#exposure-result").textContent = result.exposure;
    $("#exposure-stops").textContent = `${result.stops > 0 ? "+" : ""}${result.stops} stop dari referensi`;
  } catch (error) {
    $("#exposure-result").textContent = error.message;
  }
}

async function refreshCart() {
  state.cart = await api("/api/cart");
  updateHeader();
  return state.cart;
}

function renderCart() {
  const cart = state.cart;
  if (!cart?.items.length) {
    $("#cart-content").innerHTML = `<div class="empty-state"><div class="empty-icon">◌</div><h2>Keranjangmu masih kosong</h2><p>Temukan kamera yang cocok untuk cerita berikutnya.</p><button class="button button-dark" data-action="back-catalog">Jelajahi kamera ↗</button></div>`;
    return;
  }
  $("#cart-content").innerHTML = `
    <p class="eyebrow">BELANJAANMU</p><h1 class="page-title">Keranjang</h1>
    <div class="cart-layout">
      <div class="cart-items">${cart.items.map((item, index) => `
        <article class="cart-item">
          <div class="cart-thumb" style="background:${["#e8dfd1","#d9e0db","#eadfd8"][index % 3]}"><div class="camera-mini"></div></div>
          <div><h3>${escapeHtml(item.name)}</h3><p>${escapeHtml(item.brand)} · ${escapeHtml(item.category)}</p>
            <div class="quantity-control"><button data-action="quantity" data-id="${item.id}" data-change="-1" aria-label="Kurangi jumlah">−</button><span>${item.quantity}</span><button data-action="quantity" data-id="${item.id}" data-change="1" aria-label="Tambah jumlah">＋</button></div>
            <button class="remove-item" data-action="remove-cart" data-id="${item.id}">Hapus</button>
          </div><span class="cart-price">${rupiah.format(item.subtotal)}</span>
        </article>`).join("")}</div>
      <aside class="summary-card"><h3>Ringkasan</h3><div class="summary-row"><span>Subtotal (${cart.count} item)</span><span>${rupiah.format(cart.subtotal)}</span></div><div class="summary-row"><span>Pengiriman</span><span>Dihitung saat checkout</span></div><div class="summary-row total"><span>Total sementara</span><span>${rupiah.format(cart.subtotal)}</span></div><button class="button button-orange" data-action="checkout">Lanjut checkout →</button></aside>
    </div>`;
}

function renderCheckout() {
  const cart = state.cart;
  if (!cart?.items.length) {
    showToast("Tambahkan kamera ke keranjang sebelum checkout.");
    setView("cart");
    renderCart();
    return;
  }
  $("#checkout-content").innerHTML = `
    <p class="eyebrow">SATU LANGKAH LAGI</p><h1 class="page-title">Checkout</h1>
    <form id="checkout-form" class="checkout-layout">
      <section class="form-card"><h3>Informasi pengiriman</h3>
        <div class="form-field"><label for="recipient">Nama penerima</label><input id="recipient" name="name" required minlength="2" maxlength="100" autocomplete="name" placeholder="Nama lengkap"></div>
        <div class="form-field"><label for="phone">Nomor telepon</label><input id="phone" name="phone" required inputmode="tel" autocomplete="tel" placeholder="08xxxxxxxxxx"></div>
        <div class="form-field"><label for="address">Alamat lengkap</label><textarea id="address" name="address" required minlength="8" maxlength="250" autocomplete="street-address" placeholder="Jalan, nomor rumah, kecamatan"></textarea></div>
        <div class="form-field"><label for="city">Kota / Kabupaten</label><input id="city" name="city" required minlength="2" maxlength="100" autocomplete="address-level2" placeholder="Contoh: Bandung"></div>
        <div class="form-field"><label for="shipping">Pilihan pengiriman (tarif simulasi)</label><select id="shipping" name="shipping"><option value="Reguler">Reguler · ${rupiah.format(shippingPrices.Reguler)}</option><option value="Ekspres">Ekspres · ${rupiah.format(shippingPrices.Ekspres)}</option><option value="Hari Ini">Hari Ini · ${rupiah.format(shippingPrices["Hari Ini"])}</option></select></div>
      </section>
      <aside class="summary-card checkout-summary"><h3>Rincian belanja</h3>${cart.items.map((item) => `<div class="summary-row"><span>${escapeHtml(item.name)} × ${item.quantity}</span><span>${rupiah.format(item.subtotal)}</span></div>`).join("")}<div class="summary-row"><span>Subtotal</span><span id="checkout-subtotal">${rupiah.format(cart.subtotal)}</span></div><div class="summary-row"><span>Pengiriman</span><span id="checkout-shipping">${rupiah.format(shippingPrices.Reguler)}</span></div><div class="summary-row total"><span>Total</span><span id="checkout-total">${rupiah.format(cart.subtotal + shippingPrices.Reguler)}</span></div><button class="button button-orange" type="submit">Buat pesanan →</button></aside>
    </form>`;
  $("#shipping").addEventListener("change", updateCheckoutTotal);
  $("#checkout-form").addEventListener("submit", submitCheckout);
}

function updateCheckoutTotal() {
  const cost = shippingPrices[$("#shipping").value];
  $("#checkout-shipping").textContent = rupiah.format(cost);
  $("#checkout-total").textContent = rupiah.format(state.cart.subtotal + cost);
}

async function submitCheckout(event) {
  event.preventDefault();
  const button = $('button[type="submit"]', event.currentTarget);
  button.disabled = true;
  try {
    const fields = Object.fromEntries(new FormData(event.currentTarget).entries());
    state.order = await api("/api/checkout", { method: "POST", body: JSON.stringify(fields) });
    await refreshCart();
    renderPayment();
    setView("payment");
    await refreshNotifications();
  } catch (error) {
    showToast(error.message);
    button.disabled = false;
  }
}

function renderPayment() {
  const order = state.order;
  const methods = paymentMethods.map((method) => `
    <button type="button" class="payment-method ${state.paymentMethod === method ? "selected" : ""}" data-action="method" data-method="${method}">
      ${method}<small>Mode simulasi lokal</small>
    </button>`).join("");
  $("#payment-content").innerHTML = `
    <p class="eyebrow">PEMBAYARAN</p><h1 class="page-title">Selesaikan pesanan</h1>
    <div class="payment-layout">
      <section class="payment-card"><h3>Pilih metode pembayaran</h3><div class="payment-methods">${methods}</div>
        <div class="sandbox-note"><b>Sandbox lokal — bukan transaksi sungguhan.</b><br>Tidak ada data kartu, PIN, atau kredensial yang diminta. Pilih hasil simulasi untuk menyelesaikan demo.</div>
        <div class="payment-outcome"><label for="payment-outcome">Hasil simulasi</label><select id="payment-outcome"><option value="success">Berhasil</option><option value="failure">Gagal (uji skenario)</option></select></div>
        <button class="button button-orange" data-action="pay">Bayar ${rupiah.format(order.total)} →</button>
      </section>
      <aside class="summary-card"><h3>Ringkasan pesanan</h3><p class="order-reference">${order.id}</p>${order.items.map((item) => `<div class="summary-row"><span>${escapeHtml(item.product_name)} × ${item.quantity}</span><span>${rupiah.format(item.subtotal)}</span></div>`).join("")}<div class="summary-row"><span>Subtotal</span><span>${rupiah.format(order.subtotal)}</span></div><div class="summary-row"><span>${escapeHtml(order.shipping)}</span><span>${rupiah.format(order.shipping_cost)}</span></div><div class="summary-row total"><span>Total</span><span>${rupiah.format(order.total)}</span></div></aside>
    </div>`;
}

async function submitPayment() {
  const button = $('[data-action="pay"]');
  button.disabled = true;
  try {
    state.order = await api(`/api/orders/${state.order.id}/pay`, {
      method: "POST",
      body: JSON.stringify({ method: state.paymentMethod, outcome: $("#payment-outcome").value }),
    });
    renderConfirmation();
    setView("confirmation");
    await refreshProducts();
    await refreshNotifications();
  } catch (error) {
    showToast(error.message);
    button.disabled = false;
  }
}

function renderConfirmation() {
  const order = state.order;
  const success = order.status === "diproses";
  const statusText = success ? "Pembayaran berhasil" : "Pembayaran belum berhasil";
  const method = order.payment?.method || state.paymentMethod;
  $("#confirmation-content").innerHTML = `
    <div class="confirmation-wrap"><section class="confirmation-card">
      <div class="success-mark">${success ? "✓" : "↻"}</div><p class="eyebrow">${success ? "PESANAN DITERIMA" : "COBA LAGI KAPAN SAJA"}</p>
      <h1>${statusText}</h1><p>${success ? "Pesananmu akan segera kami proses." : "Tidak ada dana yang diproses dalam simulasi ini. Pembayaran dapat dicoba kembali."}</p>
      <div class="confirmation-detail"><div class="summary-row"><span>Nomor pesanan</span><b>${order.id}</b></div><div class="summary-row"><span>Status pesanan</span><b>${success ? "Diproses" : "Pembayaran gagal"}</b></div><div class="summary-row"><span>Metode simulasi</span><b>${escapeHtml(method)}</b></div><div class="summary-row"><span>Total</span><b>${rupiah.format(order.total)}</b></div></div>
      ${success
        ? `<button class="button button-dark" data-view="catalog">Kembali ke katalog ↗</button>`
        : `<button class="button button-orange" data-action="retry-payment">Coba pembayaran lagi →</button>`}
    </section></div>`;
}

async function refreshNotifications() {
  try {
    const result = await api("/api/notifications");
    $("#notification-count").textContent = result.unread;
    $("#notification-count").classList.toggle("hidden", result.unread < 1);
    $("#notification-list").innerHTML = result.items.length
      ? result.items.map((item) => `<article class="notification-item ${item.is_read ? "" : "unread"}"><b>${escapeHtml(item.title)}</b><p>${escapeHtml(item.message)}</p><small>${escapeHtml(item.order_id)} · ${escapeHtml(item.created_at)}</small></article>`).join("")
      : `<div class="notification-empty">Belum ada pembaruan.</div>`;
    return result;
  } catch (error) {
    showToast(error.message);
    return null;
  }
}

async function openNotifications() {
  $("#notification-panel").classList.remove("hidden");
  await refreshNotifications();
  await api("/api/notifications/read", { method: "POST", body: "{}" });
  $("#notification-count").classList.add("hidden");
  $$(".notification-item").forEach((item) => item.classList.remove("unread"));
}

async function refreshProducts() {
  await loadProducts();
  if (state.product) {
    const updated = state.products.find((product) => product.id === state.product.id);
    if (updated) state.product.stock = updated.stock;
  }
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}

document.addEventListener("click", async (event) => {
  const viewLink = event.target.closest("[data-view]");
  if (viewLink) {
    event.preventDefault();
    state.product = null;
    if (viewLink.dataset.view === "catalog") {
      await loadProducts();
    } else if (viewLink.dataset.view === "compare") {
      await renderComparison();
    } else if (viewLink.dataset.view === "admin" && ["owner", "admin"].includes(state.userRole)) {
      await renderAdminDashboard();
    } else {
      return;
    }
    setView(viewLink.dataset.view);
    return;
  }
  const category = event.target.closest("[data-category]");
  if (category) {
    state.category = category.dataset.category;
    $$(".category-tab").forEach((tab) => tab.classList.toggle("selected", tab === category));
    await loadProducts();
    return;
  }
  const action = event.target.closest("[data-action]");
  if (!action) return;
  try {
    switch (action.dataset.action) {
      case "cart":
        await refreshCart();
        renderCart();
        setView("cart");
        break;
      case "back-catalog":
        setView("catalog");
        break;
      case "add-cart":
        await api("/api/cart/items", { method: "POST", body: JSON.stringify({ product_id: state.product.id, quantity: 1 }) });
        await refreshCart();
        showToast(`${state.product.name} ditambahkan ke keranjang.`);
        break;
      case "quantity": {
        const item = state.cart.items.find((entry) => entry.id === Number(action.dataset.id));
        const quantity = item.quantity + Number(action.dataset.change);
        if (quantity < 1) break;
        state.cart = await api(`/api/cart/items/${item.id}`, { method: "PUT", body: JSON.stringify({ quantity }) });
        renderCart();
        updateHeader();
        break;
      }
      case "remove-cart":
        state.cart = await api(`/api/cart/items/${action.dataset.id}`, { method: "DELETE" });
        renderCart();
        updateHeader();
        break;
      case "checkout":
        renderCheckout();
        setView("checkout");
        break;
      case "method":
        state.paymentMethod = action.dataset.method;
        renderPayment();
        break;
      case "pay":
        await submitPayment();
        break;
      case "retry-payment":
        renderPayment();
        setView("payment");
        break;
      case "notifications":
        await openNotifications();
        break;
      case "logout":
        await api("/api/auth/logout", { method: "POST", body: "{}" });
        window.location.assign("/");
        break;
      case "toggle-compare": {
        const id = Number(action.dataset.id);
        if (state.compareIds.includes(id)) {
          state.compareIds = state.compareIds.filter((selectedId) => selectedId !== id);
        } else if (state.compareIds.length < 3) {
          state.compareIds.push(id);
        }
        renderCompareControls();
        break;
      }
      case "open-compare":
        await renderComparison();
        setView("compare");
        break;
      case "clear-compare":
        state.compareIds = [];
        await loadProducts();
        renderComparison();
        setView("catalog");
        break;
      case "close-notifications":
        $("#notification-panel").classList.add("hidden");
        break;
      default:
        break;
    }
  } catch (error) {
    showToast(error.message);
  }
});

if (document.body.dataset.authenticated === "true") {
  $("#search-input").addEventListener("input", (event) => {
    clearTimeout(state.searchTimer);
    state.searchTimer = setTimeout(async () => {
      state.search = event.target.value.trim();
      await loadProducts();
    }, 180);
  });

  document.addEventListener("click", (event) => {
    if (!event.target.closest("#notification-panel, [data-action='notifications']")) {
      $("#notification-panel").classList.add("hidden");
    }
  });

  (async function start() {
    try {
      await refreshCart();
      await Promise.all([loadProducts(), refreshNotifications()]);
      if (state.userRole === "owner" || state.userRole === "admin") {
        const adminLink = $('[data-view="admin"]');
        if (adminLink) adminLink.classList.add("admin-nav-link");
      }
    } catch (error) {
      $("#product-grid").innerHTML = `<div class="empty-state" style="grid-column:1/-1"><h2>Aplikasi belum siap</h2><p>${escapeHtml(error.message)}</p></div>`;
    }
  })();
} else {
  $$(".auth-tab").forEach((tab) => {
    tab.addEventListener("click", () => setAuthMode(tab.dataset.authMode));
  });
  $("#login-form").addEventListener("submit", (event) => submitAuth(event, "login"));
  $("#register-form").addEventListener("submit", (event) => submitAuth(event, "register"));
  $$("[data-demo-role]").forEach((button) => {
    button.addEventListener("click", async () => {
      $$("[data-demo-role]").forEach((item) => { item.disabled = true; });
      $("#auth-message").classList.add("hidden");
      try {
        const result = await api("/api/auth/demo", { method: "POST", body: JSON.stringify({ role: button.dataset.demoRole }) });
        state.csrfToken = result.csrf_token;
        window.location.assign("/");
      } catch (error) {
        showAuthMessage(error.message);
        $$("[data-demo-role]").forEach((item) => { item.disabled = false; });
      }
    });
  });
}
