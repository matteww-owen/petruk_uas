"use strict";
/* app.js - tampilan UniRental Mobil.
   Semua data & logika (sorting, searching, sewa, file) diproses Python lewat /api/...
   File ini hanya menampilkan data dan mengirim input pengguna. */

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const rupiah = (n) => "Rp " + Number(n).toLocaleString("id-ID");
/** Escape teks agar aman dimasukkan ke innerHTML (nama mobil & penyewa diketik pengguna). */
const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const debounce = (fn, ms = 250) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

const state = {
  meta: { tipe: [], status: [], metode: [], hari_maks: 30 },
  katalog: [],
  cart: new Map(),                                 // plat -> mobil yang dipilih
  hari: 1,                                         // lama sewa pesanan saat ini
  tipeSewa: "", tipeArmada: "", metode: "Tunai",
  hanyaTersedia: false,
  sortArmada: { kolom: null, desc: false },
  sortRiwayat: { kolom: "waktu", desc: true },
  mobilDiubah: null,                               // plat yang sedang diedit (null = tambah)
};

/* ---------- ilustrasi mobil (SVG, tampak samping; bentuk kabin berbeda per tipe) ---------- */
const RODA = `<circle cx="19" cy="45" r="6" fill="#0F1C2B"/><circle cx="19" cy="45" r="2.400" fill="#B9CFE3"/><circle cx="46" cy="45" r="6" fill="#0F1C2B"/><circle cx="46" cy="45" r="2.400" fill="#B9CFE3"/>`;
const BADAN = `<rect x="6" y="32" width="52" height="13" rx="4" fill="#1A5F9E"/><rect x="53" y="35" width="4" height="3" rx="1.500" fill="#F7D56B"/>`;
const mobilSvg = (kabin, kaca) =>
  `<svg viewBox="0 0 64 64" aria-hidden="true"><ellipse cx="32" cy="51" rx="26" ry="3" fill="#B9CFE3"/>${kabin}${BADAN}${kaca}${RODA}</svg>`;
const ILUSTRASI = {
  "City Car": mobilSvg(`<path d="M20 33L25 22H39L46 33Z" fill="#1A5F9E"/>`,
    `<path d="M24 31L27.500 24.500H32.500V31ZM35 31V24.500H38.500L42 31Z" fill="#E8F0F7"/>`),
  MPV: mobilSvg(`<path d="M14 33L19 21H46L52 33Z" fill="#1A5F9E"/>`,
    `<path d="M18.500 31L22 23.500H30V31ZM32.500 31V23.500H44L47.500 31Z" fill="#E8F0F7"/>`),
  SUV: mobilSvg(`<path d="M14 31L19 17.500H47L53 31Z" fill="#1A5F9E"/>`,
    `<path d="M18.500 29L22 19.500H31V29ZM33.500 29V19.500H45L49 29Z" fill="#E8F0F7"/>`),
  Sedan: mobilSvg(`<path d="M21 33L28 22.500H40L47 33Z" fill="#1A5F9E"/>`,
    `<path d="M25.500 31L30 24.500H33.500V31ZM36 31V24.500H39L43 31Z" fill="#E8F0F7"/>`),
  Minibus: `<svg viewBox="0 0 64 64" aria-hidden="true"><ellipse cx="32" cy="51" rx="26" ry="3" fill="#B9CFE3"/><rect x="6" y="16" width="52" height="29" rx="7" fill="#1A5F9E"/><rect x="11" y="21" width="11" height="10" rx="2" fill="#E8F0F7"/><rect x="25" y="21" width="11" height="10" rx="2" fill="#E8F0F7"/><rect x="39" y="21" width="11" height="10" rx="2" fill="#E8F0F7"/><rect x="53" y="36" width="4" height="3" rx="1.500" fill="#F7D56B"/>${RODA}</svg>`,
};
const ilustrasi = (tipe) => ILUSTRASI[tipe] || ILUSTRASI.MPV;
const tile = (tipe, ukuran = "") => `<div class="tile ${ukuran === true ? "kecil" : ukuran}">${ilustrasi(tipe)}</div>`;
const tagStatus = (st) => `<span class="tag status-${esc(st.toLowerCase())}">${esc(st)}</span>`;
const ICON_HAPUS = `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12"/></svg>`;

