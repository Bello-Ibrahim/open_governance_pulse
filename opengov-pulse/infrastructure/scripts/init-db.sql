-- OpenGov Pulse Database Schema
-- Version: 1.0.0

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ===================
-- EXECUTIVE ARM: Budgets & Procurement
-- ===================

CREATE TABLE budgets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fiscal_year INT NOT NULL,
    ministry_code VARCHAR(20) NOT NULL,
    ministry_name VARCHAR(255) NOT NULL,
    allocated_amount DECIMAL(18,2) NOT NULL,
    spent_amount DECIMAL(18,2) DEFAULT 0,
    sector VARCHAR(50),
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE spending_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    budget_id UUID REFERENCES budgets(id) ON DELETE CASCADE,
    amount DECIMAL(18,2) NOT NULL,
    description TEXT,
    vendor_id UUID,
    category VARCHAR(100),
    spending_date DATE NOT NULL,
    source_document TEXT,
    approval_status VARCHAR(50) DEFAULT 'APPROVED',
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE vendors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    registration_number VARCHAR(100) UNIQUE,
    tax_id VARCHAR(50),
    address TEXT,
    contact_email VARCHAR(255),
    contact_phone VARCHAR(50),
    total_contracts INT DEFAULT 0,
    total_value DECIMAL(18,2) DEFAULT 0,
    performance_rating DECIMAL(3,2),
    flags JSONB DEFAULT '[]',
    is_blacklisted BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE procurements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tender_number VARCHAR(100) UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    ministry_code VARCHAR(20),
    ministry_name VARCHAR(255),
    estimated_value DECIMAL(18,2),
    contract_value DECIMAL(18,2),
    status VARCHAR(50) DEFAULT 'DRAFT',
    publication_date DATE,
    closing_date DATE,
    evaluation_date DATE,
    award_date DATE,
    completion_date DATE,
    bidders_count INT DEFAULT 0,
    winner_vendor_id UUID REFERENCES vendors(id),
    procurement_method VARCHAR(50),
    category VARCHAR(100),
    sector VARCHAR(50),
    documents JSONB DEFAULT '[]',
    anomaly_flags JSONB DEFAULT '[]',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE procurement_bids (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    procurement_id UUID REFERENCES procurements(id) ON DELETE CASCADE,
    vendor_id UUID REFERENCES vendors(id),
    bid_amount DECIMAL(18,2) NOT NULL,
    technical_score DECIMAL(5,2),
    financial_score DECIMAL(5,2),
    total_score DECIMAL(5,2),
    status VARCHAR(50) DEFAULT 'SUBMITTED',
    submitted_at TIMESTAMP DEFAULT NOW(),
    evaluated_at TIMESTAMP
);

-- ===================
-- LEGISLATIVE ARM
-- ===================

CREATE TABLE members_of_parliament (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    constituency VARCHAR(255),
    party VARCHAR(100),
    chamber VARCHAR(50),
    photo_url TEXT,
    bio TEXT,
    contact_email VARCHAR(255),
    contact_phone VARCHAR(50),
    social_media JSONB DEFAULT '{}',
    attendance_rate DECIMAL(5,2) DEFAULT 0,
    voting_participation_rate DECIMAL(5,2) DEFAULT 0,
    bills_sponsored INT DEFAULT 0,
    term_start DATE,
    term_end DATE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE bills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bill_number VARCHAR(50) UNIQUE NOT NULL,
    title TEXT NOT NULL,
    short_title VARCHAR(255),
    summary TEXT,
    full_text TEXT,
    sponsor_id UUID REFERENCES members_of_parliament(id),
    co_sponsors JSONB DEFAULT '[]',
    status VARCHAR(50) DEFAULT 'PROPOSED',
    introduced_date DATE,
    committee_date DATE,
    debate_date DATE,
    vote_date DATE,
    enacted_date DATE,
    last_action_date DATE,
    last_action TEXT,
    sector VARCHAR(50),
    tags JSONB DEFAULT '[]',
    documents JSONB DEFAULT '[]',
    public_comments_count INT DEFAULT 0,
    yes_votes INT DEFAULT 0,
    no_votes INT DEFAULT 0,
    abstain_votes INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE votes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bill_id UUID REFERENCES bills(id) ON DELETE CASCADE,
    member_id UUID REFERENCES members_of_parliament(id) ON DELETE CASCADE,
    vote VARCHAR(20) NOT NULL,
    vote_date TIMESTAMP,
    session_id VARCHAR(50),
    notes TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(bill_id, member_id)
);

