--lets give the market place read_only for any farmer so that no one can edit it from system wthout the admin

GRANT USAGE ON SCHEMA public TO market_place_ro;

GRANT SELECT ON public.cattle_sales TO market_place_ro;

REVOKE ALL ON public.cattle_sales FROM farm_agent_ro;