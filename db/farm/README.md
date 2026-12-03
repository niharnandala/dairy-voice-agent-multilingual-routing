# farm database

1. `01_schema.sql` makes the 6 tables (farmers, cows, milk_records, breeding_records, vaccinations, health_records).
2. `02_seed.sql` fills them with sample data for 5 farmers, FM001 to FM005. It's made up but realistic, so the demo has something to answer from.
3. `03_agent_login.template.sql` creates `farm_agent_ro`, the login the AI uses. It can only read. This file is a template, so replace the password on your own computer and never commit the filled version.
4. `04_row_security.sql` turns on row level security, so the database itself only shows the rows of the farmer who is calling. Even if a query asks for another farmer, it gets nothing back.
