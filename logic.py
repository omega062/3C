import psycopg2
from psycopg2 import extras
import config
from datetime import datetime

class CostEngine:
    def __init__(self):
        self.init_db()

    def get_connection(self):
        return psycopg2.connect(**config.DB_CONFIG)

    def init_db(self):
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS materials (id SERIAL PRIMARY KEY, name TEXT UNIQUE, unit TEXT);
                    CREATE TABLE IF NOT EXISTS products (id SERIAL PRIMARY KEY, name TEXT UNIQUE, standard_mod_hours DECIMAL(12,2) DEFAULT 0);
                    CREATE TABLE IF NOT EXISTS bom (id SERIAL PRIMARY KEY, product_id INTEGER REFERENCES products(id) ON DELETE CASCADE, material_id INTEGER REFERENCES materials(id), quantity DECIMAL(12,4));
                    CREATE TABLE IF NOT EXISTS fixed_costs (id SERIAL PRIMARY KEY, category TEXT, amount DECIMAL(12,2), date_charge DATE);
                    CREATE TABLE IF NOT EXISTS stock_movements (id SERIAL PRIMARY KEY, material_id INTEGER REFERENCES materials(id), quantity DECIMAL(12,4), unit_price DECIMAL(12,2), movement_date DATE, movement_type TEXT);
                    CREATE TABLE IF NOT EXISTS accounting_journal (id SERIAL PRIMARY KEY, date_ecriture DATE, compte TEXT NOT NULL, libelle TEXT, debit DECIMAL(12,2) DEFAULT 0, credit DECIMAL(12,2) DEFAULT 0, ref_operation TEXT);
                """)

    def passer_ecriture(self, cur, compte, libelle, debit, credit, ref, date_op):
        cur.execute("INSERT INTO accounting_journal (compte, libelle, debit, credit, ref_operation, date_ecriture) VALUES (%s, %s, %s, %s, %s, %s)",
                    (compte, libelle, debit, credit, ref, date_op))

    def add_material(self, name, unit, initial_qty, initial_price, date_op):
        conn = self.get_connection()
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute("INSERT INTO materials (name, unit) VALUES (%s, %s) ON CONFLICT (name) DO UPDATE SET unit = EXCLUDED.unit RETURNING id", (name, unit))
                    mat_id = cur.fetchone()[0]
                    total = float(initial_qty * initial_price)
                    cur.execute("INSERT INTO stock_movements (material_id, quantity, unit_price, movement_date, movement_type) VALUES (%s, %s, %s, %s, 'STOCK INITIAL')", (mat_id, initial_qty, initial_price, date_op))
                    self.passer_ecriture(cur, config.PLAN_COMPTES["STOCKS_MP"], f"Initial Stock - {name}", total, 0, f"MAT_{mat_id}", date_op)
                    self.passer_ecriture(cur, config.PLAN_COMPTES["CAISSE"], "Apport Initial", 0, total, f"MAT_{mat_id}", date_op)
            return True
        except: return False
        finally: conn.close()

    def add_purchase(self, mat_id, qty, unit_price, mode, date_op):
        total = float(qty * unit_price)
        compte_treso = config.PLAN_COMPTES.get(mode, "5211")
        conn = self.get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO stock_movements (material_id, quantity, unit_price, movement_date, movement_type) VALUES (%s, %s, %s, %s, 'ACHAT')", (mat_id, qty, unit_price, date_op))
                self.passer_ecriture(cur, config.PLAN_COMPTES["ACHAT_MATIERES"], f"Achat Mat ID:{mat_id}", total, 0, f"MAT_{mat_id}", date_op)
                self.passer_ecriture(cur, compte_treso, f"Règlement via {mode}", 0, total, f"MAT_{mat_id}", date_op)
        conn.close()

    def add_product_complete(self, name, mod_hours, components):
        conn = self.get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO products (name, standard_mod_hours) VALUES (%s, %s) ON CONFLICT (name) DO UPDATE SET standard_mod_hours = EXCLUDED.standard_mod_hours RETURNING id", (name, mod_hours))
                p_id = cur.fetchone()[0]
                cur.execute("DELETE FROM bom WHERE product_id = %s", (p_id,))
                for m_id, qty in components.items():
                    cur.execute("INSERT INTO bom (product_id, material_id, quantity) VALUES (%s, %s, %s)", (p_id, m_id, qty))
        conn.close()

    def lancer_production(self, p_id, qte_prod, taux_horaire_mod, date_op):
        inventory = self.get_inventory_status()
        prices = {i['id']: float(i['cump'] or 0) for i in inventory}
        conn = self.get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT name, standard_mod_hours FROM products WHERE id = %s", (p_id,))
                p_info = cur.fetchone()
                p_name, std_h_u = p_info[0], float(p_info[1])
                cur.execute("SELECT material_id, quantity FROM bom WHERE product_id = %s", (p_id,))
                total_m = 0
                for m_id, q_u in cur.fetchall():
                    q_total = float(q_u) * qte_prod
                    valeur_m = q_total * prices.get(m_id, 0)
                    total_m += valeur_m
                    cur.execute("INSERT INTO stock_movements (material_id, quantity, unit_price, movement_date, movement_type) VALUES (%s, %s, %s, %s, 'PRODUCTION')", (m_id, -q_total, prices.get(m_id, 0), date_op))
                h_totales = std_h_u * qte_prod
                total_mod = h_totales * taux_horaire_mod
                cur.execute("SELECT SUM(amount) FROM fixed_costs WHERE date_part('month', date_charge) = %s", (date_op.month,))
                total_fixes = float(cur.fetchone()[0] or 0)
                part_fixes = (total_fixes / config.HEURES_OUVREES_MOIS) * h_totales
                cout_total = total_m + total_mod + part_fixes
                self.passer_ecriture(cur, config.PLAN_COMPTES["STOCKS_PF"], f"Fab. {p_name} x{qte_prod}", cout_total, 0, f"PRD_{p_id}", date_op)
                self.passer_ecriture(cur, config.PLAN_COMPTES["STOCKS_MP"], "Sortie MP", 0, total_m, f"PRD_{p_id}", date_op)
                self.passer_ecriture(cur, config.PLAN_COMPTES["VAR_STOCKS_PF"], "Valeur Ajoutée", 0, total_mod + part_fixes, f"PRD_{p_id}", date_op)
                return {"total": cout_total, "unitaire": cout_total / qte_prod}

    def enregistrer_vente(self, p_id, qte, prix_u, mode, date_op):
        total = qte * prix_u
        compte_treso = config.PLAN_COMPTES.get(mode, "5211")
        conn = self.get_connection()
        with conn:
            with conn.cursor() as cur:
                self.passer_ecriture(cur, compte_treso, f"Vente Prod {p_id} x{qte}", total, 0, f"VTE_{p_id}", date_op)
                self.passer_ecriture(cur, config.PLAN_COMPTES["VENTES_PF"], "Chiffre d'affaires", 0, total, f"VTE_{p_id}", date_op)
        conn.close()

    def add_fixed_cost(self, cat, amt, mode, date_op):
        conn = self.get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO fixed_costs (category, amount, date_charge) VALUES (%s, %s, %s)", (cat, amt, date_op))
                self.passer_ecriture(cur, config.PLAN_COMPTES.get(cat.upper(), "6000"), f"Charge {cat}", amt, 0, f"FIX_{cat}", date_op)
                self.passer_ecriture(cur, config.PLAN_COMPTES.get(mode, "5211"), "Règlement", 0, amt, f"FIX_{cat}", date_op)
        conn.close()

    def get_inventory_status(self):
        query = "SELECT m.id, m.name, m.unit, ROUND(COALESCE(SUM(sm.quantity), 0), 2) as stock, ROUND(SUM(CASE WHEN sm.movement_type IN ('STOCK INITIAL', 'ACHAT') THEN sm.quantity * sm.unit_price ELSE 0 END) / NULLIF(SUM(CASE WHEN sm.movement_type IN ('STOCK INITIAL', 'ACHAT') THEN sm.quantity ELSE 0 END), 0), 2) as cump FROM materials m LEFT JOIN stock_movements sm ON m.id = sm.material_id GROUP BY m.id, m.name, m.unit ORDER BY m.name"
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
                cur.execute(query); return cur.fetchall()

    def get_products(self):
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
                cur.execute("SELECT * FROM products ORDER BY name"); return cur.fetchall()

    def get_fixed_costs_details(self):
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
                cur.execute("SELECT category, amount, date_charge FROM fixed_costs ORDER BY date_charge DESC"); return cur.fetchall()

    def get_balance(self):
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
                cur.execute("SELECT compte, SUM(debit) as total_debit, SUM(credit) as total_credit, (SUM(debit) - SUM(credit)) as solde FROM accounting_journal GROUP BY compte ORDER BY compte")
                return cur.fetchall()

    def get_journal(self):
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
                cur.execute("SELECT * FROM accounting_journal ORDER BY date_ecriture DESC"); return cur.fetchall()

    def get_compte_resultat(self):
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COALESCE(SUM(debit - credit), 0) FROM accounting_journal WHERE compte LIKE '6%'")
                charges = float(cur.fetchone()[0] or 0)
                cur.execute("SELECT COALESCE(SUM(credit - debit), 0) FROM accounting_journal WHERE compte LIKE '7%'")
                produits = float(cur.fetchone()[0] or 0)
                return {"produits": produits, "charges": charges, "resultat": produits - charges}
