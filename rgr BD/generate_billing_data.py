import csv
import math
import os
import random
from datetime import date, datetime, timedelta
from faker import Faker

SEED = 42
OUT_DIR = "out"

SUBSCRIBERS_COUNT = 1000
HISTORY_DAYS = 90
CDR_PER_SIM_MIN = 10
CDR_PER_SIM_MAX = 30

MCC = "250"
MNC = "01"

fake = Faker("ru_RU")
Faker.seed(SEED)
random.seed(SEED)

NOW = datetime.now().replace(microsecond=0)

TARIFF_PLANS = [
    (1, "Базовый", 350.00, 200, 10.0, 50, 2.00, 0.25, 2.50, False),
    (2, "Оптимальный", 550.00, 500, 30.0, 100, 1.50, 0.15, 2.00, False),
    (3, "Максимум 5G", 890.00, 1200, 60.0, 300, 1.00, 0.10, 1.50, False),
    (4, "Безлимит VIP", 1490.00, 5000, 200.0, 1000, 0.50, 0.05, 1.00, False),
    (5, "Студенческий", 390.00, 300, 25.0, 50, 1.80, 0.18, 2.00, False),
    (6, "Социальный", 250.00, 150, 5.0, 100, 2.20, 0.30, 1.50, False),
    (7, "Архивный 2024", 450.00, 400, 15.0, 100, 1.90, 0.20, 2.20, True),
]

ROAMING_ZONES = [
    (1, "Домашний регион", 1.00),
    (2, "Поездки по РФ", 1.00),
    (3, "СНГ и ближнее зарубежье", 2.50),
    (4, "Европа и Азия", 4.00),
    (5, "Дальнее зарубежье", 6.50),
]
ZONE_WEIGHTS = [78, 14, 4, 3, 1]

HEADERS = {
    "tariff_plans": [
        "tariff_id", "tariff_name", "monthly_fee", "included_minutes",
        "included_gb", "included_sms", "extra_minute_price",
        "extra_mb_price", "extra_sms_price", "is_archive",
    ],
    "roaming_zones": ["zone_id", "zone_name", "rate_multiplier"],
    "subscribers": [
        "subscriber_id", "full_name", "passport_number",
        "tariff_id", "balance", "status", "created_at",
    ],
    "sim_cards": [
        "sim_id", "subscriber_id", "iccid", "imsi",
        "msisdn", "sim_type", "is_active", "activated_at",
    ],
    "cdr_records": [
        "cdr_id", "sim_id", "zone_id", "service_type", "target_msisdn",
        "started_at", "duration_sec", "data_volume_mb", "cost",
    ],
    "transactions": [
        "transaction_id", "subscriber_id", "tx_type",
        "amount", "payment_method", "created_at",
    ],
    "invoices": [
        "invoice_id", "subscriber_id", "billing_period", "total_minutes",
        "total_data_mb", "total_sms", "total_amount", "is_paid",
    ],
}

TABLE_ORDER = [
    "tariff_plans",
    "roaming_zones",
    "subscribers",
    "sim_cards",
    "cdr_records",
    "transactions",
    "invoices",
]


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    return value


