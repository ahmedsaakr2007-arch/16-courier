-- ParcelWay data tier (SQLite). Money is EGP.
PRAGMA foreign_keys = ON;

CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE branches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    region TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'station' CHECK (kind IN ('hub','station')),
    pickup_slot_capacity INTEGER NOT NULL DEFAULT 6,
    lat REAL NOT NULL DEFAULT 0,
    lon REAL NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('customer','driver','hub','admin')),
    title TEXT NOT NULL DEFAULT '',
    color TEXT NOT NULL DEFAULT '#D40511',
    email TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '',
    account_type TEXT NOT NULL DEFAULT 'cash' CHECK (account_type IN ('cash','account')),
    credit_limit REAL NOT NULL DEFAULT 0,
    branch_id INTEGER REFERENCES branches(id),
    vehicle_id INTEGER,
    active INTEGER NOT NULL DEFAULT 1,
    created TEXT NOT NULL
);

CREATE TABLE service_levels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    sla_days INTEGER NOT NULL,
    cutoff_hour INTEGER NOT NULL DEFAULT 18,
    multiplier REAL NOT NULL DEFAULT 1,
    note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE rate_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    service_id INTEGER NOT NULL REFERENCES service_levels(id),
    zone INTEGER NOT NULL CHECK (zone BETWEEN 1 AND 4),
    base REAL NOT NULL,
    per_half_kg REAL NOT NULL,
    UNIQUE (service_id, zone)
);

CREATE TABLE holidays (
    on_date TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE promo_codes (
    code TEXT PRIMARY KEY,
    percent REAL NOT NULL,
    valid_until TEXT NOT NULL,
    uses_left INTEGER NOT NULL DEFAULT 100
);

CREATE TABLE addresses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    label TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    street TEXT NOT NULL,
    city TEXT NOT NULL,
    region TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE vehicles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plate TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL CHECK (kind IN ('bike','van','truck')),
    capacity_kg REAL NOT NULL,
    branch_id INTEGER REFERENCES branches(id),
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE shipments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    waybill TEXT NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES users(id),
    service_id INTEGER NOT NULL REFERENCES service_levels(id),
    sender_name TEXT NOT NULL,
    sender_phone TEXT NOT NULL DEFAULT '',
    sender_street TEXT NOT NULL,
    sender_city TEXT NOT NULL,
    sender_region TEXT NOT NULL,
    recipient_name TEXT NOT NULL,
    recipient_phone TEXT NOT NULL DEFAULT '',
    recipient_street TEXT NOT NULL,
    recipient_city TEXT NOT NULL,
    recipient_region TEXT NOT NULL,
    origin_branch_id INTEGER NOT NULL REFERENCES branches(id),
    dest_branch_id INTEGER NOT NULL REFERENCES branches(id),
    zone INTEGER NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    description TEXT NOT NULL DEFAULT '',
    pieces INTEGER NOT NULL DEFAULT 1,
    actual_kg REAL NOT NULL,
    volumetric_kg REAL NOT NULL DEFAULT 0,
    chargeable_kg REAL NOT NULL,
    declared_value REAL NOT NULL DEFAULT 0,
    cod_amount REAL NOT NULL DEFAULT 0,
    fragile INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'created' CHECK (status IN ('created','picked_up','at_origin_hub','in_transit','at_dest_hub','out_for_delivery','delivered','failed_attempt','returned','on_hold','cancelled')),
    created TEXT NOT NULL,
    eta TEXT NOT NULL,
    delivered_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    otp TEXT NOT NULL DEFAULT '',
    return_of INTEGER REFERENCES shipments(id),
    hold_reason TEXT NOT NULL DEFAULT '',
    promo TEXT NOT NULL DEFAULT '',
    price_base REAL NOT NULL DEFAULT 0,
    price_fuel REAL NOT NULL DEFAULT 0,
    price_extras REAL NOT NULL DEFAULT 0,
    price_discount REAL NOT NULL DEFAULT 0,
    price_tax REAL NOT NULL DEFAULT 0,
    price_total REAL NOT NULL DEFAULT 0,
    paid INTEGER NOT NULL DEFAULT 0,
    invoice_id INTEGER,
    signed_by TEXT NOT NULL DEFAULT '',
    pod_note TEXT NOT NULL DEFAULT '',
    reschedule_for TEXT NOT NULL DEFAULT '',
    late INTEGER NOT NULL DEFAULT 0,
    last_scan TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_shipments_customer ON shipments(customer_id);
CREATE INDEX idx_shipments_status ON shipments(status);

CREATE TABLE parcels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    piece_no INTEGER NOT NULL,
    barcode TEXT NOT NULL UNIQUE,
    length_cm REAL NOT NULL,
    width_cm REAL NOT NULL,
    height_cm REAL NOT NULL,
    kg REAL NOT NULL
);

CREATE TABLE tracking_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    at TEXT NOT NULL,
    status TEXT NOT NULL,
    title TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    branch_id INTEGER REFERENCES branches(id),
    actor_id INTEGER REFERENCES users(id),
    lat REAL,
    lon REAL
);
CREATE INDEX idx_events_shipment ON tracking_events(shipment_id, at);

