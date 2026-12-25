/* RescueBite AI - JavaScript front (toutes les données viennent de l'API Flask/Redis) */
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = n => Number(n).toFixed(2) + ' DT';
const fmtDate = e => new Date(e * 1000).toLocaleString('fr-FR', {day:'2-digit', month:'2-digit', hour:'2-digit', minute:'2-digit'});
const left = s => s <= 0 ? 'expiré' : s < 3600 ? Math.ceil(s / 60) + ' min' : (s / 3600).toFixed(1).replace('.0', '') + ' h';
const STATUS = {available:['Disponible','success'], sold_out:['Épuisé','secondary'], expired:['Expiré','danger'],
  picked_up:['Récupéré','success'], cancelled:['Annulée','secondary'], pending:['En attente','warning']};
const RES_STATUS = {reserved:['À récupérer','warning'], picked_up:['Récupérée','success'], cancelled:['Annulée','secondary']};
const badge = (map, k) => { const [t, c] = map[k] || [k, 'light']; return `<span class="badge text-bg-${c}">${t}</span>`; };

async function api(path, opts = {}) {
  const o = {method: opts.method || 'GET', headers: {}};
  if (opts.body !== undefined) { o.body = JSON.stringify(opts.body); o.headers['Content-Type'] = 'application/json'; }
  const r = await fetch('/api' + path, o); let d = {};
  try { d = await r.json(); } catch (e) {}
  if (!r.ok) throw new Error(d.error || 'Erreur serveur (' + r.status + ')');
  return d;
}
function toast(msg, type = 'success') {
  const el = document.createElement('div');
  el.className = `alert alert-${type} shadow-sm py-2 small`; el.innerHTML = msg;
  $('#toasts').appendChild(el); setTimeout(() => el.remove(), 5000);
}
const fail = e => toast(esc(e.message), 'danger');
const loading = el => el.innerHTML = '<div class="spinner-wrap"><div class="spinner-border text-success"></div></div>';
/* ---- Position : géolocalisation navigateur, sinon ville ---- */
const getPos = () => { try { return JSON.parse(localStorage.getItem('rb_pos')); } catch (e) { return null; } };
const setPos = p => p ? localStorage.setItem('rb_pos', JSON.stringify(p)) : localStorage.removeItem('rb_pos');
function askLocation(cb) {
  if (!navigator.geolocation) return toast('Géolocalisation indisponible : choisissez une ville.', 'warning');
  navigator.geolocation.getCurrentPosition(p => { setPos({lat: p.coords.latitude, lon: p.coords.longitude, label: 'Votre position'}); cb && cb(); },
    () => toast('Position refusée ou indisponible : utilisez le filtre « Ville / zone ».', 'warning'), {timeout: 8000});
}
function locLabel() { const p = getPos(), el = $('#loc-label'); if (el) el.textContent = p ? '📍 ' + p.label : 'Position non définie'; }
const posQS = () => { const p = getPos(); return p ? `lat=${p.lat}&lon=${p.lon}` : ''; };

/* ---- Cartes produit ---- */
function productCard(p) {
  const action = !window.ME ? '<a class="btn btn-sm btn-rb" href="/login">Se connecter pour réserver</a>'
    : window.ME.role !== 'client' ? '' : `<div class="d-flex gap-2"><input type="number" class="form-control form-control-sm" style="max-width:80px" min="1" max="${p.stock}" value="1"><button class="btn btn-sm btn-rb res" data-id="${p.id}">Réserver</button></div>`;
  return `<div class="col-md-6"><div class="card pcard h-100"><div class="card-body"><span class="chip">${esc(p.category)}</span>
    <h5 class="mt-2 mb-1">${esc(p.name)}</h5><div class="small text-muted">${esc(p.shop_name)}${p.distance_km != null ? ' · ' + p.distance_km + ' km' : ''}</div>
    <p class="small mb-1">${esc(p.description)}</p><span class="price-new">${money(p.price_offer)}</span> <span class="price-old">${money(p.price_initial)}</span>
    <div class="small my-2">${p.stock} dispo. · reste ${left(p.seconds_left)}</div>${action}</div></div></div>`;
}
const empty = m => `<div class="col-12"><div class="text-center text-muted py-4">${m}</div></div>`;

/* ================= Pages ================= */
const pages = {};

