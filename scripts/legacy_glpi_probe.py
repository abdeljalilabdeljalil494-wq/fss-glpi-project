"""Ancien script de diagnostic GLPI conservé à titre de référence.

Dépend de requests et python-dotenv. Préférer check_glpi.py pour le diagnostic actuel.
"""
import os
import requests
from dotenv import load_dotenv

# تحميل المتغيرات من ملف .env
load_dotenv()

base_url = os.getenv("GLPI_BASE_URL")
app_token = os.getenv("GLPI_APP_TOKEN")
user_token = os.getenv("GLPI_USER_TOKEN")

url = f"{base_url}/apirest.php/initSession"

headers = {
    "Content-Type": "application/json",
    "App-Token": app_token,
    "Authorization": f"user_token {user_token}"
}

try:
    response = requests.get(url, headers=headers)
    print("Status Code:", response.status_code)
    print("Response JSON:", response.json())
except Exception as e:
    print("Erreur de connexion:", e)