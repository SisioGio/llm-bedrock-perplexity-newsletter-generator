import json
import boto3
import requests
import os
from decimal import Decimal
from pydantic  import BaseModel

from typing import List
bedrock = boto3.client("bedrock-runtime") 
s3 = boto3.client('s3')

TABLE_NAME = os.environ.get("TABLE_NAME","newsletter-ai-JobsTable-DHPO9FW0P0OZ")
dynamodb = boto3.resource('dynamodb')

table = dynamodb.Table(TABLE_NAME)

class AnswerFormat(BaseModel):
    title: str
    content: str
    keywords:List[str]


def generate_prompt(topic,tone,target_audience,source):
    prompt = f"""
            Act as a professional researcher writing from the perspective of a {target_audience}. 
            Create an informative and engaging multi-part briefing on the latest discoveries and updates related to "{topic}". 
            Make it highly insightful and tailored for {target_audience}.

            Your output should be a list of insights. For each one, follow this structure:
            - "title": A concise title of the insight or update.
            - "content": A short paragraph that summarizes the insight, citing a source or multiple sources.
            - "keywords": A list of 3–5 key terms relevant to the insight.

            Return the result as a JSON array with **at least 5** distinct insights. Each item in the array should follow this format:
            [
            {{
                "title": "...",
                "content": "... (cite sources)",
                "keywords": ["...", "...", "..."]
            }},
            ...
            ]

            Use clear, accessible language and a {tone} tone. Prioritize sources from "{source}" when available, but include other credible sources too. Include citation URLs directly in the content or at the end of each item's paragraph.
            """


    return prompt

def ask_perlexity(prompt):
    
    perplexity_url ='https://api.perplexity.ai/chat/completions'
    X_API_KEY = os.environ.get("X_API_KEY")
    
    payload = {
        "temperature": 0.2,
        "top_p": 0.9,
        "return_images": False,
        "return_related_questions": False,
        "top_k": 0,
        "stream": False,
        "presence_penalty": 0,
        "frequency_penalty": 1,
        "web_search_options": {"search_context_size": "low"},
        "model": "sonar",
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "response_format": {
		    "type": "json_schema",
        "json_schema": {"schema": {"type":"array","items":AnswerFormat.model_json_schema()}},
    },
    }
    headers = {
        "Authorization": f"Bearer {X_API_KEY}",
        "Content-Type": "application/json"
    }

    perplexity_response = requests.post(perplexity_url,json=payload,headers=headers)
    print(perplexity_response)
    response_data = json.loads(perplexity_response.content.decode("utf-8"))
    return response_data

def parse_perplexity_response(perplexity_response):

    output_text = perplexity_response['choices'][0]['message']['content']
    usage = perplexity_response.get("usage", None)
    print(usage)
    output={}
    if usage:
        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)
        prompt_tokens_price = 0.000001
        completion_tokens_price = 0.000001
        price_per_request = 5/1000
        prompt_price = prompt_tokens*prompt_tokens_price
        completion_price = completion_tokens*completion_tokens_price
        total_price = price_per_request+prompt_price+completion_price
        output ={
            'prp_prompt_tokens' : prompt_tokens,
            "prp_prompt_cost":prompt_price,
            "prp_completion_tokens":completion_tokens,
            "prp_completion_price":completion_price,
            "prp_request_price" : price_per_request,
            "prp_total_price": total_price
        }
        print(output)
    output['prp_output']=output_text
    
    return output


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

