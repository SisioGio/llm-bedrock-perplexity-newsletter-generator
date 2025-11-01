import json
import boto3
import os
from botocore.exceptions import ClientError
from decimal import Decimal
dynamodb = boto3.resource("dynamodb")

TABLE_NAME = os.environ.get("TABLE_NAME")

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

def decimal_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError(f"Type {type(obj)} not serializable")
string ="""
[ { "M" : { "delta" : { "M" : { "content" : { "S" : "" }, "role" : { "S" : "assistant" } } },
 "index" : { "N" : "0" }, "finish_reason" : { "S" : "stop" }, 
 "message" : { "M" : { "content" : { "S" : "Here are some recent and relevant news items about Robotic Process Automation (RPA):\n\n1. **The Future of Robotic Process Automation in Business Operations**\n   - The RPA market is expected to grow significantly, reaching $9.91 billion in 2025 with a compound annual growth rate (CAGR) of 24.8% from 2024[3]. This growth is driven by the integration of AI and intelligent automation, enhancing business efficiency and reducing costs.\n\n2. **Revolution in Automation: RPA and its Prospects for 2025**\n   - RPA continues to evolve as a mainstream solution, widely adopted across industries like finance, healthcare, and retail. Emerging trends include hyper-automation and low-code platforms, which are expected to further transform business operations by 2025[2].\n\n3. **The Future of Robotic Process Automation (RPA) in 2025: Efficiency and Innovation Redefined**\n   - In 2025, RPA is poised to drive efficiency and innovation across various sectors, including healthcare, education, and agriculture. Hyper-automation, combining RPA with AI and ML, is projected to affect a significant portion of business processes, leading to greater operational efficiency[5]." }, "role" : { "S" : "assistant" } } } } } ]
"""

def calculate_cost(usage):

    prompt_tokens = usage.get("prompt_tokens", 0)
    completion_tokens = usage.get("completion_tokens", 0)
    prompt_tokens_price = Decimal(0.000001)
    completion_tokens_price = Decimal(0.000001)
    price_per_request = Decimal(0.005)
    prompt_price = prompt_tokens*prompt_tokens_price
    completion_price = completion_tokens*completion_tokens_price
    total_price = price_per_request+prompt_price+completion_price
    return Decimal(total_price)

def lambda_handler(event, context):
    try:
        # Get job_id from query string params (API Gateway event structure)
        job_id = event.get('queryStringParameters', {}).get('job_id')
        print(job_id)
        response = table.get_item(Key={'job_id':job_id})

        if 'Item' in response:
            item = response['Item']
            status = item['status']
            if status == 'COMPLETED':
                choices = item['choices']
                text = choices[0]['message']['content']
                citations = item['citations']
                usage = item['usage']
                cost = calculate_cost(usage)
                
                return generate_response(200, {
                    'status':status,
                    'content':text,
                    'citations' : citations,
                    'cost': float(cost)
                })
            else:
                return generate_response(200,{"status":status,'cost':None,'email_subject':None,"email_content":None})
        else:
            return generate_response(404,{"message":f"Job id {job_id} not found"})
    except Exception as e:
        print(e)
        return generate_response(500,{"message":"Something went wrong..."})