/** Panggil API Python; lempar Error dengan pesan dari server bila gagal. */
async function api(jalur, { metode = "GET", body } = {}) {
  const res = await fetch(jalur, {
    method: metode,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  let data = {};
  try { data = await res.json(); } catch { /* respons bukan JSON */ }
  if (!res.ok) throw new Error(data.error || "Terjadi kesalahan");
  return data;
}

let timerToast;
function toast(pesan, galat = false) {
  const el = $("#toast");
  el.textContent = pesan;
  el.className = "tampil" + (galat ? " galat-toast" : "");
  clearTimeout(timerToast);
  timerToast = setTimeout(() => (el.className = ""), 3400);
}
/** Bungkus aksi async agar error tampil sebagai toast, bukan crash. */
const aman = (fn) => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message, true); } };
const qs = (obj) => new URLSearchParams(Object.entries(obj).filter(([, v]) => v !== "" && v != null)).toString();

function setBadgeArmada(n) {
  const b = $("#badge-armada");
  b.textContent = n;
  b.hidden = !n;
}

/** Gambar deretan chip (tombol pilihan). items: [{v, t}]; aktif: nilai terpilih. */
function gambarChips(el, items, aktif) {
  el.innerHTML = items.map(({ v, t }) =>
    `<button class="chip" data-v="${esc(v)}" aria-pressed="${v === aktif}">${esc(t)}</button>`).join("");
}

/* ---------- tabel yang bisa diurutkan ---------- */
/** kolom: [{k, t, fmt?, angka?}]; sort: {kolom, desc}; aksi: fungsi baris -> html tombol aksi */
function gambarTabel(el, kolom, baris, sort, { aksi, kelasBaris, kosong = "Tidak ada data" } = {}) {
  const th = kolom.map((c) => {
    const panah = sort && sort.kolom === c.k ? (sort.desc ? " ▼" : " ▲") : "";
    const aria = sort && sort.kolom === c.k ? `aria-sort="${sort.desc ? "descending" : "ascending"}"` : "";
    return `<th ${sort ? `data-k="${c.k}" tabindex="0"` : ""} ${aria} class="${c.angka ? "angka" : ""}">${esc(c.t)}${panah}</th>`;
  }).join("") + (aksi ? "<th></th>" : "");
  const tr = baris.map((r, i) => {
    const td = kolom.map((c) => `<td class="${c.angka ? "angka" : ""}">${c.fmt ? c.fmt(r[c.k], r) : esc(r[c.k])}</td>`).join("");
    return `<tr data-i="${i}" class="${kelasBaris ? kelasBaris(r) : ""}">${td}${aksi ? `<td class="angka">${aksi(r)}</td>` : ""}</tr>`;
  }).join("");
  el.innerHTML = `<thead><tr>${th}</tr></thead><tbody>${tr || `<tr><td class="kosong-tabel" colspan="${kolom.length + 1}">${kosong}</td></tr>`}</tbody>`;
}
function ubahUrut(sort, kolom) {
  sort.desc = sort.kolom === kolom ? !sort.desc : false;
  sort.kolom = kolom;
}

/* ---------- sidebar: mode lebar / ikon saja ---------- */
function aturSidebar(mini, simpan = true) {
  $("#shell").dataset.mini = mini ? "1" : "0";
  const b = $("#btn-sidebar");
  b.setAttribute("aria-expanded", String(!mini));
  b.setAttribute("aria-label", mini ? "Lebarkan menu" : "Ciutkan menu");
  if (simpan) { try { localStorage.setItem("sidebarMini", mini ? "1" : "0"); } catch { /* storage dimatikan */ } }
}

/* ---------- navigasi ---------- */
const muat = { sewa: aman(muatKatalog), armada: aman(muatArmada), riwayat: aman(muatRiwayat), laporan: aman(muatLaporan) };
function tampil(nama) {
  $$("#menu button").forEach((b) => {
    const aktif = b.dataset.view === nama;
    b.classList.toggle("aktif", aktif);
    aktif ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current");
  });
  $$(".view").forEach((v) => v.classList.toggle("aktif", v.id === "view-" + nama));
  $("#shell").dataset.view = nama;
  muat[nama]();
}

