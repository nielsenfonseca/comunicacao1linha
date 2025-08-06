# services/populate_dynamodb.py

import os
import boto3
from faker import Faker
import uuid
from datetime import datetime, timezone
from decimal import Decimal

# Usa as env vars definidas pelo Terraform; se não existirem, cai nos defaults "clientes" e "transacoes"
CLIENTES_TABLE_NAME   = os.getenv("CLIENTES_TABLE_NAME", "clientes")
TRANSACOES_TABLE_NAME = os.getenv("TRANSACOES_TABLE_NAME", "transacoes")

dynamodb = boto3.resource("dynamodb", region_name="sa-east-1")
clientes_table   = dynamodb.Table(CLIENTES_TABLE_NAME)
transacoes_table = dynamodb.Table(TRANSACOES_TABLE_NAME)
fake = Faker()

def main():
    # Gera 5 clientes únicos
    clients = []
    for _ in range(5):
        cid = str(uuid.uuid4())[:8]
        clientes_table.put_item(Item={
            "cliente_id": cid,
            "name":       fake.name(),
            "KYC":        fake.paragraph(nb_sentences=2)
        })
        clients.append(cid)

    # Gera 10 transações associadas
    for _ in range(10):
        tid = str(uuid.uuid4())[:8]
        # gera valor decimal com Faker
        amt_decimal = fake.pydecimal(left_digits=4, right_digits=2, positive=True)
        transacoes_table.put_item(Item={
            "transacao_id": tid,
            "cliente_id":   fake.random_element(elements=clients),
            "amount":       amt_decimal,  # já é Decimal
            "timestamp":    datetime.now(timezone.utc).isoformat()
        })

    print(f"Populated table {CLIENTES_TABLE_NAME} with 5 clientes and {TRANSACOES_TABLE_NAME} with 10 transações.")

if __name__ == "__main__":
    main()