pages.auth = () => {
  const roleBox = () => { const m = $('#r-m').checked; $('#box-merchant').classList.toggle('d-none', !m); $('#box-client').classList.toggle('d-none', m); };
  $$('[name=role]').forEach(r => r.onchange = roleBox);
  $('#geo-me').onclick = () => navigator.geolocation ? navigator.geolocation.getCurrentPosition(p => { $('[name=lat]').value = p.coords.latitude.toFixed(5); $('[name=lon]').value = p.coords.longitude.toFixed(5); }, () => toast('Position indisponible', 'warning')) : 0;
  $('#f-login').onsubmit = async e => { e.preventDefault(); try { await api('/login', {method: 'POST', body: Object.fromEntries(new FormData(e.target))}); location.href = '/home'; } catch (x) { fail(x); } };
  $('#f-reg').onsubmit = async e => { e.preventDefault(); try { await api('/register', {method: 'POST', body: Object.fromEntries(new FormData(e.target))}); location.href = '/home'; } catch (x) { fail(x); } };
};

pages.explore = () => {
  const f = $('#f-filter'); locLabel();
  f.radius.oninput = () => $('#rad-v').textContent = f.radius.value;
  $('#loc-btn').onclick = () => askLocation(() => { locLabel(); load(); });
  $('#loc-clear').onclick = () => { setPos(null); locLabel(); load(); };
  let map, layer;
  if (typeof L !== 'undefined') {
    map = L.map('map').setView([36.0, 10.0], 6);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 18, attribution: '© OpenStreetMap'}).addTo(map);
    layer = L.layerGroup().addTo(map);
  }
  async function load() {
    const q = new URLSearchParams(new FormData(f)); [...q.keys()].forEach(k => !q.get(k) && q.delete(k));
    const p = getPos(); if (p) { q.set('lat', p.lat); q.set('lon', p.lon); }
    loading($('#results'));
    try {
      const d = await api('/products?' + q);
      $('#count').textContent = d.count + ' produit(s) disponible(s)';
      $('#results').innerHTML = d.products.length ? d.products.map(x => productCard(x)).join('') : empty('Aucun produit ne correspond. Élargissez le rayon ou changez de ville.');
      if (map) {
        layer.clearLayers(); const shops = {};
        d.products.forEach(x => (shops[x.merchant_id] = shops[x.merchant_id] || {...x, n: 0}).n++);
        const pts = Object.values(shops).map(s => { L.circleMarker([s.lat, s.lon], {radius: 9, color: '#14532d', fillColor: '#16a34a', fillOpacity: .85}).addTo(layer).bindPopup(`<b>${esc(s.shop_name)}</b><br>${s.n} produit(s)`); return [s.lat, s.lon]; });
        if (p) { L.circleMarker([p.lat, p.lon], {radius: 7, color: '#1d4ed8', fillColor: '#3b82f6', fillOpacity: 1}).addTo(layer).bindPopup('Vous'); pts.push([p.lat, p.lon]); }
        if (pts.length) map.fitBounds(pts, {maxZoom: 13, padding: [30, 30]});
      }
    } catch (e) { fail(e); $('#results').innerHTML = ''; }
  }
  $('#results').onclick = async e => {
    const b = e.target.closest('.res'); if (!b) return; b.disabled = true;
    try { await api('/reserve', {method: 'POST', body: {product_id: b.dataset.id, qty: b.previousElementSibling.value}}); toast('Réservation confirmée.'); } catch (x) { fail(x); }
    load();
  };
  f.onsubmit = e => { e.preventDefault(); const c = f.city.value; if (c && window.CITIES[c]) setPos(null); load(); };
  load();
};