/* ---------- SEWA ---------- */
async function muatKatalog() {
  const d = await api("/api/mobil?" + qs({
    kata: $("#k-cari").value, tipe: state.tipeSewa, tersedia: state.hanyaTersedia ? "1" : "" }));
  state.katalog = d.mobil;
  setBadgeArmada(d.tidak_tersedia);
  $("#k-jumlah").textContent = `${d.mobil.length} mobil`;
  $("#k-katalog").innerHTML = d.mobil.map((m) => {
    const ok = m.status === "Tersedia";
    const dipilih = state.cart.has(m.plat);
    return `<article class="produk-kartu ${ok ? "" : "habis"} ${dipilih ? "dipilih" : ""}" data-plat="${esc(m.plat)}">
      <div class="tile besar">${ilustrasi(m.tipe)}<span class="kat-tag">${esc(m.tipe)}</span>${ok ? "" : `<span class="tag pojok">${esc(m.status)}</span>`}</div>
      <h3>${esc(m.nama)}</h3>
      <div class="info"><span class="harga">${rupiah(m.tarif)}<small> /hari</small></span><span class="plat">${esc(m.plat)}</span></div>
      <div class="aksi-kartu">
        <button class="btn tambah" data-aksi="pilih" ${ok ? "" : "disabled"}>${dipilih ? "Batalkan pilihan" : "Pilih mobil"}</button>
      </div></article>`;
  }).join("") || `<p class="kosong">Mobil tidak ditemukan</p>`;
}
function pilihMobil(plat) {
  if (state.cart.has(plat)) state.cart.delete(plat);
  else {
    const m = state.katalog.find((x) => x.plat === plat);
    if (!m) return;
    if (m.status !== "Tersedia") return toast(`${m.nama} tidak tersedia`, true);
    state.cart.set(plat, m);
  }
  gambarCart();
  muatKatalog();
}
function aturHari(delta) {
  state.hari = Math.min(state.meta.hari_maks, Math.max(1, state.hari + delta));
  gambarCart();
}
function gambarCart() {
  const items = [...state.cart.values()];
  $("#c-items").innerHTML = items.map((m) => `
    <div class="cart-row">
      ${tile(m.tipe, true)}
      <div>
        <div class="nama">${esc(m.nama)} <span class="plat">${esc(m.plat)}</span></div>
        <div class="sub">${rupiah(m.tarif)} × ${state.hari} hari = ${rupiah(m.tarif * state.hari)}</div>
      </div>
      <button class="ikon-btn" data-aksi="hapus" data-plat="${esc(m.plat)}" aria-label="Hapus ${esc(m.nama)}">${ICON_HAPUS}</button>
    </div>`).join("") || `<div class="cart-kosong"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3.500 16v-3c0-.8.5-1.400 1.300-1.600L7 11l1.800-3.200h6.400L17 11l2.200.4c.8.200 1.300.8 1.300 1.600v3z"/><circle cx="8" cy="17" r="1.800"/><circle cx="16" cy="17" r="1.800"/></svg>Belum ada mobil dipilih.<br>Pilih mobil di sebelah kiri.</div>`;
  $("#c-hari").textContent = state.hari;
  $("#c-nomor").textContent = items.length ? `${items.length} mobil · ${state.hari} hari` : "Pesanan baru";
  hitungTotal();
}
function hitungTotal() {
  const perHari = [...state.cart.values()].reduce((a, m) => a + m.tarif, 0);
  const sub = perHari * state.hari;
  const persen = Math.min(100, Math.max(0, parseInt($("#c-diskon").value, 10) || 0));
  const diskon = Math.floor(sub * persen / 100);   // sama dengan perhitungan di Python (sub * persen // 100)
  const total = sub - diskon;
  const tunai = state.metode === "Tunai";
  $("#c-lbl-sub").textContent = `Sewa (${state.cart.size} mobil × ${state.hari} hari)`;
  $("#c-sub").textContent = rupiah(sub);
  $("#c-dis").textContent = "-" + rupiah(diskon);
  $("#c-tot").textContent = rupiah(total);
  $("#c-uang-wrap").style.display = $("#c-kem-wrap").style.display = tunai ? "" : "none";
  $("#c-kem").textContent = rupiah(Math.max(0, (parseInt($("#c-uang").value, 10) || 0) - total));
}
async function prosesSewa() {
  if (!state.cart.size) return toast("Pilih minimal satu mobil", true);
  const d = await api("/api/sewa", { metode: "POST", body: {
    plat: [...state.cart.keys()],
    hari: state.hari,
    pelanggan: $("#c-nama").value,
    metode: state.metode,
    diskon: parseInt($("#c-diskon").value, 10) || 0,
    uang: parseInt($("#c-uang").value, 10) || 0,
  } });
  state.cart.clear();
  state.hari = 1;
  $("#c-uang").value = ""; $("#c-diskon").value = 0; $("#c-nama").value = "";
  gambarCart();
  await muatKatalog();
  tampilkanNota(d.nota);
}
function tampilkanNota(teks) {
  $("#nota-isi").textContent = teks;
  $("#dlg-nota").showModal();
}

