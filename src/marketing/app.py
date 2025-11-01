import json

import boto3
import os
from decimal import Decimal
USERS_TABLE = os.environ.get("USERS_TABLE",'UsersTableDocumentExtractor')
MARKETING_TABLE = os.environ.get("MARKETING_TABLE",'MarketingTableDocumentExtractor')

dynamodb = boto3.resource('dynamodb')

users_table = dynamodb.Table(USERS_TABLE)
marketing_table = dynamodb.Table(MARKETING_TABLE)



def lambda_handler(event,context):
    try:

        body = json.loads(event['body'])
        email = body['email']

        marketing_user = marketing_table.get_item(Key={'email':email})
        if 'Item' in marketing_user:
            return generate_response(400,{"message":"You are already signed up for our newsletter"})
        

        marketing_table.put_item(
            Item={
            
                'email': email
            }
        )
        res = users_table.get_item(Key={'email':email})
        if 'Item' in res:
            users_table.update_item(
                    Key={'email': email},
                    UpdateExpression="SET pages_available = if_not_exists(pages_available, :zero) + :qty",
                    ExpressionAttributeValues={
                        ':qty': Decimal(100) ,
                        ':zero': 0
                    }
                )
            
        
        
        return generate_response(200,{"message":"Thank you for subscribing to our newsletter! You're all set to receive the latest updates and exclusive offers."})
    except Exception as e:
        print(e)
        return generate_response(500,{"message":"Internal server error"})
    

def generate_response(statusCode,message):
    return {
        'statusCode': statusCode,
        'headers': {
                            'Access-Control-Allow-Headers': 'Content-Type',
                            'Access-Control-Allow-Origin': '*',
                            'Access-Control-Allow-Methods': 'OPTIONS,POST,GET'
                        },
        'body': json.dumps(message)
    }
