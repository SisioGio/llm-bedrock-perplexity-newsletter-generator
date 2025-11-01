import json
import boto3
import uuid
import os
import time

BACKGROUND_FUNCTION_NAME = os.environ.get("LAMBDA_PROCESS")
bedrock = boto3.client("bedrock-runtime") 
lambda_client = boto3.client('lambda')

TABLE_NAME = os.environ.get("TABLE_NAME")
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table(TABLE_NAME)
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
        response = table.put_item(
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
    dynamodb = boto3.client('dynamodb', region_name=region)
    
    try:
        response = table.update_item(
            Key={
                'job_id': job_id
            },
            UpdateExpression='SET #s = :status',
            ExpressionAttributeNames={
                '#s': 'Status'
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



def lambda_handler(event, context):
    try:

        print(event)
        body = json.loads(event['body'])
        job_id = str(uuid.uuid4())
        body['job_id'] = job_id
        add_job_item(job_id,"PROCESSING")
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
    
