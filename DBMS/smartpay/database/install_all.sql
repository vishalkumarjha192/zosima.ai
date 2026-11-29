-- SmartPay: install the complete database in the right order.
-- Run from inside this folder:   mysql -u root -p < install_all.sql
-- (sample_data.sql needs the server clock to be after 31 Oct 2026, see README)
SOURCE schema.sql;
SOURCE functions.sql;
SOURCE procedures.sql;
SOURCE triggers.sql;
SOURCE sample_data.sql;
SOURCE indexes.sql;
SOURCE security.sql;