pages.merchant = () => {
  async function load() {
    try {
      const [pr, rs] = await Promise.all([api('/my/products'), api('/reservations')]);
      const P = pr.products, R = rs.reservations;
      $('#my-products').innerHTML = P.length ? P.map(p => `<tr><td>${esc(p.name)}</td>
        <td><div class="input-group input-group-sm" style="width:120px"><input class="form-control stock-in" type="number" min="0" value="${p.stock}" data-id="${p.id}"><button class="btn btn-outline-rb stock-save" data-id="${p.id}" title="Mettre à jour le stock"><i class="bi bi-check2"></i></button></div></td>
        <td>${money(p.price_offer)} <span class="price-old">${money(p.price_initial)}</span></td><td>${fmtDate(p.expires_at)}</td><td>${badge(STATUS, p.status)}</td>
        <td class="text-end"><a class="btn btn-sm btn-outline-secondary" href="/merchant/add?id=${p.id}"><i class="bi bi-pencil"></i></a> <button class="btn btn-sm btn-outline-danger del" data-id="${p.id}"><i class="bi bi-trash"></i></button></td></tr>`).join('') : '<tr><td colspan="6" class="text-center text-muted py-4">Aucune publication. Publiez votre premier surplus !</td></tr>';
      $('#my-res').innerHTML = R.length ? R.map(r => `<tr><td>#${r.id}</td><td>${esc(r.client_name)}</td><td>${esc(r.product_name)}</td><td>${r.qty}</td><td>${badge(RES_STATUS, r.status)}</td><td class="text-end">${r.status === 'reserved' ? `<button class="btn btn-sm btn-rb conf" data-id="${r.id}"><i class="bi bi-check2-circle"></i> Remis</button>` : ''}</td></tr>`).join('') : '<tr><td colspan="6" class="text-center text-muted py-4">Aucune réservation.</td></tr>';
    } catch (e) { fail(e); }
  }
  document.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) return; const id = b.dataset.id;
    try {
      if (b.classList.contains('stock-save')) { await api('/products/' + id, {method: 'PUT', body: {stock: $(`.stock-in[data-id="${id}"]`).value}}); toast('Stock mis à jour.'); load(); }
      else if (b.classList.contains('del') && confirm('Supprimer cette publication ?')) { await api('/products/' + id, {method: 'DELETE'}); toast('Publication supprimée.'); load(); }
      else if (b.classList.contains('conf')) { await api(`/reservations/${id}/confirm`, {method: 'POST'}); toast('Remise confirmée.'); load(); }
    } catch (x) { fail(x); }
  });
  load();
};

pages.add = async () => {
  const f = $('#f-product'), id = new URLSearchParams(location.search).get('id');
  const toLocal = e => { const d = new Date(e * 1000); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
  if (id) {
    $('#add-title').textContent = 'Modifier la publication'; $('#btn-save').textContent = 'Enregistrer';
    try { const {product: p} = await api('/products/' + id); ['name', 'category', 'description', 'stock', 'price_initial', 'price_offer'].forEach(k => f[k].value = p[k] ?? ''); f.expires_local.value = toLocal(p.expires_at); } catch (e) { fail(e); }
  } else f.expires_local.value = toLocal(Math.floor(Date.now() / 1000) + 4 * 3600);
  f.onsubmit = async e => {
    e.preventDefault(); const d = Object.fromEntries(new FormData(f));
    d.expires_at = Math.floor(new Date(d.expires_local).getTime() / 1000); delete d.expires_local;
    try { id ? await api('/products/' + id, {method: 'PUT', body: d}) : await api('/products', {method: 'POST', body: d}); toast('Enregistré.'); setTimeout(() => location.href = '/merchant', 600); } catch (x) { fail(x); }
  };
};

pages.reservations = () => {
  const merchant = window.ME.role === 'merchant';
  async function load() {
    try {
      const {reservations: R} = await api('/reservations');
      $('#res-body').innerHTML = R.length ? R.map(r => `<tr><td>#${r.id}</td><td>${esc(r.product_name)}</td><td>${esc(merchant ? r.client_name : r.shop_name)}</td><td>${r.qty}</td><td>${money(r.total)}</td><td>${fmtDate(r.created_at)}</td><td>${badge(RES_STATUS, r.status)}</td>
        <td class="text-end">${r.status === 'reserved' ? `${merchant ? `<button class="btn btn-sm btn-rb act" data-a="confirm" data-id="${r.id}">Remis</button> ` : ''}<button class="btn btn-sm btn-outline-danger act" data-a="cancel" data-id="${r.id}">Annuler</button>` : ''}</td></tr>`).join('') : '<tr><td colspan="8" class="text-center text-muted py-4">Aucune réservation pour le moment. <a href="/explore">Explorer les surplus</a></td></tr>';
    } catch (e) { fail(e); }
  }
  document.addEventListener('click', async e => {
    const b = e.target.closest('.act'); if (!b) return;
    try { await api(`/reservations/${b.dataset.id}/${b.dataset.a}`, {method: 'POST'}); toast(b.dataset.a === 'cancel' ? 'Réservation annulée, stock restitué.' : 'Remise confirmée.'); load(); } catch (x) { fail(x); }
  });
  load();
};

document.addEventListener('DOMContentLoaded', () => {
  if (window.ME) $('#logout').onclick = async () => { await api('/logout', {method: 'POST'}); location.href = '/'; };
  const link = $$('.navbar .nav-link').find(a => a.getAttribute('href') === location.pathname); link && link.classList.add('active');
  const fn = pages[document.body.dataset.page]; fn && fn();
});
