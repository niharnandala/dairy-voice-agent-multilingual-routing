# marketplace database

This is a separate database for cattle sale prices, so the agent can tell a farmer what a cow like his usually sells for.

1. `01_cattle_sales_table.sql` makes the table, one row per sale (breed, age, milk per day, pregnancy, district, date, price).
2. `02_cattle_sales_data.sql` has 800 sample sales. I generated them with a simple formula (base price plus price per litre of milk, then adjusted for lactation, pregnancy and state, with some random noise). Every row says `source = 'sample'`, because these are not real market prices.
3. `03_marketplace_login_and_security.sql` gives the `market_place_ro` login read access only, and blocks the farm agent's login from this table.

The price is never guessed by the AI. Fixed code finds similar sales and gives the middle price and a range.
