import json
import os
import boto3
from botocore.exceptions import ClientError
import bcrypt
from decimal import Decimal
from datetime import datetime
import secrets
from boto3.dynamodb.conditions import Key, Attr

# Initialize DynamoDB client
dynamodb = boto3.resource('dynamodb')
TABLE_NAME = os.getenv("USERS_TABLE_NAME",'')
TABLE_ORDERS = os.getenv("ORDERS_TABLE_NAME",'')
TABLE_COUPONS = os.getenv("COUPONS_TABLE_NAME",'')



table = dynamodb.Table(TABLE_NAME)
orders_table = dynamodb.Table(TABLE_ORDERS)
coupons_table = dynamodb.Table(TABLE_COUPONS)

def generate_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token",
        },
        "body": json.dumps(body),
    }
def lambda_handler(event, context):
    # Determine the HTTP method
    method = event.get("httpMethod")

    if method == 'GET' and event['path'] == '/users/get':
        return get_user_data(event)    
    if method == 'POST' and event['path'] == '/users/key':
        return generate_api_key(event)  
    if method == 'POST' and event['path'] == '/users/coupon':
        return validate_coupon(event)  
    else:
        return generate_response(400, {"msg":'Invalid route or method.', 'event':event})


def validate_coupon(event):
    try:

        body = json.loads(event['body'])
        coupon = body['coupon']

        response = coupons_table.get_item(
            Key={"key":coupon}
        )

        if not 'Item' in response:
            return generate_response(404,{"message":"Invalid code"})
        
        item = response['Item']

        
        coupons_table.update_item(
                Key={'key': coupon},
                UpdateExpression="SET used = :used",
                ExpressionAttributeValues={
                    ':used': True
                }
            )
        
        email = event['requestContext']['authorizer']['principalId']
        # Get current pages_available
        response = coupons_table.get_item(Key={'email': email})
        current_pages = response.get('Item', {}).get('pages_available', 0)

        # Add 50 to current pages
        new_pages_available = current_pages + 500

        # Update the value in the table
        coupons_table.update_item(
            Key={'email': email},
            UpdateExpression="SET pages_available = :pages_available",
            ExpressionAttributeValues={
                ':pages_available': new_pages_available,
            }
        )
        
        coupons_table.delete_item(
                Key={'key': coupon}
            )
        return generate_response(200,{"message":"Coupon is valid"})
    except Exception as e:
        print(e)
        return generate_response(500,{"message":"Internal server error"})

def get_user_data(event):
    email = event['requestContext']['authorizer']['principalId']
    if not email:
        return generate_response(400, {"msg":'Email query parameter is required.'})
    try:
        response = table.get_item(
            TableName=TABLE_NAME,
            Key={'email': email}
        )
        if not 'Item' in response:
            return generate_response(404, {'error':'User not found'})
        user = response['Item']
        pages_available = int(user['pages_available'])
        pages_processed = int(user['pages_processed'])
        verified = user['verified']
        api_key = user.get('api_key', None)

        user_orders = get_orders_by_email(email)
        return generate_response(200, {'pages_available':pages_available, 'pages_processed':pages_processed, 'verified':verified, 'api_key':api_key,'orders':user_orders})
    except ClientError as e:
        return generate_response(500, {"msg":f"Error: {e.response['Error']['Message']}"})
        

def generate_api_key(event):

    try:
        email = event['requestContext']['authorizer']['principalId']
    
        if not email:
            return generate_response(400, 'Email is required')

        # Generate and hash API key
        raw_api_key = secrets.token_urlsafe(32)
        hashed_api_key = hash_api_key(raw_api_key)

        # Store hashed key in DynamoDB
        table.update_item(
            Key={'email': email},
            UpdateExpression="SET api_key = :hashed, api_key_created_at = :timestamp",
            ExpressionAttributeValues={
                ':hashed': hashed_api_key,
                ':timestamp': datetime.utcnow().isoformat()
            }
        )

        return generate_response(200,{
                "message": "New API key created",
                "api_key": hashed_api_key
            })
        

    except Exception as e:
        print("Error:", e)
        return generate_response(500,{"error": "Internal server error"})
        

def hash_api_key(api_key):
    """Hash the API key using bcrypt."""
    return bcrypt.hashpw(api_key.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def convert_decimals(obj):
    if isinstance(obj, list):
        return [convert_decimals(item) for item in obj]
    elif isinstance(obj, dict):
        return {k: convert_decimals(v) for k, v in obj.items()}
    elif isinstance(obj, Decimal):
        # Return int if it's whole, else float
        return int(obj) if obj % 1 == 0 else float(obj)
    else:
        return obj
    

def get_orders_by_email(email_id):

    try:
        # If email_id is a GSI, you need to specify IndexName
        response = orders_table.scan(
            FilterExpression=Attr('email').eq(email_id)
        )

        orders = response.get('Items', [])

        # Handle pagination if needed
        while 'LastEvaluatedKey' in response:
            response = orders_table.scan(
                FilterExpression=Attr('email').eq(email_id),
                ExclusiveStartKey=response['LastEvaluatedKey']
            )
            orders.extend(response.get('Items', []))

        return convert_decimals(orders)

    except Exception as e:
        print(f"❌ Error fetching orders for {email_id}: {e}")
        return []