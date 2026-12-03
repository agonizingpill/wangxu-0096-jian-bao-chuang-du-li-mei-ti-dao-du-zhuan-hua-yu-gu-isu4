-- 迟到补报与预估作废/重算协议（晨刊换文案）。
-- 1) 三类事件记录真实收妥时间：预估排队时以该水位固定“这次用哪些已收到的事件”。
ALTER TABLE newsletter_exposures ADD COLUMN received_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE newsletter_clicks ADD COLUMN received_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE newsletter_subscriptions ADD COLUMN received_at timestamptz NOT NULL DEFAULT now();

-- 2) 预估生命周期新增 voided（被有效补报作废的未审核预估）。
ALTER TABLE editorial_forecasts
    DROP CONSTRAINT IF EXISTS editorial_forecasts_status_check;
ALTER TABLE editorial_forecasts
    ADD CONSTRAINT editorial_forecasts_status_check
    CHECK (status IN ('queued', 'estimated', 'approved', 'declined', 'voided'));

-- 3) 排队时刻（事件收妥水位）、作废信息与重算链。
ALTER TABLE editorial_forecasts ADD COLUMN queued_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE editorial_forecasts ADD COLUMN voided_at timestamptz;
ALTER TABLE editorial_forecasts ADD COLUMN void_reason text;
-- 本预估由哪一条旧预估按原截点、同一对文案重算而来。
ALTER TABLE editorial_forecasts ADD COLUMN supersedes_id bigint
    REFERENCES editorial_forecasts(id);
-- 本预估被哪一条重算预估接替。
ALTER TABLE editorial_forecasts ADD COLUMN replaced_by_id bigint
    REFERENCES editorial_forecasts(id);

CREATE INDEX forecast_placement_status ON editorial_forecasts (placement_code, status);