CREATE TABLE bill_comments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bill_id UUID REFERENCES bills(id) ON DELETE CASCADE,
    author_name VARCHAR(255),
    author_email VARCHAR(255),
    author_region VARCHAR(100),
    comment_text TEXT NOT NULL,
    sentiment VARCHAR(20),
    is_approved BOOLEAN DEFAULT FALSE,
    is_featured BOOLEAN DEFAULT FALSE,
    likes_count INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE legislative_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_number VARCHAR(50) UNIQUE,
    chamber VARCHAR(50),
    session_date DATE NOT NULL,
    start_time TIME,
    end_time TIME,
    agenda TEXT,
    minutes TEXT,
    attendance_count INT DEFAULT 0,
    bills_discussed JSONB DEFAULT '[]',
    created_at TIMESTAMP DEFAULT NOW()
);

-- ===================
-- JUDICIAL ARM
-- ===================

CREATE TABLE courts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    court_type VARCHAR(50) NOT NULL,
    jurisdiction VARCHAR(255),
    location VARCHAR(255),
    address TEXT,
    contact_phone VARCHAR(50),
    contact_email VARCHAR(255),
    judges_count INT DEFAULT 0,
    avg_disposal_days DECIMAL(10,2),
    pending_cases INT DEFAULT 0,
    disposed_cases_ytd INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE judges (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    court_id UUID REFERENCES courts(id),
    designation VARCHAR(100),
    specialization VARCHAR(100),
    appointed_date DATE,
    cases_handled INT DEFAULT 0,
    avg_disposal_days DECIMAL(10,2),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_number VARCHAR(100) UNIQUE NOT NULL,
    court_id UUID REFERENCES courts(id),
    judge_id UUID REFERENCES judges(id),
    case_type VARCHAR(100) NOT NULL,
    title TEXT,
    filing_date DATE NOT NULL,
    status VARCHAR(50) DEFAULT 'PENDING',
    priority VARCHAR(20) DEFAULT 'NORMAL',
    last_hearing_date DATE,
    next_hearing_date DATE,
    decision_date DATE,
    days_pending INT GENERATED ALWAYS AS (
        CASE WHEN decision_date IS NULL
             THEN CURRENT_DATE - filing_date
             ELSE decision_date - filing_date
        END
    ) STORED,
    parties JSONB DEFAULT '{}',
    anonymized_summary TEXT,
    hearing_count INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE case_hearings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    hearing_date DATE NOT NULL,
    hearing_type VARCHAR(50),
    outcome VARCHAR(100),
    next_date DATE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE rulings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    ruling_date DATE NOT NULL,
    ruling_type VARCHAR(50),
    outcome VARCHAR(100),
    summary TEXT,
    full_text TEXT,
    full_text_url TEXT,
    precedent_flag BOOLEAN DEFAULT FALSE,
    topic_tags JSONB DEFAULT '[]',
    citations JSONB DEFAULT '[]',
    created_at TIMESTAMP DEFAULT NOW()
);

-- ===================
-- CITIZEN ENGAGEMENT
-- ===================

CREATE TABLE agencies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    category VARCHAR(100),
    parent_agency_code VARCHAR(20),
    contact_email VARCHAR(255),
    contact_phone VARCHAR(50),
    address TEXT,
    avg_resolution_days DECIMAL(10,2),
    satisfaction_rating DECIMAL(3,2),
    total_grievances INT DEFAULT 0,
    resolved_grievances INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE grievances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tracking_number VARCHAR(50) UNIQUE NOT NULL,
    agency_code VARCHAR(20) NOT NULL,
    agency_name VARCHAR(255),
    category VARCHAR(100) NOT NULL,
    subcategory VARCHAR(100),
    subject VARCHAR(255),
    description TEXT NOT NULL,
    status VARCHAR(50) DEFAULT 'SUBMITTED',
    priority VARCHAR(20) DEFAULT 'MEDIUM',
    submitted_at TIMESTAMP DEFAULT NOW(),
    acknowledged_at TIMESTAMP,
    assigned_at TIMESTAMP,
    resolved_at TIMESTAMP,
    closed_at TIMESTAMP,
    resolution_notes TEXT,
    satisfaction_rating INT CHECK (satisfaction_rating >= 1 AND satisfaction_rating <= 5),
    feedback_text TEXT,
    region VARCHAR(100),
    district VARCHAR(100),
    is_anonymous BOOLEAN DEFAULT FALSE,
    contact_email VARCHAR(255),
    contact_phone VARCHAR(50),
    attachments JSONB DEFAULT '[]',
    timeline JSONB DEFAULT '[]'
);