def update_job_item(job_id, updates: dict):
    safe_updates = {
        k: Decimal(str(v)) if isinstance(v, float) else v
        for k, v in updates.items()
    }
    update_expression = "SET " + ", ".join(f"#{k} = :{k}" for k in safe_updates)
    expression_attribute_names = {f"#{k}": k for k in safe_updates}
    expression_attribute_values = {f":{k}": v for k, v in safe_updates.items()}

    try:
        response = table.update_item(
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


def generate_email_data(prompt):
    prompt = f"{prompt}. Return only a valid JSON object as requested. Do not add anything else."
    payload = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 3000,
            "messages": [
                
                {"role": "user", "content": [
                    {"type": "text", "text": prompt}
                ]},
                {"role": "assistant", "content": "Here is your JSON data without additional text before of after:"}
            ]
        }
    ai_response = bedrock.invoke_model(
        modelId="anthropic.claude-3-5-sonnet-20240620-v1:0",
        body=json.dumps(payload)
    )
    

    bedrock_response = json.loads(ai_response["body"].read().decode())
    ai_output = bedrock_response["content"][0]['text']
    # Extract usage stats
    usage = bedrock_response.get("usage", {})

    input_tokens = usage.get("input_tokens", 0)
    output_tokens = usage.get("output_tokens", 0)
    print(f"Input Tokens: {input_tokens}")
    print(f"Output Tokens: {output_tokens}")
    COST_INPUT = 0.003 / 1000  # $ per 1K input tokens
    COST_OUTPUT = 0.015 / 1000
    bd_input_cost = COST_INPUT*input_tokens
    bd_output_cost = COST_OUTPUT*output_tokens
    bd_total_cost = bd_output_cost+bd_input_cost

    output = parse_output(ai_output)

    return output,bd_total_cost

def get_item(job_id):
    try:
        response = table.get_item(Key={'job_id':job_id})
        if 'Item' in response:
            return response['Item']
        else:
            print(f"Job {job_id} not found")
    except Exception as e:
        print(e)
        return None
def lambda_handler(event, context):
    try:
        print(event)
        body = event
        
        
        
        job_id = body['job_id']
        item = get_item(job_id)
        topic = item['topic']
        tone = item['tone'],
        target_audience=item['target_audience']
        source = item['source']
        update_job_item(job_id,{"status":"ANALYZING"})

        prompt = generate_prompt(topic,tone,target_audience,source)
        print(prompt)
        perplexity_output = ask_perlexity(prompt)
        perplexity_output['status'] = 'COMPLETED'
        update_job_item(job_id,perplexity_output)


        
        
        return {"message":"Job completed"}
    except Exception as e:
        print(e)
        update_job_item(job_id,{"status":"ERROR"})
        return None

def parse_output(output):

    try:
        # Strip everything except the JSON block
        start = output.index("{")
        end = output.rfind("}") + 1
        json_str = output[start:end]
        
        # Optional: print cleaned JSON string
        print("Extracted JSON:\n", json_str)
        
        # Parse the JSON
        parsed = json.loads(json_str)
        return parsed

    except (ValueError, json.JSONDecodeError) as e:
        print("Failed to parse JSON:", e)
        return None

