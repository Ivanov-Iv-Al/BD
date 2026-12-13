-- Справочник тарифных планов
CREATE TABLE tariff_plans (
    tariff_id SERIAL PRIMARY KEY,
    tariff_name VARCHAR(100) NOT NULL UNIQUE,
    monthly_fee NUMERIC(10, 2) NOT NULL CHECK (monthly_fee >= 0),
    included_minutes INTEGER NOT NULL DEFAULT 0 CHECK (included_minutes >= 0),
    included_gb NUMERIC(6, 2) NOT NULL DEFAULT 0 CHECK (included_gb >= 0),
    included_sms INTEGER NOT NULL DEFAULT 0 CHECK (included_sms >= 0),
    extra_minute_price NUMERIC(6, 2) NOT NULL DEFAULT 1.50 CHECK (extra_minute_price >= 0),
    extra_mb_price NUMERIC(6, 2) NOT NULL DEFAULT 0.15 CHECK (extra_mb_price >= 0),
    extra_sms_price NUMERIC(6, 2) NOT NULL DEFAULT 2.00 CHECK (extra_sms_price >= 0),
    is_archive BOOLEAN NOT NULL DEFAULT FALSE
);

-- Справочник роуминговых зон
CREATE TABLE roaming_zones (
    zone_id SERIAL PRIMARY KEY,
    zone_name VARCHAR(100) NOT NULL UNIQUE,
    rate_multiplier NUMERIC(4, 2) NOT NULL DEFAULT 1.00 CHECK (rate_multiplier > 0)
);

-- Абоненты
CREATE TABLE subscribers (
    subscriber_id SERIAL PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    passport_number VARCHAR(20) NOT NULL UNIQUE,
    tariff_id INTEGER NOT NULL REFERENCES tariff_plans(tariff_id) ON DELETE RESTRICT,
    balance NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'blocked', 'suspended')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- SIM-карты и номера
CREATE TABLE sim_cards (
    sim_id SERIAL PRIMARY KEY,
    subscriber_id INTEGER NOT NULL REFERENCES subscribers(subscriber_id) ON DELETE CASCADE,
    iccid VARCHAR(20) NOT NULL UNIQUE,
    imsi VARCHAR(15) NOT NULL UNIQUE,
    msisdn VARCHAR(15) NOT NULL UNIQUE,
    sim_type VARCHAR(10) NOT NULL DEFAULT 'physical'
        CHECK (sim_type IN ('physical', 'esim')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    activated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Детализация услуг связи (CDR)
CREATE TABLE cdr_records (
    cdr_id BIGSERIAL PRIMARY KEY,
    sim_id INTEGER NOT NULL REFERENCES sim_cards(sim_id) ON DELETE CASCADE,
    zone_id INTEGER NOT NULL REFERENCES roaming_zones(zone_id) ON DELETE RESTRICT,
    service_type VARCHAR(10) NOT NULL CHECK (service_type IN ('voice', 'data', 'sms')),
    target_msisdn VARCHAR(15),
    started_at TIMESTAMP NOT NULL,
    duration_sec INTEGER NOT NULL DEFAULT 0 CHECK (duration_sec >= 0),
    data_volume_mb NUMERIC(10, 3) NOT NULL DEFAULT 0 CHECK (data_volume_mb >= 0),
    cost NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (cost >= 0)
);

-- Финансовые транзакции
CREATE TABLE transactions (
    transaction_id BIGSERIAL PRIMARY KEY,
    subscriber_id INTEGER NOT NULL REFERENCES subscribers(subscriber_id) ON DELETE CASCADE,
    tx_type VARCHAR(20) NOT NULL
        CHECK (tx_type IN ('topup', 'monthly_fee', 'usage_charge', 'refund')),
    amount NUMERIC(10, 2) NOT NULL CHECK (amount > 0),
    payment_method VARCHAR(30),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Ежемесячные расчётные счета
CREATE TABLE invoices (
    invoice_id SERIAL PRIMARY KEY,
    subscriber_id INTEGER NOT NULL REFERENCES subscribers(subscriber_id) ON DELETE CASCADE,
    billing_period DATE NOT NULL,
    total_minutes INTEGER NOT NULL DEFAULT 0 CHECK (total_minutes >= 0),
    total_data_mb NUMERIC(12, 3) NOT NULL DEFAULT 0 CHECK (total_data_mb >= 0),
    total_sms INTEGER NOT NULL DEFAULT 0 CHECK (total_sms >= 0),
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    is_paid BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (subscriber_id, billing_period)
);

-- Индексы для ускорения аналитических запросов
CREATE INDEX idx_subscribers_tariff ON subscribers(tariff_id);
CREATE INDEX idx_sim_cards_subscriber ON sim_cards(subscriber_id);
CREATE INDEX idx_cdr_sim_started ON cdr_records(sim_id, started_at);
CREATE INDEX idx_cdr_service_type ON cdr_records(service_type);
CREATE INDEX idx_transactions_sub_date ON transactions(subscriber_id, created_at);
CREATE INDEX idx_invoices_period ON invoices(billing_period);
