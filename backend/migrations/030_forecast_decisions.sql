CREATE TABLE editorial_forecasts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    placement_code text NOT NULL REFERENCES editorial_placements,
    baseline_id bigint NOT NULL,
    candidate_id bigint NOT NULL CHECK (candidate_id <> baseline_id),
    observation_cutoff timestamptz NOT NULL,
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'estimated', 'approved', 'declined')),
    worker_job_id bigint UNIQUE REFERENCES jobs,
    review_note text,
    reviewed_by bigint REFERENCES users,
    reviewed_at timestamptz,
    FOREIGN KEY (placement_code, baseline_id) REFERENCES editorial_creatives (placement_code, id),
    FOREIGN KEY (placement_code, candidate_id) REFERENCES editorial_creatives (placement_code, id),
    CHECK ((status IN ('approved', 'declined')) = (reviewed_by IS NOT NULL))
);
CREATE TABLE forecast_segments (
    forecast_id bigint NOT NULL REFERENCES editorial_forecasts,
    arm text NOT NULL CHECK (arm IN ('baseline', 'candidate')),
    segment text NOT NULL CHECK (segment IN ('guest', 'member')),
    impressions integer NOT NULL CHECK (impressions >= 0),
    clicks integer NOT NULL CHECK (clicks BETWEEN 0 AND impressions),
    mature_clicks integer NOT NULL CHECK (mature_clicks BETWEEN 0 AND clicks),
    conversions integer NOT NULL CHECK (conversions BETWEEN 0 AND mature_clicks),
    ctr double precision NOT NULL CHECK (ctr BETWEEN 0 AND 1),
    cvr double precision NOT NULL CHECK (cvr BETWEEN 0 AND 1),
    PRIMARY KEY (forecast_id, arm, segment)
);