def write_csv(table, rows):
    header = HEADERS[table]
    path = os.path.join(OUT_DIR, f"{table}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for row in rows:
            writer.writerow([fmt(row[col]) for col in header])
    print(f"Generated {table}: {len(rows)} rows")


def write_load_script():
    lines = ["BEGIN;"]
    for table in TABLE_ORDER:
        cols = ", ".join(HEADERS[table])
        lines.append(
            f"\\copy {table} ({cols}) FROM '/docker-entrypoint-initdb.d/out/{table}.csv' CSV HEADER;"
        )
    seq_resets = [
        ("tariff_plans", "tariff_id"),
        ("roaming_zones", "zone_id"),
        ("subscribers", "subscriber_id"),
        ("sim_cards", "sim_id"),
        ("cdr_records", "cdr_id"),
        ("transactions", "transaction_id"),
        ("invoices", "invoice_id"),
    ]
    for table, pk in seq_resets:
        lines.append(
            f"SELECT setval(pg_get_serial_sequence('{table}', '{pk}'), COALESCE(MAX({pk}), 1)) FROM {table};"
        )
    lines.append("COMMIT;")
    path = os.path.join(OUT_DIR, "02_insert_data.sql")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def make_tariffs():
    return [dict(zip(HEADERS["tariff_plans"], row)) for row in TARIFF_PLANS]


def make_zones():
    return [dict(zip(HEADERS["roaming_zones"], row)) for row in ROAMING_ZONES]


def make_subscribers(tariffs):
    rows = []
    used_passports = set()
    tariff_ids = [t["tariff_id"] for t in tariffs]
    tariff_weights = [20, 30, 22, 8, 10, 7, 3]

    for sub_id in range(1, SUBSCRIBERS_COUNT + 1):
        passport = f"{random.randint(10, 99)}{random.randint(10, 26)} {random.randint(100000, 999999)}"
        while passport in used_passports:
            passport = f"{random.randint(10, 99)}{random.randint(10, 26)} {random.randint(100000, 999999)}"
        used_passports.add(passport)

        status = random.choices(["active", "blocked", "suspended"], [86, 10, 4])[0]
        if status == "blocked":
            balance = round(random.uniform(-150.0, -0.50), 2)
        else:
            balance = round(random.uniform(5.0, 2500.0), 2)

        created_at = NOW - timedelta(days=random.randint(HISTORY_DAYS + 10, 1200))
        rows.append({
            "subscriber_id": sub_id,
            "full_name": fake.name(),
            "passport_number": passport,
            "tariff_id": random.choices(tariff_ids, tariff_weights)[0],
            "balance": balance,
            "status": status,
            "created_at": created_at,
        })
    return rows


def make_sim_cards(subscribers):
    rows = []
    used_iccid, used_imsi, used_msisdn = set(), set(), set()
    sim_id = 0

    for sub in subscribers:
        sim_count = random.choices([1, 2], [75, 25])[0]
        for idx in range(sim_count):
            sim_id += 1
            iccid = "8970101" + fake.numerify("############")
            while iccid in used_iccid:
                iccid = "8970101" + fake.numerify("############")
            used_iccid.add(iccid)

            imsi = MCC + MNC + fake.numerify("##########")
            while imsi in used_imsi:
                imsi = MCC + MNC + fake.numerify("##########")
            used_imsi.add(imsi)

            msisdn = "79" + fake.numerify("#########")
            while msisdn in used_msisdn:
                msisdn = "79" + fake.numerify("#########")
            used_msisdn.add(msisdn)

            sim_type = "physical" if idx == 0 else random.choice(["physical", "esim"])
            is_active = sub["status"] == "active" and (idx == 0 or random.random() < 0.85)
            activated_at = sub["created_at"] + timedelta(minutes=random.randint(5, 1440 * idx + 60))

            rows.append({
                "sim_id": sim_id,
                "subscriber_id": sub["subscriber_id"],
                "iccid": iccid,
                "imsi": imsi,
                "msisdn": msisdn,
                "sim_type": sim_type,
                "is_active": is_active,
                "activated_at": activated_at,
            })
    return rows


def make_cdr_records(sim_cards, subscribers, tariffs, zones):
    sub_by_id = {s["subscriber_id"]: s for s in subscribers}
    tariff_by_id = {t["tariff_id"]: t for t in tariffs}
    zone_ids = [z["zone_id"] for z in zones]
    zone_mult = {z["zone_id"]: z["rate_multiplier"] for z in zones}

    rows = []
    start_window = NOW - timedelta(days=HISTORY_DAYS)

    for sim in sim_cards:
        sub = sub_by_id[sim["subscriber_id"]]
        tariff = tariff_by_id[sub["tariff_id"]]
        count = random.randint(CDR_PER_SIM_MIN, CDR_PER_SIM_MAX)

        for _ in range(count):
            service = random.choices(["voice", "data", "sms"], [42, 43, 15])[0]
            zone_id = random.choices(zone_ids, ZONE_WEIGHTS)[0]
            mult = zone_mult[zone_id]
            started_at = start_window + timedelta(seconds=random.randint(0, HISTORY_DAYS * 86400))

            duration_sec = 0
            data_mb = 0.0
            target_msisdn = None
            cost = 0.0

            is_billable = (zone_id > 1) or (random.random() < 0.30)

            if service == "voice":
                duration_sec = random.randint(15, 1800)
                target_msisdn = "79" + fake.numerify("#########")
                if is_billable:
                    minutes = math.ceil(duration_sec / 60)
                    cost = round(minutes * tariff["extra_minute_price"] * mult, 2)
            elif service == "data":
                data_mb = round(random.uniform(0.5, 2500.0), 3)
                if is_billable:
                    cost = round(data_mb * tariff["extra_mb_price"] * mult, 2)
            else:
                target_msisdn = "79" + fake.numerify("#########")
                if is_billable:
                    cost = round(tariff["extra_sms_price"] * mult, 2)

            rows.append({
                "sim_id": sim["sim_id"],
                "zone_id": zone_id,
                "service_type": service,
                "target_msisdn": target_msisdn,
                "started_at": started_at,
                "duration_sec": duration_sec,
                "data_volume_mb": data_mb,
                "cost": cost,
            })

    rows.sort(key=lambda r: r["started_at"])
    for i, r in enumerate(rows, start=1):
        r["cdr_id"] = i
    return rows


def make_transactions_and_invoices(subscribers, sim_cards, cdr_records, tariffs):
    tariff_by_id = {t["tariff_id"]: t for t in tariffs}
    sim_to_sub = {s["sim_id"]: s["subscriber_id"] for s in sim_cards}

    first_of_cur = NOW.date().replace(day=1)
    periods = []
    cur = first_of_cur
    for _ in range(3):
        prev_last = cur - timedelta(days=1)
        cur = prev_last.replace(day=1)
        periods.append(cur)
    periods.reverse()

    usage = {}
    for cdr in cdr_records:
        sub_id = sim_to_sub[cdr["sim_id"]]
        period = cdr["started_at"].date().replace(day=1)
        key = (sub_id, period)
        if key not in usage:
            usage[key] = {"sec": 0, "mb": 0.0, "sms": 0, "extra_cost": 0.0}
        usage[key]["sec"] += cdr["duration_sec"]
        usage[key]["mb"] += cdr["data_volume_mb"]
        if cdr["service_type"] == "sms":
            usage[key]["sms"] += 1
        usage[key]["extra_cost"] += cdr["cost"]

    invoices = []
    transactions = []
    inv_id = 0

    for sub in subscribers:
        sub_id = sub["subscriber_id"]
        tariff = tariff_by_id[sub["tariff_id"]]

        for period in periods:
            inv_id += 1
            u = usage.get((sub_id, period), {"sec": 0, "mb": 0.0, "sms": 0, "extra_cost": 0.0})
            total_min = math.ceil(u["sec"] / 60)
            total_mb = round(u["mb"], 3)
            total_sms = u["sms"]
            total_amount = round(tariff["monthly_fee"] + u["extra_cost"], 2)

            is_paid = not (sub["status"] == "blocked" and period == periods[-1])

            invoices.append({
                "invoice_id": inv_id,
                "subscriber_id": sub_id,
                "billing_period": period,
                "total_minutes": total_min,
                "total_data_mb": total_mb,
                "total_sms": total_sms,
                "total_amount": total_amount,
                "is_paid": is_paid,
            })

            fee_dt = datetime.combine(period, datetime.min.time()) + timedelta(hours=random.randint(0, 5))
            if tariff["monthly_fee"] > 0:
                transactions.append({
                    "subscriber_id": sub_id,
                    "tx_type": "monthly_fee",
                    "amount": tariff["monthly_fee"],
                    "payment_method": "auto_billing",
                    "created_at": fee_dt,
                })

            if is_paid:
                topup_amount = round(total_amount + random.uniform(0, 300), 2)
                topup_dt = fee_dt + timedelta(days=random.randint(0, 5), hours=random.randint(1, 18))
                transactions.append({
                    "subscriber_id": sub_id,
                    "tx_type": "topup",
                    "amount": topup_amount,
                    "payment_method": random.choices(["SBP", "bank_card", "auto_pay", "terminal"], [45, 35, 15, 5])[0],
                    "created_at": topup_dt,
                })

    transactions.sort(key=lambda t: t["created_at"])
    for i, tx in enumerate(transactions, start=1):
        tx["transaction_id"] = i

    return transactions, invoices


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    tariffs = make_tariffs()
    zones = make_zones()
    subscribers = make_subscribers(tariffs)
    sim_cards = make_sim_cards(subscribers)
    cdr_records = make_cdr_records(sim_cards, subscribers, tariffs, zones)
    transactions, invoices = make_transactions_and_invoices(subscribers, sim_cards, cdr_records, tariffs)

    write_csv("tariff_plans", tariffs)
    write_csv("roaming_zones", zones)
    write_csv("subscribers", subscribers)
    write_csv("sim_cards", sim_cards)
    write_csv("cdr_records", cdr_records)
    write_csv("transactions", transactions)
    write_csv("invoices", invoices)
    write_load_script()
    print(f"Done! All CSVs and 02_insert_data.sql saved in ./{OUT_DIR}/")


if __name__ == "__main__":
    main()
