-- OLTP schema for the food-delivery platform (PostgreSQL 17).
-- The Postgres image applies this once, on an empty data directory,
-- from /docker-entrypoint-initdb.d (see docker-compose.yml).
--
-- Status values
--   stores.status:          open, closed, paused
--   orders.status:          placed, confirmed, preparing, ready,
--                           out_for_delivery, delivered, cancelled
--   drivers.license_status: pending, valid, expired, suspended
--   drivers.status:         offline, available, on_delivery
--   deliveries.status:      assigned, picked_up, delivered, cancelled
--
-- created_at and updated_at default to now() on insert. Delivery event
-- timestamps stay null until that event happens. Writers set updated_at
-- on update; there is no trigger.

BEGIN;

CREATE TABLE customers (
    customer_id bigint GENERATED ALWAYS AS IDENTITY,
    name        text        NOT NULL,
    email       text        NOT NULL,
    phone       text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email)
);

CREATE TABLE addresses (
    address_id    bigint GENERATED ALWAYS AS IDENTITY,
    street        text NOT NULL,
    number        text NOT NULL,
    neighbourhood text NOT NULL,
    city          text NOT NULL,
    state         text NOT NULL,
    zip_code      text NOT NULL,
    CONSTRAINT pk_addresses PRIMARY KEY (address_id)
);

CREATE TABLE customer_addresses (
    customer_id bigint  NOT NULL,
    address_id  bigint  NOT NULL,
    label       text,
    is_default  boolean NOT NULL DEFAULT false,
    CONSTRAINT pk_customer_addresses PRIMARY KEY (customer_id, address_id),
    CONSTRAINT fk_customer_addresses_customer_id
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT fk_customer_addresses_address_id
        FOREIGN KEY (address_id) REFERENCES addresses (address_id)
);

CREATE TABLE categories (
    category_id bigint GENERATED ALWAYS AS IDENTITY,
    name        text NOT NULL,
    CONSTRAINT pk_categories PRIMARY KEY (category_id)
);

CREATE TABLE stores (
    store_id   bigint GENERATED ALWAYS AS IDENTITY,
    name       text        NOT NULL,
    address_id bigint      NOT NULL,
    area       text        NOT NULL,
    status     text        NOT NULL DEFAULT 'open',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_stores PRIMARY KEY (store_id),
    CONSTRAINT fk_stores_address_id
        FOREIGN KEY (address_id) REFERENCES addresses (address_id),
    CONSTRAINT chk_stores_status
        CHECK (status IN ('open', 'closed', 'paused'))
);

CREATE TABLE products (
    product_id   bigint GENERATED ALWAYS AS IDENTITY,
    store_id     bigint        NOT NULL,
    category_id  bigint        NOT NULL,
    name         text          NOT NULL,
    price        numeric(10, 2) NOT NULL,
    is_available boolean       NOT NULL DEFAULT true,
    created_at   timestamptz   NOT NULL DEFAULT now(),
    updated_at   timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT fk_products_store_id
        FOREIGN KEY (store_id) REFERENCES stores (store_id),
    CONSTRAINT fk_products_category_id
        FOREIGN KEY (category_id) REFERENCES categories (category_id),
    CONSTRAINT chk_products_price CHECK (price >= 0)
);

CREATE TABLE drivers (
    driver_id      bigint GENERATED ALWAYS AS IDENTITY,
    name           text        NOT NULL,
    license_status text        NOT NULL DEFAULT 'pending',
    status         text        NOT NULL DEFAULT 'offline',
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_drivers PRIMARY KEY (driver_id),
    CONSTRAINT chk_drivers_license_status
        CHECK (license_status IN ('pending', 'valid', 'expired', 'suspended')),
    CONSTRAINT chk_drivers_status
        CHECK (status IN ('offline', 'available', 'on_delivery'))
);

CREATE TABLE orders (
    order_id             bigint GENERATED ALWAYS AS IDENTITY,
    customer_id          bigint        NOT NULL,
    store_id             bigint        NOT NULL,
    delivery_address_id  bigint        NOT NULL,
    status               text          NOT NULL DEFAULT 'placed',
    subtotal             numeric(10, 2) NOT NULL,
    delivery_fee         numeric(10, 2) NOT NULL,
    total                numeric(10, 2) NOT NULL,
    created_at           timestamptz   NOT NULL DEFAULT now(),
    updated_at           timestamptz   NOT NULL DEFAULT now(),
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer_id
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT fk_orders_store_id
        FOREIGN KEY (store_id) REFERENCES stores (store_id),
    CONSTRAINT fk_orders_delivery_address_id
        FOREIGN KEY (delivery_address_id) REFERENCES addresses (address_id),
    CONSTRAINT chk_orders_status
        CHECK (status IN (
            'placed',
            'confirmed',
            'preparing',
            'ready',
            'out_for_delivery',
            'delivered',
            'cancelled'
        )),
    CONSTRAINT chk_orders_amounts
        CHECK (total = subtotal + delivery_fee),
    CONSTRAINT chk_orders_nonnegative_amounts
        CHECK (subtotal >= 0 AND delivery_fee >= 0 AND total >= 0)
);

CREATE TABLE deliveries (
    delivery_id  bigint GENERATED ALWAYS AS IDENTITY,
    order_id     bigint      NOT NULL,
    driver_id    bigint     NULL,
    status       text        NOT NULL DEFAULT 'pending',
    assigned_at  timestamptz,
    picked_up_at timestamptz,
    delivered_at timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_deliveries PRIMARY KEY (delivery_id),
    CONSTRAINT uq_deliveries_order_id UNIQUE (order_id),
    CONSTRAINT fk_deliveries_order_id
        FOREIGN KEY (order_id) REFERENCES orders (order_id),
    CONSTRAINT fk_deliveries_driver_id
        FOREIGN KEY (driver_id) REFERENCES drivers (driver_id),
    CONSTRAINT chk_deliveries_status
        CHECK (status IN ('assigned', 'picked_up', 'delivered', 'cancelled','pending'))
);

CREATE TABLE order_items (
    order_item_id bigint GENERATED ALWAYS AS IDENTITY,
    order_id      bigint        NOT NULL,
    product_id    bigint        NOT NULL,
    quantity      integer       NOT NULL,
    unit_price    numeric(10, 2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_item_id),
    CONSTRAINT fk_order_items_order_id
        FOREIGN KEY (order_id) REFERENCES orders (order_id),
    CONSTRAINT fk_order_items_product_id
        FOREIGN KEY (product_id) REFERENCES products (product_id),
    CONSTRAINT chk_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT chk_order_items_unit_price CHECK (unit_price >= 0)
);

-- Foreign-key indexes. Postgres does not create these itself.
-- pk_customer_addresses already indexes customer_addresses.customer_id.
-- uq_deliveries_order_id already indexes deliveries.order_id.
CREATE INDEX idx_customer_addresses_address_id
    ON customer_addresses (address_id);

CREATE UNIQUE INDEX uq_customer_addresses_one_default
    ON customer_addresses (customer_id)
    WHERE is_default;

CREATE INDEX idx_stores_address_id ON stores (address_id);

CREATE INDEX idx_products_store_id ON products (store_id);
CREATE INDEX idx_products_category_id ON products (category_id);

CREATE INDEX idx_orders_customer_id ON orders (customer_id);
CREATE INDEX idx_orders_store_id ON orders (store_id);
CREATE INDEX idx_orders_delivery_address_id ON orders (delivery_address_id);

CREATE INDEX idx_deliveries_driver_id ON deliveries (driver_id);

CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_product_id ON order_items (product_id);

COMMIT;