CREATE TABLE pickups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES users(id),
    branch_id INTEGER NOT NULL REFERENCES branches(id),
    on_date TEXT NOT NULL,
    slot TEXT NOT NULL CHECK (slot IN ('09-12','12-15','15-18')),
    street TEXT NOT NULL,
    city TEXT NOT NULL,
    parcels INTEGER NOT NULL DEFAULT 1,
    note TEXT NOT NULL DEFAULT '',
    driver_id INTEGER REFERENCES users(id),
    status TEXT NOT NULL DEFAULT 'requested' CHECK (status IN ('requested','assigned','collected','cancelled','missed')),
    created TEXT NOT NULL
);

CREATE TABLE pickup_shipments (
    pickup_id INTEGER NOT NULL REFERENCES pickups(id) ON DELETE CASCADE,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    PRIMARY KEY (pickup_id, shipment_id)
);

CREATE TABLE manifests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    from_branch_id INTEGER NOT NULL REFERENCES branches(id),
    to_branch_id INTEGER NOT NULL REFERENCES branches(id),
    vehicle_id INTEGER REFERENCES vehicles(id),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','sealed','departed','arrived')),
    created TEXT NOT NULL,
    sealed_at TEXT,
    arrived_at TEXT,
    created_by INTEGER REFERENCES users(id)
);

CREATE TABLE manifest_items (
    manifest_id INTEGER NOT NULL REFERENCES manifests(id) ON DELETE CASCADE,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    PRIMARY KEY (manifest_id, shipment_id)
);

CREATE TABLE routes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    driver_id INTEGER NOT NULL REFERENCES users(id),
    branch_id INTEGER NOT NULL REFERENCES branches(id),
    vehicle_id INTEGER REFERENCES vehicles(id),
    on_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'planned' CHECK (status IN ('planned','started','closed')),
    started_at TEXT,
    closed_at TEXT,
    km REAL NOT NULL DEFAULT 0
);

CREATE TABLE route_stops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL REFERENCES routes(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('delivery','pickup')),
    shipment_id INTEGER REFERENCES shipments(id),
    pickup_id INTEGER REFERENCES pickups(id),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','done','failed','skipped')),
    done_at TEXT
);

CREATE TABLE delivery_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    driver_id INTEGER NOT NULL REFERENCES users(id),
    at TEXT NOT NULL,
    number INTEGER NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('delivered','failed')),
    reason TEXT NOT NULL DEFAULT '',
    receiver TEXT NOT NULL DEFAULT '',
    otp_used INTEGER NOT NULL DEFAULT 0,
    cod_collected REAL NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE cod_collections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL UNIQUE REFERENCES shipments(id),
    driver_id INTEGER NOT NULL REFERENCES users(id),
    amount REAL NOT NULL,
    collected_at TEXT NOT NULL,
    remittance_id INTEGER
);

CREATE TABLE remittances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    driver_id INTEGER NOT NULL REFERENCES users(id),
    created TEXT NOT NULL,
    total REAL NOT NULL,
    items INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'handed' CHECK (status IN ('handed','verified','paid_out')),
    verified_by INTEGER REFERENCES users(id)
);

CREATE TABLE claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL UNIQUE REFERENCES shipments(id),
    customer_id INTEGER NOT NULL REFERENCES users(id),
    kind TEXT NOT NULL CHECK (kind IN ('lost','damaged','delay')),
    amount REAL NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','investigating','approved','rejected','paid')),
    created TEXT NOT NULL,
    decided_by INTEGER REFERENCES users(id),
    decision_note TEXT NOT NULL DEFAULT '',
    paid_amount REAL NOT NULL DEFAULT 0
);

CREATE TABLE exceptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('late','stuck','failed','damaged','address','refused','lost')),
    opened TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved')),
    owner_id INTEGER REFERENCES users(id),
    note TEXT NOT NULL DEFAULT '',
    resolved TEXT
);

CREATE TABLE address_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    requested_by INTEGER NOT NULL REFERENCES users(id),
    at TEXT NOT NULL,
    street TEXT NOT NULL,
    city TEXT NOT NULL,
    region TEXT NOT NULL,
    fee REAL NOT NULL DEFAULT 0
);

CREATE TABLE invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    number TEXT NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES users(id),
    kind TEXT NOT NULL DEFAULT 'monthly' CHECK (kind IN ('monthly','claim','cod')),
    period TEXT NOT NULL,
    issued TEXT NOT NULL,
    due TEXT NOT NULL,
    subtotal REAL NOT NULL,
    tax REAL NOT NULL,
    total REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','paid','void')),
    paid_on TEXT,
    method TEXT NOT NULL DEFAULT ''
);

CREATE TABLE invoice_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    shipment_id INTEGER REFERENCES shipments(id),
    description TEXT NOT NULL,
    amount REAL NOT NULL
);

CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES users(id),
    sender_id INTEGER NOT NULL REFERENCES users(id),
    shipment_id INTEGER REFERENCES shipments(id),
    body TEXT NOT NULL,
    created TEXT NOT NULL,
    read INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    link TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL,
    read INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE activity_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor_id INTEGER REFERENCES users(id),
    action TEXT NOT NULL,
    subject TEXT NOT NULL DEFAULT '',
    detail TEXT NOT NULL DEFAULT ''
);

CREATE TABLE watchlist (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, shipment_id)
);
