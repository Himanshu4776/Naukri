import jwt, sys, base64, json
token = "JWT_TOKEN"
parts = token.split('.')
print(json.dumps(json.loads(base64.urlsafe_b64decode(parts[1]+'==')), indent=2))
