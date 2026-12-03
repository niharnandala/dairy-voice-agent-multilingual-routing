-- one table of past cattle and buffalo sales, used only to estimate prices.
-- it belongs to no farmer, so it has no farmer_id.
create table cattle_sales (
    sale_id             integer primary key,
    species             text not null check (species in ('cattle', 'buffalo')),
    breed               text not null,
    age_years           numeric(4,1) not null check (age_years > 0),
    lactation_number    integer not null check (lactation_number >= 0),
    milk_per_day_litres numeric(4,1) check (milk_per_day_litres > 0),   -- empty when not milking
    is_pregnant         boolean not null default false,
    months_pregnant     integer check (months_pregnant between 1 and 10),
    district            text not null,
    state               text not null,
    market              text not null,
    sale_date           date not null,
    price_inr           integer not null check (price_inr > 0),
    source              text not null default 'sample'
);

-- the estimate always filters on these, so index them
create index cattle_sales_match on cattle_sales (species, breed, state, sale_date);

-- read-only user for the agent, so generated SQL can never change data..
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'market_place_ro') THEN
        CREATE ROLE market_place_ro LOGIN PASSWORD 'place_your_own_password_here';
    END IF;
END $$;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO market_place_ro;
