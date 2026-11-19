"""B5 — protections du registre au niveau de la base (migration SQL dédiée, B23).

- Aucune modification ni suppression sur les transactions et les lignes (déclencheurs BEFORE).
- Déclencheur différé, vérifié à la validation de la transaction SQL : chaque transaction du
  registre a au moins deux lignes et leur somme est nulle.
- Vue `ledger_account_balance` : le solde est toujours la somme des lignes, jamais une colonne.
La contrainte « montant différent de zéro » est posée par la migration 0002.
"""

from django.db import migrations

FORWARD = r"""
CREATE FUNCTION ledger_forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'LEDGER_IMMUTABLE: le registre est en ajout seul (% interdit sur %)',
        TG_OP, TG_TABLE_NAME USING ERRCODE = 'restrict_violation';
END;
$$;

CREATE TRIGGER ledger_transaction_immutable
    BEFORE UPDATE OR DELETE ON ledger_transaction
    FOR EACH ROW EXECUTE FUNCTION ledger_forbid_change();

CREATE TRIGGER ledger_line_immutable
    BEFORE UPDATE OR DELETE ON ledger_line
    FOR EACH ROW EXECUTE FUNCTION ledger_forbid_change();

CREATE FUNCTION ledger_check_balanced() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    txn uuid;
    total bigint;
    line_count integer;
BEGIN
    IF TG_TABLE_NAME = 'ledger_transaction' THEN
        txn := NEW.id;
    ELSE
        txn := NEW.transaction_id;
    END IF;
    SELECT COALESCE(SUM(amount), 0), COUNT(*) INTO total, line_count
        FROM ledger_line WHERE transaction_id = txn;
    IF line_count < 2 OR total <> 0 THEN
        RAISE EXCEPTION 'LEDGER_UNBALANCED: transaction % (% lignes, somme %)',
            txn, line_count, total USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER ledger_transaction_balanced
    AFTER INSERT ON ledger_transaction
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION ledger_check_balanced();

CREATE CONSTRAINT TRIGGER ledger_line_balanced
    AFTER INSERT ON ledger_line
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION ledger_check_balanced();

CREATE VIEW ledger_account_balance AS
    SELECT account.id AS account_id,
           COALESCE(SUM(line.amount), 0)::bigint AS balance,
           COUNT(line.id)::bigint AS lines_count
    FROM ledger_account AS account
    LEFT JOIN ledger_line AS line ON line.account_id = account.id
    GROUP BY account.id;
"""

BACKWARD = r"""
DROP VIEW IF EXISTS ledger_account_balance;
DROP TRIGGER IF EXISTS ledger_line_balanced ON ledger_line;
DROP TRIGGER IF EXISTS ledger_transaction_balanced ON ledger_transaction;
DROP FUNCTION IF EXISTS ledger_check_balanced();
DROP TRIGGER IF EXISTS ledger_line_immutable ON ledger_line;
DROP TRIGGER IF EXISTS ledger_transaction_immutable ON ledger_transaction;
DROP FUNCTION IF EXISTS ledger_forbid_change();
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0002_initial")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
