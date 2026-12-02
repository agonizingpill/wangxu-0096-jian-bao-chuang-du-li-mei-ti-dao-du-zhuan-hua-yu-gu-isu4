CREATE TABLE newsletter_exposures (
    event_key text PRIMARY KEY,
    placement_code text NOT NULL,
    creative_id bigint NOT NULL,
    segment text NOT NULL CHECK (segment IN ('guest', 'member')),
    reader_key text NOT NULL,
    happened_at timestamptz NOT NULL,
    FOREIGN KEY (placement_code, creative_id) REFERENCES editorial_creatives (placement_code, id)
);
CREATE INDEX exposure_placement_time ON newsletter_exposures (placement_code, happened_at);
CREATE TABLE newsletter_clicks (
    event_key text PRIMARY KEY,
    exposure_key text UNIQUE NOT NULL REFERENCES newsletter_exposures,
    happened_at timestamptz NOT NULL
);
CREATE TABLE newsletter_subscriptions (
    event_key text PRIMARY KEY,
    click_key text UNIQUE NOT NULL REFERENCES newsletter_clicks,
    happened_at timestamptz NOT NULL
);
