-- ============================================================
-- Dagligvare-app: databaseskjema for Supabase (Postgres)
-- Forenklet versjon: ingen innlogging/brukere. Alt er åpent for
-- lesing OG skriving via anon-nøkkelen, siden det ikke er noe
-- tilgangslag foran opplasting ennå.
--
-- Kjør dette i Supabase Dashboard -> SQL Editor -> New query
-- ============================================================

-- Butikker/kjeder
create table if not exists stores (
    id bigint generated always as identity primary key,
    name text not null unique,        -- f.eks "Kiwi Nesttun"
    chain text,                       -- f.eks "Kiwi", "Rema 1000", "Coop Extra"
    created_at timestamptz default now()
);

-- Kanonisk liste over søkbare produkt-tags.
-- Dette er "forhåndsbestemte søkeord" som garanterer treff mot varer i offers.
create table if not exists product_tags (
    id bigint generated always as identity primary key,
    name text not null unique,        -- f.eks "Kaffe", "Kaffebønner", "Kaffefilter"
    category text,                    -- valgfri gruppering, f.eks "Drikke"
    created_at timestamptz default now()
);

-- Opplastede tilbudsaviser (PDF)
create table if not exists flyers (
    id bigint generated always as identity primary key,
    store_id bigint references stores(id) on delete cascade,
    title text,                       -- f.eks "Kiwi uke 27"
    valid_from date,
    valid_to date,
    pdf_url text not null,            -- URL til filen i Supabase Storage
    processed boolean default false,  -- satt til true når varer er lagt inn i offers
    uploaded_at timestamptz default now()
);

-- Enkelttilbud, hentet ut fra avisene
create table if not exists offers (
    id bigint generated always as identity primary key,
    flyer_id bigint references flyers(id) on delete cascade,
    store_id bigint references stores(id) on delete cascade,
    product_tag_id bigint references product_tags(id),
    product_name_raw text not null,   -- eksakt tekst fra avisen, f.eks "Friele Kaffe 250g"
    price numeric(10,2) not null,
    original_price numeric(10,2),     -- normalpris hvis den er oppgitt/overstrøket i avisen
    unit text,                        -- f.eks "250g", "stk", "kg"
    valid_from date,
    valid_to date,
    created_at timestamptz default now()
);

-- Nyttige indekser
create index if not exists idx_offers_store on offers(store_id);
create index if not exists idx_offers_tag on offers(product_tag_id);
create index if not exists idx_offers_valid on offers(valid_from, valid_to);
create index if not exists idx_flyers_store on flyers(store_id);

-- ============================================================
-- Row Level Security: åpent for både lesing og skriving foreløpig.
-- Når du senere legger til innlogging/brukere, er det HER du strammer
-- inn (fjern "public write"-policyene og bruk service_role for skriving
-- fra en beskyttet admin-side i stedet).
-- ============================================================

alter table stores enable row level security;
alter table product_tags enable row level security;
alter table flyers enable row level security;
alter table offers enable row level security;

create policy "public read stores" on stores for select using (true);
create policy "public read product_tags" on product_tags for select using (true);
create policy "public read flyers" on flyers for select using (true);
create policy "public read offers" on offers for select using (true);

create policy "public write stores" on stores for insert with check (true);
create policy "public write product_tags" on product_tags for insert with check (true);
create policy "public write product_tags upd" on product_tags for update using (true);
create policy "public write flyers" on flyers for insert with check (true);
create policy "public write flyers upd" on flyers for update using (true);
create policy "public write offers" on offers for insert with check (true);

-- ============================================================
-- Eksempel-seed: noen kjeder og en startliste med produkt-tags
-- Fjern eller utvid denne listen etter behov.
-- ============================================================

insert into stores (name, chain) values
    ('Kiwi', 'Kiwi'),
    ('Rema 1000', 'Rema 1000'),
    ('Coop Extra', 'Coop Extra'),
    ('Meny', 'Meny'),
    ('Spar', 'Spar')
on conflict (name) do nothing;

insert into product_tags (name, category) values
    ('Kaffe', 'Drikke'),
    ('Kaffebønner', 'Drikke'),
    ('Kaffefilter', 'Husholdning'),
    ('Melk', 'Meieri'),
    ('Yoghurt', 'Meieri'),
    ('Smør', 'Meieri'),
    ('Ost', 'Meieri'),
    ('Brød', 'Bakevarer'),
    ('Knekkebrød', 'Bakevarer'),
    ('Kjøttdeig', 'Kjøtt'),
    ('Kylling', 'Kjøtt'),
    ('Laks', 'Fisk'),
    ('Pasta', 'Tørrvarer'),
    ('Ris', 'Tørrvarer'),
    ('Frossenpizza', 'Frossenvarer'),
    ('Vaskemiddel', 'Husholdning'),
    ('Toalettpapir', 'Husholdning')
on conflict (name) do nothing;
