/* ParcelWay web app, part 2: shared pieces and the customer face (DHL yellow and red). */
(function () {
  'use strict';
  var h = K.h, PW = window.PW, T = PW.T, C = PW.C;
  function stName(s) { return T(PW.STATUS[s] || s); }
  PW.stName = stName;
  function badgeSt(s) { return h('span', {class: 'st st-' + s}, stName(s)); }
  PW.badgeSt = badgeSt;
  function pre() { return PW.staff() ? 'h' : 'c'; }

  /* table of shipments used by both faces */
  PW.shipTable = function (rows, extra) {
    var cols = [
      {key: 'waybill', label: T('Waybill'), render: function (s) { return h('a', {href: '#/' + pre() + '/shipment/' + s.id}, PW.code(s.waybill)); }},
      {key: 'recipient_name', label: T('Recipient'), render: function (s) { return h('div', {class: 'cell'}, h('div', null, h('b', null, s.recipient_name), h('small', null, s.recipient_city))); }},
      {key: 'status', label: T('Status'), render: function (s) { return badgeSt(s.status); }},
      {key: 'eta', label: T('Estimated delivery'), render: function (s) { return PW.day(s.eta); }},
      {key: 'chargeable_kg', label: T('Weight'), align: 'end', render: function (s) { return PW.n(s.chargeable_kg, 1) + ' kg'; }},
      {key: 'cod_amount', label: T('COD'), align: 'end', render: function (s) { return s.cod_amount ? PW.$(s.cod_amount) : '-'; }}
    ].concat(extra || []);
    return K.table({rows: rows, cols: cols, pageSize: 10, search: true, empty: T('No shipments yet')});
  };
  PW.price = function (s) { return (s.price_base || 0) + (s.price_fuel || 0) + (s.price_extras || 0) - (s.price_discount || 0) + (s.price_tax || 0); };

  /* shipment detail, shared */
  function detail(m) {
    var id = PW.arg(2);
    PW.get('shipment', {id: id}).then(function (d) {
      var s = d.shipment, staff = PW.staff();
      m.appendChild(PW.title(T('Shipment') + ' ' + s.waybill, s.sender_city + ' > ' + s.recipient_city + ' - ' + (d.customer ? d.customer : ''),
        h('div', {class: 'row'}, K.btn(T('Print label'), 'ghost', function () { label(d); }, 'printer'), K.btn(d.watching ? T('Stop alerts') : T('Alert me'), 'ghost', function () { PW.act(PW.post('shipment/watch', {id: s.id}), T('Saved')); }, 'bell'))));
      m.appendChild(h('div', {class: 'card'}, h('div', {class: 'trk-head'}, h('div', null, h('small', {class: 'muted'}, T('Waybill')), h('h2', {class: 'trk-no'}, s.waybill)), h('div', {class: 'trk-st', style: {'--sc': PW.sc(s.status)}}, stName(s.status)), s.attempts ? h('span', {class: 'pill'}, T('Attempts') + ': ' + s.attempts) : null),
        h('div', {class: 'prog'}, d.progress.map(function (p, i, a) { var last = a.filter(function (x) { return x.done; }).length - 1; return h('div', {class: 'pg' + (p.done ? ' on' : '') + (i === last ? ' now' : '')}, h('i', null, p.done ? K.icon('check', 14) : String(i + 1)), h('span', null, T(p.title))); })),
        s.hold_reason ? h('div', {class: 'alert warn'}, K.icon('alert', 18), s.hold_reason) : null,
        d.route && s.status === 'out_for_delivery' ? h('div', {class: 'alert ok'}, K.icon('truck', 18), T('On the route of') + ' ' + d.route.driver) : null));
      var otpBox = (s.otp && s.status !== 'delivered' && s.status !== 'cancelled' && !staff) ? h('div', {class: 'otp'}, h('small', null, T('Delivery code for the recipient')), h('b', null, s.otp)) : null;
      var left = h('div', {class: 'grid'},
        K.card(T('Route'), h('div', {class: 'facts'}, [[T('From'), s.sender_name + ', ' + s.sender_street + ', ' + s.sender_city], [T('To'), s.recipient_name + ', ' + s.recipient_street + ', ' + s.recipient_city], [T('Recipient phone'), s.recipient_phone], [T('Origin facility'), d.origin.name], [T('Destination facility'), d.dest.name], [T('Estimated delivery'), PW.day(s.eta)], s.delivered_at ? [T('Delivered'), PW.stamp(s.delivered_at)] : null].filter(Boolean).map(function (f) { return h('div', {class: 'fact'}, h('small', null, f[0]), h('b', null, f[1])); }))),
        K.card(T('Parcels'), K.table({rows: d.parcels, pageSize: 10, cols: [{key: 'barcode', label: T('Barcode'), render: function (p) { return PW.code(p.barcode); }}, {key: 'kg', label: 'kg', align: 'end'}, {key: 'length_cm', label: T('Size (cm)'), render: function (p) { return p.length_cm + ' x ' + p.width_cm + ' x ' + p.height_cm; }}]})),
        K.card(T('Tracking history'), h('div', {class: 'timeline'}, d.events.slice().reverse().map(function (e) { return h('div', {class: 'ev'}, h('i', {style: {background: PW.sc(e.status)}}), h('div', null, h('b', null, T(e.title)), h('small', {class: 'muted'}, ' ' + PW.stamp(e.at) + (e.place ? ' - ' + e.place : '')), e.detail ? h('div', {class: 'muted'}, e.detail) : null)); }))),
        d.attempts.length ? K.card(T('Delivery attempts'), h('div', {class: 'list'}, d.attempts.map(function (a) { return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, a.reason || T('Attempt')), h('small', null, PW.stamp(a.at) + (a.note ? ' - ' + a.note : ''))), K.badge(T('Failed'), 'bad')); }))) : null);
      var tot = PW.price(s);
      var acts = [];
      if (s.status === 'created') acts.push(K.btn(T('Cancel shipment'), 'ghost', function () { K.confirm(T('Cancel shipment'), T('The shipment will be cancelled and refunded.'), T('Cancel shipment'), function () { PW.act(PW.post('shipment/cancel', {id: s.id}), T('Shipment cancelled')); }, true); }, 'x'));
      if (['created', 'picked_up', 'at_origin_hub', 'in_transit', 'at_dest_hub', 'on_hold'].indexOf(s.status) >= 0) acts.push(K.btn(T('Change delivery address'), 'ghost', function () { changeAddr(s); }, 'pin'));
      if (['failed_attempt', 'on_hold'].indexOf(s.status) >= 0) acts.push(K.btn(T('Reschedule delivery'), 'ghost', function () { PW.rescheduleForm(s, function () { K.refresh(); }); }, 'calendar'));
      if (!d.claim && ['delivered', 'returned', 'in_transit', 'at_dest_hub', 'failed_attempt'].indexOf(s.status) >= 0) acts.push(K.btn(T('Open a claim'), 'ghost', function () { claimForm(s); }, 'shield'));
      if (staff && s.status === 'on_hold') acts.push(K.btn(T('Release hold'), 'primary', function () { PW.act(PW.post('hub/release', {id: s.id, note: 'Released from console'}), T('Released')); }));
      if (staff && ['failed_attempt', 'on_hold', 'at_dest_hub'].indexOf(s.status) >= 0) acts.push(K.btn(T('Return to sender'), 'ghost', function () { K.confirm(T('Return to sender'), T('A return shipment is created for the sender.'), T('Return to sender'), function () { PW.act(PW.post('hub/return', {id: s.id, note: 'Return requested'}), T('Return created')); }, true); }));
      var right = h('div', {class: 'grid'}, otpBox,
        K.card(T('Charges'), h('div', null, [[T('Base rate'), s.price_base], [T('Fuel surcharge'), s.price_fuel], [T('Extras (COD fee, insurance, fragile, remote)'), s.price_extras], [T('Discount'), -s.price_discount], [T('VAT'), s.price_tax]].map(function (r) { return h('div', {class: 'sumrow'}, h('span', null, r[0]), h('b', null, PW.$(r[1]))); }), h('div', {class: 'sumrow tot'}, h('span', null, T('Total')), h('b', null, PW.$(tot))), s.cod_amount ? h('div', {class: 'alert warn'}, K.icon('cash', 18), T('Cash on delivery') + ': ' + PW.$(s.cod_amount)) : null)),
        K.card(T('Details'), h('div', {class: 'facts one'}, [[T('Service'), s.service_id], [T('Category'), s.category], [T('Description'), s.description], [T('Declared value'), PW.$(s.declared_value)], [T('Weight'), PW.n(s.actual_kg, 1) + ' kg / ' + PW.n(s.volumetric_kg, 1) + ' kg vol / ' + PW.n(s.chargeable_kg, 1) + ' kg'], [T('Fragile'), s.fragile ? T('Yes') : T('No')]].map(function (f, i) { return h('div', {class: 'fact'}, h('small', null, f[0]), h('b', null, i === 0 ? svc(f[1]) : f[1])); }))),
        acts.length ? K.card(T('Actions'), h('div', {class: 'row'}, acts)) : null,
        d.claim ? K.card(T('Claim'), h('div', null, h('div', {class: 'row'}, PW.state(d.claim.status), h('b', null, PW.$(d.claim.amount))), h('p', {class: 'muted'}, d.claim.description), d.claim.decision_note ? h('p', null, d.claim.decision_note) : null)) : null,
        d.exceptions.length ? K.card(T('Exceptions'), h('div', {class: 'list'}, d.exceptions.map(function (e) { return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, T(e.kind)), h('small', null, e.note || '')), PW.state(e.status)); }))) : null,
        d.changes.length ? K.card(T('Address changes'), h('div', {class: 'list'}, d.changes.map(function (c) { return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, c.new_street + ', ' + c.new_city), h('small', null, PW.stamp(c.at) + (c.fee ? ' - ' + T('Fee') + ' ' + PW.$(c.fee) : '')))); }))) : null);
      m.appendChild(h('div', {class: 'grid cols-2-1'}, left, right));
      function svc(i) { var l = PW.cache; var x = l && l.services.filter(function (v) { return v.id === i; })[0]; return x ? x.name : String(i); }
      PW.lookups().then(function () { if (window.I18N) I18N.apply(); });
      PW.after();
    }).catch(K.fail);
  }
  function changeAddr(s) {
    PW.lookups().then(function (l) {
      var st = K.input({value: s.recipient_street}), city = K.select(l.cities.map(function (c) { return [c.city, c.city]; }), s.recipient_city);
      PW.form('Change delivery address', [{key: 'street', label: 'Street', el: st}, {key: 'city', label: 'City', el: city, hint: 'A fee may apply when the parcel is already at a facility.'}], 'Save address', function (v, mm) {
        var c = l.cities.filter(function (x) { return x.city === v.city; })[0];
        PW.post('shipment/address', {id: s.id, street: v.street, city: v.city, region: c ? c.region : ''}).then(function (r) { mm.close(); PW.done(T('Address changed') + (r.fee ? ' (' + PW.$(r.fee) + ')' : '')); }).catch(K.fail);
      });
    });
  }
  function claimForm(s) {
    var kind = K.select([['damaged', T('Damaged')], ['lost', T('Lost')], ['delay', T('Late delivery')]], 'damaged');
    var amt = K.input({type: 'number', min: 1, value: Math.min(s.declared_value || 100, 500)}), desc = h('textarea', {rows: 3, placeholder: T('What happened?')});
    PW.form('Open a claim', [{key: 'kind', label: 'Claim type', el: kind}, {key: 'amount', label: 'Amount', el: amt, hint: 'Up to the declared value.'}, {key: 'description', label: 'Description', el: desc}], 'Send claim', function (v, mm) {
      PW.post('claim/open', {shipment: s.id, kind: v.kind, amount: v.amount, description: v.description}).then(function () { mm.close(); PW.done(T('Claim sent')); }).catch(K.fail);
    });
  }
  PW.claimForm = claimForm;
  function label(d) {
    var s = d.shipment;
    var body = h('div', {class: 'paper label'}, h('div', {class: 'row between'}, h('b', {style: {fontSize: '22px'}}, 'ParcelWay'), h('b', null, d.origin.code + ' > ' + d.dest.code)),
      h('div', {class: 'bars'}, h('span', null, s.waybill.split('').map(function (c, i) { return h('i', {style: {width: (1 + (c.charCodeAt(0) + i) % 4) + 'px'}}); }))),
      h('b', {style: {textAlign: 'center', letterSpacing: '.12em'}}, s.waybill),
      h('div', null, h('small', null, 'TO'), h('div', null, h('b', null, s.recipient_name), h('div', null, s.recipient_street + ', ' + s.recipient_city), h('div', null, s.recipient_phone))),
      h('div', null, h('small', null, 'FROM'), h('div', null, s.sender_name + ', ' + s.sender_city)),
      h('div', {class: 'row between'}, h('span', null, s.pieces + ' pcs / ' + PW.n(s.chargeable_kg, 1) + ' kg'), s.cod_amount ? h('b', null, 'COD ' + PW.$(s.cod_amount)) : h('span', null, 'PREPAID'), s.fragile ? h('b', null, 'FRAGILE') : null));
    var m = K.modal(T('Shipping label'), body, [h('button', {class: 'btn ghost', type: 'button', onclick: function () { m.close(); }}, T('Close')), h('button', {class: 'btn primary', type: 'button', onclick: function () { window.print(); }}, T('Print label'))]);
  }

  /* messages, shared */
  PW.thread = function (m, custId) {
    PW.get('thread', custId ? {customer: custId} : {}).then(function (t) {
      var box = h('div', {class: 'chat'}, t.messages.map(function (x) { var mine = x.sender_id === PW.user(); return h('div', {class: 'bub' + (mine ? ' me' : '')}, h('small', null, x.sender + (x.waybill ? ' - ' + x.waybill : '') + ' - ' + PW.ago(x.created)), h('div', null, x.body)); }));
      var inp = h('input', {type: 'text', placeholder: T('Write a message'), onkeydown: function (e) { if (e.key === 'Enter') send(); }});
      function send() { if (!inp.value.trim()) return; PW.post('message', {body: inp.value, customer: custId || ''}).then(function () { PW.done(); }).catch(K.fail); }
      m.appendChild(K.card(t.customer ? t.customer.name + (t.customer.company ? ' - ' + t.customer.company : '') : T('Support'), h('div', {class: 'grid'}, box, h('div', {class: 'row'}, inp, K.btn(T('Send'), 'primary', send, 'chat')))));
      box.scrollTop = box.scrollHeight; PW.after();
    }).catch(K.fail);
  };
  PW.alerts = function (m) {
    m.appendChild(PW.title(T('Alerts'), T('Updates about your parcels and account.'), K.btn(T('Mark all as read'), 'ghost', function () { PW.act(PW.post('notifications/read'), T('Done')); }, 'check')));
    PW.get('notifications').then(function (ns) {
      m.appendChild(K.card('', ns.length ? h('div', {class: 'list'}, ns.map(function (n) { return h('div', {class: 'item', style: {cursor: n.link ? 'pointer' : 'default'}, onclick: function () { if (n.link) PW.go(n.link); }}, h('span', {class: 'dot' + (n.read ? '' : ' new')}), h('div', {class: 'grow'}, h('b', null, T(n.title)), h('small', null, n.body)), h('small', {class: 'muted'}, PW.ago(n.created))); })) : PW.empty('bell', T('No alerts'))));
      PW.after();
    }).catch(K.fail);
  };
  PW.invoiceDoc = function (m) {
    var id = PW.arg(2);
    PW.get('invoice', {id: id}).then(function (d) {
      var i = d.invoice;
      m.appendChild(PW.title(T('Invoice') + ' ' + i.number, i.period || '', h('div', {class: 'row'}, K.btn(T('Print'), 'ghost', function () { window.print(); }, 'printer'),
        i.status === 'open' ? K.btn(T('Pay now'), 'primary', function () { payForm(i); }, 'dollar') : null,
        i.status === 'open' && PW.isAdmin() ? K.btn(T('Void'), 'ghost', function () { PW.act(PW.post('invoice/void', {id: i.id}), T('Invoice voided')); }) : null)));
      m.appendChild(h('div', {class: 'paper'}, h('div', {class: 'row between'}, h('div', null, h('h2', null, 'ParcelWay Express'), h('div', null, i.customer + (i.company ? ' - ' + i.company : ''))), h('div', {style: {textAlign: 'end'}}, h('b', null, i.number), h('div', null, T('Issued') + ' ' + PW.day(i.issued)), h('div', null, T('Due') + ' ' + PW.day(i.due)), PW.state(i.status))),
        h('table', {class: 'plain'}, h('thead', null, h('tr', null, h('th', null, T('Waybill')), h('th', null, T('Description')), h('th', {style: {textAlign: 'end'}}, T('Amount')))), h('tbody', null, d.lines.map(function (l) { return h('tr', null, h('td', null, l.waybill || '-'), h('td', null, l.description || ''), h('td', {style: {textAlign: 'end'}}, PW.$(l.amount))); }))),
        h('div', {class: 'sumrow'}, h('span', null, T('Subtotal')), h('b', null, PW.$(i.subtotal))), h('div', {class: 'sumrow'}, h('span', null, T('VAT')), h('b', null, PW.$(i.tax))), h('div', {class: 'sumrow tot'}, h('span', null, T('Total')), h('b', null, PW.$(i.total))),
        i.paid_on ? h('div', {class: 'signed'}, K.icon('check', 18), T('Paid on') + ' ' + PW.day(i.paid_on) + ' - ' + i.method) : null));
      PW.after();
    }).catch(K.fail);
  };
  function payForm(i) {
    var meth = K.select([['Card', T('Card')], ['Bank transfer', T('Bank transfer')], ['Cash', T('Cash')], ['Wallet', T('Wallet')]], 'Card');
    PW.form('Pay invoice', [{key: 'method', label: 'Payment method', el: meth}], 'Pay', function (v, mm) { PW.post('invoice/pay', {id: i.id, method: v.method}).then(function () { mm.close(); PW.done(T('Invoice paid')); }).catch(K.fail); });
  }
  PW.payForm = payForm;
  PW.invoiceList = function (m, rows) {
    m.appendChild(K.card('', K.table({rows: rows, pageSize: 10, search: true, empty: T('No invoices'), cols: [
      {key: 'number', label: T('Invoice'), render: function (i) { return h('a', {href: '#/' + pre() + '/invoice/' + i.id}, PW.code(i.number)); }},
      {key: 'customer', label: T('Customer'), render: function (i) { return h('div', null, h('b', null, i.customer), h('small', null, i.company || '')); }},
      {key: 'kind', label: T('Type'), render: function (i) { return T(i.kind); }}, {key: 'issued', label: T('Issued'), render: function (i) { return PW.day(i.issued); }},
      {key: 'due', label: T('Due'), render: function (i) { return PW.day(i.due); }}, {key: 'total', label: T('Total'), align: 'end', render: function (i) { return PW.$(i.total); }},
      {key: 'status', label: T('Status'), render: function (i) { return PW.state(i.status); }},
      {key: 'id', label: '', noSort: true, render: function (i) { return i.status === 'open' ? K.btn(T('Pay'), 'ghost', function () { payForm(i); }) : null; }}]})));
  };
  PW.claimList = function (m, rows, decide) {
    m.appendChild(K.card('', K.table({rows: rows, pageSize: 10, empty: T('No claims'), cols: [
      {key: 'waybill', label: T('Waybill'), render: function (c) { return h('a', {href: '#/' + pre() + '/shipment/' + c.shipment_id}, PW.code(c.waybill)); }},
      {key: 'customer', label: T('Customer')}, {key: 'kind', label: T('Type'), render: function (c) { return T(c.kind); }},
      {key: 'amount', label: T('Claimed'), align: 'end', render: function (c) { return PW.$(c.amount); }},
      {key: 'paid_amount', label: T('Paid'), align: 'end', render: function (c) { return c.paid_amount ? PW.$(c.paid_amount) : '-'; }},
      {key: 'status', label: T('Status'), render: function (c) { return PW.state(c.status); }},
      {key: 'description', label: T('Description'), render: function (c) { return h('span', {title: c.description}, c.description.slice(0, 60)); }},
      {key: 'id', label: '', noSort: true, render: function (c) { return decide && c.status === 'open' ? K.btn(T('Decide'), 'primary', function () { decide(c); }) : null; }}]})));
  };

  /* ------------------------------------------------ customer pages */
  C.home = function (m) {
    PW.get('customer/home').then(function (d) {
      var k = d.kpi;
      m.appendChild(h('div', {class: 'hero'}, h('span', {class: 'big'}, K.icon('box', 150)), h('h2', null, T('Welcome') + ', ' + (PW.me ? PW.me.name.split(' ')[0] : '')), h('p', null, k.active + ' ' + T('parcels on the way') + (k.late ? ' - ' + k.late + ' ' + T('running late') : '')),
        h('div', {class: 'row'}, K.btn(T('Ship a parcel'), 'primary', function () { PW.go('c/ship'); }, 'box'), K.btn(T('Book a pickup'), 'ghost', function () { PW.go('c/pickups'); }, 'truck'))));
      var trackIn = h('input', {type: 'text', placeholder: T('Enter a waybill number'), onkeydown: function (e) { if (e.key === 'Enter' && trackIn.value.trim()) PW.go('c/track/' + trackIn.value.trim()); }});
      m.appendChild(h('div', {class: 'kpis', style: {marginTop: '16px'}}, PW.kpi(T('On the way'), k.active, '', '#D40511'), PW.kpi(T('Delivered'), k.delivered, '', '#1E6B22'), PW.kpi(T('Running late'), k.late, '', '#DC291E'), PW.kpi(T('COD to receive'), PW.$(k.cod_due), '', '#FFCC00'), PW.kpi(T('Unpaid'), PW.$(k.unpaid), d.kpi.unpaid ? T('See invoices') : '', '#4D148C')));
      m.appendChild(K.card(T('Track a parcel'), h('div', {class: 'row'}, trackIn, K.btn(T('Track'), 'primary', function () { if (trackIn.value.trim()) PW.go('c/track/' + trackIn.value.trim()); }, 'search'))));
      m.appendChild(h('div', {class: 'grid cols-2', style: {marginTop: '16px'}},
        K.card(T('Parcels on the way'), d.active.length ? h('div', {class: 'list'}, d.active.map(function (s) { return h('a', {class: 'item', href: '#/c/shipment/' + s.id}, h('span', {class: 'swatch', style: {background: PW.sc(s.status)}}), h('div', {class: 'grow'}, h('b', null, s.recipient_name + ' - ' + s.recipient_city), h('small', null, s.waybill + ' - ' + T('ETA') + ' ' + PW.day(s.eta))), badgeSt(s.status)); })) : PW.empty('box', T('Nothing on the way'))),
        K.card(T('Recent shipments'), d.recent.length ? h('div', {class: 'list'}, d.recent.map(function (s) { return h('a', {class: 'item', href: '#/c/shipment/' + s.id}, h('span', {class: 'swatch', style: {background: PW.sc(s.status)}}), h('div', {class: 'grow'}, h('b', null, s.recipient_name + ' - ' + s.recipient_city), h('small', null, s.waybill + ' - ' + PW.day(s.created))), badgeSt(s.status)); })) : PW.empty('box', T('No shipments yet')))));
      PW.after();
    }).catch(K.fail);
  };
  C.track = function (m) {
    var code = PW.arg(2), out = h('div'), inp = h('input', {type: 'text', value: code, placeholder: T('Enter a waybill number'), onkeydown: function (e) { if (e.key === 'Enter') go(); }});
    function go() { var c = inp.value.trim(); if (!c) return; K.clear(out); K.api('track?code=' + encodeURIComponent(c)).then(function (t) { out.appendChild(PW.trackView(t)); PW.after(); }).catch(function (e) { out.appendChild(h('div', {class: 'alert bad'}, K.icon('alert', 18), e.message)); }); }
    m.appendChild(PW.title(T('Track'), T('Any waybill, yours or not. Only the public status is shown for other people.')));
    m.appendChild(K.card('', h('div', {class: 'row'}, inp, K.btn(T('Track'), 'primary', go, 'search')))); m.appendChild(out);
    if (code) go();
  };
  C.shipments = function (m) {
    var st = '';
    m.appendChild(PW.title(T('My shipments'), T('Every parcel you sent.'), K.btn(T('Ship a parcel'), 'primary', function () { PW.go('c/ship'); }, 'plus')));
    var holder = h('div');
    m.appendChild(PW.chips([['', T('All')], ['active', T('Active')], ['delivered', T('Delivered')], ['failed_attempt', T('Failed attempt')], ['cancelled', T('Cancelled')]], '', function (v) { st = v; load(); }));
    m.appendChild(holder);
    function load() {
      PW.get('shipments', st === 'active' ? {} : {status: st}).then(function (rows) {
        if (st === 'active') rows = rows.filter(function (s) { return ['delivered', 'cancelled', 'returned'].indexOf(s.status) < 0; });
        K.clear(holder); holder.appendChild(K.card('', PW.shipTable(rows))); PW.after();
      }).catch(K.fail);
    }
    load();
  };
  C.shipment = detail;

  /* new shipment: quote live, choose a service, create */
  C.ship = function (m) {
    m.appendChild(PW.title(T('Ship a parcel'), T('Fill in the details, compare services, then confirm.')));
    Promise.all([PW.lookups(), PW.get('addresses'), PW.get('customer/home')]).then(function (all) {
      var l = all[0], addrs = all[1], me = PW.me || {name: ''};
      function cityRegion(c) { var x = l.cities.filter(function (y) { return y.city === c; })[0]; return x ? x.region : ''; }
      var cityOpts = l.cities.map(function (c) { return [c.city, c.city]; });
      var f = {
        sn: K.input({value: me.company || me.name}), sp: K.input({value: ''}), ss: K.input({value: ''}), sc: K.select(cityOpts, 'Cairo'),
        rn: K.input({}), rp: K.input({placeholder: '+20 1xx xxx xxxx'}), rs: K.input({}), rc: K.select(cityOpts, 'Alexandria'),
        cat: K.select(l.categories.map(function (c) { return [c, T(c)]; }), 'general'), desc: K.input({placeholder: T('What is inside?')}), decl: K.input({type: 'number', min: 0, value: 0}), cod: K.input({type: 'number', min: 0, value: 0}),
        promo: K.input({placeholder: T('Promo code')}), frag: K.input({type: 'checkbox'})
      };
      var book = K.select([['', T('Choose a saved address')]].concat(addrs.map(function (a) { return [a.id, a.label + ' - ' + a.street + ', ' + a.city]; })), '', {onchange: function () {
        var a = addrs.filter(function (x) { return String(x.id) === book.value; })[0]; if (!a) return; f.rn.value = a.name; f.rp.value = a.phone; f.rs.value = a.street; f.rc.value = a.city; quote(); } });
      var parcels = [{kg: 1, l: 30, w: 20, h: 10}], pbox = h('div', {class: 'grid'}), qbox = h('div', {class: 'grid'}), chosen = null;
      function drawParcels() {
        K.clear(pbox);
        parcels.forEach(function (p, i) {
          function num(k, lab) { var e = K.input({type: 'number', min: 0, step: 'any', value: p[k]}); e.oninput = function () { p[k] = parseFloat(e.value) || 0; quote(); }; return K.field(lab, e); }
          pbox.appendChild(h('div', {class: 'parcelrow'}, h('b', null, '#' + (i + 1)), num('kg', 'kg'), num('l', T('Length cm')), num('w', T('Width cm')), num('h', T('Height cm')), parcels.length > 1 ? K.btn('', 'ghost', function () { parcels.splice(i, 1); drawParcels(); quote(); }, 'trash') : null));
        });
      }
      function payload() {
        return {from_city: f.sc.value, from_region: cityRegion(f.sc.value), to_city: f.rc.value, to_region: cityRegion(f.rc.value), parcels: parcels, cod: f.cod.value, declared: f.decl.value, category: f.cat.value, description: f.desc.value, promo: f.promo.value, fragile: f.frag.checked};
      }
      var tmr = 0;
      function quote() { clearTimeout(tmr); tmr = setTimeout(doQuote, 250); }
      function doQuote() {
        K.api('quote', payload()).then(function (q) {
          K.clear(qbox);
          qbox.appendChild(h('div', {class: 'alert'}, K.icon('pin', 18), q.from_branch + ' > ' + q.to_branch + ' - ' + T('Zone') + ' ' + q.zone + ' - ' + PW.n(q.chargeable_kg, 1) + ' kg ' + T('chargeable') + (q.remote ? ' - ' + T('remote area') : '')));
          if (!chosen || !q.options.some(function (o) { return o.service_id === chosen; })) chosen = q.options.length ? q.options[0].service_id : null;
          q.options.forEach(function (o) {
            var on = o.service_id === chosen;
            qbox.appendChild(h('button', {type: 'button', class: 'svc' + (on ? ' on' : ''), onclick: function () { chosen = o.service_id; doQuote(); }},
              h('div', null, h('b', null, o.name), h('small', null, T(o.note))), h('div', null, h('small', null, T('Delivery by')), h('b', null, PW.day(o.eta))), h('div', {class: 'price'}, PW.$(o.total))));
          });
          var cur = q.options.filter(function (o) { return o.service_id === chosen; })[0];
          if (cur) qbox.appendChild(h('div', {class: 'card'}, Object.keys(cur).filter(function (k) { return ['base', 'fuel', 'extras', 'discount', 'tax'].indexOf(k) >= 0; }).map(function (k) { return h('div', {class: 'sumrow'}, h('span', null, T({base: 'Base rate', fuel: 'Fuel surcharge', extras: 'Extras', discount: 'Discount', tax: 'VAT'}[k])), h('b', null, PW.$(k === 'discount' ? -cur[k] : cur[k]))); }), h('div', {class: 'sumrow tot'}, h('span', null, T('Total')), h('b', null, PW.$(cur.total)))));
          qbox.appendChild(K.btn(T('Confirm and create shipment'), 'primary', create, 'check'));
          PW.after();
        }).catch(function (e) { K.clear(qbox); qbox.appendChild(h('div', {class: 'alert bad'}, K.icon('alert', 18), e.message)); });
      }
      function create() {
        if (!chosen) return;
        var p = payload();
        var body = {service: chosen, sender_name: f.sn.value, sender_phone: f.sp.value, sender_street: f.ss.value, sender_city: f.sc.value, sender_region: p.from_region, recipient_name: f.rn.value, recipient_phone: f.rp.value, recipient_street: f.rs.value, recipient_city: f.rc.value, recipient_region: p.to_region, parcels: parcels, cod: p.cod, declared: p.declared, category: p.category, description: p.description, promo: p.promo, fragile: p.fragile};
        PW.post('shipment/create', body).then(function (r) {
          var m2 = K.modal(T('Shipment created'), h('div', {class: 'grid'}, h('div', {class: 'signed'}, K.icon('check', 18), r.waybill), h('p', null, T('Delivery code for the recipient') + ': '), h('div', {class: 'otp'}, h('b', null, r.otp)), h('p', {class: 'muted'}, T('Total') + ' ' + PW.$(r.total) + ' - ' + T('Estimated delivery') + ' ' + PW.day(r.eta))), [K.btn(T('Open shipment'), 'primary', function () { m2.close(); PW.go('c/shipment/' + r.id); })]);
          PW.after();
        }).catch(K.fail);
      }
      [f.sc, f.rc, f.cat, f.cod, f.decl, f.promo, f.frag].forEach(function (e) { e.addEventListener('change', quote); });
      m.appendChild(h('div', {class: 'grid cols-2-1'},
        h('div', {class: 'grid'},
          K.card(T('From'), h('div', {class: 'grid cols-2'}, K.field(T('Sender name'), f.sn), K.field(T('Phone'), f.sp), K.field(T('Street'), f.ss), K.field(T('City'), f.sc))),
          K.card(T('To'), h('div', {class: 'grid'}, K.field(T('Address book'), book), h('div', {class: 'grid cols-2'}, K.field(T('Recipient name'), f.rn), K.field(T('Recipient phone'), f.rp), K.field(T('Street'), f.rs), K.field(T('City'), f.rc)))),
          K.card(T('Parcels'), h('div', {class: 'grid'}, pbox, K.btn(T('Add a parcel'), 'ghost', function () { if (parcels.length < 10) { parcels.push({kg: 1, l: 20, w: 20, h: 10}); drawParcels(); quote(); } }, 'plus'))),
          K.card(T('Contents and extras'), h('div', {class: 'grid cols-2'}, K.field(T('Category'), f.cat), K.field(T('Description'), f.desc), K.field(T('Declared value (insurance)'), f.decl), K.field(T('Cash on delivery amount'), f.cod, T('We collect it from the recipient and pay you out.')), K.field(T('Promo code'), f.promo), h('label', {class: 'row'}, f.frag, T('Fragile, handle with care'))))),
        h('div', null, K.card(T('Quote'), qbox))));
      drawParcels(); doQuote(); PW.after();
    }).catch(K.fail);
  };

  C.pickups = function (m) {
    m.appendChild(PW.title(T('Pickups'), T('A courier collects your parcels from your door.'), K.btn(T('Book a pickup'), 'primary', function () { pickupForm(); }, 'plus')));
    PW.get('pickups').then(function (rows) {
      m.appendChild(K.card('', K.table({rows: rows, pageSize: 10, empty: T('No pickups'), cols: [
        {key: 'on_date', label: T('Date'), render: function (p) { return PW.day(p.on_date); }}, {key: 'slot', label: T('Time slot'), render: function (p) { return p.slot.replace('-', ':00 - ') + ':00'; }},
        {key: 'street', label: T('Address'), render: function (p) { return p.street + ', ' + p.city; }}, {key: 'parcels', label: T('Parcels'), align: 'end'},
        {key: 'driver', label: T('Courier'), render: function (p) { return p.driver || '-'; }}, {key: 'status', label: T('Status'), render: function (p) { return PW.state(p.status); }},
        {key: 'id', label: '', noSort: true, render: function (p) { return p.status === 'requested' ? K.btn(T('Cancel'), 'ghost', function () { PW.act(PW.post('pickup/cancel', {id: p.id}), T('Pickup cancelled')); }) : null; }}]})));
      PW.after();
    }).catch(K.fail);
  };
  function pickupForm() {
    PW.lookups().then(function (l) {
      var day = K.input({type: 'date', value: K.addDays(K.today(), 1), min: K.today()}), city = K.select(l.cities.map(function (c) { return [c.city, c.city]; }), 'Cairo'), street = K.input({}), parcels = K.input({type: 'number', min: 1, max: 20, value: 1}), note = K.input({});
      var slot = K.select(l.slots.map(function (s) { return [s, s.replace('-', ':00 - ') + ':00']; }), l.slots[0]), info = h('small', {class: 'muted'}, '');
      function cap() { var c = l.cities.filter(function (x) { return x.city === city.value; })[0]; PW.get('pickup/slots', {city: city.value, region: c ? c.region : '', day: day.value}).then(function (r) { info.textContent = r.branch + ': ' + r.slots.map(function (s) { return s.slot + ' (' + s.free + ' ' + T('free') + ')'; }).join(', '); }).catch(function (e) { info.textContent = e.message; }); }
      day.onchange = cap; city.onchange = cap; setTimeout(cap, 50);
      PW.form('Book a pickup', [{key: 'day', label: 'Date', el: day}, {key: 'slot', label: 'Time slot', el: slot}, {key: 'city', label: 'City', el: city}, {key: 'street', label: 'Street', el: street}, {key: 'parcels', label: 'Parcels', el: parcels}, {key: 'note', label: 'Note for the courier', el: note}], 'Book', function (v, mm) {
        var c = l.cities.filter(function (x) { return x.city === v.city; })[0];
        PW.post('pickup/request', {day: v.day, slot: v.slot, street: v.street, city: v.city, region: c ? c.region : '', parcels: v.parcels, note: v.note}).then(function () { mm.close(); PW.done(T('Pickup booked')); }).catch(K.fail);
      }).el.querySelector('.modal-body').appendChild(info);
    });
  }
  C.addresses = function (m) {
    m.appendChild(PW.title(T('Address book'), T('Saved recipients for faster shipping.'), K.btn(T('New address'), 'primary', function () { addrForm(); }, 'plus')));
    PW.get('addresses').then(function (rows) {
      m.appendChild(rows.length ? h('div', {class: 'grid cols-3'}, rows.map(function (a) { return K.card(a.label, h('div', {class: 'grid'}, h('b', null, a.name), h('div', null, a.street + ', ' + a.city), h('small', {class: 'muted'}, a.phone), h('div', {class: 'row'}, K.btn(T('Edit'), 'ghost', function () { addrForm(a); }, 'edit'), K.btn(T('Delete'), 'ghost', function () { PW.act(PW.post('address/delete', {id: a.id}), T('Deleted')); }, 'trash')))); })) : K.card('', PW.empty('pin', T('No saved addresses'))));
      PW.after();
    }).catch(K.fail);
  };
  function addrForm(a) {
    a = a || {};
    PW.lookups().then(function (l) {
      var f = {label: K.input({value: a.label || ''}), name: K.input({value: a.name || ''}), phone: K.input({value: a.phone || ''}), street: K.input({value: a.street || ''}), city: K.select(l.cities.map(function (c) { return [c.city, c.city]; }), a.city || 'Cairo')};
      PW.form(a.id ? 'Edit address' : 'New address', [{key: 'label', label: 'Label (Home, Shop)', el: f.label}, {key: 'name', label: 'Name', el: f.name}, {key: 'phone', label: 'Phone', el: f.phone}, {key: 'street', label: 'Street', el: f.street}, {key: 'city', label: 'City', el: f.city}], 'Save', function (v, mm) {
        var c = l.cities.filter(function (x) { return x.city === v.city; })[0];
        PW.post('address/save', {id: a.id || 0, label: v.label, name: v.name, phone: v.phone, street: v.street, city: v.city, region: c ? c.region : ''}).then(function () { mm.close(); PW.done(T('Saved')); }).catch(K.fail);
      });
    });
  }
  C.invoices = function (m) {
    m.appendChild(PW.title(T('Invoices'), T('Monthly statements for account customers, receipts for cash customers.')));
    PW.get('invoices').then(function (rows) { PW.invoiceList(m, rows); PW.after(); }).catch(K.fail);
  };
  C.invoice = PW.invoiceDoc;
  C.claims = function (m) {
    m.appendChild(PW.title(T('Claims'), T('Report a lost or damaged parcel. Open claims from a shipment page.')));
    PW.get('claims').then(function (rows) { PW.claimList(m, rows); PW.after(); }).catch(K.fail);
  };
  C.messages = function (m) { m.appendChild(PW.title(T('Messages'), T('Talk to the support desk.'))); PW.thread(m); };
  C.alerts = PW.alerts;
})();