CREATE TABLE citizen_feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    survey_id VARCHAR(50),
    agency_code VARCHAR(20),
    service_type VARCHAR(100),
    service_date DATE,
    rating INT CHECK (rating >= 1 AND rating <= 5),
    feedback_text TEXT,
    categories JSONB DEFAULT '{}',
    region VARCHAR(100),
    district VARCHAR(100),
    is_verified BOOLEAN DEFAULT FALSE,
    submitted_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE whistleblower_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_number VARCHAR(50) UNIQUE NOT NULL,
    encrypted_content BYTEA NOT NULL,
    encryption_key_id VARCHAR(100),
    category VARCHAR(100),
    agency_code VARCHAR(20),
    severity VARCHAR(20) DEFAULT 'MEDIUM',
    status VARCHAR(50) DEFAULT 'RECEIVED',
    submitted_at TIMESTAMP DEFAULT NOW(),
    acknowledged_at TIMESTAMP,
    case_officer_id UUID,
    investigation_started_at TIMESTAMP,
    resolution_date DATE,
    resolution_summary TEXT,
    public_key_fingerprint VARCHAR(64),
    metadata JSONB DEFAULT '{}'
);

-- ===================
-- ANOMALY DETECTION
-- ===================

CREATE TABLE anomaly_alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_type VARCHAR(50) NOT NULL,
    entity_id UUID NOT NULL,
    entity_reference VARCHAR(255),
    anomaly_type VARCHAR(100) NOT NULL,
    severity VARCHAR(20) DEFAULT 'MEDIUM',
    confidence_score DECIMAL(5,4),
    description TEXT,
    details JSONB DEFAULT '{}',
    ai_explanation TEXT,
    detection_method VARCHAR(50),
    detected_at TIMESTAMP DEFAULT NOW(),
    is_reviewed BOOLEAN DEFAULT FALSE,
    is_false_positive BOOLEAN,
    reviewer_id VARCHAR(255),
    reviewed_at TIMESTAMP,
    review_notes TEXT,
    action_taken TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE anomaly_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rule_name VARCHAR(255) NOT NULL,
    rule_type VARCHAR(50) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    conditions JSONB NOT NULL,
    severity VARCHAR(20) DEFAULT 'MEDIUM',
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ===================
-- AUDIT & SECURITY
-- ===================