/* ---------- ARMADA ---------- */
const KOLOM_ARMADA = [
  { k: "plat", t: "Plat", fmt: (v) => `<span class="plat">${esc(v)}</span>` },
  { k: "nama", t: "Mobil", fmt: (v, r) => `<span style="display:flex;align-items:center;gap:10px">${tile(r.tipe, true)}${esc(v)}</span>` },
  { k: "tipe", t: "Tipe" },
  { k: "tarif", t: "Tarif/hari", fmt: rupiah, angka: true }, { k: "biaya", t: "Biaya ops/hari", fmt: rupiah, angka: true },
  { k: "status", t: "Status", fmt: (v) => tagStatus(v) },
];
let daftarArmada = [];
async function muatArmada() {
  const s = state.sortArmada;
  const d = await api("/api/mobil?" + qs({
    kata: $("#p-cari").value, tipe: state.tipeArmada, urut: s.kolom, arah: s.desc ? "desc" : "asc" }));
  daftarArmada = d.mobil;
  setBadgeArmada(d.tidak_tersedia);
  gambarTabel($("#t-armada"), KOLOM_ARMADA, d.mobil, s, {
    kelasBaris: (r) => (r.status !== "Tersedia" ? "menipis" : ""),
    aksi: (r) => `<button class="btn kecil-btn" data-aksi="ubah" data-plat="${esc(r.plat)}">Ubah</button>
                  <button class="btn kecil-btn bahaya" data-aksi="hapus" data-plat="${esc(r.plat)}">Hapus</button>`,
  });
  $("#p-info").textContent = `${d.mobil.length} dari ${d.total} mobil ditampilkan · ${d.tidak_tersedia} sedang disewa/servis (baris biru muda)`;
}
function bukaFormMobil(mobil) {
  const f = $("#f-mobil");
  state.mobilDiubah = mobil ? mobil.plat : null;
  $("#f-judul").textContent = mobil ? "Ubah mobil" : "Tambah mobil";
  f.reset();
  // Status "Disewa" hanya diatur lewat transaksi sewa, jadi tidak bisa dipilih manual
  const opsiStatus = mobil && mobil.status === "Disewa" ? ["Disewa"] : ["Tersedia", "Servis"];
  f.status.innerHTML = opsiStatus.map((x) => `<option>${esc(x)}</option>`).join("");
  f.tipe.value = mobil ? mobil.tipe : state.meta.tipe[0];
  if (mobil) {
    for (const k of ["plat", "nama", "tarif", "biaya"]) f[k].value = mobil[k];
    f.status.value = mobil.status;
  }
  $("#f-galat").textContent = "";
  $("#dlg-mobil").showModal();
}
async function simpanMobil(e) {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(e.target).entries());
  try {
    await api(state.mobilDiubah ? "/api/mobil/" + encodeURIComponent(state.mobilDiubah) : "/api/mobil",
      { metode: state.mobilDiubah ? "PUT" : "POST", body });
  } catch (err) { $("#f-galat").textContent = err.message; return; }
  $("#dlg-mobil").close();
  toast("Data mobil tersimpan");
  muatArmada();
}
async function hapusMobil(plat) {
  const m = daftarArmada.find((x) => x.plat === plat);
  if (!confirm(`Hapus ${m ? m.nama + " (" + plat + ")" : plat}?`)) return;
  await api("/api/mobil/" + encodeURIComponent(plat), { metode: "DELETE" });
  toast("Mobil dihapus");
  muatArmada();
}

/* ---------- RIWAYAT ---------- */
const KOLOM_RIWAYAT = [
  { k: "id", t: "ID" }, { k: "waktu", t: "Mulai" }, { k: "pelanggan", t: "Penyewa" }, { k: "mobil", t: "Mobil" },
  { k: "hari", t: "Hari", angka: true }, { k: "total", t: "Total", fmt: rupiah, angka: true },
  { k: "status", t: "Status", fmt: (v) => tagStatus(v) },
];
let daftarRiwayat = [];
async function muatRiwayat() {
  const s = state.sortRiwayat;
  const d = await api("/api/sewa?" + qs({ kata: $("#r-cari").value, urut: s.kolom, arah: s.desc ? "desc" : "asc" }));
  daftarRiwayat = d.sewa;
  gambarTabel($("#t-riwayat"), KOLOM_RIWAYAT, d.sewa, s, {
    kosong: "Belum ada transaksi sewa",
    aksi: (r) => (r.status === "Berjalan"
      ? `<button class="btn kecil-btn" data-aksi="kembali" data-id="${esc(r.id)}">Kembalikan</button>` : ""),
  });
}
async function kembalikanMobil(id) {
  if (!confirm(`Tandai ${id} sudah dikembalikan?`)) return;
  await api("/api/kembali/" + encodeURIComponent(id), { metode: "POST" });
  toast("Mobil sudah dikembalikan");
  muatRiwayat();
}

