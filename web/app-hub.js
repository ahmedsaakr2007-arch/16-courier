/* ParcelWay web app, part 3: the hub operations console and the admin pages.
   Charts are one hue in lightness steps; red is kept for failure and exception only, never for "late". */
(function () {
  'use strict';
  var h = K.h, PW = window.PW, T = PW.T, H = PW.H;
  var PAL = ['#191919', '#4A4A4A', '#6E6E6E', '#8F8F8F', '#ADADAD', '#C4C4C4', '#D8D8D8', '#E6E6E6'];
  /* A state is not a failure. Red is reserved for failed attempts, exceptions, holds and returns. */
  function flowColor(label) {
    var k = String(label || '').toLowerCase();
    if (/fail|exception|hold|return|cancel/.test(k)) return '#D40511';
    if (/^delivered/.test(k)) return '#191919';
    if (/out for/.test(k)) return '#4A4A4A';
    if (/transit|dest/.test(k)) return '#6E6E6E';
    if (/origin|picked/.test(k)) return '#8F8F8F';
    return '#ADADAD';
  }
  function lanes(rows) {
    var max = Math.max.apply(null, rows.map(function (r) { return r.n; }).concat([1]));
    return h('div', null, rows.map(function (r) { return h('div', {class: 'lane'}, h('div', null, h('small', null, r.a + ' > ' + r.b), h('div', {class: 'meter'}, h('i', {style: {width: (100 * r.n / max) + '%', background: '#191919'}}))), h('b', {style: {textAlign: 'end'}}, r.n)); }));
  }
  function rt(s) { return h('a', {href: '#/h/shipment/' + s.id}, PW.code(s.waybill)); }

  H.dashboard = function (m) {
    PW.get('hub/dashboard').then(function (d) {
      var k = d.kpi;
      m.appendChild(h('div', {class: 'hero'}, h('span', {class: 'big'}, K.icon('scan', 150)), h('h1', null, T('Network control')), h('p', null, k.active + ' ' + T('active shipments') + ' - ' + k.out + ' ' + T('out for delivery') + ' - ' + k.exceptions + ' ' + T('open exceptions')),
        h('div', {class: 'row'}, K.btn(T('Scan station'), 'primary', function () { PW.go('h/scan'); }, 'scan'), K.btn(T('Exceptions'), 'ghost', function () { PW.go('h/exceptions'); }, 'alert'))));
      m.appendChild(h('div', {class: 'kpis', style: {marginTop: '16px'}},
        PW.kpi(T('Created today'), k.today_created, ''), PW.kpi(T('Delivered today'), k.delivered_today, ''), PW.kpi(T('On-time rate'), PW.pct(k.on_time_pct), ''),
        PW.kpi(T('Running late'), k.late, '', '', 'late'), PW.kpi(T('Open exceptions'), k.exceptions > 0 ? h('span', {class: 'vbad'}, k.exceptions) : k.exceptions, ''), PW.kpi(T('COD held'), PW.$(k.cod_held), ''), PW.kpi(T('Open claims'), k.open_claims, ''), PW.kpi(T('Pickups today'), k.pickups_today, '')));
      m.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Shipments created, last 14 days'), K.line(d.trend, {color: '#191919'})),
        K.card(T('Shipments by status'), PW.barRows(d.flow.map(function (x) { return {label: T(PW.STATUS[x.label.replace(' ', '_')] || x.label), value: x.value, color: flowColor(x.label)}; })))));
      m.appendChild(h('div', {class: 'grid cols-2', style: {marginTop: '16px'}}, K.card(T('Busiest lanes'), lanes(d.lanes)),
        K.card(T('Open manifests'), d.manifests.length ? h('div', {class: 'list'}, d.manifests.map(function (x) { return h('a', {class: 'item', href: '#/h/manifest/' + x.id}, h('div', {class: 'grow'}, h('b', null, x.code), h('small', null, x.from_name + ' > ' + x.to_name + ' - ' + x.items + ' ' + T('parcels') + ' - ' + PW.n(x.kg, 1) + ' kg')), PW.state(x.status)); })) : PW.empty('swap', T('No open manifests')))));
      PW.after();
    }).catch(K.fail);
  };

  H.scan = function (m) {
    m.appendChild(PW.title(T('Scan station'), T('Scan or type a waybill or parcel barcode. Each scan moves the parcel to its next step.')));
    PW.lookups().then(function (l) {
      var hubs = l.branches, type = 'at_origin_hub', log = h('div', {class: 'scanlog'});
      var br = K.select(hubs.map(function (b) { return [b.id, b.name]; }), (hubs.filter(function (b) { return b.code === 'CAI'; })[0] || hubs[0]).id), note = K.input({placeholder: T('Note (needed for a hold)')});
      var code = K.input({class: 'big', placeholder: T('Waybill'), autofocus: true, onkeydown: function (e) { if (e.key === 'Enter') go(); }});
      var types = [['picked_up', T('Picked up')], ['at_origin_hub', T('Arrived at origin')], ['at_dest_hub', T('Arrived at destination')], ['out_for_delivery', T('Out for delivery')], ['on_hold', T('Put on hold')]];
      function go() {
        var c = code.value.trim(); if (!c) return;
        PW.post('hub/scan', {code: c, status: type, branch: br.value, note: note.value}).then(function (r) {
          log.insertBefore(h('div', {class: 'ok'}, h('b', null, (r.waybill || c)), ' - ' + stName(r.status || type) + (r.detail ? ' - ' + r.detail : '')), log.firstChild);
          code.value = ''; code.focus();
        }).catch(function (e) { log.insertBefore(h('div', {class: 'no'}, h('b', null, c), ' - ' + e.message + (e.rule ? ' (' + e.rule + ')' : '')), log.firstChild); code.select(); });
      }
      function stName(s) { return PW.stName(s); }
      m.appendChild(h('div', {class: 'grid cols-2-1'}, h('div', {class: 'scanbox'}, PW.chips(types, type, function (v) { type = v; }), K.field(T('Facility'), br), code, note, K.btn(T('Scan'), 'primary', go, 'scan')), K.card(T('Scan log'), log)));
      PW.after();
    });
  };

  H.today = function (m) {
    m.appendChild(PW.title(T('Today at the hub'), T('What to receive, what is ready to dispatch and which pickups are due.')));
    PW.get('hub/today').then(function (d) {
      m.appendChild(h('div', {class: 'grid cols-3'},
        K.card(T('To receive') + ' (' + d.to_receive_total + ')', d.to_receive.length ? h('div', {class: 'list'}, d.to_receive.map(function (s) { return h('div', {class: 'item'}, rt(s), h('div', {class: 'grow'}, h('small', null, s.recipient_city + ' - ' + PW.n(s.chargeable_kg, 1) + ' kg')), PW.badgeSt(s.status)); })) : PW.empty('check', T('Nothing waiting'))),
        K.card(T('Ready to dispatch') + ' (' + d.ready_total + ')', d.ready.length ? h('div', {class: 'list'}, d.ready.map(function (s) { return h('div', {class: 'item'}, rt(s), h('div', {class: 'grow'}, h('small', null, s.recipient_city + ' - ' + PW.n(s.chargeable_kg, 1) + ' kg'))); })) : PW.empty('check', T('Nothing ready'))),
        K.card(T('Pickups') + ' (' + d.pickups.length + ')', d.pickups.length ? h('div', {class: 'list'}, d.pickups.map(function (p) { return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, p.customer), h('small', null, PW.day(p.on_date) + ' ' + p.slot + ' - ' + p.street + ', ' + p.city)), PW.state(p.status)); })) : PW.empty('truck', T('No pickups due')))));
      PW.after();
    }).catch(K.fail);
  };

  H.shipments = function (m) {
    var st = '', holder = h('div');
    m.appendChild(PW.title(T('Shipments'), T('Every parcel in the network.'), K.btn(T('New shipment'), 'primary', function () { PW.go('c/ship'); }, 'plus')));
    m.appendChild(PW.chips([['', T('All')], ['created', T('Created')], ['in_transit', T('In transit')], ['at_dest_hub', T('At destination hub')], ['out_for_delivery', T('Out for delivery')], ['failed_attempt', T('Failed attempt')], ['on_hold', T('On hold')], ['delivered', T('Delivered')]], '', function (v) { st = v; load(); }));
    m.appendChild(holder);
    function load() { PW.get('shipments', {status: st}).then(function (rows) { K.clear(holder); holder.appendChild(K.card('', PW.shipTable(rows, [{key: 'sender_name', label: T('Sender')}]))); PW.after(); }).catch(K.fail); }
    load();
  };
  H.shipment = PW.C.shipment;

  H.manifests = function (m) {
    m.appendChild(PW.title(T('Manifests'), T('Linehaul loads between facilities: build, seal, depart, arrive.'), K.btn(T('New manifest'), 'primary', function () { newManifest(); }, 'plus')));
    PW.get('manifests').then(function (rows) {
      m.appendChild(K.card('', K.table({rows: rows, pageSize: 10, empty: T('No manifests'), cols: [
        {key: 'code', label: T('Manifest'), render: function (x) { return h('a', {href: '#/h/manifest/' + x.id}, PW.code(x.code)); }},
        {key: 'from_name', label: T('From'), render: function (x) { return x.from_name + ' > ' + x.to_name; }}, {key: 'plate', label: T('Vehicle'), render: function (x) { return x.plate || '-'; }},
        {key: 'items', label: T('Parcels'), align: 'end'}, {key: 'kg', label: 'kg', align: 'end', render: function (x) { return PW.n(x.kg, 1); }}, {key: 'status', label: T('Status'), render: function (x) { return PW.state(x.status); }}]})));
      PW.after();
    }).catch(K.fail);
  };
  function newManifest() {
    PW.lookups().then(function (l) {
      var opts = l.branches.map(function (b) { return [b.id, b.name]; });
      var from = K.select(opts, opts[0][0]), to = K.select(opts, opts[1][0]), veh = K.select([['', T('No vehicle yet')]].concat(l.vehicles.filter(function (v) { return v.kind !== 'van' && v.kind !== 'bike'; }).map(function (v) { return [v.id, v.plate + ' (' + v.kind + ')']; })), '');
      PW.form('New manifest', [{key: 'from', label: 'From facility', el: from}, {key: 'to', label: 'To facility', el: to}, {key: 'vehicle', label: 'Vehicle', el: veh}], 'Create', function (v, mm) { PW.post('manifest/create', v).then(function (r) { mm.close(); PW.go('h/manifest/' + (r.id || '')); }).catch(K.fail); });
    });
  }
  H.manifest = function (m) {
    var id = PW.arg(2);
    PW.get('manifest', {id: id}).then(function (d) {
      var x = d.manifest, acts = [];
      if (x.status === 'open') acts.push(K.btn(T('Seal'), 'primary', function () { PW.act(PW.post('manifest/seal', {id: x.id}), T('Sealed')); }, 'shield'));
      if (x.status === 'sealed') acts.push(K.btn(T('Depart'), 'primary', function () { PW.act(PW.post('manifest/depart', {id: x.id}), T('Departed')); }, 'truck'));
      if (x.status === 'departed') acts.push(K.btn(T('Arrive and receive'), 'primary', function () { PW.act(PW.post('manifest/arrive', {id: x.id}), T('Received')); }, 'check'));
      m.appendChild(PW.title(x.code, x.from_name + ' > ' + x.to_name + (x.plate ? ' - ' + x.plate : ''), h('div', {class: 'row'}, PW.state(x.status), acts)));
      var code = K.input({placeholder: T('Waybill'), onkeydown: function (e) { if (e.key === 'Enter') add(code.value); }});
      function add(c) { if (!c.trim()) return; PW.act(PW.post('manifest/add', {id: x.id, code: c.trim()}), T('Added')); }
      m.appendChild(h('div', {class: 'grid cols-2'},
        K.card(T('On this manifest') + ' (' + d.items.length + ')', h('div', {class: 'grid'}, d.items.length ? K.table({rows: d.items, pageSize: 10, cols: [{key: 'waybill', label: T('Waybill'), render: rt}, {key: 'recipient_city', label: T('To')}, {key: 'chargeable_kg', label: 'kg', align: 'end'}, {key: 'id', label: '', noSort: true, render: function (s) { return x.status === 'open' ? K.btn('', 'ghost', function () { PW.act(PW.post('manifest/remove', {id: x.id, shipment: s.id}), T('Removed')); }, 'x') : null; }}]}) : PW.empty('swap', T('Empty manifest')))),
        x.status === 'open' ? K.card(T('Ready to load'), h('div', {class: 'grid'}, h('div', {class: 'row'}, code, K.btn(T('Add'), 'primary', function () { add(code.value); }, 'plus')), d.ready.length ? h('div', {class: 'list'}, d.ready.map(function (s) { return h('div', {class: 'item'}, rt(s), h('div', {class: 'grow'}, h('small', null, s.recipient_city + ' - ' + PW.n(s.chargeable_kg, 1) + ' kg')), K.btn(T('Add'), 'ghost', function () { add(s.waybill); })); })) : PW.empty('check', T('No parcel is ready for this lane')))) : null));
      PW.after();
    }).catch(K.fail);
  };

  H.routes = function (m) {
    var day = K.input({type: 'date', value: K.today(), onchange: load}), holder = h('div');
    m.appendChild(PW.title(T('Routes'), T('Driver routes for the day: plan by hand or let the planner group parcels by zone.'), h('div', {class: 'row'}, day, K.btn(T('Auto plan'), 'ghost', function () { autoPlan(day.value); }, 'route'), K.btn(T('New route'), 'primary', function () { newRoute(day.value); }, 'plus'))));
    m.appendChild(holder);
    function load() {
      PW.get('routes', {day: day.value}).then(function (rows) {
        K.clear(holder);
        holder.appendChild(rows.length ? h('div', {class: 'grid cols-3'}, rows.map(function (r) {
          return h('a', {class: 'card rcard', href: '#/h/route/' + r.id, style: {'--rc': '#191919'}}, h('div', {class: 'row between'}, h('b', null, r.driver), PW.state(r.status)), h('small', {class: 'muted'}, r.branch + ' - ' + (r.plate || '') + ' (' + r.vehicle_kind + ')'),
            h('div', {class: 'meter'}, h('i', {style: {width: (r.stops ? 100 * (r.done + r.failed) / r.stops : 0) + '%', background: '#191919'}})), h('small', null, r.done + ' ' + T('delivered') + ' / ' + r.failed + ' ' + T('failed') + ' / ' + r.stops + ' ' + T('stops') + ' - ' + PW.n(r.kg, 1) + ' kg'));
        })) : K.card('', PW.empty('route', T('No routes for this day'))));
        PW.after();
      }).catch(K.fail);
    }
    load();
  };
  function newRoute(day) {
    PW.get('who').then(function (w) {
      var drv = K.select(w.drivers.map(function (d) { return [d.id, d.name]; }), w.drivers[0].id), dd = K.input({type: 'date', value: day});
      PW.form('New route', [{key: 'driver', label: 'Driver', el: drv}, {key: 'day', label: 'Date', el: dd}], 'Create', function (v, mm) { PW.post('route/create', v).then(function (r) { mm.close(); PW.go('h/route/' + r.id); }).catch(K.fail); });
    });
  }
  function autoPlan(day) {
    PW.lookups().then(function (l) {
      var br = K.select(l.branches.map(function (b) { return [b.id, b.name]; }), l.branches[0].id);
      PW.form('Auto plan routes', [{key: 'branch', label: 'Facility', el: br}], 'Plan', function (v, mm) { PW.post('route/auto', {branch: v.branch, day: day}).then(function (r) { mm.close(); PW.done(T('Routes planned') + (r.stops !== undefined ? ': ' + r.stops : '')); }).catch(K.fail); });
    });
  }
  H.route = function (m) {
    var id = PW.arg(2);
    PW.get('route', {id: id}).then(function (d) {
      var r = d.route, code = K.input({placeholder: T('Waybill'), onkeydown: function (e) { if (e.key === 'Enter') add(code.value); }});
      function add(c, p) { if (!c && !p) return; PW.act(PW.post('route/add', {id: r.id, code: c ? c.trim() : '', pickup: p || ''}), T('Added')); }
      m.appendChild(PW.title(T('Route') + ' ' + PW.day(r.on_date), r.driver + ' - ' + r.branch + ' - ' + (r.plate || ''), PW.state(r.status)));
      m.appendChild(h('div', {class: 'grid cols-2-1'},
        K.card(T('Stops') + ' (' + d.stops.length + ')', d.stops.length ? h('div', {class: 'grid'}, d.stops.map(function (s) {
          var isP = s.kind === 'pickup';
          return h('div', {class: 'stopcard ' + (s.status === 'done' ? 'done' : s.status === 'failed' ? 'fail' : '')}, h('span', {class: 'no'}, s.seq), h('div', null, h('b', null, isP ? T('Pickup') + ': ' + (s.p_customer || '') : s.recipient_name), h('small', null, isP ? s.p_street + ', ' + s.p_city : s.recipient_street + ', ' + s.recipient_city), isP ? null : h('small', null, s.waybill + (s.cod_amount ? ' - COD ' + PW.$(s.cod_amount) : ''))), h('div', {class: 'row'}, PW.state(s.status), r.status === 'planned' && s.status === 'pending' ? K.btn('', 'ghost', function () { PW.act(PW.post('route/remove', {id: r.id, stop: s.id}), T('Removed')); }, 'x') : null));
        })) : PW.empty('route', T('No stops yet'))),
        h('div', {class: 'grid'}, K.card(T('Add a parcel'), h('div', {class: 'grid'}, h('div', {class: 'row'}, code, K.btn(T('Add'), 'primary', function () { add(code.value); }, 'plus')),
          d.ready.length ? h('div', {class: 'list'}, d.ready.map(function (s) { return h('div', {class: 'item'}, rt(s), h('div', {class: 'grow'}, h('small', null, s.recipient_name + ' - ' + s.recipient_city)), K.btn(T('Add'), 'ghost', function () { add(s.waybill); })); })) : PW.empty('check', T('No parcels waiting for a driver')))),
          d.pickups.length ? K.card(T('Pickups to add'), h('div', {class: 'list'}, d.pickups.map(function (p) { return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, p.customer || ''), h('small', null, p.street + ', ' + p.city + ' ' + p.slot)), K.btn(T('Add'), 'ghost', function () { add('', p.id); })); }))) : null)));
      PW.after();
    }).catch(K.fail);
  };

  H.exceptions = function (m) {
    var st = 'open', holder = h('div');
    m.appendChild(PW.title(T('Exceptions'), T('Failed deliveries, holds and late parcels that need a person.')));
    m.appendChild(PW.chips([['open', T('Open')], ['resolved', T('Resolved')]], st, function (v) { st = v; load(); })); m.appendChild(holder);
    function load() {
      PW.get('exceptions', {status: st}).then(function (rows) {
        K.clear(holder); holder.appendChild(K.card('', K.table({rows: rows, pageSize: 10, search: true, empty: T('Nothing to resolve'), cols: [
          {key: 'waybill', label: T('Waybill'), render: rt}, {key: 'kind', label: T('Type'), render: function (e) { return h('span', {class: 'st st-failed_attempt'}, T(e.kind)); }},
          {key: 'recipient_city', label: T('City')}, {key: 'ship_status', label: T('Status'), render: function (e) { return PW.badgeSt(e.ship_status); }}, {key: 'opened', label: T('Opened'), render: function (e) { return PW.ago(e.opened); }},
          {key: 'note', label: T('Note'), render: function (e) { return h('span', {title: e.note}, (e.note || '').slice(0, 56)); }},
          {key: 'id', label: '', noSort: true, render: function (e) { return e.status === 'open' ? K.btn(T('Resolve'), 'primary', function () { PW.form('Resolve exception', [{key: 'note', label: 'What was done?', el: K.input({})}], 'Resolve', function (v, mm) { PW.post('exception/resolve', {id: e.id, note: v.note}).then(function () { mm.close(); PW.done(T('Resolved')); }).catch(K.fail); }); }) : PW.state('resolved'); }}]})));
        PW.after();
      }).catch(K.fail);
    }
    load();
  };

  H.claims = function (m) {
    m.appendChild(PW.title(T('Claims'), T('Lost, damaged and late parcel claims. Admins decide.')));
    PW.get('claims').then(function (rows) {
      PW.claimList(m, rows, PW.isAdmin() ? function (c) {
        var dec = K.select([['approve', T('Approve')], ['partial', T('Approve a lower amount')], ['reject', T('Reject')]], 'approve'), amt = K.input({type: 'number', value: c.amount, min: 0}), note = K.input({});
        PW.form('Decide claim', [{key: 'decision', label: 'Decision', el: dec}, {key: 'amount', label: 'Amount to pay', el: amt}, {key: 'note', label: 'Note to the customer', el: note}], 'Save decision', function (v, mm) {
          PW.post('claim/decide', {id: c.id, decision: v.decision === 'partial' ? 'approve' : v.decision, note: v.note, amount: v.decision === 'partial' ? v.amount : ''}).then(function () { mm.close(); PW.done(T('Decision saved')); }).catch(K.fail);
        });
      } : null);
      PW.after();
    }).catch(K.fail);
  };

  H.cash = function (m) {
    m.appendChild(PW.title(T('Cash on delivery'), T('Cash collected by drivers, remittances to verify, and payouts to shippers.')));
    Promise.all([PW.get('cod'), PW.get('cod/payouts')]).then(function (all) {
      var d = all[0], po = all[1];
      m.appendChild(h('div', {class: 'kpis'}, PW.kpi(T('Held by drivers'), PW.$(d.held_total), d.held.length + ' ' + T('parcels')), PW.kpi(T('Remittances to verify'), d.remittances.filter(function (r) { return r.status !== 'verified'; }).length, ''), PW.kpi(T('Payouts due'), PW.$(po.reduce(function (a, x) { return a + x.net; }, 0)), po.length + ' ' + T('shippers'))));
      m.appendChild(h('div', {class: 'grid cols-2'},
        K.card(T('Driver remittances'), K.table({rows: d.remittances, pageSize: 8, empty: T('None'), cols: [{key: 'driver', label: T('Driver')}, {key: 'created', label: T('Date'), render: function (r) { return PW.stamp(r.created); }}, {key: 'total', label: T('Total'), align: 'end', render: function (r) { return PW.$(r.total); }}, {key: 'status', label: T('Status'), render: function (r) { return PW.state(r.status); }},
          {key: 'id', label: '', noSort: true, render: function (r) { return r.status !== 'verified' ? K.btn(T('Verify'), 'primary', function () { PW.act(PW.post('cod/verify', {id: r.id}), T('Verified')); }) : null; }}]})),
        K.card(T('Payouts to shippers'), K.table({rows: po, pageSize: 8, empty: T('No COD waiting to be paid out'), cols: [{key: 'name', label: T('Shipper'), render: function (p) { return h('div', null, h('b', null, p.name), h('small', null, p.company || '')); }}, {key: 'parcels', label: T('Parcels'), align: 'end'}, {key: 'cod', label: 'COD', align: 'end', render: function (p) { return PW.$(p.cod); }}, {key: 'fees', label: T('Fees'), align: 'end', render: function (p) { return PW.$(p.fees); }}, {key: 'net', label: T('Net'), align: 'end', render: function (p) { return h('b', null, PW.$(p.net)); }},
          {key: 'customer_id', label: '', noSort: true, render: function (p) { return K.btn(T('Pay out'), 'ghost', function () { PW.act(PW.post('cod/payout', {customer: p.customer_id}), T('Paid out')); }); }}]}))));
      m.appendChild(K.card(T('Cash held by drivers'), K.table({rows: d.held, pageSize: 8, empty: T('No cash held'), cols: [{key: 'waybill', label: T('Waybill')}, {key: 'recipient_name', label: T('Recipient')}, {key: 'amount', label: T('Amount'), align: 'end', render: function (r) { return PW.$(r.amount); }}, {key: 'collected_at', label: T('Collected'), render: function (r) { return PW.stamp(r.collected_at); }}]})));
      PW.after();
    }).catch(K.fail);
  };

  H.invoices = function (m) {
    var period = K.input({type: 'month', value: K.today().slice(0, 7)});
    m.appendChild(PW.title(T('Invoices'), T('Monthly statements for account customers.'), h('div', {class: 'row'}, period, K.btn(T('Generate invoices'), 'primary', function () { PW.post('invoices/generate', {period: period.value}).then(function (r) { PW.done(T('Invoices created') + ': ' + (r.created !== undefined ? r.created : '')); }).catch(K.fail); }, 'plus'))));
    PW.get('invoices').then(function (rows) { PW.invoiceList(m, rows); PW.after(); }).catch(K.fail);
  };
  H.invoice = PW.invoiceDoc;

  H.network = function (m) {
    m.appendChild(PW.title(T('Network'), T('Hubs and stations with the parcels they hold right now.')));
    PW.get('network').then(function (rows) {
      m.appendChild(h('div', {class: 'grid cols-3'}, rows.map(function (b) {
        return K.card(b.name, h('div', {class: 'grid'}, h('div', {class: 'row'}, h('span', {class: 'pill'}, T(b.kind)), h('small', {class: 'muted'}, b.city + ', ' + b.region)),
          h('div', {class: 'facts'}, [[T('At origin'), b.at_origin], [T('At destination'), b.at_dest], [T('Out for delivery'), b.out], [T('Drivers'), b.drivers], [T('Vehicles'), b.vehicles], [T('Pickup slots'), b.pickup_slot_capacity]].map(function (f) { return h('div', {class: 'fact'}, h('small', null, f[0]), h('b', null, f[1])); }))));
      })));
      PW.after();
    }).catch(K.fail);
  };

  H.messages = function (m) {
    var cid = PW.arg(2);
    m.appendChild(PW.title(T('Messages'), T('Conversations with customers.')));
    PW.get('inbox').then(function (rows) {
      var left = K.card(T('Inbox'), h('div', {class: 'list'}, rows.map(function (r) { return h('a', {class: 'item', href: '#/h/messages/' + r.id, style: String(r.id) === cid ? {outline: '2px solid var(--accent)'} : null}, K.avatar(r.name, 34), h('div', {class: 'grow'}, h('b', null, r.name), h('small', null, (r.last_body || '').slice(0, 48))), r.unread ? h('span', {class: 'count2'}, r.unread) : null); })));
      var right = h('div');
      m.appendChild(h('div', {class: 'grid cols-2-1', style: {gridTemplateColumns: 'minmax(0,1fr) 2fr'}}, left, right));
      if (cid) PW.thread(right, cid); else right.appendChild(K.card('', PW.empty('chat', T('Choose a conversation'))));
      PW.after();
    }).catch(K.fail);
  };
  H.alerts = PW.alerts;

  /* admin */
  H.reports = function (m) {
    m.appendChild(PW.title(T('Reports'), T('Service mix, SLA, driver results and top customers.')));
    PW.get('reports').then(function (d) {
      m.appendChild(h('div', {class: 'grid cols-3'}, K.card(T('Shipments by service'), K.donut(d.by_service.map(function (x, i) { return {label: x.label, value: x.value, color: PAL[i % 8]}; }))), K.card(T('Shipments by zone'), PW.barRows(d.by_zone.map(function (x, i) { return {label: x.label, value: x.value, color: PAL[i % 8]}; }))), K.card(T('Failed attempts by reason'), PW.barRows(d.fails.map(function (x) { return {label: T(x.label), value: x.value, color: '#DC291E'}; })))));
      m.appendChild(h('div', {class: 'grid cols-2', style: {marginTop: '16px'}}, K.card(T('Revenue by month'), PW.barRows(d.revenue.map(function (x) { return {label: x.label, value: x.value, color: '#191919'}; }))),
        K.card(T('On-time delivery by service'), K.table({rows: d.sla, cols: [{key: 'service', label: T('Service')}, {key: 'delivered', label: T('Delivered'), align: 'end'}, {key: 'on_time', label: T('On time'), align: 'end'}, {key: 'on_time_pct', label: '%', align: 'end', render: function (x) { return PW.pct(x.on_time_pct); }}]}))));
      m.appendChild(h('div', {class: 'grid cols-2', style: {marginTop: '16px'}}, K.card(T('Drivers'), K.table({rows: d.drivers, pageSize: 10, cols: [{key: 'driver', label: T('Driver')}, {key: 'delivered', label: T('Delivered'), align: 'end'}, {key: 'failed', label: T('Failed'), align: 'end'}, {key: 'success_pct', label: T('Success'), align: 'end', render: function (x) { return PW.pct(x.success_pct); }}]})),
        K.card(T('Top customers'), K.table({rows: d.top, pageSize: 10, cols: [{key: 'customer', label: T('Customer'), render: function (x) { return h('div', null, h('b', null, x.customer), h('small', null, x.company || '')); }}, {key: 'shipments', label: T('Shipments'), align: 'end'}, {key: 'revenue', label: T('Revenue'), align: 'end', render: function (x) { return PW.$(x.revenue); }}]}))));
      PW.after();
    }).catch(K.fail);
  };
  H.people = function (m) {
    m.appendChild(PW.title(T('People'), T('Staff, drivers and customers. Set credit limits for account customers.')));
    PW.get('people').then(function (rows) {
      m.appendChild(K.card('', K.table({rows: rows, pageSize: 12, search: true, cols: [
        {key: 'name', label: T('Name'), render: function (p) { return h('div', {class: 'cell'}, K.avatar(p.name, 32), h('div', null, h('b', null, p.name), h('small', null, p.company || p.title))); }}, {key: 'role', label: T('Role'), render: function (p) { return T(p.role); }}, {key: 'phone', label: T('Phone')},
        {key: 'account_type', label: T('Account'), render: function (p) { return p.role === 'customer' ? T(p.account_type) : '-'; }}, {key: 'credit_limit', label: T('Credit limit'), align: 'end', render: function (p) { return p.role === 'customer' && p.account_type === 'account' ? PW.$(p.credit_limit) : '-'; }},
        {key: 'active', label: T('Status'), render: function (p) { return PW.state(p.active ? 'active' : 'void'); }},
        {key: 'id', label: '', noSort: true, render: function (p) { return h('div', {class: 'row'}, p.role === 'customer' ? K.btn(T('Credit'), 'ghost', function () { var lim = K.input({type: 'number', value: p.credit_limit}), acc = K.input({type: 'checkbox', checked: p.account_type === 'account'}); PW.form('Credit and account', [{key: 'limit', label: 'Credit limit', el: lim}, {key: 'account', label: 'Monthly account customer', el: acc}], 'Save', function (v, mm) { PW.post('people/credit', {id: p.id, limit: v.limit, account: v.account}).then(function () { mm.close(); PW.done(T('Saved')); }).catch(K.fail); }); }) : null, K.btn(p.active ? T('Deactivate') : T('Activate'), 'ghost', function () { PW.act(PW.post('people/active', {id: p.id, active: !p.active}), T('Saved')); })); }}]})));
      PW.after();
    }).catch(K.fail);
  };
  H.rates = function (m) {
    m.appendChild(PW.title(T('Rates and promos'), T('Rate cards per service and zone, promo codes and holidays.'), K.btn(T('New promo code'), 'primary', function () { promoForm(); }, 'plus')));
    PW.get('rates').then(function (d) {
      m.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Rate cards'), K.table({rows: d.cards, pageSize: 16, cols: [{key: 'service', label: T('Service')}, {key: 'zone', label: T('Zone'), align: 'end'}, {key: 'base', label: T('Base rate'), align: 'end', render: function (c) { return PW.$(c.base); }}, {key: 'per_half_kg', label: T('Per extra 0.5 kg'), align: 'end', render: function (c) { return PW.$(c.per_half_kg); }},
        {key: 'id', label: '', noSort: true, render: function (c) { return K.btn(T('Edit'), 'ghost', function () { var b = K.input({type: 'number', step: 'any', value: c.base}), p = K.input({type: 'number', step: 'any', value: c.per_half_kg}); PW.form('Edit rate', [{key: 'base', label: 'Base rate', el: b}, {key: 'per_half', label: 'Per extra 0.5 kg', el: p}], 'Save', function (v, mm) { PW.post('rate/save', {id: c.id, base: v.base, per_half: v.per_half}).then(function () { mm.close(); PW.done(T('Saved')); }).catch(K.fail); }); }, 'edit'); }}]})),
        h('div', {class: 'grid'}, K.card(T('Services'), h('div', {class: 'list'}, d.services.map(function (s) { return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, s.name), h('small', null, T(s.note))), h('span', {class: 'pill'}, s.sla_days + ' ' + T('days')), h('span', {class: 'pill'}, 'x' + s.multiplier)); }))),
          K.card(T('Promo codes'), K.table({rows: d.promos, empty: T('None'), cols: [{key: 'code', label: T('Code'), render: function (p) { return PW.code(p.code); }}, {key: 'percent', label: '%', align: 'end'}, {key: 'valid_until', label: T('Valid until'), render: function (p) { return PW.day(p.valid_until); }}, {key: 'uses_left', label: T('Uses left'), align: 'end'}]})),
          K.card(T('Holidays'), h('div', {class: 'list'}, d.holidays.map(function (x) { return h('div', {class: 'item'}, h('b', null, PW.day(x.on_date)), h('div', {class: 'grow'}, x.name)); }))))));
      PW.after();
    }).catch(K.fail);
  };
  function promoForm() {
    var f = {code: K.input({}), percent: K.input({type: 'number', value: 10, min: 1, max: 50}), until: K.input({type: 'date', value: K.addDays(K.today(), 30)}), uses: K.input({type: 'number', value: 100})};
    PW.form('New promo code', [{key: 'code', label: 'Code', el: f.code}, {key: 'percent', label: 'Percent off', el: f.percent}, {key: 'valid_until', label: 'Valid until', el: f.until}, {key: 'uses', label: 'Uses', el: f.uses}], 'Create', function (v, mm) { PW.post('promo/save', v).then(function () { mm.close(); PW.done(T('Saved')); }).catch(K.fail); });
  }
  H.activity = function (m) {
    m.appendChild(PW.title(T('Activity log'), T('Everything staff did, newest first.')));
    PW.get('activity').then(function (rows) {
      m.appendChild(K.card('', K.table({rows: rows, pageSize: 15, search: true, cols: [{key: 'at', label: T('When'), render: function (a) { return PW.stamp(a.at); }}, {key: 'actor', label: T('Who')}, {key: 'action', label: T('Action'), render: function (a) { return T(a.action); }}, {key: 'subject', label: T('Subject')}, {key: 'detail', label: T('Detail')}]})));
      PW.after();
    }).catch(K.fail);
  };
})();
