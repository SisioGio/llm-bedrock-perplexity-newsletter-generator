import json
import boto3
from botocore.exceptions import ClientError

# Create an SES client
ses_client = boto3.client('ses', region_name='eu-central-1')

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
def lambda_handler(event, context):
    # Parse input data from the event (e.g., from API Gateway)
    body = json.loads(event['body'])
    name = body['name']
    email = body['email']
    message = body['message']
    
    # Email parameters
    sender = 'notification.user@docaiextractor.com'
    recipient = 'alessiogiovannini23@gmail.com'
    subject = f"New Contact Form Submission from {name}"
    body_text = f"""
    You have received a new message from the contact form.

    Name: {name}
    Email: {email}
    Message: {message}
    """

    # Sending email through SES
    try:
        response = ses_client.send_email(
            Source=sender,
            Destination={
                'ToAddresses': [
                    recipient,
                ]
            },
            Message={
                'Subject': {
                    'Data': subject
                },
                'Body': {
                    'Text': {
                        'Data': body_text
                    }
                }
            }
        )
        print("Email sent! Message ID:", response['MessageId'])
        return generate_response(200, {'message': 'Email sent successfully!'})
        

    except ClientError as e:
    
        print("Error sending email:", e.response['Error']['Message'])
        return generate_response(500, {'error': 'Failed to send email'})    
        
