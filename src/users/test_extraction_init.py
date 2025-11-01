
import json

import pytest
import base64
import os
from app import lambda_handler
from decimal import Decimal


def get_pdf_contnet(pdf_file_path):
    # Open and read the PDF file, then encode it in base64
    with open(pdf_file_path, 'rb') as pdf_file:
        file_content = pdf_file.read()
        base64_encoded = base64.b64encode(file_content).decode('utf-8')
    # Construct the body to send in the POST request
    return base64_encoded


def test_lambda_handler():
    event = {}
    pdf_file_path = f"C:\\Users\\Alessio\\Documents\\Projects\\document-processor\\document-processor-backend\\tests\\api\\files\\sample-pdf-file.pdf"  # Path to the PDF file you want to send
    pdf_content = get_pdf_contnet(pdf_file_path)
    event['body'] = json.dumps({'py':pdf_content,'prompt':"some prompt"})


    ret = lambda_handler(event, "")
    data = json.loads(ret["body"])
    
    return data

event ={'requestContext':{'authorizer':{'principalId':"alessiogiovannini23@gmail.com"}}}
event['httpMethod'] = 'GET'
event['path']='/users'



print(lambda_handler(event,{}))
