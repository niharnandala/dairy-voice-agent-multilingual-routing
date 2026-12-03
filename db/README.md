# db

SQL files to build the databases from zero. Run them in number order.

There are 2 separate databases on purpose. `farm/` has each farmer's own records. `marketplace/` has cattle sale prices from many farmers. I kept them apart so the marketplace can never see anyone's farm records, and the farm agent can never see the sales table.
