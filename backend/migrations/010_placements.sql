CREATE TABLE editorial_placements (
    code text PRIMARY KEY,
    name text NOT NULL,
    click_hours integer NOT NULL CHECK (click_hours BETWEEN 1 AND 168),
    conversion_hours integer NOT NULL CHECK (conversion_hours BETWEEN 1 AND 720),
    min_impressions integer NOT NULL CHECK (min_impressions >= 1),
    min_clicks integer NOT NULL CHECK (min_clicks >= 1)
);
CREATE TABLE editorial_creatives (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    placement_code text NOT NULL REFERENCES editorial_placements,
    slug text NOT NULL,
    headline text NOT NULL,
    state text NOT NULL CHECK (state IN ('test', 'featured')),
    UNIQUE (placement_code, slug),
    UNIQUE (placement_code, id)
);
CREATE UNIQUE INDEX one_featured_creative ON editorial_creatives (placement_code) WHERE state = 'featured';
