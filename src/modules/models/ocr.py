# pip install requests
 
import requests
from src.core.config import settings
 
api_key = settings.UPSTAGE_API_KEY
filename = "/home/catusciows/workspace/tripgether/test_files/sample001.png"
 
url = "https://api.upstage.ai/v1/document-digitization"
headers = {"Authorization": f"Bearer {api_key}"}
 
files = {"document": open(filename, "rb")}
data = {"model": "ocr"}
response = requests.post(url, headers=headers, files=files, data=data)
 
print(response.json()['text'])