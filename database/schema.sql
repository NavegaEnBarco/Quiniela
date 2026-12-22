-- QUINIELA AI PRO — historical football data model
-- Phase: LaLiga + Premier League team form and pre-match snapshots.
-- PostgreSQL. Keep competitions and seasons explicitly separated.

CREATE TABLE IF NOT EXISTS competitions (
  id TEXT PRIMARY KEY,                 -- e.g. LALIGA, EPL
  name TEXT NOT NULL,
  country TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS seasons (
  id TEXT PRIMARY KEY,                 -- e.g. 2026-27:LALIGA
  competition_id TEXT NOT NULL REFERENCES competitions(id),
  season_label TEXT NOT NULL,
  starts_on DATE,
  ends_on DATE,
  UNIQUE (competition_id, season_label)
);

CREATE TABLE IF NOT EXISTS teams (
  id TEXT PRIMARY KEY,                 -- stable provider/team identifier
  name TEXT NOT NULL,
  country TEXT
);

CREATE TABLE IF NOT EXISTS matches (
  id TEXT PRIMARY KEY,                 -- stable provider match identifier
  season_id TEXT NOT NULL REFERENCES seasons(id),
  matchday INTEGER NOT NULL,
  kickoff_at TIMESTAMPTZ NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('scheduled','live','finished','postponed','cancelled','unknown')),
  home_team_id TEXT NOT NULL REFERENCES teams(id),
  away_team_id TEXT NOT NULL REFERENCES teams(id),
  home_goals INTEGER,
  away_goals INTEGER,
  source TEXT NOT NULL,
  source_updated_at TIMESTAMPTZ,
  verified_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CHECK (home_team_id <> away_team_id),
  CHECK ((status = 'finished' AND home_goals IS NOT NULL AND away_goals IS NOT NULL)
      OR status <> 'finished')
);

CREATE TABLE IF NOT EXISTS pre_match_snapshots (
  id BIGSERIAL PRIMARY KEY,
  match_id TEXT NOT NULL REFERENCES matches(id),
  captured_at TIMESTAMPTZ NOT NULL,
  source TEXT NOT NULL,
  home_odds NUMERIC(8,3),
  draw_odds NUMERIC(8,3),
  away_odds NUMERIC(8,3),
  home_elo NUMERIC(8,2),
  away_elo NUMERIC(8,2),
  home_form_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  away_form_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  UNIQUE (match_id, captured_at, source)
);

CREATE TABLE IF NOT EXISTS team_match_features (
  id BIGSERIAL PRIMARY KEY,
  match_id TEXT NOT NULL REFERENCES matches(id),
  team_id TEXT NOT NULL REFERENCES teams(id),
  opponent_id TEXT NOT NULL REFERENCES teams(id),
  is_home BOOLEAN NOT NULL,
  matchday INTEGER NOT NULL,
  kickoff_at TIMESTAMPTZ NOT NULL,
  goals_for INTEGER NOT NULL,
  goals_against INTEGER NOT NULL,
  result CHAR(1) NOT NULL CHECK (result IN ('1','X','2')),
  points SMALLINT NOT NULL CHECK (points IN (0,1,3)),
  computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (match_id, team_id)
);

CREATE INDEX IF NOT EXISTS idx_matches_season_round
  ON matches (season_id, matchday, kickoff_at);
CREATE INDEX IF NOT EXISTS idx_matches_team_home
  ON matches (home_team_id, kickoff_at DESC);
CREATE INDEX IF NOT EXISTS idx_matches_team_away
  ON matches (away_team_id, kickoff_at DESC);
CREATE INDEX IF NOT EXISTS idx_features_team_date
  ON team_match_features (team_id, kickoff_at DESC);
CREATE INDEX IF NOT EXISTS idx_snapshots_match_time
  ON pre_match_snapshots (match_id, captured_at DESC);

-- Leakage-safe rolling form: only finished matches strictly before the target kickoff.
-- Consumers must pass a target kickoff timestamp and a team id.
CREATE OR REPLACE FUNCTION team_form_before(p_team_id TEXT, p_kickoff TIMESTAMPTZ, p_limit INTEGER DEFAULT 10)
RETURNS TABLE (
  played INTEGER, wins INTEGER, draws INTEGER, losses INTEGER,
  goals_for INTEGER, goals_against INTEGER, points INTEGER,
  home_played INTEGER, home_points INTEGER,
  away_played INTEGER, away_points INTEGER
) LANGUAGE sql STABLE AS $$
  WITH recent AS (
    SELECT * FROM team_match_features
    WHERE team_id = p_team_id AND kickoff_at < p_kickoff
    ORDER BY kickoff_at DESC
    LIMIT GREATEST(1, LEAST(p_limit, 10))
  )
  SELECT COUNT(*)::INTEGER,
         COUNT(*) FILTER (WHERE points = 3)::INTEGER,
         COUNT(*) FILTER (WHERE points = 1)::INTEGER,
         COUNT(*) FILTER (WHERE points = 0)::INTEGER,
         COALESCE(SUM(goals_for),0)::INTEGER,
         COALESCE(SUM(goals_against),0)::INTEGER,
         COALESCE(SUM(points),0)::INTEGER,
         COUNT(*) FILTER (WHERE is_home)::INTEGER,
         COALESCE(SUM(points) FILTER (WHERE is_home),0)::INTEGER,
         COUNT(*) FILTER (WHERE NOT is_home)::INTEGER,
         COALESCE(SUM(points) FILTER (WHERE NOT is_home),0)::INTEGER
  FROM recent;
$$;

-- Data quality: never build features from unfinished or future matches.
-- Result mapping in team_match_features is from that team's perspective:
-- 1 = team win, X = draw, 2 = team loss.
