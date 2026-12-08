/* ParcelWay web app, part 4: the driver app (Bosta near-black and lime). Big targets, one stop at a time. */
(function () {
  'use strict';
  var h = K.h, PW = window.PW, T = PW.T, D = PW.D;

  function stopCard(s, r) {
    var isP = s.kind === 'pickup';
    var title = isP ? T('Pickup') + ': ' + (s.p_customer || '') : s.recipient_name;
    var addr = isP ? s.p_street + ', ' + s.p_city : s.recipient_street + ', ' + s.recipient_city;
    var acts = [];
    if (r.status === 'started' && s.status === 'pending') {
      acts.push(isP ? K.btn(T('Collect'), 'primary', function () { collect(s); }, 'box') : K.btn(T('Deliver'), 'primary', function () { deliver(s); }, 'check'));
      if (!isP) acts.push(K.btn(T('Failed'), 'ghost', function () { fail(s); }, 'x'));
    }
    return h('div', {class: 'stopcard ' + (s.status === 'done' ? 'done' : s.status === 'failed' ? 'fail' : '')}, h('span', {class: 'no'}, s.seq),
      h('div', null, h('b', null, title), h('small', null, addr), isP ? h('small', null, s.p_slot + ' - ' + s.p_parcels + ' ' + T('parcels')) : h('small', null, s.waybill + (s.cod_amount ? ' - ' + T('Collect') + ' ' + PW.$(s.cod_amount) : '') + (s.fragile ? ' - ' + T('Fragile') : '')),
        !isP && s.recipient_phone ? h('a', {href: 'tel:' + s.recipient_phone}, K.icon('phone', 14), ' ' + s.recipient_phone) : null),
      h('div', {class: 'grid', style: {gap: '6px', justifyItems: 'end'}}, PW.state(s.status), h('div', {class: 'row'}, acts)));
  }
  function deliver(s) {
    var otp = K.input({placeholder: '0000', maxlength: 4, inputmode: 'numeric'}), rec = K.input({placeholder: T('Receiver name (if no code)')}), cod = K.input({type: 'number', step: 'any', value: s.cod_amount || 0});
    var note = K.input({placeholder: T('Left with the doorman, second bell, ...')});
    var fields = [{key: 'otp', label: 'Delivery code from the recipient', el: otp}, {key: 'receiver', label: 'Receiver name', el: rec}, {key: 'note', label: 'Note on the proof of delivery', el: note}];
    if (s.cod_amount) fields.push({key: 'cod', label: 'Cash collected', el: cod, hint: 'Must match the COD amount exactly.'});
    PW.form('Deliver' + ' ' + s.waybill, fields, 'Confirm delivery', function (v, mm) {
      PW.post('driver/deliver', {id: s.shipment_id, otp: v.otp, receiver: v.receiver, cod: v.cod || 0, note: v.note || ''}).then(function () { mm.close(); PW.done(T('Delivered')); }).catch(K.fail);
    });
  }
  function fail(s) {
    PW.lookups().then(function (l) {
      var why = K.select(l.fail_reasons.map(function (x) { return [x, T(x)]; }), l.fail_reasons[0]), note = K.input({});
      PW.form('Delivery failed', [{key: 'reason', label: 'Reason', el: why}, {key: 'note', label: 'Note', el: note}], 'Save', function (v, mm) { PW.post('driver/fail', {id: s.shipment_id, reason: v.reason, note: v.note}).then(function () { mm.close(); PW.done(T('Saved')); }).catch(K.fail); });
    });
  }
  function collect(s) {
    var codes = K.input({placeholder: T('Scan each waybill, separated by commas')});
    PW.form('Collect pickup', [{key: 'codes', label: 'Waybills collected', el: codes}], 'Confirm pickup', function (v, mm) {
      PW.post('driver/pickup', {stop: s.id, codes: v.codes.split(/[,\s]+/).filter(Boolean)}).then(function () { mm.close(); PW.done(T('Collected')); }).catch(K.fail);
    });
  }

  D.route = function (m) {
    PW.get('driver/home').then(function (d) {
      var rd = d.route;
      m.appendChild(h('div', {class: 'hero'}, h('span', {class: 'big'}, K.icon('truck', 150)), h('h2', null, PW.me ? T('Hello') + ', ' + PW.me.name.split(' ')[0] : T('My route')),
        h('p', null, d.delivered_today + ' ' + T('delivered today') + ' - ' + d.failed_today + ' ' + T('failed') + ' - ' + T('Cash on hand') + ' ' + PW.$(d.cod_held))));
      if (!rd) { m.appendChild(K.card('', PW.empty('route', T('No route planned for you yet')))); PW.after(); return; }
      var r = rd.route, pend = rd.stops.filter(function (s) { return s.status === 'pending'; }).length, total = rd.stops.length;
      var acts = [];
      if (r.status === 'planned') acts.push(K.btn(T('Start route'), 'primary', function () { PW.act(PW.post('driver/start', {id: r.id}), T('Route started')); }, 'truck'));
      if (r.status === 'started' && !pend) acts.push(K.btn(T('Close route'), 'primary', function () { PW.act(PW.post('driver/close', {id: r.id}), T('Route closed')); }, 'check'));
      m.appendChild(h('div', {style: {marginTop: '16px'}}, K.card(PW.day(r.on_date) + ' - ' + (r.plate || '') + ' - ' + r.branch, h('div', {class: 'grid'}, h('div', {class: 'row between'}, PW.state(r.status), h('b', null, (total - pend) + ' / ' + total + ' ' + T('stops'))),
        h('div', {class: 'meter'}, h('i', {style: {width: (total ? 100 * (total - pend) / total : 0) + '%', background: 'var(--accent)'}})), acts.length ? h('div', {class: 'row'}, acts) : null,
        rd.stops.length ? h('div', {class: 'grid'}, rd.stops.map(function (s) { return stopCard(s, r); })) : PW.empty('route', T('No stops yet'))))));
      PW.after();
    }).catch(K.fail);
  };
  D.cash = function (m) {
    m.appendChild(PW.title(T('Cash on hand'), T('Cash collected on delivery. Hand it over at the hub and the supervisor verifies it.')));
    PW.get('driver/home').then(function (d) {
      m.appendChild(K.card('', h('div', {class: 'grid'}, h('div', null, h('small', {class: 'muted'}, T('Held now')), h('div', {class: 'bigcash'}, PW.$(d.cod_held))), d.cod_held > 0 ? K.btn(T('Hand over to the hub'), 'primary', function () { K.confirm(T('Hand over to the hub'), T('A remittance is created for the cash you hold.'), T('Hand over'), function () { PW.act(PW.post('driver/remit'), T('Remittance created')); }); }, 'cash') : h('p', {class: 'muted'}, T('Nothing to hand over.')))));
      PW.after();
    }).catch(K.fail);
  };
  D.stats = function (m) {
    m.appendChild(PW.title(T('My stats'), T('Last 7 days.')));
    PW.get('driver/stats').then(function (s) {
      m.appendChild(h('div', {class: 'kpis'}, PW.kpi(T('Attempts'), s.attempts, '', '#111619'), PW.kpi(T('Delivered'), s.delivered, '', '#1E6B22'), PW.kpi(T('Success rate'), PW.pct(s.success_pct), '', '#6B7A00'), PW.kpi(T('Earned this week'), PW.$(s.earn), '', '#0B6E99')));
      m.appendChild(K.card(T('Deliveries per day'), K.line(s.week, {color: '#6B7A00'}))); PW.after();
    }).catch(K.fail);
  };
  D.alerts = PW.alerts;
})();