/* ---------- LAPORAN ---------- */
/** Grafik batang pendapatan (SVG) dari rekap harian; maksimal 7 hari terakhir. */
function gambarGrafik(harian) {
  const data = harian.slice(0, 7).reverse();
  if (!data.length) return `<div class="kosong-tabel">Belum ada transaksi sewa</div>`;
  const maks = Math.max(...data.map((d) => d.pendapatan), 1);
  const lebar = 700, tinggi = 200, dasar = 170, gap = lebar / data.length, bar = Math.min(56, gap * 0.55);
  const batang = data.map((d, i) => {
    const h = Math.max(4, (d.pendapatan / maks) * 140), x = i * gap + (gap - bar) / 2;
    return `<g><title>${esc(d.tanggal)}: ${rupiah(d.pendapatan)}</title>
      <rect x="${x}" y="${dasar - h}" width="${bar}" height="${h}" rx="9" fill="${i === data.length - 1 ? "#1A5F9E" : "#8FB7DA"}"/>
      <text x="${x + bar / 2}" y="${dasar - h - 8}" text-anchor="middle" font-size="12" font-weight="700" fill="#0F1C2B">${rupiah(d.pendapatan).replace("Rp ", "")}</text>
      <text x="${x + bar / 2}" y="${dasar + 20}" text-anchor="middle" font-size="12" fill="#52667A">${esc(d.tanggal.slice(5))}</text></g>`;
  }).join("");
  return `<svg viewBox="0 0 ${lebar} ${tinggi}" role="img" aria-label="Grafik pendapatan harian"><line x1="0" y1="${dasar}" x2="${lebar}" y2="${dasar}" stroke="#D5E2EE"/>${batang}</svg>`;
}
async function muatLaporan() {
  const d = await api("/api/laporan");
  const t = d.total, a = d.armada;
  setBadgeArmada(d.tidak_tersedia);
  const kpi = [["k1", "Transaksi sewa", t.jumlah], ["k2", "Pendapatan", rupiah(t.pendapatan)],
               ["k2", "Biaya operasional", rupiah(t.biaya)], ["k3", "Laba kotor", rupiah(t.laba)],
               ["k4", "Sedang disewa", `${t.berjalan} sewa`], ["k1", "Armada tersedia", `${a.tersedia} dari ${a.total}`]];
  $("#l-kartu").innerHTML = kpi.map(([c, j, v]) => `<div class="kartu ${c}"><small>${j}</small><strong>${v}</strong></div>`).join("");
  $("#l-grafik").innerHTML = gambarGrafik(d.harian);
  gambarTabel($("#t-laporan"), [
    { k: "tanggal", t: "Tanggal" }, { k: "jumlah", t: "Sewa", angka: true },
    { k: "pendapatan", t: "Pendapatan", fmt: rupiah, angka: true }, { k: "biaya", t: "Biaya ops", fmt: rupiah, angka: true },
    { k: "laba", t: "Laba", fmt: rupiah, angka: true }], d.harian, null, { kosong: "Belum ada transaksi sewa" });
}

