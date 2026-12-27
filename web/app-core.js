/* ParcelWay web app, part 1: helpers, public tracking gate and the three app shells. */
(function () {
  'use strict';
  var h = K.h;
  var PW = window.PW = {C: {}, H: {}, D: {}};
  var I = K.registerIcon;
  I('grid', 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z');
  I('swap', 'M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7');
  I('alert', 'M12 3l10 18H2zM12 10v5M12 18h.01');
  I('bell', 'M6 17V11a6 6 0 0112 0v6l2 2H4zM10 21h4');
  I('clock', 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l3 2');
  I('cog', 'M12 15a3 3 0 100-6 3 3 0 000 6zM19 12l2-1-2-4-2 1a7 7 0 00-2-1l-.5-2h-4L10 7a7 7 0 00-2 1L6 7 4 11l2 1a7 7 0 000 2l-2 1 2 4 2-1a7 7 0 002 1l.5 2h4l.5-2a7 7 0 002-1l2 1 2-4-2-1a7 7 0 000-2z');
  I('chat', 'M4 5h16v11H9l-5 4zM8 9h8M8 12h5');
  I('box', 'M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10');
  I('truck', 'M2 6h11v10H2zM13 9h5l3 3v4h-8zM6 19a2 2 0 100-4 2 2 0 000 4zM17 19a2 2 0 100-4 2 2 0 000 4z');
  I('pin', 'M12 21s7-6 7-11a7 7 0 10-14 0c0 5 7 11 7 11zM12 12a2 2 0 100-4 2 2 0 000 4z');
  I('scan', 'M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M4 12h16');
  I('route', 'M6 19a2 2 0 100-4 2 2 0 000 4zM18 9a2 2 0 100-4 2 2 0 000 4zM8 17h6a3 3 0 000-6h-4a3 3 0 010-6h6');
  I('cash', 'M3 6h18v12H3zM12 15a3 3 0 100-6 3 3 0 000 6z');
  I('shield', 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z');
  I('check', 'M5 12l5 5 9-10');
  I('x', 'M6 6l12 12M18 6L6 18');
  I('phone', 'M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z');
  I('mail', 'M3 6h18v12H3zM3 7l9 6 9-6');
  I('print', 'M7 9V3h10v6M7 17H4v-7h16v7h-3M7 14h10v7H7z');

  PW.user = function () { return parseInt(localStorage.getItem('pw_u') || '0', 10) || 0; };
  function qs(o) { return Object.keys(o).filter(function (k) { return o[k] !== '' && o[k] !== null && o[k] !== undefined && o[k] !== false; }).map(function (k) { return k + '=' + encodeURIComponent(o[k] === true ? 1 : o[k]); }).join('&'); }
  PW.get = function (path, params) { return K.api(path + '?' + qs(Object.assign({u: PW.user()}, params || {}))); };
  PW.post = function (path, body) { return K.api(path + '?' + qs({u: PW.user()}), body || {}); };
  PW.T = function (t) { return window.I18N && I18N.t ? I18N.t(t) : t; };
  PW.arg = function (i) { return decodeURIComponent((location.hash || '').replace(/^#\/?/, '').split('/')[i === undefined ? 2 : i] || ''); };
  PW.go = function (path) { location.hash = '#/' + path; };
  PW.done = function (msg) { if (msg) K.toast(msg); K.refresh(); };
  PW.me = null;
  function dd(s) { return new Date(String(s).length === 10 ? s + 'T00:00:00' : String(s).replace(' ', 'T').slice(0, 16)); }
  PW.stamp = function (s) { if (!s) return '-'; try { return dd(s).toLocaleString(K.locale(), {day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit'}); } catch (e) { return s; } };
  PW.day = function (s) { if (!s) return '-'; try { return dd(s).toLocaleDateString(K.locale(), {day: 'numeric', month: 'short', year: 'numeric'}); } catch (e) { return s; } };
  PW.time = function (s) { if (!s) return '-'; try { return dd(s).toLocaleTimeString(K.locale(), {hour: 'numeric', minute: '2-digit'}); } catch (e) { return s; } };
  PW.ago = function (s) {
    var m = Math.round((Date.now() - dd(s).getTime()) / 60000);
    if (isNaN(m)) return '';
    if (m < 1) return PW.T('just now');
    if (m < 60) return m + PW.T('m ago');
    if (m < 1440) return Math.round(m / 60) + PW.T('h ago');
    return Math.round(m / 1440) + PW.T('d ago');
  };
  PW.n = function (v, d) { return K.num(v === null || v === undefined ? 0 : v, {maximumFractionDigits: d === undefined ? 0 : d}); };
  PW.$ = function (v) { try { return new Intl.NumberFormat(K.locale(), {style: 'currency', currency: 'EGP'}).format(v || 0); } catch (e) { return 'EGP ' + (v || 0).toFixed(2); } };
  PW.title = function (t, sub, right) { return h('div', {class: 'page-title'}, h('div', null, h('h2', null, t), sub ? h('p', null, sub) : null), right || null); };
  PW.kpi = function (label, value, note, color, cls) { return h('div', {class: 'kpi', style: {'--kc': color || 'var(--accent)'}}, h('small', null, label), h('b', null, value), note ? h('em', {class: cls || ''}, note) : null); };
  PW.empty = function (icon, title, text) { return h('div', {style: {textAlign: 'center', padding: '30px 16px'}}, h('div', {style: {color: 'var(--muted)'}}, K.icon(icon, 40)), h('h3', null, title), h('p', {class: 'muted'}, text || '')); };
  PW.tabs = function (items, value, onPick) {
    var box = h('div', {class: 'tabs'});
    items.forEach(function (it) { var b = h('button', {type: 'button', class: String(it[0]) === String(value) ? 'on' : '', onclick: function () { K.$$('button', box).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); onPick(it[0]); }}, it[1]); box.appendChild(b); });
    return box;
  };
  PW.chips = function (items, value, onPick) {
    var box = h('div', {class: 'chips'});
    items.forEach(function (it) { var b = h('button', {type: 'button', class: 'chip' + (String(it[0]) === String(value) ? ' on' : ''), onclick: function () { K.$$('button', box).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); onPick(it[0]); }}, it[1]); box.appendChild(b); });
    return box;
  };
  PW.barRows = function (rows, color) {
    rows = rows.map(function (r) { return Array.isArray(r) ? {label: r[0], value: r[1]} : r; });
    var max = Math.max.apply(null, rows.map(function (r) { return r.value; }).concat([1]));
    return h('div', null, rows.map(function (r) { return h('div', {class: 'bar-row'}, h('span', {title: r.label}, r.label), h('div', {class: 'track'}, h('i', {style: {width: (100 * r.value / max) + '%', background: r.color || color || 'var(--accent)'}})), h('b', null, PW.n(r.value))); }));
  };
  PW.state = function (s) { return h('span', {class: 'st st-' + s}, PW.T(String(s).replace(/_/g, ' ').replace(/^./, function (c) { return c.toUpperCase(); }))); };
  PW.pct = function (v) { return v === null || v === undefined ? '-' : PW.n(v, 1) + '%'; };
  PW.STATUS = {created: 'Created', picked_up: 'Picked up', at_origin_hub: 'At origin hub', in_transit: 'In transit', at_dest_hub: 'At destination hub', out_for_delivery: 'Out for delivery', delivered: 'Delivered', failed_attempt: 'Delivery attempt failed', returned: 'Returned to sender', on_hold: 'On hold', cancelled: 'Cancelled'};
  PW.CUST = {created: 'Received', picked_up: 'Received', at_origin_hub: 'Received', in_transit: 'In transit', at_dest_hub: 'In transit', out_for_delivery: 'Out for delivery',
    delivered: 'Delivered', failed_attempt: 'Failed attempt', on_hold: 'In transit', returned: 'Returned to sender', cancelled: 'Cancelled'};
  PW.SC = {created: '#8A6D00', picked_up: '#4D148C', at_origin_hub: '#4D148C', in_transit: '#4D148C', at_dest_hub: '#4D148C', out_for_delivery: '#D40511', delivered: '#1E6B22', failed_attempt: '#DC291E', returned: '#B3122F', on_hold: '#DC291E', cancelled: '#5A5A5A'};
  PW.sc = function (s) { return PW.SC[s] || '#4D148C'; };
  PW.code = function (c) { return h('span', {class: 'code'}, c); };

  /* DHL style tracking result: status banner, progress bar with the real stages, timeline of scans */
  PW.trackView = function (t) {
    var done = t.progress.filter(function (p) { return p.done; }).length, total = t.progress.length;
    var late = t.late ? h('span', {class: 'pill late'}, PW.T('Running late')) : null;
    var head = h('div', {class: 'trk-head'},
      h('div', null, h('small', {class: 'muted'}, PW.T('Waybill')), h('h2', {class: 'trk-no'}, t.waybill)),
      h('div', {class: 'trk-st', style: {'--sc': PW.sc(t.status)}}, PW.T(PW.CUST[t.status] || PW.STATUS[t.status] || t.status)),
      late);
    var bar = h('div', {class: 'prog'}, t.progress.map(function (p, i) {
      return h('div', {class: 'pg' + (p.done ? ' on' : '') + (i === done - 1 ? ' now' : '')}, h('i', null, p.done ? K.icon('check', 14) : String(i + 1)), h('span', null, PW.T(p.title)));
    }));
    var facts = h('div', {class: 'facts'},
      [[PW.T('Service'), t.service], [PW.T('From'), t.from_city], [PW.T('To'), t.to_city], [PW.T('Estimated delivery'), PW.day(t.eta)], [PW.T('Pieces'), t.pieces + ' / ' + PW.n(t.kg, 1) + ' kg'], [PW.T('Recipient'), t.recipient],
        t.delivered_at ? [PW.T('Delivered'), PW.stamp(t.delivered_at)] : null, t.signed_by ? [PW.T('Signed by'), t.signed_by] : null, t.pod_note ? [PW.T('Delivery note'), t.pod_note] : null, t.reschedule_for ? [PW.T('Going out again'), PW.day(t.reschedule_for)] : null, t.cod ? [PW.T('Cash on delivery'), PW.$(t.cod)] : null, t.attempts ? [PW.T('Attempts'), String(t.attempts)] : null]
        .filter(Boolean).map(function (f) { return h('div', {class: 'fact'}, h('small', null, f[0]), h('b', null, f[1])); }));
    var tl = h('div', {class: 'timeline'}, t.events.slice().reverse().map(function (e) {
      return h('div', {class: 'ev'}, h('i', {style: {background: PW.sc(e.status)}}), h('div', null, h('b', null, PW.T(e.title)), h('small', {class: 'muted'}, ' ' + PW.stamp(e.at) + (e.place ? ' - ' + e.place : '')), e.detail ? h('div', {class: 'muted'}, e.detail) : null));
    }));
    return h('div', {class: 'trk'}, h('div', {class: 'card'}, head, bar, t.hold_reason ? h('div', {class: 'alert warn'}, K.icon('alert', 18), t.hold_reason) : null), h('div', {class: 'card'}, facts), h('div', {class: 'card'}, h('h3', null, PW.T('Tracking history')), tl));
  };

  /* a failed delivery can be booked for another day, from the customer's shipment page */
  PW.rescheduleForm = function (s, then) {
    var day = K.input({type: 'date', value: String(s.reschedule_for || s.eta || '').slice(0, 10)}), note = K.input({placeholder: PW.T('Note for the courier')});
    var m = K.modal(PW.T('Reschedule delivery') + ' ' + s.waybill, h('div', {class: 'stack'}, K.field(PW.T('New delivery day'), day), K.field(PW.T('Note'), note)), [
      h('button', {class: 'btn ghost', type: 'button', onclick: function () { m.close(); }}, PW.T('Cancel')),
      h('button', {class: 'btn primary', type: 'button', onclick: function () {
        K.api('shipment/reschedule', {id: s.id, day: day.value, note: note.value}).then(function () { m.close(); K.toast(PW.T('Delivery rescheduled')); if (then) then(); }).catch(K.fail);
      }}, PW.T('Reschedule'))]);
  };

  /* ------------------------------------------------ gate: public tracking, no login */
  var HOME = {c: 'c/home', h: 'h/dashboard', d: 'd/route'};
  PW.HOME = HOME;
  PW.gate = function (root) {
    K.clear(root); document.body.className = '';
    function pick(mode) {
      if (["h", "d"].indexOf(mode) >= 0 && sessionStorage.getItem('pw_auth') !== '1') {
        return PW.signin(root, function () { sessionStorage.setItem('pw_auth', '1'); pick(mode); });
      }

      PW.get('who').then(function (w) {
        var u = mode === 'c' ? w.customers[0] : mode === 'h' ? w.hub[0] : w.drivers[0];
        localStorage.setItem('pw_u', u.id); localStorage.setItem('pw_mode', mode); PW.go(HOME[mode]);
      }).catch(K.fail);
    }
    var box = h('div', {class: 'result'});
    var inp = h('input', {type: 'text', placeholder: PW.T('Waybill number'), 'aria-label': PW.T('Waybill number'), onkeydown: function (e) { if (e.key === 'Enter') look(); }});
    function look(code) {
      var raw = (code || inp.value).trim(); if (!raw) return; inp.value = raw; K.clear(box);
      var codes = raw.split(/[\s,;]+/).filter(Boolean).slice(0, 6);
      if (!codes.length) return;
      if (codes.length > 1) box.appendChild(h('p', {class: 'hint'}, codes.length + ' waybills'));
      codes.forEach(function (c) {
        K.api('track?code=' + encodeURIComponent(c)).then(function (t) { box.appendChild(PW.trackView(t)); if (window.I18N) I18N.apply(); })
          .catch(function (e) { box.appendChild(h('div', {class: 'alert bad'}, K.icon('alert', 18), c + ': ' + (e.message || String(e)))); });
      });
    }
    function stepsBlock() {
      return h('div', {class: 'how'},
        h('div', {class: 'howcard'}, h('span', {class: 'num'}, '1'), h('h3', null, 'Book it'), h('p', null, 'A live quote from the rate card, the delivery address, then hand the parcel over at the counter or book a pickup.')),
        h('div', {class: 'howcard'}, h('span', {class: 'num'}, '2'), h('h3', null, 'We collect it'), h('p', null, 'The counter scans it in and it leaves on a manifest for the destination city.')),
        h('div', {class: 'howcard'}, h('span', {class: 'num'}, '3'), h('h3', null, 'It arrives'), h('p', null, 'Signed for at the door, with the cash collected from the recipient where the sender asked for it.')));
    }
    function coverageBlock() {
      var wrap = h('div', {class: 'coverage'});
      K.api('public/coverage').then(function (c) {
        wrap.appendChild(h('h2', null, 'Where we deliver'));
        wrap.appendChild(h('p', {class: 'lead2'}, c.branches + ' branches across ' + (c.regions || []).length + ' regions of Egypt.'));
        var ul = h('ul', {class: 'regions'});
        (c.regions || []).forEach(function (r) { ul.appendChild(h('li', null, h('b', null, r.region), r.cities.join(', '))); });
        wrap.appendChild(ul);
        var svc = h('div', {class: 'ratelist'});
        (c.services || []).forEach(function (s) {
          var days = s.sla_days === 0 ? 'Same day' : s.sla_days === 1 ? 'Next working day' : 'About ' + s.sla_days + ' working days';
          svc.appendChild(h('div', {class: 'raterow'}, h('b', null, s.name), h('span', null, s.note || ''), h('span', {class: 'days'}, days)));
        });
        wrap.appendChild(svc);
        if (c.cod) wrap.appendChild(h('p', {class: 'codline'}, 'Cash on delivery: the courier collects from the recipient, the parcel holds the amount, and the sender is paid out in the hub console.'));
        if (window.I18N) I18N.apply();
      }).catch(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); });
      return wrap;
    }
    root.appendChild(h('div', {class: 'gate'},
      h('div', {class: 'topbar'}, h('span', {class: 'brand'}, h('span', {class: 'logo'}, K.icon('box', 20)), 'ParcelWay'), h('span', {class: 'sp'}), K.langPicker(), K.themeButton()),
      h('div', {class: 'redstrip'}),
      h('div', {class: 'gate-in'},
        h('h1', null, 'Track a parcel. ', h('em', null, 'Ship the next one.')),
        h('p', {class: 'lead'}, 'Express courier for Egypt: same day inside the city, next day, and standard between governorates. Track with a waybill, no account needed.'),
        h('div', {class: 'trackbox'}, h('div', {class: 'row'}, inp, h('button', {class: 'btn primary', type: 'button', onclick: function () { look(); }}, K.icon('search', 18), PW.T('Track'))),
          h('div', {class: 'hint'}, PW.T('Try a demo waybill:'), h('button', {type: 'button', onclick: function () { K.api('shipments?u=14').then(function (r) { if (r.length) look(r[0].waybill); }).catch(K.fail); }}, PW.T('Show a demo parcel')), ' Several at once: separate them with a comma.')),
        box,
        h('div', {class: 'faces'},
          h('button', {class: 'face f1', type: 'button', onclick: function () { pick('c'); }}, K.icon('box', 30), h('h2', null, 'I ship parcels'), h('p', null, 'New shipment with a live quote, pickups, address book, invoices, claims and messages.'), h('span', {class: 'go'}, PW.T('Open my account'), K.icon('swap', 16))),
          h('button', {class: 'face f2', type: 'button', onclick: function () { pick('h'); }}, K.icon('scan', 30), h('h2', null, 'I run the hub'), h('p', null, 'Scan station, manifests, route planning, exceptions, cash on delivery, network and reports.'), h('span', {class: 'go'}, PW.T('Open hub console'), K.icon('swap', 16))),
          h('button', {class: 'face f3', type: 'button', onclick: function () { pick('d'); }}, K.icon('truck', 30), h('h2', null, 'I drive a route'), h('p', null, 'Today stops in order, delivery code check, failed attempts, cash on hand and weekly stats.'), h('span', {class: 'go'}, PW.T('Open driver app'), K.icon('swap', 16)))),
        stepsBlock(),
        coverageBlock())));
        root.querySelector('.gate-in').appendChild(h('p', {class: 'demo-line', style: {margin: '14px 0 0', fontSize: '14px', color: 'var(--muted)'}}, 'Demo account: demo \u00b7 demo1234'));
    if (PW.foot) PW.foot(root.querySelector('.gate'));
if (window.I18N) I18N.apply();
  };

  /* ------------------------------------------------------- demo sign-in */
  PW.signin = function (root, onOk) {
    var T = (PW.T || function (x) { return x; }), user = 'demo', pass = '', msg = h('div', {class: 'res', hidden: true});
    function submit() {
      K.api('signin', {user: user, pass: pass}).then(function () { onOk(); }).catch(function (e) {
        msg.hidden = false; msg.textContent = (e && e.message) || 'Wrong username or password.';
      });
    }
    var userIn = h('input', {class: 'input', value: user, 'aria-label': 'Username', oninput: function (e) { user = e.target.value; }});
    var passIn = h('input', {class: 'input', type: 'password', 'aria-label': 'Password', oninput: function (e) { pass = e.target.value; }, onkeydown: function (e) { if (e.key === 'Enter') submit(); }});
    K.clear(root);
    root.appendChild(h('div', {class: 'gate signin'}, h('div', {class: 'gate-in', style: {maxWidth: '520px'}},
      h('div', {class: 'signin-card'},
        h('div', {class: 'brand', style: {marginBottom: '6px'}}, h('span', {class: 'logo'}, K.icon('box', 20)), 'ParcelWay'),
        h('h1', {style: {fontSize: '28px'}}, T('Sign in')),
        h('div', {class: 'stack'}, K.field(T('Username'), userIn), K.field(T('Password'), passIn),
          h('button', {class: 'btn primary', type: 'button', onclick: submit}, T('Sign in')), msg),
        h('p', {style: {margin: '14px 0 0', fontSize: '14px', color: 'var(--muted)'}}, 'Demo account: demo \u00b7 demo1234'),
        h('div', {class: 'row', style: {marginTop: '14px'}}, h('a', {class: 'btn ghost', href: '#/gate'}, T('Back')))))));
    if (PW.foot) PW.foot(root.querySelector('.gate'));
    if (window.I18N) I18N.apply();
    passIn.focus();
  };

  /* ------------------------------------------------ public pages behind the footer */
  PW.DOCS = {
    help: {title: 'Help', intro: 'Everything on this site runs on one sample system: tracking is public, the rest needs the demo account.', sections: [
      ['Tracking a parcel', 'Paste one or more waybill numbers into the box on the front page. Several at once work if you separate them with a comma. Tracking needs no account.'],
      ['Sending one', 'Sign in as a customer for a live quote from the rate card, the pickup slots, the address book, invoices and claims. Every shipment shows its own tracking events.'],
      ['Cash on delivery', 'The courier collects from the recipient at the door, the parcel holds the amount, and the sender is paid out in the hub console under Cash on delivery.'],
      ['The demo account', 'Sign in with demo and demo1234. The three consoles are the customer account, the hub console and the driver app.'],
      ['Nothing here is live', 'The shipments, customers and money are sample records. See Terms for what that means.']]},
    terms: {title: 'Terms', intro: 'Short, because this is a demonstration system rather than a service you can buy.', sections: [
      ['What this is', 'ParcelWay is a demonstration of a courier system: a rate card, a branch network, a hub console, a driver app and the customer account in front of them.'],
      ['No carriage, no payment', 'Nothing ordered or booked here is collected, carried or delivered, and no payment is taken or owed. The invoices and cash figures are sample records.'],
      ['Sample values', 'The rate card, the service levels and the branch network are sample values held in the demo database. They are not a published tariff.'],
      ['What you type in', 'Use the demo account freely, but do not put real names, addresses or card details into it.']]},
    privacy: {title: 'Privacy', intro: 'What this demonstration holds, and what it does not.', sections: [
      ['The data', 'A sample database ships with the demo: sample customers, shipments, messages and invoices. Whatever you change while trying it stays in that sample.'],
      ['The cookie', 'One cookie identifies your visit so the sample you are working in stays yours. It carries no personal details.'],
      ['No tracking', 'There is no analytics, no advertising and no third-party tracking on these pages.'],
      ['What not to enter', 'Do not enter real personal data. Nothing here needs it.']]},
    contact: {title: 'Contact', intro: 'This demonstration has no switchboard, and inventing one would be worse than saying so.', sections: [
      ['Customers', 'Support runs through Messages inside a customer account. Every shipment has a thread, and claims are raised from the shipment page.'],
      ['Hub staff and drivers', 'The hub console carries Messages and Alerts, and the driver app has its own alerts.'],
      ['Why there is no phone number', 'A real deployment would print the operator\u2019s own phone number and branch addresses here. This one has neither, so it prints neither.']]}};
  PW.doc = function (root, name) {
    var d = PW.DOCS[name] || PW.DOCS.help;
    K.clear(root); document.body.className = '';
    var body = h('div', {class: 'doc'}, h('a', {class: 'back', href: '#/gate'}, K.icon('swap', 16), 'Back to tracking'), h('h1', null, d.title), h('p', null, d.intro));
    d.sections.forEach(function (s) { body.appendChild(h('h2', null, s[0])); body.appendChild(h('p', null, s[1])); });
    var wrap = h('div', {class: 'gate'},
      h('div', {class: 'topbar'}, h('a', {class: 'brand', href: '#/gate', style: {color: '#191919', textDecoration: 'none'}}, h('span', {class: 'logo'}, K.icon('box', 20)), 'ParcelWay'), h('span', {class: 'sp'}), K.langPicker(), K.themeButton()),
      h('div', {class: 'redstrip'}),
      h('div', {class: 'gate-in'}, body));
    root.appendChild(wrap);
    if (PW.foot) PW.foot(wrap);
    window.scrollTo(0, 0);
    if (window.I18N) I18N.apply();
  };

  /* ------------------------------------------------ shell */
  var NAV = {
    c: [['home', 'home', 'Home'], ['track', 'search', 'Track'], ['ship', 'box', 'Ship a parcel'], ['shipments', 'list', 'My shipments'], ['pickups', 'truck', 'Pickups'], ['addresses', 'pin', 'Address book'], ['invoices', 'dollar', 'Invoices'], ['claims', 'shield', 'Claims'], ['messages', 'chat', 'Messages', 'msg'], ['alerts', 'bell', 'Alerts', 'alerts']],
    h: [['dashboard', 'chart', 'Dashboard'], ['scan', 'scan', 'Scan station'], ['today', 'home', 'Today'], ['shipments', 'box', 'Shipments'], ['manifests', 'swap', 'Manifests'], ['routes', 'route', 'Routes'], ['exceptions', 'alert', 'Exceptions'], ['claims', 'shield', 'Claims'], ['cash', 'cash', 'Cash on delivery'], ['invoices', 'dollar', 'Invoices'], ['network', 'pin', 'Network'], ['messages', 'chat', 'Messages', 'msg'], ['alerts', 'bell', 'Alerts', 'alerts'], ['reports', 'chart', 'Reports', null, 'admin'], ['people', 'users', 'People', null, 'admin'], ['rates', 'dollar', 'Rates and promos', null, 'admin'], ['activity', 'list', 'Activity log', null, 'admin']],
    d: [['route', 'route', 'My route'], ['cash', 'cash', 'Cash on hand'], ['stats', 'chart', 'My stats'], ['alerts', 'bell', 'Alerts', 'alerts']]
  };
  PW.shell = function (root, mode) {
    K.clear(root); document.body.className = 'm-' + mode;
    var sb = h('aside', {class: 'osb no-print', id: 'osb'});
    function closeSb() { sb.classList.remove('open'); }
    sb.appendChild(h('div', {class: 'brandrow'}, h('span', {class: 'logo'}, K.icon(mode === 'd' ? 'truck' : 'box', 20)), 'ParcelWay'));
    sb.appendChild(h('button', {class: 'whoami', type: 'button', onclick: PW.switchUser}, K.avatar('?', 34), h('span', null, h('b', {id: 'sb-name'}, ''), h('small', {id: 'sb-role'}, ''))));
    var sbSearch = h('input', {type: 'search', class: 'sbsearch', placeholder: PW.T('Waybill, name or phone'), 'aria-label': 'Search', onkeydown: function (e) { if (e.key === 'Enter' && sbSearch.value.trim()) PW.searchBox(sbSearch.value.trim()); }});
    if (mode !== 'd') sb.appendChild(h('div', {class: 'sbsearchbox'}, K.icon('search', 15), sbSearch));
    NAV[mode].forEach(function (n) {
      var a = h('a', {class: 'nav', href: '#/' + mode + '/' + n[0], 'data-p': n[0], 'data-admin': n[4] || '', onclick: closeSb}, K.icon(n[1], 18), PW.T(n[2]), n[3] ? h('span', {class: 'count', id: 'cnt-' + n[3], hidden: true}, '0') : null);
      sb.appendChild(a);
    });
    sb.appendChild(h('div', {class: 'sp'}));
    sb.appendChild(h('div', {class: 'sbtools'}, K.langPicker(), K.themeButton(), h('a', {class: 'icon-btn', href: '#/gate', title: 'Switch side', 'aria-label': 'Switch side', onclick: function () { localStorage.removeItem('pw_mode'); }}, K.icon('swap', 18))));
    root.appendChild(h('div', {class: 'obar no-print'}, h('button', {class: 'icon-btn', 'aria-label': 'Menu', type: 'button', onclick: function () { sb.classList.toggle('open'); }}, K.icon('menu', 22)), h('b', null, 'ParcelWay')));
    root.appendChild(h('div', {class: 'oapp'}, sb, h('main', {class: 'omain', id: 'content'})));
    PW.loadMe();
  };
  PW.isAdmin = function () { return !!(PW.me && PW.me.role === 'admin'); };
  PW.staff = function () { return !!(PW.me && (PW.me.role === 'hub' || PW.me.role === 'admin')); };
  var ROLE = {customer: 'Customer', hub: 'Hub staff', driver: 'Driver', admin: 'Administrator'};
  PW.loadMe = function () {
    return PW.get('who').then(function (w) {
      var all = w.admins.concat(w.hub, w.drivers, w.customers), me = all.filter(function (u) { return u.id === PW.user(); })[0] || all[0];
      if (!me) return;
      PW.me = me; if (me.id !== PW.user()) localStorage.setItem('pw_u', me.id);
      var wn = document.getElementById('sb-name'); if (wn) { wn.textContent = me.name; document.getElementById('sb-role').textContent = PW.T(ROLE[me.role] || me.role) + (me.company ? ' - ' + me.company : me.title ? ' - ' + me.title : ''); }
      K.$$('#osb a.nav[data-admin=admin]').forEach(function (a) { a.hidden = me.role !== 'admin'; });
      var b = K.$('.whoami'); if (b && b.firstChild) b.replaceChild(K.avatar(me.name, 34), b.firstChild);
      PW.get('notifications').then(function (ns) { var c = ns.filter(function (x) { return !x.read; }).length; var el = document.getElementById('cnt-alerts'); if (el) { el.textContent = c; el.hidden = !c; } }).catch(function () {});
      if (me.role === 'customer') PW.get('thread').then(function (t) { var c = t.messages.filter(function (m) { return !m.read && m.sender_id !== me.id; }).length; var el = document.getElementById('cnt-msg'); if (el) { el.textContent = c; el.hidden = !c; } }).catch(function () {});
      else if (PW.staff()) PW.get('inbox').then(function (r) { var c = r.reduce(function (a, x) { return a + x.unread; }, 0); var el = document.getElementById('cnt-msg'); if (el) { el.textContent = c; el.hidden = !c; } }).catch(function () {});
    }).catch(function () {});
  };
  PW.switchUser = function () {
    PW.get('who').then(function (w) {
      var mode = (location.hash.split('/')[1] || 'c'), list = mode === 'c' ? w.customers : mode === 'h' ? w.hub.concat(w.admins) : w.drivers;
      var m = K.modal(PW.T('Who is signed in?'), h('div', {class: 'list', style: {maxHeight: '60vh', overflow: 'auto'}}, list.map(function (c) {
        return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { localStorage.setItem('pw_u', c.id); m.close(); K.toast(PW.T('Switched person')); PW.cache = null; PW.loadMe(); K.refresh(); }},
          K.avatar(c.name, 34), h('div', {class: 'grow'}, h('b', null, c.name), h('small', null, PW.T(ROLE[c.role] || c.role) + (c.company ? ' - ' + c.company : ''))), c.id === PW.user() ? K.badge(PW.T('Active'), 'ok') : null); })));
    }).catch(K.fail);
  };
  PW.searchBox = function (q) {
    PW.get('search', {q: q}).then(function (r) {
      var rows = [];
      (r.shipments || []).forEach(function (x) { rows.push({title: x.waybill, sub: (x.recipient_name || '') + ' - ' + PW.T(PW.STATUS[x.status] || x.status), link: (PW.staff() ? 'h' : 'c') + '/shipment/' + x.id}); });
      (r.people || []).forEach(function (x) { rows.push({title: x.name, sub: (x.company ? x.company + ' - ' : '') + x.phone, link: 'h/messages/' + x.id}); });
      var m = K.modal(PW.T('Search') + ': ' + q, h('div', {class: 'list'}, rows.length ? rows.map(function (x) { return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { m.close(); PW.go(x.link); }}, h('div', {class: 'grow'}, h('b', null, x.title), h('small', null, x.sub))); }) : h('p', {class: 'muted'}, PW.T('Nothing found.'))));
    }).catch(K.fail);
  };
  PW.mark = function (page) { K.$$('#osb a.nav').forEach(function (a) { a.classList.toggle('on', a.getAttribute('data-p') === page); }); };
  PW.lookups = function () { return PW.cache ? Promise.resolve(PW.cache) : PW.get('lookups').then(function (l) { PW.cache = l; return l; }); };
  PW.after = function () { if (window.I18N) I18N.apply(); };
  PW.form = function (title, fields, okLabel, onOk) {
    var inputs = {};
    var body = h('div', {class: 'grid', style: {gap: '10px'}}, fields.map(function (f) { inputs[f.key] = f.el; return K.field(PW.T(f.label), f.el, f.hint ? PW.T(f.hint) : null); }));
    var m = K.modal(PW.T(title), body, [h('button', {class: 'btn ghost', type: 'button', onclick: function () { m.close(); }}, PW.T('Cancel')), h('button', {class: 'btn primary', type: 'button', onclick: function () {
      var v = {}; Object.keys(inputs).forEach(function (k) { var e = inputs[k]; v[k] = e.type === 'checkbox' ? e.checked : e.value; });
      onOk(v, m);
    }}, PW.T(okLabel))]);
    if (window.I18N) I18N.apply();
    return m;
  };
  /* wrap an action: run, toast, refresh; show API errors */
  PW.act = function (p, msg) { return p.then(function (r) { PW.done(msg); return r; }).catch(K.fail); };
})();