CREATE TABLE audit_log (
    id BIGSERIAL PRIMARY KEY,
    entity_type VARCHAR(100) NOT NULL,
    entity_id UUID,
    action VARCHAR(50) NOT NULL,
    actor_id VARCHAR(255),
    actor_type VARCHAR(50),
    actor_ip INET,
    user_agent TEXT,
    changes JSONB,
    previous_hash VARCHAR(64),
    current_hash VARCHAR(64),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key_hash VARCHAR(64) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    owner_email VARCHAR(255),
    owner_organization VARCHAR(255),
    permissions JSONB DEFAULT '["read"]',
    rate_limit INT DEFAULT 1000,
    is_active BOOLEAN DEFAULT TRUE,
    last_used_at TIMESTAMP,
    expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- ===================
-- INDEXES
-- ===================

CREATE INDEX idx_budgets_fiscal_year ON budgets(fiscal_year);
CREATE INDEX idx_budgets_ministry ON budgets(ministry_code);
CREATE INDEX idx_budgets_sector ON budgets(sector);
CREATE INDEX idx_spending_date ON spending_records(spending_date);
CREATE INDEX idx_spending_budget ON spending_records(budget_id);
CREATE INDEX idx_vendors_registration ON vendors(registration_number);
CREATE INDEX idx_procurements_status ON procurements(status);
CREATE INDEX idx_procurements_ministry ON procurements(ministry_code);
CREATE INDEX idx_procurements_dates ON procurements(publication_date, closing_date);
CREATE INDEX idx_mps_party ON members_of_parliament(party);
CREATE INDEX idx_mps_active ON members_of_parliament(is_active);
CREATE INDEX idx_bills_status ON bills(status);
CREATE INDEX idx_bills_sector ON bills(sector);
CREATE INDEX idx_bills_dates ON bills(introduced_date, vote_date);
CREATE INDEX idx_votes_bill ON votes(bill_id);
CREATE INDEX idx_votes_member ON votes(member_id);
CREATE INDEX idx_courts_type ON courts(court_type);
CREATE INDEX idx_cases_status ON cases(status);
CREATE INDEX idx_cases_court ON cases(court_id);
CREATE INDEX idx_cases_filing ON cases(filing_date);
CREATE INDEX idx_grievances_status ON grievances(status);
CREATE INDEX idx_grievances_agency ON grievances(agency_code);
CREATE INDEX idx_grievances_tracking ON grievances(tracking_number);
CREATE INDEX idx_anomalies_entity ON anomaly_alerts(entity_type, entity_id);
CREATE INDEX idx_anomalies_severity ON anomaly_alerts(severity, is_reviewed);
CREATE INDEX idx_anomalies_date ON anomaly_alerts(detected_at);
CREATE INDEX idx_audit_entity ON audit_log(entity_type, entity_id);
CREATE INDEX idx_audit_actor ON audit_log(actor_id);
CREATE INDEX idx_audit_date ON audit_log(created_at);

-- ===================
-- FUNCTIONS
-- ===================

CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION generate_tracking_number()
RETURNS TEXT AS $$
BEGIN
    RETURN 'GRV-' || TO_CHAR(NOW(), 'YYYYMMDD') || '-' ||
           LPAD(FLOOR(RANDOM() * 100000)::TEXT, 5, '0');
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION calculate_hash_chain()
RETURNS TRIGGER AS $$
DECLARE
    prev_hash VARCHAR(64);
BEGIN
    SELECT current_hash INTO prev_hash FROM audit_log
    ORDER BY id DESC LIMIT 1;

    NEW.previous_hash = COALESCE(prev_hash, 'GENESIS');
    NEW.current_hash = encode(
        digest(
            NEW.previous_hash || NEW.entity_type || COALESCE(NEW.entity_id::TEXT, '') ||
            NEW.action || COALESCE(NEW.actor_id, '') || NEW.created_at::TEXT,
            'sha256'
        ),
        'hex'
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ===================
-- TRIGGERS
-- ===================

CREATE TRIGGER update_budgets_timestamp BEFORE UPDATE ON budgets
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_vendors_timestamp BEFORE UPDATE ON vendors
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_procurements_timestamp BEFORE UPDATE ON procurements
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_mps_timestamp BEFORE UPDATE ON members_of_parliament
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_bills_timestamp BEFORE UPDATE ON bills
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_courts_timestamp BEFORE UPDATE ON courts
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_cases_timestamp BEFORE UPDATE ON cases
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER audit_hash_chain BEFORE INSERT ON audit_log
    FOR EACH ROW EXECUTE FUNCTION calculate_hash_chain();

-- ===================
-- SEED DATA
-- ===================

-- Sample Agencies
INSERT INTO agencies (code, name, category) VALUES
('MOF', 'Ministry of Finance', 'EXECUTIVE'),
('MOH', 'Ministry of Health', 'EXECUTIVE'),
('MOE', 'Ministry of Education', 'EXECUTIVE'),
('MOD', 'Ministry of Defense', 'EXECUTIVE'),
('MOI', 'Ministry of Infrastructure', 'EXECUTIVE'),
('MOJ', 'Ministry of Justice', 'EXECUTIVE'),
('PARL', 'Parliament', 'LEGISLATIVE'),
('SC', 'Supreme Court', 'JUDICIAL'),
('HC', 'High Court', 'JUDICIAL');

-- Sample Anomaly Rules
INSERT INTO anomaly_rules (rule_name, rule_type, entity_type, conditions, severity, description) VALUES
('Single Bidder Alert', 'RULE_BASED', 'PROCUREMENT',
 '{"bidders_count": {"operator": "<=", "value": 1}, "contract_value": {"operator": ">", "value": 1000000}}',
 'HIGH', 'Flag procurements with single bidder above threshold'),
('Over-Budget Contract', 'RULE_BASED', 'PROCUREMENT',
 '{"contract_over_estimate_pct": {"operator": ">", "value": 30}}',
 'HIGH', 'Contract value exceeds estimate by more than 30%'),
('Repeat Vendor Pattern', 'STATISTICAL', 'VENDOR',
 '{"consecutive_wins": {"operator": ">=", "value": 3}, "same_ministry": true}',
 'MEDIUM', 'Vendor winning consecutive contracts from same ministry'),
('Rapid Case Disposal', 'STATISTICAL', 'CASE',
 '{"disposal_days": {"operator": "<", "value": 7}, "case_type": "CRIMINAL"}',
 'MEDIUM', 'Criminal case disposed unusually quickly');