/* ---------- inisialisasi & event ---------- */
function pasangChips(elId, items, simpan, muatFn) {
  $(elId).addEventListener("click", (e) => {
    const b = e.target.closest("button[data-v]"); if (!b) return;
    simpan(b.dataset.v);
    gambarChips($(elId), items, b.dataset.v);
    muatFn();
  });
}
async function init() {
  state.meta = await api("/api/meta");
  const itemTipe = [{ v: "", t: "Semua" }, ...state.meta.tipe.map((k) => ({ v: k, t: k }))];
  gambarChips($("#k-chips"), itemTipe, state.tipeSewa);
  gambarChips($("#p-chips"), itemTipe, state.tipeArmada);
  gambarChips($("#c-metode"), state.meta.metode.map((m) => ({ v: m, t: m })), state.metode);
  $("#f-mobil").tipe.innerHTML = state.meta.tipe.map((x) => `<option>${esc(x)}</option>`).join("");
  $("#s-tanggal").textContent = new Date().toLocaleDateString("id-ID", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

  let tersimpan = null;
  try { tersimpan = localStorage.getItem("sidebarMini"); } catch { /* abaikan */ }
  aturSidebar(tersimpan === null ? window.innerWidth < 1280 : tersimpan === "1", false);
  $("#btn-sidebar").addEventListener("click", () => aturSidebar($("#shell").dataset.mini !== "1"));
  $("#nota-cetak").addEventListener("click", () => window.print());
  $("#menu").addEventListener("click", (e) => { const b = e.target.closest("button[data-view]"); if (b) tampil(b.dataset.view); });

  // sewa
  $("#k-cari").addEventListener("input", debounce(muat.sewa));
  pasangChips("#k-chips", itemTipe, (v) => (state.tipeSewa = v), muat.sewa);
  $("#k-tersedia").addEventListener("click", (e) => {
    state.hanyaTersedia = !state.hanyaTersedia;
    e.currentTarget.setAttribute("aria-pressed", state.hanyaTersedia);
    muat.sewa();
  });
  $("#k-katalog").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-aksi]"), kartu = e.target.closest("[data-plat]");
    if (b && kartu) pilihMobil(kartu.dataset.plat);
  });
  $("#c-items").addEventListener("click", (e) => {
    const b = e.target.closest("[data-aksi='hapus']"); if (!b) return;
    state.cart.delete(b.dataset.plat);
    gambarCart();
    muat.sewa();
  });
  $("#c-hari-kurang").addEventListener("click", () => aturHari(-1));
  $("#c-hari-tambah").addEventListener("click", () => aturHari(1));
  ["#c-diskon", "#c-uang"].forEach((s) => $(s).addEventListener("input", hitungTotal));
  $("#c-metode").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-v]"); if (!b) return;
    state.metode = b.dataset.v;
    gambarChips($("#c-metode"), state.meta.metode.map((m) => ({ v: m, t: m })), state.metode);
    hitungTotal();
  });
  $("#c-bayar").addEventListener("click", aman(prosesSewa));
  $("#c-kosong").addEventListener("click", () => { state.cart.clear(); gambarCart(); muat.sewa(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "F9" && $("#view-sewa").classList.contains("aktif")) { e.preventDefault(); aman(prosesSewa)(); }
  });

  // armada
  $("#p-cari").addEventListener("input", debounce(muat.armada));
  pasangChips("#p-chips", itemTipe, (v) => (state.tipeArmada = v), muat.armada);
  $("#p-tambah").addEventListener("click", () => bukaFormMobil(null));
  const klikTabelArmada = aman(async (e) => {
    const th = e.target.closest("th[data-k]");
    if (th) { ubahUrut(state.sortArmada, th.dataset.k); return muatArmada(); }
    const b = e.target.closest("button[data-aksi]"); if (!b) return;
    if (b.dataset.aksi === "ubah") bukaFormMobil(daftarArmada.find((m) => m.plat === b.dataset.plat));
    else await hapusMobil(b.dataset.plat);
  });
  $("#t-armada").addEventListener("click", klikTabelArmada);
  $("#t-armada").addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches("th[data-k]")) klikTabelArmada(e); });
  $("#f-mobil").addEventListener("submit", simpanMobil);
  $("#f-batal").addEventListener("click", () => $("#dlg-mobil").close());

  // riwayat
  $("#r-cari").addEventListener("input", debounce(muat.riwayat));
  const klikTabelRiwayat = aman(async (e) => {
    const th = e.target.closest("th[data-k]");
    if (th) { ubahUrut(state.sortRiwayat, th.dataset.k); return muatRiwayat(); }
    const b = e.target.closest("button[data-aksi='kembali']");
    if (b) return kembalikanMobil(b.dataset.id);
    const tr = e.target.closest("tbody tr[data-i]"); if (!tr) return;
    const d = await api("/api/nota/" + encodeURIComponent(daftarRiwayat[tr.dataset.i].id));
    tampilkanNota(d.nota);
  });
  $("#t-riwayat").addEventListener("click", klikTabelRiwayat);
  $("#t-riwayat").addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches("th[data-k]")) klikTabelRiwayat(e); });
  $("#nota-tutup").addEventListener("click", () => $("#dlg-nota").close());

  if (state.meta.peringatan.length) toast("Peringatan data: " + state.meta.peringatan.join("; "), true);
  gambarCart();
  tampil("sewa");
}
init().catch((e) => toast("Gagal memuat aplikasi: " + e.message, true));
