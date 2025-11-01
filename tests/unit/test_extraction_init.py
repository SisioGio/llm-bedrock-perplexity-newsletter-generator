import json

import pytest

from src.bedrock_process import app



def test_lambda_handler():
    event = {}
    event['body'] = json.dumps({'pdf_content':"some content",'prompt':"some prompt"})


    ret = app.lambda_handler(event, "")
    data = json.loads(ret["body"])

    assert ret["statusCode"] == 200
    assert "message" in ret["body"]
    assert data["message"] == "hello world"
