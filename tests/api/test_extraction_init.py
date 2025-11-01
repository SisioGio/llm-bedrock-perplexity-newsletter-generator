import requests
import json
import base64


def convert_pdf(file_path):
    with open(pdf_file_path, 'rb') as pdf_file:
        pdf_content = base64.b64encode(pdf_file.read()).decode('utf-8')
    data = {
    "py": pdf_content,  # Replace with your Base64 string
    "prompt": "Please process the document."
}

    # Convert data to a JSON string
    json_data = json.dumps(data)
    payload_size = len(json_data.encode('utf-8'))  # Get size in bytes

    # Print the size of the payload
    print(f"Payload size: {payload_size} bytes")

    # Check if it exceeds a threshold (e.g., 10 MB)
    max_size = 10 * 1024 * 1024  # 10 MB

    if payload_size > max_size:
        print("Payload is too large to send.")
    else:
        print("Payload size is within acceptable limits.")
        print(len(pdf_content))


def test_api(endpoint_url, pdf_file_path, prompt):
    # Open and read the PDF file, then encode it in base64
    with open(pdf_file_path, 'rb') as pdf_file:
        file_content = pdf_file.read()
        base64_encoded = base64.b64encode(file_content).decode('utf-8')
    # Construct the body to send in the POST request
    body = {
        "py": base64_encoded,
        "prompt": prompt
    }

    
    # Send the POST request
    response = requests.post(endpoint_url, json=body)

    # Check the response status and print the result
    if response.status_code == 200:
        print("API response:", response.json())  # Print the API response
    else:
        print("Failed to reach the API. Status code:", response.status_code)
        print("Error message:", response.text)

# Example usage:
endpoint_url = "https://flxwgcuboc.execute-api.eu-central-1.amazonaws.com/prod/start"  # Replace with your API endpoint URL
pdf_file_path = f"C:\\Users\\Alessio\\Documents\\Projects\\document-processor\\document-processor-backend\\tests\\api\\files\\sample-pdf-file.pdf"  # Path to the PDF file you want to send
prompt = "Please process the document and summarize the content."  # Example prompt
convert_pdf(pdf_file_path)
test_api(endpoint_url, pdf_file_path, prompt)