def format_response():
    content =  "Subject: Transforming Big Enterprises with AI: Insights for Developers\\n\\nDear Developers,\\n\\nAs we continue to navigate the evolving landscape of artificial intelligence (AI), it\'s crucial to stay informed about the latest developments and trends that are transforming big enterprises. This briefing provides an overview of key highlights, expert insights, recent news, emerging trends, and actionable tips to help you leverage AI effectively in your work.\\n\\n## Key Highlights\\n- **AI Integration**: By 2025, AI agents are expected to become essential components for software vendors, enabling seamless integration with existing systems and empowering businesses to leverage AI without extensive technical expertise[1].\\n- **Industry-Specific Solutions**: AI is shifting towards hyper-specialized solutions tailored to address specific industry challenges, moving away from one-size-fits-all approaches[4].\\n- **Business Transformation**: AI is reshaping business processes across various sectors, including marketing, supply chain operations, and finance[3].\\n\\n## Expert Insights\\n- **Cameron Wasilewsky** (Snowflake\\u2019s Technical Lead for AI/ML & Apps Accelerator) emphasizes the importance of industry-aligned, domain-specific AI models to tackle high-value business challenges[4].\\n- **Eduardo Ordax** (AWS) highlights the need for end-to-end Generative AI platforms to simplify enterprise AI lifecycle management and drive internal employee adoption[4].\\n- **Ali Arsanjani** (Google Cloud) notes that larger context windows and Retrieval-Augmented Generation (RAG) will transform enterprise operations by enabling more nuanced applications[4].\\n\\n## Recent News\\n- **McKinsey Report**: A recent survey indicates that employees are ready for AI adoption, but companies need to enhance their technology and business readiness[2].\\n- **Microsoft Insights**: Real-world businesses are transforming with AI, reimagining processes from marketing to finance[3].\\n- **PwC Predictions**: Industry leaders are expected to leverage AI for efficiency, R&D acceleration, and reduced go-to-market times, while others focus on upgrading tech infrastructure[5].\\n\\n## Emerging Trends\\n- **AI Agents and Software Platforms**: AI agents are expected to customize and extend the life of software platforms, potentially reducing the need for premium upgrades and changing software business models[5].\\n- **Hybrid AI Solutions**: Telcos are advancing with hybrid AI solutions that combine Generative AI with other technologies, enhancing their AI capabilities[5].\\n- **Data Integrity and Management**: The critical role of data integrity and management in supporting AI-driven business transformations is increasingly recognized[1].\\n\\n## Actionable Tips\\n1. **Adopt Industry-Specific AI Solutions**: Focus on developing or integrating AI solutions that are tailored to your industry\'s specific challenges.\\n2. **Invest in Data Governance**: Ensure robust data governance practices to support AI-driven insights and decision-making.\\n3. **Enhance Employee Adoption**: Implement end-to-end AI platforms that simplify the AI lifecycle and encourage employee adoption.\\n4. **Monitor AI Trends**: Stay updated on the latest AI trends and technologies to remain competitive.\\n5. **Collaborate with AI Experts**: Engage with AI experts to integrate AI effectively into your business processes.\\n\\nFor more insights and updates, explore these resources:\\n- [M-Files Blog: AI 2025 Trends](https://www.m-files.com/blog/articles/ai-2025-transformative-trends-enterprise-solutions/)\\n- [McKinsey Insights: AI in the Workplace](https://www.mckinsey.com/capabilities/mckinsey-digital/our-insights/superagency-in-the-workplace-empowering-people-to-unlock-ais-full-potential-at-work)\\n- [Microsoft Blog: AI Transforming Businesses](https://blogs.microsoft.com/blog/2025/04/22/https-blogs-microsoft-com-blog-2024-11-12-how-real-world-businesses-are-transforming-with-ai/)\\n- [AI21 Labs: 2025 Predictions for Enterprise AI](https://www.ai21.com/blog/2025-predictions-for-enterprise-ai/)\\n- [PwC AI Predictions](https://www.pwc.com/us/en/tech-effect/ai-analytics/ai-predictions.html)\\n\\nBest regards,\\n\\n[Your Name]  \\n[Your Position]  \\n[Your Organization]  \\n[Your Contact Information]", 
    citations= ["https://www.m-files.com/blog/articles/ai-2025-transformative-trends-enterprise-solutions/", "https://www.mckinsey.com/capabilities/mckinsey-digital/our-insights/superagency-in-the-workplace-empowering-people-to-unlock-ais-full-potential-at-work", "https://blogs.microsoft.com/blog/2025/04/22/https-blogs-microsoft-com-blog-2024-11-12-how-real-world-businesses-are-transforming-with-ai/", "https://www.ai21.com/blog/2025-predictions-for-enterprise-ai/", "https://www.pwc.com/us/en/tech-effect/ai-analytics/ai-predictions.html"]

    prompt = """
    You're given the result of varius researched:
    {content}.

    You're given the correspding citations:
    {citations}

    Your task is to format the research and return the following format JSON:
    [
    {'title':'string','content':'string','keywords':['string1','string2'...]}
    ]
"""
    generate_email_data(prompt)