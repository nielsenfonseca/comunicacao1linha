# services/pipeline_kendra.py

import os
import json
import boto3
from decimal import Decimal

# DynamoDB (sa-east-1)
dynamo = boto3.resource('dynamodb', region_name='sa-east-1')
clientes_table   = dynamo.Table(os.environ['CLIENTES_TABLE'])
transacs_table   = dynamo.Table(os.environ['TRANSACOES_TABLE'])

# S3 & Bedrock (sa-east-1)
s3      = boto3.client('s3', region_name='sa-east-1')
bedrock = boto3.client('bedrock-runtime', region_name='sa-east-1')

# Kendra (us-east-1)
kendra    = boto3.client('kendra', region_name=os.environ['KENDRA_REGION'])
INDEX_ID  = os.environ['KENDRA_INDEX_ID']

def normalize_item(item: dict) -> dict:
    """Converte Decimal em float para JSON."""
    out = {}
    for k, v in item.items():
        out[k] = float(v) if isinstance(v, Decimal) else v
    return out

def query_kendra(text: str, top_k: int = 3) -> list:
    resp = kendra.query(IndexId=INDEX_ID, QueryText=text, PageSize=top_k)
    snippets = []
    for hit in resp.get('ResultItems', []):
        ex = hit.get('DocumentExcerpt', {}).get('Text')
        if ex: snippets.append(ex)
    return snippets[:top_k]

def invoke_bedrock(prompt: str) -> str:
    resp = bedrock.invoke_model(
        modelId='amazon.titan-text',
        contentType='application/json',
        accept='application/json',
        body=json.dumps({'prompt': prompt, 'max_tokens': 512})
    )
    return json.loads(resp['body'].read())['text']

def lambda_handler(event, context):
    bucket = os.environ['OUTPUT_BUCKET']

    for rec in event.get('Records', []):
        body = json.loads(rec['body'])
        cid, tid = body['cliente_id'], body['transacao_id']

        # 1) Busca cliente
        r1 = clientes_table.get_item(Key={'cliente_id': cid})
        if 'Item' not in r1:
            print(f"Cliente '{cid}' não encontrado.")
            continue
        cli = r1['Item']

        # 2) Busca transação
        r2 = transacs_table.get_item(Key={'transacao_id': tid})
        if 'Item' not in r2:
            print(f"Transação '{tid}' não encontrada.")
            continue
        txn = r2['Item']

        # Normaliza e cria JSON
        txn_json = normalize_item(txn)
        kyc_text = cli.get('KYC', '')

        # RAG → Kendra
        query_text = f"KYC: {kyc_text} | Transação: {json.dumps(txn_json)}"
        top3 = query_kendra(query_text)

        # Stage 1: Classificação
        p1 = "Classifique nível de suspeição (Alta/Média/Baixa) e justifique com base nestes trechos:\n" + "\n".join(top3)
        classificacao = invoke_bedrock(p1)

        # Stage 2: Alíneas
        p2 = f"Sugira alíneas (códigos + justificativas) considerando '{classificacao}' e trechos:\n" + "\n".join(top3)
        alineas = invoke_bedrock(p2)

        # Stage 3: Texto final
        p3 = (
            f"Monte o texto final da comunicação:\n"
            f"Identificação: {cid}\nSuspeição: {classificacao}\nOperação: {json.dumps(txn_json)}\n"
            "Enquadramento normativo, Origem/Destino, Recomendações.\n\n"
            "Use estes trechos:\n" + "\n".join(top3)
        )
        comunicacao = invoke_bedrock(p3)

        # Grava no S3
        key = f"comunicacoes/{cid}_{tid}.txt"
        s3.put_object(Bucket=bucket, Key=key, Body=comunicacao.encode('utf-8'))
        print(f"Gravado em s3://{bucket}/{key}")

    return {'statusCode': 200}
