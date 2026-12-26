CREATE TABLE IF NOT EXISTS runs(
   id serial primary key, instruction text not null, plan jsonb not null,
   status text not null, created timestamptz default now(), started timestamptz,
   finished timestamptz, approved boolean default false, result jsonb,
   changed boolean default false);
   CREATE TABLE IF NOT EXISTS events(
   id serial primary key, run_id int references runs, label text, at timestamptz default now(), frame bytea);
   CREATE INDEX IF NOT EXISTS events_by_run ON events(run_id,id);
   CREATE TABLE IF NOT EXISTS policy(id int primary key,review_exports boolean default false);
   INSERT INTO policy(id) values(1) on conflict do nothing;
ALTER TABLE runs ADD COLUMN IF NOT EXISTS tenant text NOT NULL DEFAULT 'local',
 ADD COLUMN IF NOT EXISTS token text,
 ADD COLUMN IF NOT EXISTS due timestamptz,
 ADD COLUMN IF NOT EXISTS checkpoint jsonb,
 ADD COLUMN IF NOT EXISTS attempts int NOT NULL DEFAULT 0;
CREATE UNIQUE INDEX IF NOT EXISTS submission ON runs(tenant,token);
CREATE INDEX IF NOT EXISTS queue ON runs(status,due,id);
CREATE INDEX IF NOT EXISTS history ON runs(tenant,id DESC);
CREATE TABLE IF NOT EXISTS rules(tenant text primary key,review boolean not null);
INSERT INTO rules SELECT 'local',review_exports FROM policy WHERE id=1 ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS accounts(
 tenant text, name text, password text not null, role text not null,
 otp text, pending text, last_code bigint, primary key(tenant,name));
CREATE TABLE IF NOT EXISTS sessions(
 id text primary key, tenant text, name text, digest text unique, expires timestamptz,
 foreign key(tenant,name) references accounts);
CREATE TABLE IF NOT EXISTS sites(tenant text, name text, enabled boolean default true,
 writes boolean default false, primary key(tenant,name));
CREATE TABLE IF NOT EXISTS templates(tenant text, name text, plan jsonb not null, primary key(tenant,name));
CREATE TABLE IF NOT EXISTS audit(id bigserial primary key,tenant text, actor text, action text, stamp text, signature text);
CREATE TABLE IF NOT EXISTS evaluations(id serial primary key, tenant text, report jsonb, created timestamptz default now());
CREATE TABLE IF NOT EXISTS throttles(bucket text primary key, hits int, expires timestamptz);
