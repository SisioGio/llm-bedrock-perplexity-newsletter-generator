import json
import boto3
import uuid
import os
import time
from decimal import Decimal
BACKGROUND_FUNCTION_NAME = os.environ.get("LAMBDA_PROCESS","")
bedrock = boto3.client("bedrock-runtime") 
lambda_client = boto3.client('lambda')

TABLE_NAME = os.environ.get("TABLE_NAME")
JOBS_TABLE_NAME = os.environ.get("JOB_TABLE_NAME")
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table(TABLE_NAME)
jobs_table = dynamodb.Table(JOBS_TABLE_NAME)
def generate_response(status_code, body):
    return {
        'statusCode': status_code,
        'headers': {
            'Access-Control-Allow-Headers': 'Content-Type',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'OPTIONS,POST,GET'
        },
        'body': json.dumps(body)
    }


def add_job_item(job_id, status="NEW", ttl_seconds=3600, table_name=TABLE_NAME, region="eu-central-1"):

    ttl = int(time.time()) + ttl_seconds  # current time + TTL

    try:
        response = jobs_table.put_item(
            Item={
                'job_id': job_id,
                'status':  status,
                'ttl':str(ttl)
            }
        )
        print(f"Successfully added job item: job_id={job_id}, Status={status}, ttl={ttl}")
        return response
    except Exception as e:
        print(f"Error adding job item: {e}")
        raise


def update_status(job_id, new_status, table_name=TABLE_NAME, region="eu-central-1"):

    try:
        response = jobs_table.update_item(
            Key={
                'job_id': job_id
            },
            UpdateExpression='SET #s = :status',
            ExpressionAttributeNames={
                '#s': 'status'
            },
            ExpressionAttributeValues={
                ':status': new_status
            }
        )
        print(f"Successfully updated job_id={job_id} to Status='{new_status}'")
        return response
    except Exception as e:
        print(f"Error updating item: {e}")
        raise


def update_job_item(job_id, updates: dict):
    safe_updates = {
        k: Decimal(str(v)) if isinstance(v, float) else v
        for k, v in updates.items()
    }
    update_expression = "SET " + ", ".join(f"#{k} = :{k}" for k in safe_updates)
    expression_attribute_names = {f"#{k}": k for k in safe_updates}
    expression_attribute_values = {f":{k}": v for k, v in safe_updates.items()}

    try:
        response = jobs_table.update_item(
            Key={'job_id': job_id},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
            ReturnValues="UPDATED_NEW"
        )
        print(f"Successfully updated item with job_id={job_id}")
        return response
    except Exception as e:
        print(f"Error updating item: {e}")
        raise



def lambda_handler(event, context):
    try:
        email = event['requestContext']['authorizer']['principalId']
        response = table.get_item(
            Key={'email': email},
            ProjectionExpression='units_available, units_processed'
        )
        if 'Item' not in response:
            return generate_response(404, {"message": "User not found"})
        units_available = response['Item']['units_available']
        units_processed = response['Item']['units_processed']
        if units_available <= units_processed:
            return generate_response(400, {"message": "No more units available"})
        print(event)
        # Increment units_processed by 1
        table.update_item(
            Key={'email': email},
            UpdateExpression='SET units_processed = units_processed + :inc',
            ExpressionAttributeValues={':inc': 1}
        )
        body = json.loads(event['body'])
        job_id = str(uuid.uuid4())
        body['job_id'] = job_id

        topic = body['topic']
        tone = body['tone']
        source = body['source']
        target_audience=body['target_audience']
        
        add_job_item(job_id,"IN PROGRESS")

        update_job_item(job_id,{"topic":topic,"tone":tone,"target_audience":target_audience,'source':source})
        print(job_id)
        print(BACKGROUND_FUNCTION_NAME)
        response = lambda_client.invoke(
            FunctionName=BACKGROUND_FUNCTION_NAME,
            InvocationType='Event',
            Payload=json.dumps(body)
        )

        return generate_response(200, {"message":"Job initialized", "job_id":job_id})
        
    except Exception as e:
        print(e)
        if job_id:
            update_status(job_id,"ERROR")
        return generate_response(500,{"message":"Something went wrong during the job initialization"})
    
