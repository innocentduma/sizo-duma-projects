-- EBA real data (period 202506), EUR million. Never combined with synthetic tables.
CREATE TABLE IF NOT EXISTS mart.eba_own_funds_by_nsa (
    period char(6) NOT NULL,
    nsa text NOT NULL,
    nsa_label text NOT NULL,
    named_bank_count integer NOT NULL CHECK (named_bank_count >= 0),
    aggregate_row_count integer NOT NULL CHECK (aggregate_row_count >= 0),
    own_funds_eur_million numeric(20,4) NOT NULL,
    PRIMARY KEY (period, nsa)
);
CREATE TABLE IF NOT EXISTS mart.eba_sovereign_by_nsa (
    period char(6) NOT NULL,
    nsa text NOT NULL,
    nsa_label text NOT NULL,
    named_bank_count integer NOT NULL CHECK (named_bank_count >= 0),
    aggregate_row_count integer NOT NULL CHECK (aggregate_row_count >= 0),
    sovereign_direct_exposure_eur_million numeric(20,4) NOT NULL,
    country_codes_decoded text,
    PRIMARY KEY (period, nsa)
);
CREATE TABLE IF NOT EXISTS mart.eba_credit_by_nsa (
    period char(6) NOT NULL,
    nsa text NOT NULL,
    nsa_label text NOT NULL,
    named_bank_count integer NOT NULL CHECK (named_bank_count >= 0),
    aggregate_row_count integer NOT NULL CHECK (aggregate_row_count >= 0),
    original_exposure_eur_million numeric(20,4) NOT NULL,
    exposure_value_eur_million numeric(20,4) NOT NULL,
    risk_exposure_amount_sta_eur_million numeric(20,4) NOT NULL,
    risk_exposure_amount_irb_eur_million numeric(20,4) NOT NULL,
    risk_exposure_amount_eur_million numeric(20,4) NOT NULL,
    PRIMARY KEY (period, nsa)
);