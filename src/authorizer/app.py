import json
import jwt
from botocore.exceptions import ClientError
import os

SECRET_KEY = os.environ.get("SECRET_KEY")
def authorizer(event, context):
    token = event['headers']['Authorization']
    try:
        decoded = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        principal_id = decoded['email']
        
        policy = generate_policy(principal_id, 'Allow', event['methodArn'])
        return policy
    except jwt.ExpiredSignatureError:
        raise Exception('Unauthorized')  # Token has expired
    except jwt.InvalidTokenError:
        raise Exception('Unauthorized')  # Invalid token

def generate_policy(principal_id, effect, resource):
    policy = {
        'principalId': principal_id,
        'policyDocument': {
            'Version': '2012-10-17',
            'Statement': [
                {
                    'Action': 'execute-api:Invoke',
                    'Effect': effect,
                    'Resource': resource
                }
            ]
        }
    }
    return policy
