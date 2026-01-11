-- Base de données : telecom_db

-- =====================================================
-- INDEXES POUR OPTIMISATION DES PERFORMANCES
-- =====================================================

-- Table des clients
CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    customer_name VARCHAR(100),
    msisdn VARCHAR(15) UNIQUE,  -- Numéro de téléphone mobile (unique)
    email VARCHAR(100),
    name VARCHAR(100),
    customer_type VARCHAR(50) DEFAULT 'standard',
    loyalty_months INT DEFAULT 0,
    subscription_type VARCHAR(20) CHECK (subscription_type IN ('postpaid', 'prepaid')),
    rate_plan_id INT,
    activation_date DATE,
    status VARCHAR(20) CHECK (status IN ('active', 'suspended', 'terminated')),
    region VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index sur customers pour les requêtes fréquentes
CREATE INDEX idx_customers_status ON customers(status);
CREATE INDEX idx_customers_msisdn ON customers(msisdn);
CREATE INDEX idx_customers_rate_plan ON customers(rate_plan_id);
CREATE INDEX idx_customers_region ON customers(region);

-- Table des plans tarifaires
CREATE TABLE rate_plans (
    rate_plan_id SERIAL PRIMARY KEY,
    plan_name VARCHAR(100),
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table des tarifs par type de service
CREATE TABLE product_rates (
    rate_id SERIAL PRIMARY KEY,
    rate_plan_id INT REFERENCES rate_plans(rate_plan_id) ON DELETE CASCADE,
    service_type VARCHAR(20) CHECK (service_type IN ('voice', 'sms', 'data')),
    unit_price DECIMAL(10, 4), -- Ex: 0.05 MAD per MB
    free_units INT DEFAULT 0,
    valid_from DATE DEFAULT CURRENT_DATE,
    valid_to DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(rate_plan_id, service_type, valid_from)
);

-- Index sur product_rates
CREATE INDEX idx_product_rates_plan ON product_rates(rate_plan_id);
CREATE INDEX idx_product_rates_service ON product_rates(service_type);

-- Table des événements notés (résultat du rating)
CREATE TABLE rated_usage (
    usage_id SERIAL PRIMARY KEY,
    record_id VARCHAR(255) UNIQUE,
    customer_id INT REFERENCES customers(customer_id) ON DELETE SET NULL,
    record_type VARCHAR(20),
    timestamp TIMESTAMP,
    caller_id VARCHAR(20),
    callee_id VARCHAR(20),
    sender_id VARCHAR(20),
    receiver_id VARCHAR(20),
    user_id VARCHAR(20),
    duration_sec INT,
    data_volume_mb DECIMAL(10, 2),
    charged_amount DECIMAL(10, 2),
    cost DECIMAL(10, 2),
    rating_status VARCHAR(20) CHECK (rating_status IN ('rated', 'error', 'unmatched')),
    rating_time TIMESTAMP,
    original_payload JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index sur rated_usage pour les requêtes de billing
CREATE INDEX idx_rated_usage_customer ON rated_usage(customer_id);
CREATE INDEX idx_rated_usage_status ON rated_usage(rating_status);
CREATE INDEX idx_rated_usage_timestamp ON rated_usage(timestamp);
CREATE INDEX idx_rated_usage_record_type ON rated_usage(record_type);

-- Table des remises/réductions
CREATE TABLE discounts (
    discount_id SERIAL PRIMARY KEY,
    customer_type VARCHAR(50),
    discount_type VARCHAR(20) CHECK (discount_type IN ('percentage', 'fixed')),
    discount_value DECIMAL(10, 2),
    min_loyalty_months INT DEFAULT 0,
    valid_from DATE,
    valid_to DATE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index sur discounts
CREATE INDEX idx_discounts_customer_type ON discounts(customer_type);
CREATE INDEX idx_discounts_active ON discounts(is_active);

-- Table des factures
CREATE TABLE invoices (
    invoice_id SERIAL PRIMARY KEY,
    customer_id INT REFERENCES customers(customer_id) ON DELETE SET NULL,
    invoice_number VARCHAR(50) UNIQUE NOT NULL,
    billing_period DATE NOT NULL,
    customer_name VARCHAR(100),
    email VARCHAR(100),
    subtotal DECIMAL(10, 2) DEFAULT 0,
    total_discount DECIMAL(10, 2) DEFAULT 0,
    net_amount DECIMAL(10, 2) DEFAULT 0,
    vat_amount DECIMAL(10, 2) DEFAULT 0,
    regulatory_fee DECIMAL(10, 2) DEFAULT 0,
    total_amount DECIMAL(10, 2) GENERATED ALWAYS AS (net_amount + vat_amount + regulatory_fee) STORED,
    services JSONB,
    invoice_date DATE NOT NULL,
    due_date DATE NOT NULL,
    paid_date DATE,
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'paid', 'overdue', 'cancelled')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index sur invoices
CREATE INDEX idx_invoices_customer ON invoices(customer_id);
CREATE INDEX idx_invoices_status ON invoices(status);
CREATE INDEX idx_invoices_billing_period ON invoices(billing_period);
CREATE INDEX idx_invoices_due_date ON invoices(due_date);

-- Table des paiements
CREATE TABLE payments (
    payment_id SERIAL PRIMARY KEY,
    invoice_id INT REFERENCES invoices(invoice_id) ON DELETE CASCADE,
    customer_id INT REFERENCES customers(customer_id) ON DELETE SET NULL,
    amount DECIMAL(10, 2) NOT NULL,
    payment_method VARCHAR(50) CHECK (payment_method IN ('cash', 'card', 'bank_transfer', 'mobile_money')),
    payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reference_number VARCHAR(100),
    status VARCHAR(20) DEFAULT 'completed' CHECK (status IN ('pending', 'completed', 'failed', 'refunded')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index sur payments
CREATE INDEX idx_payments_invoice ON payments(invoice_id);
CREATE INDEX idx_payments_customer ON payments(customer_id);

-- Table d'audit pour tracer les modifications
CREATE TABLE audit_log (
    audit_id SERIAL PRIMARY KEY,
    table_name VARCHAR(50) NOT NULL,
    record_id INT,
    action VARCHAR(20) CHECK (action IN ('INSERT', 'UPDATE', 'DELETE')),
    old_values JSONB,
    new_values JSONB,
    user_name VARCHAR(100),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index sur audit_log
CREATE INDEX idx_audit_table ON audit_log(table_name);
CREATE INDEX idx_audit_timestamp ON audit_log(timestamp);

-- Table pour les erreurs de médiation
CREATE TABLE mediation_errors (
    error_id SERIAL PRIMARY KEY,
    record_id VARCHAR(255),
    raw_data JSONB,
    error_type VARCHAR(100),
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP,
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'resolved', 'ignored'))
);

-- Index sur mediation_errors
CREATE INDEX idx_mediation_errors_status ON mediation_errors(status);
CREATE INDEX idx_mediation_errors_type ON mediation_errors(error_type);

-- Plans tarifaires (rate_plans)
INSERT INTO rate_plans (plan_name) VALUES
('Forfait Essentiel'),
('Forfait Illimité'),
('Forfait Data');

-- Tarifs (product_rates)
INSERT INTO product_rates (rate_plan_id, service_type, unit_price, free_units) VALUES
(1, 'voice', 0.01, 0),     -- 0.01 MAD/sec
(1, 'sms',   0.05, 0),     -- 0.05 MAD/sms
(1, 'data',  0.02, 100),   -- 0.02 MAD/MB + 100MB gratuits

(2, 'voice', 0.00, 999999), -- Appels illimités
(2, 'sms',   0.00, 999999), -- SMS illimités
(2, 'data',  0.01, 2048),   -- 2GB gratuits, puis 0.01 MAD/MB

(3, 'voice', 0.02, 0),
(3, 'sms',   0.10, 0),
(3, 'data',  0.01, 200);    -- 0.01 MAD/MB avec 200MB offerts

-- Insertion des remises par défaut
INSERT INTO discounts (customer_type, discount_type, discount_value, min_loyalty_months, valid_from, valid_to) VALUES
('premium', 'percentage', 10.00, 6, '2024-01-01', '2026-12-31'),
('enterprise', 'percentage', 15.00, 0, '2024-01-01', '2026-12-31'),
('standard', 'percentage', 0.00, 0, '2024-01-01', '2026-12-31'),
('premium', 'percentage', 15.00, 24, '2024-01-01', '2026-12-31'),  -- Loyalty bonus
('enterprise', 'percentage', 20.00, 12, '2024-01-01', '2026-12-31');  -- Loyalty bonus

-- Insertion de 1000 clients simulés
DO $$
BEGIN
  FOR i IN 1..1000 LOOP
    INSERT INTO customers (
        customer_name,
        msisdn,
        email,
        name,
        customer_type,
        loyalty_months,
        subscription_type,
        rate_plan_id,
        activation_date,
        status,
        region
    ) VALUES (
        'Client ' || i,
        '2126' || LPAD(i::TEXT, 8, '0'),
        'client' || i || '@telecom.ma',
        'Client ' || i,
        (ARRAY['standard', 'premium', 'enterprise'])[floor(random()*3 + 1)],
        floor(random() * 60)::INT,
        'postpaid',
        (SELECT rate_plan_id FROM rate_plans ORDER BY RANDOM() LIMIT 1),
        current_date - (RANDOM() * 1000)::INT,
        'active',
        (ARRAY['Tanger', 'Rabat', 'Casablanca', 'Fès', 'Al Hoceima', 'Oujda'])[floor(random()*6 + 1)]
    );
  END LOOP;
END;
$$;

-- =====================================================
-- VUES POUR REPORTING ET ANALYSES
-- =====================================================

-- Vue des revenus par région
CREATE VIEW v_revenue_by_region AS
SELECT 
    c.region,
    DATE_TRUNC('month', r.timestamp) AS month,
    r.record_type,
    COUNT(*) AS total_events,
    SUM(r.charged_amount) AS total_revenue
FROM rated_usage r
JOIN customers c ON r.customer_id = c.customer_id
WHERE r.rating_status = 'rated'
GROUP BY c.region, DATE_TRUNC('month', r.timestamp), r.record_type;

-- Vue des clients avec usage mensuel
CREATE VIEW v_customer_monthly_usage AS
SELECT 
    c.customer_id,
    c.customer_name,
    c.msisdn,
    c.customer_type,
    DATE_TRUNC('month', r.timestamp) AS month,
    SUM(CASE WHEN r.record_type = 'voice' THEN r.duration_sec ELSE 0 END) AS voice_seconds,
    COUNT(CASE WHEN r.record_type = 'sms' THEN 1 END) AS sms_count,
    SUM(CASE WHEN r.record_type = 'data' THEN r.data_volume_mb ELSE 0 END) AS data_mb,
    SUM(r.charged_amount) AS total_charges
FROM customers c
LEFT JOIN rated_usage r ON c.customer_id = r.customer_id
WHERE r.rating_status = 'rated'
GROUP BY c.customer_id, c.customer_name, c.msisdn, c.customer_type, DATE_TRUNC('month', r.timestamp);

-- Vue des factures impayées
CREATE VIEW v_overdue_invoices AS
SELECT 
    i.*,
    c.msisdn,
    CURRENT_DATE - i.due_date AS days_overdue
FROM invoices i
JOIN customers c ON i.customer_id = c.customer_id
WHERE i.status IN ('pending', 'overdue') 
  AND i.due_date < CURRENT_DATE;

-- Vue du taux d'erreur de médiation
CREATE VIEW v_mediation_error_rate AS
SELECT 
    DATE_TRUNC('day', created_at) AS day,
    error_type,
    COUNT(*) AS error_count,
    status
FROM mediation_errors
GROUP BY DATE_TRUNC('day', created_at), error_type, status;

-- =====================================================
-- FONCTIONS UTILITAIRES
-- =====================================================

-- Fonction pour calculer l'âge du client en mois
CREATE OR REPLACE FUNCTION get_customer_loyalty_months(p_customer_id INT)
RETURNS INT AS $$
DECLARE
    v_months INT;
BEGIN
    SELECT EXTRACT(YEAR FROM AGE(CURRENT_DATE, activation_date)) * 12 +
           EXTRACT(MONTH FROM AGE(CURRENT_DATE, activation_date))
    INTO v_months
    FROM customers
    WHERE customer_id = p_customer_id;
    
    RETURN COALESCE(v_months, 0);
END;
$$ LANGUAGE plpgsql;

-- Fonction pour obtenir le meilleur discount applicable
CREATE OR REPLACE FUNCTION get_best_discount(p_customer_type VARCHAR, p_loyalty_months INT)
RETURNS DECIMAL AS $$
DECLARE
    v_discount DECIMAL;
BEGIN
    SELECT MAX(discount_value)
    INTO v_discount
    FROM discounts
    WHERE customer_type = p_customer_type
      AND min_loyalty_months <= p_loyalty_months
      AND is_active = TRUE
      AND CURRENT_DATE BETWEEN valid_from AND COALESCE(valid_to, '9999-12-31');
    
    RETURN COALESCE(v_discount, 0);
END;
$$ LANGUAGE plpgsql;

-- =====================================================
-- TRIGGERS POUR MISE À JOUR AUTOMATIQUE
-- =====================================================

-- Trigger pour mettre à jour updated_at sur customers
CREATE OR REPLACE FUNCTION update_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_customers_updated_at
    BEFORE UPDATE ON customers
    FOR EACH ROW
    EXECUTE FUNCTION update_timestamp();

CREATE TRIGGER tr_invoices_updated_at
    BEFORE UPDATE ON invoices
    FOR EACH ROW
    EXECUTE FUNCTION update_timestamp();

-- Trigger pour marquer automatiquement les factures en retard
CREATE OR REPLACE FUNCTION check_overdue_invoices()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status = 'pending' AND NEW.due_date < CURRENT_DATE THEN
        NEW.status = 'overdue';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_check_overdue
    BEFORE INSERT OR UPDATE ON invoices
    FOR EACH ROW
    EXECUTE FUNCTION check_overdue_invoices();
